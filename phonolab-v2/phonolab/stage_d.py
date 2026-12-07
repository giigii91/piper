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
import hashlib
import json
import math
import os
import time
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Callable, Sequence

import numpy as np
from scipy.stats import binomtest, spearmanr

from itertools import combinations

from .cancellation import confirm, discover, evaluate, rank_normal, select, split_units, _unit_effects
from .contrasts import analyze_contrasts, paths
from .coverage import CoverageRule, coverage_tables, selection_summary
from .harmonics import harmonic_analysis
from .phase_audit import phase_sensitivity, recording_sensitive_properties
from .context import ContextCorpus, ContextError, ContextTable, _mono, pcm_identity
from .dataset import read_audio
from .decompose import EFFECT_SIZE, UNIT_LABEL, Design, classify, decompose
from .events import EventCache, events_key, measure_events, parse_feature, segment_features
from .grammar import NOT_GENERATED, extend_chains, generate, se_name
from .measurement import MeasureConfig, analyze as analyze_signal
from .profiles import ProfileStore, recurrent_frequencies
from .surfaces import ABSENT, MODES, PRESENT, UNMEASURABLE

STAGE_D_REVISION = "D3"
#: share of TRAIN rows with a PRESENT value below which a property is LOW_COVERAGE (never "shared"/"stable")
MIN_COVERAGE = 0.5
EVIDENCE_TOKENS = ("coverage", "alive", "excluded", "unresolved", "padding", "reliab", "eligible", "_se", "_count")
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
    """Peak resident memory (MB) of this process and of its finished children. ``resource`` exists on POSIX only;
    on Windows the peak working set of this process comes from psutil and the children are not measured (None)."""
    try:
        import resource
    except ImportError:
        try:
            import psutil
            info = psutil.Process().memory_info()
            peak = getattr(info, "peak_wset", None) or info.rss
            return {"max_rss_mb": peak / 2 ** 20, "children_max_rss_mb": None}
        except Exception:
            return {"max_rss_mb": None, "children_max_rss_mb": None}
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


