"""Etapa D3: acoperirea pe fonem, unitate, condiție, rezoluție, interval de durată și familie (cerința 27).

Every (segment, feature) entry has one of four states, counted separately (never merged):

* ``PRESENT`` -- measured;
* ``ABSENT`` -- confirmed absent (a ``rank`` / ``crank`` component above the interval's certain component
  count, or a stored ABSENT);
* ``UNMEASURABLE`` -- the measurement was attempted and failed its own checks (too few clean points,
  uncertainty, ambiguity);
* ``EXCLUDED`` -- the measurement is structurally impossible: an ``internal`` / ``isolated`` analysis of an
  interval shorter than the window of the feature's resolution (no full window fits in the segment).

``measurable = PRESENT + ABSENT``. Rates are relative to the eligible population of the subset analysed
(e.g. the discovery rows of one label), with the row and unit counts behind them. Coverage decisions use
:class:`CoverageRule` (configurable: a rate together with minimum row and unit counts, never a universal
70 / 80% cut). The *selection* analysis asks why a property is missing in a label: the share of its
rows that are EXCLUDED (duration shorter than the window) or UNMEASURABLE, and the rank correlation of
the label's PRESENT rate with the label's median duration (a duration-driven selection effect).

DSR-26: :func:`coverage_tables` describes the population *after* alignment (measured rows).
:func:`population_coverage` describes the whole D population *before* alignment: the segments excluded before
measurement (alignment in the source, loader rules) are in the denominators, every entry of theirs EXCLUDED;
the rate among the measured segments is reported next to it and is undetermined (``None``) when no segment of
a group was measured.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.stats import spearmanr

from .events import parse_feature
from .surfaces import ABSENT, EXCLUDED, PRESENT, UNMEASURABLE

STATES = ("PRESENT", "ABSENT", "UNMEASURABLE", "EXCLUDED")
CODES = (PRESENT, ABSENT, UNMEASURABLE, EXCLUDED)
#: segment duration bins (s) for the time-interval dimension
DURATION_BINS = (0.0, 0.032, 0.064, 0.1, math.inf)


@dataclass(frozen=True)
class CoverageRule:
    """A group (label, unit, ...) covers a property when its PRESENT rate reaches ``min_rate`` *and* the
    rate rests on at least ``min_rows`` PRESENT rows from ``min_units`` units. ``min_rate = 0.5``: a property
    measured in a minority of a label's segments describes a selected subset of them, not the label."""

    min_rate: float = 0.5
    min_rows: int = 5
    min_units: int = 3


def window_s(name: str) -> float | None:
    """Longest analysis window (s) a feature needs (``res64`` -> 0.064; cross features: the longer one)."""
    info = parse_feature(name)
    labels = info.get("resolutions") or ((info.get("resolution") or ""),)
    values = [float(m.group(1)) / 1000 for label in labels for m in [re.search(r"(\d+(?:\.\d+)?)", str(label))] if m]
    return max(values) if values else None


def states_with_exclusion(eventset, name: str, rows: np.ndarray, duration: np.ndarray) -> np.ndarray:
    """States of one feature on ``rows`` with the structurally impossible entries marked EXCLUDED."""
    _, states = eventset.column(name)
    states = states[rows].copy()
    info = parse_feature(name)
    w = window_s(name)
    if info["mode"] in ("internal", "isolated") and w is not None:
        impossible = (duration < w) & (states == UNMEASURABLE)
        states[impossible] = EXCLUDED
    return states


def family_key(name: str) -> str:
    """Coverage family: mode, resolution, kind and property (``internal:res64:component:f``)."""
    info = parse_feature(name)
    prop = info["property"]
    if info["kind"] == "band":
        prop = "band"
    return f"{info['mode']}:{info['resolution']}:{info['kind']}:{prop}"


