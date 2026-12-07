"""Etapa D: proprietățile comune fonemelor aceleiași unități și cele care se schimbă sistematic între foneme.

Orchestrates, on TRAIN only (VALIDATION and TEST are refused):

1. :func:`collect_events` -- the individual events (:mod:`phonolab.events`) of every segment in every mode,
   RESUME through :class:`phonolab.events.EventCache` (one analysis of each source for the context mode);
2. :func:`analyze` -- coverage (unit x label, feature x label), effect decomposition of every event feature
   and of every aggregated descriptor of the C ContextTable (:mod:`phonolab.decompose`), per-unit robust
   profiles (shared vs label-differentiating properties, :mod:`phonolab.profiles`), recurrent frequencies,
   label-wise within-unit deviations with their consistency across units, mode comparison
   (internal / isolated / context), aggregated vs event features, and the cancellation search
   (:mod:`phonolab.cancellation`) with discovery / held-out units; time and memory of every phase.

Modes of the unit (``unit_mode``):

* ``source_recording`` -- the unit is the source recording: speaker, microphone, channel and session are
  confounded. A "unit" effect is never reported as timbre, and a cancellation never as speaker
  normalisation. Evidence level ``RECORDING_CONFOUNDED``.
* ``confirmed_speaker`` -- the unit is a confirmed person / contributor id (``source_client_id``, or the
  speaker unit when its kind is confirmed), recordings nested inside it. Without confirmed ids the analysis
  reports ``NO_CONFIRMED_IDENTITY`` (evidence level ``NONE``) and stops; it never falls back silently.

Reliability, coverage, availability and padding indicators (:func:`is_evidence`) control the evidence; they
are never decomposed as candidate properties. Every result is exploratory; with an unverified corpus the
inference status is ``UNVERIFIED``. Nothing here is an accepted invariant.
"""

from __future__ import annotations

import csv
import json
import math
import resource
import time
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence

import numpy as np
from scipy.stats import binomtest, spearmanr

from .cancellation import confirm, discover, evaluate, generate, rank_normal, select, split_units, _unit_effects
from .context import ContextCorpus, ContextError, ContextTable, _mono, pcm_identity
from .dataset import read_audio
from .decompose import EFFECT_SIZE, UNIT_LABEL, Design, classify, decompose
from .events import EventCache, events_key, measure_events, segment_features
from .measurement import MeasureConfig, analyze as analyze_signal
from .profiles import ProfileStore, recurrent_frequencies
from .surfaces import ABSENT, MODES, PRESENT, UNMEASURABLE

STAGE_D_REVISION = "D1"
#: share of TRAIN rows with a PRESENT value below which a property is LOW_COVERAGE (never "shared"/"stable")
MIN_COVERAGE = 0.5
#: inputs of the cancellation search need at least this PRESENT share (compute bound, reported)
MIN_RELATION_COVERAGE = 0.2
EVIDENCE_TOKENS = ("coverage", "alive", "excluded", "unresolved", "padding", "reliab", "eligible")
EVIDENCE_NAMES = ("track_count_change", "components", "frames")
CONFIRMED_KINDS = ("confirmed", "person", "contributor", "client")


class StageDError(ContextError):
    """Invalid use of the stage D analysis (wrong partition, unknown mode, ...)."""


def is_evidence(name: str) -> bool:
    """Evidence-control indicator (reliability, coverage, availability, padding, counts of tracks)."""
    prop = name.rsplit(":", 1)[-1]
    return prop in EVIDENCE_NAMES or any(token in prop for token in EVIDENCE_TOKENS)


def _refuse(splits: Sequence[str]) -> None:
    if set(splits) != {"train"}:
        raise StageDError("stage D uses TRAIN only (VALIDATION and TEST are refused)")


def _usage() -> dict:
    return {"max_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
            "children_max_rss_mb": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024}


# ------------------------------------------------------------------------------------------------- events

def _events_source(task) -> list[tuple]:
    """Events of one source: ``task = (path, identity, items, config)``, ``items = [(key, mode, start, stop)]``."""
    from .tracking import describe

    path, identity, items, config_dict = task
    config = MeasureConfig.from_dict(config_dict)
    audio = read_audio(path)
    if pcm_identity(audio)["pcm_sha256"] != identity["pcm_sha256"]:
        raise StageDError(f"{path} changed while it was being measured")
    samples, rate = _mono(audio), audio.sample_rate
    context, out = None, []
    for key, mode, start, stop in items:
        if mode == "context" and context is None:
            full = analyze_signal(samples, rate, config)
            context = (full, describe(full), [resolution.peaks() for resolution in full.resolutions])
        out.append((key, measure_events(samples, rate, start, stop, mode, config, context=context)))
    return out


