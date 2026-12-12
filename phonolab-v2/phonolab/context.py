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
from .measurement import MEASUREMENT_REVISION, MeasureConfig, analyze, interior_anchors
from .provenance import PRODUCER_RECORD_FIELDS
from .surfaces import (ABSENT, EXCLUDED, MODES, PRESENT, SURFACES_REVISION, UNMEASURABLE, IntervalMeasures,
                       interval_descriptors, measure_interval)

#: AC-13 (L20) leaves the revision at C4: the location decides *which* interval is measured, not how an interval is
#: measured, so the measurement keys (source identity + interval) stay valid; a table located before L20 is caught
#: by its rows -- the interval and the location state are compared with the event set
#: (:data:`PROVENANCE_ROW_FIELDS`)
CONTEXT_REVISION = "C4"
DISCOVERY_SPLITS = ("train", "val")
#: Metadata that may group or validate results but is never an input of a descriptor or a formula.
FORBIDDEN_INPUTS = ("speaker", "source", "split", "partition", "group", "file", "record", "client", "prev",
                    "next", "neighbour", "neighbor", "word", "transcript", "label", "phoneme", "unit", "id")
#: Metadata fields of every row (``ContextTable.meta``); never acoustic, never part of a cache key.
METADATA_FIELDS = ("segment_id", "label", "split", "speaker_unit", "speaker_unit_kind", "raw_speaker",
                   "source_client_id", "source_record_id", "source_pcm_sha256", "segment_pcm_sha256",
                   "start", "stop", "sample_rate", "prev", "next", "condition", "emotion", "provenance",
                   "identity_confidence", "verification", "speaker_identity", "speaker_identity_state",
                   "speaker_identity_link")


class ContextError(ValueError):
    pass


class ContextIntegrityError(ContextError):
    """DSR-25 (L17): the arrays of a saved stage C table are not the ones produced (content digest) or do not form
    a valid table (shapes, names, states)."""


#: DSR-25 (L17): the states a stage C table stores
TABLE_STATES = (ABSENT, PRESENT, UNMEASURABLE, EXCLUDED)


def check_table_arrays(names, values, states, meta, support_names, support, *, source="stage C table") -> None:
    """DSR-25 (L17): a stage C table is a (rows x names) matrix of values and states with one metadata object per
    row; names and support names unique; states of :data:`TABLE_STATES`. Applied to every loaded table, also to
    one written before L17 (which has no content digest)."""
    problems = []
    rows = len(meta) if isinstance(meta, list) else -1
    if rows < 0 or any(not isinstance(item, dict) for item in meta):
        problems.append("metadata is not a list of objects")
    if len(set(names)) != len(names):
        problems.append("repeated descriptor names")
    if np.shape(values) != (rows, len(names)) or np.shape(states) != (rows, len(names)):
        problems.append(f"values {np.shape(values)} / states {np.shape(states)} are not ({rows}, {len(names)})")
    elif np.size(states) and not np.isin(states, TABLE_STATES).all():
        problems.append(f"states outside {TABLE_STATES}")
    if len(set(support_names)) != len(support_names):
        problems.append("repeated support names")
    if support is not None and np.shape(support) != (rows, len(support_names)):
        problems.append(f"support {np.shape(support)} is not ({rows}, {len(support_names)})")
    if problems:
        raise ContextIntegrityError(f"{source}: TABLE_STRUCTURE_INVALID -- " + "; ".join(problems))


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
    #: AC-13 (L20): "exact" (identical at the declared position), "approximate" (within the tolerance at the declared
    #: position, the only plausible one), "searched" (identical elsewhere, the only identical position),
    #: "searched_approximate" (within the tolerance elsewhere, the only plausible position), "declared" (not verified)
    verification: str
    speaker_unit_kind: str = "unverified"
    raw_speaker: str = ""
    source_client_id: str = ""
    source_pcm_sha256: str = ""
    segment_pcm_sha256: str = ""
    condition: str = ""
    emotion: str = ""
    provenance: str = ""
    identity_confidence: str = "unverified"
    #: ST-16 / DSR-30: the loader's identity of the record (``phonolab.dataset.SPEAKER_IDENTITY_STATES``); ``unit``
    #: stays the conservative group of linked aliases and accounts
    speaker_identity: str = ""
    speaker_identity_state: str = ""
    speaker_identity_link: str = ""

    @property
    def segment_id(self) -> str:
        return self.file

    @property
    def observation_id(self) -> str:
        """DSR-29: the physical interval (source recording, first and last-plus-one sample). Two annotations of
        the same interval share it; it is not part of :meth:`metadata` (no digest or cache key changes)."""
        return observation_key(self.source, self.start, self.stop)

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
    #: DSR-29: entries that were the same observation as a kept segment (an identical repeated row of
    #: ``segments_info``, or another name of the same interval with the same annotation), with what they repeat
    duplicates: list[dict] = field(default_factory=list)

    def by_source(self) -> dict[str, list[Segment]]:
        grouped: dict[str, list[Segment]] = defaultdict(list)
        for segment in self.segments:
            grouped[segment.source].append(segment)
        return dict(grouped)


def observation_key(source: str, start, stop) -> str:
    """DSR-29: identity of one physical observation -- a source recording and an interval in its samples."""
    return f"{source}#{int(start)}-{int(stop)}"


#: DSR-29: what two names of one interval with one label must share to be the same observation (otherwise their
#: annotations conflict and neither is used)
OBSERVATION_FIELDS = ("label", "split", "speaker_unit", "speaker_unit_kind", "raw_speaker", "source_client_id",
                      "source_pcm_sha256", "segment_pcm_sha256", "sample_rate", "prev", "next", "condition", "emotion")


def observation_identity(rows: Iterable[Mapping]) -> dict:
    """DSR-29: is every row of a table (``segment_id``, ``source`` / ``source_record_id``, ``start``, ``stop``,
    ``label``) one observation?

    * ``duplicate_segment_ids``: one segment id on several rows (a join on the id would not be injective);
    * ``duplicate_observations``: groups of ids naming the same interval with the same label (the same
      observation counted once per name);
    * ``multiple_annotations``: one interval with different labels -- legitimate distinct annotations, kept and
      identifiable through the interval (:func:`observation_key`), never merged into one row.

    Rows marked ``excluded_reason`` (stage C rows of excluded segments) count for the id only. A row without a
    source, ``start`` or ``stop`` has no known interval: it is checked on its id only and counted in
    ``rows_without_interval`` (no interval is derived from a duration or a position)."""
    ids: Counter = Counter()
    by_observation: dict[str, list[tuple[str, str]]] = defaultdict(list)
    total = without_interval = 0
    for item in rows:
        total += 1
        segment_id = str(item.get("segment_id", item.get("file", "")))
        ids[segment_id] += 1
        if item.get("excluded_reason"):
            continue
        source = item.get("source_record_id") or item.get("source", "")
        if not source or item.get("start") in (None, "") or item.get("stop") in (None, ""):
            without_interval += 1
            continue
        by_observation[observation_key(source, item["start"], item["stop"])].append((segment_id, str(item.get("label", ""))))
    duplicates, annotations = [], {}
    for key, members in sorted(by_observation.items()):
        labels: dict[str, list[str]] = defaultdict(list)
        for segment_id, label in members:
            labels[label].append(segment_id)
        duplicates += [sorted(names) for names in labels.values() if len(names) > 1]
        if len(labels) > 1:
            annotations[key] = sorted(segment_id for segment_id, _ in members)
    return {"rows": total, "segment_ids": len(ids), "observations": len(by_observation),
            "rows_without_interval": without_interval,
            "duplicate_segment_ids": {name: count for name, count in sorted(ids.items()) if count > 1},
            "duplicate_observations": duplicates, "multiple_annotations": annotations}


