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

DSR-26: the D population is accountable for every eligible TRAIN segment, not only the measured ones. The
segments excluded before measurement (with their reason) and the duplicates are kept in the event set
(``stats["population"]``, :func:`population_registry`), enter the dataset digest and the checkpoint key, and are
reported per label and unit before alignment (``report["population"]``, ``population_*.csv``) next to the
coverage after alignment.

Modes of the unit (``unit_mode``):

* ``source_recording`` -- the unit is the source recording: speaker, microphone, channel and session are
  confounded. A "unit" effect is never reported as timbre, and a cancellation never as speaker
  normalisation. Evidence level ``RECORDING_CONFOUNDED``.
* ``confirmed_speaker`` -- the unit is a confirmed person / contributor id (``source_client_id``, or the
  speaker unit when its kind is confirmed), recordings nested inside it. Without confirmed ids the analysis
  reports ``NO_CONFIRMED_IDENTITY`` (evidence level ``NONE``) and stops; it never falls back silently.
  ST-16 / DSR-30: a row carrying the loader's identity (``speaker_identity_state``) is the account of that row
  -- its own, or the one of a univocal alias (``ACCOUNT_BY_ALIAS``, with the origin of the link in
  ``evidence["alias_links"]``); an ambiguous alias, a declared person and an unknown identity give no unit and
  are counted with their reason (``evidence["excluded_by_reason"]``). The conservative group of linked aliases
  (``speaker_unit``) is never a unit of this mode.

Reliability, coverage, availability and padding indicators (:func:`is_evidence`) control the evidence; they
are never decomposed as candidate properties. Every result is exploratory; with an unverified corpus the
inference status is ``UNVERIFIED``. Nothing here is an accepted invariant.
"""

from __future__ import annotations

import csv
import hashlib
import heapq
import json
import math
import os
import re
import time
import zlib
from collections import Counter, defaultdict
from numbers import Integral, Real
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Callable, Sequence

import numpy as np
from scipy.stats import binomtest, spearmanr

from itertools import combinations, islice

from .cancellation import (CONFIRMED_STATUSES, SplitIdentityError, check_disjoint, confirm, discover, provenance_problem,
                           rank_normal, relation_definition, select, split_design, split_provenance, _unit_effects)
from .contrasts import analyze_contrasts, paths, verify_cover
from .coverage import CoverageRule, coverage_tables, population_coverage, selection_summary
from .harmonics import SUBINTERVAL_FIELDS, harmonic_analysis
from .reslabels import COMPONENT_NAME, resolution_windows
from .phase_audit import compensation, phase_profiles, phase_rank, phase_sensitivity, recording_sensitive_properties
from .uncertainty import inventory, perturbation_sensitivity
from .resolution_study import analytic_limits, coverage_by_duration, empirical_coverage
from .context import (ContextCorpus, ContextError, ContextTable, _mono, check_modes, check_observation_identity,
                      pcm_identity)
from .dataset import ACCOUNT_STATES, SPEAKER_IDENTITY_RULE, read_audio
from .decompose import EFFECT_SIZE, UNIT_LABEL, Design, classify, decompose
from .events import (EVENTS_REVISION, FEATURES_REVISION, EventCache, GroupLedger, entry_window, events_key,
                     events_producer, features_producer, measure_events, parse_feature, segment_features)
from .grammar import (COEFFICIENT_OPS, NOT_GENERATED, ChainSpace, Columns, _se_column, column_states,
                      evaluate_fitted, generate, lazy_families, se_name)
from .grammar import stability as numeric_stability
from .grammar import inventory as grammar_inventory
from .measurement import MEASUREMENT_REVISION, MeasureConfig, analyze as analyze_signal
from .profiles import ProfileStore, recurrent_frequencies
from .provenance import (PRODUCER_RECORD_FIELDS, ContentMismatch, check_content, compare_fingerprint, module_closure,
                         valid_fingerprint, with_content_digest)
from .rare import (RARE_MIN_UNITS, RARE_REVISION, TIERS, LabelUnits, contrast, label_presence, rare_labels,
                   replication, units_with_presence,
                   select_candidates)
from .surfaces import ABSENT, EXCLUDED, MODES, PRESENT, UNMEASURABLE

#: D10 (PAS 8): checkpoint material with the event-set provenance, phase input digests, history ledger
STAGE_D_REVISION = "D10"
#: share of TRAIN rows with a PRESENT value below which a property is LOW_COVERAGE (never "shared"/"stable")
MIN_COVERAGE = 0.5
EVIDENCE_TOKENS = ("coverage", "alive", "excluded", "unresolved", "padding", "reliab", "eligible", "_se", "_count",
                   "_lim", "chi")
EVIDENCE_NAMES = ("track_count_change", "components", "frames")
CONFIRMED_KINDS = ("confirmed", "person", "contributor", "client")


class StageDError(ContextError):
    """Invalid use of the stage D analysis (wrong partition, unknown mode, ...)."""


def check_count(name: str, value, *, minimum: int = 0) -> int:
    """DSR-31 (L12): a budget, advance or block is an integer count ``>= minimum`` (never a bool, NaN or float).

    A negative budget used to slice ``ranked[:-1]`` (every item but one) or to write a ledger state with target 0;
    it is refused before any evaluation or write. ``0`` is a valid budget: no work in that family."""
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise StageDError(f"{name}={value!r} must be an integer >= {minimum}")
    if value < minimum:
        raise StageDError(f"{name}={value!r} must be >= {minimum}")
    return int(value)


def check_fraction(name: str, value) -> float:
    """DSR-31 (L12): a fraction of a block (exploration, family floor) is a finite real in [0, 1]."""
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value) or not 0 <= value <= 1:
        raise StageDError(f"{name}={value!r} must be a finite fraction in [0, 1]")
    return float(value)


def check_eventset_structure(eventset: "EventSet") -> None:
    """DSR-28 (L12): the per-row structures of an event set hold exactly one entry per row and mode.

    ``clusters[(mode, resolution)]`` is a list indexed by row; a collection that requested a mode twice stored two
    entries per row, so row ``r`` read the clusters of another segment while the row count was unchanged. Such an
    event set (or one whose recorded modes repeat) is refused instead of being analysed."""
    rows = len(eventset.meta)
    modes = eventset.stats.get("modes") if isinstance(eventset.stats, dict) else None
    if modes is not None:
        check_modes(modes, error=StageDError)
    for key, entries in eventset.clusters.items():
        if len(entries) != rows:
            raise StageDError(f"event set clusters {tuple(key)!r} hold {len(entries)} entries for {rows} rows "
                              "(DSR-28: a repeated mode shifts clusters between segments; collect the events again)")


class EventSetIntegrityError(StageDError):
    """DSR-25 (L17): the arrays of a saved event set are not the ones produced (content digest) or do not form a
    valid event set (shapes, indices, duplicates, states)."""


#: DSR-25 (L17): the stored states of an event set (UNMEASURABLE entries are normally not stored)
EVENT_STATES = (ABSENT, PRESENT, UNMEASURABLE, EXCLUDED)


def check_eventset_arrays(names, rows, cols, values, states, meta, subintervals=None, *, source="event set") -> None:
    """DSR-25 (L17): the stored entries of an event set refer to its own rows and columns, once each.

    ``names`` unique; ``rows`` / ``cols`` / ``values`` / ``states`` one-dimensional and of one length; every row
    index a metadata row, every column index a name; one entry per (row, column); states of :data:`EVENT_STATES`;
    the metadata a list of objects; subinterval tables of existing rows. Applied to every loaded archive, also to
    one written before L17 (which has no content digest)."""
    problems = []
    if len(set(names)) != len(names):
        problems.append("repeated feature names")
    arrays = {"rows": rows, "cols": cols, "values": values, "states": states}
    if any(np.ndim(a) != 1 for a in arrays.values()) or len({len(a) for a in arrays.values()}) != 1:
        problems.append("rows / cols / values / states are not one-dimensional arrays of one length: "
                        + ", ".join(f"{k} {np.shape(a)}" for k, a in arrays.items()))
    elif len(rows):
        if not isinstance(meta, list) or any(not isinstance(item, dict) for item in meta):
            problems.append("metadata is not a list of objects")
        if int(np.min(rows)) < 0 or int(np.max(rows)) >= len(meta):
            problems.append(f"row index outside 0..{len(meta) - 1}")
        if int(np.min(cols)) < 0 or int(np.max(cols)) >= len(names):
            problems.append(f"column index outside 0..{len(names) - 1}")
        pairs = np.asarray(rows, dtype=np.int64) * max(len(names), 1) + np.asarray(cols, dtype=np.int64)
        if len(np.unique(pairs)) != len(pairs):
            problems.append("more than one entry for a (row, column)")
        if not np.isin(states, EVENT_STATES).all():
            problems.append(f"states outside {EVENT_STATES}")
    for key, tables in (subintervals or {}).items():
        if any(not 0 <= int(r) < len(meta) for r in tables):
            problems.append(f"subinterval table {tuple(key)!r} of a row that does not exist")
    if problems:
        raise EventSetIntegrityError(f"{source}: EVENTSET_STRUCTURE_INVALID -- " + "; ".join(problems))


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

    ``rows``, ``cols``, ``values``, ``states``: one entry per stored (segment, feature). ``subintervals`` (S11):
    ``(mode, "res<label>") -> {row: table}`` of the effective per-subinterval values of the periodicity
    (:func:`phonolab.harmonics.subinterval_table`)."""

    def __init__(self, names: list[str], rows: np.ndarray, cols: np.ndarray, values: np.ndarray, states: np.ndarray,
                 meta: list[dict], clusters: dict | None = None, stats: dict | None = None,
                 subintervals: dict | None = None):
        self.names = list(names)
        self.rows = np.asarray(rows, dtype=np.int32)
        self.cols = np.asarray(cols, dtype=np.int32)
        self.values = np.asarray(values, dtype=np.float64)
        self.states = np.asarray(states, dtype=np.int8)
        self.meta = meta
        self.clusters = clusters or {}
        self.stats = stats or {}
        self.subintervals = subintervals or {}
        #: DSR-25 (L17): content check of the archive it was loaded from (None: built in memory)
        self.integrity = None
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
        sub_keys = sorted(self.subintervals)
        for i, key in enumerate(sub_keys):
            tables = self.subintervals[key]
            order = sorted(tables)
            arrays[f"s{i}_rows"] = np.asarray(order, dtype=np.int64)
            arrays[f"s{i}_count"] = np.asarray([len(tables[r]) for r in order], dtype=np.int64)
            arrays[f"s{i}_data"] = (np.concatenate([np.asarray(tables[r], dtype=float) for r in order])
                                    if order else np.zeros((0, len(SUBINTERVAL_FIELDS))))
        # DSR-25 (L17): every array is bound to the others by the content digest written with them
        np.savez_compressed(path, **with_content_digest(dict(
            names=np.asarray(self.names), rows=self.rows, cols=self.cols, values=self.values, states=self.states,
            meta=np.asarray(json.dumps(self.meta, ensure_ascii=False)), cluster_keys=np.asarray(json.dumps(keys)),
            stats=np.asarray(json.dumps(self.stats)), subinterval_keys=np.asarray(json.dumps(sub_keys)), **arrays)))

    @classmethod
    def load(cls, path: str | Path) -> "EventSet":
        """DSR-25 (L17): the content digest is recomputed from the loaded arrays before anything is built from them
        (a mismatch raises :class:`EventSetIntegrityError`), the arrays are checked for shapes, indices, duplicates
        and states (:func:`check_eventset_arrays`); ``integrity`` records the result -- NOT_RECORDED for an
        archive written before L17, which :func:`eventset_provenance` then never reports VERIFIED."""
        with np.load(path, allow_pickle=False) as stored:
            data = {key: stored[key] for key in stored.files}
        try:
            integrity = check_content(data, str(path))
        except ContentMismatch as exc:
            raise EventSetIntegrityError(f"{exc} -- the event set is refused (collect it again: --recollect)") from None
        clusters = {}
        for i, key in enumerate(json.loads(str(data["cluster_keys"]))):
            counts = data[f"c{i}_count"]
            parts = np.split(data[f"c{i}_data"], np.cumsum(counts)[:-1]) if len(counts) else []
            clusters[tuple(key)] = [{"clusters": part, "lobe_hz": float(lobe), "alive": bool(alive)}
                                    for part, lobe, alive in zip(parts, data[f"c{i}_lobe"], data[f"c{i}_alive"])]
        if "rows" not in data:
            raise StageDError(f"{path} is a dense D1 event set: collect the D2 events again")
        subintervals = {}
        # S11: absent in older event sets -> the periodicity reports SUBINTERVAL_TABLES_MISSING (no fallback)
        if "subinterval_keys" in data:
            for i, key in enumerate(json.loads(str(data["subinterval_keys"]))):
                counts = data[f"s{i}_count"]
                parts = np.split(data[f"s{i}_data"], np.cumsum(counts)[:-1]) if len(counts) else []
                subintervals[tuple(key)] = {int(r): part for r, part in zip(data[f"s{i}_rows"], parts)}
        names, meta = [str(n) for n in data["names"]], json.loads(str(data["meta"]))
        check_eventset_arrays(names, data["rows"], data["cols"], data["values"], data["states"], meta,
                              subintervals, source=str(path))
        loaded = cls(names, data["rows"], data["cols"], data["values"], data["states"], meta, clusters,
                     json.loads(str(data["stats"])), subintervals)
        loaded.integrity = integrity
        # DSR-28 (L12): one cluster entry per row and key (an event set collected with a repeated mode is refused)
        check_eventset_structure(loaded)
        return loaded

    @classmethod
    def from_dense(cls, names: list[str], values: np.ndarray, states: np.ndarray, meta: list[dict],
                   clusters: dict | None = None, stats: dict | None = None,
                   subintervals: dict | None = None) -> "EventSet":
        """From dense (rows x names) values and states (UNMEASURABLE entries are not stored)."""
        values, states = np.asarray(values, dtype=float), np.asarray(states, dtype=np.int8)
        r, c = np.nonzero(states != UNMEASURABLE)
        return cls(names, r, c, values[r, c], states[r, c], meta, clusters, stats, subintervals)

    @classmethod
    def from_rows(cls, rows: list[dict], meta: list[dict], clusters: dict | None = None,
                  stats: dict | None = None, subintervals: dict | None = None) -> "EventSet":
        """From per-row ``{name: (state, value)}`` dicts (UNMEASURABLE entries are not stored)."""
        builder = EventBuilder()
        for row in rows:
            builder.add(row)
        return builder.finish(meta, clusters, stats, subintervals)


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

    def finish(self, meta: list[dict], clusters: dict | None = None, stats: dict | None = None,
               subintervals: dict | None = None) -> EventSet:
        names = sorted(self.position)
        remap = np.empty(max(len(names), 1), dtype=np.int32)
        for new, name in enumerate(names):
            remap[self.position[name]] = new
        cat = (lambda k, dtype: np.concatenate([p[k] for p in self.parts]) if self.parts else np.zeros(0, dtype=dtype))  # noqa: E731
        cols = cat(1, np.int32)
        return EventSet(names, cat(0, np.int32), remap[cols] if len(cols) else cols, cat(2, np.float64),
                        cat(3, np.int8), meta, clusters, stats, subintervals)