def coverage_tables(eventset, names: list[str], rows: np.ndarray, design, population: np.ndarray, *,
                    rule: CoverageRule = CoverageRule(), per_feature_labels: list[str] | None = None) -> dict:
    """Coverage rates per family x {label, unit, condition, resolution, duration bin} and, for
    ``per_feature_labels`` (e.g. the eligible features), per feature x label; population = ``population``
    rows of the design (e.g. discovery)."""
    duration = design.duration
    dims = {"label": design.label, "unit": design.unit, "condition": design.condition,
            "duration": np.asarray([_bin(d) for d in duration])}
    codes = {dim: np.unique(values, return_inverse=True) for dim, values in dims.items()}
    pop = np.asarray(population, dtype=bool)
    state_index = {code: i for i, code in enumerate(CODES)}
    lut = np.zeros(4, dtype=np.int64)
    for code, i in state_index.items():
        lut[code] = i
    fam_counts = {dim: defaultdict(lambda dim=dim: np.zeros((len(codes[dim][0]), 4), dtype=np.int64)) for dim in dims}
    feature_label = {}
    unit_codes = np.unique(design.unit, return_inverse=True)[1]
    per_feature = set(per_feature_labels or [])
    for name in names:
        s = states_with_exclusion(eventset, name, rows, duration)
        fam = family_key(name)
        si = lut[s]
        for dim, (levels, inv) in codes.items():
            k = len(levels)
            counts = np.bincount(inv[pop] * 4 + si[pop], minlength=k * 4).reshape(k, 4)
            fam_counts[dim][fam] += counts
        if name in per_feature:
            levels, inv = codes["label"]
            k = len(levels)
            counts = np.bincount(inv[pop] * 4 + si[pop], minlength=k * 4).reshape(k, 4)
            present = pop & (s == PRESENT)
            units = np.zeros(k, dtype=np.int64)
            pairs = np.unique(inv[present] * (unit_codes.max() + 1) + unit_codes[present])
            np.add.at(units, pairs // (unit_codes.max() + 1), 1)
            feature_label[name] = {str(levels[j]): _rates(counts[j], int(units[j]), rule) for j in range(k)}
    out = {"rule": rule.__dict__, "states": STATES, "population_rows": int(pop.sum()),
           "by_family": {dim: {fam: {str(level): _rates(counts[j], None, rule) for j, level in enumerate(codes[dim][0])}
                               for fam, counts in sorted(fam_counts[dim].items())} for dim in dims},
           "per_feature_label": feature_label}
    out["selection"] = selection_effects(out["by_family"]["label"], design, pop)
    return out


def population_coverage(eventset, names: list[str], rows: np.ndarray, labels, units, duration, excluded: list[dict], *,
                        per_feature_labels: list[str] | None = None) -> dict:
    """DSR-26: coverage per family x {label, unit} on the whole D population, *before* and *after* alignment.

    Population of a group = its measured rows (``rows`` of the event set, with ``labels`` / ``units`` /
    ``duration`` per row of ``rows``) plus its segments excluded before measurement (``excluded``: one entry per
    segment with ``label`` / ``unit`` / ``reason``). Every entry (segment x feature of the family) of an excluded
    segment is EXCLUDED (``excluded_alignment``, the reason is kept per segment in the population registry); the
    entries of the measured rows keep their four states (``excluded_window``: structurally impossible window).

    * ``present_rate_eligible = present / (eligible segments x features)`` -- before alignment;
    * ``present_rate_measured = present / (measured segments x features)`` -- after alignment, the rate among the
      measured segments, ``None`` when no segment of the group was measured (undetermined, never 0 or 1);
    * ``measurement_coverage = measured / eligible`` segments.

    ``per_feature_labels``: the same per feature x label. Descriptive: no selection reads it."""
    labels = np.asarray(labels, dtype=str)
    units = np.asarray(units, dtype=str)
    duration = np.asarray(duration, dtype=float)
    dims = {"label": (labels, [str(e["label"]) for e in excluded]), "unit": (units, [str(e["unit"]) for e in excluded])}
    lut = np.zeros(4, dtype=np.int64)
    for i, code in enumerate(CODES):
        lut[code] = i
    levels, inverse, measured, dropped = {}, {}, {}, {}
    for dim, (values, gone) in dims.items():
        levels[dim] = sorted(set(values.tolist()) | set(gone))
        position = {level: j for j, level in enumerate(levels[dim])}
        inverse[dim] = np.asarray([position[v] for v in values.tolist()], dtype=np.int64)
        measured[dim] = np.bincount(inverse[dim], minlength=len(levels[dim]))
        dropped[dim] = np.bincount(np.asarray([position[v] for v in gone], dtype=np.int64), minlength=len(levels[dim]))
    counts = {dim: defaultdict(lambda dim=dim: np.zeros((len(levels[dim]), 4), dtype=np.int64)) for dim in dims}
    features = {dim: Counter() for dim in dims}
    per_feature = set(per_feature_labels or [])
    feature_label = {}
    for name in names:
        states = lut[states_with_exclusion(eventset, name, rows, duration)]
        fam = family_key(name)
        for dim in dims:
            k = len(levels[dim])
            counts[dim][fam] += np.bincount(inverse[dim] * 4 + states, minlength=k * 4).reshape(k, 4)
            features[dim][fam] += 1
        if name in per_feature:
            k = len(levels["label"])
            c = np.bincount(inverse["label"] * 4 + states, minlength=k * 4).reshape(k, 4)
            feature_label[name] = {level: _population_rates(c[j], int(measured["label"][j]), int(dropped["label"][j]), 1)
                                   for j, level in enumerate(levels["label"])}
    out = {"scope": "every measured TRAIN row + every TRAIN segment excluded before measurement",
           "by_family": {dim: {fam: {level: _population_rates(c[j], int(measured[dim][j]), int(dropped[dim][j]),
                                                             features[dim][fam])
                                     for j, level in enumerate(levels[dim])}
                               for fam, c in sorted(counts[dim].items())} for dim in dims},
           "per_feature_label": feature_label}
    return out


def _population_rates(counts: np.ndarray, measured: int, excluded: int, features: int) -> dict:
    p, a, u, e = (int(x) for x in counts)
    measured_entries, excluded_entries = measured * features, excluded * features
    eligible_entries = measured_entries + excluded_entries
    return {"eligible_segments": measured + excluded, "measured_segments": measured, "excluded_segments": excluded,
            "features": features, "present": p, "absent": a, "unmeasurable": u, "excluded_window": e,
            "excluded_alignment": excluded_entries, "excluded": e + excluded_entries,
            "present_rate_eligible": p / eligible_entries if eligible_entries else None,
            "present_rate_measured": p / measured_entries if measured_entries else None,
            "measurement_coverage": f"{measured}/{measured + excluded}"}


def _bin(d: float) -> str:
    if not math.isfinite(d):
        return "unknown"
    for lo, hi in zip(DURATION_BINS[:-1], DURATION_BINS[1:]):
        if lo <= d < hi:
            return f"{lo * 1000:.0f}-{hi * 1000:.0f}ms" if math.isfinite(hi) else f">={lo * 1000:.0f}ms"
    return "unknown"


def _rates(counts: np.ndarray, units: int | None, rule: CoverageRule) -> dict:
    n = int(counts.sum())
    p, a, u, e = (int(x) for x in counts)
    out = {"n": n, "present": p, "absent": a, "unmeasurable": u, "excluded": e}
    if n:
        out.update(present_rate=p / n, absent_rate=a / n, measurable_rate=(p + a) / n, unmeasurable_rate=u / n,
                   excluded_rate=e / n)
        # D11: the presence rate among the decided rows (an UNMEASURABLE / EXCLUDED row is not an absence)
        out["presence_rate_decided"] = p / (p + a) if p + a else None
    if units is not None:
        out["present_units"] = units
        out["covered"] = bool(n and p / n >= rule.min_rate and p >= rule.min_rows and units >= rule.min_units)
    return out


def selection_effects(by_label: dict, design, population: np.ndarray) -> dict:
    """Per family: Spearman correlation across labels between the PRESENT rate and the label's median
    duration, and the mean EXCLUDED / UNMEASURABLE shares of the labels with the lowest PRESENT rates."""
    labels = np.unique(design.label[population])
    med = {str(label): float(np.median(design.duration[population & (design.label == label)])) for label in labels}
    out = {}
    for fam, per_label in by_label.items():
        items = [(label, r) for label, r in per_label.items() if r.get("n", 0) >= 5 and label in med]
        if len(items) < 5:
            continue
        rates = np.array([r["present_rate"] for _, r in items])
        durations = np.array([med[label] for label, _ in items])
        rho = float(spearmanr(rates, durations)[0]) if np.ptp(rates) > 0 else math.nan
        low = sorted(items, key=lambda x: x[1]["present_rate"])[: max(1, len(items) // 4)]
        out[fam] = {"spearman_present_rate_vs_median_duration": rho,
                    "present_rate_min": float(rates.min()), "present_rate_max": float(rates.max()),
                    "lowest_labels": [label for label, _ in low],
                    "lowest_labels_excluded_share": float(np.mean([r["excluded_rate"] for _, r in low])),
                    "lowest_labels_unmeasurable_share": float(np.mean([r["unmeasurable_rate"] for _, r in low])),
                    "biased": bool(rates.min() < 0.5 * rates.max())}
    return out


def selection_summary(selection: dict) -> dict:
    """How many families are biased, and how many of those are duration-driven (rho >= 0.5)."""
    biased = {f: s for f, s in selection.items() if s["biased"]}
    duration = {f for f, s in biased.items() if math.isfinite(s["spearman_present_rate_vs_median_duration"])
                and s["spearman_present_rate_vs_median_duration"] >= 0.5}
    excluded = {f for f, s in biased.items() if s["lowest_labels_excluded_share"] >= 0.5}
    return {"families": len(selection), "biased": len(biased), "biased_duration_driven_rho_ge_0.5": len(duration),
            "biased_mostly_excluded_by_window": len(excluded),
            "biased_mostly_unmeasurable": sum(1 for s in biased.values() if s["lowest_labels_unmeasurable_share"] >= 0.5)}


__all__ = ["CoverageRule", "STATES", "window_s", "states_with_exclusion", "family_key", "coverage_tables",
           "population_coverage", "selection_effects", "selection_summary"]