def check_modes(modes: Sequence[str], *, error: type[Exception] | None = None) -> tuple[str, ...]:
    """DSR-28 (L12): the requested measurement modes, checked before anything is read or written.

    A mode is a key of the per-row structures (descriptor names, ``clusters[(mode, resolution)]``); requesting the
    same mode twice appended every row's clusters twice to one list indexed by row, so from the second segment on
    each row carried another segment's clusters while the row count stayed equal. The chosen behaviour is an
    explicit refusal (not a silent deduplication): an empty request, an unknown mode or a repeated mode raises
    ``error`` (default :class:`ContextError`). Returns the modes as a tuple in the requested order."""
    error = error or ContextError
    if isinstance(modes, (str, bytes)):
        raise error(f"modes must be a sequence of mode names, not the string {modes!r}")
    modes = tuple(modes)
    if not modes:
        raise error("at least one mode is required")
    unknown = [mode for mode in modes if mode not in MODES]
    if unknown:
        raise error(f"Unknown mode {unknown[0]!r} (known: {', '.join(MODES)})")
    repeated = sorted({mode for mode in modes if modes.count(mode) > 1})
    if repeated:
        raise error(f"mode(s) requested more than once: {', '.join(repeated)} (DSR-28: each mode is a per-row key; "
                    "a repeated mode would shift clusters between segments)")
    return modes