@dataclass
class EventSet:
    """Event features (rows = TRAIN segments) with their states, metadata and peak clusters."""

    names: list[str]
    values: np.ndarray
    states: np.ndarray
    meta: list[dict]
    #: (mode, resolution label) -> per row {"clusters", "lobe_hz", "alive"}
    clusters: dict = field(default_factory=dict)
    stats: dict = field(default_factory=dict)

    def column(self, name: str) -> tuple[np.ndarray, np.ndarray]:
        index = self.names.index(name)
        return self.values[:, index], self.states[:, index]

    def save(self, path: str | Path) -> None:
        arrays = {}
        keys = sorted(self.clusters)
        for i, key in enumerate(keys):
            rows = self.clusters[key]
            arrays[f"c{i}_data"] = np.concatenate([r["clusters"] for r in rows]) if rows else np.zeros((0, 4))
            arrays[f"c{i}_count"] = np.asarray([len(r["clusters"]) for r in rows], dtype=np.int64)
            arrays[f"c{i}_lobe"] = np.asarray([r["lobe_hz"] for r in rows])
            arrays[f"c{i}_alive"] = np.asarray([r["alive"] for r in rows], dtype=bool)
        np.savez_compressed(path, names=np.asarray(self.names), values=self.values, states=self.states,
                            meta=np.asarray(json.dumps(self.meta, ensure_ascii=False)),
                            cluster_keys=np.asarray(json.dumps(keys)), stats=np.asarray(json.dumps(self.stats)), **arrays)

    @classmethod
    def load(cls, path: str | Path) -> "EventSet":
        with np.load(path, allow_pickle=False) as data:
            clusters = {}
            for i, key in enumerate(json.loads(str(data["cluster_keys"]))):
                counts = data[f"c{i}_count"]
                parts = np.split(data[f"c{i}_data"], np.cumsum(counts)[:-1]) if len(counts) else []
                clusters[tuple(key)] = [{"clusters": part, "lobe_hz": float(lobe), "alive": bool(alive)}
                                        for part, lobe, alive in zip(parts, data[f"c{i}_lobe"], data[f"c{i}_alive"])]
            return cls([str(n) for n in data["names"]], data["values"], data["states"], json.loads(str(data["meta"])),
                       clusters, json.loads(str(data["stats"])))


def collect_events(corpus: ContextCorpus, cache: str | Path, *, config: MeasureConfig | None = None,
                   splits: Sequence[str] = ("train",), modes: Sequence[str] = MODES, workers: int = 1,
                   max_sources: int | None = None, progress: Callable | None = None) -> EventSet:
    """Events of every TRAIN segment in every mode (RESUME: stored identities are not recomputed)."""
    _refuse(splits)
    config = config or MeasureConfig()
    for mode in modes:
        if mode not in MODES:
            raise StageDError(f"Unknown mode {mode!r}")
    store = EventCache(cache)
    grouped = {name: items for name, items in corpus.by_source().items() if items[0].split in set(splits)}
    names_sorted = sorted(grouped)[:max_sources] if max_sources else sorted(grouped)
    tasks, keys = [], {}
    stats = Counter()
    for name in names_sorted:
        identity = pcm_identity(read_audio(corpus.sources[name]))
        missing = []
        for segment in grouped[name]:
            if segment.source_pcm_sha256 and segment.source_pcm_sha256 != identity["pcm_sha256"]:
                raise StageDError(f"{name} changed after the segments were located (reload the corpus)")
            for mode in modes:
                key = events_key(config, identity, mode, segment.start, segment.stop)
                keys[(segment.file, mode)] = key
                if store.get(key) is None and key not in {item[0] for item in missing}:
                    missing.append((key, mode, segment.start, segment.stop))
                else:
                    stats["reused"] += 1
        stats["computed"] += len(missing)
        if missing:
            tasks.append((name, (corpus.sources[name], identity, missing, config.to_dict())))
    done = []

    def save(name, results):
        for key, events in results:
            store.put(key, events)
        done.append(name)
        if progress:
            progress(len(done), len(tasks))

    if workers > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(workers) as pool:
            for (name, _), results in zip(tasks, pool.map(_events_source, [task for _, task in tasks])):
                save(name, results)
    else:
        for name, task in tasks:
            save(name, _events_source(task))
    names, values, states, meta = None, [], [], []
    clusters: dict = defaultdict(list)
    for name in names_sorted:
        for segment in grouped[name]:
            row: dict = {}
            for mode in modes:
                events = store.get(keys[(segment.file, mode)])
                row.update(segment_features(events))
                for entry in events["resolutions"]:
                    clusters[(mode, entry["label"])].append({"clusters": np.asarray(entry["clusters"]).reshape(-1, 4),
                                                             "lobe_hz": float(entry["lobe_hz"]),
                                                             "alive": float(entry["alive_fraction"]) > 0})
            if names is None:
                names = list(row)
            elif list(row) != names:
                raise StageDError("event feature layout differs between segments (mixed configuration?)")
            states.append([row[n][0] for n in names])
            values.append([row[n][1] for n in names])
            item = segment.metadata()
            item["event_keys"] = {mode: keys[(segment.file, mode)] for mode in modes}
            meta.append(item)
    store.close()
    stats["sources"] = len(names_sorted)
    return EventSet(names or [], np.asarray(values, dtype=float), np.asarray(states, dtype=np.int8), meta,
                    dict(clusters), dict(stats))


# ------------------------------------------------------------------------------------------------- design