def _dataset_digest(sources: dict, segments: list[dict], splits: Sequence[str], max_sources: int | None,
                    population: dict | None = None) -> str:
    """D11: SHA-256 of the dataset an event set describes -- the PCM identity of every selected source and the
    metadata of every selected segment (labels, intervals, units, partitions, every metadata field). DSR-26: and
    the population registry (:func:`population_registry`) -- the segments excluded before measurement with their
    reason, the duplicates, the counts outside the D population; the order of its entries does not matter."""
    clean = [{k: v for k, v in item.items() if k != "event_keys"} for item in segments]
    content = {"sources": {n: {k: sources[n][k] for k in SOURCE_IDENTITY_KEYS} for n in sorted(sources)},
               "segments": _canonical(clean), "splits": sorted(set(splits)), "max_sources": max_sources}
    if population is not None:
        content["population"] = _population_identity(population, outside=True)
    blob = json.dumps(content, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def _canonical(items) -> list:
    """The entries in one order that does not depend on the order they were listed in."""
    return sorted(items, key=lambda m: json.dumps(m, sort_keys=True, default=str))


#: DSR-26: fields of a segment excluded before measurement kept in the stage D population registry (metadata of
#: the stage C loader, no audio). The confirmed-speaker fields are empty when the loader does not record them
EXCLUDED_FIELDS = ("segment_id", "source_record_id", "label", "split", "speaker_unit", "speaker_unit_kind",
                   "source_client_id", "speaker_identity", "speaker_identity_state", "reason")
#: DSR-29 duplicates (another row / name of a kept observation): recorded, never an observation of their own
DUPLICATE_FIELDS = ("segment_id", "duplicate_of", "kind")
POPULATION_RULE = ("eligible = measured TRAIN segments + TRAIN segments excluded before measurement (alignment or "
                   "loader rule, with their reason); exclusions of other partitions, duplicates of observations "
                   "outside the population and (with max_sources) of unselected sources are counted apart")


def _population_identity(population: dict, *, outside: bool) -> dict:
    """The part of the registry an identity is computed on: excluded segments and duplicates (canonical order);
    ``outside`` adds the counts outside the D population (dataset digest; the analysis does not depend on them)."""
    out = {"excluded": _canonical(population.get("excluded") or []),
           "duplicates": _canonical(population.get("duplicates") or [])}
    if outside:
        out["outside"] = population.get("outside") or {}
    return out


def population_registry(corpus: ContextCorpus, splits: Sequence[str], selected: Sequence[str] | None = None) -> dict:
    """DSR-26: the population stage D is accountable for, from the metadata of the stage C loader only (nothing
    is read): every segment of ``splits`` excluded before measurement (``corpus.excluded``: segment id, source,
    label, partition, unit, reason) and the DSR-29 duplicates of the observations of this population
    (``corpus.duplicates``: recorded, never observations). ``selected``: the sources of a ``max_sources`` run --
    exclusions of the other sources are counted apart. Exclusions of other partitions, duplicates of other
    observations, segments of other partitions present in the corpus and the rows the TRAIN loader did not read
    are counted in ``outside`` (by partition and reason), never added to the D population."""
    allowed = set(splits)
    chosen = None if selected is None else set(selected)
    measured = {segment.segment_id for segment in corpus.segments
                if segment.split in allowed and (chosen is None or segment.source in chosen)}
    excluded = []
    other_partitions: dict = defaultdict(Counter)
    unselected = Counter()
    for item in corpus.excluded:
        entry = {key: str(item.get(key) or "") for key in EXCLUDED_FIELDS}
        if entry["split"] not in allowed:
            other_partitions[entry["split"] or "unknown"][entry["reason"]] += 1
        elif chosen is not None and entry["source_record_id"] not in chosen:
            unselected[entry["reason"]] += 1
        else:
            excluded.append(entry)
    population_ids = measured | {entry["segment_id"] for entry in excluded}
    duplicates, duplicates_outside = [], Counter()
    for item in getattr(corpus, "duplicates", None) or []:
        entry = {key: str(item.get(key) or "") for key in DUPLICATE_FIELDS}
        if entry["duplicate_of"] in population_ids:
            duplicates.append(entry)
        else:
            duplicates_outside[entry["kind"]] += 1
    report = corpus.report or {}
    outside = {"excluded_other_partitions": {split: dict(sorted(c.items())) for split, c in sorted(other_partitions.items())},
               "excluded_unselected_sources": dict(sorted(unselected.items())),
               "duplicates_outside_population": dict(sorted(duplicates_outside.items())),
               "segments_other_partitions": dict(sorted(Counter(segment.split for segment in corpus.segments
                                                                 if segment.split not in allowed).items())),
               "not_read_by_partition": dict(sorted((report.get("not_read_by_partition") or {}).items()))}
    return {"rule": POPULATION_RULE, "splits": sorted(allowed), "excluded": _canonical(excluded),
            "duplicates": _canonical(duplicates), "outside": outside}


def _selected_sources(corpus: ContextCorpus, splits: Sequence[str]) -> dict[str, list]:
    """DSR-33: the sources stage D may read, decided on the metadata of *every* segment before any PCM access or
    write. A source whose segments are in several partitions is refused (whatever the order of its segments);
    a source is selected only when all its segments are in ``splits``; the others are never opened."""
    allowed = set(splits)
    grouped = corpus.by_source()
    mixed = {name: sorted({segment.split for segment in items}) for name, items in grouped.items()
             if len({segment.split for segment in items}) > 1}
    if mixed:
        raise StageDError(f"source recordings with segments in several partitions (refused before reading): "
                          f"{dict(sorted(mixed.items())[:10])}")
    # DSR-29: one row per observation (no repeated segment id, no interval named twice with one label), also
    # before any read; distinct annotations of one interval are kept
    check_observation_identity((segment.metadata() for segment in corpus.segments), error=StageDError)
    return {name: items for name, items in grouped.items() if items[0].split in allowed}


def align_context_rows(context_table: ContextTable, segment_ids: Sequence[str]) -> tuple[np.ndarray | None, dict]:
    """DSR-29: rows of the stage C table for the analysed segments, by segment id. The join is used only when
    it is injective: a segment id on several table rows makes the alignment AMBIGUOUS (no row is chosen); an
    analysed segment without a table row makes it NOT_ALIGNED. Returns the row indices (or None) and the
    diagnostic."""
    counts = Counter(str(item.get("segment_id")) for item in context_table.meta)
    repeated = {name: count for name, count in sorted(counts.items()) if count > 1}
    if repeated:
        return None, {"status": "AMBIGUOUS_SEGMENT_ID", "repeated_segment_ids": len(repeated),
                      "examples": dict(list(repeated.items())[:10])}
    index = {str(item.get("segment_id")): i for i, item in enumerate(context_table.meta)}
    ids = [str(s) for s in segment_ids]
    missing = [s for s in ids if s not in index]
    if missing:
        return None, {"status": "NOT_ALIGNED", "missing_segments": len(missing)}
    return np.asarray([index[s] for s in ids], dtype=np.int64), {"status": "ALIGNED", "rows": len(ids)}


def dataset_identity(corpus: ContextCorpus, *, splits: Sequence[str] = ("train",), max_sources: int | None = None) -> dict:
    """Identity of the dataset :func:`collect_events` would collect (D11): the PCM of every selected source is
    read and hashed (:func:`phonolab.context.pcm_identity`), the segments' metadata taken from the corpus; the
    digest is the one stored as ``stats["dataset_digest"]`` (:func:`_dataset_digest`). TRAIN only; partitions
    checked before any read (:func:`_selected_sources`). DSR-26: the population registry (segments excluded before
    measurement, duplicates, counts outside the population) is in the digest -- the same measurable segments with
    another list of exclusions are another dataset; the same exclusions in another order are the same."""
    _refuse(splits)
    grouped = _selected_sources(corpus, splits)
    names = sorted(grouped)[:max_sources] if max_sources else sorted(grouped)
    # DSR-26: the excluded segments and the duplicates are part of the identity (metadata, read before any PCM)
    population = population_registry(corpus, splits, names if max_sources else None)
    sources = {}
    segments = []
    for name in names:
        identity = pcm_identity(read_audio(corpus.sources[name]))
        sources[name] = {k: identity[k] for k in SOURCE_IDENTITY_KEYS}
        segments += [segment.metadata() for segment in grouped[name]]
    return {"digest": _dataset_digest(sources, segments, splits, max_sources, population), "sources": len(names),
            "segments": len(segments), "excluded": len(population["excluded"]),
            "duplicates": len(population["duplicates"])}


def collect_events(corpus: ContextCorpus, cache: str | Path, *, config: MeasureConfig | None = None,
                   splits: Sequence[str] = ("train",), modes: Sequence[str] = MODES, workers: int = 1,
                   max_sources: int | None = None, progress: Callable | None = None,
                   group_budget: int | None = None) -> EventSet:
    """Events of every TRAIN segment in every mode (RESUME: stored identities are not recomputed).

    DSR-26: ``stats["population"]`` keeps the population registry (:func:`population_registry`: the TRAIN segments
    excluded before measurement with their reason, the duplicates, the counts outside the population), taken from
    the corpus metadata before any read; it is part of ``stats["dataset_digest"]``."""
    _refuse(splits)
    config = config or MeasureConfig()
    # DSR-28 (L12): empty, unknown or repeated modes refused before any cache is opened (explicit refusal)
    modes = check_modes(modes, error=StageDError)
    # DSR-31 (L12): the group budget is a count (None = unlimited), checked before anything is written
    if group_budget is not None:
        check_count("group_budget", group_budget)
    # DSR-33: the partition of every segment is verified before any PCM access and before anything is written
    grouped = _selected_sources(corpus, splits)
    store = EventCache(cache)
    # D10: the stored events of this revision must come from the current producing code (else refused)
    producer = store.verify_producer()
    # D8 (requirement 33): persistent registry of the multicomponent groups, next to the event cache (cursor
    # per segment, resolution and selector; a later run continues the same order, nothing is recomputed)
    group_ledger = GroupLedger(Path(cache).with_suffix(".groups.sqlite"))
    # D11: one group target for the whole collection (resume of an interrupted collection = the same target)
    group_plan = group_ledger.plan(group_budget)
    group_ledger.begin(group_plan)
    group_target = group_plan["target"]
    names_sorted = sorted(grouped)[:max_sources] if max_sources else sorted(grouped)
    # DSR-26: the population registry (excluded segments with their reason, duplicates), from metadata only
    population = population_registry(corpus, splits, names_sorted if max_sources else None)
    tasks, keys, identities = [], {}, {}
    stats = Counter()
    for name in names_sorted:
        identity = pcm_identity(read_audio(corpus.sources[name]))
        identities[name] = {key: identity[key] for key in ("pcm_sha256", "sample_rate", "length", "channels",
                                                           "channel_used")}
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
    # AC-05 (L20): every interval and resolution whose energy is not measured, with its reason (row, feature, reason)
    energy_unmeasurable: list[list] = []
    clusters: dict = defaultdict(list)
    sub_tables: dict = defaultdict(dict)
    for name in names_sorted:
        for segment in grouped[name]:
            row: dict = {}
            for mode in modes:
                events = store.get(keys[(segment.file, mode)])
                tables: dict = {}
                row.update(segment_features(events, group_budget=group_target, group_ledger=group_ledger,
                                            key=keys[(segment.file, mode)], subintervals=tables))
                for res, table in tables.items():
                    sub_tables[(mode, res)][builder.count] = table
                for entry in events["resolutions"]:
                    if entry.get("energy_reason"):
                        energy_unmeasurable.append([builder.count, f"{mode}:res{entry['label']}:energy_db",
                                                    str(entry["energy_reason"])])
                    clusters[(mode, entry["label"])].append({"clusters": np.asarray(entry["clusters"]).reshape(-1, 4),
                                                             "lobe_hz": float(entry["lobe_hz"]),
                                                             "alive": float(entry["alive_fraction"]) > 0})
            builder.add(row)
            item = segment.metadata()
            item["event_keys"] = {mode: keys[(segment.file, mode)] for mode in modes}
            meta.append(item)
    store.close()
    group_ledger.finish(group_plan)
    group_ledger.close()
    # N-4: the counters become a plain dictionary before the provenance (dictionaries, lists) is added -- a
    # Counter would *add* the new values to the existing keys and fails on any non-empty collection
    stats = dict(stats)
    stats["sources"] = len(names_sorted)
    stats["events_revision"] = EVENTS_REVISION
    stats["features_revision"] = FEATURES_REVISION
    stats["window"], stats["hop_s"] = config.window, config.hop_s
    stats["energy_unmeasurable"] = energy_unmeasurable
    # D10 (requirement 16): the provenance of every row -- the configuration, the revisions, the producing code,
    # the modes, the PCM identity of every source and the group budget the features were derived with -- so that
    # every stored event key can be recomputed (:func:`eventset_provenance`)
    stats.update({"config": config.to_dict(), "config_key": config.key(), "measurement_revision": MEASUREMENT_REVISION,
                  "producer": producer["code"], "producer_check": producer["status"],
                  # DSR-20 (L16): the code that derived the properties (rows of this event set), apart from the
                  # code of the stored events -- the group ledger was read and written under the same fingerprint
                  "features_producer": group_ledger.producer,
                  # DSR-09 (L15): counts and origin of the producer record of the effective revision
                  "producer_record": {k: producer.get(k) for k in PRODUCER_RECORD_FIELDS}, "modes": list(modes),
                  "splits": sorted(set(splits)), "group_budget": group_budget, "group_target": group_target,
                  "group_operation": group_plan["mode"], "max_sources": max_sources,
                  "source_identities": identities, "population": population,
                  "dataset_digest": _dataset_digest(identities, meta, splits, max_sources, population)})
    return builder.finish(meta, dict(clusters), dict(stats), dict(sub_tables))


#: D10: keys of the event-set statistics and of every row needed to verify its provenance
EVENT_STATS_KEYS = ("config", "config_key", "measurement_revision", "events_revision", "features_revision", "producer",
                    "producer_check", "modes", "source_identities", "group_budget", "dataset_digest", "splits",
                    "max_sources", "population")
EVENT_ROW_KEYS = ("segment_id", "label", "split", "unit", "source", "start", "stop", "sample_rate", "source_pcm_sha256",
                  "segment_pcm_sha256", "event_keys")
SOURCE_IDENTITY_KEYS = ("pcm_sha256", "sample_rate", "length", "channels", "channel_used")


def energy_unmeasurable_summary(eventset: "EventSet") -> dict:
    """AC-05 (L20): the intervals whose ``energy_db`` is not measured, with their reason
    (:data:`phonolab.events.ENERGY_REASONS`), from ``stats["energy_unmeasurable"]``: counts per feature and reason,
    and every row (segment, label, feature, reason). NOT_RECORDED for an event set collected before L20 (its
    -3000 dB stand-ins were stored as PRESENT values: it is refused by its events revision anyway)."""
    stored = (eventset.stats or {}).get("energy_unmeasurable")
    if stored is None:
        return {"status": "NOT_RECORDED", "counts": {}, "rows": []}
    counts: dict = defaultdict(Counter)
    rows = []
    for row, feature, reason in stored:
        counts[feature][reason] += 1
        item = eventset.meta[int(row)] if 0 <= int(row) < len(eventset.meta) else {}
        rows.append({"segment_id": item.get("segment_id"), "label": item.get("label"), "feature": feature,
                     "reason": reason})
    return {"status": "RECORDED", "counts": {k: dict(sorted(v.items())) for k, v in sorted(counts.items())},
            "rows": rows}


def eventset_provenance(eventset: "EventSet") -> dict:
    """Is the event set measured by the current code on the declared audio (D10, requirement 16)?

    Required: every key of :data:`EVENT_STATS_KEYS`, of every source identity and of every row
    (:data:`EVENT_ROW_KEYS`, a key for every mode); the revisions (measurement, events, features) and the
    fingerprint of the code producing the stored events must be the current ones; the configuration must give
    its own stored key; every row's source PCM hash and sample rate must be its source's; every stored event key
    must be the key recomputed (:func:`phonolab.events.events_key`) from the configuration, the source PCM
    identity, the mode and the row's interval. Status VERIFIED or the first reason with its counts:
    PROVENANCE_MISSING (event set written before D10), MISSING_KEYS, REVISION_CHANGED, PRODUCER_CHANGED,
    FEATURES_PRODUCER_NOT_RECORDED, FEATURES_PRODUCER_CHANGED, FEATURES_PRODUCER_INVALID_STORED, CONFIG_MISMATCH,
    MODE_MISSING, UNKNOWN_SOURCE, SOURCE_MISMATCH, KEY_MISMATCH, POPULATION_INCONSISTENT, DATASET_DIGEST_MISMATCH,
    CONTENT_DIGEST_NOT_RECORDED.

    DSR-25 (L17): the checks above bind the *metadata* to the audio and the code; the stored values, columns, rows
    and states are bound to them by the content digest that :meth:`EventSet.load` verifies (an archive whose arrays
    differ from the saved ones is refused there, before this function runs). An archive written before L17 has no
    content digest (``integrity`` NOT_RECORDED): CONTENT_DIGEST_NOT_RECORDED, never VERIFIED -- the values cannot be
    shown to be the ones produced; ``content`` reports the check (IN_MEMORY for an event set never saved).

    DSR-20 (L16): the derived properties (the rows) have their own producer (:func:`phonolab.events.features_producer`),
    compared exactly like the producer of the events: ``raw_producer`` and ``features_producer`` report both statuses
    separately (a change of the derivation alone leaves the raw events VERIFIED -- they stay reusable from the event
    cache -- and the event set is not VERIFIED). An event set written before L16 has no record of it:
    FEATURES_PRODUCER_NOT_RECORDED, never VERIFIED (its derivation cannot be demonstrated).

    DSR-26: the population registry (``stats["population"]``, :func:`population_registry`) is a required key --
    an event set collected before it (``MISSING_KEYS``, ``stats_keys_missing: ["population"]``) does not say which
    segments were excluded before measurement and is never taken as complete; its entries must not be rows of the
    event set and must be of the analysed partitions (``POPULATION_INCONSISTENT``); it is part of the dataset
    digest."""
    stats = eventset.stats or {}
    integrity = getattr(eventset, "integrity", None)
    out = {"status": "VERIFIED", "rows_checked": 0, "missing_keys": 0, "mode_missing": 0, "unknown_source": 0,
           "source_mismatch": 0, "key_mismatch": 0,
           "content": "IN_MEMORY" if integrity is None else integrity["status"]}
    if "config" not in stats and "source_identities" not in stats:
        return {**out, "status": "PROVENANCE_MISSING",
                "reason": "no configuration / source identities stored (event set written before D10)"}
    if integrity is not None and integrity["status"] != "VERIFIED":
        return {**out, "status": "CONTENT_DIGEST_NOT_RECORDED",
                "reason": "no content digest stored (event set written before L17): its values, columns, rows and "
                          "states cannot be shown to be the ones produced"}
    absent = [k for k in EVENT_STATS_KEYS if k not in stats]
    if absent:
        return {**out, "status": "MISSING_KEYS", "stats_keys_missing": absent}
    current = {"measurement_revision": MEASUREMENT_REVISION, "events_revision": EVENTS_REVISION,
               "features_revision": FEATURES_REVISION}
    changed = {k: [stats.get(k), v] for k, v in current.items() if stats.get(k) != v}
    if changed:
        return {**out, "status": "REVISION_CHANGED", "revisions": changed}
    # D11: the full fingerprint, compared exactly (an empty / truncated value is never a match)
    producer = compare_fingerprint(stats["producer"], events_producer())
    # DSR-20 (L16): the producer of the derived properties, reported apart from the producer of the raw events
    derived = compare_fingerprint(stats.get("features_producer"), features_producer())
    out.update(raw_producer=producer, features_producer=derived)
    if producer != "VERIFIED":
        return {**out, "status": "PRODUCER_CHANGED" if producer == "CHANGED" else "PRODUCER_" + producer,
                "producer": producer}
    if derived != "VERIFIED":
        return {**out, "status": "FEATURES_PRODUCER_" + derived,
                "reason": "the derived properties of the rows were computed by another code than the current one"
                          if derived == "CHANGED" else
                          "no fingerprint of the code that derived the properties (event set written before L16)"
                          if derived == "NOT_RECORDED" else "malformed stored fingerprint of the deriving code"}
    if stats.get("producer_check") != "VERIFIED":
        # the cached events predate the producer record: their compatibility is assumed, not verified
        out["status_if_rows_verified"] = "COMPATIBLE_ASSUMED"
    config = MeasureConfig.from_dict(stats["config"])
    if config.key() != stats["config_key"]:
        return {**out, "status": "CONFIG_MISMATCH"}
    sources = stats["source_identities"] or {}
    # D11: a PCM hash must be a full SHA-256 (an empty / truncated one would match an empty row field)
    bad = sorted(n for n, identity in sources.items() if any(k not in identity for k in SOURCE_IDENTITY_KEYS)
                 or not valid_fingerprint(identity.get("pcm_sha256")))
    if bad:
        return {**out, "status": "MISSING_KEYS", "identity_keys_missing": bad[:20]}
    modes = list(stats["modes"])
    for item in eventset.meta:
        out["rows_checked"] += 1
        if any(k not in item for k in EVENT_ROW_KEYS):
            out["missing_keys"] += 1
            continue
        keys = item["event_keys"] or {}
        if any(mode not in keys for mode in modes):
            out["mode_missing"] += 1
            continue
        identity = sources.get(item["source"])
        if identity is None:
            out["unknown_source"] += 1
            continue
        if (str(item["source_pcm_sha256"]) != str(identity["pcm_sha256"])
                or int(item["sample_rate"]) != int(identity["sample_rate"])):
            out["source_mismatch"] += 1
            continue
        if any(events_key(config, identity, mode, int(item["start"]), int(item["stop"])) != keys[mode] for mode in modes):
            out["key_mismatch"] += 1
    for reason in ("missing_keys", "mode_missing", "unknown_source", "source_mismatch", "key_mismatch"):
        if out[reason]:
            out["status"] = reason.upper()
            break
    # DSR-26: the population registry must describe segments that are not rows (an excluded or duplicate id that is
    # also a measured row would be counted twice) of the analysed partitions
    population = stats["population"] if isinstance(stats["population"], dict) else {}
    row_ids = {str(item.get("segment_id")) for item in eventset.meta}
    out["population_excluded"] = len(population.get("excluded") or [])
    clash = sorted({str(e.get("segment_id")) for e in population.get("excluded") or []} & row_ids)
    clash += sorted({str(e.get("segment_id")) for e in population.get("duplicates") or []
                     if e.get("segment_id") != e.get("duplicate_of")} & row_ids)
    foreign = sorted({str(e.get("split")) for e in population.get("excluded") or []} - set(stats["splits"] or []))
    if out["status"] == "VERIFIED" and (not population or clash or foreign
                                        or any(k not in population for k in ("excluded", "duplicates", "outside"))):
        out.update(status="POPULATION_INCONSISTENT", population_rows_clash=clash[:20], population_splits=foreign)
    # D11: the stored dataset digest must be the one of the stored sources and rows (labels, intervals, units,
    # partitions, metadata) -- DSR-26: and of the population registry
    if out["status"] == "VERIFIED" and _dataset_digest(sources, eventset.meta, stats["splits"], stats["max_sources"],
                                                       population) != stats["dataset_digest"]:
        out["status"] = "DATASET_DIGEST_MISMATCH"
    if out["status"] == "VERIFIED" and out.pop("status_if_rows_verified", None):
        out["status"] = "COMPATIBLE_ASSUMED"
    out["producer_check"] = stats.get("producer_check")
    return out


# ------------------------------------------------------------------------------------------------- design

def unit_of(item: dict, unit_mode: str) -> str:
    """The unit of one row (or of one excluded segment) in ``unit_mode``: the source recording, or the confirmed
    person / contributor id (``""`` when it has none)."""
    if unit_mode == "source_recording":
        return str(item.get("source_record_id") or item.get("source", "") or "")
    # ST-16 / DSR-30: the loader's identity of the row -- its own account or the account of a univocal alias;
    # never the conservative group of linked aliases (``speaker_unit``)
    state = item.get("speaker_identity_state") or ""
    if state:
        return str(item.get("speaker_identity") or "") if state in ACCOUNT_STATES else ""
    client = item.get("source_client_id") or ""
    kind = (item.get("speaker_unit_kind") or "").lower()
    return str(client or (item.get("speaker_unit", "") if kind in CONFIRMED_KINDS else "") or "")


#: DSR-26: the unit of a measured row / excluded segment without one in ``unit_mode`` (counted, never dropped)
UNIT_UNKNOWN = "UNIT_UNKNOWN"
#: ST-16 / DSR-30: why a row has no ``confirmed_speaker`` unit, by the loader's identity state
IDENTITY_EXCLUSION = {"AMBIGUOUS_ALIAS": "ambiguous_alias", "DECLARED_PERSON": "declared_person_not_confirmed",
                      "UNKNOWN": "no_account_no_link"}


def identity_exclusion(item: dict) -> str:
    """ST-16 / DSR-30: the reason a row has no ``confirmed_speaker`` unit (rows built without the loader's identity
    state: ``no_confirmed_id``)."""
    state = item.get("speaker_identity_state") or ""
    return IDENTITY_EXCLUSION.get(state, "no_identity") if state else "no_confirmed_id"


def _identity_evidence(meta: Sequence[dict], unit: np.ndarray, keep: np.ndarray) -> dict:
    """ST-16 / DSR-30: what the ``confirmed_speaker`` units rest on -- the rows per identity state, the excluded
    rows with their reason, whether each unit is an account or a person, the univocal alias links (with the
    records that document them) and the ambiguous aliases."""
    def link(item):
        try:
            return json.loads(item.get("speaker_identity_link") or "{}")
        except ValueError:
            return {}

    states = Counter(item.get("speaker_identity_state") or "NOT_RECORDED" for item in meta)
    reasons = Counter(identity_exclusion(item) for item, kept in zip(meta, keep) if not kept)
    kinds: dict = defaultdict(set)
    links: dict = {}
    ambiguous = Counter()
    for item, name, kept in zip(meta, unit, keep):
        state = item.get("speaker_identity_state") or ""
        if kept:
            account = state in ACCOUNT_STATES or (not state and bool(item.get("source_client_id")))
            kinds[str(name)].add("account" if account else "person")
        if kept and state == "ACCOUNT_BY_ALIAS":
            found = link(item)
            key = (found.get("alias", ""), str(name))
            entry = links.setdefault(key, {"alias": key[0], "account": key[1], "basis": found.get("basis", ""),
                                           "rows": 0, "linking_records": found.get("linking_records", [])})
            entry["rows"] += 1
        elif state == "AMBIGUOUS_ALIAS":
            found = link(item)
            ambiguous[(found.get("alias", ""), tuple(found.get("accounts", ())))] += 1
    return {"identity_rule": SPEAKER_IDENTITY_RULE,
            "rows_by_identity_state": dict(sorted(states.items())),
            "excluded_rows": int((~keep).sum()), "excluded_by_reason": dict(sorted(reasons.items())),
            "evidence_identifies": {"account": sum(1 for k in kinds.values() if k == {"account"}),
                                    "person": sum(1 for k in kinds.values() if "person" in k)},
            "evidence_note": "account = a contributor account (client_id), not a verified person; person = a "
                             "confirmed person kind declared in the metadata",
            "alias_links": [links[key] for key in sorted(links)],
            "ambiguous_aliases": [{"alias": alias, "accounts": list(accounts), "rows": n}
                                  for (alias, accounts), n in sorted(ambiguous.items())]}


def _coverage_ratio(measured: int, eligible: int) -> dict:
    return {"measured": measured, "eligible": eligible, "text": f"{measured}/{eligible}",
            "rate": measured / eligible if eligible else None}


def population_summary(eventset: "EventSet", unit_mode: str) -> dict:
    """DSR-26: the D population per label and per unit *before* alignment.

    ``eligible = measured + excluded``: the measured rows of the event set and the segments excluded before
    measurement (``stats["population"]``), each excluded segment in state EXCLUDED with its reason. The
    measurement coverage of a label / unit is ``measured / eligible`` (``rate`` None when nothing is eligible).
    Without the registry (an event set collected before DSR-26, or built in memory) the status is
    REGISTRY_MISSING: the measured counts are reported, the eligible ones are unknown (None), never assumed equal
    to the measured ones. Duplicates are listed apart (never observations); the counts outside the population
    (other partitions, unselected sources) are reported as they were recorded."""
    population = (eventset.stats or {}).get("population")
    measured_label = Counter(str(item.get("label", "")) for item in eventset.meta)
    measured_unit = Counter(unit_of(item, unit_mode) or UNIT_UNKNOWN for item in eventset.meta)
    if not isinstance(population, dict):
        return {"status": "REGISTRY_MISSING", "unit_mode": unit_mode,
                "reason": "event set without the population registry (collected before DSR-26 or built in memory): "
                          "the segments excluded before measurement are unknown",
                "totals": {"measured": len(eventset.meta), "eligible": None, "excluded": None},
                "by_label": {label: {"measured": n, "eligible": None, "excluded": None, "excluded_by_reason": None,
                                     "measurement_coverage": None} for label, n in sorted(measured_label.items())},
                "by_unit": {unit: {"measured": n, "eligible": None, "excluded": None, "excluded_by_reason": None,
                                   "measurement_coverage": None} for unit, n in sorted(measured_unit.items())}}
    excluded = [{"segment_id": e.get("segment_id", ""), "source_record_id": e.get("source_record_id", ""),
                 "label": e.get("label", ""), "unit": unit_of(e, unit_mode) or UNIT_UNKNOWN,
                 "split": e.get("split", ""), "state": "EXCLUDED", "reason": e.get("reason", "")}
                for e in population.get("excluded") or []]
    excluded = sorted(excluded, key=lambda e: (e["label"], e["unit"], e["segment_id"], e["reason"]))

    def table(measured: Counter, key: str) -> dict:
        reasons: dict = defaultdict(Counter)
        for e in excluded:
            reasons[e[key]][e["reason"]] += 1
        out = {}
        for level in sorted(set(measured) | set(reasons)):
            m, x = measured.get(level, 0), sum(reasons[level].values())
            out[level] = {"measured": m, "excluded": x, "eligible": m + x,
                          "excluded_by_reason": dict(sorted(reasons[level].items())),
                          "measurement_coverage": _coverage_ratio(m, m + x)}
        return out

    by_reason = Counter(e["reason"] for e in excluded)
    return {"status": "RECORDED", "unit_mode": unit_mode, "rule": population.get("rule", POPULATION_RULE),
            "totals": {"measured": len(eventset.meta), "excluded": len(excluded),
                       "eligible": len(eventset.meta) + len(excluded),
                       "excluded_by_reason": dict(sorted(by_reason.items())),
                       "measurement_coverage": _coverage_ratio(len(eventset.meta), len(eventset.meta) + len(excluded)),
                       "duplicates": len(population.get("duplicates") or [])},
            "by_label": table(measured_label, "label"), "by_unit": table(measured_unit, "unit"),
            "excluded_segments": excluded, "duplicates": _canonical(population.get("duplicates") or []),
            "outside": population.get("outside") or {}}


def design_for(meta: Sequence[dict], unit_mode: str) -> tuple[Design | None, np.ndarray, dict]:
    """Design of the rows and the evidence level of ``unit_mode`` (see the module docstring)."""
    if unit_mode not in UNIT_LABEL:
        raise StageDError(f"unit mode must be one of {tuple(UNIT_LABEL)}")
    recording = np.asarray([unit_of(item, "source_recording") for item in meta], dtype=str)
    kinds = Counter(item.get("speaker_unit_kind", "") for item in meta)
    if unit_mode == "source_recording":
        unit, keep = recording, np.ones(len(meta), dtype=bool)
        evidence = {"unit_mode": unit_mode, "evidence_level": "RECORDING_CONFOUNDED", "unit_meaning": UNIT_LABEL[unit_mode],
                    "speaker_unit_kinds": dict(kinds),
                    "note": "speaker, microphone, channel and session effects are confounded: a unit effect is not timbre"}
    else:
        unit = np.asarray([unit_of(item, unit_mode) for item in meta], dtype=str)
        keep = unit != ""
        per_speaker = Counter()
        for speaker in set(unit[keep].tolist()):
            per_speaker[len(set(recording[keep & (unit == speaker)].tolist()))] += 1
        evidence = {"unit_mode": unit_mode, "unit_meaning": UNIT_LABEL[unit_mode], "rows_with_identity": int(keep.sum()),
                    "speakers": len(set(unit[keep].tolist())), "speakers_by_recording_count": dict(sorted(per_speaker.items())),
                    "speaker_unit_kinds": dict(kinds), **_identity_evidence(meta, unit, keep)}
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
                    [item.get("segment_id", "") for item in meta],
                    # DSR-23: the physical identity of every row travels with the design to the split
                    [item.get("source_pcm_sha256") or "" for item in meta],
                    [item.get("segment_pcm_sha256") or "" for item in meta])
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
    ABSENT (UNMEASURABLE is not evidence of absence; D11: EXCLUDED is no evidence either -- the measurement was
    structurally impossible there). Presence rate in the label vs every other label with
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
        evidence = (s == PRESENT) | (s == ABSENT)       # D11: neither UNMEASURABLE nor EXCLUDED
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