class EventSet:
    """Event features of the TRAIN segments, stored sparsely (no fixed feature list: every component, pair
    and correspondence the data give). Entries not stored are UNMEASURABLE; a ``rank`` / ``crank`` component
    feature above the interval's certain component count is ABSENT (:func:`phonolab.events.implied_absent`).

    ``rows``, ``cols``, ``values``, ``states``: one entry per stored (segment, feature)."""

    def __init__(self, names: list[str], rows: np.ndarray, cols: np.ndarray, values: np.ndarray, states: np.ndarray,
                 meta: list[dict], clusters: dict | None = None, stats: dict | None = None):
        self.names = list(names)
        self.rows = np.asarray(rows, dtype=np.int32)
        self.cols = np.asarray(cols, dtype=np.int32)
        self.values = np.asarray(values, dtype=np.float64)
        self.states = np.asarray(states, dtype=np.int8)
        self.meta = meta
        self.clusters = clusters or {}
        self.stats = stats or {}
        self._index = None
        self._position = {name: j for j, name in enumerate(self.names)}
        self._certain = None

    @property
    def shape(self) -> tuple[int, int]:
        return len(self.meta), len(self.names)

    def _build(self) -> None:
        order = np.argsort(self.cols, kind="stable")
        self._order = order
        self._offsets = np.searchsorted(self.cols[order], np.arange(len(self.names) + 1))
        self._index = True

    def raw(self, j: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Stored entries of column ``j``: (rows, values, states)."""
        if self._index is None:
            self._build()
        take = self._order[self._offsets[j]:self._offsets[j + 1]]
        return self.rows[take], self.values[take], self.states[take]

    def _certain_counts(self) -> dict:
        if self._certain is None:
            self._certain = {}
            for j, name in enumerate(self.names):
                if name.endswith(":certain_count"):
                    rows, values, states = self.raw(j)
                    column = np.full(len(self.meta), np.nan)
                    ok = states == PRESENT
                    column[rows[ok]] = values[ok]
                    self._certain[name.rsplit(":", 1)[0]] = column
        return self._certain

    def column(self, name: str) -> tuple[np.ndarray, np.ndarray]:
        """Dense (values, states) of one feature over every row (ABSENT implied where certain)."""
        from .events import parse_feature

        j = self._position[name]
        rows, values, states = self.raw(j)
        out_v = np.full(len(self.meta), np.nan)
        out_s = np.full(len(self.meta), UNMEASURABLE, dtype=np.int8)
        out_v[rows], out_s[rows] = values, states
        info = parse_feature(name)
        if info["kind"] == "component" and info["selector"] in ("rank", "crank"):
            counts = self._certain_counts().get(f"{info['mode']}:{info['resolution']}")
            if counts is not None:
                absent = (out_s == UNMEASURABLE) & np.isfinite(counts) & (counts < info["rank"])
                out_s[absent] = ABSENT
        return out_v, out_s

    def present_counts(self, row_mask: np.ndarray) -> np.ndarray:
        """PRESENT entries per feature among the rows in ``row_mask``."""
        keep = (self.states == PRESENT) & row_mask[self.rows] & np.isfinite(self.values)
        return np.bincount(self.cols[keep], minlength=len(self.names))

    def present_groups(self, row_mask: np.ndarray, groups: np.ndarray) -> np.ndarray:
        """Distinct ``groups`` (e.g. units) with a PRESENT entry, per feature, among ``row_mask`` rows."""
        keep = (self.states == PRESENT) & row_mask[self.rows] & np.isfinite(self.values)
        codes = np.unique(np.asarray(groups), return_inverse=True)[1]
        pairs = np.unique(self.cols[keep].astype(np.int64) * (codes.max() + 1) + codes[self.rows[keep]])
        return np.bincount((pairs // (codes.max() + 1)).astype(np.int64), minlength=len(self.names))

    def dense(self, names: list[str]) -> tuple[np.ndarray, np.ndarray]:
        """Dense (rows x names) values and states (for a bounded set of names)."""
        values = np.full((len(self.meta), len(names)), np.nan)
        states = np.full((len(self.meta), len(names)), UNMEASURABLE, dtype=np.int8)
        for k, name in enumerate(names):
            values[:, k], states[:, k] = self.column(name)
        return values, states

    def save(self, path: str | Path) -> None:
        arrays = {}
        keys = sorted(self.clusters)
        for i, key in enumerate(keys):
            rows = self.clusters[key]
            arrays[f"c{i}_data"] = np.concatenate([r["clusters"] for r in rows]) if rows else np.zeros((0, 4))
            arrays[f"c{i}_count"] = np.asarray([len(r["clusters"]) for r in rows], dtype=np.int64)
            arrays[f"c{i}_lobe"] = np.asarray([r["lobe_hz"] for r in rows])
            arrays[f"c{i}_alive"] = np.asarray([r["alive"] for r in rows], dtype=bool)
        np.savez_compressed(path, names=np.asarray(self.names), rows=self.rows, cols=self.cols, values=self.values,
                            states=self.states, meta=np.asarray(json.dumps(self.meta, ensure_ascii=False)),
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
            if "rows" not in data.files:
                raise StageDError(f"{path} is a dense D1 event set: collect the D2 events again")
            return cls([str(n) for n in data["names"]], data["rows"], data["cols"], data["values"], data["states"],
                       json.loads(str(data["meta"])), clusters, json.loads(str(data["stats"])))

    @classmethod
    def from_dense(cls, names: list[str], values: np.ndarray, states: np.ndarray, meta: list[dict],
                   clusters: dict | None = None, stats: dict | None = None) -> "EventSet":
        """From dense (rows x names) values and states (UNMEASURABLE entries are not stored)."""
        values, states = np.asarray(values, dtype=float), np.asarray(states, dtype=np.int8)
        r, c = np.nonzero(states != UNMEASURABLE)
        return cls(names, r, c, values[r, c], states[r, c], meta, clusters, stats)

    @classmethod
    def from_rows(cls, rows: list[dict], meta: list[dict], clusters: dict | None = None,
                  stats: dict | None = None) -> "EventSet":
        """From per-row ``{name: (state, value)}`` dicts (UNMEASURABLE entries are not stored)."""
        builder = EventBuilder()
        for row in rows:
            builder.add(row)
        return builder.finish(meta, clusters, stats)


class EventBuilder:
    """Incremental construction of an :class:`EventSet` (one row at a time, bounded memory per row)."""

    def __init__(self):
        self.position: dict[str, int] = {}
        self.parts: list[tuple] = []
        self.count = 0

    def add(self, row: dict) -> None:
        cols, states, values = [], [], []
        for name, (state, value) in row.items():
            if state == UNMEASURABLE:
                continue
            j = self.position.get(name)
            if j is None:
                j = self.position[name] = len(self.position)
            cols.append(j)
            states.append(state)
            values.append(value)
        self.parts.append((np.full(len(cols), self.count, dtype=np.int32), np.asarray(cols, dtype=np.int32),
                           np.asarray(values, dtype=np.float64), np.asarray(states, dtype=np.int8)))
        self.count += 1

    def finish(self, meta: list[dict], clusters: dict | None = None, stats: dict | None = None) -> EventSet:
        names = sorted(self.position)
        remap = np.empty(max(len(names), 1), dtype=np.int32)
        for new, name in enumerate(names):
            remap[self.position[name]] = new
        cat = (lambda k, dtype: np.concatenate([p[k] for p in self.parts]) if self.parts else np.zeros(0, dtype=dtype))  # noqa: E731
        cols = cat(1, np.int32)
        return EventSet(names, cat(0, np.int32), remap[cols] if len(cols) else cols, cat(2, np.float64),
                        cat(3, np.int8), meta, clusters, stats)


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
    builder, meta = EventBuilder(), []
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
            builder.add(row)
            item = segment.metadata()
            item["event_keys"] = {mode: keys[(segment.file, mode)] for mode in modes}
            meta.append(item)
    store.close()
    stats["sources"] = len(names_sorted)
    return builder.finish(meta, dict(clusters), dict(stats))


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
    coverage = result.get("label_coverage") or {}
    out["labels_covered"] = sum(1 for v in coverage.values() if v >= MIN_COVERAGE)
    out["label_coverage"] = {k: round(v, 4) for k, v in coverage.items()}
    return out


def _decompose_chunk(names: list[str]) -> list[tuple[str, dict]]:
    columns, design, kwargs = _STATE["columns"], _STATE["design"], dict(_STATE["kwargs"])
    seed = kwargs.pop("seed", 0)
    mask = kwargs.pop("mask", None)
    cache: dict = {}
    out = []
    for name in names:
        values, present = columns[name]
        if mask is not None:
            present = present & mask
        rng = np.random.default_rng([seed, zlib.crc32(name.encode())])
        result = decompose(values, present, design, rng=rng, cache=cache, population=mask, **kwargs)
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


_BLAS_THREAD_SYMBOLS = ("scipy_openblas_set_num_threads64_", "scipy_openblas_set_num_threads", "openblas_set_num_threads64_",
                        "openblas_set_num_threads", "MKL_Set_Num_Threads", "mkl_set_num_threads")
_BLAS_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def _blas_libraries() -> list[str]:
    """Shared BLAS libraries bundled with numpy / scipy wheels (numpy.libs, scipy.libs, numpy/.libs)."""
    import glob
    import site

    roots = set(site.getsitepackages() + [site.getusersitepackages()])
    roots |= {os.path.dirname(os.path.dirname(np.__file__))}
    found = []
    for root in roots:
        for folder in ("numpy.libs", "scipy.libs", os.path.join("numpy", ".libs"), os.path.join("scipy", ".libs")):
            found += [p for p in glob.glob(os.path.join(root, folder, "*")) if "openblas" in os.path.basename(p).lower()
                      or "mkl_rt" in os.path.basename(p).lower()]
    return sorted(set(found))


def limit_blas_threads(threads: int = 1) -> int:
    """One BLAS thread per worker process. N processes each running an N-thread OpenBLAS pool oversubscribe the CPU:
    on TRAIN the held-out decomposition of 89 aggregated descriptors took 1 670 s with 3-4 processes instead of ~30 s.
    Returns how many BLAS libraries were limited (0 when none was found: then only the environment applies)."""
    for name in _BLAS_ENV:
        os.environ[name] = str(threads)
    try:
        from threadpoolctl import threadpool_limits  # optional
        threadpool_limits(threads)
        return 1
    except Exception:
        pass
    import ctypes

    limited = 0
    for path in _blas_libraries():
        try:
            library = ctypes.CDLL(path)              # already loaded by numpy / scipy: the same handle
        except OSError:
            continue
        for symbol in _BLAS_THREAD_SYMBOLS:
            function = getattr(library, symbol, None)
            if function is not None:
                function(ctypes.c_int(threads))
                limited += 1
    return limited


def _worker_init(columns, design, kwargs):
    limit_blas_threads(1)
    if columns is not None:
        _init(columns, design, kwargs)


def _parallel(function, chunks, columns, design, kwargs, workers):
    """Chunks in worker processes; the (large) columns are inherited copy-on-write (fork), not pickled. Each worker
    runs with one BLAS thread (:func:`limit_blas_threads`); with spawn, the environment set before the pool starts
    reaches the children before they import numpy."""
    _init(columns, design, kwargs)
    if workers > 1 and len(chunks) > 1:
        import multiprocessing

        saved = {name: os.environ.get(name) for name in _BLAS_ENV}
        os.environ.update({name: "1" for name in _BLAS_ENV})
        try:
            try:
                context = multiprocessing.get_context("fork")
            except ValueError:                       # platforms without fork (Windows): spawn, pickled initialisation
                with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"),
                                         initializer=_worker_init, initargs=(columns, design, kwargs)) as pool:
                    return [item for part in pool.map(function, chunks) for item in part]
            with ProcessPoolExecutor(workers, mp_context=context, initializer=_worker_init,
                                     initargs=(None, None, None)) as pool:
                return [item for part in pool.map(function, chunks) for item in part]
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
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
                       test_bootstrap: int, min_units: int, workers: int, seed: int = 0, mask: np.ndarray | None = None,
                       within_test: bool = True) -> dict:
    """Decomposition (rows in ``mask`` only), BH over the within-unit label tests, class and coverage flags.

    Coverage is judged per label, not by one global threshold: a property is LOW_COVERAGE only when fewer
    than two labels have it PRESENT in at least :data:`MIN_COVERAGE` of their rows (phonemes cannot be
    compared); ``coverage_biased`` flags a presence that itself depends on the label."""
    kwargs = {"mode": unit_mode, "bootstrap": bootstrap, "within_test": within_test, "test_bootstrap": test_bootstrap,
              "min_units": min_units, "seed": seed, "mask": mask}
    # features with the same rows share their projectors inside a chunk (the cache of _decompose_chunk): group
    # them before chunking. Each feature's bootstrap seed depends on its name only, so the order changes no result.
    def rows_key(name):
        values, present = columns[name]
        rows_used = present & np.isfinite(values) if mask is None else present & mask & np.isfinite(values)
        return hashlib.sha1(np.packbits(rows_used).tobytes()).hexdigest()

    ordered = sorted(names, key=lambda n: (rows_key(n), n))
    results = dict(_parallel(_decompose_chunk, _chunks(ordered, 16), columns, design, kwargs, workers))
    results = {name: results[name] for name in names}
    p_values = {name: (r.get("within_unit_label_test") or {}).get("p_value") for name, r in results.items()
                if (r.get("within_unit_label_test") or {}).get("status") == "TESTED"}
    passed = _bh(p_values)
    rows = np.ones(len(design), dtype=bool) if mask is None else mask
    n = int(rows.sum())
    for name, result in results.items():
        result["present_fraction"] = float((columns[name][1] & rows).sum()) / n if n else 0.0
        result["within_unit_label_bh"] = name in passed
        label_dependent = (name in passed) if name in p_values else (None if not within_test else None)
        cls = classify(result, effect_size=EFFECT_SIZE, label_dependent=label_dependent)
        if not within_test and cls != "INSUFFICIENT":
            cls = "POINT_ESTIMATE_ONLY"
        result["class_exploratory"] = cls
        result["class"] = ("LOW_COVERAGE" if (result.get("labels_covered", 0) < 2 and cls not in ("INSUFFICIENT",))
                           else cls)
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

def family_of(name: str) -> str:
    """Family of a feature: kind and property (``component:f``, ``pair:lr``, ``cross:lf``, ``band``, ...)."""
    info = parse_feature(name)
    if info["kind"] == "band":
        return "band"
    return f"{info['kind']}:{info['property']}"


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


def _label_share(r: dict) -> float:
    return (r.get("blocks", {}).get("label") or {}).get("omega2") or 0.0


def family_summary(results: dict, *, by_family: bool = False) -> dict:
    classes = Counter(r["class"] for r in results.values())
    estimated = [(n, r) for n, r in results.items() if r.get("status") == "ESTIMATED"]
    covered = [(n, r) for n, r in estimated if r["class"] != "LOW_COVERAGE"]
    best = sorted(covered, key=lambda item: (-_label_share(item[1]), item[0]))
    out = {"features": len(results), "classes": dict(classes.most_common()),
           "estimated": len(estimated), "covered": len(covered),
           "median_unit_total_covered": float(np.median([r["unit_total"] for _, r in covered])) if covered else None,
           "median_label_share_covered": float(np.median([_label_share(r) for _, r in covered])) if covered else None,
           "max_label_share_covered": float(_label_share(best[0][1])) if best else None,
           "top_label_share": [{"feature": n, "label_share": _label_share(r), "unit_total": r["unit_total"],
                                "class": r["class"]} for n, r in best[:10]]}
    if by_family:
        groups = defaultdict(list)
        for n, r in results.items():
            groups[family_of(n)].append(r)
        out["by_family"] = {f: {"features": len(rs), "classes": dict(Counter(r["class"] for r in rs).most_common()),
                                "max_label_share": max((_label_share(r) for r in rs if r.get("status") == "ESTIMATED"),
                                                       default=None)}
                            for f, rs in sorted(groups.items())}
    return out


def presence_exclusivity(eventset: "EventSet", names: list[str], design: Design, keep: np.ndarray, mask: np.ndarray, *,
                         min_evidence: int = 5, top: int = 10) -> dict:
    """Per label: properties whose *presence* is specific to it (discovery rows only). Evidence = PRESENT or
    ABSENT (UNMEASURABLE is not evidence of absence). Presence rate in the label vs every other label with
    enough evidence; two-sided binomial test of the label's presences against the pooled rate of the other
    labels, BH over the properties of each label."""
    rows_all = np.flatnonzero(keep)
    labels = design.label
    out = defaultdict(list)
    p_by_label = defaultdict(dict)
    stats = {}
    for name in names:
        values, states = eventset.column(name)
        s = states[rows_all][mask]
        lab = labels[mask]
        evidence = s != UNMEASURABLE
        if not (s == ABSENT).any():
            continue
        rates = {}
        for label in set(lab[evidence].tolist()):
            sel = evidence & (lab == label)
            if sel.sum() >= min_evidence:
                rates[label] = (int((s[sel] == PRESENT).sum()), int(sel.sum()))
        if len(rates) < 2:
            continue
        for label, (k, n) in rates.items():
            others = [(kk, nn) for ll, (kk, nn) in rates.items() if ll != label]
            pooled = sum(kk for kk, _ in others) / sum(nn for _, nn in others)
            margin = k / n - max(kk / nn for kk, nn in others)
            if margin <= 0 or pooled >= 1:
                continue
            p = binomtest(k, n, max(pooled, 1 / (2 * sum(nn for _, nn in others)))).pvalue
            p_by_label[label][name] = p
            stats[(label, name)] = {"feature": name, "rate": k / n, "evidence": n, "best_other_rate": k / n - margin,
                                    "pooled_other_rate": pooled, "margin": margin, "p_value": float(p)}
    for label, ps in p_by_label.items():
        passed = _bh(ps)
        ranked = sorted(passed, key=lambda name: (-stats[(label, name)]["margin"], name))
        out[label] = [stats[(label, name)] for name in ranked[:top]]
    return {"labels": {label: {"tested": len(p_by_label[label]), "bh": len(_bh(p_by_label[label])), "top": out[label]}
                       for label in sorted(p_by_label)}}


# ------------------------------------------------------------------------------------------------- cancellation

def _discover_chunk(relations: list[dict]) -> list[tuple[int, dict]]:
    kwargs = _STATE["kwargs"]
    scored = discover(_STATE["columns"], _STATE["design"], relations, discovery=kwargs["discovery"], mode=kwargs["mode"],
                      min_units=kwargs["min_units"])
    return [(0, item) for item in scored]


def _effects_chunk(names: list[str]) -> list[tuple[str, dict]]:
    columns, design, mask = _STATE["columns"], _STATE["design"], _STATE["kwargs"]["mask"]
    out = []
    for name in names:
        values, present = columns[name]
        rows = present & mask & np.isfinite(values)
        out.append((name, _unit_effects(np.where(rows, values, 0.0), rows, design) if rows.sum() >= 5 else {}))
    return out


def _priority(relation: dict, effects: dict, label_share: dict) -> float:
    """Search priority (discovery only): for cancellation, the largest |correlation| of the unit effects of
    the cancelled inputs with the other inputs (a common unit factor can cancel); for chains and
    interactions (distinctiveness), the largest discovery label share of the inputs."""
    if relation["op"] in ("chain", "interaction"):
        return max(label_share.get(name, 0.0) for name in relation["inputs"])
    best = 0.0
    for a, b in combinations(relation["inputs"], 2):
        ea, eb = effects.get(a) or {}, effects.get(b) or {}
        common = sorted(set(ea) & set(eb))
        if len(common) < 5:
            continue
        x, y = np.array([ea[u] for u in common]), np.array([eb[u] for u in common])
        if np.std(x) > 0 and np.std(y) > 0:
            best = max(best, abs(float(np.corrcoef(x, y)[0, 1])))
    return best


def cancellation(columns: dict, design: Design, names: list[str], *, unit_mode: str, top: int, bootstrap: int,
                 test_bootstrap: int, min_units: int, workers: int, seed: int = 0, discovery: set | None = None,
                 held_out: set | None = None, budget: int = 6000, exploration: float = 0.1,
                 label_share: dict | None = None, independence: str = "INDEPENDENT", progress: Callable | None = None,
                 family_floor: float = 0.3, sensitive: set | None = None, lambda_bootstrap: int = 200) -> dict:
    """Cancellation search (see :mod:`phonolab.cancellation`): typed relations (:mod:`phonolab.grammar`),
    prioritised on discovery units, at most ``budget`` evaluated (a share ``exploration`` drawn at random from
    the lower priorities so no region stays unexplored), event chains extended progressively, affinely
    equivalent relations removed, the selected ones re-estimated on held-out units. The ledger lists what
    was generated, evaluated and left unevaluated per family."""
    if discovery is None or held_out is None:
        discovery, held_out = split_units(design.unit)
    in_disc = np.isin(design.unit, list(discovery))
    relations = generate(names)
    generated = Counter(r["family"] for r in relations)
    _init(columns, design, {"mask": in_disc})
    inputs = sorted({name for r in relations for name in r["inputs"]})
    effects = dict(_parallel(_effects_chunk, _chunks(inputs, 64), columns, design, {"mask": in_disc}, workers))
    label_share = label_share or {}
    for r in relations:
        r["priority"] = _priority(r, effects, label_share)
    relations.sort(key=lambda r: (-r["priority"], r["name"]))
    exploit = int(round(budget * (1 - exploration)))
    # every family keeps a floor of its own best relations (a family is never dropped because its first
    # combinations were poor; requirement 33), the rest of the budget follows the global priority
    families = sorted(generated)
    floor = max(1, int(budget * family_floor / max(len(families), 1))) if families else 0
    taken, per_family = set(), Counter()
    chosen = []
    for r in relations:
        if per_family[r["family"]] < floor and len(chosen) < exploit:
            chosen.append(r)
            taken.add(r["name"])
            per_family[r["family"]] += 1
    for r in relations:
        if len(chosen) >= exploit:
            break
        if r["name"] not in taken:
            chosen.append(r)
            taken.add(r["name"])
    rest = [r for r in relations if r["name"] not in taken]
    rng = np.random.default_rng([seed, 7])
    explore = [rest[i] for i in sorted(rng.choice(len(rest), min(len(rest), budget - exploit), replace=False))] if rest else []
    for r in explore:
        r["explored"] = True
    chosen = chosen + explore
    kwargs = {"discovery": discovery, "mode": unit_mode, "min_units": min_units}
    scored = [item for _, item in _parallel(_discover_chunk, _chunks(chosen, 32), columns, design, kwargs, workers)]
    if progress:
        progress("cancellation_round1", {"relations": len(chosen)})
    # progressive event chains: extend the most distinctive chains by one event
    chains = sorted((s for s in scored if s["op"] == "chain" and s.get("label_share") is not None),
                    key=lambda s: (-s["label_share"], s["name"]))[:50]
    extended = [r for r in extend_chains(chains, set(columns)) if r["name"] not in {s["name"] for s in scored}]
    for r in extended:
        r["priority"] = None
    if extended:
        scored += [item for _, item in _parallel(_discover_chunk, _chunks(extended, 32), columns, design, kwargs, workers)]
    # equivalent expressions (affinely identical discovery values): keep the first in priority order
    seen = {}
    for item in scored:
        key = item.get("fingerprint")
        if key is None:
            continue
        if key in seen:
            item["status_before_equivalence"] = item["status"]
            item["status"] = "EQUIVALENT"
            item["equivalent_to"] = seen[key]
        else:
            seen[key] = item["name"]
    if sensitive:
        for item in scored:
            if item["status"] == "CANDIDATE" or item.get("path") == "NATIVE_STABILITY":
                bad = [n for n in item["inputs"] if n.rsplit(":", 1)[-1] in sensitive]
                if bad:
                    item["status_before_sensitivity"] = item["status"]
                    item["status"], item["path"] = "RECORDING_SENSITIVE", None
                    item["reason"] = f"phase inputs sensitive to polarity / time origin: {bad}"
    held_fraction = len(held_out) / max(len(discovery), 1)
    selected = select(scored, top, held_fraction=held_fraction, min_units=min_units)
    confirmed = confirm(columns, design, selected, held_out=held_out, mode=unit_mode, bootstrap=bootstrap,
                        test_bootstrap=test_bootstrap, min_units=min_units, rng=np.random.default_rng(seed),
                        independence=independence)
    in_held = np.isin(design.unit, list(held_out))
    for entry in confirmed["evaluated"]:
        # counterexamples: held-out units with the most extreme unit effect left in the relation
        values, present = evaluate(entry, columns, design.duration, entry.get("lambda"))
        effects_left = _unit_effects(np.where(present, values, 0.0), present & in_held, design)
        if len(effects_left) >= 3:
            e = np.asarray(list(effects_left.values()))
            mad = 1.4826 * float(np.median(np.abs(e - np.median(e)))) or float(np.std(e)) or 1.0
            ranked = sorted(effects_left.items(), key=lambda kv: -abs(kv[1] - np.median(e)))[:3]
            entry["extreme_units"] = [{"unit": u, "robust_z": float((v - np.median(e)) / mad)} for u, v in ranked]
    # requirement 25: estimators of every fitted coefficient of the selected relations (discovery rows;
    # held-out rows reported apart, exploratory)
    from .inference import lambda_audit

    audits = []
    for item in selected:
        if item["op"] not in ("power", "lin"):
            continue
        a_name, b_name = item["inputs"]
        both = columns[a_name][1] & columns[b_name][1]
        entry = {"relation": item["name"], "lambda_used": item.get("lambda")}
        for part, mask in (("discovery", in_disc), ("held_out", in_held)):
            entry[part] = lambda_audit(columns[a_name][0], columns[b_name][0], both & mask, design,
                                       log=item["op"] == "power", reference=1000.0 if item["op"] == "power" else 1.0,
                                       bootstrap=lambda_bootstrap, rng=np.random.default_rng([seed, 25]), min_units=min_units)
        audits.append(entry)
    confirmed["lambda_audit"] = audits
    evaluated = Counter(item["family"] for item in scored)
    by_family = defaultdict(Counter)
    for item in scored:
        by_family[item["family"]][item["status"]] += 1
    reasons = Counter()
    for item in scored:
        for reason, count in ((item.get("stability") or {}).get("refused") or {}).items():
            reasons[reason] += count
    extremes = Counter()
    for item in scored:
        for kind, count in ((item.get("extremes") or {}).get("by_kind") or {}).items():
            extremes[kind] += count
    confirmed["summary"].update({
        "relations_generated": len(relations), "relations_evaluated": len(scored), "inputs": len(names),
        "discovery_units": len(discovery), "budget": budget, "exploration_share": exploration,
        "explored_at_random": len(explore), "chains_extended": len(extended),
        "by_status_discovery": dict(Counter(item["status"] for item in scored).most_common()),
        "by_family_discovery": {k: dict(v) for k, v in sorted(by_family.items())},
        "rows_refused_by_reason": dict(reasons), "extremes_by_kind": dict(extremes)})
    not_evaluated = defaultdict(list)
    for r in rest:
        if not r.get("explored"):
            not_evaluated[r["family"]].append(r["priority"])
    confirmed["ledger"] = {"generated_by_family": dict(generated), "evaluated_by_family": dict(evaluated),
                           "not_evaluated_by_family": {f: len(not_evaluated.get(f, [])) for f in generated},
                           "not_evaluated_max_priority_by_family": {f: (max(v) if v else None) for f, v in not_evaluated.items()},
                           "family_floor": floor,
                           "held_out_testability": {
                               "held_fraction": held_fraction,
                               "rule": "discovery units x held_fraction >= min_units, for the relation's units and for its units "
                                       "with >= 2 labels (judged on discovery only)",
                               "untestable_candidates": sum(1 for s in scored if s.get("held_out_untestable") and s["status"] == "CANDIDATE"),
                               "untestable_native": sum(1 for s in scored if s.get("held_out_untestable") and s.get("path") == "NATIVE_STABILITY"
                                                        and s["status"] != "CANDIDATE"),
                               "note": "not given a held-out slot: untestable here is not evidence against the relation"},
                           "selection_multiplicity": {"evaluated_in_discovery": len(scored), "selected_for_held_out": len(selected),
                                                      "control": "held-out decisions are BH-corrected over the selected relations; "
                                                                 "discovery ranks are never p-values"},
                           "not_generated_families": NOT_GENERATED,
                           "note": "not evaluated = below the budget's priority line and not drawn by the exploration; "
                                   "deprioritised is not proven useless"}
    confirmed["discovery"] = scored
    return confirmed


# ------------------------------------------------------------------------------------------------- analysis

def eventset_digest(eventset: "EventSet") -> str:
    """Identity of an event set (names, entries, values, metadata) for the analysis checkpoint key."""
    import hashlib

    h = hashlib.sha256()
    h.update(json.dumps(eventset.names).encode())
    for array in (eventset.rows, eventset.cols, eventset.values, eventset.states):
        h.update(np.ascontiguousarray(array).tobytes())
    h.update(json.dumps([item.get("segment_id") for item in eventset.meta]).encode())
    return h.hexdigest()


class Checkpoint:
    """Phase results of one analysis (requirement 33): stored per phase under a key made of the revision,
    the event set digest and every parameter, so a RESUME never reuses a result computed differently.
    ``directory=None`` disables it. Files are written atomically (temporary name, then rename)."""

    def __init__(self, directory, material: dict):
        import hashlib

        self.directory = None if directory is None else Path(directory)
        self.key = hashlib.sha256(json.dumps(material, sort_keys=True, default=str).encode()).hexdigest()[:20]
        if self.directory is not None:
            self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, name: str) -> Path:
        return self.directory / f"{self.key}-{name}.pkl"

    def load(self, name: str):
        import pickle

        if self.directory is None or not self._path(name).exists():
            return None
        with open(self._path(name), "rb") as handle:
            return pickle.load(handle)

    def save(self, name: str, value) -> None:
        import os
        import pickle

        if self.directory is None:
            return
        tmp = self._path(name).with_suffix(".tmp")
        with open(tmp, "wb") as handle:
            pickle.dump(value, handle, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, self._path(name))


ANALYSIS_DEFAULTS = {"bootstrap_budget": 1500, "relation_budget": 6000, "exploration": 0.1, "held_out_features": 200}
#: the held-out units of the D1 run (e0d6401) were seen and the method was changed afterwards
HELD_OUT_INDEPENDENCE = ("COMPROMISED: these held-out units were seen in the D1 analysis (e0d6401) before the method "
                         "was changed; they are not an independent confirmation (a one-time validation on unused "
                         "units / VALIDATION is planned, see docs/ARHITECTURA-INVARIANTI.md)")


def _columns(eventset: EventSet, names: list[str], rows: np.ndarray) -> dict:
    out = {}
    for name in names:
        values, states = eventset.column(name)
        out[name] = (values[rows], states[rows] == PRESENT)
    return out


def analyze(eventset: EventSet, *, context_table: ContextTable | None = None, unit_mode: str = "source_recording",
            bootstrap: int = 100, test_bootstrap: int = 199, top: int = 40, min_units: int = 12, workers: int = 1,
            seed: int = 0, cancel: bool = True, profiles: bool = True, progress: Callable | None = None,
            bootstrap_budget: int | None = None, relation_budget: int | None = None, exploration: float | None = None,
            held_out_features: int | None = None, held_out_independence: str = HELD_OUT_INDEPENDENCE,
            checkpoint: str | Path | None = None, coverage_rule: "CoverageRule | None" = None,
            harmonic_rounds: int = 20) -> dict:
    """Every stage D analysis of the TRAIN event features (see the module docstring).

    Protocol: the units are split into discovery / held-out *first*; every selection (eligibility, budgets,
    priorities, coefficients, relations) uses the discovery units only; held-out results are reported apart
    (with their independence status)."""
    clock, phases = time.time(), {}
    bootstrap_budget = ANALYSIS_DEFAULTS["bootstrap_budget"] if bootstrap_budget is None else bootstrap_budget
    relation_budget = ANALYSIS_DEFAULTS["relation_budget"] if relation_budget is None else relation_budget
    exploration = ANALYSIS_DEFAULTS["exploration"] if exploration is None else exploration
    held_out_features = ANALYSIS_DEFAULTS["held_out_features"] if held_out_features is None else held_out_features

    def phase(name, start):
        phases[name] = {"seconds": round(time.time() - start, 2), **_usage()}
        if progress:
            progress(name, phases[name])

    store = Checkpoint(checkpoint, {"revision": STAGE_D_REVISION, "events": eventset_digest(eventset),
                                    "context": None if context_table is None else len(context_table.names),
                                    "unit_mode": unit_mode, "bootstrap": bootstrap, "test_bootstrap": test_bootstrap,
                                    "top": top, "min_units": min_units, "seed": seed, "bootstrap_budget": bootstrap_budget,
                                    "relation_budget": relation_budget, "exploration": exploration,
                                    "held_out_features": held_out_features, "harmonic_rounds": harmonic_rounds,
                                    "coverage_rule": (coverage_rule or CoverageRule()).__dict__})

    def cached(name, compute):
        """RESUME: a phase whose inputs and parameters are unchanged is loaded from the checkpoint."""
        hit = store.load(name)
        if hit is not None:
            phases[f"{name}_resumed"] = {"seconds": 0.0}
            return hit
        value = compute()
        store.save(name, value)
        return value

    splits = {item.get("split") for item in eventset.meta}
    _refuse(splits)
    design, keep, evidence = design_for(eventset.meta, unit_mode)
    report = {"revision": STAGE_D_REVISION, "evidence": evidence, "rows": len(eventset.meta),
              "effect_size": EFFECT_SIZE, "min_coverage_per_label": MIN_COVERAGE, "min_units": min_units,
              "bootstrap": bootstrap, "test_bootstrap": test_bootstrap, "bootstrap_budget": bootstrap_budget,
              "relation_budget": relation_budget, "exploration": exploration,
              "checkpoint": None if checkpoint is None else str(checkpoint)}
    if design is None:
        report["status"] = evidence["status"]
        return report
    rows = np.flatnonzero(keep)
    start = time.time()
    # 1. split first (deterministic, by unit id): nothing below looks at held-out values for any selection
    discovery, held_out = split_units(design.unit)
    in_disc = np.isin(design.unit, list(discovery))
    in_held = ~in_disc
    report["protocol"] = {"discovery_units": len(discovery), "held_out_units": len(held_out),
                          "discovery_rows": int(in_disc.sum()), "held_out_rows": int(in_held.sum()),
                          "split": "sha256(salt:unit) < 1/3 -> held-out", "held_out_independence": held_out_independence,
                          "selection_uses": "discovery units only"}
    # 2. coverage: unit x label (descriptive), feature presence per label (discovery rows)
    matrix = defaultdict(Counter)
    for unit, label in zip(design.unit, design.label):
        matrix[unit][label] += 1
    labels = sorted(set(design.label.tolist()))
    report["coverage"] = {"units": len(matrix), "labels": len(labels),
                          "unit_label": {u: dict(sorted(c.items())) for u, c in sorted(matrix.items())},
                          "labels_per_unit": {"min": min(len(c) for c in matrix.values()), "median": float(np.median([len(c) for c in matrix.values()])),
                                              "max": max(len(c) for c in matrix.values())},
                          "units_per_label": {label: sum(1 for c in matrix.values() if label in c) for label in labels},
                          "segments_per_label": {label: int((design.label == label).sum()) for label in labels}}
    row_of = np.full(len(eventset.meta), -1)
    row_of[rows] = np.arange(len(rows))
    disc_mask_all = np.zeros(len(eventset.meta), dtype=bool)
    disc_mask_all[rows[in_disc]] = True
    units_all = np.full(len(eventset.meta), "", dtype=object)
    units_all[rows] = design.unit
    present_units = eventset.present_groups(disc_mask_all, units_all.astype(str))
    present_rows = eventset.present_counts(disc_mask_all)
    evidence_names = [name for name in eventset.names if is_evidence(name)]
    candidates = [name for name in eventset.names if not is_evidence(name)]
    position = {name: j for j, name in enumerate(eventset.names)}
    eligible = [name for name in candidates if present_units[position[name]] >= min_units]
    insufficient = [name for name in candidates if present_units[position[name]] < min_units]
    stored = Counter(family_of(name) for name in eventset.names)
    ledger = {"features_stored": len(eventset.names), "entries_stored": int(len(eventset.values)),
              "evidence_features": len(evidence_names), "candidate_features": len(candidates),
              "eligible_discovery": len(eligible), "insufficient_discovery": len(insufficient),
              "eligibility_rule": f"PRESENT in >= {min_units} discovery units",
              "stored_by_family": dict(sorted(stored.items())),
              "eligible_by_family": dict(sorted(Counter(family_of(n) for n in eligible).items())),
              "max_rank_stored": max((parse_feature(n)["rank"] or 0 for n in eventset.names), default=0),
              "max_rank_eligible": max((parse_feature(n)["rank"] or 0 for n in eligible), default=0),
              "rows_present_median_eligible": float(np.median([present_rows[position[n]] for n in eligible])) if eligible else None}
    # per-unit coverage by family (all TRAIN rows: descriptive, no selection)
    per_unit = defaultdict(Counter)
    keep_rows = eventset.rows
    ok = (eventset.states == PRESENT) & keep[keep_rows]
    fam_of_col = np.asarray([family_of(name).split(":")[0] for name in eventset.names])
    for unit_code, fam in zip(units_all[keep_rows[ok]], fam_of_col[eventset.cols[ok]]):
        per_unit[unit_code][fam] += 1
    seg_per_unit = Counter(design.unit.tolist())
    report["coverage"]["entries_per_segment_by_unit_and_kind"] = {
        u: {f: round(c / seg_per_unit[u], 2) for f, c in sorted(per_unit[u].items())} for u in sorted(per_unit)}
    report["evidence_only"] = evidence_names
    # requirement 27: PRESENT / ABSENT / UNMEASURABLE / EXCLUDED rates per family x label, unit, condition,
    # duration bin (discovery population), per eligible feature x label, and the selection effects
    rule = coverage_rule or CoverageRule()
    report["coverage_rates"] = cached("coverage_rates", lambda: coverage_tables(
        eventset, candidates, rows, design, in_disc, rule=rule, per_feature_labels=eligible))
    report["coverage_rates"]["selection_summary"] = selection_summary(report["coverage_rates"]["selection"])
    phase("coverage", start)
    # requirement 30: phase properties that move with polarity / time origin are never rewarded
    start = time.time()
    report["phase_sensitivity"] = cached("phase_sensitivity", phase_sensitivity)
    sensitive = recording_sensitive_properties(report["phase_sensitivity"])
    report["recording_sensitive_properties"] = sorted(sensitive)
    phase("phase_sensitivity", start)
    # 3. decomposition on discovery: point estimates for every eligible feature
    start = time.time()
    columns = _columns(eventset, eligible, rows)
    point = cached("point", lambda: decompose_features(columns, design, eligible, unit_mode=unit_mode, bootstrap=0,
                                                       test_bootstrap=0, min_units=min_units, workers=workers, seed=seed,
                                                       mask=in_disc, within_test=False))
    phase("decompose_events_point", start)
    # 4. bootstrap + within-unit test on discovery for the budget (priority: largest share, discovery only)
    start = time.time()
    estimated = [n for n in eligible if point[n].get("status") == "ESTIMATED"]
    ranked = sorted(estimated, key=lambda n: (-max(_label_share(point[n]), point[n].get("unit_total") or 0.0), n))
    deep = ranked[:bootstrap_budget]
    deep_results = cached("deep", lambda: decompose_features(columns, design, deep, unit_mode=unit_mode, bootstrap=bootstrap,
                                                             test_bootstrap=test_bootstrap, min_units=min_units,
                                                             workers=workers, seed=seed, mask=in_disc))
    event_results = {**point, **deep_results}
    ledger.update(point_estimated=len(point), estimated=len(estimated), bootstrapped=len(deep),
                  not_bootstrapped_budget=len(estimated) - len(deep),
                  bootstrap_priority="max(label share, unit share) of the discovery point estimate")
    report["events"] = {"summary": family_summary(event_results, by_family=True),
                        "summary_bootstrapped": family_summary(deep_results, by_family=True),
                        "features": event_results}
    phase("decompose_events_discovery", start)
    # 5. held-out re-estimation of features chosen on discovery (separate, not independent: see protocol)
    start = time.time()
    rewarded = [n for n in deep if n.rsplit(":", 1)[-1] not in sensitive]
    label_like = sorted((n for n in rewarded if deep_results[n]["class"] in ("LABEL", "UNIT_AND_LABEL")),
                        key=lambda n: (-_label_share(deep_results[n]), n))
    unit_like = sorted((n for n in rewarded if deep_results[n]["class"] == "UNIT"),
                       key=lambda n: (-(deep_results[n].get("unit_total") or 0.0), n))
    chosen = label_like[:max(0, held_out_features - min(len(unit_like), held_out_features // 4))]
    chosen += unit_like[:held_out_features - len(chosen)]
    held = cached("held", lambda: decompose_features(columns, design, chosen, unit_mode=unit_mode, bootstrap=bootstrap,
                                                     test_bootstrap=test_bootstrap, min_units=min_units, workers=workers,
                                                     seed=seed + 1, mask=in_held))
    agree = Counter(f"{deep_results[n]['class']}->{held[n]['class']}" for n in chosen)
    report["events_held_out"] = {"independence": held_out_independence, "features": held,
                                 "class_transitions": dict(agree.most_common()), "selected_on_discovery": len(chosen)}
    phase("decompose_events_held_out", start)
    # 6. aggregated descriptors (ContextTable, same TRAIN segments): discovery, then held-out of the same names
    agg_columns: dict = {}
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
            agg_results = cached("aggregated", lambda: decompose_features(
                agg_columns, design, agg_names, unit_mode=unit_mode, bootstrap=bootstrap, test_bootstrap=test_bootstrap,
                min_units=min_units, workers=workers, seed=seed, mask=in_disc))
            # held-out re-estimation of the aggregated descriptors classified LABEL on discovery (NATIVE path)
            agg_native = sorted(n for n in agg_names if agg_results[n].get("class") == "LABEL")
            agg_held = cached("aggregated_held", lambda: decompose_features(
                agg_columns, design, agg_native, unit_mode=unit_mode, bootstrap=bootstrap, test_bootstrap=test_bootstrap,
                min_units=min_units, workers=workers, seed=seed + 1, mask=in_held))
            report["aggregated"] = {"summary": family_summary(agg_results), "features": agg_results,
                                    "evidence_only": [n for n in context_table.names if is_evidence(n)],
                                    "held_out": {"independence": held_out_independence, "features": agg_held,
                                                 "selected_on_discovery": len(agg_native),
                                                 "class_transitions": dict(Counter(
                                                     f"LABEL->{agg_held[n]['class']}" for n in agg_native).most_common())}}
        phase("decompose_aggregated", start)
    report["modes"] = mode_comparison(event_results, columns)
    # 7. profiles, recurrent frequencies, label deviations, presence exclusivity (discovery-chosen features)
    covered = [n for n in deep if deep_results[n]["class"] != "LOW_COVERAGE"]
    if profiles:
        start = time.time()
        values, states = eventset.dense(covered)
        values, states = values[rows], states[rows]
        report["unit_profiles"] = unit_profiles(values, states, covered, design)
        phase("unit_profiles", start)
        start = time.time()
        report["recurrent"] = recurrent_summary(eventset, design, keep)
        phase("recurrent_frequencies", start)
        start = time.time()
        report["labels"] = label_deviations(values[in_disc], states[in_disc], covered, design.subset(np.flatnonzero(in_disc)))
        phase("label_deviations", start)
        start = time.time()
        # every candidate, eligible for the decomposition or not: a presence specific to a rare label must not
        # be lost to the unit-count eligibility of the variance decomposition
        absent_capable = [n for n in candidates if parse_feature(n)["kind"] == "component"
                          and parse_feature(n)["selector"] in ("rank", "crank")]
        report["presence"] = presence_exclusivity(eventset, absent_capable, design, keep, in_disc)
        phase("presence_exclusivity", start)
    if cancel:
        start = time.time()
        se_needed = set()
        for name in eligible:
            se, _ = se_name(name)
            if se:
                se_needed.add(se)
            info = parse_feature(name)
            if info["kind"] == "component":
                se_needed.add(name.rsplit(":", 1)[0] + ":cross_count")
        extra = [n for n in sorted(se_needed) if n in position and n not in columns]
        columns.update(_columns(eventset, extra, rows))
        shares = {n: _label_share(point[n]) for n in eligible if point[n].get("status") == "ESTIMATED"}
        report["cancellation"] = cached("cancellation", lambda: cancellation(
            columns, design, eligible, unit_mode=unit_mode, top=top, bootstrap=bootstrap, test_bootstrap=test_bootstrap,
            min_units=min_units, workers=workers, seed=seed, discovery=discovery, held_out=held_out,
            budget=relation_budget, exploration=exploration, label_share=shares, independence=held_out_independence,
            progress=progress, sensitive=sensitive))
        phase("cancellation", start)
    # requirements 24, 28: contrasts between phonemes (discovery), complementary cover, the three paths
    start = time.time()
    contrast_columns = {n: columns[n] for n in covered}
    contrast_names = list(covered)
    agg_feats = (report.get("aggregated") or {}).get("features") or {}
    if agg_feats:
        for n, r in agg_feats.items():
            if r.get("class") not in ("LOW_COVERAGE", "INSUFFICIENT") and n in agg_columns:
                contrast_columns[f"aggregated:{n}"] = agg_columns[n]
                contrast_names.append(f"aggregated:{n}")
    shares_all = {**{n: deep_results[n] for n in covered}, **{f"aggregated:{n}": r for n, r in agg_feats.items()}}
    report["contrasts"] = cached("contrasts", lambda: analyze_contrasts(contrast_columns, contrast_names, design, in_disc,
                                                                        sensitive=sensitive, shares=shares_all))
    held_all = {**held, **{f"aggregated:{n}": r for n, r in
                           (((report.get("aggregated") or {}).get("held_out") or {}).get("features") or {}).items()}}
    report["paths"] = paths({**deep_results, **{f"aggregated:{n}": r for n, r in agg_feats.items()}},
                            report.get("cancellation"), report["contrasts"], sensitive=sensitive, held_out=held_all)
    phase("contrasts_and_paths", start)
    # requirement 29: harmonic structure of the components (discovery rows), without an imposed f0
    start = time.time()
    pair_cols = {}
    for name in eventset.names:
        if name.startswith("internal:res64:crank") and name.endswith(":lr"):
            other = name[:-2] + "fco"
            if other in position:
                lr, _ = eventset.column(name)
                fco, s_fco = eventset.column(other)
                ok = (s_fco[rows] == PRESENT) & in_disc
                pair_cols[name] = (np.where(ok, lr[rows], np.nan), np.where(ok, fco[rows], np.nan))
    report["harmonics"] = cached("harmonics", lambda: harmonic_analysis(
        eventset, rows, design, in_disc, modes=("internal", "context"), null_rounds=harmonic_rounds, seed=seed,
        pair_features=pair_cols))
    phase("harmonics", start)
    report["ledger"] = ledger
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
    big = ("events", "events_held_out", "aggregated", "unit_profiles", "recurrent", "labels", "cancellation", "presence",
           "evidence_only", "coverage_rates", "contrasts", "paths", "harmonics", "phase_sensitivity")
    summary = {k: v for k, v in report.items() if not k.startswith("_") and k not in big}
    summary["evidence_only_features"] = len(report.get("evidence_only") or [])
    for key in ("events", "aggregated"):
        if key in report:
            summary[key] = {k: v for k, v in report[key].items() if k not in ("features", "held_out")}
    agg_held = (report.get("aggregated") or {}).get("held_out")
    if agg_held:
        summary["aggregated"]["held_out"] = {k: v for k, v in agg_held.items() if k != "features"}
        summary["aggregated"]["held_out"]["summary"] = family_summary(agg_held["features"])
    if "events_held_out" in report:
        summary["events_held_out"] = {k: v for k, v in report["events_held_out"].items() if k != "features"}
        summary["events_held_out"]["summary"] = family_summary(report["events_held_out"]["features"])
    if "cancellation" in report:
        summary["cancellation"] = report["cancellation"]["summary"]
        summary["cancellation_ledger"] = report["cancellation"].get("ledger")
    if "recurrent" in report:
        summary["recurrent"] = {k: {kk: vv for kk, vv in v.items() if kk != "units"} for k, v in report["recurrent"].items()}
    if "unit_profiles" in report:
        counts = [(u["shared_count"], u["differentiating_count"]) for u in report["unit_profiles"].values()]
        summary["unit_profiles"] = {"units": len(counts), "shared_median": float(np.median([c[0] for c in counts])),
                                    "differentiating_median": float(np.median([c[1] for c in counts]))}
    if "labels" in report:
        summary["labels"] = {label: {k: v for k, v in item.items() if k != "top"} for label, item in report["labels"].items()}
    if "presence" in report:
        summary["presence"] = {label: {k: v for k, v in item.items() if k != "top"}
                               for label, item in report["presence"]["labels"].items()}
    coverage = summary.get("coverage")
    if coverage:
        summary["coverage"] = {k: v for k, v in coverage.items() if k != "entries_per_segment_by_unit_and_kind"}
    if "coverage_rates" in report:
        summary["coverage_selection"] = report["coverage_rates"].get("selection_summary")
    if "contrasts" in report:
        c = report["contrasts"]
        summary["contrasts"] = {k: c.get(k) for k in ("properties", "pairs", "pairs_tested", "d_min", "separated_pairs_any",
                                                       "never_separated", "groups_not_separated",
                                                       "labels_without_one_vs_rest_property")}
        summary["contrasts"]["complementary"] = {k: (c.get("complementary") or {}).get(k)
                                                 for k in ("pairs_covered", "pairs_total", "best_single_property",
                                                           "complementary_gain")}
    if "paths" in report:
        summary["paths"] = {k: v["count"] for k, v in report["paths"].items() if isinstance(v, dict) and "count" in v}
        native = report["paths"].get("NATIVE_STABILITY") or {}
        summary["paths"]["NATIVE_STABILITY_detail"] = {k: native.get(k) for k in (
            "duplicates_removed", "held_out_classes", "labels_covered_distribution", "coverage_biased")}
    if "harmonics" in report:
        summary["harmonics"] = {k: {kk: v.get(kk) for kk in ("status", "segments_with_3_components", "segments_decided",
                                                             "harmonic_fraction", "harmonic_fraction_under_null", "aggregate_h_test",
                                                             "labels_with_harmonic_evidence",
                                                             "g_within_unit_spread_cents_median", "g_position_spearman_median")}
                                for k, v in report["harmonics"].items() if isinstance(v, dict) and "status" in v}
    if "phase_sensitivity" in report:
        summary["phase_sensitivity"] = {p: v["sensitive_to"] for p, v in report["phase_sensitivity"]["properties"].items()}
    files = {"summary.json": summary, "unit_profiles.json": report.get("unit_profiles"), "recurrent.json": report.get("recurrent"),
             "labels.json": report.get("labels"), "modes.json": report.get("modes"), "presence.json": report.get("presence"),
             "coverage_unit_kind.json": (coverage or {}).get("entries_per_segment_by_unit_and_kind")}
    if "cancellation" in report:
        files["cancellation_held_out.json"] = {"summary": report["cancellation"]["summary"],
                                               "ledger": report["cancellation"].get("ledger"),
                                               "evaluated": report["cancellation"]["evaluated"]}
        files["lambda_audit.json"] = report["cancellation"].get("lambda_audit")
    for key in ("contrasts", "paths", "harmonics", "phase_sensitivity"):
        if key in report:
            files[f"{key}.json"] = report[key]
    if "coverage_rates" in report:
        cr = report["coverage_rates"]
        files["coverage_rates.json"] = {"rule": cr["rule"], "states": cr["states"], "population_rows": cr["population_rows"],
                                        "selection_summary": cr.get("selection_summary"), "selection": cr["selection"],
                                        "by_family": {dim: v for dim, v in cr["by_family"].items() if dim != "unit"}}
    for name, data in files.items():
        if data is not None:
            path = output / name
            path.write_text(json.dumps(jsonable(data), ensure_ascii=False, indent=1), encoding="utf-8")
            paths[name] = str(path)
    for key in ("events", "events_held_out", "aggregated"):
        if key in report and "features" in report[key]:
            path = output / f"features_{key}.csv"
            _write_csv(path, FEATURE_HEADER, _feature_rows(report[key]["features"]))
            paths[path.name] = str(path)
    if agg_held:
        path = output / "features_aggregated_held_out.csv"
        _write_csv(path, FEATURE_HEADER, _feature_rows(agg_held["features"]))
        paths[path.name] = str(path)
    if "coverage" in report:
        labels = sorted(report["coverage"]["segments_per_label"])
        path = output / "coverage_unit_label.csv"
        _write_csv(path, ["unit", *labels], ([u, *[row.get(label, 0) for label in labels]]
                                             for u, row in report["coverage"]["unit_label"].items()))
        paths[path.name] = str(path)
    if "events" in report:
        labels = sorted(report["coverage"]["segments_per_label"])
        path = output / "coverage_feature_label.csv"
        _write_csv(path, ["feature", "family", *labels],
                   ([name, family_of(name), *[(r.get("label_coverage") or {}).get(label) for label in labels]]
                    for name, r in sorted(report["events"]["features"].items()) if r.get("label_coverage")))
        paths[path.name] = str(path)
    if "coverage_rates" in report:
        cr = report["coverage_rates"]
        path = output / "coverage_family_unit.csv"
        _write_csv(path, ["family", "unit", "n", "present", "absent", "unmeasurable", "excluded"],
                   ([fam, unit, r["n"], r["present"], r["absent"], r["unmeasurable"], r["excluded"]]
                    for fam, per in cr["by_family"]["unit"].items() for unit, r in per.items()))
        paths[path.name] = str(path)
        path = output / "coverage_feature_label_states.csv"
        _write_csv(path, ["feature", "label", "n", "present", "absent", "unmeasurable", "excluded", "present_units", "covered"],
                   ([name, label, r["n"], r["present"], r["absent"], r["unmeasurable"], r["excluded"], r.get("present_units"),
                     r.get("covered")] for name, per in cr["per_feature_label"].items() for label, r in per.items()))
        paths[path.name] = str(path)
    if "cancellation" in report:
        path = output / "cancellation_discovery.csv"
        _write_csv(path, ["relation", "family", "op", "status", "reason", "priority", "explored", "rows", "unit_total", "label",
                          "gain", "retention", "lambda", "rank_unit_total", "rank_label", "rank_gain", "rank_status", "path", "phi",
                          "numeric_status", "reliability", "condition_median", "rows_refused", "extremes", "extremes_kinds",
                          "equivalent_to"],
                   ([s["name"], s["family"], s["op"], s["status"], s.get("reason"), s.get("priority"), bool(s.get("explored")),
                     s.get("rows"), s.get("unit_share"), s.get("label_share"), s.get("gain"), s.get("retention"), s.get("lambda"),
                     s.get("rank_unit_share"), s.get("rank_label_share"), s.get("rank_gain"), s.get("rank_status"),
                     s.get("path"), s.get("phi"), (s.get("stability") or {}).get("status"), (s.get("stability") or {}).get("reliability"),
                     (s.get("stability") or {}).get("condition_median"),
                     json.dumps((s.get("stability") or {}).get("refused") or {}, sort_keys=True),
                     (s.get("extremes") or {}).get("extremes"), json.dumps((s.get("extremes") or {}).get("by_kind") or {}, sort_keys=True),
                     s.get("equivalent_to")] for s in report["cancellation"]["discovery"]))
        paths[path.name] = str(path)
    return paths


__all__ = ["STAGE_D_REVISION", "MIN_COVERAGE", "StageDError", "is_evidence", "EventSet", "collect_events", "design_for",
           "decompose_features", "unit_profiles", "recurrent_summary", "label_deviations", "mode_comparison",
           "cancellation", "analyze", "write_report", "EventBuilder", "presence_exclusivity", "family_of",
           "HELD_OUT_INDEPENDENCE"]