def check_observation_identity(rows: Iterable[Mapping], *, error: type[Exception] | None = None) -> dict:
    """:func:`observation_identity`, refusing a repeated segment id or a repeated observation (``error``, default
    :class:`ContextError`) before anything is read or measured; distinct annotations of one interval pass."""
    identity = observation_identity(rows)
    if identity["duplicate_segment_ids"] or identity["duplicate_observations"]:
        raise (error or ContextError)(
            "The same observation would be counted more than once (DSR-29): repeated segment ids "
            f"{dict(list(identity['duplicate_segment_ids'].items())[:10])}, same interval and label under several "
            f"names {identity['duplicate_observations'][:10]}")
    return identity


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
    otherwise the float samples), sample rate, length, channels, encoding. ``encoding`` is the container format
    declared by the header of the file read (e.g. a WAV written from a transcoded source), never a confirmed
    original recording format; the per-frame sample grid is measured separately
    (:data:`phonolab.measurement.FORMAT_INTERPRETATION`)."""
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


#: AC-13 (L20): location states and the reason of a location that the audio does not decide
LOCATION_STATES = ("exact", "approximate", "searched", "searched_approximate", "declared")
LOCATION_AMBIGUOUS = "location_ambiguous"


def format_unit(audio) -> tuple[np.ndarray, dict]:
    """AC-13 (L20): per sample, one unit of the format the decoded file is stored in, in full-scale units, and its
    description. Integer PCM of ``b`` valid bits: the LSB ``2^-(b-1)`` (every decoded value lies on that grid by
    construction of the decoding); IEEE float: the spacing of the container type (float32 / float64) at each
    sample, the smallest change the file can represent there.

    The unit is a property of the *available data* (the WAV header and the decoded values); it says nothing of the
    quantization the signal had when it was recorded (L19: an observed grid or a container is no certificate of
    the original quantization) -- the location compares stored files, so the representation of the stored files
    is the relevant precision."""
    samples = np.asarray(_mono(audio), dtype=float)
    if audio.encoding == "pcm":
        bits = int(audio.valid_bits) if audio.valid_bits and int(audio.valid_bits) <= int(audio.bits) else int(audio.bits)
        lsb = 2.0 ** -(bits - 1)
        return np.full(len(samples), lsb), {"encoding": "pcm", "bits": bits, "unit": "lsb", "unit_value": lsb}
    dtype = np.float32 if int(audio.bits) == 32 else np.float64
    spacing = np.spacing(np.abs(samples).astype(dtype)).astype(float)
    return spacing, {"encoding": "float", "bits": int(audio.bits), "unit": f"float{int(audio.bits)}_spacing"}


def _offset_ratios(window: np.ndarray, unit_window: np.ndarray, segment: np.ndarray, unit_segment: np.ndarray,
                   chunk: int = 256) -> tuple[np.ndarray, np.ndarray]:
    """For every offset of ``segment`` in ``window``: the largest absolute difference and the largest difference
    in units of the coarser of the two formats at each sample (exhaustive, in chunks of offsets)."""
    from numpy.lib.stride_tricks import sliding_window_view

    length = len(segment)
    views = sliding_window_view(window, length)
    units = sliding_window_view(unit_window, length)
    largest = np.empty(len(views))
    ratio = np.empty(len(views))
    for start in range(0, len(views), chunk):
        diff = np.abs(views[start:start + chunk] - segment[None, :])
        largest[start:start + chunk] = diff.max(axis=1, initial=0.0)
        scale = np.maximum(units[start:start + chunk], unit_segment[None, :])
        ratio[start:start + chunk] = (diff / scale).max(axis=1, initial=0.0)
    return largest, ratio


def _locate(source: np.ndarray, segment: np.ndarray, declared: int, tolerance_lsb: float, search: int, *,
            source_unit: np.ndarray | None = None, segment_unit: np.ndarray | None = None) -> tuple[int | None, str, dict]:
    """AC-13 (L20): position of ``segment`` in ``source`` near ``declared``: ``(start, state, info)`` or
    ``(None, reason, info)``.

    A sample matches within the tolerance when it differs by at most ``tolerance_lsb`` units of the coarser of the
    two formats at that sample (:func:`format_unit`); a position is *identical* when every sample is equal. The
    declared position, identical, is ``exact``. Otherwise every offset of the search window is examined: a single
    identical position is ``searched`` (it decides even when other positions are only within the tolerance); with
    none, a single position within the tolerance is ``approximate`` (the declared one) or ``searched_approximate``;
    several identical positions, or several within the tolerance and none identical, are LOCATION_AMBIGUOUS -- the
    audio does not decide between them and the declaration is not evidence (the segment is excluded); none at all
    is ``not_found_in_source``. ``info``: the match, the tolerance and, when ambiguous, the candidate positions."""
    length = len(segment)
    source_unit = np.zeros(len(source)) if source_unit is None else np.asarray(source_unit, dtype=float)
    segment_unit = np.zeros(length) if segment_unit is None else np.asarray(segment_unit, dtype=float)
    info: dict = {"tolerance_units": float(tolerance_lsb)}
    if 0 <= declared and declared + length <= len(source):
        if np.array_equal(source[declared:declared + length], segment):
            return declared, "exact", {**info, "match": "identical"}
    low, high = max(0, declared - search), min(len(source), declared + length + search)
    if high - low < length or not length:
        return None, "not_found_in_source", info
    largest, ratio = _offset_ratios(source[low:high], source_unit[low:high], segment, segment_unit)
    identical = np.flatnonzero(largest == 0) + low
    plausible = np.flatnonzero(ratio <= tolerance_lsb) + low
    if len(identical) == 1:
        start = int(identical[0])
        return start, "searched", {**info, "match": "identical",
                                   "within_tolerance_elsewhere": [int(x) for x in plausible if x != start][:10]}
    if len(identical) > 1:
        return None, LOCATION_AMBIGUOUS, {**info, "match": "identical", "candidates": [int(x) for x in identical[:10]],
                                         "candidate_count": int(len(identical))}
    if len(plausible) == 1:
        start = int(plausible[0])
        worst = float(ratio[start - low])
        return start, "approximate" if start == declared else "searched_approximate", {
            **info, "match": "within_tolerance", "largest_difference_units": worst}
    if len(plausible) > 1:
        return None, LOCATION_AMBIGUOUS, {**info, "match": "within_tolerance",
                                         "candidates": [int(x) for x in plausible[:10]],
                                         "candidate_count": int(len(plausible))}
    return None, "not_found_in_source", info


def _identity_confidence(record) -> str:
    state = getattr(record, "speaker_identity_state", "")
    if state == "ACCOUNT_BY_ALIAS":
        return "client_id by a univocal alias (Common Voice account, not a verified person)"
    if state == "AMBIGUOUS_ALIAS":
        return "ambiguous alias (declared with several accounts): no identity"
    unit = getattr(record, "speaker_unit", "unverified")
    if unit == "client_id":
        return "client_id (Common Voice account, not a verified person)"
    if unit == "declared_person":
        return "declared person (not verified on the audio)"
    if unit == "source_recording":
        return "one source recording (not a person)"
    return "unverified (speaker unit = one recording; not a confirmed person)"


def load_context(root: str | Path, *, segments_info: str | Path | None = None, corpus: str | Path | None = None,
                 tolerance_lsb: float = 2.0, search_s: float = 0.05, verify: bool = True,
                 splits: Iterable[str] | None = None) -> ContextCorpus:
    """Segments located in their source recordings, with the partition of the dataset loader and their
    metadata. Segments a rule excludes are kept in ``corpus.excluded`` with their reason.

    AC-13 (L20): ``tolerance_lsb`` is in units of the format of the decoded files (:func:`format_unit`: the LSB of
    the PCM container, the float spacing of a float container), at each sample the coarser of the source and the
    segment; the location states and the ambiguity are those of :func:`_locate` (``Segment.verification``, the
    ``located``, ``match`` and ``tolerance`` fields of the provenance).

    ``splits`` (DSR-33; stage D: ``("train",)``): only these partitions are read. The partition of every row
    comes from the manifest before any audio is opened (:func:`phonolab.dataset.load_dataset`); a source
    recording whose rows are in several partitions is refused before it is read; the segment WAVs and the
    source recordings of the other partitions are never opened (counted in ``report["not_read_by_partition"]``).
    ``None``: every partition (the general loader, which also checks the audio across partitions).

    DSR-29: every observation once. A row of ``segments_info`` repeated identically is one row
    (``corpus.duplicates``); rows of one segment id that disagree are a collision -- the segment is excluded
    (``segment_id_collision``) with the rows and columns that differ; another name of the same located interval
    with the same label and metadata is the same observation (kept once, recorded in ``corpus.duplicates``), with
    other metadata a conflict (``observation_collision``); different labels of one interval are distinct
    annotations, kept as rows of their own and grouped by ``Segment.observation_id``. Counts in
    ``report["identity"]``.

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
    dataset = load_dataset(root) if splits is None else load_dataset(root, splits=splits)
    records = {Path(record.path).name: record for record in dataset.records}
    withheld = {item.file: item for item in dataset.withheld}
    report: dict = {"segments_info_rows": len(rows), "source_files": len(files), "excluded": Counter(),
                    "verification": Counter(), "examples_excluded": [], "label_notation": Counter(),
                    "label_examples": []}
    segments: list[Segment] = []
    excluded: list[dict] = []
    duplicates: list[dict] = []
    by_source: dict[str, list[tuple[int, dict]]] = defaultdict(list)
    for number, row in enumerate(rows, start=2):
        by_source[row["source"]].append((number, row))
    # DSR-29, before any audio is read: a segment id is one observation. Identical repeated rows are one row; rows
    # of one id that declare different values (interval, source, neighbours, ...) are a collision -- which
    # declaration is right is not known, so the segment is excluded with the rows and columns that disagree
    by_file: dict[str, list[tuple[int, dict]]] = defaultdict(list)
    for number, row in enumerate(rows, start=2):
        by_file[row["file"]].append((number, row))
    identity_report = {"exact_duplicate_rows": 0, "segment_id_collisions": 0, "same_observation_other_name": 0,
                       "observation_collisions": 0, "multiple_annotation_groups": 0, "collisions": [],
                       "multiple_annotations": []}
    first_row: dict[str, int] = {}
    collided: dict[str, dict] = {}
    for name, items in by_file.items():
        first_row[name] = items[0][0]
        if len(items) == 1:
            continue
        if all(row == items[0][1] for _, row in items[1:]):
            identity_report["exact_duplicate_rows"] += len(items) - 1
            duplicates.append({"segment_id": name, "duplicate_of": name, "kind": "identical_row",
                               "rows": [number for number, _ in items]})
        else:
            columns = sorted(key for key in set().union(*(row for _, row in items))
                             if len({row.get(key) for _, row in items}) > 1)
            collided[name] = {"segment_id": name, "rows": [number for number, _ in items], "columns": columns}
    identity_report["segment_id_collisions"] = len(collided)
    identity_report["collisions"] = [collided[name] for name in sorted(collided)][:20]
    not_read: Counter = Counter()
    if splits is not None:
        # DSR-33: the partitions of every source are known from the manifest; a mixed source is refused before
        # any source recording is read
        mixed = {}
        for source_name, items in by_source.items():
            declared = {records[row["file"]].split if row["file"] in records else withheld[row["file"]].split
                        for _, row in items if row["file"] in records or row["file"] in withheld}
            if len(declared) > 1:
                mixed[source_name] = sorted(declared)
        if mixed:
            raise ContextLeakError(f"Source recordings in several partitions (from the manifest, nothing read): "
                                   f"{dict(sorted(mixed.items())[:10])}")

    def exclude(row, record, reason):
        report["excluded"][reason] += 1
        report["examples_excluded"].append((row["file"], reason))
        excluded.append({"segment_id": row["file"], "source_record_id": row["source"], "reason": reason,
                         "label": (record.phoneme if record is not None else row.get("xpf", "")),
                         "split": record.split if record is not None else "",
                         "speaker_unit": record.speaker if record is not None else "",
                         # ST-16 / DSR-30: the identity of the record travels with an excluded segment too
                         "speaker_unit_kind": record.speaker_unit if record is not None else "",
                         "source_client_id": record.source_client_id if record is not None else "",
                         "speaker_identity": getattr(record, "speaker_identity", "") if record is not None else "",
                         "speaker_identity_state": (getattr(record, "speaker_identity_state", "")
                                                    if record is not None else "")})

    for source_name in sorted(by_source):
        path = files.get(source_name)
        # DSR-29: every segment id once (its first row); a collided id is excluded without reading anything
        source_rows = []
        for number, row in by_source[source_name]:
            if number != first_row[row["file"]]:
                continue
            if row["file"] in collided:
                if row["file"] not in withheld:
                    exclude(row, records.get(row["file"]), "segment_id_collision")
                else:
                    not_read[withheld[row["file"]].split] += 1
                continue
            source_rows.append((number, row))
        if splits is not None:
            for _, row in source_rows:
                if row["file"] in withheld:
                    not_read[withheld[row["file"]].split] += 1
            if not any(row["file"] in records for _, row in source_rows):
                # no row of a requested partition: the source recording is not opened
                for _, row in source_rows:
                    if row["file"] not in withheld:
                        exclude(row, None, "not_in_dataset")
                continue
        if path is None:
            for _, row in source_rows:
                exclude(row, records.get(row["file"]), "source_missing")
            continue
        source_audio = read_audio(path)
        source = _mono(source_audio)
        identity = pcm_identity(source_audio)
        rate = source_audio.sample_rate
        source_unit, source_format = format_unit(source_audio)
        for number, row in source_rows:
            record = records.get(row["file"])
            if record is None:
                if row["file"] not in withheld:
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
                segment_unit, segment_format = format_unit(segment_audio)
                start, how, found = _locate(source, _mono(segment_audio), declared, tolerance_lsb, int(search_s * rate),
                                            source_unit=source_unit, segment_unit=segment_unit)
                found["source_format"], found["segment_format"] = source_format, segment_format
                if start is None:
                    exclude(row, record, how)
                    excluded[-1]["location"] = found
                    continue
                length = len(segment_audio.samples)
                segment_hash = pcm_identity(segment_audio)["pcm_sha256"]
            else:
                start, how, found = declared, "declared", {"match": "not_verified"}
                length = int(round(float(row["end_sec"]) * rate)) - declared
            report["verification"][how] += 1
            provenance = json.dumps({"segments_info": info.name, "row": number, "source_path": str(path.relative_to(root))
                                     if path.is_relative_to(root) else path.name, "located": how,
                                     "match": found.get("match"), "tolerance": {k: v for k, v in found.items() if k != "match"},
                                     "declared_start": declared, "record_origin": record.origin,
                                     "origin_evidence": record.origin_evidence}, sort_keys=True)
            segments.append(Segment(row["file"], source_name, label, row.get("prev", ""), row.get("next", ""),
                                    start, start + length, rate, record.split, record.speaker, how,
                                    speaker_unit_kind=record.speaker_unit, raw_speaker=record.raw_speaker,
                                    source_client_id=record.source_client_id,
                                    source_pcm_sha256=identity["pcm_sha256"], segment_pcm_sha256=segment_hash,
                                    condition=record.condition, emotion=record.emotion, provenance=provenance,
                                    identity_confidence=_identity_confidence(record),
                                    speaker_identity=getattr(record, "speaker_identity", ""),
                                    speaker_identity_state=getattr(record, "speaker_identity_state", ""),
                                    speaker_identity_link=getattr(record, "speaker_identity_link", "")))
    # DSR-29, after the location in the source: names of one interval. The same label with the same metadata is
    # one observation (the smallest id is kept, the others are recorded as its duplicates); the same label with
    # other metadata is a conflict (neither is used); different labels are distinct legitimate annotations, kept
    # as separate rows and grouped by their interval (``Segment.observation_id``)
    by_interval: dict[str, list[Segment]] = defaultdict(list)
    for segment in segments:
        by_interval[segment.observation_id].append(segment)
    removed: set[str] = set()
    for key in sorted(by_interval):
        members = by_interval[key]
        if len(members) == 1:
            continue
        by_label: dict[str, list[Segment]] = defaultdict(list)
        for segment in members:
            by_label[segment.label].append(segment)
        for same in by_label.values():
            if len(same) == 1:
                continue
            same = sorted(same, key=lambda s: s.segment_id)
            signatures = {tuple(str(s.metadata()[f]) for f in OBSERVATION_FIELDS) for s in same}
            if len(signatures) == 1:
                for other in same[1:]:
                    removed.add(other.segment_id)
                    identity_report["same_observation_other_name"] += 1
                    duplicates.append({"segment_id": other.segment_id, "duplicate_of": same[0].segment_id,
                                       "kind": "same_observation", "observation_id": key})
            else:
                identity_report["observation_collisions"] += 1
                for other in same:
                    removed.add(other.segment_id)
                    report["excluded"]["observation_collision"] += 1
                    report["examples_excluded"].append((other.segment_id, "observation_collision"))
                    excluded.append({"segment_id": other.segment_id, "source_record_id": other.source,
                                     "reason": "observation_collision", "label": other.label, "split": other.split,
                                     "speaker_unit": other.unit})
        kept_labels = {label for label, same in by_label.items() if any(s.segment_id not in removed for s in same)}
        if len(kept_labels) > 1:
            identity_report["multiple_annotation_groups"] += 1
            if len(identity_report["multiple_annotations"]) < 20:
                identity_report["multiple_annotations"].append(
                    {"observation_id": key, "segment_ids": sorted(s.segment_id for s in members
                                                                  if s.segment_id not in removed)})
    segments = [segment for segment in segments if segment.segment_id not in removed]
    identity_report["observations"] = check_observation_identity(s.metadata() for s in segments)["observations"]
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
                   "speaker_identity_states": dict(sorted(Counter(getattr(r, "speaker_identity_state", "") or
                                                                  "NOT_RECORDED" for r in dataset.records).items())),
                   "excluded": dict(report["excluded"]), "verification": dict(report["verification"]),
                   "partitions_read": None if splits is None else list(dataset.partitions_read),
                   "not_read_by_partition": dict(sorted(not_read.items())),
                   "identity": identity_report,
                   "label_notation": dict(report["label_notation"])})
    return ContextCorpus(root, segments, files, report, excluded, duplicates)