def relation_schedule(relations: list[dict], *, block: int, family_floor: float, exploration: float,
                      seed: int) -> tuple[list[dict], int]:
    """Deterministic order in which the relations are evaluated (requirement 33). The prioritised list is cut
    into blocks of ``block`` relations; in each block every family first keeps a floor of its best remaining
    relations, the global priority fills the rest of the exploitation share, and a share ``exploration`` is
    drawn at random from all lower priorities (so no region stays unexplored). A relation budget B evaluates
    the first B relations of this order: a larger budget continues the same order (the ledger keeps what was
    already evaluated), it never re-draws the first blocks."""
    # DSR-31 (L12): a block of 0 relations never shrank ``remaining`` (``while remaining`` repeated the same state
    # forever); the block is a count >= 1 and the shares are fractions of it
    block = check_count("schedule_block", block, minimum=1)
    check_fraction("family_floor", family_floor)
    check_fraction("exploration", exploration)
    families = sorted({r["family"] for r in relations})
    floor = max(1, int(block * family_floor / max(len(families), 1))) if families else 0
    rng = np.random.default_rng([seed, 7])
    remaining, order = list(relations), []
    while remaining:
        size = min(block, len(remaining))
        exploit = int(round(size * (1 - exploration)))
        taken, per_family, chosen = set(), Counter(), []
        for r in remaining:
            if per_family[r["family"]] < floor and len(chosen) < exploit:
                chosen.append(r)
                taken.add(r["name"])
                per_family[r["family"]] += 1
        for r in remaining:
            if len(chosen) >= exploit:
                break
            if r["name"] not in taken:
                chosen.append(r)
                taken.add(r["name"])
        rest = [r for r in remaining if r["name"] not in taken]
        k = min(len(rest), size - len(chosen))
        picked = sorted(rng.choice(len(rest), k, replace=False)) if k else []
        drawn = {rest[i]["name"] for i in picked}
        for i in picked:
            rest[i]["explored"] = True
        order += chosen + [rest[i] for i in picked]
        left = [r for r in rest if r["name"] not in drawn]
        if len(left) >= len(remaining):   # defensive (DSR-31): every block takes at least one relation
            raise StageDError(f"relation schedule made no progress ({len(remaining)} relations, block {block})")
        remaining = left
    return order, floor


#: candidates examined per serve of a chain frontier node / of a lazy family (round-robin, requirement 33)
CHAIN_QUOTA = 8
LAZY_QUOTA = 32


def _chain_search(space: ChainSpace, label_share: dict, evaluate_all: Callable, done: dict, *, ledger, budget: int,
                  advance: int, min_units: int, step: int, request: str = "") -> dict:
    """Progressive event chains (D8, requirements 4 and 33), without a top-k cut and without a fixed budget that
    abandons chains for good.

    The frontier holds every chain that can still be extended (and the seeds: every two events of a stem). It
    is served *round-robin*: the node served the fewest times first (a new chain starts at the count of its
    parent: virtual time, so neither the seeds nor the old chains are starved by the new ones), the priority
    (discovery label share) only breaks ties; each serve examines the next ``CHAIN_QUOTA`` candidates of the
    node (its lazy cursor, :class:`phonolab.grammar.ChainSpace`). A chain enters the frontier when it is present
    in >= ``min_units`` discovery units: an extension is present only where the chain is (exact pruning, never
    a ranking cut). A candidate already evaluated (ledger, or reached through another parent) costs no budget.

    The frontier, the per-node cursors and the number of evaluated chains are persisted in the relation ledger
    after each batch is committed (inclusive cursor): a larger budget or ``advance`` continues the same
    search, an interrupted one resumes without evaluating a chain twice."""
    nodes = ledger.frontier() if ledger is not None else {}
    nodes = {k: n for k, n in nodes.items() if tuple(n["stem"]) in space.tokens
             and (n["tokens"] is None or all(t in space.by_token[tuple(n["stem"])] for t in n["tokens"]))}
    dirty = set()
    for seed in space.seed_nodes():
        if seed["id"] not in nodes:
            seed["priority"] = max((label_share.get(e["time"], 0.0) for e in space.events[tuple(seed["stem"])]),
                                   default=0.0)
            nodes[seed["id"]] = seed
            dirty.add(seed["id"])
    spent = int(ledger.state("chain_cursor", 0) or 0) if ledger is not None else 0
    plan = None
    if ledger is not None:
        # D11: resume / re-run / continuation told apart (:meth:`RelationLedger.plan`), pending stored first
        plan = ledger.plan(budget, advance, prefix="chain_", request=request)
        target = plan["target"]
        ledger.begin(plan)
    else:
        target = budget + max(int(advance), 0)
    heap = [(n["served"], -n["priority"], n["id"]) for n in nodes.values() if not n["exhausted"]]
    heapq.heapify(heap)
    fresh = reused = pruned = rounds = 0

    def admit(item: dict, parent: dict) -> None:
        nonlocal pruned
        cid = f"chain:{item['name']}"
        if cid in nodes:
            return
        if (item.get("units") or 0) < min_units:
            pruned += 1                                  # its extensions cannot reach min_units either
            return
        node = {"id": cid, "stem": list(item["stem"]), "tokens": list(item["tokens"]),
                "priority": float(item.get("label_share") or 0.0), "served": parent["served"], "cursor": 0,
                "exhausted": False}
        node["exhausted"] = space.size(node) == 0
        nodes[cid] = node
        dirty.add(cid)
        if not node["exhausted"]:
            heapq.heappush(heap, (node["served"], -node["priority"], cid))

    if ledger is not None and dirty:
        ledger.save_frontier([nodes[i] for i in sorted(dirty)])
        dirty.clear()
    while heap and spent + fresh < target:
        batch, parent_of, known = [], {}, []
        while heap and len(batch) < step and spent + fresh + len(batch) < target:
            _, _, nid = heapq.heappop(heap)
            node = nodes[nid]
            size, start = space.size(node), node["cursor"]
            i = start
            while i < size and i - start < CHAIN_QUOTA and spent + fresh + len(batch) < target:
                relation = space.relation(node["stem"], space.candidate(node, i))
                i += 1
                name = relation["name"]
                if f"chain:{name}" in nodes or name in parent_of:
                    continue                             # reached through another parent
                parent_of[name] = node
                if name in done:
                    known.append(done[name])             # evaluated before: no budget
                    reused += 1
                else:
                    relation["priority"] = node["priority"]
                    batch.append(relation)
            node["cursor"], node["served"] = i, node["served"] + 1
            node["exhausted"] = i >= size
            dirty.add(nid)
            if not node["exhausted"]:
                heapq.heappush(heap, (node["served"], -node["priority"], nid))
        items = evaluate_all(batch) if batch else []    # committed to the ledger before the cursor moves
        for item in known + items:
            admit(item, parent_of[item["name"]])
        fresh += len(batch)
        rounds += 1
        if ledger is not None:
            ledger.save_frontier([nodes[i] for i in sorted(dirty)])
            ledger.set_state(chain_cursor=spent + fresh)
        dirty.clear()
    if ledger is not None:
        ledger.finish(plan, spent + fresh)
    open_nodes = [n for n in nodes.values() if not n["exhausted"]]
    by_length = Counter(len(n["tokens"]) for n in nodes.values() if n["tokens"] is not None)
    return {"budget": int(budget), "advance": int(advance), "target": target, "cursor_before": spent,
            "operation": None if plan is None else plan["mode"], "request": None if plan is None else plan["request"],
            "cursor": spent + fresh, "evaluated_this_search": fresh, "reused_without_budget": reused,
            "pruned_below_min_units": pruned, "rounds": rounds, "stems": len(space.tokens),
            "events_by_stem_max": max((len(v) for v in space.tokens.values()), default=0),
            "frontier_nodes": len(nodes), "frontier_open": len(open_nodes),
            "frontier_open_seeds": sum(1 for n in open_nodes if n["tokens"] is None),
            "frontier_chains_by_length": {str(k): v for k, v in sorted(by_length.items())},
            "min_served_open": min((n["served"] for n in open_nodes), default=None),
            "max_served_open": max((n["served"] for n in open_nodes), default=None),
            "complete": not open_nodes,
            "rule": "round-robin over the persistent frontier (fewest serves first, priority only breaks ties), "
                    f"{CHAIN_QUOTA} candidates per serve; no top-k, no rank condition; a chain is extended at "
                    "either end while present in >= min_units discovery units (exact pruning); the budget only "
                    "moves the persistent cursor: --continue-search continues the same frontier"}


def _lazy_search(families: dict, label_share: dict, evaluate_all: Callable, done: dict, seen: set, *, ledger,
                 budget: int, advance: int, step: int, request: str = "") -> dict:
    """The lazy relation families of :func:`phonolab.grammar.lazy_families` (D8, requirement 10), served
    round-robin (the family drawn the fewest times first, then by name), ``LAZY_QUOTA`` candidates per serve
    from each family's persistent stream position; a relation already evaluated costs no budget. Per-family
    cursors, serve counts and exhaustion are persisted in the ledger after each batch is committed: a larger
    budget continues every family where it stopped, none is abandoned (each is reached again after at most
    one turn of the others)."""
    state = (lambda key, default: ledger.state(key, default)) if ledger is not None else (lambda key, default: default)
    cursors = {f: int(v) for f, v in (state("lazy_cursors", {}) or {}).items()}
    served = {f: int(v) for f, v in (state("lazy_served", {}) or {}).items()}
    exhausted = set(state("lazy_exhausted", []) or []) & set(families)
    spent = int(state("lazy_cursor", 0) or 0)
    plan = None
    if ledger is not None:
        plan = ledger.plan(budget, advance, prefix="lazy_", request=request)      # D11 (see _chain_search)
        target = plan["target"]
        ledger.begin(plan)
    else:
        target = budget + max(int(advance), 0)
    heap = [(served.get(f, 0), f) for f in sorted(families) if f not in exhausted]
    heapq.heapify(heap)
    streams, fresh, reused, rounds = {}, 0, 0, 0
    evaluated_by_family = Counter()
    while heap and spent + fresh < target:
        batch = []
        while heap and len(batch) < step and spent + fresh + len(batch) < target:
            _, family = heapq.heappop(heap)
            if family not in streams:
                streams[family] = islice(families[family](), cursors.get(family, 0), None)
            taken = 0
            while taken < LAZY_QUOTA and spent + fresh + len(batch) < target:
                relation = next(streams[family], None)
                if relation is None:
                    exhausted.add(family)
                    break
                cursors[family] = cursors.get(family, 0) + 1
                taken += 1
                name = relation["name"]
                if name in seen or any(r["name"] == name for r in batch):
                    continue
                if name in done:
                    reused += 1
                    continue
                relation["priority"] = max(label_share.get(n, 0.0) for n in relation["inputs"])
                batch.append(relation)
                evaluated_by_family[family] += 1
            served[family] = served.get(family, 0) + 1
            if family not in exhausted:
                heapq.heappush(heap, (served[family], family))
        if batch:
            evaluate_all(batch)                          # committed to the ledger before the cursors move
        fresh += len(batch)
        rounds += 1
        if ledger is not None:
            ledger.set_state(lazy_cursors=cursors, lazy_served=served, lazy_exhausted=sorted(exhausted),
                             lazy_cursor=spent + fresh)
        if not batch and not heap:
            break
    if ledger is not None:
        ledger.finish(plan, spent + fresh)
    return {"budget": int(budget), "advance": int(advance), "target": target, "cursor_before": spent,
            "operation": None if plan is None else plan["mode"], "request": None if plan is None else plan["request"],
            "cursor": spent + fresh, "evaluated_this_search": fresh, "reused_without_budget": reused,
            "rounds": rounds,
            "families": {f: {"stream_position": cursors.get(f, 0), "served": served.get(f, 0),
                             "exhausted": f in exhausted, "evaluated_this_search": evaluated_by_family.get(f, 0)}
                         for f in sorted(families)},
            "families_open": sorted(set(families) - exhausted),
            "rule": f"round-robin over the families (fewest serves first), {LAZY_QUOTA} candidates per serve from the "
                    "persistent stream position; lazy streams (nothing listed before it is drawn); the budget only "
                    "moves the persistent cursors: --continue-search continues every family"}