def design_for(meta: Sequence[dict], unit_mode: str) -> tuple[Design | None, np.ndarray, dict]:
    """Design of the rows and the evidence level of ``unit_mode`` (see the module docstring)."""
    if unit_mode not in UNIT_LABEL:
        raise StageDError(f"unit mode must be one of {tuple(UNIT_LABEL)}")
    recording = np.asarray([item.get("source_record_id") or item.get("source", "") for item in meta], dtype=str)
    kinds = Counter(item.get("speaker_unit_kind", "") for item in meta)
    if unit_mode == "source_recording":
        unit, keep = recording, np.ones(len(meta), dtype=bool)
        evidence = {"unit_mode": unit_mode, "evidence_level": "RECORDING_CONFOUNDED", "unit_meaning": UNIT_LABEL[unit_mode],
                    "speaker_unit_kinds": dict(kinds),
                    "note": "speaker, microphone, channel and session effects are confounded: a unit effect is not timbre"}
    else:
        ids = []
        for item in meta:
            client = item.get("source_client_id") or ""
            kind = (item.get("speaker_unit_kind") or "").lower()
            ids.append(client or (item.get("speaker_unit", "") if kind in CONFIRMED_KINDS else ""))
        unit = np.asarray(ids, dtype=str)
        keep = unit != ""
        per_speaker = Counter()
        for speaker in set(unit[keep].tolist()):
            per_speaker[len(set(recording[keep & (unit == speaker)].tolist()))] += 1
        evidence = {"unit_mode": unit_mode, "unit_meaning": UNIT_LABEL[unit_mode], "rows_with_identity": int(keep.sum()),
                    "speakers": len(set(unit[keep].tolist())), "speakers_by_recording_count": dict(sorted(per_speaker.items())),
                    "speaker_unit_kinds": dict(kinds)}
        if not keep.any():
            evidence.update(status="NO_CONFIRMED_IDENTITY", evidence_level="NONE",
                            note="no confirmed person / contributor id: the confirmed_speaker analysis cannot run")
            return None, keep, evidence
        multi = sum(count for recordings, count in per_speaker.items() if recordings >= 2)
        evidence["evidence_level"] = "SPEAKER_ACROSS_RECORDINGS" if multi else "SPEAKER_SINGLE_RECORDING"
        if not multi:
            evidence["note"] = "every confirmed speaker has one recording: speaker and channel remain confounded"
    rate = np.asarray([float(item.get("sample_rate") or 16000) for item in meta])
    position = np.asarray([float(item.get("start") or 0) for item in meta]) / rate
    duration = np.asarray([float(item.get("duration_s") or math.nan) for item in meta])
    design = Design(unit, [item.get("label", "") for item in meta], duration, position,
                    [item.get("prev", "") for item in meta], [item.get("next", "") for item in meta],
                    [item.get("condition", "") for item in meta], recording,
                    [item.get("segment_id", "") for item in meta])
    unverified = any((item.get("speaker_unit_kind") or "unverified") == "unverified" for item in meta)
    evidence["inference_status"] = "UNVERIFIED" if unverified or unit_mode == "source_recording" else "EXPLORATORY"
    return design.subset(np.flatnonzero(keep)), keep, evidence


# ------------------------------------------------------------------------------------------------- decomposition

_STATE: dict = {}


def _init(columns, design, kwargs):
    _STATE.update(columns=columns, design=design, kwargs=kwargs)


def _slim(result: dict) -> dict:
    out = {k: result.get(k) for k in ("status", "reason", "rows", "units", "labels", "coverage_biased", "unit_total",
                                      "unit_total_ci95", "unit_marginal", "unit_marginal_ci95", "label_marginal",
                                      "within_unit_ss_fraction", "within_unit_label_test")}
    out["missing_labels"] = len(result.get("missing_labels") or [])
    out["blocks"] = result.get("blocks") or {}
    return out


def _decompose_chunk(names: list[str]) -> list[tuple[str, dict]]:
    columns, design, kwargs = _STATE["columns"], _STATE["design"], dict(_STATE["kwargs"])
    seed = kwargs.pop("seed", 0)
    cache: dict = {}
    out = []
    for name in names:
        values, present = columns[name]
        rng = np.random.default_rng([seed, zlib.crc32(name.encode())])
        result = decompose(values, present, design, rng=rng, cache=cache, **kwargs)
        slim = _slim(result)
        if result.get("status") == "ESTIMATED":
            # robustness diagnostic: point shares on the rank-normal scores of the same rows
            rows = present & np.isfinite(values)
            ranked = decompose(rank_normal(values, rows), rows, design, mode=kwargs["mode"], min_units=kwargs["min_units"],
                               cache=cache)
            if ranked.get("status") == "ESTIMATED":
                slim["rank_unit_total"] = ranked["unit_total"]
                slim["rank_label"] = (ranked["blocks"].get("label") or {}).get("omega2")
        out.append((name, slim))
    return out


def _parallel(function, chunks, columns, design, kwargs, workers):
    if workers > 1 and len(chunks) > 1:
        with ProcessPoolExecutor(workers, initializer=_init, initargs=(columns, design, kwargs)) as pool:
            return [item for part in pool.map(function, chunks) for item in part]
    _init(columns, design, kwargs)
    return [item for chunk in chunks for item in function(chunk)]


