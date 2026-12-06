"""Etapa C (remedieri C2): analiza în contextul înregistrării originale.

A phoneme segment of 30-400 ms cannot be described with 64-128 ms windows from its own samples. This module
locates every phonetic interval of ``segments_info.csv`` in its source recording (verified on the audio)
and measures it in three modes (``phonolab.surfaces``):

* ``internal`` - :func:`phonolab.measurement.analyze_interior` of the interval's samples only: every
  window, lag sample, track, fit, flag, transient and region lies inside the interval (dependency
  ``INTERNAL``; independent of the recording around it, ``tests/test_stage_c2.py``);
* ``isolated`` - the interval analysed alone with zero-padded edges (``INTERIOR_ZERO_PADDED``);
* ``context`` - the whole recording analysed once; frames centred in the interval (``CONTEXT_DEPENDENT``).

Cache (RESUME): one SQLite file; the key of a measurement is its *acoustic identity* -- hash of the source
PCM, sample rate, length, channels, measurement/surface/context revisions, the full configuration, the
interval and the mode (:func:`measurement_key`). Metadata (label, split, speaker unit, neighbours,
conditions) is never part of an acoustic key: it is joined from the current corpus every time, so a label
change reuses the acoustics and a changed audio file with the same name is re-measured.

Partitions: a source recording belongs to exactly one partition (:class:`ContextLeakError` otherwise, before
any measurement); discovery functions refuse TEST rows (:data:`DISCOVERY_SPLITS`). Metadata groups and
validates results; it is never an input of a descriptor (:func:`check_inputs`, :class:`FeatureView`).
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sqlite3
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

import numpy as np
from scipy.stats import f as f_distribution

from .dataset import load_dataset, read_audio
from .measurement import MEASUREMENT_REVISION, MeasureConfig, analyze
from .surfaces import (ABSENT, EXCLUDED, MODES, PRESENT, SURFACES_REVISION, UNMEASURABLE, IntervalMeasures,
                       interval_descriptors, measure_interval)

CONTEXT_REVISION = "C4"
DISCOVERY_SPLITS = ("train", "val")
#: Metadata that may group or validate results but is never an input of a descriptor or a formula.
FORBIDDEN_INPUTS = ("speaker", "source", "split", "partition", "group", "file", "record", "client", "prev",
                    "next", "neighbour", "neighbor", "word", "transcript", "label", "phoneme", "unit", "id")
#: Metadata fields of every row (``ContextTable.meta``); never acoustic, never part of a cache key.
METADATA_FIELDS = ("segment_id", "label", "split", "speaker_unit", "speaker_unit_kind", "raw_speaker",
                   "source_client_id", "source_record_id", "source_pcm_sha256", "segment_pcm_sha256",
                   "start", "stop", "sample_rate", "prev", "next", "condition", "emotion", "provenance",
                   "identity_confidence", "verification")


class ContextError(ValueError):
    pass


class ContextLeakError(ContextError):
    """A source recording (or a speaker unit) would be in more than one partition."""


@dataclass(frozen=True)
class Segment:
    """One phonetic interval located in its source recording, with its metadata.

    ``unit`` is the dataset's speaker unit (``speakerN``); ``speaker_unit_kind`` says what it is
    (``unverified`` here: one recording, not a confirmed person). ``identity_confidence`` summarises how
    the identity of the speaker is known; it is never acoustic evidence."""

    file: str
    source: str
    label: str
    prev: str
    next: str
    start: int            # samples in the source recording (verified)
    stop: int
    sample_rate: int
    split: str
    unit: str
    verification: str     # "exact", "searched" (moved), "declared" (not verified)
    speaker_unit_kind: str = "unverified"
    raw_speaker: str = ""
    source_client_id: str = ""
    source_pcm_sha256: str = ""
    segment_pcm_sha256: str = ""
    condition: str = ""
    emotion: str = ""
    provenance: str = ""
    identity_confidence: str = "unverified"

    @property
    def segment_id(self) -> str:
        return self.file

    @property
    def speaker_unit(self) -> str:
        return self.unit

    @property
    def source_record_id(self) -> str:
        return self.source

    @property
    def duration_s(self) -> float:
        return (self.stop - self.start) / self.sample_rate

    @property
    def start_s(self) -> float:
        return self.start / self.sample_rate

    @property
    def end_s(self) -> float:
        return self.stop / self.sample_rate

    def metadata(self) -> dict:
        """Every :data:`METADATA_FIELDS` value plus the duration (grouping and validation only)."""
        values = asdict(self)
        values.update({"segment_id": self.segment_id, "speaker_unit": self.unit, "source_record_id": self.source,
                       "duration_s": self.duration_s})
        return {key: values[key] for key in (*METADATA_FIELDS, "duration_s", "unit", "file", "source")}


@dataclass
class ContextCorpus:
    root: Path
    segments: list[Segment]
    sources: dict[str, Path]
    report: dict = field(default_factory=dict)
    #: segments a declared rule excluded (not found in the source, ...), kept with their reason
    excluded: list[dict] = field(default_factory=list)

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
    """Channel 0 of the decoded audio, full scale (the channel used is part of the acoustic identity)."""
    samples = np.asarray(audio.samples)
    samples = samples.reshape(len(samples), -1)[:, 0]
    if samples.dtype.kind in "iu":
        return samples.astype(np.float64) / float(1 << (8 * samples.dtype.itemsize - 1))
    return samples.astype(np.float64)


def pcm_identity(audio) -> dict:
    """Acoustic identity of decoded audio: SHA-256 of the PCM (the integers when the file holds integers,
    otherwise the float samples), sample rate, length, channels, encoding."""
    data = audio.pcm if getattr(audio, "pcm", None) is not None else np.asarray(audio.samples)
    data = np.ascontiguousarray(data)
    digest = hashlib.sha256()
    digest.update(f"{data.dtype.str}|{data.shape}|{audio.sample_rate}".encode())
    digest.update(data.tobytes())
    return {"pcm_sha256": digest.hexdigest(), "sample_rate": int(audio.sample_rate), "length": int(data.shape[0]),
            "channels": int(data.shape[1]) if data.ndim > 1 else 1, "encoding": f"{audio.encoding}{audio.bits}",
            "channel_used": 0}


def samples_sha256(samples: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(samples, dtype=np.float64).tobytes()).hexdigest()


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


def _identity_confidence(record) -> str:
    unit = getattr(record, "speaker_unit", "unverified")
    if unit == "client_id":
        return "client_id (Common Voice account, not a verified person)"
    if unit == "declared_person":
        return "declared person (not verified on the audio)"
    if unit == "source_recording":
        return "one source recording (not a person)"
    return "unverified (speaker unit = one recording; not a confirmed person)"


def load_context(root: str | Path, *, segments_info: str | Path | None = None, corpus: str | Path | None = None,
                 tolerance_lsb: float = 2.0, search_s: float = 0.05, verify: bool = True) -> ContextCorpus:
    """Segments located in their source recordings, with the partition of the dataset loader and their
    metadata. Segments a rule excludes are kept in ``corpus.excluded`` with their reason.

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
    excluded: list[dict] = []
    by_source: dict[str, list[tuple[int, dict]]] = defaultdict(list)
    for number, row in enumerate(rows, start=2):
        by_source[row["source"]].append((number, row))

    def exclude(row, record, reason):
        report["excluded"][reason] += 1
        report["examples_excluded"].append((row["file"], reason))
        excluded.append({"segment_id": row["file"], "source_record_id": row["source"], "reason": reason,
                         "label": (record.phoneme if record is not None else row.get("xpf", "")),
                         "split": record.split if record is not None else "",
                         "speaker_unit": record.speaker if record is not None else ""})

    for source_name in sorted(by_source):
        path = files.get(source_name)
        if path is None:
            for _, row in by_source[source_name]:
                exclude(row, records.get(row["file"]), "source_missing")
            continue
        source_audio = read_audio(path)
        source = _mono(source_audio)
        identity = pcm_identity(source_audio)
        rate = source_audio.sample_rate
        tolerance = tolerance_lsb / 32768.0
        for number, row in by_source[source_name]:
            record = records.get(row["file"])
            if record is None:
                exclude(row, None, "not_in_dataset")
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
            segment_hash = record.pcm_hash
            if verify:
                segment_audio = read_audio(record.path)
                if segment_audio.sample_rate != rate:
                    exclude(row, record, "sample_rate_differs")
                    continue
                located = _locate(source, _mono(segment_audio), declared, tolerance, int(search_s * rate))
                if located is None:
                    exclude(row, record, "not_found_in_source")
                    continue
                start, how = located
                length = len(segment_audio.samples)
                segment_hash = pcm_identity(segment_audio)["pcm_sha256"]
            else:
                start, how = declared, "declared"
                length = int(round(float(row["end_sec"]) * rate)) - declared
            report["verification"][how] += 1
            provenance = json.dumps({"segments_info": info.name, "row": number, "source_path": str(path.relative_to(root))
                                     if path.is_relative_to(root) else path.name, "located": how,
                                     "declared_start": declared, "record_origin": record.origin,
                                     "origin_evidence": record.origin_evidence}, sort_keys=True)
            segments.append(Segment(row["file"], source_name, label, row.get("prev", ""), row.get("next", ""),
                                    start, start + length, rate, record.split, record.speaker, how,
                                    speaker_unit_kind=record.speaker_unit, raw_speaker=record.raw_speaker,
                                    source_client_id=record.source_client_id,
                                    source_pcm_sha256=identity["pcm_sha256"], segment_pcm_sha256=segment_hash,
                                    condition=record.condition, emotion=record.emotion, provenance=provenance,
                                    identity_confidence=_identity_confidence(record)))
    splits_by_source: dict[str, set] = defaultdict(set)
    splits_by_unit: dict[str, set] = defaultdict(set)
    for segment in segments:
        splits_by_source[segment.source].add(segment.split)
        splits_by_unit[segment.unit].add(segment.split)
    leaks = sorted(name for name, splits in splits_by_source.items() if len(splits) > 1)
    unit_leaks = sorted(name for name, splits in splits_by_unit.items() if len(splits) > 1)
    if leaks or unit_leaks:
        raise ContextLeakError(f"Source recordings in several partitions: {leaks[:10]}; speaker units: {unit_leaks[:10]}")
    split_of_source = {name: next(iter(values)) for name, values in splits_by_source.items()}
    for item in excluded:
        if not item["split"]:
            item["split"] = split_of_source.get(item["source_record_id"], "")
    units_per_source = {name: len({s.unit for s in segments if s.source == name}) for name in splits_by_source}
    report.update({"segments": len(segments), "sources": len(splits_by_source),
                   "segments_by_split": dict(Counter(s.split for s in segments)),
                   "sources_by_split": dict(Counter(split_of_source.values())),
                   "units_per_source_max": max(units_per_source.values(), default=0),
                   "speaker_units": dataset.speaker_units if hasattr(dataset, "speaker_units") else None,
                   "excluded": dict(report["excluded"]), "verification": dict(report["verification"]),
                   "label_notation": dict(report["label_notation"])})
    return ContextCorpus(root, segments, files, report, excluded)