class _LazyColumns(Columns):
    """Columns of an event set loaded on first use (D10 rare path: the pools of the rare labels are searched
    lazily, so only the columns a relation actually reads are built)."""

    def __init__(self, eventset: "EventSet", rows: np.ndarray, base: dict | None = None):
        super().__init__(base or {}, window=(eventset.stats or {}).get("window"),
                         states=getattr(base, "states", None))
        self._eventset, self._rows = eventset, rows

    def __contains__(self, name) -> bool:
        return dict.__contains__(self, name) or name in self._eventset._position

    def __missing__(self, name):
        if name not in self._eventset._position:
            raise KeyError(name)
        values, states = self._eventset.column(name)
        item = (values[self._rows], states[self._rows] == PRESENT)
        dict.__setitem__(self, name, item)
        self.states[name] = states[self._rows]           # D11: the four states travel with the column
        return item

    def get(self, name, default=None):
        return self[name] if name in self else default


def property_acoustics(names: list[str], columns: dict, masks: dict) -> dict:
    """Acoustic reliability of single properties (D10, requirement 24: the native-stability and complementary
    paths): the propagated per-row SE of the property itself (:func:`phonolab.grammar._se_column`; none for a
    stage C descriptor -- UNDETERMINED, never zero) against its total variance, judged on each row mask
    (:func:`phonolab.grammar.stability`). ``masks``: part -> row mask."""
    out = {}
    for name in names:
        if name not in columns:
            continue
        values, present = columns[name]
        values, present = np.asarray(values, dtype=float), np.asarray(present, dtype=bool)
        se = None if name.startswith("aggregated:") else _se_column(name, columns)
        n = len(values)
        extra = {"se": np.full(n, np.nan) if se is None else se, "reasons": {}, "propagated": se is not None,
                 "condition": np.ones(n), "coefficients": []}
        out[name] = {part: numeric_stability(values, present, extra, mask) for part, mask in masks.items()}
    return out


def _rare_coefficients(relation: dict, columns: dict, design: Design, mask: np.ndarray) -> dict | None:
    """Coefficients of a relation of the rare path fitted on ``mask`` (the discovery rows of the label's compared
    units, D11); ``None`` when the operator needs none. ``status`` COEFFICIENT_NOT_IDENTIFIABLE when the data do
    not identify them (fewer than 5 units / no spread for lambda, no PRESENT row for a median): the relation is
    then kept in that state, without an estimate -- never evaluated with a fixed default (another formula)."""
    from .cancellation import fit_coefficients

    if relation["op"] not in COEFFICIENT_OPS:
        return None
    coefficients = fit_coefficients(relation, columns, design, mask)
    if relation["op"] in ("power", "lin"):
        ok = bool(coefficients.get("lambda_fitted"))
    else:
        ok = all(bool(np.any(columns[n][1] & mask & np.isfinite(columns[n][0]))) for n in relation["inputs"])
    return {**coefficients, "status": "FITTED" if ok else "COEFFICIENT_NOT_IDENTIFIABLE"}


def _rare_relations(label: str, pool: list[str], columns: dict, design: Design, disc: "LabelUnits",
                    held: "LabelUnits", in_disc: np.ndarray, *, ledger, budget: int, chain_budget: int, advance: int,
                    shares: dict, min_units: int, phase: dict, statistical: bool, request: str = "",
                    step: int = 256) -> dict:
    """Relations of the rare path for one label (D10 / D11): the lazy families, the eager grammar (D11: with
    ``power`` / ``lin`` / ``interaction`` -- their coefficients fitted on the discovery rows of the label's
    compared units, :func:`_rare_coefficients`; not identifiable -> COEFFICIENT_NOT_IDENTIFIABLE, no estimate) and
    the event chains over ``pool``, each relation scored by the within-unit contrast of the label
    (:func:`phonolab.rare.contrast`, four states propagated through the relation). Persistent per label (own
    ledger code: relations, cursors, chain frontier, D11 operations): a larger budget or ``advance`` continues
    every stream, the same request resumes at the same target. The chain frontier is pruned exactly on the
    compared units where the chain is PRESENT on either side (an extension is present only where the chain is):
    below :data:`phonolab.rare.RARE_MIN_UNITS` of them no sign test can reach the level (statistical tier), below
    one nothing can be estimated (descriptive tier, ``statistical`` False)."""
    from .grammar import acoustic_class, stability

    done = ledger.evaluated() if ledger is not None else {}
    fit_rows = in_disc & np.isin(design.unit, [u for u, _, _ in disc.pairs])

    def score(relation: dict) -> dict:
        item = {"name": relation["name"], "op": relation["op"], "family": relation["family"],
                "inputs": list(relation["inputs"]), "stem": relation.get("stem"), "tokens": relation.get("tokens"),
                "label": label}
        classes = sorted({phase[n.rsplit(":", 1)[-1]]["class"] for n in relation["inputs"] if n.rsplit(":", 1)[-1] in phase})
        if classes:
            item["phase_classes"] = classes
        try:
            coefficients = _rare_coefficients(relation, columns, design, fit_rows)
            fitted = relation if coefficients is None else {**relation, **{k: coefficients.get(k) for k in (
                "lambda", "lambda_se", "medians", "medians_se")}}
            item["relation"] = fitted
            if coefficients is not None:
                item["coefficients"] = coefficients
                if coefficients["status"] != "FITTED":
                    item.update(status="COEFFICIENT_NOT_IDENTIFIABLE", units=0, label_share=0.0, p_min=math.nan)
                    return item
            values, present, extra = evaluate_fitted(fitted, columns, design.duration, with_uncertainty=True)
        except (KeyError, ValueError, ZeroDivisionError, FloatingPointError) as exc:
            item.update(status="UNEVALUABLE", reason=f"{type(exc).__name__}: {exc}", units=0, label_share=0.0,
                        p_min=math.nan)
            return item
        c = contrast(values, extra["state"], disc)
        item.update(rare=c, units=c["compared_units_present_any"], p_min=c["p_min"],
                    label_share=(-math.log10(c["p_min"]) if math.isfinite(c["p_min"]) and c["p_min"] > 0 else 0.0))
        numeric = stability(values, present, extra, in_disc)
        item["acoustic_class"] = acoustic_class(numeric)
        item["stability_status"] = numeric.get("status")
        item["value_states"] = extra.get("value_states")
        return item

    def evaluate_all(batch: list[dict]) -> list[dict]:
        fresh = [score(r) for r in batch if r["name"] not in done]
        if ledger is not None and fresh:
            ledger.add(fresh)
        for item in fresh:
            done[item["name"]] = item
        return [done[r["name"]] for r in batch]

    families = lazy_families(pool)
    eager = None

    def eager_stream():
        nonlocal eager
        if eager is None:
            eager = generate(pool)                       # D11: every operator, fitted coefficients included
        return iter(eager)

    families["rare: eager grammar"] = eager_stream
    space = ChainSpace([n for n in pool])
    chains = _chain_search(space, shares, evaluate_all, done, ledger=ledger, budget=chain_budget, advance=advance,
                           min_units=RARE_MIN_UNITS if statistical else 1, step=step, request=request)
    lazy = _lazy_search(families, shares, evaluate_all, done, set(), ledger=ledger, budget=budget, advance=advance,
                        step=step, request=request)
    items = {n: it for n, it in done.items() if it.get("label") == label and "rare" in it
             and it.get("kind", "relation") == "relation"}
    chosen = select_candidates({n: it["rare"] for n, it in items.items()})
    out = []
    for name in sorted(chosen, key=lambda n: (items[n]["rare"]["p_min"], n)):
        it = items[name]
        # D11: the held-out re-test uses the definition fitted on discovery (every coefficient and its SE)
        values, _, extra = evaluate_fitted(it["relation"], columns, design.duration, with_uncertainty=True)
        rep = replication(it["rare"], contrast(values, extra["state"], held), len(held.label_units), min_units)
        out.append({k: v for k, v in it.items() if k != "relation"} | rep)
    labelled = [it for it in done.values() if it.get("label") == label and it.get("kind", "relation") == "relation"]
    return {"evaluated": len(items),
            "unevaluable": sum(1 for it in labelled if it.get("status") == "UNEVALUABLE"),
            "coefficient_not_identifiable": sum(1 for it in labelled if it.get("status") == "COEFFICIENT_NOT_IDENTIFIABLE"),
            "by_status": dict(Counter(it["rare"]["status"] for it in items.values()).most_common()),
            "by_tier": dict(Counter(it["rare"]["tier"] for it in items.values()).most_common()),
            "by_family": dict(Counter(it["family"] for it in items.values()).most_common()),
            "by_acoustic_class": dict(Counter(it.get("acoustic_class") for it in items.values()).most_common()),
            "candidates": out, "chain_search": chains, "lazy_search": lazy}


def _rare_history(ledger, props: list[dict], relations: list[dict], identity: dict) -> dict:
    """D10 (requirement 33): append-only history of the exploratory candidates of one label (properties and
    relations, with their held-out replication). A candidate of an earlier search that is not one now keeps its
    earlier record, reported with ``current_validity`` :data:`HISTORICAL_VALIDITY` (its BH decision belongs to
    that search). D11 (PAS 9): the history is the label's own (the ledger's scope), separated by kind, search
    identity (``identity``: the targets and the tested names of this search) and code revision; append-only."""
    stamp = time.time()
    records = ([{"name": p["feature"], "kind": "property", "status": p.get("status"), "p_min": p.get("p_min"),
                 "same_direction": p.get("same_direction"), "final_confirmation": p.get("final_confirmation"),
                 "saved": stamp} for p in props]
               + [{"name": c["name"], "kind": "relation", "status": (c.get("rare") or {}).get("status"),
                   "p_min": (c.get("rare") or {}).get("p_min"), "same_direction": c.get("same_direction"),
                   "final_confirmation": c.get("final_confirmation"), "saved": stamp} for c in relations])
    if ledger is None:
        return {"search": 1, "earlier_candidates_not_current": [], "persistent": False}
    identity = {**identity, "candidates": sorted(r["name"] for r in records)}
    earlier = ledger.history("rare_candidates", exclude=ledger.search_id("rare_candidates", identity))
    recorded = ledger.record_history("rare_candidates", records, identity)
    search = recorded["search"]
    current = {r["name"] for r in records}
    by_name = defaultdict(list)
    for rec in earlier:
        by_name[rec["name"]].append(rec)
    previous = [{"name": name, "searches": [r["search"] for r in recs], "revisions": sorted({r["revision"] for r in recs}),
                 "last_status": recs[-1].get("status"), "code_current": recs[-1].get("code_current"),
                 "last_final_confirmation": recs[-1].get("final_confirmation"), "current_validity": HISTORICAL_VALIDITY}
                for name, recs in sorted(by_name.items()) if name not in current]
    return {"search": search, "search_id": recorded["search_id"], "recorded_now": recorded["new"],
            "scope": ledger.scope, "revision": ledger.revision,
            "earlier_searches": len({r["search_id"] for r in earlier}),
            "earlier_searches_other_revision": len({r["search_id"] for r in earlier if not r["code_current"]}),
            "earlier_candidates_not_current": previous, "persistent": True}


def _rare_path(eventset: "EventSet", rows: np.ndarray, design: Design, in_disc: np.ndarray, in_held: np.ndarray, *,
               candidates: list[str], eligible: set, min_units: int, ledger_of: Callable, budget: int,
               chain_budget: int, property_budget: int, advance: int, phase: dict, sensitive: set,
               request: str = "", top: int = 200) -> dict:
    """Exploratory path of the rare phonemes (D10, requirement 13; :mod:`phonolab.rare`).

    Scope: every property of every *rare* label (fewer than ``min_units`` discovery units), eligible or not, and
    for every label the properties the global eligibility (``min_units`` discovery units) excluded. D11 (PAS 9):
    a property is admitted for a label when it is PRESENT in at least one discovery row of the label's compared
    units, on either side (a property characterised by its *absence* at the label is admitted; no minimum of
    PRESENT units of the label); the admitted properties are evaluated in a deterministic order (units carrying
    them, then units of the label carrying them, then name) up to a per-label property budget with a persistent
    cursor and the D11 operations (``prop_``: resume / re-run / continuation). Labels with fewer than
    :data:`phonolab.rare.RARE_MIN_UNITS` compared units are evaluated too (descriptive tier: estimates, the
    verdict INSUFFICIENT_EVIDENCE); a label without any compared unit is NO_COMPARED_UNITS (research tier
    only). Each property is tested within units (presence with the four states, value; exact sign test, BH per
    label); the candidates are re-tested on held-out units. Relations: lazy families, the eager grammar with its
    fitted coefficients and event chains over the evaluated properties, persistent per label
    (:func:`_rare_relations`). Recording-sensitive phase properties stay in the pools and are flagged. Nothing
    here is confirmed: the final criteria are not relaxed (:func:`phonolab.rare.replication`)."""
    unit, label = design.unit, design.label
    rare = rare_labels(unit, label, in_disc, min_units)
    labels = sorted(set(label[in_disc].tolist()))
    counts = label_presence(eventset, rows, unit, label, in_disc, labels)
    position = {name: j for j, name in enumerate(eventset.names)}
    columns = _LazyColumns(eventset, rows)
    group_left = []
    for name in eventset.names:
        if re.search(r":g(pending|truncated)_(rank|crank)_count$", name):
            v, st = eventset.column(name)
            group_left.append((name.rsplit(":", 1)[-1], np.where(st[rows] == PRESENT, v[rows], np.nan)))
    out = {"revision": RARE_REVISION, "exact_floor_units": RARE_MIN_UNITS, "min_units": min_units, "tiers": list(TIERS),
           "rare_labels": rare, "labels": {}, "property_budget": int(property_budget),
           "rule": f"a property is admitted for a label when it is PRESENT in >= 1 discovery row of the label's "
                   f"compared units (either side: absence at the label admitted); statistical tier from "
                   f"{RARE_MIN_UNITS} non-tied units (2^(1-n) < 0.05 needs n >= {RARE_MIN_UNITS}), descriptive "
                   f"below (INSUFFICIENT_EVIDENCE); rare labels: every property; other labels: the properties "
                   f"excluded by the global eligibility (< {min_units} units); final confirmation never here"}
    for lab in labels:
        is_rare = lab in rare
        own = counts[lab]
        disc = LabelUnits(unit, label, in_disc, lab)
        held = LabelUnits(unit, label, in_held, lab)
        statistical = len(disc.pairs) >= RARE_MIN_UNITS
        entry = {"rare": is_rare, "discovery_units": len(disc.label_units), "compared_units": len(disc.pairs),
                 "held_out_units": len(held.label_units),
                 "tier_reachable": "STATISTICAL" if statistical else ("DESCRIPTIVE" if disc.pairs else "RESEARCH")}
        if not disc.pairs:
            entry["status"] = "NO_COMPARED_UNITS"        # no unit carries the label and another label
            out["labels"][lab] = entry
            continue
        compared_rows = np.zeros(len(unit), dtype=bool)
        for _, a, b in disc.pairs:
            compared_rows[a] = True
            compared_rows[b] = True
        present_any = units_with_presence(eventset, rows, unit, compared_rows)
        scope = [n for n in candidates if is_rare or n not in eligible]
        admitted = sorted((n for n in scope if present_any[position[n]] >= 1),
                          key=lambda n: (-int(present_any[position[n]]), -int(own[position[n]]), n))
        entry.update(pool_scope=len(scope), pool_admitted=len(admitted),
                     admitted_absent_at_label=sum(1 for n in admitted if own[position[n]] == 0))
        if not admitted:
            entry["status"] = "NO_PROPERTY_IN_SCOPE"
            out["labels"][lab] = entry
            continue
        ledger = ledger_of(lab)
        try:
            done = ledger.evaluated() if ledger is not None else {}
            plan = None
            if ledger is not None:
                plan = ledger.plan(property_budget, advance, prefix="prop_", request=request)
                ledger.begin(plan)
                target = plan["target"]
            else:
                target = property_budget + max(int(advance), 0)
            pool = admitted[:target]
            items, fresh = {}, []
            for name in pool:
                key = f"property:{name}"
                if key in done:
                    items[name] = done[key]["rare"]
                    continue
                values, _ = columns[name]
                items[name] = contrast(values, column_states(columns, name), disc)
                fresh.append({"name": key, "kind": "property", "feature": name, "label": lab, "rare": items[name]})
                if ledger is not None and len(fresh) >= 256:
                    ledger.add(fresh)                    # committed before the cursor moves
                    fresh = []
            if ledger is not None:
                if fresh:
                    ledger.add(fresh)
                ledger.finish(plan, len(pool))
            chosen = select_candidates(items)
            shares = {n: (-math.log10(it["p_min"]) if math.isfinite(it["p_min"]) and it["p_min"] > 0 else 0.0)
                      for n, it in items.items()}
            props = []
            for name in sorted(chosen, key=lambda n: (items[n]["p_min"], n)):
                values, _ = columns[name]
                rep = replication(items[name], contrast(values, column_states(columns, name), held),
                                  len(held.label_units), min_units)
                props.append({"feature": name, "eligible_globally": name in eligible,
                              "label_units_present": int(own[position[name]]),
                              "phase_class": (phase.get(name.rsplit(":", 1)[-1]) or {}).get("class"),
                              "recording_sensitive": name.rsplit(":", 1)[-1] in sensitive, **items[name], **rep})
            entry.update(status="SCANNED" if statistical else "SCANNED_DESCRIPTIVE_ONLY",
                         properties_tested=len(items),
                         properties_by_status=dict(Counter(it["status"] for it in items.values()).most_common()),
                         properties_by_tier=dict(Counter(it["tier"] for it in items.values()).most_common()),
                         property_search={"budget": int(property_budget), "target": int(target), "cursor": len(pool),
                                          "admitted": len(admitted), "remaining": len(admitted) - len(pool),
                                          "complete": len(pool) >= len(admitted),
                                          "operation": None if plan is None else plan["mode"]},
                         candidates=props[:top], candidates_total=len(props))
            # groups of k >= 3 components: how many the persistent group registry left unexamined here
            sel = in_disc & (label == lab)
            left = Counter()
            for suffix, v in group_left:
                left[suffix] += float(np.nansum(v[sel]))
            entry["groups_left_by_registry"] = dict(left)
            # relations of the label's evaluated properties (support columns are read on demand)
            entry["relations"] = _rare_relations(lab, pool, columns, design, disc, held, in_disc, ledger=ledger,
                                                 budget=budget, chain_budget=chain_budget, advance=advance,
                                                 shares=shares, min_units=min_units, phase=phase,
                                                 statistical=statistical, request=request)
            rel = entry["relations"]
            entry["history"] = _rare_history(ledger, props, rel.get("candidates") or [], {
                "targets": {"properties": int(target), "lazy": rel["lazy_search"]["target"],
                            "chains": rel["chain_search"]["target"]},
                "tested": hashlib.sha256("\n".join(sorted(items)).encode()).hexdigest()})
        finally:
            if ledger is not None:
                ledger.close()
        out["labels"][lab] = entry
        for name in [n for n in list(dict.keys(columns))]:
            dict.__delitem__(columns, name)              # bounded memory: one label's columns at a time
            columns.states.pop(name, None)
    out["summary"] = {
        "labels_scanned": sum(1 for e in out["labels"].values() if e.get("status") == "SCANNED"),
        "labels_descriptive_only": sorted(k for k, e in out["labels"].items()
                                          if e.get("status") == "SCANNED_DESCRIPTIVE_ONLY"),
        "labels_no_compared_units": sorted(k for k, e in out["labels"].items() if e.get("status") == "NO_COMPARED_UNITS"),
        "property_candidates": sum(e.get("candidates_total", 0) for e in out["labels"].values()),
        "relation_candidates": sum(len((e.get("relations") or {}).get("candidates", [])) for e in out["labels"].values()),
        "confirmed": 0, "confirmation": "never by the rare path (criteria not relaxed)"}
    return out


#: D10: the validity of an earlier held-out verdict in the current analysis
HISTORICAL_VALIDITY = "NOT_RETESTED_IN_THIS_SELECTION"