def _chunks(items: list, size: int) -> list[list]:
    return [items[i:i + size] for i in range(0, len(items), size)]


def _bh(p_values: dict, alpha: float = 0.05) -> set:
    finite = sorted((p, name) for name, p in p_values.items() if p is not None and math.isfinite(p))
    m, k_max = len(finite), 0
    for rank, (p, _) in enumerate(finite, 1):
        if p <= alpha * rank / m:
            k_max = rank
    return {name for _, name in finite[:k_max]}


def decompose_features(columns: dict, design: Design, names: list[str], *, unit_mode: str, bootstrap: int,
                       test_bootstrap: int, min_units: int, workers: int, seed: int = 0) -> dict:
    """Decomposition, BH over the within-unit label tests, class and coverage flags of every feature."""
    kwargs = {"mode": unit_mode, "bootstrap": bootstrap, "within_test": True, "test_bootstrap": test_bootstrap,
              "min_units": min_units, "seed": seed}
    results = dict(_parallel(_decompose_chunk, _chunks(names, 16), columns, design, kwargs, workers))
    p_values = {name: (r.get("within_unit_label_test") or {}).get("p_value") for name, r in results.items()
                if (r.get("within_unit_label_test") or {}).get("status") == "TESTED"}
    passed = _bh(p_values)
    n = len(design)
    for name, result in results.items():
        present_fraction = float(columns[name][1].sum()) / n if n else 0.0
        result["present_fraction"] = present_fraction
        result["within_unit_label_bh"] = name in passed
        label_dependent = (name in passed) if name in p_values else None
        cls = classify(result, effect_size=EFFECT_SIZE, label_dependent=label_dependent)
        result["class_exploratory"] = cls
        result["class"] = "LOW_COVERAGE" if (present_fraction < MIN_COVERAGE and cls != "INSUFFICIENT") else cls
    return results


# ------------------------------------------------------------------------------------------------- profiles

def unit_profiles(values: np.ndarray, states: np.ndarray, names: list[str], design: Design, *, top: int = 15,
                  min_labels: int = 3) -> dict:
    """Per unit: properties shared by its phonemes and properties differentiating them (descriptive)."""
    out = {}
    for unit in sorted(set(design.unit.tolist())):
        rows = np.flatnonzero(design.unit == unit)
        store = ProfileStore()
        for r in rows:
            store.add(unit, str(design.label[r]), str(design.segment_id[r]),
                      {name: (int(states[r, j]), float(values[r, j])) for j, name in enumerate(names)})
        shared, differing = [], []
        for name in names:
            s = store.shared_and_specific(unit, name)
            if s.get("labels_with_values", 0) < min_labels or "separation" not in s:
                continue
            evidence = s.get("labels_with_evidence") or 0
            frequent = (s.get("labels_with_occurrence_ge_0.5") or 0) >= 0.5 * evidence if evidence else False
            row = {"feature": name, "separation": s["separation"], "between_label_mad": s["between_label_mad"],
                   "within_label_mad": s["within_label_mad"], "labels_with_values": s["labels_with_values"],
                   "labels_with_evidence": evidence}
            if s["separation"] <= 1.0 and frequent:
                shared.append(row)
            elif s["separation"] >= 2.0:
                differing.append(row)
        shared.sort(key=lambda r: (r["separation"], -r["labels_with_values"], r["feature"]))
        differing.sort(key=lambda r: (-r["separation"], r["feature"]))
        for row in shared[:top] + differing[:top]:
            summary = store.unit_profile(unit, row["feature"]).summary()
            row["profile"] = {k: summary.get(k) for k in ("n", "occurrence", "coverage", "median", "quantiles", "iqr", "mad",
                                                          "min", "max", "robust_interval", "modes", "bimodality_coefficient")}
        out[unit] = {"segments": len(rows), "labels": len(set(design.label[rows].tolist())),
                     "shared_count": len(shared), "differentiating_count": len(differing),
                     "shared": shared[:top], "differentiating": differing[:top]}
    return out