def admissibility(segments: Sequence[Segment], config: MeasureConfig) -> list[dict]:
    """Per resolution, sample rate and split: the segments the ``internal`` mode can measure.

    AC-14 (L13): a segment is internally admissible at a resolution when it has at least one interior anchor
    (:func:`phonolab.measurement.interior_anchors`: the window and its lag sample inside the interval, on the hop
    grid of the interval's own timeline -- the frames :func:`phonolab.measurement.analyze_interior` measures),
    computed with the window and hop of the segment's *own* sample rate. Before L13 the test was
    ``length >= size + 1`` (a length can pass it with no anchor on the grid) with the windows of the first
    segment's rate for every segment. ``internal_frames`` is the total number of interior anchors. The rows are
    ordered by resolution, rate and split: the order of the segments does not change the report."""
    from .reslabels import resolution_label

    groups: dict[tuple[int, str], list[Segment]] = defaultdict(list)
    for segment in segments:
        groups[(int(segment.sample_rate), segment.split)].append(segment)
    rows = []
    for position, seconds in enumerate(config.resolutions_s):
        for rate, split in sorted(groups):
            spec = config.specs(rate)[position]
            chosen = groups[(rate, split)]
            frames = [len(interior_anchors(spec, int(segment.stop) - int(segment.start))) for segment in chosen]
            internal = sum(1 for count in frames if count > 0)
            rows.append({"window_ms": spec.size * 1000 / rate, "resolution": "res" + resolution_label(spec.size, rate),
                         "resolution_s": seconds, "window_samples": int(spec.size), "hop_samples": int(spec.hop),
                         "sample_rate": rate, "split": split, "segments": len(chosen), "internal_admissible": internal,
                         "context_only": len(chosen) - internal, "internal_frames": int(sum(frames))})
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


#: D10 (requirement 16): entry points of the code that produces the stored interval measurements
MEASURE_PRODUCERS = (("context", "_measure_source"), ("context", "pcm_identity"), ("context", "_mono"))


def measure_producer() -> str:
    """Fingerprint of the code producing the stored measurements (:func:`phonolab.provenance.producer_fingerprint`):
    the measurement modules entirely and the definitions of this module reached from :data:`MEASURE_PRODUCERS`."""
    from .provenance import producer_fingerprint

    return producer_fingerprint(MEASURE_PRODUCERS, ("context",), ("measurement", "tracking", "surfaces"))