def selection_history(earlier: list[dict], evaluated: list[dict], scored: list[dict], search: int) -> dict:
    """Historical status vs current statistical validity (D10, requirement 33).

    ``earlier``: the held-out records of the previous searches (:meth:`RelationLedger.history`); ``evaluated``:
    the held-out entries of this search (each gets ``history`` -- its earlier verdicts -- and
    ``current_validity``); ``scored``: the discovery results of this search. Every relation selected by an
    earlier search and not by this one is listed with its earlier verdicts (``historical_status``) and the
    current validity :data:`HISTORICAL_VALIDITY`: an earlier confirmation is evidence that was obtained, never
    deleted, but its BH decision belongs to that search's selection and is not a confirmation of this one."""
    by_name = defaultdict(list)
    for record in earlier:
        by_name[record["name"]].append(record)
    keep = ("search", "search_id", "revision", "status", "verdict", "evidence", "confirmation_p", "confirmation_bh",
            "top", "selected", "independence", "code_current", "legacy", "saved")
    for entry in evaluated:
        past = [{k: r.get(k) for k in keep} for r in by_name.get(entry["name"], [])]
        entry["history"] = past
        entry["current_validity"] = {"status": "TESTED_IN_THIS_SELECTION",
                                     "statistical": (entry.get("verdict") or {}).get("statistical"), "search": search}
    current = {e["name"] for e in evaluated}
    status_now = {s["name"]: s["status"] for s in scored}
    previous = []
    for name, records in sorted(by_name.items()):
        if name in current:
            continue
        last = records[-1]
        previous.append({"name": name, "family": last.get("family"), "path": last.get("path"),
                         "historical_status": [{k: r.get(k) for k in keep} for r in records],
                         "last_status": last.get("status"), "last_verdict": last.get("verdict"),
                         "ever_confirmed": any(r.get("status") in CONFIRMED_STATUSES for r in records),
                         "discovery_status_now": status_now.get(name, "NOT_EVALUATED_IN_THIS_SEARCH"),
                         "current_validity": HISTORICAL_VALIDITY})
    searches = sorted({(r["code_current"], r.get("search_id") or r["search"]) for r in earlier})
    return {"search": search, "earlier_searches": len(searches),
            "earlier_searches_other_code": sum(1 for same, _ in searches if not same),
            "selected_now_with_history": sum(1 for e in evaluated if e["history"]),
            "previously_selected_not_current": previous,
            "previously_confirmed_not_current": sum(1 for p in previous if p["ever_confirmed"]),
            "rule": "earlier evidence is kept (append-only history); a relation's historical status is reported apart "
                    "from its current statistical validity -- a held-out decision is valid for the selection (BH family) "
                    "it was made in; relations not selected now are not re-tested and keep "
                    f"current_validity = {HISTORICAL_VALIDITY}"}


def cancellation(columns: dict, design: Design, names: list[str], *, unit_mode: str, top: int, bootstrap: int,
                 test_bootstrap: int, min_units: int, workers: int, seed: int = 0, discovery: set | None = None,
                 held_out: set | None = None, budget: int = 6000, exploration: float = 0.1,
                 label_share: dict | None = None, independence: str = "INDEPENDENT", progress: Callable | None = None,
                 family_floor: float = 0.3, sensitive: set | None = None, phase: dict | None = None,
                 lambda_bootstrap: int = 200,
                 ledger: "RelationLedger | None" = None, schedule_block: int | None = None,
                 chain_budget: int = 2000, advance: int = 0, chain_advance: int | None = None,
                 lazy_budget: int = 4000, lazy_advance: int | None = None, request: str = "") -> dict:
    """Cancellation search (see :mod:`phonolab.cancellation`): typed relations (:mod:`phonolab.grammar`),
    prioritised on discovery units, at most ``budget`` evaluated (a share ``exploration`` drawn at random from
    the lower priorities so no region stays unexplored), event chains searched progressively over a persistent
    frontier (:func:`_chain_search`), the lazy families drawn round-robin (:func:`_lazy_search`), affinely
    equivalent relations removed, the selected ones re-estimated on held-out units. The ledger lists what
    was generated, evaluated and left unevaluated per family. ``chain_advance`` / ``lazy_advance`` default to
    ``advance`` (a continuation continues every search)."""
    chain_advance = advance if chain_advance is None else chain_advance
    lazy_advance = advance if lazy_advance is None else lazy_advance
    # DSR-31 (L12): budgets and advances are counts >= 0, the shares fractions in [0, 1], an explicit schedule block
    # a count >= 1 -- refused before any computation and before any ledger write
    for name, value in (("budget", budget), ("chain_budget", chain_budget), ("lazy_budget", lazy_budget),
                        ("advance", advance), ("chain_advance", chain_advance), ("lazy_advance", lazy_advance)):
        check_count(name, value)
    check_fraction("exploration", exploration)
    check_fraction("family_floor", family_floor)
    if schedule_block is not None:
        check_count("schedule_block", schedule_block, minimum=1)
    if discovery is None or held_out is None:
        discovery, held_out, _ = split_design(design)
    # L01 / DSR-23 + L05 / DSR-32: no unit and no physical identity component on both sides (refused before any
    # computation, the split given from outside included)
    try:
        split_guard = check_disjoint(design, discovery, held_out, where="stage_d.cancellation")
    except SplitIdentityError as error:
        raise StageDError(f"physical identity split: {error}") from error
    # DSR-32: the split record every reused discovery score must carry (ledger items of another split or of unknown
    # origin are recomputed on this discovery set, never confirmed as they were)
    expected = split_provenance(design, discovery)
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
    # DSR-31 (L12): the block defaults to the budget; a zero budget (no relation evaluated in this request) cuts
    # the schedule in blocks of the default relation budget -- the order of a later positive request does not
    # depend on a zero request, and the schedule always terminates
    if schedule_block is not None:
        block, block_source = int(schedule_block), "schedule_block"
    elif budget >= 1:
        block, block_source = int(budget), "budget"
    else:
        block, block_source = ANALYSIS_DEFAULTS["relation_budget"], "default_relation_budget (budget 0)"
    order, floor = relation_schedule(relations, block=block, family_floor=family_floor, exploration=exploration,
                                     seed=seed)
    kwargs = {"discovery": discovery, "mode": unit_mode, "min_units": min_units}
    done = ledger.evaluated() if ledger is not None else {}
    # DSR-32: a ledger score of another split / of unknown origin is not "evaluated" for this search (neither reused
    # nor used to steer the chain frontier); requested again, it is recomputed on this discovery set
    stale = {name: problem for name, item in done.items() for problem in [provenance_problem(item, expected)]
             if problem is not None}
    for name in stale:
        done.pop(name)
    recomputed = Counter()
    resumed = 0
    # persistent cursor: every relation of this search already in the ledger, then the next ones of the
    # schedule until the target (never below the cursor of the previous searches) is reached; nothing is
    # evaluated twice and nothing reached before is dropped
    schedule_digest = hashlib.sha256("\n".join(r["name"] for r in order).encode()).hexdigest()[:16]
    previous = None
    if ledger is not None:
        previous = {"cursor": ledger.state("cursor", 0), "pending": ledger.state("pending"),
                    "pending_target": ledger.state("pending_target"),
                    "searches": ledger.state("searches", 0), "schedule_digest": ledger.state("schedule_digest")}
        # D11: the operation (resume of an interrupted request = the same target) is planned and stored first
        plan = ledger.plan(budget, advance, request=request)
        target = plan["target"]
        ledger.begin(plan)
    else:
        plan = None
        target = budget + max(int(advance), 0)
    known = {r["name"] for r in order if r["name"] in done}
    chosen, fresh = [], 0
    for r in order:
        if r["name"] in known:
            chosen.append(r)
        elif len(known) + fresh < target:
            chosen.append(r)
            fresh += 1
    chosen_names = {r["name"] for r in chosen}

    def evaluate_all(batch: list[dict]) -> list[dict]:
        """Discovery scores of ``batch``: from the ledger when already evaluated, else computed in chunks
        that are committed to the ledger as they finish (resume from inside the search)."""
        nonlocal resumed
        out, todo = {}, []
        for r in batch:
            if r["name"] in done:
                out[r["name"]] = done[r["name"]]
                resumed += 1
            else:
                todo.append(relation_definition(r) if r["name"] in stale else r)
        step = max(32 * max(workers, 1), 256)
        for k in range(0, len(todo), step):
            part = [item for _, item in _parallel(_discover_chunk, _chunks(todo[k:k + step], 32), columns, design, kwargs, workers)]
            if ledger is not None:
                ledger.add(part)
            for item in part:
                if item["name"] in stale:
                    recomputed[stale.pop(item["name"])] += 1
                done[item["name"]] = item
                out[item["name"]] = item
        return [out[r["name"]] for r in batch]

    scored = evaluate_all(chosen)
    explore = [r for r in chosen if r.get("explored")]
    rest = [r for r in order if r["name"] not in chosen_names]
    if progress:
        progress("cancellation_round1", {"relations": len(chosen), "resumed": resumed})
    # D8: event chains over a persistent frontier (no top-k, no fixed abandoning budget) and the lazy
    # families of every remaining measurable property; both continue from their ledger cursors
    seen_names = {s["name"] for s in scored}
    step = max(32 * max(workers, 1), 256)
    space = ChainSpace([n for n in columns if not n.startswith("aggregated:")])
    chain_report = _chain_search(space, label_share, evaluate_all, done, ledger=ledger, budget=chain_budget,
                                 advance=chain_advance, min_units=min_units, step=step, request=request)
    if progress:
        progress("cancellation_chains", {"evaluated": chain_report["evaluated_this_search"],
                                         "frontier_open": chain_report["frontier_open"]})
    families_lazy = lazy_families(names)
    lazy_report = _lazy_search(families_lazy, label_share, evaluate_all, done, seen_names, ledger=ledger,
                               budget=lazy_budget, advance=lazy_advance, step=step, request=request)
    if progress:
        progress("cancellation_lazy", {"evaluated": lazy_report["evaluated_this_search"]})
    # every chain and lazy relation evaluated so far (this search and the previous ones of the ledger)
    reached = sorted((item for name, item in done.items() if name not in seen_names
                      and (item["op"] == "chain" or item["family"] in families_lazy)), key=lambda item: item["name"])
    scored += reached
    seen_names.update(item["name"] for item in reached)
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
    # D10: every phase sensitivity enters the selection (the relation takes the class of its worst phase
    # input; :func:`phonolab.cancellation.select` serves lower classes first), and a relation that cancels the
    # recording sensitivity of its inputs (difference of the same property of two members, verified by the
    # audit) is kept for the research of compensating relations instead of being set aside
    phase = phase or {}
    compensated = 0
    for item in scored:
        profiles = [(n, phase[n.rsplit(":", 1)[-1]]) for n in item["inputs"] if n.rsplit(":", 1)[-1] in phase]
        if profiles:
            item["phase_classes"] = sorted({p["class"] for _, p in profiles})
            item["phase_rank"] = max(phase_rank(n, phase) for n, _ in profiles)
        if not (item["status"] == "CANDIDATE" or item.get("path") == "NATIVE_STABILITY"):
            continue
        bad = [n for n in item["inputs"] if sensitive and n.rsplit(":", 1)[-1] in sensitive]
        if not bad:
            continue
        cancels = compensation(item, phase)
        if cancels is not None:
            item["phase_compensated"] = cancels
            item["phase_rank"] = cancels["rank"]
            item["phase_classes"] = [f"COMPENSATED:{cancels['class']}"]
            compensated += 1
            continue
        item["status_before_sensitivity"] = item["status"]
        item["status"], item["path"] = "RECORDING_SENSITIVE", None
        item["reason"] = f"phase inputs sensitive to gain / polarity / time origin: {bad}"
    held_fraction = len(held_out) / max(len(discovery), 1)
    selected = select(scored, top, held_fraction=held_fraction, min_units=min_units)
    confirmed = confirm(columns, design, selected, held_out=held_out, mode=unit_mode, bootstrap=bootstrap,
                        test_bootstrap=test_bootstrap, min_units=min_units, rng=np.random.default_rng(seed),
                        independence=independence, discovery=discovery)
    in_held = np.isin(design.unit, list(held_out))
    for entry in confirmed["evaluated"]:
        # counterexamples: held-out units with the most extreme unit effect left in the relation
        values, present = evaluate_fitted(entry, columns, design.duration)      # D11: every coefficient + SE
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
    # D10 (requirement 33): history of every selection and held-out verdict. A later search with another
    # selection (another top, budget or schedule) never removes the earlier evidence; the historical status of a
    # relation is reported apart from its current statistical validity (a BH decision holds for the selection
    # it was made in)
    stamp = time.time()
    held_records = [{"name": e["name"], "status": e.get("status"), "verdict": e.get("verdict"),
                     "evidence": e.get("evidence"),
                     "confirmation_p": None if e.get("confirmation_p") is None else float(e["confirmation_p"]),
                     "confirmation_bh": None if e.get("confirmation_bh") is None else bool(e["confirmation_bh"]), "path": e.get("path"), "family": e.get("family"),
                     "top": top, "selected": len(selected), "independence": independence,
                     "schedule_digest": schedule_digest, "saved": stamp} for e in confirmed["evaluated"]]
    discovery_records = [{"name": s["name"], "status": s["status"], "path": s.get("path"), "family": s.get("family"),
                          "saved": stamp} for s in scored]
    # D11 (PAS 9): the identity of this statistical selection -- the schedule, the three targets, top, the
    # independence statement and the selected names; the same selection recorded again adds nothing
    targets_now = {"relations": target, "chains": chain_report["target"], "lazy": lazy_report["target"]}
    held_identity = {"schedule_digest": schedule_digest, "targets": targets_now, "top": top,
                     "independence": independence,
                     "selected": hashlib.sha256("\n".join(sorted(s["name"] for s in selected)).encode()).hexdigest()}
    discovery_identity = {"schedule_digest": schedule_digest, "targets": targets_now,
                          "evaluated": hashlib.sha256("\n".join(sorted(s["name"] for s in scored)).encode()).hexdigest()}
    if ledger is not None:
        sid = ledger.search_id("held_out", held_identity)
        earlier = ledger.history("held_out", exclude=sid)
        recorded = ledger.record_history("held_out", held_records, held_identity)
        ledger.record_history("discovery", discovery_records, discovery_identity)
        search_no = recorded["search"]
    else:
        earlier, recorded, search_no = [], None, 1
    confirmed["history"] = selection_history(earlier, confirmed["evaluated"], scored, search_no)
    confirmed["history"]["search_identity"] = {"identity": held_identity, "recorded": recorded,
                                               "scope": None if ledger is None else ledger.scope,
                                               "revision": None if ledger is None else ledger.revision}
    evaluated = Counter(item["family"] for item in scored)
    # generated on demand (D8): the lazy families up to their stream positions, the chains reached so far
    for family in families_lazy:
        generated[family] = lazy_report["families"][family]["stream_position"]
    generated["event succession"] = evaluated.get("event succession", 0)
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
        "relations_generated_eagerly": len(relations),
        "note_generated": "relations_generated counts the eager grammar; chains and lazy families are generated "
                          "on demand (chain_search, lazy_search: cursors, open frontier and families)",
        "discovery_units": len(discovery), "budget": budget, "exploration_share": exploration,
        "explored_at_random": len(explore),
        "chains_evaluated": sum(1 for item in scored if item["op"] == "chain"),
        "lazy_relations_evaluated": sum(1 for item in scored if item["family"] in families_lazy),
        "chain_search": chain_report, "lazy_search": lazy_report,
        "cursor": len(chosen), "schedule_block": block, "schedule_block_source": block_source,
        "resumed_from_ledger": resumed,
        # DSR-32: the split guard and the ledger scores recomputed because of their split provenance
        "split_guard": split_guard,
        "score_provenance": {"split": expected, "ledger_recomputed": dict(recomputed),
                             "ledger_stale_not_reached": len(stale)},
        "ledger_evaluated_total": None if ledger is None else ledger.count(),
        "by_status_discovery": dict(Counter(item["status"] for item in scored).most_common()),
        # D9: acoustically reliable and exploratory (uncertainty unknown) relations, never pooled
        "by_status_discovery_by_acoustic_class": {
            cls: dict(Counter(item["status"] for item in scored if item.get("acoustic_class") == cls).most_common())
            for cls in ("ACOUSTICALLY_RELIABLE", "EXPLORATORY_UNCERTAINTY_UNKNOWN", "UNMEASURABLE", "INSUFFICIENT")},
        "by_family_discovery": {k: dict(v) for k, v in sorted(by_family.items())},
        "rows_refused_by_reason": dict(reasons), "extremes_by_kind": dict(extremes),
        "phase_compensated_relations": compensated,
        "by_phase_class_discovery": dict(Counter(c for item in scored for c in item.get("phase_classes", ())).most_common())})
    not_evaluated = defaultdict(list)
    next_position = {}
    for position, r in enumerate(order):
        if r["name"] not in chosen_names:
            not_evaluated[r["family"]].append(r["priority"])
            next_position.setdefault(r["family"], position)
    reached = len(chosen)
    if ledger is not None:
        ledger.finish(plan, reached)
        ledger.set_state(searches=int(previous["searches"] or 0) + 1, schedule_digest=schedule_digest)
    continuations = {f: int(math.ceil((p - reached + 1) / block)) for f, p in next_position.items()}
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
                           "grammar_inventory": grammar_inventory(names, relations),
                           "resume": {"cursor": reached, "target": target, "remaining": len(rest), "schedule_block": block,
                                      "advance": int(advance), "previous": previous,
                                      "operation": None if plan is None else plan["mode"],
                                      "request": None if plan is None else plan["request"],
                                      "schedule_digest": schedule_digest,
                                      "schedule_unchanged": None if previous is None or previous["schedule_digest"] is None
                                      else previous["schedule_digest"] == schedule_digest,
                                      "continuations_to_finish": int(math.ceil(len(rest) / block)) if rest else 0,
                                      "next_position_by_family": next_position,
                                      "continuations_to_reach_family": continuations,
                                      "families_completely_evaluated": sorted(set(generated) - set(next_position)),
                                      "rule": "persistent cursor: a later search never goes below the position already "
                                              "reached (nor below an interrupted search's target); the same request "
                                              "(budget, advance, --search-request) resumes an interrupted search at the "
                                              "same target and re-runs a completed one without new work; --continue-search N "
                                              "evaluates the next N relations of the same deterministic schedule; "
                                              "relations already in the ledger are never evaluated again; every family "
                                              "has a finite position (no permanent abandonment)"},
                           "note": "not evaluated = after the budget's cursor in the schedule (below the priority line "
                                   "and not drawn by the exploration of the evaluated blocks); deprioritised is not "
                                   "proven useless"}
    confirmed["discovery"] = scored
    return confirmed


# ------------------------------------------------------------------------------------------------- analysis

def _digest_json(h, value) -> None:
    h.update(json.dumps(value, sort_keys=True, default=str).encode())


def _digest_value(h, value) -> None:
    """Canonical, process-independent digest of a phase input or result (D10): dict keys and sets sorted, arrays by
    dtype, shape and bytes, floats by their exact representation (``repr``); no hash randomisation, no
    truncated array printing."""
    if isinstance(value, dict):
        h.update(b"{")
        for key in sorted(value, key=repr):
            _digest_value(h, key)
            _digest_value(h, value[key])
        h.update(b"}")
    elif isinstance(value, (list, tuple)):
        h.update(b"[" if isinstance(value, list) else b"(")
        for item in value:
            _digest_value(h, item)
        h.update(b"]")
    elif isinstance(value, (set, frozenset)):
        h.update(b"<")
        for item in sorted(value, key=repr):
            _digest_value(h, item)
        h.update(b">")
    elif isinstance(value, np.ndarray):
        h.update(f"A{value.dtype.str}{value.shape}".encode())
        h.update(np.ascontiguousarray(value).tobytes() if value.dtype != object else repr(value.tolist()).encode())
    elif isinstance(value, (np.generic, float, int, bool, str, bytes)) or value is None:
        h.update(f"{type(value).__name__}:{value!r};".encode())
    else:
        h.update(f"{type(value).__name__}:".encode())
        _digest_value(h, getattr(value, "__dict__", repr(value)))


def value_digest(value) -> str:
    h = hashlib.sha256()
    _digest_value(h, value)
    return h.hexdigest()