def recurrent_summary(eventset: EventSet, design: Design, keep: np.ndarray, *, shared_min: float = 0.75) -> dict:
    """Recurrent frequencies per unit and resolution, and their distribution across units (1/6 octave)."""
    out = {}
    unit_of_row = np.full(len(keep), "", dtype=object)
    unit_of_row[np.flatnonzero(keep)] = design.unit
    labels = np.asarray([item.get("label", "") for item in eventset.meta])
    ids = np.asarray([item.get("segment_id", "") for item in eventset.meta])
    for (mode, res), per_row in sorted(eventset.clusters.items()):
        units = {}
        histogram = Counter()
        for unit in sorted(set(design.unit.tolist())):
            rows = np.flatnonzero(unit_of_row == unit)
            segments = [{**per_row[r], "label": labels[r], "id": ids[r]} for r in rows]
            found = recurrent_frequencies(segments)
            shared = [item for item in found if item["labels_with_evidence"] >= 3 and (item["shared_fraction"] or 0) >= shared_min]
            units[unit] = {"recurrent": len(found), "shared_by_most_labels": len(shared),
                           "items": [{k: item[k] for k in ("median_hz", "occurrence", "shared_fraction", "labels_with_evidence",
                                                          "label_median_spread_hz", "lobe_hz")} for item in found]}
            for item in shared:
                histogram[round(6 * math.log2(item["median_hz"] / 62.5))] += 1
        out[f"{mode}:res{res}"] = {
            "units": units,
            "units_with_shared": sum(1 for u in units.values() if u["shared_by_most_labels"]),
            "median_recurrent_per_unit": float(np.median([u["recurrent"] for u in units.values()])) if units else None,
            "shared_distribution": [{"band_hz": [62.5 * 2 ** ((b - 0.5) / 6), 62.5 * 2 ** ((b + 0.5) / 6)], "units": c}
                                    for b, c in sorted(histogram.items())]}
    return out


def label_deviations(values: np.ndarray, states: np.ndarray, names: list[str], design: Design, *,
                     min_other: int = 3, top: int = 8) -> dict:
    """For each label: within-unit standardised deviation (label median - median of the unit's other
    segments) / MAD of the other segments; across units: median deviation, share of units with the
    majority sign, two-sided sign test, BH over the features of the label; counterexample units."""
    units = sorted(set(design.unit.tolist()))
    labels = sorted(set(design.label.tolist()))
    present = states == PRESENT
    deviations = {label: defaultdict(dict) for label in labels}
    for unit in units:
        rows = np.flatnonzero(design.unit == unit)
        unit_labels = design.label[rows]
        for j, name in enumerate(names):
            ok = present[rows, j]
            x = values[rows, j]
            for label in set(unit_labels[ok].tolist()):
                mine = ok & (unit_labels == label)
                other = ok & (unit_labels != label)
                if other.sum() < min_other:
                    continue
                mad = 1.4826 * float(np.median(np.abs(x[other] - np.median(x[other]))))
                if mad <= 0:
                    continue
                deviations[label][name][unit] = (float(np.median(x[mine])) - float(np.median(x[other]))) / mad
    out = {}
    for label in labels:
        rows = design.label == label
        stats, p_values = {}, {}
        for name, per_unit in deviations[label].items():
            d = np.asarray(list(per_unit.values()))
            nonzero = d[d != 0]
            if len(nonzero) < 5:
                continue
            positive = int((nonzero > 0).sum())
            p = binomtest(positive, len(nonzero), 0.5).pvalue
            sign = 1.0 if positive * 2 >= len(nonzero) else -1.0
            stats[name] = {"units": len(d), "median_deviation": float(np.median(d)),
                           "agreeing_fraction": float(np.mean(np.sign(nonzero) == sign)), "sign_test_p": float(p),
                           "counterexample_units": sorted(u for u, v in per_unit.items() if np.sign(v) == -sign)[:5]}
            p_values[name] = p
        passed = _bh(p_values)
        ranked = sorted((n for n in stats if n in passed), key=lambda n: (-abs(stats[n]["median_deviation"]), n))
        out[label] = {"segments": int(rows.sum()), "units": len(set(design.unit[rows].tolist())), "features_tested": len(stats),
                      "features_bh": len(passed), "top": [{"feature": n, **stats[n]} for n in ranked[:top]]}
    return out


# ------------------------------------------------------------------------------------------------- comparisons

def mode_comparison(results: dict, columns: dict) -> dict:
    """Event features measured in the three modes: class cross-tables, shares, value agreement."""
    by_base = defaultdict(dict)
    for name in results:
        mode, rest = name.split(":", 1)
        by_base[rest][mode] = name
    complete = {base: modes for base, modes in by_base.items() if len(modes) == len(MODES)}
    cross = defaultdict(Counter)
    shares = defaultdict(lambda: {"unit": [], "label": []})
    agreement = defaultdict(list)
    for base, modes in complete.items():
        for a, b in (("internal", "context"), ("isolated", "context"), ("internal", "isolated")):
            cross[f"{a}|{b}"][f"{results[modes[a]]['class']}|{results[modes[b]]['class']}"] += 1
            va, pa = columns[modes[a]]
            vb, pb = columns[modes[b]]
            both = pa & pb
            if both.sum() >= 20 and np.ptp(va[both]) > 0 and np.ptp(vb[both]) > 0:
                agreement[f"{a}|{b}"].append(float(spearmanr(va[both], vb[both])[0]))
        if all(results[modes[m]].get("status") == "ESTIMATED" for m in MODES):
            for m in MODES:
                shares[m]["unit"].append(results[modes[m]]["unit_total"])
                shares[m]["label"].append((results[modes[m]]["blocks"].get("label") or {}).get("omega2") or 0.0)
    return {"bases": len(complete),
            "class_cross_tables": {k: dict(v.most_common()) for k, v in cross.items()},
            "median_shares_estimated_in_all_modes": {m: {"features": len(v["unit"]),
                                                         "unit_total": float(np.median(v["unit"])) if v["unit"] else None,
                                                         "label": float(np.median(v["label"])) if v["label"] else None}
                                                     for m, v in shares.items()},
            "value_spearman_median": {k: float(np.median(v)) for k, v in agreement.items() if v},
            "value_spearman_features": {k: len(v) for k, v in agreement.items()},
            "present_fraction_median": {m: float(np.median([results[n]["present_fraction"] for n in results
                                                            if n.startswith(m + ":")])) for m in MODES
                                        if any(n.startswith(m + ":") for n in results)}}