class MeasureCache:
    """SQLite store of interval measurements keyed by acoustic identity (:func:`measurement_key`).

    D10: the fingerprint of the producing code is stored per revision (measurement / surfaces / context); the
    same revisions written by other code are refused (:func:`phonolab.provenance.check_producer`)."""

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
        # DSR-09 (L15): every entry stores its revision (NULL for entries written before L15)
        from .provenance import tag_revisions

        tag_revisions(self.connection, "measures")
        self.producer: dict | None = None

    @staticmethod
    def revision() -> str:
        return f"{MEASUREMENT_REVISION}|{SURFACES_REVISION}|{CONTEXT_REVISION}"

    def verify_producer(self) -> dict:
        """D10 guard of the current revisions; DSR-09 (L15): counted on the entries of these revisions only,
        unattributed entries (before L15) apart."""
        from .provenance import check_producer, revision_counts

        own, unattributed = revision_counts(self.connection, "measures", self.revision())
        self.producer = check_producer(self.connection, self.revision(), measure_producer(), own, unattributed)
        return self.producer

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
            self.connection.execute("INSERT OR REPLACE INTO measures (key, layout, mode, identity, vals, states, "
                                    "support, revision) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                    (key, layout, mode, json.dumps(dict(identity), sort_keys=True),
                                     np.asarray(measured.values, dtype=np.float64).tobytes(),
                                     np.asarray(measured.states, dtype=np.int8).tobytes(),
                                     np.asarray(measured.support, dtype=np.float64).tobytes(), self.revision()))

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
    #: D5: where the values come from -- revisions, full configuration, modes and the PCM identity of every
    #: source; :func:`verify_provenance` recomputes every row's measurement key from it
    provenance: dict = field(default_factory=dict)
    #: DSR-25 (L17): content check of the archive it was loaded from (None: built in memory)
    integrity: dict | None = field(default=None, compare=False)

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
        from .provenance import with_content_digest

        support = self.support if self.support is not None else np.zeros((len(self.meta), 0))
        # DSR-25 (L17): the values and states are bound to the names, the rows and the provenance by the digest
        np.savez_compressed(path, **with_content_digest(dict(
            names=np.asarray(self.names), values=self.values, states=self.states,
            meta=np.asarray(json.dumps(self.meta, ensure_ascii=False)),
            support_names=np.asarray(self.support_names, dtype=str), support=support,
            provenance=np.asarray(json.dumps(self.provenance, ensure_ascii=False, sort_keys=True)))))

    @classmethod
    def load(cls, path: str | Path) -> "ContextTable":
        """DSR-25 (L17): the content digest is recomputed from the loaded arrays (a mismatch raises
        :class:`ContextIntegrityError` before the table is built), the shapes, names and states are checked
        (:func:`check_table_arrays`); ``integrity`` records the result -- NOT_RECORDED for a table written before
        L17, which :func:`verify_provenance` then never reports VERIFIED."""
        from .provenance import ContentMismatch, check_content

        with np.load(path, allow_pickle=False) as stored:
            data = {key: stored[key] for key in stored.files}
        try:
            integrity = check_content(data, str(path))
        except ContentMismatch as exc:
            raise ContextIntegrityError(f"{exc} -- the stage C table is refused (measure it again)") from None
        support_names = [str(name) for name in data["support_names"]] if "support_names" in data else []
        support = data["support"] if "support" in data else None
        provenance = json.loads(str(data["provenance"])) if "provenance" in data else {}
        names, meta = [str(name) for name in data["names"]], json.loads(str(data["meta"]))
        check_table_arrays(names, data["values"], data["states"], meta, support_names, support, source=str(path))
        return cls(names, data["values"], data["states"], meta, support_names, support, provenance=provenance,
                   integrity=integrity)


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
    # DSR-28 (L12): empty, unknown or repeated modes refused before any read or write
    modes = check_modes(modes)
    # DSR-29: one row per observation, checked on the metadata before any audio is read or anything is written
    check_observation_identity(segment.metadata() for segment in corpus.segments)
    store = MeasureCache(cache)
    producer = store.verify_producer()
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
    provenance = {"measurement": MEASUREMENT_REVISION, "surfaces": SURFACES_REVISION, "context": CONTEXT_REVISION,
                  "config": config.to_dict(), "modes": list(modes), "producer": producer.get("code"),
                  "producer_check": producer.get("status"),
                  # DSR-09 (L15): counts and origin of the producer record of the effective revision
                  "producer_record": {k: producer.get(k) for k in PRODUCER_RECORD_FIELDS},
                  "sources": {name: identities[name] for name in names_sorted if name in identities}}
    return ContextTable(all_names or [], np.asarray(values), np.asarray(states, dtype=np.int8), meta,
                        support_names or [], np.asarray(support), dict(stats), provenance=provenance)


#: fields of a row that must equal the event set's segment for the row to describe the same audio
#: AC-13 (L20): with the location state (``verification``) -- a row located before L20 as ``exact`` within the old
#: PCM16 tolerance, now ``approximate`` (or moved, or ambiguous), does not match the event set's row
PROVENANCE_ROW_FIELDS = ("source_pcm_sha256", "segment_pcm_sha256", "start", "stop", "sample_rate", "verification")
#: D10: keys a table's provenance, a source identity and a measured row must carry (missing -> MISSING_KEYS)
PROVENANCE_KEYS = ("measurement", "surfaces", "context", "config", "modes", "sources")
IDENTITY_KEYS = ("pcm_sha256", "sample_rate", "length", "channels", "channel_used")
ROW_KEYS = ("segment_id", "label", "split", "start", "stop", "sample_rate", "source_pcm_sha256", "measurement_keys")


def verify_provenance(table: "ContextTable", segments: Mapping[str, Mapping] | None = None) -> dict:
    """Is the table measured by the current stage C on the same audio (D5)? A matching ``segment_id`` is not
    enough: the revisions must be the current ones, every row's stored measurement key must be the key
    recomputed from the stored configuration, the source PCM identity and the row's interval, and (with
    ``segments``: segment_id -> metadata of the event set) the PCM hashes and the interval must equal the
    event set's. Status VERIFIED, or the first reason found with its counts; a table without provenance
    (written before D5) is PROVENANCE_MISSING and is not used.

    D10: every required key must exist -- of the provenance (:data:`PROVENANCE_KEYS`), of every source identity
    (:data:`IDENTITY_KEYS`), of every measured row (:data:`ROW_KEYS`, a key for every measured mode) and, against
    the event set, every :data:`PROVENANCE_ROW_FIELDS` field on both sides (a field missing on one side is a
    mismatch, never skipped); the row's source PCM hash must be the identity's; the fingerprint of the producing
    code, when recorded, must be the current one.

    DSR-25 (L17): the values and states are bound to these rows by the content digest verified on load
    (:meth:`ContextTable.load` refuses an archive whose arrays changed); a table written before L17 has none:
    CONTENT_DIGEST_NOT_RECORDED, never VERIFIED; ``content`` reports the check (IN_MEMORY: never saved)."""
    integrity = getattr(table, "integrity", None)
    out = {"status": "VERIFIED", "rows_checked": 0, "key_mismatch": 0, "segment_mismatch": 0, "unknown_source": 0,
           "missing_keys": 0, "mode_missing": 0, "unmatched_segment": 0,
           "content": "IN_MEMORY" if integrity is None else integrity["status"]}
    prov = table.provenance or {}
    if not prov:
        return {**out, "status": "PROVENANCE_MISSING"}
    if integrity is not None and integrity["status"] != "VERIFIED":
        return {**out, "status": "CONTENT_DIGEST_NOT_RECORDED",
                "reason": "no content digest stored (table written before L17): its values and states cannot be "
                          "shown to be the ones produced"}
    # D10: every required key of the provenance must exist (no default replaces a missing configuration)
    absent = [k for k in PROVENANCE_KEYS if k not in prov]
    if absent:
        return {**out, "status": "MISSING_KEYS", "provenance_keys_missing": absent}
    current = {"measurement": MEASUREMENT_REVISION, "surfaces": SURFACES_REVISION, "context": CONTEXT_REVISION}
    changed = {k: [prov.get(k), v] for k, v in current.items() if prov.get(k) != v}
    if changed:
        return {**out, "status": "REVISION_CHANGED", "revisions": changed}
    # D10 / D11: the code that produced the measurements -- the full fingerprint, compared exactly; an empty,
    # truncated or malformed value is INVALID_STORED (refused); a table without it (written before D10) is
    # NOT_RECORDED: its compatibility rests on the revisions only -> COMPATIBLE_ASSUMED, never VERIFIED
    from .provenance import compare_fingerprint

    out["producer"] = compare_fingerprint(prov.get("producer"), measure_producer())
    if out["producer"] in ("CHANGED", "INVALID_STORED"):
        return {**out, "status": "PRODUCER_" + out["producer"]}
    out["producer_check"] = prov.get("producer_check")
    config = MeasureConfig.from_dict(prov["config"])
    sources = prov.get("sources") or {}
    from .provenance import valid_fingerprint

    # D11: a PCM hash must be a full SHA-256 (an empty / truncated one would match an empty row field)
    bad_identity = sorted(name for name, identity in sources.items() if any(k not in identity for k in IDENTITY_KEYS)
                          or not valid_fingerprint(identity.get("pcm_sha256")))
    if bad_identity:
        return {**out, "status": "MISSING_KEYS", "identity_keys_missing": bad_identity[:20]}
    modes = list(prov["modes"])
    for item in table.meta:
        if item.get("excluded_reason"):
            continue
        out["rows_checked"] += 1
        if any(k not in item for k in ROW_KEYS) or not (item.get("source") or item.get("source_record_id")):
            out["missing_keys"] += 1
            continue
        identity = sources.get(item.get("source") or item.get("source_record_id"))
        if identity is None:
            out["unknown_source"] += 1
            continue
        stored = item.get("measurement_keys") or {}
        if any(mode not in stored for mode in modes):
            out["mode_missing"] += 1
            continue
        if str(item["source_pcm_sha256"]) != str(identity["pcm_sha256"]):
            out["key_mismatch"] += 1
            continue
        for mode, key in stored.items():
            if measurement_key(config, identity, mode, int(item["start"]), int(item["stop"])) != key:
                out["key_mismatch"] += 1
                break
        if segments is not None:
            other = segments.get(item.get("segment_id"))
            if other is None:
                out["unmatched_segment"] += 1
            # every row field must exist on both sides and be equal (a field missing on one side is a mismatch)
            elif any(f not in other or f not in item or str(other[f]) != str(item[f]) for f in PROVENANCE_ROW_FIELDS):
                out["segment_mismatch"] += 1
    for reason in ("missing_keys", "mode_missing", "unknown_source", "key_mismatch", "segment_mismatch"):
        if out[reason]:
            out["status"] = reason.upper()
            break
    if out["status"] == "VERIFIED" and (out["producer"] != "VERIFIED" or prov.get("producer_check") != "VERIFIED"):
        # D11: the rows match, but the producing code of the cached measurements is not verified
        out["status"] = "COMPATIBLE_ASSUMED"
    return out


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