def eventset_digest(eventset: "EventSet") -> str:
    """Identity of an event set for the analysis checkpoint key: feature names, every stored entry (values and
    states), every metadata field of every segment (label, speaker / recording identity and kinds, duration,
    position, phonetic context, conditions, acoustic event keys), the peak clusters and the revision of the
    features derived from the stored events. Anything that changes a statistic changes the digest."""
    h = hashlib.sha256()
    _digest_json(h, eventset.names)
    for array in (eventset.rows, eventset.cols, eventset.values, eventset.states):
        h.update(np.ascontiguousarray(array).tobytes())
    _digest_json(h, eventset.meta)
    for key in sorted(eventset.clusters, key=str):
        _digest_json(h, [str(key), [{k: (np.asarray(v).tolist() if isinstance(v, np.ndarray) else v) for k, v in item.items()}
                                    for item in eventset.clusters[key]]])
    _digest_json(h, {k: v for k, v in (eventset.stats or {}).items()
                     if k in ("features_revision", "events_revision", "measurement_revision", "config_key", "producer",
                              "group_budget", "modes")})
    # DSR-26: the population the analysis is accountable for (excluded segments with their reason, duplicates);
    # an event set without the registry keeps its former digest
    population = (eventset.stats or {}).get("population")
    if isinstance(population, dict):
        _digest_json(h, {"population": _population_identity(population, outside=False)})
    for key in sorted(getattr(eventset, "subintervals", {}) or {}, key=str):
        tables = eventset.subintervals[key]
        _digest_json(h, [str(key), sorted(int(r) for r in tables)])
        for r in sorted(tables):
            h.update(np.ascontiguousarray(np.asarray(tables[r], dtype=float)).tobytes())
    return h.hexdigest()


#: DSR-06 (L15): every field of the measurement configuration (``MeasureConfig``) must be equal for a stage C
#: table to be combined with the event set: the window, the hop and the resolutions set the time-frequency
#: sampling, the thresholds and the fit settings set the meaning of every descriptor
def context_compatibility(eventset: "EventSet", table: "ContextTable") -> dict:
    """Is the stage C table measured with the event set's configuration (DSR-06)? ``COMPATIBLE`` when every
    ``MeasureConfig`` field is equal (both normalized through :class:`MeasureConfig`), ``CONFIG_INCOMPATIBLE`` with
    every differing field and its two values, ``CONFIG_UNKNOWN`` when a side does not store its configuration (an
    event set built in memory, a table written before D5): compatibility is then not demonstrated, and the
    descriptors are not combined. Same source, segment and nominal resolution are not enough: another window or
    hop is another measurement of the same interval."""
    events_config = (eventset.stats or {}).get("config")
    table_config = (getattr(table, "provenance", None) or {}).get("config")
    out = {"compared": "every MeasureConfig field (window, hop_s, resolutions_s, alignment, precision, thresholds, "
                       "fit settings)", "differences": {}}
    missing = [side for side, value in (("event set", events_config), ("stage C table", table_config)) if not value]
    if missing:
        return {**out, "status": "CONFIG_UNKNOWN",
                "reason": f"no measurement configuration stored by the {' and the '.join(missing)}: compatibility "
                          "with the event set is not demonstrated"}
    events, measured = MeasureConfig.from_dict(events_config), MeasureConfig.from_dict(table_config)
    left, right = events.to_dict(), measured.to_dict()
    differences = {k: {"events": left.get(k), "stage_c": right.get(k)} for k in sorted(set(left) | set(right))
                   if left.get(k) != right.get(k)}
    out.update(differences=differences, events_config_key=events.key(), stage_c_config_key=measured.key())
    if differences:
        return {**out, "status": "CONFIG_INCOMPATIBLE",
                "reason": "the stage C table was measured with another " + ", ".join(differences)
                          + ": its descriptors describe another measurement of the same intervals"}
    return {**out, "status": "COMPATIBLE", "reason": "same measurement configuration"}


def context_acceptance(status: str, mode: str) -> dict:
    """DSR-09 (L15): the one acceptance rule of cached results, for the event set and for the stage C table.
    VERIFIED is accepted; COMPATIBLE_ASSUMED only with ``require_or_assumed`` (CLI ``--accept-assumed-cache``), and
    it keeps its label; any other status (a demonstrated incompatibility: changed producer, revision, key, source,
    segment...) is refused whatever the option. ``report`` (unit tests: event sets built in memory are not refused)
    applies the ``require`` rule to the stage C table."""
    accepted = ("VERIFIED", "COMPATIBLE_ASSUMED") if mode == "require_or_assumed" else ("VERIFIED",)
    return {"accepted": status in accepted, "status": status, "rule": mode if mode != "report" else "require",
            "accept_assumed_cache": mode == "require_or_assumed",
            "label": status if status in accepted else None}


def context_digest(table: "ContextTable | None") -> str | None:
    """Identity of the aggregated (stage C) table: names, values, states, the metadata of every segment and the
    provenance of the table (revisions, configuration, source PCM identities)."""
    if table is None:
        return None
    h = hashlib.sha256()
    _digest_json(h, list(table.names))
    for array in (table.values, table.states):
        h.update(np.ascontiguousarray(array).tobytes())
    _digest_json(h, table.meta)
    _digest_json(h, getattr(table, "provenance", None) or {})
    return h.hexdigest()


#: modules whose code determines each checkpointed phase (their sources, the sources of every module they import
#: transitively and this module are fingerprinted: :func:`code_fingerprint`)
PHASE_MODULES = {
    "coverage_rates": ("coverage",), "population_coverage": ("coverage",),
    "phase_sensitivity": ("phase_audit", "events", "trajectory", "measurement", "tracking", "surfaces"),
    "point": ("decompose", "inference"), "deep": ("decompose", "inference"), "held": ("decompose", "inference"),
    "aggregated": ("decompose", "inference"), "aggregated_held": ("decompose", "inference"),
    "cancellation": ("cancellation", "grammar", "decompose", "inference", "events", "phase_audit"),
    "contrasts": ("contrasts", "decompose", "inference"),
    "harmonics": ("harmonics", "decompose"),
    "rare": ("rare", "grammar", "cancellation", "events", "phase_audit"),
    "perturbation_sensitivity": ("uncertainty", "grammar", "events", "trajectory", "measurement", "tracking",
                                 "surfaces", "phase_audit"),
    "resolution_study": ("resolution_study", "events", "trajectory", "measurement", "tracking"),
}


def code_fingerprint(modules: Sequence[str]) -> str:
    """SHA-256 of the source code of ``modules`` (``phonolab.<name>``), of every module they import
    transitively (:func:`module_closure`) and of this module: a result computed by another revision of the
    algorithm -- or of anything it calls -- is never reused."""
    root = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for name in sorted(set(module_closure(modules)) | {"stage_d"}):
        h.update(name.encode())
        h.update((root / f"{name}.py").read_bytes())
    return h.hexdigest()


class Checkpoint:
    """Phase results of one analysis (requirement 16 / 33), kept apart from the measurement cache.

    * key = SHA-256 of the *material*: the revision, the event set digest (values, labels, every metadata
      field, clusters, feature revision), the aggregated table digest and every parameter of the analysis;
    * each phase file also carries the fingerprint of the code of the modules that compute it
      (:data:`PHASE_MODULES`): changing an algorithm invalidates exactly the phases that depend on it;
    * a manifest (JSON) records the material and the phases; it is verified on every load -- a directory
      whose manifest does not match is INCOMPATIBLE and refused (never silently reused);
    * the directory must not be (or contain) a measurement cache (``events.sqlite``);
    * D10: each phase file also carries the digest of its *inputs* -- the values it reads from other phases
      (selected properties, phase-audit sensitivities and classes, shares, names), the parameters that change it
      (``synthetic_audits``, ``held_out_independence``, budgets as cursor targets) and the result digests of the
      phases it depends on (transitively: a dependent phase carries the digest of an upstream result, whose own
      file carries the digests of its inputs). A phase is reused only when all of them are identical.

    ``directory=None`` disables it. Files are written atomically (temporary name, then rename)."""

    def __init__(self, directory, material: dict):
        self.directory = None if directory is None else Path(directory)
        self.material = json.loads(json.dumps(material, sort_keys=True, default=str))
        self.key = hashlib.sha256(json.dumps(self.material, sort_keys=True).encode()).hexdigest()[:20]
        self._code: dict = {}
        if self.directory is not None:
            if self.directory.suffix == ".sqlite" or (self.directory / "events.sqlite").exists():
                raise StageDError(f"{self.directory} holds a measurement cache: the analysis checkpoint must be kept "
                                  "apart from the measurement cache")
            self.directory.mkdir(parents=True, exist_ok=True)
            manifest = self._manifest_path()
            if manifest.exists():
                stored = json.loads(manifest.read_text(encoding="utf-8"))
                if stored.get("material") != self.material:
                    raise StageDError(f"INCOMPATIBLE checkpoint {manifest}: its material differs from this analysis")
            else:
                self._write_manifest({"material": self.material, "phases": {}})

    def _manifest_path(self) -> Path:
        return self.directory / f"{self.key}-manifest.json"

    def _write_manifest(self, manifest: dict) -> None:
        tmp = self._manifest_path().with_suffix(".tmp")
        tmp.write_text(json.dumps(manifest, sort_keys=True, indent=1), encoding="utf-8")
        os.replace(tmp, self._manifest_path())

    def code(self, name: str) -> str:
        base = name.split("-", 1)[0]
        if base not in self._code:
            self._code[base] = code_fingerprint(PHASE_MODULES.get(base, ()))
        return self._code[base]

    def _path(self, name: str, inputs: str = "") -> Path:
        suffix = f"-{inputs[:16]}" if inputs else ""
        return self.directory / f"{self.key}-{name}-{self.code(name)[:12]}{suffix}.pkl"

    def load(self, name: str, inputs: str = ""):
        import pickle

        if self.directory is None or not self._path(name, inputs).exists():
            return None
        with open(self._path(name, inputs), "rb") as handle:
            stored = pickle.load(handle)
        if (not isinstance(stored, dict) or stored.get("code") != self.code(name) or stored.get("key") != self.key
                or stored.get("inputs", "") != inputs):
            raise StageDError(f"INCOMPATIBLE checkpoint phase {self._path(name, inputs)}")
        return stored["value"]

    def save(self, name: str, value, inputs: str = "", depends: Sequence[str] = (), digest: str | None = None) -> None:
        import pickle

        if self.directory is None:
            return
        path = self._path(name, inputs)
        tmp = path.with_suffix(".tmp")
        with open(tmp, "wb") as handle:
            pickle.dump({"key": self.key, "code": self.code(name), "inputs": inputs, "depends": list(depends),
                         "digest": digest, "value": value}, handle, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, path)
        manifest = json.loads(self._manifest_path().read_text(encoding="utf-8"))
        # D10: earlier inputs of the same phase stay listed (history); the current one is ``current``
        entry = manifest["phases"].get(name) or {}
        history = list(entry.get("history") or ([] if not entry.get("file") else [{"file": entry["file"]}]))
        history.append({"file": path.name, "inputs": inputs, "saved": time.time()})
        manifest["phases"][name] = {"code": self.code(name), "file": path.name, "inputs": inputs,
                                    "depends": list(depends), "digest": digest, "saved": time.time(),
                                    "history": history[-50:]}
        self._write_manifest(manifest)

    def ledger(self, name: str = "relations", phase: str = "cancellation", scope: str = "") -> "RelationLedger | None":
        """Persistent ledger of the evaluated relations of this analysis (same data, parameters and code of
        ``phase``); ``scope`` separates several searches in one file (D10: one per label of the rare path)."""
        if self.directory is None:
            return None
        return RelationLedger(self.directory / f"{self.key}-{name}.sqlite",
                              self.code(phase) + (f"|{scope}" if scope else ""), revision=self.code(phase), scope=scope)


class RelationLedger:
    """Evaluated relations of the cancellation search (requirement 33), one SQLite row per relation, committed
    in chunks while the search runs: an interrupted search resumes from inside, and a larger relation budget
    continues with the next relations of the same deterministic schedule without evaluating any again.

    The ledger also keeps a persistent *cursor* (position reached in the schedule by the last completed search)
    and the target of a search in progress: a later search never goes back below them (a smaller budget does
    not drop what was reached), ``advance`` continues the schedule by that many more relations, and every
    relation has a finite position in the schedule -- no family is abandoned, it is reached after a known
    number of continuations (reported per family).

    D11 (PAS 9): every search operation has an explicit *request* -- (budget, advance, request id) -- and a
    persistent state per search (``prefix``): :meth:`plan` (pure) tells apart resuming an interrupted request
    (the same request finds its pending target: the same target, idempotent), re-running a completed request
    (its target again: nothing new is evaluated), continuing a completed search (``advance`` beyond the
    cursor) and a new budget; :meth:`begin` / :meth:`finish` store the pending operation and the completed one
    with the cursor. The history (:meth:`record_history`) is separated by scope (label), kind, search identity
    and code revision, truly append-only (a recorded row is never replaced)."""

    def __init__(self, path: str | Path, code: str, *, revision: str | None = None, scope: str = ""):
        import sqlite3

        self.path = Path(path)
        self.code = code
        self.revision = revision if revision is not None else code.split("|", 1)[0]
        self.scope = scope
        self.connection = sqlite3.connect(self.path)
        self.connection.execute("CREATE TABLE IF NOT EXISTS relations (code TEXT, name TEXT, item BLOB, "
                                "PRIMARY KEY (code, name))")
        self.connection.execute("CREATE TABLE IF NOT EXISTS state (code TEXT, key TEXT, value TEXT, "
                                "PRIMARY KEY (code, key))")
        self.connection.execute("CREATE TABLE IF NOT EXISTS frontier (code TEXT, id TEXT, node TEXT, "
                                "PRIMARY KEY (code, id))")
        # D10 (requirement 33): what every search selected and concluded; rows are only added, never deleted
        self.connection.execute("CREATE TABLE IF NOT EXISTS history (code TEXT, search INTEGER, kind TEXT, name TEXT, "
                                "item BLOB, PRIMARY KEY (code, search, kind, name))")
        # D11 (PAS 9): history separated by scope (label), kind, search identity and revision; INSERT OR IGNORE
        self.connection.execute("CREATE TABLE IF NOT EXISTS history_v2 (scope TEXT, kind TEXT, search_id TEXT, "
                                "revision TEXT, search INTEGER, name TEXT, item BLOB, "
                                "PRIMARY KEY (scope, kind, search_id, name))")
        self.connection.execute("CREATE TABLE IF NOT EXISTS searches (scope TEXT, kind TEXT, search_id TEXT, "
                                "revision TEXT, search INTEGER, identity TEXT, saved REAL, "
                                "PRIMARY KEY (scope, kind, search_id))")

    def search_id(self, kind: str, identity: dict) -> str:
        """Identity of one search of ``kind`` (D11): digest of the scope, the code revision and ``identity`` --
        what selects its results (schedule digest, targets, top, the selected names...)."""
        blob = json.dumps({"scope": self.scope, "revision": self.revision, "kind": kind, "identity": identity},
                          sort_keys=True, default=str)
        return hashlib.sha256(blob.encode()).hexdigest()[:24]

    def record_history(self, kind: str, items: list[dict], identity: dict) -> dict:
        """Append the records of one search (``kind``: ``held_out`` -- every selected relation and its held-out
        verdict --, ``discovery``, ``rare_candidates``...) under its identity (:meth:`search_id`). Append-only:
        the same search recorded again (a re-run, a resume) adds nothing and replaces nothing; another search
        gets the next number of its scope and kind. Returns ``search`` (number), ``search_id``, ``new``."""
        sid = self.search_id(kind, identity)
        row = self.connection.execute("SELECT search FROM searches WHERE scope = ? AND kind = ? AND search_id = ?",
                                      (self.scope, kind, sid)).fetchone()
        new = row is None
        if new:
            last = self.connection.execute("SELECT MAX(search) FROM searches WHERE scope = ? AND kind = ?",
                                           (self.scope, kind)).fetchone()[0]
            legacy = [r for r in self._legacy(kind)]
            number = max(int(last or 0), max((r["search"] for r in legacy), default=0)) + 1
        else:
            number = int(row[0])
        with self.connection:
            if new:
                self.connection.execute("INSERT OR IGNORE INTO searches VALUES (?, ?, ?, ?, ?, ?, ?)",
                                        (self.scope, kind, sid, self.revision, number,
                                         json.dumps(identity, sort_keys=True, default=str), time.time()))
            self.connection.executemany(
                "INSERT OR IGNORE INTO history_v2 VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(self.scope, kind, sid, self.revision, number, item["name"],
                  zlib.compress(json.dumps(item, sort_keys=True, default=str).encode())) for item in items])
        return {"search": number, "search_id": sid, "new": new}

    def _legacy(self, kind: str | None) -> list[dict]:
        """Rows of the PAS 8 ``history`` table of *this scope* (its code is ``revision|scope``; read-only)."""
        rows = self.connection.execute("SELECT code, search, kind, name, item FROM history"
                                       + (" WHERE kind = ?" if kind else ""), (kind,) if kind else ()).fetchall()
        out = []
        for code, search, k, name, blob in rows:
            revision, _, scope = code.partition("|")
            if scope != self.scope:
                continue                                 # another label's search: never mixed in
            out.append({**json.loads(zlib.decompress(blob)), "revision": revision,
                        "code_current": revision == self.revision, "search": int(search),
                        "search_id": f"legacy:{revision[:12]}:{search}", "kind": k, "name": name, "legacy": True})
        return out

    def history(self, kind: str | None = None, *, exclude: str | None = None) -> list[dict]:
        """Every recorded search of *this scope* (label) and ``kind``, every code revision (``code_current``:
        produced by the current revision), oldest first; ``exclude``: a search id left out (the current one)."""
        query = "SELECT kind, search_id, revision, search, name, item FROM history_v2 WHERE scope = ?"
        args: tuple = (self.scope,)
        if kind:
            query, args = query + " AND kind = ?", args + (kind,)
        out = [{**json.loads(zlib.decompress(blob)), "revision": revision, "code_current": revision == self.revision,
                "search": int(search), "search_id": sid, "kind": k, "name": name}
               for k, sid, revision, search, name, blob in self.connection.execute(query, args).fetchall()
               if sid != exclude]
        out += self._legacy(kind)
        return sorted(out, key=lambda item: (item["search"], float(item.get("saved") or 0.0), item["name"]))

    def state(self, key: str, default=None):
        row = self.connection.execute("SELECT value FROM state WHERE code = ? AND key = ?", (self.code, key)).fetchone()
        return default if row is None else json.loads(row[0])

    def set_state(self, **values) -> None:
        with self.connection:
            self.connection.executemany("INSERT OR REPLACE INTO state VALUES (?, ?, ?)",
                                        [(self.code, k, json.dumps(v, sort_keys=True)) for k, v in values.items()])

    def plan(self, budget: int, advance: int = 0, prefix: str = "", request: str = "") -> dict:
        """Target of one search operation (pure: nothing is written). ``prefix`` names the search (``""`` the
        relation schedule, ``"chain_"`` the chain frontier, ``"lazy_"`` the lazy families, ``"prop_"`` the rare
        path's properties); the request is ``(budget, advance, request)``:

        * RESUME_INTERRUPTED -- the pending operation has this request: its target, unchanged (idempotent);
        * ALREADY_COMPLETED -- the last completed operation has this request and none is pending: its target
          (a re-run evaluates nothing new);
        * otherwise ``max(budget, cursor) + advance`` (CONTINUE_COMPLETED with ``advance``, NEW_BUDGET above the
          cursor, AT_CURSOR otherwise), never below a pending target (NEW_REQUEST_OVER_INTERRUPTED: the
          interrupted operation is completed first). A target never goes below the cursor."""
        # DSR-31 (L12): a negative budget or advance is refused here, before :meth:`begin` writes a pending state
        check_count(f"{prefix or 'relation_'}budget", budget)
        check_count(f"{prefix or 'relation_'}advance", advance)
        cursor = int(self.state(f"{prefix}cursor", 0) or 0)
        pending = self.state(f"{prefix}pending")
        legacy = int(self.state(f"{prefix}pending_target", 0) or 0)
        if pending is None and legacy:
            pending = {"request": None, "target": legacy, "cursor_at_start": None}   # PAS 8 ledger: request unknown
        last = self.state(f"{prefix}last")
        req = [int(budget), max(int(advance), 0), str(request)]
        out = {"prefix": prefix, "request": req, "cursor": cursor, "pending": pending, "last": last}
        if pending is not None and pending.get("request") == req:
            return {**out, "mode": "RESUME_INTERRUPTED", "target": max(int(pending["target"]), cursor)}
        if pending is None and last is not None and last.get("request") == req:
            return {**out, "mode": "ALREADY_COMPLETED", "target": max(int(last["target"]), cursor)}
        target = max(req[0], cursor) + req[1]
        mode = "CONTINUE_COMPLETED" if req[1] else ("NEW_BUDGET" if req[0] > cursor else "AT_CURSOR")
        if pending is not None:
            target, mode = max(target, int(pending["target"])), "NEW_REQUEST_OVER_INTERRUPTED"
        return {**out, "mode": mode, "target": target}

    def begin(self, plan: dict) -> None:
        """Store the operation as pending (before any evaluation); a resumed one keeps its start cursor."""
        pending = plan.get("pending") or {}
        start = pending.get("cursor_at_start") if plan["mode"] == "RESUME_INTERRUPTED" else plan["cursor"]
        self.set_state(**{f"{plan['prefix']}pending": {"request": plan["request"], "target": plan["target"],
                                                       "cursor_at_start": start, "mode": plan["mode"]},
                          f"{plan['prefix']}pending_target": 0})

    def finish(self, plan: dict, cursor: int) -> None:
        """Completed: the cursor (never moved back), no pending operation, the completed request kept."""
        cursor = max(int(cursor), int(self.state(f"{plan['prefix']}cursor", 0) or 0))
        self.set_state(**{f"{plan['prefix']}cursor": cursor, f"{plan['prefix']}pending": None,
                          f"{plan['prefix']}pending_target": 0,
                          f"{plan['prefix']}last": {"request": plan["request"], "target": plan["target"],
                                                    "cursor": cursor, "mode": plan["mode"]}})

    def target(self, budget: int, advance: int = 0, prefix: str = "", request: str = "") -> int:
        """The target of :meth:`plan`."""
        return int(self.plan(budget, advance, prefix, request)["target"])

    def frontier(self) -> dict:
        """The persisted chain frontier (D8): node id -> node (stem, tokens, priority, serves, cursor)."""
        rows = self.connection.execute("SELECT id, node FROM frontier WHERE code = ?", (self.code,)).fetchall()
        return {node_id: json.loads(node) for node_id, node in rows}

    def save_frontier(self, nodes: list[dict]) -> None:
        if not nodes:
            return
        with self.connection:
            self.connection.executemany("INSERT OR REPLACE INTO frontier VALUES (?, ?, ?)",
                                        [(self.code, n["id"], json.dumps(n, sort_keys=True)) for n in nodes])

    def evaluated(self) -> dict:
        import pickle

        rows = self.connection.execute("SELECT name, item FROM relations WHERE code = ?", (self.code,)).fetchall()
        return {name: pickle.loads(zlib.decompress(blob)) for name, blob in rows}

    def add(self, items: list[dict]) -> None:
        import pickle

        with self.connection:
            self.connection.executemany(
                "INSERT OR REPLACE INTO relations VALUES (?, ?, ?)",
                [(self.code, item["name"], zlib.compress(pickle.dumps(item, protocol=pickle.HIGHEST_PROTOCOL)))
                 for item in items])

    def count(self) -> int:
        return int(self.connection.execute("SELECT COUNT(*) FROM relations WHERE code = ?", (self.code,)).fetchone()[0])

    def close(self) -> None:
        self.connection.close()