def family_summary(results: dict) -> dict:
    classes = Counter(r["class"] for r in results.values())
    estimated = [r for r in results.values() if r.get("status") == "ESTIMATED"]
    covered = [r for r in estimated if r["present_fraction"] >= MIN_COVERAGE]

    def label_share(r):
        return (r["blocks"].get("label") or {}).get("omega2") or 0.0

    best = sorted(covered, key=label_share, reverse=True)
    names = {id(r): n for n, r in results.items()}
    return {"features": len(results), "classes": dict(classes.most_common()),
            "estimated": len(estimated), "covered": len(covered),
            "median_unit_total_covered": float(np.median([r["unit_total"] for r in covered])) if covered else None,
            "median_label_share_covered": float(np.median([label_share(r) for r in covered])) if covered else None,
            "max_label_share_covered": float(label_share(best[0])) if best else None,
            "top_label_share": [{"feature": names[id(r)], "label_share": label_share(r), "unit_total": r["unit_total"],
                                 "class": r["class"]} for r in best[:10]]}


# ------------------------------------------------------------------------------------------------- cancellation

def _discover_chunk(relations: list[dict]) -> list[tuple[int, dict]]:
    kwargs = _STATE["kwargs"]
    scored = discover(_STATE["columns"], _STATE["design"], relations, discovery=kwargs["discovery"], mode=kwargs["mode"],
                      min_units=kwargs["min_units"])
    return [(0, item) for item in scored]


def cancellation(columns: dict, design: Design, names: list[str], *, unit_mode: str, top: int, bootstrap: int,
                 test_bootstrap: int, min_units: int, workers: int, seed: int = 0) -> dict:
    """Cancellation search: discovery units rank, held-out units confirm (see :mod:`phonolab.cancellation`)."""
    discovery, held_out = split_units(design.unit)
    relations = generate(names)
    kwargs = {"discovery": discovery, "mode": unit_mode, "min_units": min_units}
    scored = [item for _, item in _parallel(_discover_chunk, _chunks(relations, 64), columns, design, kwargs, workers)]
    selected = select(scored, top)
    confirmed = confirm(columns, design, selected, held_out=held_out, mode=unit_mode, bootstrap=bootstrap,
                        test_bootstrap=test_bootstrap, min_units=min_units, rng=np.random.default_rng(seed))
    in_held = np.isin(design.unit, list(held_out))
    for entry in confirmed["evaluated"]:
        # counterexamples: held-out units with the most extreme unit effect left in the relation
        values, present = evaluate(entry, columns, design.duration, entry.get("lambda"))
        effects = _unit_effects(np.where(present, values, 0.0), present & in_held, design)
        if len(effects) >= 3:
            e = np.asarray(list(effects.values()))
            mad = 1.4826 * float(np.median(np.abs(e - np.median(e)))) or float(np.std(e)) or 1.0
            ranked = sorted(effects.items(), key=lambda kv: -abs(kv[1] - np.median(e)))[:3]
            entry["extreme_units"] = [{"unit": u, "robust_z": float((v - np.median(e)) / mad)} for u, v in ranked]
    by_family = defaultdict(Counter)
    for item in scored:
        by_family[item["family"]][item["status"]] += 1
    confirmed["summary"].update({"relations": len(relations), "inputs": len(names), "discovery_units": len(discovery),
                                 "by_status_discovery": dict(Counter(item["status"] for item in scored).most_common()),
                                 "by_family_discovery": {k: dict(v) for k, v in sorted(by_family.items())}})
    confirmed["discovery"] = scored
    return confirmed


# ------------------------------------------------------------------------------------------------- analysis

def _columns_from(values: np.ndarray, states: np.ndarray, names: list[str], rows: np.ndarray) -> dict:
    return {name: (values[rows, j].copy(), states[rows, j] == PRESENT) for j, name in enumerate(names)}