#: Webb's six-point distribution for the wild cluster bootstrap (mean 0, variance 1; well behaved with few
#: clusters, unlike Rademacher weights which give only 2^G distinct draws)
WEBB_WEIGHTS = np.array([-math.sqrt(1.5), -1.0, -math.sqrt(0.5), math.sqrt(0.5), 1.0, math.sqrt(1.5)])
#: metadata fields that may identify the independent unit, coarsest first (a recording is nested in each)
CLUSTER_FIELDS = ("source_client_id", "speaker_unit", "source_record_id")


def _demean(values: np.ndarray, index: np.ndarray, count: int) -> np.ndarray:
    """``values`` minus the mean of its group ``index`` (rows), for 1-D or 2-D arrays."""
    matrix = values[:, None] if values.ndim == 1 else values
    sums = np.zeros((count, matrix.shape[1]))
    np.add.at(sums, index, matrix)
    sizes = np.bincount(index, minlength=count).astype(float)[:, None]
    centred = matrix - (sums / sizes)[index]
    return centred[:, 0] if values.ndim == 1 else centred


def _cluster_sums(values: np.ndarray, index: np.ndarray, count: int) -> np.ndarray:
    out = np.zeros((count,) + values.shape[1:])
    np.add.at(out, index, values)
    return out


def _residual_lag1(residual: np.ndarray, sources: np.ndarray, position: np.ndarray) -> float:
    """Pooled lag-1 autocorrelation of residuals ordered by time inside each recording (diagnostic)."""
    order = np.lexsort((position, sources))
    r, s = residual[order], sources[order]
    same = s[1:] == s[:-1]
    if same.sum() < 3 or not np.any(r):
        return math.nan
    return float(np.sum(r[1:][same] * r[:-1][same]) / np.sum(r ** 2))