def admissibility(segments: Sequence[Segment], config: MeasureConfig) -> list[dict]:
    """Per resolution and partition: segments long enough for one strictly internal frame (window plus
    its lag sample); the others need the context -- never extrapolated from the segment alone."""
    rows = []
    for spec in config.specs(segments[0].sample_rate if segments else 16000):
        for split in sorted({segment.split for segment in segments}):
            chosen = [segment for segment in segments if segment.split == split]
            internal = sum(1 for segment in chosen if segment.stop - segment.start >= spec.size + 1)
            rows.append({"window_ms": spec.size * 1000 / chosen[0].sample_rate if chosen else None,
                         "split": split, "segments": len(chosen), "internal_admissible": internal,
                         "context_only": len(chosen) - internal})
    return rows


# ------------------------------------------------------------------------------------------------- measuring

def measurement_key(config: MeasureConfig, identity: Mapping, mode: str, start: int, stop: int) -> str:
    """Acoustic identity of one measurement: source PCM hash, sample rate, length, channels, the channel
    used, measurement / surface / context revisions, the full configuration, the interval and the mode."""
    text = json.dumps({"config": config.to_dict(), "config_key": config.key(), "measurement": MEASUREMENT_REVISION,
                       "surfaces": SURFACES_REVISION, "context": CONTEXT_REVISION,
                       "source": {key: identity[key] for key in ("pcm_sha256", "sample_rate", "length", "channels",
                                                                 "channel_used")},
                       "mode": mode, "interval": [int(start), int(stop)]}, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def _measure_source(task) -> list[tuple]:
    """Measurements of one source recording: ``task = (path, identity, items, config)`` with ``items`` a
    list of ``(key, mode, start, stop)``. The source is analysed and described once for every context
    item; internal / isolated items use the interval's samples only."""
    from .tracking import describe

    path, identity, items, config_dict = task
    config = MeasureConfig.from_dict(config_dict)
    audio = read_audio(path)
    if pcm_identity(audio)["pcm_sha256"] != identity["pcm_sha256"]:
        raise ContextError(f"{path} changed while it was being measured")
    samples = _mono(audio)
    rate = audio.sample_rate
    context = None
    results = []
    for key, mode, start, stop in items:
        if mode == "context" and context is None:
            full = analyze(samples, rate, config)
            context = (full, describe(full), [resolution.peaks() for resolution in full.resolutions])
        measured = measure_interval(samples, rate, start, stop, mode, config, context=context)
        results.append((key, mode, measured))
    return results


class MeasureCache:
    """SQLite store of interval measurements keyed by acoustic identity (:func:`measurement_key`)."""

    def __init__(self, path: str | Path):
        path = Path(path)
        if path.suffix != ".sqlite":
            path.mkdir(parents=True, exist_ok=True)
            path = path / "measures.sqlite"
        self.path = path
        self.connection = sqlite3.connect(path)
        self.connection.executescript(
            "CREATE TABLE IF NOT EXISTS layouts (layout TEXT PRIMARY KEY, names TEXT, support_names TEXT);"
            "CREATE TABLE IF NOT EXISTS measures (key TEXT PRIMARY KEY, layout TEXT, mode TEXT, identity TEXT,"
            " vals BLOB, states BLOB, support BLOB);")

    def close(self) -> None:
        self.connection.close()

    def get(self, key: str) -> IntervalMeasures | None:
        row = self.connection.execute("SELECT m.vals, m.states, m.support, l.names, l.support_names FROM measures m "
                                      "JOIN layouts l ON l.layout = m.layout WHERE m.key = ?", (key,)).fetchone()
        if row is None:
            return None
        return IntervalMeasures(json.loads(row[3]), np.frombuffer(row[0], dtype=np.float64).copy(),
                                np.frombuffer(row[1], dtype=np.int8).copy(), json.loads(row[4]),
                                np.frombuffer(row[2], dtype=np.float64).copy())

    def put(self, key: str, mode: str, identity: Mapping, measured: IntervalMeasures) -> None:
        names, support_names = json.dumps(measured.names), json.dumps(measured.support_names)
        layout = hashlib.sha256((names + support_names).encode()).hexdigest()
        with self.connection:
            self.connection.execute("INSERT OR IGNORE INTO layouts VALUES (?, ?, ?)", (layout, names, support_names))
            self.connection.execute("INSERT OR REPLACE INTO measures VALUES (?, ?, ?, ?, ?, ?, ?)",
                                    (key, layout, mode, json.dumps(dict(identity), sort_keys=True),
                                     np.asarray(measured.values, dtype=np.float64).tobytes(),
                                     np.asarray(measured.states, dtype=np.int8).tobytes(),
                                     np.asarray(measured.support, dtype=np.float64).tobytes()))

    def count(self) -> int:
        return int(self.connection.execute("SELECT COUNT(*) FROM measures").fetchone()[0])


@dataclass
class ContextTable:
    """Descriptors (columns) of segments (rows) with their states and support; ``meta`` groups and
    validates only (:data:`METADATA_FIELDS`)."""

    names: list[str]
    values: np.ndarray
    states: np.ndarray
    meta: list[dict]
    support_names: list[str] = field(default_factory=list)
    support: np.ndarray | None = None
    stats: dict = field(default_factory=dict)

    def column(self, name: str) -> tuple[np.ndarray, np.ndarray]:
        index = self.names.index(name)
        return self.values[:, index], self.states[:, index]

    def support_column(self, name: str) -> np.ndarray:
        return self.support[:, self.support_names.index(name)]

    def rows(self, splits: Iterable[str], *, include_excluded: bool = False) -> np.ndarray:
        wanted = set(splits)
        return np.asarray([index for index, item in enumerate(self.meta) if item["split"] in wanted
                           and (include_excluded or not item.get("excluded_reason"))], dtype=np.int64)

    def save(self, path: str | Path) -> None:
        support = self.support if self.support is not None else np.zeros((len(self.meta), 0))
        np.savez_compressed(path, names=np.asarray(self.names), values=self.values, states=self.states,
                            meta=np.asarray(json.dumps(self.meta, ensure_ascii=False)),
                            support_names=np.asarray(self.support_names, dtype=str), support=support)

    @classmethod
    def load(cls, path: str | Path) -> "ContextTable":
        with np.load(path, allow_pickle=False) as data:
            support_names = [str(name) for name in data["support_names"]] if "support_names" in data else []
            support = data["support"] if "support" in data else None
            return cls([str(name) for name in data["names"]], data["values"], data["states"],
                       json.loads(str(data["meta"])), support_names, support)


def measure_context(corpus: ContextCorpus, cache: str | Path, *, config: MeasureConfig | None = None,
                    splits: Sequence[str] = DISCOVERY_SPLITS, modes: Sequence[str] = MODES, workers: int = 1,
                    max_sources: int | None = None, allow_test: bool = False, progress: Callable | None = None,
                    keep_excluded: bool = True) -> ContextTable:
    """Measure every selected segment in every mode (RESUME through :class:`MeasureCache`: a measurement
    whose acoustic identity is stored is not recomputed; metadata is always joined from ``corpus``).

    Segments excluded by a declared rule are rows with every state ``EXCLUDED`` and their reason
    (``keep_excluded``). TEST is measured only with ``allow_test=True`` (final evaluation) and never by the
    discovery functions."""
    config = config or MeasureConfig()
    if "test" in splits and not allow_test:
        raise ContextError("TEST is not measured for discovery (allow_test=True only for the final evaluation)")
    for mode in modes:
        if mode not in MODES:
            raise ContextError(f"Unknown mode {mode!r}")
    store = MeasureCache(cache)
    grouped = {name: items for name, items in corpus.by_source().items() if items[0].split in set(splits)}
    names_sorted = sorted(grouped)[:max_sources] if max_sources else sorted(grouped)
    tasks, keys, identities = [], {}, {}
    stats = Counter()
    for name in names_sorted:
        audio = read_audio(corpus.sources[name])
        identity = pcm_identity(audio)
        identities[name] = identity
        missing = []
        for segment in grouped[name]:
            if segment.source_pcm_sha256 and segment.source_pcm_sha256 != identity["pcm_sha256"]:
                raise ContextError(f"{name} changed after the segments were located (reload the corpus)")
            for mode in modes:
                key = measurement_key(config, identity, mode, segment.start, segment.stop)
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
        for key, mode, measured in results:
            store.put(key, mode, identities[name], measured)
        done.append(name)
        if progress:
            progress(len(done), len(tasks))

    if workers > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(workers) as pool:
            for (name, _), results in zip(tasks, pool.map(_measure_source, [task for _, task in tasks])):
                save(name, results)
    else:
        for name, task in tasks:
            save(name, _measure_source(task))
    all_names, support_names, values, states, support, meta = None, None, [], [], [], []
    for name in names_sorted:
        for segment in grouped[name]:
            row_names, row_values, row_states, row_support_names, row_support = [], [], [], [], []
            for mode in modes:
                measured = store.get(keys[(segment.file, mode)])
                row_names += measured.names
                row_values.append(measured.values)
                row_states.append(measured.states)
                row_support_names += measured.support_names
                row_support.append(measured.support)
            if all_names is None:
                all_names, support_names = row_names, row_support_names
            elif row_names != all_names or row_support_names != support_names:
                raise ContextError("Descriptor layout differs between segments (mixed configuration?)")
            values.append(np.concatenate(row_values))
            states.append(np.concatenate(row_states))
            support.append(np.concatenate(row_support))
            item = segment.metadata()
            item["measurement_keys"] = {mode: keys[(segment.file, mode)] for mode in modes}
            meta.append(item)
    store.close()
    if keep_excluded and all_names is not None:
        for item in corpus.excluded:
            if item["split"] in set(splits) and (not max_sources or item["source_record_id"] in grouped
                                                 and item["source_record_id"] in names_sorted):
                values.append(np.full(len(all_names), np.nan))
                states.append(np.full(len(all_names), EXCLUDED, dtype=np.int8))
                support.append(np.full(len(support_names), np.nan))
                meta.append({key: item.get(key, "") for key in METADATA_FIELDS} | {
                    "segment_id": item["segment_id"], "file": item["segment_id"], "source": item["source_record_id"],
                    "unit": item["speaker_unit"], "excluded_reason": item["reason"], "duration_s": math.nan})
                stats["excluded_rows"] += 1
    check_inputs(all_names or [])
    return ContextTable(all_names or [], np.asarray(values), np.asarray(states, dtype=np.int8), meta,
                        support_names or [], np.asarray(support), dict(stats))


# ------------------------------------------------------------------------------------------------- analysis

def _base(name: str) -> tuple[str, str]:
    mode, rest = name.split(":", 1)
    return mode, rest


def compare_modes(table: ContextTable, splits: Sequence[str] = ("train",), pairs=(("isolated", "context"),
                                                                                  ("internal", "context"))) -> dict:
    """Coverage (PRESENT / ABSENT / UNMEASURABLE) of every descriptor in every mode (EXCLUDED rows counted
    apart), and the agreement of pairs of modes on the segments where both are PRESENT."""
    _refuse_test(splits)
    rows = table.rows(splits)
    excluded_rows = len(table.rows(splits, include_excluded=True)) - len(rows)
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
    return {"rows": int(len(rows)), "excluded_rows": int(excluded_rows), "splits": list(splits),
            "coverage": coverage, "agreement": agreement}


def _rank_correlation(x: np.ndarray, y: np.ndarray) -> float:
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    if np.std(rx) == 0 or np.std(ry) == 0:
        return math.nan
    return float(np.corrcoef(rx, ry)[0, 1])


def _refuse_test(splits: Iterable[str]) -> None:
    if "test" in set(splits):
        raise ContextError("TEST is never used for discovery")


def _benjamini_hochberg(p_values: np.ndarray, alpha: float) -> np.ndarray:
    order = np.argsort(p_values)
    ranked = p_values[order] * len(p_values) / (np.arange(len(p_values)) + 1)
    passed = np.zeros(len(p_values), dtype=bool)
    below = np.flatnonzero(ranked <= alpha)
    if len(below):
        passed[order[:below[-1] + 1]] = True
    return passed


def _holm(p_values: np.ndarray, alpha: float) -> np.ndarray:
    order = np.argsort(p_values)
    thresholds = alpha / (len(p_values) - np.arange(len(p_values)))
    failing = np.flatnonzero(p_values[order] > thresholds)
    passed = np.zeros(len(p_values), dtype=bool)
    passed[order[:failing[0] if len(failing) else len(p_values)]] = True
    return passed


def _one_way_p(x: np.ndarray, groups: np.ndarray) -> float:
    """The naive one-way F test (every observation independent) -- reported only to show the effect of
    pseudo-replication; never used for a decision."""
    labels, inverse = np.unique(groups, return_inverse=True)
    k, n = len(labels), len(x)
    if n <= k or k < 2:
        return math.nan
    means = np.bincount(inverse, weights=x) / np.bincount(inverse)
    between = float(np.sum(np.bincount(inverse) * (means - x.mean()) ** 2))
    within = float(np.sum((x - means[inverse]) ** 2))
    if within <= 0:
        return 0.0
    return float(f_distribution.sf((between / (k - 1)) / (within / (n - k)), k - 1, n - k))


def _within_source_stats(y: np.ndarray, groups: np.ndarray, sources: np.ndarray, duration: np.ndarray, k: int) -> dict:
    """Per-source sufficient statistics of the fixed-effects model ``y ~ source + neighbour + duration``
    (within-source centred): additive over sources, so a cluster bootstrap is a weighted sum."""
    labels, source_index = np.unique(sources, return_inverse=True)
    s = len(labels)
    counts = np.bincount(source_index, minlength=s).astype(float)
    y_mean = np.bincount(source_index, weights=y, minlength=s) / counts
    d_mean = np.bincount(source_index, weights=duration, minlength=s) / counts
    yc, dc = y - y_mean[source_index], duration - d_mean[source_index]
    cell = source_index * k + groups
    group_counts = np.bincount(cell, minlength=s * k).reshape(s, k)
    syy = np.bincount(source_index, weights=yc * yc, minlength=s)
    syd = np.bincount(source_index, weights=yc * dc, minlength=s)
    sdd = np.bincount(source_index, weights=dc * dc, minlength=s)
    syg = np.bincount(cell, weights=yc, minlength=s * k).reshape(s, k)          # = sum D_c * y_c
    sdg = np.bincount(cell, weights=dc, minlength=s * k).reshape(s, k)
    # D_c' D_c per source: diag(c) - c c' / n
    sgg = np.einsum("sk,kl->skl", group_counts, np.eye(k)) - group_counts[:, :, None] * group_counts[:, None, :] / counts[:, None, None]
    return {"syy": syy, "syd": syd, "sdd": sdd, "syg": syg, "sdg": sdg, "sgg": sgg, "counts": counts,
            "group_counts": group_counts, "source_index": source_index, "yc": yc, "dc": dc}


def _partial_fit(syy, syd, sdd, syg, sdg, sgg, *, use_duration: bool):
    """Residual sums of squares of the reduced (duration) and full (neighbour + duration) models from
    aggregated statistics; leading axes are batch axes (bootstrap / permutations). Returns (RSS0, RSS1, df1)."""
    if use_duration:
        with np.errstate(divide="ignore", invalid="ignore"):
            rss0 = syy - np.where(sdd > 0, syd ** 2 / np.where(sdd > 0, sdd, 1), 0.0)
        top = np.concatenate([sgg, sdg[..., :, None]], axis=-1)
        bottom = np.concatenate([sdg, sdd[..., None]], axis=-1)[..., None, :]
        xtx = np.concatenate([top, bottom], axis=-2)
        xty = np.concatenate([syg, syd[..., None]], axis=-1)
    else:
        rss0 = syy
        xtx, xty = sgg, syg
    inverse = np.linalg.pinv(xtx, hermitian=True)
    explained = np.einsum("...i,...ij,...j->...", xty, inverse, xty)
    rss1 = syy - explained
    return rss0, rss1


def _restricted_permutations(groups: np.ndarray, source_index: np.ndarray, permutations: int, rng) -> np.ndarray:
    """``permutations`` relabellings of ``groups`` shuffled within each source only (B x n)."""
    keys = source_index[None, :] * 2.0 + rng.random((permutations, len(groups)))
    order = np.argsort(keys, axis=1)
    base = np.argsort(source_index, kind="stable")
    # base[j] and order[b, j] are positions of the same source (both enumerate the source blocks in order):
    # position base[j] receives the label of position order[b, j]
    result = np.empty((permutations, len(groups)), dtype=groups.dtype)
    result[:, base] = groups[order]
    return result


def neighbour_effect(y: np.ndarray, groups: np.ndarray, sources: np.ndarray, duration: np.ndarray, *,
                     permutations: int = 999, bootstrap: int = 200, min_sources: int = 5,
                     rng: np.random.Generator | None = None) -> dict:
    """Effect of the neighbour identity on ``y`` for one target label, accounting for the recording.

    Model: ``y = source mean + neighbour effect + beta * duration + error`` (fixed source effects absorb
    the recording and speaker; duration is a within-source covariate; type-II test of the neighbour term,
    valid with unbalanced groups). Returns the partial F test, a *restricted* permutation p-value
    (neighbour labels shuffled within each source, so the dependence of observations of one recording is
    kept), the partial eta^2 with a cluster-bootstrap (resampling recordings) 95% interval, the null mean
    of eta^2, assumption diagnostics (residual skewness / kurtosis, group variance ratio) and whether the
    data can separate the effect at all (informative recordings, confounding with duration)."""
    rng = rng or np.random.default_rng(0)
    labels, groups = np.unique(groups, return_inverse=True)
    k, n = len(labels), len(y)
    stats = _within_source_stats(y, groups, sources, duration, k)
    informative = int(np.sum((stats["group_counts"] > 0).sum(axis=1) >= 2))
    s = len(stats["counts"])
    use_duration = bool(np.sum(stats["sdd"]) > 1e-12 * max(1.0, float(np.sum(duration ** 2))))
    totals = {key: stats[key].sum(axis=0) for key in ("syy", "syd", "sdd", "syg", "sdg", "sgg")}
    rss0, rss1 = _partial_fit(**totals, use_duration=use_duration)
    rank_full = int(np.linalg.matrix_rank(totals["sgg"])) if k > 1 else 0
    df1 = rank_full
    df2 = int(n - s - df1 - (1 if use_duration else 0))
    result = {"values": int(n), "groups": int(k), "sources": int(s), "informative_sources": informative,
              "group_sizes": {str(label): int(count) for label, count in zip(labels, np.bincount(groups, minlength=k))},
              "df1": df1, "df2": df2, "duration_covariate": use_duration}
    # how much of the neighbour contrast duration already explains (within source)
    if use_duration and k > 1:
        projected = totals["sdg"] @ np.linalg.pinv(totals["sgg"], hermitian=True) @ totals["sdg"]
        result["duration_neighbour_r2"] = float(projected / totals["sdd"]) if totals["sdd"] > 0 else math.nan
    else:
        result["duration_neighbour_r2"] = math.nan
    if informative < min_sources or df1 < 1 or df2 < 2 or not rss0 > 0:
        result.update({"status": "INSUFFICIENT", "reason": f"{informative} recordings with >= 2 neighbour groups"
                       if informative < min_sources else "too few degrees of freedom"})
        return result
    if result["duration_neighbour_r2"] > 0.9:
        result.update({"status": "INSUFFICIENT", "reason": "neighbour identity confounded with duration (R^2 > 0.9)"})
        return result
    ss = max(0.0, float(rss0 - rss1))
    rss1 = max(float(rss1), 0.0)
    statistic = (ss / df1) / (rss1 / df2) if rss1 > 0 else math.inf
    result["f"] = float(statistic)
    result["p_f"] = float(f_distribution.sf(statistic, df1, df2)) if np.isfinite(statistic) else 0.0
    result["partial_eta_squared"] = ss / (ss + rss1) if ss + rss1 > 0 else 0.0
    # assumptions: residuals of the full model, within-group variances
    beta_inverse = np.linalg.pinv(np.block([[totals["sgg"], totals["sdg"][:, None]], [totals["sdg"][None, :], np.array([[totals["sdd"]]])]])
                                  if use_duration else totals["sgg"], hermitian=True)
    xty = np.concatenate([totals["syg"], [totals["syd"]]]) if use_duration else totals["syg"]
    beta = beta_inverse @ xty
    dummy = np.zeros((n, k))
    dummy[np.arange(n), groups] = 1.0
    source_index = stats["source_index"]
    dummy_c = dummy - (stats["group_counts"] / stats["counts"][:, None])[source_index]
    design = np.concatenate([dummy_c, stats["dc"][:, None]], axis=1) if use_duration else dummy_c
    residual = stats["yc"] - design @ beta
    scale = residual.std()
    skew = float(np.mean(residual ** 3) / scale ** 3) if scale > 0 else 0.0
    kurt = float(np.mean(residual ** 4) / scale ** 4 - 3) if scale > 0 else 0.0
    variances = [residual[groups == g].var(ddof=1) for g in range(k) if np.sum(groups == g) >= 3]
    ratio = float(max(variances) / min(variances)) if variances and min(variances) > 0 else math.inf
    result.update({"residual_skewness": skew, "residual_excess_kurtosis": kurt, "group_variance_ratio": ratio,
                   "assumptions_ok": bool(abs(skew) <= 2 and kurt <= 7 and ratio <= 4)})
    # restricted permutations: within-source relabelling; D_c'D_c is invariant, the group sums change
    if permutations:
        permuted = _restricted_permutations(groups, source_index, permutations, rng)
        offsets = (np.arange(permutations)[:, None] * k + permuted).ravel()
        syg = np.bincount(offsets, weights=np.tile(stats["yc"], permutations), minlength=permutations * k).reshape(permutations, k)
        sdg = np.bincount(offsets, weights=np.tile(stats["dc"], permutations), minlength=permutations * k).reshape(permutations, k)
        batch = {"syy": np.full(permutations, totals["syy"]), "syd": np.full(permutations, totals["syd"]),
                 "sdd": np.full(permutations, totals["sdd"]), "syg": syg, "sdg": sdg,
                 "sgg": np.broadcast_to(totals["sgg"], (permutations, k, k))}
        null0, null1 = _partial_fit(**batch, use_duration=use_duration)
        null_ss = np.maximum(null0 - null1, 0.0)
        # with duration, RSS0 also changes under relabelling only through nothing (it does not depend on D)
        null_eta = null_ss / np.maximum(null_ss + np.maximum(null1, 0.0), 1e-300)
        result["p_permutation"] = float((np.sum(null_eta >= result["partial_eta_squared"] - 1e-12) + 1) / (permutations + 1))
        result["null_eta_squared_mean"] = float(np.mean(null_eta))
    # cluster bootstrap over recordings
    if bootstrap:
        weights = rng.multinomial(s, np.full(s, 1.0 / s), size=bootstrap).astype(float)
        batch = {key: np.tensordot(weights, stats[key], axes=(1, 0)) for key in ("syy", "syd", "sdd", "syg", "sdg", "sgg")}
        boot0, boot1 = _partial_fit(**batch, use_duration=use_duration)
        boot_ss = np.maximum(boot0 - boot1, 0.0)
        eta = boot_ss / np.maximum(boot_ss + np.maximum(boot1, 0.0), 1e-300)
        result["eta_squared_ci95"] = [float(np.percentile(eta, 2.5)), float(np.percentile(eta, 97.5))]
    # partial eta^2 is biased upwards when the recording effects use many degrees of freedom: its null
    # expectation (restricted-permutation mean; without permutations the exact Beta(df1/2, df2/2) mean under
    # normal errors) is subtracted, and the effect size reported is the excess over chance
    expected = result.get("null_eta_squared_mean", df1 / (df1 + df2))
    result["eta_squared_null_expected"] = float(expected)
    result["eta_squared_excess"] = float(result["partial_eta_squared"] - expected)
    if "eta_squared_ci95" in result:
        result["eta_squared_excess_ci95"] = [value - float(expected) for value in result["eta_squared_ci95"]]
    result["status"] = "TESTED"
    return result


def context_dependence(table: ContextTable, columns: Sequence[str] | None = None, *,
                       formulas: Mapping[str, Callable[[FeatureView], float]] | None = None,
                       splits: Sequence[str] = ("train",), side: Sequence[str] = ("prev", "next"),
                       min_group: int = 5, min_sources: int = 5, permutations: int = 999, bootstrap: int = 200,
                       alpha: float = 0.05, effect_size: float = 0.06, seed: int = 0) -> dict:
    """Does a descriptor / formula of a target label change with the identity of its neighbours, beyond
    the recording (speaker) and the segment duration?

    For each (column or formula, target label, side): PRESENT values of the target, neighbour groups with at
    least ``min_group`` values; :func:`neighbour_effect` (fixed recording effects, duration covariate,
    restricted permutations within recordings, cluster bootstrap). The p-value used is the partial F
    p-value when its assumptions hold, otherwise the restricted-permutation p-value; Benjamini-Hochberg over
    *all* tests (FDR ``alpha``); the Holm (FWER) count is reported too.

    Effect size: the excess of the partial eta^2 over its null expectation (``eta_squared_excess``, with the
    bootstrap interval shifted by the same amount): with many recordings and few values each, the raw partial
    eta^2 of pure noise is far from 0. ``material``: DEPENDENT with an excess >= ``effect_size``.

    Verdicts: ``DEPENDENT`` (passes BH), ``NOT_DETECTED`` (with the 95% interval of the effect: a
    non-significant test is not evidence of independence; ``bounded_below_effect`` when the whole interval of
    the excess is under ``effect_size``), ``INSUFFICIENT`` (fewer than ``min_sources`` recordings with two neighbour
    groups, too few degrees of freedom, or neighbour confounded with duration: the data cannot separate the
    effect). The naive one-way F count (observations treated as independent) is reported for comparison."""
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
    sources = np.asarray([table.meta[row].get("source_record_id") or table.meta[row].get("source", "") for row in rows])
    durations = np.asarray([float(table.meta[row].get("duration_s", math.nan)) for row in rows])
    if not np.all(np.isfinite(durations)):
        durations = np.where(np.isfinite(durations), durations, 0.0)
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
                effect = neighbour_effect(values[mask], context[mask], sources[mask], durations[mask],
                                          permutations=permutations, bootstrap=bootstrap, min_sources=min_sources,
                                          rng=rng)
                effect.update({"descriptor": name, "side": neighbour, "target": str(target),
                               "naive_p_f": _one_way_p(values[mask], context[mask])})
                tests.append(effect)
    tested = [test for test in tests if test["status"] == "TESTED"]
    for test in tested:
        test["p_used"] = test["p_f"] if test["assumptions_ok"] or "p_permutation" not in test else test["p_permutation"]
        test["p_source"] = "partial_F" if test["p_used"] == test["p_f"] else "restricted_permutation"
    if tested:
        p = np.asarray([test["p_used"] for test in tested])
        passed, holm = _benjamini_hochberg(p, alpha), _holm(p, alpha)
        for test, flag, strict in zip(tested, passed, holm):
            test["verdict"] = "DEPENDENT" if flag else "NOT_DETECTED"
            test["holm"] = bool(strict)
            ci = test.get("eta_squared_excess_ci95", [math.nan, math.nan])
            test["bounded_below_effect"] = bool(not flag and ci[1] < effect_size)
            test["material"] = bool(flag and test["eta_squared_excess"] >= effect_size)
    for test in tests:
        if test["status"] != "TESTED":
            test["verdict"] = "INSUFFICIENT"
            test["material"] = False
    naive = [test for test in tests if np.isfinite(test.get("naive_p_f", math.nan))]
    naive_passed = _benjamini_hochberg(np.asarray([test["naive_p_f"] for test in naive]), alpha) if naive else []

    def summarise(items):
        verdicts = Counter(test["verdict"] for test in items)
        tested_items = [test for test in items if test["verdict"] != "INSUFFICIENT"]
        eta = [test["partial_eta_squared"] for test in tested_items]
        excess = [test["eta_squared_excess"] for test in tested_items]
        return {"tests": len(items), "dependent": verdicts["DEPENDENT"], "not_detected": verdicts["NOT_DETECTED"],
                "insufficient": verdicts["INSUFFICIENT"], "material": sum(test["material"] for test in items),
                "bounded_below_effect": sum(test.get("bounded_below_effect", False) for test in items),
                "fraction_dependent": verdicts["DEPENDENT"] / len(tested_items) if tested_items else math.nan,
                "median_partial_eta_squared": float(np.median(eta)) if eta else math.nan,
                "median_eta_squared_excess": float(np.median(excess)) if excess else math.nan}

    by_descriptor = {name: summarise([test for test in tests if test["descriptor"] == name])
                     for name in dict.fromkeys(test["descriptor"] for test in tests)}
    by_mode = {mode: summarise([test for test in tests if test["descriptor"].split(":", 1)[0] == mode])
               for mode in dict.fromkeys(test["descriptor"].split(":", 1)[0] for test in tests)}
    by_side = {name: summarise([test for test in tests if test["side"] == name]) for name in side}
    calibration = [(test["p_f"], test["p_permutation"]) for test in tested if "p_permutation" in test]
    return {"splits": list(splits), "tests": tests, "by_descriptor": by_descriptor, "by_mode": by_mode,
            "by_side": by_side, "permutations": permutations, "bootstrap": bootstrap, "alpha": alpha,
            "min_group": min_group, "min_sources": min_sources, "effect_size": effect_size,
            "naive_one_way": {"tests": len(naive), "passed_bh": int(np.sum(naive_passed))},
            "holm_passed": sum(test.get("holm", False) for test in tested),
            "assumptions_ok_fraction": float(np.mean([test["assumptions_ok"] for test in tested])) if tested else math.nan,
            "f_vs_permutation": {"tests": len(calibration),
                                 "agreement_at_alpha": float(np.mean([(a <= alpha) == (b <= alpha) for a, b in calibration]))
                                 if calibration else math.nan},
            "method": ("fixed recording effects + within-recording duration covariate, type-II partial F; "
                       "restricted permutations within recordings; cluster bootstrap over recordings; "
                       "BH over all tests (Holm reported)")}


def jsonable(value):
    """JSON-safe copy of a report: non-finite numbers become ``None`` (stated as such in the report)."""
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    if isinstance(value, (np.floating, float)):
        return float(value) if math.isfinite(float(value)) else None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.ndarray):
        return jsonable(value.tolist())
    return value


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
                                max_sources=max_sources, keep_excluded=False)
        for index, name in enumerate(table.names):
            if name.endswith(":energy_db") or name.endswith(":long_tracks"):
                states = table.states[:, index]
                values = table.values[:, index]
                rows.append({"config": label, "descriptor": name, "segments": int(len(states)),
                             "present": float(np.mean(states == PRESENT)),
                             "absent": float(np.mean(states == ABSENT)),
                             "unmeasurable": float(np.mean(states == UNMEASURABLE)),
                             "mean_value_present": float(np.mean(values[states == PRESENT])) if np.any(states == PRESENT) else None})
    return rows


__all__ = ["ContextCorpus", "ContextError", "ContextLeakError", "ContextTable", "DISCOVERY_SPLITS", "FeatureView",
           "FORBIDDEN_INPUTS", "METADATA_FIELDS", "jsonable", "MeasureCache", "Segment", "admissibility", "check_inputs",
           "compare_modes", "context_dependence", "explore_parameters", "interval_descriptors", "load_context",
           "measure_context", "measurement_key", "neighbour_effect", "pcm_identity"]