def analyze(eventset: EventSet, *, context_table: ContextTable | None = None, unit_mode: str = "source_recording",
            bootstrap: int = 100, test_bootstrap: int = 199, top: int = 40, min_units: int = 12, workers: int = 1,
            seed: int = 0, cancel: bool = True, profiles: bool = True, progress: Callable | None = None) -> dict:
    """Every stage D analysis of the TRAIN event features (see the module docstring)."""
    clock, phases = time.time(), {}

    def phase(name, start):
        phases[name] = {"seconds": round(time.time() - start, 2), **_usage()}
        if progress:
            progress(name, phases[name])

    splits = {item.get("split") for item in eventset.meta}
    _refuse(splits)
    design, keep, evidence = design_for(eventset.meta, unit_mode)
    report = {"revision": STAGE_D_REVISION, "evidence": evidence, "rows": len(eventset.meta),
              "effect_size": EFFECT_SIZE, "min_coverage": MIN_COVERAGE, "min_units": min_units,
              "bootstrap": bootstrap, "test_bootstrap": test_bootstrap}
    if design is None:
        report["status"] = evidence["status"]
        return report
    rows = np.flatnonzero(keep)
    values, states = eventset.values[rows], eventset.states[rows]
    start = time.time()
    # coverage
    matrix = defaultdict(Counter)
    for unit, label in zip(design.unit, design.label):
        matrix[unit][label] += 1
    labels = sorted(set(design.label.tolist()))
    label_rows = {label: design.label == label for label in labels}
    feature_label = {name: {label: [float(np.mean(states[label_rows[label], j] == s)) for s in (PRESENT, ABSENT, UNMEASURABLE)]
                            for label in labels} for j, name in enumerate(eventset.names)}
    report["coverage"] = {"units": len(matrix), "labels": len(labels),
                          "unit_label": {u: dict(sorted(c.items())) for u, c in sorted(matrix.items())},
                          "labels_per_unit": {"min": min(len(c) for c in matrix.values()), "median": float(np.median([len(c) for c in matrix.values()])),
                                              "max": max(len(c) for c in matrix.values())},
                          "units_per_label": {label: sum(1 for c in matrix.values() if label in c) for label in labels},
                          "segments_per_label": {label: int(label_rows[label].sum()) for label in labels}}
    report["_feature_label_coverage"] = feature_label
    candidates = [name for name in eventset.names if not is_evidence(name)]
    report["evidence_only"] = [name for name in eventset.names if is_evidence(name)]
    phase("coverage", start)
    # decomposition: event features
    start = time.time()
    columns = _columns_from(eventset.values, eventset.states, eventset.names, rows)
    event_results = decompose_features(columns, design, candidates, unit_mode=unit_mode, bootstrap=bootstrap,
                                       test_bootstrap=test_bootstrap, min_units=min_units, workers=workers, seed=seed)
    report["events"] = {"summary": family_summary(event_results), "features": event_results}
    phase("decompose_events", start)
    # decomposition: aggregated descriptors (ContextTable, same TRAIN segments)
    if context_table is not None:
        start = time.time()
        index = {item.get("segment_id"): i for i, item in enumerate(context_table.meta)}
        ids = [str(s) for s in design.segment_id]
        missing = [s for s in ids if s not in index]
        if missing:
            report["aggregated"] = {"status": "NOT_ALIGNED", "missing_segments": len(missing)}
        else:
            take = np.asarray([index[s] for s in ids])
            agg_names = [name for name in context_table.names if not is_evidence(name)]
            agg_columns = {name: (context_table.values[take, j], context_table.states[take, j] == PRESENT)
                           for j, name in enumerate(context_table.names) if name in set(agg_names)}
            agg_results = decompose_features(agg_columns, design, agg_names, unit_mode=unit_mode, bootstrap=bootstrap,
                                             test_bootstrap=test_bootstrap, min_units=min_units, workers=workers, seed=seed)
            report["aggregated"] = {"summary": family_summary(agg_results), "features": agg_results,
                                    "evidence_only": [n for n in context_table.names if is_evidence(n)]}
        phase("decompose_aggregated", start)
    report["modes"] = mode_comparison(event_results, columns)
    covered = [name for name in candidates if event_results[name]["present_fraction"] >= MIN_COVERAGE]
    if profiles:
        start = time.time()
        idx = [eventset.names.index(name) for name in covered]
        report["unit_profiles"] = unit_profiles(values[:, idx], states[:, idx], covered, design)
        phase("unit_profiles", start)
        start = time.time()
        report["recurrent"] = recurrent_summary(eventset, design, keep)
        phase("recurrent_frequencies", start)
        start = time.time()
        report["labels"] = label_deviations(values[:, idx], states[:, idx], covered, design)
        phase("label_deviations", start)
    if cancel:
        start = time.time()
        inputs = [name for name in candidates if event_results[name]["present_fraction"] >= MIN_RELATION_COVERAGE]
        report["cancellation"] = cancellation(columns, design, inputs, unit_mode=unit_mode, top=top, bootstrap=bootstrap,
                                              test_bootstrap=test_bootstrap, min_units=min_units, workers=workers, seed=seed)
        report["cancellation"]["summary"]["min_input_coverage"] = MIN_RELATION_COVERAGE
        phase("cancellation", start)
    report["phases"] = phases
    report["total_seconds"] = round(time.time() - clock, 2)
    report["status"] = "DONE"
    return report


# ------------------------------------------------------------------------------------------------- output

