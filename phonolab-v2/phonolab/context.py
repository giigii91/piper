"""Etapa C (remediere 1): analiza în contextul înregistrării originale.

A phoneme segment of 30-400 ms cannot be described with 64-128 ms windows from its own samples; cut out and
analysed alone, its edges are zero-padded (the real-corpus run: 0/27 trajectories at 4/8 ms). This module
analyses the *whole source recording* once and maps the measurements onto the phonetic intervals of
``segments_info.csv``:

* every segment is located in its source recording; the location is *verified* on the audio (the segment
  samples must equal the source samples at that position, to ``tolerance_lsb``), otherwise searched near
  the declared time, otherwise the segment is excluded with its reason;
* three modes (``phonolab.surfaces``): ``internal`` (windows entirely inside the interval: properties of
  the segment itself), ``context`` (window centre inside: the window may read the neighbours) and
  ``isolated`` (the segment analysed alone, zero-padded edges);
* :func:`compare_modes` compares the modes descriptor by descriptor;
* :func:`context_dependence` tests whether a descriptor (or any formula of descriptors) of a target label
  changes with the *identity of the neighbouring phonemes*: the neighbours group the values, they are never
  an input (:func:`check_inputs`, :class:`FeatureView`).

Partitions: a source recording belongs to exactly one partition (:class:`ContextLeakError` otherwise, before
any measurement); discovery functions refuse TEST rows (:data:`DISCOVERY_SPLITS`).
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

import numpy as np
from scipy.stats import f as f_distribution

from .dataset import load_dataset, read_audio
from .measurement import MeasureConfig, analyze
from .surfaces import ABSENT, MODES, PRESENT, UNMEASURABLE, interval_descriptors

DISCOVERY_SPLITS = ("train", "val")
#: Metadata that may group or validate results but is never an input of a descriptor or a formula.
FORBIDDEN_INPUTS = ("speaker", "source", "split", "partition", "group", "file", "record", "client", "prev",
                    "next", "neighbour", "neighbor", "word", "transcript", "label", "phoneme", "unit", "id")


class ContextError(ValueError):
    pass


class ContextLeakError(ContextError):
    """A source recording (or a speaker unit) would be in more than one partition."""


@dataclass(frozen=True)
class Segment:
    file: str
    source: str
    label: str
    prev: str
    next: str
    start: int            # samples in the source recording (verified)
    stop: int
    sample_rate: int
    split: str
    unit: str             # the speaker unit of the dataset (``speakerN`` here: one recording, unverified)
    verification: str     # "exact", "searched" (moved), never stored when it failed

    @property
    def duration_s(self) -> float:
        return (self.stop - self.start) / self.sample_rate

    @property
    def start_s(self) -> float:
        return self.start / self.sample_rate

    @property
    def end_s(self) -> float:
        return self.stop / self.sample_rate


@dataclass
class ContextCorpus:
    root: Path
    segments: list[Segment]
    sources: dict[str, Path]
    report: dict = field(default_factory=dict)

    def by_source(self) -> dict[str, list[Segment]]:
        grouped: dict[str, list[Segment]] = defaultdict(list)
        for segment in self.segments:
            grouped[segment.source].append(segment)
        return dict(grouped)


def check_inputs(names: Iterable[str]) -> None:
    """Refuse descriptor names that carry identity or context metadata (they may only group results)."""
    for name in names:
        tokens = {token for token in name.lower().replace("-", "_").replace(":", "_").split("_") if token}
        bad = tokens & set(FORBIDDEN_INPUTS)
        if bad:
            raise ContextError(f"{name!r} would use {sorted(bad)} as an input; metadata may only group results")


class FeatureView(Mapping):
    """Read-only view of the descriptor values of one segment; nothing else is reachable from a formula."""

    def __init__(self, names: Sequence[str], values: np.ndarray, states: np.ndarray):
        check_inputs(names)
        self._index = {name: index for index, name in enumerate(names)}
        self._values, self._states = values, states

    def __getitem__(self, name: str) -> float:
        index = self._index[name]
        return float(self._values[index]) if self._states[index] == PRESENT else math.nan

    def __iter__(self):
        return iter(self._index)

    def __len__(self) -> int:
        return len(self._index)


def _mono(audio) -> np.ndarray:
    samples = np.asarray(audio.samples)
    samples = samples.reshape(len(samples), -1)[:, 0]
    if samples.dtype.kind in "iu":
        return samples.astype(np.float64) / float(1 << (8 * samples.dtype.itemsize - 1))
    return samples.astype(np.float64)


def _read_table(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    first = text.splitlines()[0] if text else ""
    delimiter = "|" if "|" in first else ("\t" if "\t" in first else ",")
    return list(csv.DictReader(text.splitlines(), delimiter=delimiter))


def _base_symbol(label: str) -> str:
    import unicodedata

    return "".join(char for char in unicodedata.normalize("NFD", label) if not unicodedata.combining(char))


def _locate(source: np.ndarray, segment: np.ndarray, declared: int, tolerance: float, search: int) -> tuple[int, str] | None:
    length = len(segment)
    if 0 <= declared and declared + length <= len(source):
        if np.max(np.abs(source[declared:declared + length] - segment), initial=0.0) <= tolerance:
            return declared, "exact"
    low, high = max(0, declared - search), min(len(source), declared + length + search)
    window = source[low:high]
    if len(window) < length:
        return None
    from .speakers import best_alignment

    similarity, offset = best_alignment(window, segment)
    position = low + offset
    if similarity >= 0.9999 and np.max(np.abs(source[position:position + length] - segment), initial=0.0) <= tolerance:
        return position, "searched"
    return None


def load_context(root: str | Path, *, segments_info: str | Path | None = None, corpus: str | Path | None = None,
                 tolerance_lsb: float = 2.0, search_s: float = 0.05, verify: bool = True) -> ContextCorpus:
    """Segments located in their source recordings, with the partition of the dataset loader.

    Raises :class:`ContextLeakError` when a source recording or a speaker unit spans several partitions."""
    root = Path(root)
    info = Path(segments_info) if segments_info else root / "segments_info.csv"
    corpus_dir = Path(corpus) if corpus else root / "_work" / "corpus"
    if not info.is_file() or not corpus_dir.is_dir():
        raise ContextError(f"Need {info} and the source recordings in {corpus_dir}")
    rows = _read_table(info)
    needed = {"file", "source", "start_sec", "end_sec"}
    if not rows or not needed <= set(rows[0]):
        raise ContextError(f"{info} needs the columns {sorted(needed)}")
    files: dict[str, Path] = {}
    for path in sorted(corpus_dir.rglob("*.wav")):
        if path.name in files:
            raise ContextError(f"Two source recordings named {path.name}")
        files[path.name] = path
    dataset = load_dataset(root)
    records = {Path(record.path).name: record for record in dataset.records}
    report: dict = {"segments_info_rows": len(rows), "source_files": len(files), "excluded": Counter(),
                    "verification": Counter(), "examples_excluded": [], "label_notation": Counter(),
                    "label_examples": []}
    segments: list[Segment] = []
    by_source: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_source[row["source"]].append(row)
    for source_name in sorted(by_source):
        path = files.get(source_name)
        if path is None:
            report["excluded"]["source_missing"] += len(by_source[source_name])
            continue
        source_audio = read_audio(path)
        source = _mono(source_audio)
        rate = source_audio.sample_rate
        tolerance = tolerance_lsb / 32768.0
        for row in by_source[source_name]:
            record = records.get(row["file"])
            if record is None:
                report["excluded"]["not_in_dataset"] += 1
                continue
            # the dataset label is the reference; a different notation in segments_info is reported, the
            # segment is kept (nothing is removed on a label disagreement, as in stage B)
            label = record.phoneme or row.get("xpf", "")
            aligner = row.get("xpf", "")
            if aligner and aligner != label:
                kind = "diacritic_only" if _base_symbol(aligner) == _base_symbol(label) else "different_symbol"
                report["label_notation"][kind] += 1
                if len(report["label_examples"]) < 20:
                    report["label_examples"].append((row["file"], aligner, label, kind))
            declared = int(round(float(row["start_sec"]) * rate))
            if verify:
                segment_audio = read_audio(record.path)
                if segment_audio.sample_rate != rate:
                    report["excluded"]["sample_rate_differs"] += 1
                    continue
                located = _locate(source, _mono(segment_audio), declared, tolerance, int(search_s * rate))
                if located is None:
                    report["excluded"]["not_found_in_source"] += 1
                    report["examples_excluded"].append((row["file"], "audio"))
                    continue
                start, how = located
                length = len(segment_audio.samples)
            else:
                start, how = declared, "declared"
                length = int(round(float(row["end_sec"]) * rate)) - declared
            report["verification"][how] += 1
            segments.append(Segment(row["file"], source_name, label, row.get("prev", ""), row.get("next", ""),
                                    start, start + length, rate, record.split, record.speaker, how))
    splits_by_source: dict[str, set] = defaultdict(set)
    splits_by_unit: dict[str, set] = defaultdict(set)
    for segment in segments:
        splits_by_source[segment.source].add(segment.split)
        splits_by_unit[segment.unit].add(segment.split)
    leaks = sorted(name for name, splits in splits_by_source.items() if len(splits) > 1)
    unit_leaks = sorted(name for name, splits in splits_by_unit.items() if len(splits) > 1)
    if leaks or unit_leaks:
        raise ContextLeakError(f"Source recordings in several partitions: {leaks[:10]}; speaker units: {unit_leaks[:10]}")
    units_per_source = {name: len({s.unit for s in segments if s.source == name}) for name in splits_by_source}
    report.update({"segments": len(segments), "sources": len(splits_by_source),
                   "segments_by_split": dict(Counter(s.split for s in segments)),
                   "sources_by_split": dict(Counter(next(iter(v)) for v in splits_by_source.values())),
                   "units_per_source_max": max(units_per_source.values(), default=0),
                   "speaker_units": dataset.speaker_units if hasattr(dataset, "speaker_units") else None,
                   "excluded": dict(report["excluded"]), "verification": dict(report["verification"]),
                   "label_notation": dict(report["label_notation"])})
    return ContextCorpus(root, segments, files, report)


def admissibility(segments: Sequence[Segment], config: MeasureConfig) -> list[dict]:
    """Per resolution and partition: segments long enough for an internal window, the others need the
    context (the window reads the neighbours) -- never extrapolated from the segment alone."""
    rows = []
    for spec in config.specs(segments[0].sample_rate if segments else 16000):
        for split in sorted({segment.split for segment in segments}):
            chosen = [segment for segment in segments if segment.split == split]
            internal = sum(1 for segment in chosen if segment.stop - segment.start >= spec.size)
            rows.append({"window_ms": spec.size * 1000 / chosen[0].sample_rate if chosen else None,
                         "split": split, "segments": len(chosen), "internal_admissible": internal,
                         "context_only": len(chosen) - internal})
    return rows


# ------------------------------------------------------------------------------------------------- measuring

def _measure_source(task) -> dict:
    """Descriptors of all segments of one source recording, in the requested modes."""
    from .tracking import describe

    path, segments, config_dict, modes = task
    config = MeasureConfig.from_dict(config_dict)
    audio = read_audio(path)
    samples = _mono(audio)
    rate = audio.sample_rate
    names, rows_values, rows_states = None, [], []
    full = describe_full = peaks_full = None
    if {"internal", "context"} & set(modes):
        full = analyze(samples, rate, config)
        describe_full = describe(full)
        peaks_full = [resolution.peaks() for resolution in full.resolutions]
    for segment in segments:
        values, states, labels = [], [], []
        for mode in modes:
            if mode == "isolated":
                piece = analyze(samples[segment["start"]:segment["stop"]], rate, config)
                n, v, s = interval_descriptors(piece, 0.0, (segment["stop"] - segment["start"]) / rate, "isolated",
                                               description=describe(piece))
            else:
                n, v, s = interval_descriptors(full, segment["start"] / rate, segment["stop"] / rate, mode,
                                               description=describe_full, peaks=peaks_full)
            labels += n
            values.append(v)
            states.append(s)
        names = labels
        rows_values.append(np.concatenate(values))
        rows_states.append(np.concatenate(states))
    return {"names": names, "values": np.asarray(rows_values), "states": np.asarray(rows_states),
            "files": [segment["file"] for segment in segments]}


@dataclass
class ContextTable:
    """Descriptors (columns) of segments (rows) with their states; ``meta`` groups and validates only."""

    names: list[str]
    values: np.ndarray
    states: np.ndarray
    meta: list[dict]

    def column(self, name: str) -> tuple[np.ndarray, np.ndarray]:
        index = self.names.index(name)
        return self.values[:, index], self.states[:, index]

    def rows(self, splits: Iterable[str]) -> np.ndarray:
        wanted = set(splits)
        return np.asarray([index for index, item in enumerate(self.meta) if item["split"] in wanted], dtype=np.int64)

    def save(self, path: str | Path) -> None:
        np.savez_compressed(path, names=np.asarray(self.names), values=self.values, states=self.states,
                            meta=np.asarray(json.dumps(self.meta)))

    @classmethod
    def load(cls, path: str | Path) -> "ContextTable":
        with np.load(path, allow_pickle=False) as data:
            return cls([str(name) for name in data["names"]], data["values"], data["states"],
                       json.loads(str(data["meta"])))


def _config_key(config: MeasureConfig, modes: Sequence[str]) -> str:
    return hashlib.sha256(json.dumps({"config": config.key(), "modes": list(modes), "context": 1},
                                     sort_keys=True).encode()).hexdigest()[:16]


def measure_context(corpus: ContextCorpus, cache: str | Path, *, config: MeasureConfig | None = None,
                    splits: Sequence[str] = DISCOVERY_SPLITS, modes: Sequence[str] = MODES, workers: int = 1,
                    max_sources: int | None = None, allow_test: bool = False, progress: Callable | None = None) -> ContextTable:
    """Measure every selected segment in every mode; one cached file per source recording (RESUME: a
    source already measured with the same configuration and the same segments is not recomputed).

    TEST is measured only with ``allow_test=True`` (final evaluation) and never by the discovery functions."""
    config = config or MeasureConfig()
    if "test" in splits and not allow_test:
        raise ContextError("TEST is not measured for discovery (allow_test=True only for the final evaluation)")
    for mode in modes:
        if mode not in MODES:
            raise ContextError(f"Unknown mode {mode!r}")
    cache = Path(cache) / _config_key(config, modes)
    cache.mkdir(parents=True, exist_ok=True)
    grouped = {name: items for name, items in corpus.by_source().items() if items[0].split in set(splits)}
    names = sorted(grouped)[:max_sources] if max_sources else sorted(grouped)
    tasks, outputs = [], {}
    for name in names:
        segments = [{"file": s.file, "start": s.start, "stop": s.stop} for s in grouped[name]]
        digest = hashlib.sha256(json.dumps(segments, sort_keys=True).encode()).hexdigest()[:16]
        target = cache / f"{Path(name).stem}-{digest}.npz"
        if target.exists():
            with np.load(target, allow_pickle=False) as data:
                outputs[name] = {"names": [str(n) for n in data["names"]], "values": data["values"],
                                 "states": data["states"], "files": [str(f) for f in data["files"]]}
            continue
        tasks.append((name, target, (corpus.sources[name], segments, config.to_dict(), tuple(modes))))

    def store(name, target, result):
        temporary = target.with_suffix(".partial.npz")
        np.savez_compressed(temporary, names=np.asarray(result["names"]), values=result["values"],
                            states=result["states"], files=np.asarray(result["files"]))
        os.replace(temporary, target)
        outputs[name] = result
        if progress:
            progress(len(outputs), len(names))

    if workers > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(workers) as pool:
            for (name, target, _), result in zip(tasks, pool.map(_measure_source, [task for _, _, task in tasks])):
                store(name, target, result)
    else:
        for name, target, task in tasks:
            store(name, target, _measure_source(task))
    by_file = {segment.file: segment for segment in corpus.segments}
    all_names, values, states, meta = None, [], [], []
    for name in names:
        result = outputs[name]
        if all_names is None:
            all_names = result["names"]
        elif result["names"] != all_names:
            raise ContextError("Descriptor names differ between sources (mixed cache?)")
        for row, file in enumerate(result["files"]):
            segment = by_file[file]
            values.append(result["values"][row])
            states.append(result["states"][row])
            meta.append({key: value for key, value in asdict(segment).items()} | {"duration_s": segment.duration_s})
    check_inputs(all_names or [])
    return ContextTable(all_names or [], np.asarray(values), np.asarray(states, dtype=np.int8), meta)


# ------------------------------------------------------------------------------------------------- analysis

def _base(name: str) -> tuple[str, str]:
    mode, rest = name.split(":", 1)
    return mode, rest


def compare_modes(table: ContextTable, splits: Sequence[str] = ("train",), pairs=(("isolated", "context"),
                                                                                  ("internal", "context"))) -> dict:
    """Coverage (PRESENT / ABSENT / UNMEASURABLE) of every descriptor in every mode, and the agreement of
    pairs of modes on the segments where both are PRESENT."""
    _refuse_test(splits)
    rows = table.rows(splits)
    states, values = table.states[rows], table.values[rows]
    by_base: dict[str, dict[str, int]] = defaultdict(dict)
    for index, name in enumerate(table.names):
        mode, rest = _base(name)
        by_base[rest][mode] = index
    coverage, agreement = {}, {}
    for rest, columns in sorted(by_base.items()):
        coverage[rest] = {mode: {"present": float(np.mean(states[:, index] == PRESENT)),
                                 "absent": float(np.mean(states[:, index] == ABSENT)),
                                 "unmeasurable": float(np.mean(states[:, index] == UNMEASURABLE))}
                          for mode, index in columns.items()}
        for first, second in pairs:
            if first in columns and second in columns:
                a, b = columns[first], columns[second]
                both = (states[:, a] == PRESENT) & (states[:, b] == PRESENT)
                state_agree = float(np.mean(states[:, a] == states[:, b])) if len(rows) else math.nan
                item = {"both_present": int(both.sum()), "state_agreement": state_agree}
                if both.sum() >= 3:
                    x, y = values[both, a], values[both, b]
                    spread = float(np.subtract(*np.percentile(y, [75, 25]))) or float(np.std(y)) or 1.0
                    item.update({"median_abs_difference": float(np.median(np.abs(x - y))),
                                 "relative_to_iqr": float(np.median(np.abs(x - y)) / spread),
                                 "rank_correlation": _rank_correlation(x, y)})
                agreement.setdefault(rest, {})[f"{first}_vs_{second}"] = item
    return {"rows": int(len(rows)), "splits": list(splits), "coverage": coverage, "agreement": agreement}


def _rank_correlation(x: np.ndarray, y: np.ndarray) -> float:
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    if np.std(rx) == 0 or np.std(ry) == 0:
        return math.nan
    return float(np.corrcoef(rx, ry)[0, 1])


def _refuse_test(splits: Iterable[str]) -> None:
    if "test" in set(splits):
        raise ContextError("TEST is never used for discovery")


def _eta_squared(values: np.ndarray, groups: np.ndarray) -> float:
    grand = values.mean()
    total = float(np.sum((values - grand) ** 2))
    if total <= 0:
        return 0.0
    between = 0.0
    for group in np.unique(groups):
        chosen = values[groups == group]
        between += len(chosen) * float((chosen.mean() - grand) ** 2)
    return between / total


def _benjamini_hochberg(p_values: np.ndarray, alpha: float) -> np.ndarray:
    order = np.argsort(p_values)
    ranked = p_values[order] * len(p_values) / (np.arange(len(p_values)) + 1)
    passed = np.zeros(len(p_values), dtype=bool)
    below = np.flatnonzero(ranked <= alpha)
    if len(below):
        passed[order[:below[-1] + 1]] = True
    return passed


def context_dependence(table: ContextTable, columns: Sequence[str] | None = None, *,
                       formulas: Mapping[str, Callable[[FeatureView], float]] | None = None,
                       splits: Sequence[str] = ("train",), side: Sequence[str] = ("prev", "next"),
                       min_group: int = 5, permutations: int = 199, alpha: float = 0.05, effect_size: float = 0.06,
                       seed: int = 0) -> dict:
    """Does a descriptor / formula of a target label change with the identity of its neighbours?

    For each (column or formula, target label, side), the PRESENT values of the target are grouped by the
    neighbour label (groups with at least ``min_group`` values, at least two groups). Statistics:

    * effect size: share of variance between neighbour groups (eta^2);
    * p-value of the one-way F test (exact under normal errors); Benjamini-Hochberg over *all* tests;
    * robustness: for the tests that pass BH, a permutation p-value (neighbour labels permuted within the
      target) must also be <= ``alpha`` (a permutation p-value alone cannot pass BH over thousands of tests:
      its minimum is ``1 / (permutations + 1)``).

    ``context_dependent`` = both; ``material`` = dependent and eta^2 >= ``effect_size``. The neighbour
    identity only groups the values: a formula receives a :class:`FeatureView` (descriptors only)."""
    _refuse_test(splits)
    rng = np.random.default_rng(seed)
    rows = table.rows(splits)
    series: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for name in (columns if columns is not None else table.names):
        values, states = table.column(name)
        series[name] = (values[rows], states[rows] == PRESENT)
    for name, formula in (formulas or {}).items():
        computed = np.asarray([formula(FeatureView(table.names, table.values[row], table.states[row])) for row in rows])
        series[f"formula:{name}"] = (computed, np.isfinite(computed))
    labels = np.asarray([table.meta[row]["label"] for row in rows])
    tests = []
    for name, (values, present) in series.items():
        for neighbour in side:
            context = np.asarray([table.meta[row][neighbour] or "#" for row in rows])
            for target in np.unique(labels):
                chosen = (labels == target) & present
                counts = Counter(context[chosen])
                kept = {group for group, count in counts.items() if count >= min_group}
                if len(kept) < 2:
                    continue
                mask = chosen & np.isin(context, list(kept))
                x, groups = values[mask], context[mask]
                observed = _eta_squared(x, groups)
                k, n = len(kept), len(x)
                if n <= k:
                    continue
                if observed >= 1.0:
                    p_value = 0.0
                else:
                    statistic = (observed / (k - 1)) / ((1 - observed) / (n - k))
                    p_value = float(f_distribution.sf(statistic, k - 1, n - k))
                tests.append({"descriptor": name, "side": neighbour, "target": str(target), "groups": k,
                              "values": n, "eta_squared": observed, "p_value": p_value, "_x": x, "_groups": groups})
    if tests:
        passed = _benjamini_hochberg(np.asarray([test["p_value"] for test in tests]), alpha)
        for test, flag in zip(tests, passed):
            x, groups = test.pop("_x"), test.pop("_groups")
            permutation_p = None
            if flag and permutations:
                exceed = sum(_eta_squared(x, rng.permutation(groups)) >= test["eta_squared"] for _ in range(permutations))
                permutation_p = (exceed + 1) / (permutations + 1)
            test["permutation_p"] = permutation_p
            test["context_dependent"] = bool(flag and (permutation_p is None or permutation_p <= alpha))
            test["material"] = bool(test["context_dependent"] and test["eta_squared"] >= effect_size)
    summary: dict[str, dict] = {}
    for test in tests:
        item = summary.setdefault(test["descriptor"], {"tests": 0, "dependent": 0, "material": 0, "eta": []})
        item["tests"] += 1
        item["dependent"] += test["context_dependent"]
        item["material"] += test["material"]
        item["eta"].append(test["eta_squared"])
    for item in summary.values():
        item["fraction_dependent"] = item["dependent"] / item["tests"]
        item["fraction_material"] = item["material"] / item["tests"]
        item["median_eta_squared"] = float(np.median(item.pop("eta")))
    by_mode: dict[str, dict] = defaultdict(lambda: {"tests": 0, "dependent": 0, "material": 0, "eta": []})
    for test in tests:
        item = by_mode[test["descriptor"].split(":", 1)[0]]
        item["tests"] += 1
        item["dependent"] += test["context_dependent"]
        item["material"] += test["material"]
        item["eta"].append(test["eta_squared"])
    for item in by_mode.values():
        item["fraction_dependent"] = item["dependent"] / item["tests"] if item["tests"] else math.nan
        item["fraction_material"] = item["material"] / item["tests"] if item["tests"] else math.nan
        item["median_eta_squared"] = float(np.median(item.pop("eta"))) if item["eta"] else math.nan
    return {"splits": list(splits), "tests": tests, "by_descriptor": summary, "by_mode": dict(by_mode),
            "permutations": permutations, "alpha": alpha, "min_group": min_group, "effect_size": effect_size,
            "method": "one-way F test, Benjamini-Hochberg over all tests, confirmed by permutations"}


def explore_parameters(corpus: ContextCorpus, cache: str | Path, configs: Mapping[str, MeasureConfig], *,
                       splits: Sequence[str] = ("train",), max_sources: int = 8, workers: int = 1,
                       modes: Sequence[str] = ("internal", "context")) -> list[dict]:
    """Research parameters (windows, resolutions, hop) compared on TRAIN sources only: how many segments
    each resolution measures in each mode, and how many long trajectories it finds. No reliability
    threshold is relaxed (``MeasureConfig`` refuses it)."""
    _refuse_test(splits)
    rows = []
    for label, config in configs.items():
        table = measure_context(corpus, cache, config=config, splits=splits, modes=modes, workers=workers,
                                max_sources=max_sources)
        for index, name in enumerate(table.names):
            if name.endswith(":energy_db") or name.endswith(":long_tracks"):
                states = table.states[:, index]
                values = table.values[:, index]
                rows.append({"config": label, "descriptor": name, "segments": int(len(states)),
                             "present": float(np.mean(states == PRESENT)),
                             "unmeasurable": float(np.mean(states == UNMEASURABLE)),
                             "mean_value_present": float(np.mean(values[states == PRESENT])) if np.any(states == PRESENT) else None})
    return rows


__all__ = ["ContextCorpus", "ContextError", "ContextLeakError", "ContextTable", "DISCOVERY_SPLITS", "FeatureView",
           "FORBIDDEN_INPUTS", "Segment", "admissibility", "check_inputs", "compare_modes", "context_dependence",
           "explore_parameters", "load_context", "measure_context"]