ANALYSIS_DEFAULTS = {"bootstrap_budget": 1500, "relation_budget": 6000, "exploration": 0.1, "held_out_features": 200,
                     "chain_budget": 2000, "lazy_budget": 4000, "rare_budget": 1000, "rare_chain_budget": 500,
                     "rare_property_budget": 20000}
#: the held-out units of the D1 run (e0d6401) were seen and the method was changed afterwards
HELD_OUT_INDEPENDENCE = ("COMPROMISED: these held-out units were seen in the D1 analysis (e0d6401) before the method "
                         "was changed; they are not an independent confirmation (a one-time validation on unused "
                         "units / VALIDATION is planned, see docs/ARHITECTURA-INVARIANTI.md)")


def _resolution_windows(eventset: EventSet) -> dict | None:
    """DSR-22 (L13): the exact window ``(samples, sample_rate)`` behind every resolution label of the event set,
    from its recorded configuration and the sample rates of its rows (``None`` without a recorded configuration:
    the consumers then read the duration from the label)."""
    stats = eventset.stats or {}
    rates = {int(item["sample_rate"]) for item in eventset.meta if item.get("sample_rate")}
    if not stats.get("config") or not rates:
        return None
    return resolution_windows(MeasureConfig.from_dict(stats["config"]), rates)


def _columns(eventset: EventSet, names: list[str], rows: np.ndarray) -> dict:
    # D9: the effective analysis window travels with the columns (error correlations between inputs)
    out = Columns(window=(eventset.stats or {}).get("window"))
    for name in names:
        values, states = eventset.column(name)
        out.put(name, values[rows], states[rows])        # D11: PRESENT / ABSENT / UNMEASURABLE / EXCLUDED kept
    return out