def _write_csv(path: Path, header: list[str], rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def _feature_rows(results: dict):
    for name, r in sorted(results.items()):
        blocks = r.get("blocks") or {}
        test = r.get("within_unit_label_test") or {}

        def share(block):
            return (blocks.get(block) or {}).get("omega2")

        yield [name, r["class"], r.get("class_exploratory"), r.get("status"), r.get("rows"), r.get("units"), r.get("labels"),
               round(r["present_fraction"], 4), r.get("missing_labels"), r.get("coverage_biased"),
               r.get("unit_total"), (r.get("unit_total_ci95") or [None, None])[0], (r.get("unit_total_ci95") or [None, None])[1],
               share("unit"), (blocks.get("unit") or {}).get("identifiable"), share("label"), share("duration"), share("position"),
               share("prev"), share("next"), share("interaction"), (blocks.get("condition") or {}).get("identifiable"),
               r.get("label_marginal"), test.get("effect"), (test.get("effect_ci95") or [None, None])[0],
               (test.get("effect_ci95") or [None, None])[1], test.get("p_value"), r.get("within_unit_label_bh"),
               r.get("rank_unit_total"), r.get("rank_label")]


FEATURE_HEADER = ["feature", "class", "class_exploratory", "status", "rows", "units", "labels", "present_fraction",
                  "missing_labels", "coverage_biased", "unit_total", "unit_total_lo", "unit_total_hi", "unit_adjusted",
                  "unit_identifiable", "label", "duration", "position", "prev", "next", "interaction",
                  "condition_identifiable", "label_marginal", "within_label_effect", "within_label_lo", "within_label_hi",
                  "within_label_p", "within_label_bh", "rank_unit_total", "rank_label"]


def write_report(report: dict, output: str | Path) -> dict:
    """``summary.json`` plus CSV / JSON tables in ``output``; returns the paths written."""
    from .context import jsonable

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    paths = {}
    summary = {k: v for k, v in report.items() if not k.startswith("_") and k not in ("events", "aggregated", "unit_profiles",
                                                                                       "recurrent", "labels", "cancellation")}
    for key in ("events", "aggregated"):
        if key in report:
            summary[key] = report[key].get("summary", report[key])
    if "cancellation" in report:
        summary["cancellation"] = report["cancellation"]["summary"]
    if "recurrent" in report:
        summary["recurrent"] = {k: {kk: vv for kk, vv in v.items() if kk != "units"} for k, v in report["recurrent"].items()}
    if "unit_profiles" in report:
        counts = [(u["shared_count"], u["differentiating_count"]) for u in report["unit_profiles"].values()]
        summary["unit_profiles"] = {"units": len(counts), "shared_median": float(np.median([c[0] for c in counts])),
                                    "differentiating_median": float(np.median([c[1] for c in counts]))}
    if "labels" in report:
        summary["labels"] = {label: {k: v for k, v in item.items() if k != "top"} for label, item in report["labels"].items()}
    files = {"summary.json": summary, "unit_profiles.json": report.get("unit_profiles"), "recurrent.json": report.get("recurrent"),
             "labels.json": report.get("labels"), "modes.json": report.get("modes")}
    if "cancellation" in report:
        files["cancellation_held_out.json"] = {"summary": report["cancellation"]["summary"],
                                               "evaluated": report["cancellation"]["evaluated"]}
    for name, data in files.items():
        if data is not None:
            path = output / name
            path.write_text(json.dumps(jsonable(data), ensure_ascii=False, indent=1), encoding="utf-8")
            paths[name] = str(path)
    for key in ("events", "aggregated"):
        if key in report and "features" in report[key]:
            path = output / f"features_{key}.csv"
            _write_csv(path, FEATURE_HEADER, _feature_rows(report[key]["features"]))
            paths[path.name] = str(path)
    if "coverage" in report:
        labels = sorted(report["coverage"]["segments_per_label"])
        path = output / "coverage_unit_label.csv"
        _write_csv(path, ["unit", *labels], ([u, *[row.get(label, 0) for label in labels]]
                                             for u, row in report["coverage"]["unit_label"].items()))
        paths[path.name] = str(path)
        coverage = report.get("_feature_label_coverage") or {}
        path = output / "coverage_feature_label.csv"
        _write_csv(path, ["feature", "state", *labels],
                   ([name, state, *[round(per[label][k], 4) for label in labels]]
                    for name, per in coverage.items() for k, state in enumerate(("present", "absent", "unmeasurable"))))
        paths[path.name] = str(path)
    if "cancellation" in report:
        path = output / "cancellation_discovery.csv"
        _write_csv(path, ["relation", "family", "op", "status", "rows", "unit_total", "label", "gain", "retention", "lambda",
                          "rank_unit_total", "rank_label", "rank_gain", "rank_status"],
                   ([s["name"], s["family"], s["op"], s["status"], s.get("rows"), s.get("unit_share"), s.get("label_share"),
                     s.get("gain"), s.get("retention"), s.get("lambda"), s.get("rank_unit_share"), s.get("rank_label_share"),
                     s.get("rank_gain"), s.get("rank_status")] for s in report["cancellation"]["discovery"]))
        paths[path.name] = str(path)
    return paths


__all__ = ["STAGE_D_REVISION", "MIN_COVERAGE", "StageDError", "is_evidence", "EventSet", "collect_events", "design_for",
           "decompose_features", "unit_profiles", "recurrent_summary", "label_deviations", "mode_comparison",
           "cancellation", "analyze", "write_report"]