def neighbour_effect(y: np.ndarray, groups: np.ndarray, sources: np.ndarray,
                     covariates: Mapping[str, np.ndarray] | None = None, *, clusters: np.ndarray | None = None,
                     position: np.ndarray | None = None, bootstrap: int = 999, effect_bootstrap: int = 400,
                     min_clusters: int = 12, min_group_clusters: int = 5, confound_r2: float = 0.9,
                     rng: np.random.Generator | None = None) -> dict:
    """Effect of the neighbour identity on ``y`` for one target label, valid under arbitrary dependence of
    the observations of one independent unit (``clusters``, default the recording).

    Model: ``y = recording mean + neighbour effect + covariates + error`` (fixed recording effects absorb the
    speaker / channel / session level; ``covariates`` such as duration and the position of the segment in
    its recording are within-recording regressors, so a drift over time or a duration effect is not
    attributed to the neighbour). No assumption is made on the errors *inside* a cluster: they may be
    autocorrelated, heteroscedastic, non-normal, and the neighbour labels may be ordered in time.

    Inference (Cameron, Gelbach & Miller 2008; Webb 2014; MacKinnon & Webb 2017):

    * Wald statistic of the neighbour contrasts with the cluster-robust (CR1) covariance;
    * p-value from the wild cluster *restricted* bootstrap: the null model (covariates only) is fitted, its
      residuals are multiplied by one Webb weight per cluster -- whole clusters keep their internal
      dependence and order -- and the Wald statistic is recomputed; no exchangeability of observations
      inside a recording is assumed (permuting labels within a recording is invalid when they are ordered
      in time or tied to covariates);
    * effect: the share of within-recording variance explained by the neighbour identity,
      ``theta = s2_g / (s2_g + s2_e)`` with ``s2_g = pi-weighted variance of the neighbour effects``,
      bias-corrected by subtracting ``trace(W V_CR)`` (the null expectation of the quadratic form under any
      within-cluster dependence) and floored at 0; its 95% interval is a pairs cluster bootstrap that
      re-estimates the corrected effect in every replicate (not a shift of a raw interval);
    * ``INSUFFICIENT`` when fewer than ``min_clusters`` independent units contain two neighbour groups, a
      neighbour group is seen in fewer than ``min_group_clusters`` such units (it is dropped), the neighbour
      identity is explained by the covariates (R^2 > ``confound_r2``) or the robust covariance is singular.

    Validity needs the clusters to be independent: if recordings of one speaker or session are dependent,
    ``clusters`` must name that coarser unit."""
    rng = rng or np.random.default_rng(0)
    y = np.asarray(y, dtype=float)
    labels, g = np.unique(np.asarray(groups), return_inverse=True)
    _, s = np.unique(np.asarray(sources), return_inverse=True)
    _, c = np.unique(np.asarray(sources if clusters is None else clusters), return_inverse=True)
    if np.any(np.bincount(s, minlength=s.max() + 1) == 0):
        raise ValueError("internal error: empty source")
    source_cluster = np.full(s.max() + 1, -1)
    for source_index, cluster_index in zip(s, c):
        if source_cluster[source_index] not in (-1, cluster_index):
            raise ValueError("every recording must belong to exactly one cluster")
        source_cluster[source_index] = cluster_index
    present = np.zeros((s.max() + 1, len(labels)), dtype=bool)
    present[s, g] = True
    informative_source = present.sum(axis=1) >= 2
    per_group = [len(set(source_cluster[informative_source & present[:, j]].tolist())) for j in range(len(labels))]
    result = {"values": int(len(y)), "groups": int(len(labels)), "sources": int(s.max() + 1),
              "clusters": int(c.max() + 1),
              "informative_clusters_per_group": {str(label): int(n) for label, n in zip(labels, per_group)},
              "group_sizes": {str(label): int(n) for label, n in zip(labels, np.bincount(g, minlength=len(labels)))}}
    keep = np.asarray(per_group) >= min_group_clusters
    result["dropped_groups"] = [str(label) for label in labels[~keep]]
    if keep.sum() < 2:
        result.update(status="INSUFFICIENT", reason=f"fewer than 2 neighbour groups seen beside another group "
                                                    f"in >= {min_group_clusters} independent units")
        return result
    mask = keep[g]
    y = y[mask]
    labels = labels[keep]
    _, g = np.unique(g[mask], return_inverse=True)
    _, s = np.unique(s[mask], return_inverse=True)
    _, c = np.unique(c[mask], return_inverse=True)
    n, S, G, k = len(y), int(s.max() + 1), int(c.max() + 1), len(labels)
    cell = np.zeros((S, k), dtype=bool)
    cell[s, g] = True
    informative = len(set(c[cell[s].sum(axis=1) >= 2].tolist()))
    result.update({"values_used": int(n), "sources_used": S, "clusters_used": G, "informative_clusters": int(informative),
                   "groups_used": int(k)})
    if informative < min_clusters:
        result.update(status="INSUFFICIENT", reason=f"{informative} independent units with >= 2 neighbour groups "
                                                    f"(< {min_clusters})")
        return result
    dummies = np.zeros((n, k))
    dummies[np.arange(n), g] = 1.0
    D = _demean(dummies[:, 1:], s, S)
    names, columns = [], []
    for name, values in (covariates or {}).items():
        raw = np.asarray(values, dtype=float)[mask]
        centred = _demean(raw, s, S)
        if np.sum(centred ** 2) > 1e-12 * max(1.0, float(np.sum(raw ** 2))):
            names.append(name)
            columns.append(centred[:, None])
    Z = np.concatenate(columns, axis=1) if columns else np.zeros((n, 0))
    yt = _demean(y, s, S)
    result["covariates_used"] = names
    if Z.shape[1]:
        coefficients = np.linalg.lstsq(Z, D, rcond=None)[0]
        explained = 1 - np.sum((D - Z @ coefficients) ** 2, axis=0) / np.maximum(np.sum(D ** 2, axis=0), 1e-300)
        result["covariate_neighbour_r2"] = float(explained.max())
        if explained.max() > confound_r2:
            result.update(status="INSUFFICIENT", reason=f"neighbour identity confounded with {names} "
                                                        f"(within-recording R^2 > {confound_r2})")
            return result
    X = np.concatenate([D, Z], axis=1)
    K, q = X.shape[1], k - 1
    df = n - S - K
    XX = _cluster_sums(X[:, :, None] * X[:, None, :], c, G)              # G x K x K
    Xy = _cluster_sums(X * yt[:, None], c, G)                            # G x K
    yy = _cluster_sums(yt * yt, c, G)                                    # G
    counts = _cluster_sums(dummies, c, G)                                 # G x k
    sources_per_cluster = np.bincount(np.unique(np.stack([s, c], axis=1), axis=0)[:, 1], minlength=G).astype(float)
    XtX = XX.sum(axis=0)
    if df < 2 or np.linalg.matrix_rank(XtX) < K:
        result.update(status="INSUFFICIENT", reason="collinear design or too few degrees of freedom")
        return result
    inverse = np.linalg.inv(XtX)
    small = G / (G - 1) * (n - 1) / df

    def robust(beta, scores, weights=None, inv=None):
        """CR1 covariance (batch over leading axis) from per-cluster scores."""
        meat = np.einsum("bg,bgk,bgl->bkl", weights, scores, scores) if weights is not None else \
            np.einsum("bgk,bgl->bkl", scores, scores)
        inv = inverse[None] if inv is None else inv
        return small * inv @ meat @ inv

    def wald(beta, V):
        bg, Vg = beta[:, :q], V[:, :q, :q]
        return np.einsum("bi,bij,bj->b", bg, np.linalg.pinv(Vg, hermitian=True), bg) / q

    beta = (inverse @ Xy.sum(axis=0))[None]
    scores = Xy[None] - np.einsum("gkl,bl->bgk", XX, beta)
    V = robust(beta, scores)
    if np.linalg.matrix_rank(V[0, :q, :q]) < q:
        result.update(status="INSUFFICIENT", reason="cluster-robust covariance of the neighbour contrasts is singular")
        return result
    statistic = float(wald(beta, V)[0])
    result["wald"] = statistic
    residual = yt - X @ beta[0]
    if position is not None:
        result["residual_lag1_autocorrelation"] = _residual_lag1(residual, s, np.asarray(position, dtype=float)[mask])
    # wild cluster restricted bootstrap
    if Z.shape[1]:
        gamma = np.linalg.lstsq(Z, yt, rcond=None)[0]
        fitted = Z @ gamma
    else:
        fitted = np.zeros(n)
    Xf = _cluster_sums(X * fitted[:, None], c, G)
    Xu = _cluster_sums(X * (yt - fitted)[:, None], c, G)
    if bootstrap:
        null = np.empty(bootstrap)
        for start in range(0, bootstrap, 500):
            v = WEBB_WEIGHTS[rng.integers(0, 6, size=(min(500, bootstrap - start), G))]       # B x G
            Xy_star = Xf[None] + v[:, :, None] * Xu[None]                                     # B x G x K
            beta_star = np.einsum("kl,bl->bk", inverse, Xy_star.sum(axis=1))
            scores_star = Xy_star - np.einsum("gkl,bl->bgk", XX, beta_star)
            null[start:start + len(v)] = wald(beta_star, robust(beta_star, scores_star))
        result["p_value"] = float((1 + np.sum(null >= statistic * (1 - 1e-12))) / (bootstrap + 1))
        result["bootstrap"] = int(bootstrap)
    # bias-corrected effect and its pairs-cluster-bootstrap interval

    def effect(beta_g, Vgg, rss, dof, proportions):
        W = np.diag(proportions[1:]) - np.outer(proportions[1:], proportions[1:])
        raw = float(beta_g @ W @ beta_g)
        corrected = max(raw - float(np.trace(W @ Vgg)), 0.0)
        sigma2 = rss / dof
        if not raw + sigma2 > 0:
            # no within-recording variation at all (a discrete descriptor constant in a bootstrap
            # replicate): the share is undefined, never 0 -- the replicate is not used
            return math.nan, math.nan
        return corrected / (corrected + sigma2), raw / (raw + sigma2)

    proportions = counts.sum(axis=0) / n
    rss = float(residual @ residual)
    theta, raw_theta = effect(beta[0, :q], V[0, :q, :q], rss, df, proportions)
    result.update({"effect": theta, "effect_uncorrected": raw_theta, "residual_variance": rss / df})
    if effect_bootstrap:
        w = rng.multinomial(G, np.full(G, 1.0 / G), size=effect_bootstrap).astype(float)           # B x G
        XtX_b = np.einsum("bg,gkl->bkl", w, XX)
        full = np.linalg.matrix_rank(XtX_b) == K
        draws = []
        if full.any():
            w, XtX_b = w[full], XtX_b[full]
            inv_b = np.linalg.inv(XtX_b)
            beta_b = np.einsum("bkl,bl->bk", inv_b, w @ Xy)
            scores_b = Xy[None] - np.einsum("gkl,bl->bgk", XX, beta_b)
            V_b = robust(beta_b, scores_b, weights=w, inv=inv_b)
            rss_b = w @ yy - 2 * np.einsum("bk,bk->b", beta_b, w @ Xy) + np.einsum("bk,bkl,bl->b", beta_b, XtX_b, beta_b)
            n_b = w @ counts.sum(axis=1)
            dof_b = n_b - w @ sources_per_cluster - K
            for b in range(len(w)):
                if dof_b[b] >= 2:
                    draw = effect(beta_b[b, :q], V_b[b, :q, :q], max(float(rss_b[b]), 0.0), float(dof_b[b]),
                                  (w[b] @ counts) / n_b[b])[0]
                    if np.isfinite(draw):
                        draws.append(draw)
        result["effect_bootstrap_used"] = len(draws)
        if len(draws) >= max(20, effect_bootstrap // 2):
            result["effect_ci95"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    result["status"] = "TESTED"
    return result


def _cluster_field(meta: Sequence[Mapping], rows: np.ndarray, cluster_by: str) -> tuple[str, np.ndarray, bool]:
    """The independent unit of every row: ``cluster_by`` or, with ``"auto"``, the coarsest field of
    :data:`CLUSTER_FIELDS` that is filled for every row and nests every recording. Returns (field, values,
    verified) -- ``verified`` is false when the unit is only an unverified recording-level identity."""
    sources = [meta[row].get("source_record_id") or meta[row].get("source", "") for row in rows]
    candidates = CLUSTER_FIELDS if cluster_by == "auto" else (cluster_by,)
    for name in candidates:
        values = [str(meta[row].get(name) or "") for row in rows]
        if not all(values):
            continue
        mapping: dict[str, set] = defaultdict(set)
        for source, value in zip(sources, values):
            mapping[source].add(value)
        if all(len(items) == 1 for items in mapping.values()):
            kinds = {str(meta[row].get("speaker_unit_kind", "")) for row in rows}
            coarser = len(set(values)) < len(set(sources))
            verified = name == "source_client_id" or (name == "speaker_unit" and coarser and "unverified" not in kinds)
            return name, np.asarray(values), verified
        if cluster_by != "auto":
            raise ContextError(f"{name} does not nest every recording (a recording has several values)")
    if cluster_by != "auto":
        raise ContextError(f"{cluster_by} is empty for some rows")
    return "source_record_id", np.asarray(sources), False


def context_dependence(table: ContextTable, columns: Sequence[str] | None = None, *,
                       formulas: Mapping[str, Callable[[FeatureView], float]] | None = None,
                       splits: Sequence[str] = ("train",), side: Sequence[str] = ("prev", "next"),
                       min_group: int = 5, min_clusters: int = 12, min_group_clusters: int = 5,
                       bootstrap: int = 999, effect_bootstrap: int = 400,
                       covariates: Sequence[str] = ("duration", "position"), cluster_by: str = "auto",
                       alpha: float = 0.05, effect_size: float = 0.06, seed: int = 0) -> dict:
    """Does a descriptor / formula of a target label change with the identity of its neighbours, beyond
    the recording, the segment duration and its position in time?

    For each (column or formula, target label, side): PRESENT values of the target, neighbour groups with at
    least ``min_group`` values; :func:`neighbour_effect` (fixed recording effects, within-recording
    covariates, cluster-robust Wald statistic, wild cluster restricted bootstrap p-value, bias-corrected
    effect with a pairs cluster bootstrap interval). Benjamini-Hochberg over *all* tests (FDR ``alpha``);
    the Holm (FWER) count and the naive one-way count (observations treated as independent) are reported.

    Verdicts: ``DEPENDENT`` (passes BH; ``material`` when the corrected effect >= ``effect_size``),
    ``NOT_DETECTED`` (never evidence of independence: the interval of the effect is reported;
    ``bounded_below_effect`` when its upper end is under ``effect_size``), ``INSUFFICIENT`` (the data cannot
    separate the effect, see :func:`neighbour_effect`).

    ``inference_status`` is ``VERIFIED`` only when the independent unit is a verified identity (contributor
    / confirmed speaker); with recordings of unverified identity it is ``UNVERIFIED``: if two recordings
    share a speaker or a session, their dependence is not modelled and the false-positive rate is not
    controlled."""
    _refuse_test(splits)
    unknown = set(covariates) - {"duration", "position"}
    if unknown:
        raise ValueError(f"unknown covariates {sorted(unknown)} (duration, position)")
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
    cluster_name, clusters, verified = _cluster_field(table.meta, rows, cluster_by)
    durations = np.asarray([float(table.meta[row].get("duration_s", math.nan)) for row in rows])
    durations = np.where(np.isfinite(durations), durations, 0.0)

    def centre(row):
        item = table.meta[row]
        rate = float(item.get("sample_rate") or 0)
        if rate > 0 and item.get("start") is not None and item.get("stop") is not None:
            return (float(item["start"]) + float(item["stop"])) / 2 / rate
        return math.nan

    positions = np.asarray([centre(row) for row in rows])
    available = {"duration": durations, "position": np.where(np.isfinite(positions), positions, 0.0)}
    used_covariates = {name: available[name] for name in covariates
                       if name != "position" or np.all(np.isfinite(positions))}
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
                effect = neighbour_effect(values[mask], context[mask], sources[mask],
                                          {key: item[mask] for key, item in used_covariates.items()},
                                          clusters=clusters[mask], position=available["position"][mask],
                                          bootstrap=bootstrap, effect_bootstrap=effect_bootstrap,
                                          min_clusters=min_clusters, min_group_clusters=min_group_clusters, rng=rng)
                effect.update({"descriptor": name, "side": neighbour, "target": str(target),
                               "naive_p_f": _one_way_p(values[mask], context[mask])})
                tests.append(effect)
    tested = [test for test in tests if test["status"] == "TESTED" and "p_value" in test]
    if tested:
        p = np.asarray([test["p_value"] for test in tested])
        passed, holm = _benjamini_hochberg(p, alpha), _holm(p, alpha)
        for test, flag, strict in zip(tested, passed, holm):
            test["verdict"] = "DEPENDENT" if flag else "NOT_DETECTED"
            test["holm"] = bool(strict)
            ci = test.get("effect_ci95", [math.nan, math.nan])
            test["bounded_below_effect"] = bool(not flag and ci[1] < effect_size)
            test["material"] = bool(flag and test["effect"] >= effect_size)
    for test in tests:
        if "verdict" not in test:
            test["verdict"] = "INSUFFICIENT"
            test["material"] = False
            test.setdefault("reason", "no bootstrap p-value")
    naive = [test for test in tests if np.isfinite(test.get("naive_p_f", math.nan))]
    naive_passed = _benjamini_hochberg(np.asarray([test["naive_p_f"] for test in naive]), alpha) if naive else []

    def summarise(items):
        verdicts = Counter(test["verdict"] for test in items)
        tested_items = [test for test in items if test["verdict"] != "INSUFFICIENT"]
        effects = [test["effect"] for test in tested_items]
        lag1 = [test["residual_lag1_autocorrelation"] for test in tested_items
                if np.isfinite(test.get("residual_lag1_autocorrelation", math.nan))]
        return {"tests": len(items), "dependent": verdicts["DEPENDENT"], "not_detected": verdicts["NOT_DETECTED"],
                "insufficient": verdicts["INSUFFICIENT"], "material": sum(test["material"] for test in items),
                "bounded_below_effect": sum(test.get("bounded_below_effect", False) for test in items),
                "fraction_dependent": verdicts["DEPENDENT"] / len(tested_items) if tested_items else math.nan,
                "median_effect": float(np.median(effects)) if effects else math.nan,
                "median_residual_lag1_autocorrelation": float(np.median(lag1)) if lag1 else math.nan}

    by_descriptor = {name: summarise([test for test in tests if test["descriptor"] == name])
                     for name in dict.fromkeys(test["descriptor"] for test in tests)}
    by_mode = {mode: summarise([test for test in tests if test["descriptor"].split(":", 1)[0] == mode])
               for mode in dict.fromkeys(test["descriptor"].split(":", 1)[0] for test in tests)}
    by_side = {name: summarise([test for test in tests if test["side"] == name]) for name in side}
    return {"splits": list(splits), "tests": tests, "by_descriptor": by_descriptor, "by_mode": by_mode,
            "by_side": by_side, "overall": summarise(tests), "bootstrap": bootstrap,
            "effect_bootstrap": effect_bootstrap, "alpha": alpha, "min_group": min_group,
            "min_clusters": min_clusters, "min_group_clusters": min_group_clusters, "effect_size": effect_size,
            "covariates": list(used_covariates), "cluster_by": cluster_name,
            "clusters": int(len(set(clusters.tolist()))),
            "inference_status": "VERIFIED" if verified else "UNVERIFIED",
            "inference_note": ("independent units are verified identities" if verified else
                               f"independent unit = {cluster_name} (identity unverified): recordings of one "
                               "speaker or session are assumed independent; if they are not, false positives "
                               "are not controlled"),
            "naive_one_way": {"tests": len(naive), "passed_bh": int(np.sum(naive_passed))},
            "holm_passed": sum(test.get("holm", False) for test in tested),
            "method": ("fixed recording effects + within-recording covariates (duration, position); "
                       "cluster-robust (CR1) Wald statistic; wild cluster restricted bootstrap with Webb weights "
                       "(no within-recording exchangeability assumed); effect = share of within-recording "
                       "variance, bias-corrected with the robust covariance, pairs cluster bootstrap interval; "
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


__all__ = ["ContextCorpus", "LOCATION_AMBIGUOUS", "LOCATION_STATES", "format_unit", "ContextError", "ContextLeakError", "ContextTable", "DISCOVERY_SPLITS", "FeatureView",
           "FORBIDDEN_INPUTS", "METADATA_FIELDS", "jsonable", "MeasureCache", "Segment", "admissibility", "check_inputs",
           "compare_modes", "context_dependence", "explore_parameters", "interval_descriptors", "load_context",
           "measure_context", "measurement_key", "neighbour_effect", "pcm_identity", "ContextIntegrityError",
           "check_table_arrays", "TABLE_STATES"]