def analyze(eventset: EventSet, *, context_table: ContextTable | None = None, unit_mode: str = "source_recording",
            bootstrap: int = 100, test_bootstrap: int = 199, top: int = 40, min_units: int = 12, workers: int = 1,
            seed: int = 0, cancel: bool = True, profiles: bool = True, progress: Callable | None = None,
            bootstrap_budget: int | None = None, relation_budget: int | None = None, exploration: float | None = None,
            relation_advance: int = 0, chain_budget: int | None = None, lazy_budget: int | None = None,
            held_out_features: int | None = None, held_out_independence: str = HELD_OUT_INDEPENDENCE,
            checkpoint: str | Path | None = None, coverage_rule: "CoverageRule | None" = None,
            harmonic_rounds: int = 20, synthetic_audits: bool = True, rare_budget: int | None = None,
            rare_chain_budget: int | None = None, provenance: str = "report", rare_property_budget: int | None = None,
            search_request: str = "") -> dict:
    """Every stage D analysis of the TRAIN event features (see the module docstring).

    Protocol: the units are split into discovery / held-out *first*; every selection (eligibility, budgets,
    priorities, coefficients, relations) uses the discovery units only; held-out results are reported apart
    (with their independence status).

    ``synthetic_audits`` runs the signal-level studies that do not depend on the corpus (phase sensitivity,
    perturbation of the uncertainties, resolution limits); only unit tests of the orchestration turn them
    off, and the report then says SKIPPED (no phase property is then known to be recording-sensitive).

    ``provenance`` (D10, requirement 16): ``"report"`` records :func:`eventset_provenance` in the report and in
    the checkpoint material; ``"require"`` (the CLI) refuses an event set whose provenance is not VERIFIED,
    ``"require_or_assumed"`` (D11, CLI ``--accept-assumed-cache``) also accepts COMPATIBLE_ASSUMED -- cached
    events older than the producer record, reported as such in the report and the checkpoint material (an
    event set built in memory by a unit test has none)."""
    if provenance not in ("report", "require", "require_or_assumed"):
        raise StageDError(f"provenance must be 'report', 'require' or 'require_or_assumed', not {provenance!r}")
    provenance_mode = provenance                     # ``provenance`` is reused below for the stage C table
    events_provenance = eventset_provenance(eventset)
    accepted = ("VERIFIED", "COMPATIBLE_ASSUMED") if provenance == "require_or_assumed" else ("VERIFIED",)
    if provenance != "report" and events_provenance["status"] not in accepted:
        raise StageDError(f"event set provenance {events_provenance['status']}: collect the events again "
                          f"({json.dumps(events_provenance, sort_keys=True, default=str)})")
    # DSR-29: every event row is one observation (a repeated row would count its evidence twice)
    check_observation_identity(eventset.meta, error=StageDError)
    # DSR-28 (L12): one cluster entry per row and mode (no cluster shifted to another segment)
    check_eventset_structure(eventset)
    clock, phases = time.time(), {}
    bootstrap_budget = ANALYSIS_DEFAULTS["bootstrap_budget"] if bootstrap_budget is None else bootstrap_budget
    relation_budget = ANALYSIS_DEFAULTS["relation_budget"] if relation_budget is None else relation_budget
    exploration = ANALYSIS_DEFAULTS["exploration"] if exploration is None else exploration
    held_out_features = ANALYSIS_DEFAULTS["held_out_features"] if held_out_features is None else held_out_features
    chain_budget = ANALYSIS_DEFAULTS["chain_budget"] if chain_budget is None else chain_budget
    lazy_budget = ANALYSIS_DEFAULTS["lazy_budget"] if lazy_budget is None else lazy_budget
    rare_budget = ANALYSIS_DEFAULTS["rare_budget"] if rare_budget is None else rare_budget
    rare_chain_budget = ANALYSIS_DEFAULTS["rare_chain_budget"] if rare_chain_budget is None else rare_chain_budget
    rare_property_budget = (ANALYSIS_DEFAULTS["rare_property_budget"] if rare_property_budget is None
                            else rare_property_budget)
    # DSR-31 (L12): every budget is a count >= 0 and the exploration a fraction in [0, 1], checked here -- before
    # the checkpoint is opened, before any evaluation and before any ledger write. 0 is admissible (no work in
    # that family; a later request with a positive budget continues from the same cursor)
    for name, value in (("bootstrap_budget", bootstrap_budget), ("relation_budget", relation_budget),
                        ("relation_advance", relation_advance), ("chain_budget", chain_budget),
                        ("lazy_budget", lazy_budget), ("held_out_features", held_out_features),
                        ("rare_budget", rare_budget), ("rare_chain_budget", rare_chain_budget),
                        ("rare_property_budget", rare_property_budget)):
        check_count(name, value)
    check_fraction("exploration", exploration)

    def phase(name, start):
        phases[name] = {"seconds": round(time.time() - start, 2), **_usage()}
        if progress:
            progress(name, phases[name])

    # the relation budget is not part of the key: it is the cursor of the relation ledger (a larger budget
    # continues the same search; every other phase is reused). D10: neither are ``top``, ``bootstrap_budget`` and
    # ``held_out_features`` -- they are inputs of the phases they change (the selection of ``cancellation``, the
    # ``deep`` list, the ``held`` choice), so a new top-40 selection keeps the same relation ledger and history.
    # Every other parameter that changes a result is either here or an input digest of its phase
    store = Checkpoint(checkpoint, {"revision": STAGE_D_REVISION, "events": eventset_digest(eventset),
                                    "events_provenance": events_provenance["status"],
                                    "context": context_digest(context_table),
                                    "unit_mode": unit_mode, "bootstrap": bootstrap, "test_bootstrap": test_bootstrap,
                                    "min_units": min_units, "seed": seed,
                                    "exploration": exploration,
                                    "harmonic_rounds": harmonic_rounds,
                                    "coverage_rule": (coverage_rule or CoverageRule()).__dict__})

    results_digest: dict = {}

    def cached(name, compute, inputs=None, depends=()):
        """RESUME: a phase whose code, parameters, inputs (values read from other phases) and upstream results
        (``depends``: phase names, transitively through their own input digests) are unchanged is loaded from the
        checkpoint (D10)."""
        missing = [d for d in depends if d not in results_digest]
        if missing:
            raise StageDError(f"phase {name} depends on {missing}, not computed before it")
        key = value_digest({"inputs": inputs, "upstream": {d: results_digest[d] for d in depends}})
        hit = store.load(name, key)
        if hit is not None:
            phases[f"{name}_resumed"] = {"seconds": 0.0, "inputs": key[:16]}
            results_digest[name.split("-", 1)[0]] = value_digest(hit)
            return hit
        value = compute()
        digest = value_digest(value)
        results_digest[name.split("-", 1)[0]] = digest
        store.save(name, value, key, depends, digest)
        return value

    splits = {item.get("split") for item in eventset.meta}
    _refuse(splits)
    design, keep, evidence = design_for(eventset.meta, unit_mode)
    report = {"revision": STAGE_D_REVISION, "evidence": evidence, "rows": len(eventset.meta),
              "effect_size": EFFECT_SIZE, "min_coverage_per_label": MIN_COVERAGE, "min_units": min_units,
              "bootstrap": bootstrap, "test_bootstrap": test_bootstrap, "bootstrap_budget": bootstrap_budget,
              "relation_budget": relation_budget, "relation_advance": int(relation_advance), "exploration": exploration,
              "chain_budget": chain_budget, "lazy_budget": lazy_budget, "rare_budget": rare_budget,
              "rare_chain_budget": rare_chain_budget, "rare_property_budget": rare_property_budget,
              "search_request": search_request,
              "checkpoint": None if checkpoint is None else str(checkpoint), "checkpoint_key": store.key,
              "features_revision": (eventset.stats or {}).get("features_revision"),
              "events_provenance": events_provenance}
    # DSR-26: the population before alignment (measured + excluded with their reason), per label and unit -- also
    # when no design can be built (e.g. every segment of the population excluded)
    report["population"] = population_summary(eventset, unit_mode)
    # AC-05 (L20): the intervals without a measured energy and why (never a value standing in for one)
    report["energy_unmeasurable"] = energy_unmeasurable_summary(eventset)
    if design is None:
        report["status"] = evidence["status"]
        return report
    rows = np.flatnonzero(keep)
    start = time.time()
    # 1. split first (deterministic, by physical identity component -- DSR-23): nothing below looks at held-out
    # values for any selection; copies of one recording (renamed sources, duplicated intervals) stay on one side
    discovery, held_out, identity = split_design(design)
    in_disc = np.isin(design.unit, list(discovery))
    in_held = ~in_disc
    report["protocol"] = {"discovery_units": len(discovery), "held_out_units": len(held_out),
                          "discovery_rows": int(in_disc.sum()), "held_out_rows": int(in_held.sum()),
                          "split": identity["rule"], "held_out_unit_ids": sorted(held_out),
                          "physical_identity": {k: v for k, v in identity.items() if k != "rule"},
                          "held_out_independence": held_out_independence,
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
        eventset, candidates, rows, design, in_disc, rule=rule, per_feature_labels=eligible),
        inputs={"candidates": candidates, "eligible": eligible, "rule": rule.__dict__})
    report["coverage_rates"]["selection_summary"] = selection_summary(report["coverage_rates"]["selection"])
    report["coverage_rates"]["scope"] = ("after alignment: measured rows of the discovery units; the segments "
                                         "excluded before measurement are in report['population']")
    # DSR-26: per family x label / unit on the whole population, before alignment (excluded segments EXCLUDED)
    # and after it (rate among the measured segments, undetermined when none was measured)
    if report["population"]["status"] == "RECORDED":
        gone = [{"label": e["label"], "unit": e["unit"]} for e in report["population"]["excluded_segments"]]
        every = np.arange(len(eventset.meta))
        report["population"]["coverage"] = cached("population_coverage", lambda: population_coverage(
            eventset, candidates, every, [str(item.get("label", "")) for item in eventset.meta],
            [unit_of(item, unit_mode) or UNIT_UNKNOWN for item in eventset.meta],
            [float(item.get("duration_s") or math.nan) for item in eventset.meta], gone, per_feature_labels=eligible),
            inputs={"candidates": candidates, "eligible": eligible, "excluded": gone, "unit_mode": unit_mode})
    else:
        report["population"]["coverage"] = None
    phase("coverage", start)
    # requirement 30: phase properties that move with polarity / time origin are never rewarded
    start = time.time()
    if synthetic_audits:
        report["phase_sensitivity"] = cached("phase_sensitivity", phase_sensitivity, inputs={"synthetic_audits": True})
        sensitive = recording_sensitive_properties(report["phase_sensitivity"])
    else:
        report["synthetic_audits"] = "SKIPPED"
        sensitive = set()
    report["recording_sensitive_properties"] = sorted(sensitive)
    # D10: the class of every phase property (channel, noise, reverberation, gain, polarity, resolution, loss of
    # measurability) and its order in the selections; skipped audit -> NOT_AUDITED (unknown, never invariant)
    phase_of = phase_profiles(report.get("phase_sensitivity"))
    report["phase_profiles"] = {k: {"class": v["class"], "rank": v["rank"]} for k, v in sorted(phase_of.items())}
    phase("phase_sensitivity", start)
    # requirements 11 / 26: uncertainty status of every family and the calibration of the propagated SE
    # against independent noise realisations (synthetic signals through the whole chain)
    provenance = compatibility = None
    if context_table is not None:
        from .context import verify_provenance

        provenance = verify_provenance(context_table, {str(item.get("segment_id")): item for item in eventset.meta})
        # DSR-09 (L15): the stage C table follows the acceptance rule of the event set (VERIFIED, plus
        # COMPATIBLE_ASSUMED with --accept-assumed-cache); an accepted COMPATIBLE_ASSUMED keeps its label
        provenance["acceptance"] = context_acceptance(provenance["status"], provenance_mode)
        report["aggregated_provenance"] = provenance
        # DSR-06 (L15): the table must be measured with the event set's configuration (window, hop, resolutions...)
        compatibility = context_compatibility(eventset, context_table)
        report["aggregated_compatibility"] = compatibility
    # DSR-06 / DSR-09 (L15): a stage C table that is not accepted or not compatible contributes no name anywhere
    context_usable = (context_table is not None and provenance["acceptance"]["accepted"]
                      and compatibility["status"] == "COMPATIBLE")
    start = time.time()
    report["uncertainty_inventory"] = inventory(
        eventset.names, aggregated_names=[n for n in (context_table.names if context_usable else [])
                                          if not is_evidence(n)])
    if synthetic_audits:
        report["perturbation_sensitivity"] = cached("perturbation_sensitivity", perturbation_sensitivity,
                                                    inputs={"synthetic_audits": True})
    phase("uncertainty", start)
    # requirement 8: analytic limits of every window / hop / type, the whole-chain check on gliding bursts and
    # the coverage of the real components as a function of their clean span
    start = time.time()
    report["resolution_study"] = (cached("resolution_study", lambda: {"analytic": analytic_limits(),
                                                                      "empirical": empirical_coverage()},
                                         inputs={"synthetic_audits": True})
                                  if synthetic_audits else {"analytic": None, "empirical": None})
    report["resolution_study"]["coverage_by_duration"] = coverage_by_duration(
        eventset, rows, in_disc, hop_s=float(eventset.stats.get("hop_s") or 0.001),
        window=entry_window(eventset.stats or {}), windows=_resolution_windows(eventset))
    phase("resolution_study", start)
    # 3. decomposition on discovery: point estimates for every eligible feature
    start = time.time()
    columns = _columns(eventset, eligible, rows)
    point = cached("point", inputs={"eligible": eligible}, compute=lambda: decompose_features(
                   columns, design, eligible, unit_mode=unit_mode, bootstrap=0,
                                                       test_bootstrap=0, min_units=min_units, workers=workers, seed=seed,
                                                       mask=in_disc, within_test=False))
    phase("decompose_events_point", start)
    # 4. bootstrap + within-unit test on discovery for the budget (priority: largest share, discovery only)
    start = time.time()
    estimated = [n for n in eligible if point[n].get("status") == "ESTIMATED"]
    ranked = sorted(estimated, key=lambda n: (-max(_label_share(point[n]), point[n].get("unit_total") or 0.0), n))
    deep = ranked[:bootstrap_budget]
    deep_results = cached("deep", inputs={"deep": deep}, depends=("point",), compute=lambda: decompose_features(
                          columns, design, deep, unit_mode=unit_mode, bootstrap=bootstrap,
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
    # D10: a phase property is chosen after every property of a lower phase-sensitivity class
    label_like = sorted((n for n in rewarded if deep_results[n]["class"] in ("LABEL", "UNIT_AND_LABEL")),
                        key=lambda n: (phase_rank(n, phase_of), -_label_share(deep_results[n]), n))
    unit_like = sorted((n for n in rewarded if deep_results[n]["class"] == "UNIT"),
                       key=lambda n: (phase_rank(n, phase_of), -(deep_results[n].get("unit_total") or 0.0), n))
    chosen = label_like[:max(0, held_out_features - min(len(unit_like), held_out_features // 4))]
    chosen += unit_like[:held_out_features - len(chosen)]
    # D10 (requirement 16): "held" is invalidated when the properties chosen through the phase audit change --
    # the chosen list itself, the recording-sensitive set, the phase class of every chosen property, whether the
    # synthetic audits ran -- and when the discovery results it was chosen from change
    held = cached("held", lambda: decompose_features(columns, design, chosen, unit_mode=unit_mode, bootstrap=bootstrap,
                                                     test_bootstrap=test_bootstrap, min_units=min_units, workers=workers,
                                                     seed=seed + 1, mask=in_held),
                  inputs={"chosen": chosen, "sensitive": sorted(sensitive), "synthetic_audits": synthetic_audits,
                          "phase_classes": {n: (phase_of.get(n.rsplit(":", 1)[-1]) or {}).get("class") for n in deep}},
                  depends=("deep",) + (("phase_sensitivity",) if synthetic_audits else ()))
    agree = Counter(f"{deep_results[n]['class']}->{held[n]['class']}" for n in chosen)
    report["events_held_out"] = {"independence": held_out_independence, "features": held,
                                 "class_transitions": dict(agree.most_common()), "selected_on_discovery": len(chosen)}
    phase("decompose_events_held_out", start)
    # 6. aggregated descriptors (ContextTable, same TRAIN segments): discovery, then held-out of the same names
    agg_columns: dict = {}
    if context_table is not None:
        start = time.time()
        # DSR-29: the join on the segment id must be injective (a repeated id is AMBIGUOUS, never "the last row")
        take, alignment = align_context_rows(context_table, design.segment_id)
        if alignment["status"] == "AMBIGUOUS_SEGMENT_ID":
            report["aggregated"] = {**alignment, "provenance": provenance, "compatibility": compatibility}
        elif not provenance["acceptance"]["accepted"]:
            # D5: values of another stage C revision / configuration / audio are never reused
            report["aggregated"] = {"status": "PROVENANCE_" + provenance["status"]
                                    if not provenance["status"].startswith("PROVENANCE") else provenance["status"],
                                    "provenance": provenance, "compatibility": compatibility}
        elif compatibility["status"] != "COMPATIBLE":
            # DSR-06 (L15): descriptors of another window / hop / setting are another measurement -- never combined
            report["aggregated"] = {"status": compatibility["status"], "reason": compatibility["reason"],
                                    "compatibility": compatibility, "provenance": provenance}
        elif take is None:
            report["aggregated"] = alignment
        else:
            agg_names = [name for name in context_table.names if not is_evidence(name)]
            agg_columns = Columns()                      # D11: stage C states (EXCLUDED included) kept
            for j, name in enumerate(context_table.names):
                if name in set(agg_names):
                    agg_columns.put(name, context_table.values[take, j], context_table.states[take, j])
            agg_results = cached("aggregated", lambda: decompose_features(
                agg_columns, design, agg_names, unit_mode=unit_mode, bootstrap=bootstrap, test_bootstrap=test_bootstrap,
                min_units=min_units, workers=workers, seed=seed, mask=in_disc),
                inputs={"names": agg_names, "provenance": provenance, "compatibility": compatibility})
            # held-out re-estimation of the aggregated descriptors classified LABEL on discovery (NATIVE path)
            agg_native = sorted(n for n in agg_names if agg_results[n].get("class") == "LABEL")
            agg_held = cached("aggregated_held", lambda: decompose_features(
                agg_columns, design, agg_native, unit_mode=unit_mode, bootstrap=bootstrap, test_bootstrap=test_bootstrap,
                min_units=min_units, workers=workers, seed=seed + 1, mask=in_held),
                inputs={"names": agg_native}, depends=("aggregated",))
            report["aggregated"] = {"provenance_status": provenance["status"], "acceptance": provenance["acceptance"],
                                    "compatibility": compatibility["status"],
                                    "summary": family_summary(agg_results), "features": agg_results,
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
                stem = name.rsplit(":", 1)[0]
                se_needed.add(stem + ":cross_count")
                # D8 event chains: the onset (absolute placement of indexed events) and the censoring flags
                se_needed.update((stem + ":ton", stem + ":ton_lim", stem + ":toff_lim"))
        extra = [n for n in sorted(se_needed) if n in position and n not in columns]
        columns.update(_columns(eventset, extra, rows))
        shares = {n: _label_share(point[n]) for n in eligible if point[n].get("status") == "ESTIMATED"}
        # requirement 6: the stage C surface descriptors enter the relation grammar too (their own
        # combinations, the same descriptor across resolutions, component vs global); eligibility as for the
        # event features (PRESENT in >= min_units discovery units); their uncertainty is UNDETERMINED
        cancel_names = list(eligible)
        agg_results_all = ((report.get("aggregated") or {}).get("features") or {})
        for n, (values, present) in agg_columns.items():
            if len(set(design.unit[present & in_disc].tolist())) >= min_units:
                prefixed = f"aggregated:{n}"
                columns.put(prefixed, values, column_states(agg_columns, n))
                cancel_names.append(prefixed)
                if (agg_results_all.get(n) or {}).get("status") == "ESTIMATED":
                    shares[prefixed] = _label_share(agg_results_all[n])
        report["ledger_aggregated_in_grammar"] = len(cancel_names) - len(eligible)
        relation_ledger = store.ledger()
        try:
            # every search continues from its own persistent cursor; the checkpoint key holds all three targets
            # D11: planned (pure), the same values the searches will begin with; an interrupted request resumes
            # at its own target (the same phase name), a completed one is reused
            plans = [(relation_ledger.plan(b, relation_advance, prefix, search_request) if relation_ledger is not None
                      else {"target": b + max(int(relation_advance), 0), "mode": None})
                     for b, prefix in ((relation_budget, ""), (chain_budget, "chain_"), (lazy_budget, "lazy_"))]
            targets = [int(p["target"]) for p in plans]
            report["search_operations"] = {k: p["mode"] for k, p in zip(("relations", "chains", "lazy"), plans)}
            report["cancellation"] = cached("cancellation-t{}-c{}-l{}".format(*targets), lambda: cancellation(
                columns, design, cancel_names, unit_mode=unit_mode, top=top, bootstrap=bootstrap,
                test_bootstrap=test_bootstrap, min_units=min_units, workers=workers, seed=seed, discovery=discovery,
                held_out=held_out, budget=relation_budget, exploration=exploration, label_share=shares,
                independence=held_out_independence, progress=progress, sensitive=sensitive, phase=phase_of,
                ledger=relation_ledger,
                schedule_block=ANALYSIS_DEFAULTS["relation_budget"], advance=relation_advance,
                chain_budget=chain_budget, lazy_budget=lazy_budget, request=search_request),
                inputs={"names": cancel_names, "shares": shares, "sensitive": sorted(sensitive),
                        "phase": {k: v["class"] for k, v in phase_of.items()}, "synthetic_audits": synthetic_audits,
                        "held_out_independence": held_out_independence, "targets": targets, "top": top},
                depends=("point",) + (("aggregated",) if "aggregated" in results_digest else ())
                + (("phase_sensitivity",) if synthetic_audits else ()))
        finally:
            if relation_ledger is not None:
                relation_ledger.close()
        phase("cancellation", start)
    # D10 (requirement 13): exploratory path of the rare phonemes -- every property of a rare label and every
    # property excluded by the global eligibility, tested within units; relations (lazy, eager with fitted
    # coefficients -- D11 --, chains, groups) persistent per label; never confirmed (criteria not relaxed)
    start = time.time()
    rare_scope = sorted(set(design.label[in_disc].tolist()))
    budgets = (rare_budget, rare_chain_budget) if cancel else (0, 0)
    rare_advance = int(relation_advance) if cancel else 0
    targets = []
    for lab in rare_scope:
        probe = store.ledger("rare", phase="rare", scope=lab)
        if probe is None:
            targets.append((budgets[0] + rare_advance, budgets[1] + rare_advance,
                            rare_property_budget + rare_advance))
            continue
        try:
            targets.append((probe.target(budgets[0], rare_advance, "lazy_", search_request),
                            probe.target(budgets[1], rare_advance, "chain_", search_request),
                            probe.target(rare_property_budget, rare_advance, "prop_", search_request)))
        finally:
            probe.close()
    rare_key = hashlib.sha256(json.dumps(targets).encode()).hexdigest()[:12]
    report["rare"] = cached(f"rare-{rare_key}", lambda: _rare_path(
        eventset, rows, design, in_disc, in_held, candidates=candidates, eligible=set(eligible), min_units=min_units,
        ledger_of=lambda lab: store.ledger("rare", phase="rare", scope=lab), budget=budgets[0],
        chain_budget=budgets[1], property_budget=rare_property_budget, advance=rare_advance, phase=phase_of,
        sensitive=sensitive, request=search_request),
        inputs={"candidates": candidates, "eligible": eligible, "sensitive": sorted(sensitive),
                "phase": {k: v["class"] for k, v in phase_of.items()}, "synthetic_audits": synthetic_audits,
                "targets": targets, "budgets": budgets, "property_budget": rare_property_budget},
        depends=(("phase_sensitivity",) if synthetic_audits else ()))
    phase("rare_path", start)
    # requirements 24, 28: contrasts between phonemes (discovery), complementary cover, the three paths
    start = time.time()
    contrast_columns = columns.subset(covered)
    contrast_names = list(covered)
    agg_feats = (report.get("aggregated") or {}).get("features") or {}
    if agg_feats:
        for n, r in agg_feats.items():
            if r.get("class") not in ("LOW_COVERAGE", "INSUFFICIENT") and n in agg_columns:
                contrast_columns.put(f"aggregated:{n}", agg_columns[n][0], column_states(agg_columns, n))
                contrast_names.append(f"aggregated:{n}")
    shares_all = {**{n: deep_results[n] for n in covered}, **{f"aggregated:{n}": r for n, r in agg_feats.items()}}
    report["contrasts"] = cached("contrasts", lambda: analyze_contrasts(contrast_columns, contrast_names, design, in_disc,
                                                                        sensitive=sensitive, shares=shares_all),
                                 inputs={"names": contrast_names, "sensitive": sorted(sensitive),
                                         "synthetic_audits": synthetic_audits},
                                 depends=("deep",) + (("aggregated",) if "aggregated" in results_digest else ()))
    held_all = {**held, **{f"aggregated:{n}": r for n, r in
                           (((report.get("aggregated") or {}).get("held_out") or {}).get("features") or {}).items()}}
    # D10 (requirement 24): the complementary cover re-tested on held-out (exploratory), and the acoustic
    # reliability of every property of the native and complementary paths (discovery and held-out rows)
    cover_held = cached("contrasts_held", lambda: verify_cover(
        contrast_columns, report["contrasts"].get("complementary"), design, in_held,
        labels=report["contrasts"].get("labels")), depends=("contrasts",))
    all_results = {**deep_results, **{f"aggregated:{n}": r for n, r in agg_feats.items()}}
    acoustic_names = sorted({n for n, r in all_results.items() if r.get("class") == "LABEL"}
                            | {s["feature"] for s in ((report["contrasts"].get("complementary") or {}).get("steps") or [])})
    acoustic_columns = _LazyColumns(eventset, rows, base=contrast_columns)
    for n in acoustic_names:
        if n.startswith("aggregated:") and n[len("aggregated:"):] in agg_columns:
            acoustic_columns.put(n, agg_columns[n[len("aggregated:"):]][0],
                                 column_states(agg_columns, n[len("aggregated:"):]))
    report["path_acoustics"] = property_acoustics(acoustic_names, acoustic_columns,
                                                  {"discovery": in_disc, "held_out": in_held})
    report["paths"] = paths(all_results, report.get("cancellation"), report["contrasts"], sensitive=sensitive,
                            held_out=held_all, phase=phase_of, acoustic=report["path_acoustics"],
                            independence=held_out_independence, cover_held_out=cover_held)
    phase("contrasts_and_paths", start)
    # requirement 29: harmonic structure of the components (discovery rows), without an imposed f0
    start = time.time()
    pair_cols = {}
    # every resolution of every mode of the event set (D6: not only internal:res64; D10: every mode, isolated
    # included, the same set as the harmonic analysis)
    for name in eventset.names:
        m = COMPONENT_NAME.match(name)       # DSR-22 (L13): decimal labels (res8.5) included
        if m and re.fullmatch(r"\w+", m["mode"]) and m["prop"] == "lr" and m["sel"].count("~") == 1:
            lr, s_lr = eventset.column(name)
            item = {"lr": np.where((s_lr[rows] == PRESENT) & in_disc, lr[rows], np.nan)}
            for suffix in ("fco", "lr_s", "lr_s_se", "fcof", "fopp", "rsr", "rsr_se"):
                other = name[:-2] + suffix
                if other in position:
                    v, st = eventset.column(other)
                    item[suffix] = np.where((st[rows] == PRESENT) & in_disc, v[rows], np.nan)
            if len(item) > 1:
                pair_cols[name] = item
    report["harmonics"] = cached("harmonics", lambda: harmonic_analysis(
        eventset, rows, design, in_disc, modes=None, null_rounds=harmonic_rounds, seed=seed,
        pair_features=pair_cols), inputs={"pairs": sorted(pair_cols), "rounds": harmonic_rounds})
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
           "evidence_only", "coverage_rates", "contrasts", "paths", "harmonics", "phase_sensitivity",
           "uncertainty_inventory", "perturbation_sensitivity", "resolution_study", "rare", "phase_profiles",
           "path_acoustics", "population", "energy_unmeasurable")
    summary = {k: v for k, v in report.items() if not k.startswith("_") and k not in big}
    energy = report.get("energy_unmeasurable")
    if energy is not None:
        # AC-05 (L20): counts per feature and reason in the summary, every row in energy_unmeasurable.csv
        summary["energy_unmeasurable"] = {"status": energy.get("status"), "counts": energy.get("counts")}
        path = output / "energy_unmeasurable.csv"
        _write_csv(path, ["segment_id", "label", "feature", "reason"],
                   ([r["segment_id"], r["label"], r["feature"], r["reason"]] for r in energy.get("rows") or []))
        paths[path.name] = str(path)
    population = report.get("population")
    if population is not None:
        # DSR-26: the totals in the summary; every label / unit / excluded segment in population*.csv / .json
        summary["population"] = {k: population.get(k) for k in ("status", "unit_mode", "rule", "reason", "totals",
                                                                 "outside") if k in population}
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
        # D10: history counts (the lists are in cancellation_history.json)
        hist = report["cancellation"].get("history") or {}
        summary["cancellation_history"] = {k: v for k, v in hist.items() if k != "previously_selected_not_current"}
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
        summary["paths_checks"] = report["paths"].get("checks")
        native = report["paths"].get("NATIVE_STABILITY") or {}
        summary["paths"]["NATIVE_STABILITY_detail"] = {k: native.get(k) for k in (
            "duplicates_removed", "held_out_classes", "labels_covered_distribution", "coverage_biased")}
    if "rare" in report:
        summary["rare"] = report["rare"].get("summary")
    if "harmonics" in report:
        summary["harmonics"] = {k: {kk: v.get(kk) for kk in ("status", "segments_with_3_components", "segments_decided",
                                                             "harmonic_fraction", "harmonic_fraction_under_null", "aggregate_h_test",
                                                             "labels_with_harmonic_evidence",
                                                             "g_within_unit_spread_cents_median", "g_position_spearman_median")}
                                for k, v in report["harmonics"].items() if isinstance(v, dict) and "status" in v}
    if "phase_sensitivity" in report:
        summary["phase_sensitivity"] = {p: v["sensitive_to"] for p, v in report["phase_sensitivity"]["properties"].items()}
    if "uncertainty_inventory" in report:
        inv = report["uncertainty_inventory"]
        summary["uncertainty_inventory"] = {"totals": inv["totals"],
                                            "families_without_propagated_se": inv["families_without_propagated_se"]}
    if "resolution_study" in report:
        rs = report["resolution_study"]
        summary["resolution_study"] = {
            "constants": (rs["analytic"] or {}).get("constants"),
            "empirical": {k: v for k, v in (rs["empirical"] or {}).items() if k not in ("rows", "lost_in_joint_configuration")},
            "coverage_by_duration": {k: {kk: v[kk] for kk in ("components", "median_span_ms", "slope_limit_ms",
                                                              "below_gls_limit_slope_share", "slope_measured_share",
                                                              "slope_measured_below_limit")}
                                     for k, v in rs["coverage_by_duration"].items()}}
    if "perturbation_sensitivity" in report:
        ps = report["perturbation_sensitivity"]
        summary["perturbation_sensitivity"] = {part: {k: v for k, v in ps[part].items() if k != "per_family"}
                                               for part in ("features", "relations")}
    files = {"summary.json": summary, "unit_profiles.json": report.get("unit_profiles"), "recurrent.json": report.get("recurrent"),
             "labels.json": report.get("labels"), "modes.json": report.get("modes"), "presence.json": report.get("presence"),
             "coverage_unit_kind.json": (coverage or {}).get("entries_per_segment_by_unit_and_kind")}
    if "cancellation" in report:
        files["cancellation_held_out.json"] = {"summary": report["cancellation"]["summary"],
                                               "ledger": report["cancellation"].get("ledger"),
                                               "evaluated": report["cancellation"]["evaluated"]}
        files["lambda_audit.json"] = report["cancellation"].get("lambda_audit")
        files["cancellation_history.json"] = report["cancellation"].get("history")
    for key in ("contrasts", "paths", "harmonics", "phase_sensitivity", "uncertainty_inventory", "perturbation_sensitivity",
                "resolution_study", "rare", "phase_profiles", "path_acoustics", "population"):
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
    if population is not None:
        # DSR-26: counters per label and per unit before alignment; every excluded segment with its state and reason
        for dim in ("label", "unit"):
            path = output / f"population_{dim}.csv"
            _write_csv(path, [dim, "eligible", "measured", "excluded", "measurement_coverage", "measurement_rate",
                              "excluded_by_reason"],
                       ([level, r["eligible"], r["measured"], r["excluded"],
                         (r["measurement_coverage"] or {}).get("text"), (r["measurement_coverage"] or {}).get("rate"),
                         None if r["excluded_by_reason"] is None else json.dumps(r["excluded_by_reason"], sort_keys=True)]
                        for level, r in population[f"by_{dim}"].items()))
            paths[path.name] = str(path)
        if population.get("status") == "RECORDED":
            path = output / "population_excluded.csv"
            _write_csv(path, ["segment_id", "source_record_id", "label", "unit", "split", "state", "reason"],
                       ([e["segment_id"], e["source_record_id"], e["label"], e["unit"], e["split"], e["state"], e["reason"]]
                        for e in population["excluded_segments"]))
            paths[path.name] = str(path)
        if population.get("coverage"):
            columns = ["eligible_segments", "measured_segments", "excluded_segments", "features", "present", "absent",
                       "unmeasurable", "excluded_window", "excluded_alignment", "excluded", "present_rate_eligible",
                       "present_rate_measured", "measurement_coverage"]
            for dim in ("label", "unit"):
                path = output / f"population_family_{dim}.csv"
                _write_csv(path, ["family", dim, *columns],
                           ([fam, level, *[r[c] for c in columns]]
                            for fam, per in population["coverage"]["by_family"][dim].items() for level, r in per.items()))
                paths[path.name] = str(path)
            path = output / "population_feature_label.csv"
            _write_csv(path, ["feature", "label", *columns],
                       ([name, level, *[r[c] for c in columns]]
                        for name, per in population["coverage"]["per_feature_label"].items() for level, r in per.items()))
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


__all__ = ["eventset_provenance", "energy_unmeasurable_summary", "property_acoustics", "selection_history", "HISTORICAL_VALIDITY", "value_digest",
           "STAGE_D_REVISION", "MIN_COVERAGE", "StageDError", "is_evidence", "EventSet", "collect_events", "design_for",
           "decompose_features", "unit_profiles", "recurrent_summary", "label_deviations", "mode_comparison",
           "cancellation", "analyze", "write_report", "EventBuilder", "presence_exclusivity", "family_of",
           "HELD_OUT_INDEPENDENCE", "population_registry", "population_summary", "unit_of", "EventSetIntegrityError",
           "check_eventset_arrays", "EVENT_STATES"]
