"""Etapa D: profiluri matematice incrementale (unitate, fonem, pereche unitate-fonem).

:class:`RobustProfile` keeps, for one property and one group, every observed value (exact quantiles are
recomputable at any time; the corpus is small enough) together with the counts of the four evidence states.
Profiles are *mergeable* (``merge``) and *incremental* (``update`` with new segments); adding segments one
by one equals building the profile at once (tested). Summaries never reduce to the arithmetic mean:

* median, quantiles 1/5/10/25/75/90/95/99 %, IQR, MAD (scaled, 1.4826), extremes with the segment ids;
* a robust interval (5-95 %) and a bootstrap interval of the median;
* occurrence = PRESENT / (PRESENT + ABSENT): an UNMEASURABLE or EXCLUDED observation is *not* an absence;
  coverage = (PRESENT + ABSENT) / all observations;
* multimodality: number of modes of a Gaussian kernel density (Silverman bandwidth) holding >= 10 % of the
  mass each, plus the bimodality coefficient -- reported, never imposed;
* measurement uncertainty: median of the per-value standard errors when they are supplied.

:func:`recurrent_frequencies` finds frequencies that recur in the segments of one unit from the peak
clusters of :mod:`phonolab.events`, with a three-state occurrence per segment (clean peak within one main
lobe: PRESENT; a flagged peak only: UNMEASURABLE; frames alive and no candidate there: ABSENT), and splits
them into frequencies shared by several phonemes and frequencies specific to some.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from .surfaces import ABSENT, EXCLUDED, PRESENT, UNMEASURABLE

QUANTILES = (0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99)


def _modes(values: np.ndarray, min_mass: float = 0.10) -> int:
    if len(values) < 8 or np.ptp(values) <= 0:
        return 1 if len(values) else 0
    sd = min(np.std(values, ddof=1), np.subtract(*np.percentile(values, [75, 25])) / 1.349 or np.inf)
    bandwidth = 0.9 * sd * len(values) ** -0.2 if sd > 0 else np.ptp(values) / 10
    grid = np.linspace(values.min() - 2 * bandwidth, values.max() + 2 * bandwidth, 512)
    density = np.exp(-0.5 * ((grid[:, None] - values[None, :]) / bandwidth) ** 2).sum(axis=1)
    peaks = np.flatnonzero((density[1:-1] > density[:-2]) & (density[1:-1] >= density[2:])) + 1
    if len(peaks) <= 1:
        return len(peaks)
    # mass of each mode: between the minima that separate consecutive peaks
    cuts = [int(np.argmin(density[a:b]) + a) for a, b in zip(peaks[:-1], peaks[1:])]
    edges = [0, *cuts, len(grid)]
    mass = np.asarray([density[a:b].sum() for a, b in zip(edges[:-1], edges[1:])]) / density.sum()
    return int(np.sum(mass >= min_mass))


@dataclass
class RobustProfile:
    """Distribution of one property in one group (see the module docstring)."""

    values: list = field(default_factory=list)
    ids: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    states: dict = field(default_factory=lambda: {PRESENT: 0, ABSENT: 0, UNMEASURABLE: 0, EXCLUDED: 0})

    def update(self, state: int, value: float = math.nan, segment_id: str = "", error: float = math.nan) -> None:
        self.states[int(state)] = self.states.get(int(state), 0) + 1
        if int(state) == PRESENT and math.isfinite(value):
            self.values.append(float(value))
            self.ids.append(str(segment_id))
            self.errors.append(float(error))

    def merge(self, other: "RobustProfile") -> "RobustProfile":
        merged = RobustProfile(list(self.values) + list(other.values), list(self.ids) + list(other.ids),
                               list(self.errors) + list(other.errors),
                               {key: self.states.get(key, 0) + other.states.get(key, 0) for key in set(self.states) | set(other.states)})
        return merged

    @property
    def observations(self) -> int:
        return int(sum(self.states.values()))

    def summary(self, bootstrap: int = 0, rng: np.random.Generator | None = None) -> dict:
        present, absent = self.states.get(PRESENT, 0), self.states.get(ABSENT, 0)
        out = {"observations": self.observations, "present": present, "absent": absent,
               "unmeasurable": self.states.get(UNMEASURABLE, 0), "excluded": self.states.get(EXCLUDED, 0),
               "occurrence": present / (present + absent) if present + absent else None,
               "coverage": (present + absent) / self.observations if self.observations else None}
        x = np.asarray(self.values, dtype=float)
        if not len(x):
            return out
        q = np.quantile(x, QUANTILES)
        order = np.argsort(x)
        mad = 1.4826 * float(np.median(np.abs(x - np.median(x))))
        out.update({"n": int(len(x)), "median": float(q[4]), "quantiles": {f"{p:g}": float(v) for p, v in zip(QUANTILES, q)},
                    "iqr": float(q[5] - q[3]), "mad": mad, "min": float(x[order[0]]), "min_id": self.ids[order[0]],
                    "max": float(x[order[-1]]), "max_id": self.ids[order[-1]], "robust_interval": [float(q[1]), float(q[7])],
                    "modes": _modes(x)})
        if len(x) >= 4 and np.std(x) > 0:
            skew = float(np.mean(((x - x.mean()) / x.std()) ** 3))
            kurt = float(np.mean(((x - x.mean()) / x.std()) ** 4) - 3)
            n = len(x)
            out["bimodality_coefficient"] = (skew ** 2 + 1) / (kurt + 3 * (n - 1) ** 2 / ((n - 2) * (n - 3))) if n > 3 else None
        errors = np.asarray(self.errors, dtype=float)
        if np.isfinite(errors).any():
            out["measurement_se"] = float(np.nanmedian(errors))
        if bootstrap and len(x) >= 3:
            rng = rng or np.random.default_rng(0)
            draws = np.median(x[rng.integers(0, len(x), size=(bootstrap, len(x)))], axis=1)
            out["median_ci95"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        return out

    def to_json(self) -> dict:
        return {"values": self.values, "ids": self.ids, "errors": [None if not math.isfinite(e) else e for e in self.errors],
                "states": {str(k): v for k, v in self.states.items()}}

    @classmethod
    def from_json(cls, data: dict) -> "RobustProfile":
        return cls(list(data["values"]), list(data["ids"]), [math.nan if e is None else e for e in data["errors"]],
                   {int(k): v for k, v in data["states"].items()})


class ProfileStore:
    """Profiles of (unit, label, feature), (unit, feature) and (label, feature); incremental and mergeable.

    ``add(unit, label, segment_id, features)`` with ``features = {name: (state, value)}``. Units and labels
    are whatever the corpus has: no unit is assumed to contain every phoneme."""

    def __init__(self):
        self.cells: dict = defaultdict(RobustProfile)          # (unit, label, feature)
        self.seen: set = set()
        self._index: dict = defaultdict(set)                    # (unit, feature) -> labels

    def _cell(self, unit: str, label: str, feature: str) -> RobustProfile:
        self._index[(unit, feature)].add(label)
        return self.cells[(unit, label, feature)]

    def add(self, unit: str, label: str, segment_id: str, features: dict, errors: dict | None = None) -> None:
        if (unit, segment_id) in self.seen:
            raise ValueError(f"segment {segment_id} of {unit} already added")
        self.seen.add((unit, segment_id))
        for name, (state, value) in features.items():
            self._cell(unit, label, name).update(state, value, segment_id, (errors or {}).get(name, math.nan))

    def merge(self, other: "ProfileStore") -> "ProfileStore":
        out = ProfileStore()
        for key in set(self.cells) | set(other.cells):
            out._index[(key[0], key[2])].add(key[1])
            out.cells[key] = self.cells.get(key, RobustProfile()).merge(other.cells.get(key, RobustProfile()))
        if self.seen & other.seen:
            raise ValueError("the two stores share segments")
        out.seen = self.seen | other.seen
        return out

    def units(self) -> list[str]:
        return sorted({key[0] for key in self.cells})

    def labels(self, unit: str | None = None) -> list[str]:
        return sorted({key[1] for key in self.cells if unit is None or key[0] == unit})

    def unit_profile(self, unit: str, feature: str) -> RobustProfile:
        out = RobustProfile()
        for label in sorted(self._index.get((unit, feature), ())):
            out = out.merge(self.cells[(unit, label, feature)])
        return out

    def label_profile(self, label: str, feature: str) -> RobustProfile:
        out = RobustProfile()
        for (_, l, name), profile in self.cells.items():
            if l == label and name == feature:
                out = out.merge(profile)
        return out

    def coverage_matrix(self, feature: str | None = None) -> dict:
        """unit -> label -> observations (or PRESENT+ABSENT of ``feature``)."""
        matrix: dict = defaultdict(dict)
        for (unit, label, name), profile in self.cells.items():
            if feature is None:
                matrix[unit][label] = max(matrix[unit].get(label, 0), profile.observations)
            elif name == feature:
                matrix[unit][label] = profile.states.get(PRESENT, 0) + profile.states.get(ABSENT, 0)
        return {unit: dict(sorted(row.items())) for unit, row in sorted(matrix.items())}

    def shared_and_specific(self, unit: str, feature: str, *, min_label_n: int = 2) -> dict:
        """Within one unit: per-label medians and occurrences, the spread of label medians against the
        within-label spread (descriptive: segments of one unit are not independent)."""
        rows = {}
        for label in sorted(self._index.get((unit, feature), ())):
            profile = self.cells[(unit, label, feature)]
            present, absent = profile.states.get(PRESENT, 0), profile.states.get(ABSENT, 0)
            x = np.asarray(profile.values, dtype=float)
            row = {"observations": profile.observations, "occurrence": present / (present + absent) if present + absent else None,
                   "coverage": (present + absent) / profile.observations if profile.observations else None, "n": int(len(x))}
            if len(x):
                row.update(median=float(np.median(x)), mad=1.4826 * float(np.median(np.abs(x - np.median(x)))))
            rows[label] = row
        valid = {label: row for label, row in rows.items() if (row.get("n") or 0) >= min_label_n}
        out = {"labels": rows, "labels_with_values": len(valid)}
        if len(valid) >= 2:
            medians = np.asarray([row["median"] for row in valid.values()])
            within = np.median([row["mad"] for row in valid.values()])
            between = 1.4826 * float(np.median(np.abs(medians - np.median(medians))))
            out.update({"between_label_mad": between, "within_label_mad": float(within),
                        "separation": between / within if within > 0 else math.inf if between > 0 else 0.0})
        occurrences = [row["occurrence"] for row in rows.values() if row.get("occurrence") is not None]
        if occurrences:
            out["labels_with_occurrence_ge_0.5"] = int(sum(o >= 0.5 for o in occurrences))
            out["labels_with_evidence"] = len(occurrences)
        return out

    def save(self, path) -> None:
        data = {"cells": [[list(key), profile.to_json()] for key, profile in self.cells.items()],
                "seen": sorted([list(item) for item in self.seen])}
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)

    @classmethod
    def load(cls, path) -> "ProfileStore":
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        out = cls()
        for key, profile in data["cells"]:
            out._index[(key[0], key[2])].add(key[1])
            out.cells[tuple(key)] = RobustProfile.from_json(profile)
        out.seen = {tuple(item) for item in data["seen"]}
        return out


def recurrent_frequencies(segments: list[dict], *, min_occurrence: float = 0.5, min_segments: int = 5,
                          octave_step: float = 1 / 24) -> list[dict]:
    """Frequencies recurring in the segments of one unit, at one resolution.

    ``segments``: dicts with ``label``, ``id``, ``clusters`` (rows of :data:`phonolab.events.CLUSTER_FIELDS`),
    ``lobe_hz`` and ``alive`` (bool: the frames were above the floor). For every frequency of a
    logarithmic grid, a segment is PRESENT if a cluster with clean frames lies within one main lobe, ABSENT
    if it is alive and no cluster at all lies there, UNMEASURABLE otherwise (only flagged peaks there, or
    no alive frame). A recurrent frequency is a local maximum of the occurrence along the grid with
    occurrence >= ``min_occurrence`` over >= ``min_segments`` segments with evidence. For each: occurrence and
    median measured frequency per label, the labels where it is shared (occurrence >= ``min_occurrence``)."""
    if not segments:
        return []
    lobe = float(np.median([s["lobe_hz"] for s in segments]))
    low = max(2 * lobe, 50.0)
    grid = low * 2 ** np.arange(0, math.log2(7900 / low), octave_step)
    present = np.zeros((len(segments), len(grid)), dtype=bool)
    absent = np.zeros_like(present)
    nearest = np.full((len(segments), len(grid)), np.nan)
    for i, segment in enumerate(segments):
        clusters = np.asarray(segment["clusters"]).reshape(-1, 4)
        if not segment.get("alive", True):
            continue
        if not len(clusters):
            absent[i] = True
            continue
        distance = np.abs(clusters[:, 0][None, :] - grid[:, None])          # grid x clusters
        within = distance <= lobe
        clean = within & (clusters[:, 1] > 0)[None, :]
        present[i] = clean.any(axis=1)
        absent[i] = ~within.any(axis=1)
        masked = np.where(clean, distance, np.inf)
        j = np.argmin(masked, axis=1)
        nearest[i] = np.where(present[i], clusters[j, 0], np.nan)
    evidence = present | absent
    n = evidence.sum(axis=0)
    occurrence = np.where(n > 0, present.sum(axis=0) / np.maximum(n, 1), 0.0)
    out = []
    for g in range(len(grid)):
        left = occurrence[g - 1] if g else -1
        right = occurrence[g + 1] if g + 1 < len(grid) else -1
        if n[g] < min_segments or occurrence[g] < min_occurrence or occurrence[g] < left or occurrence[g] <= right:
            continue
        labels = defaultdict(lambda: [0, 0, 0, []])
        for i, segment in enumerate(segments):
            row = labels[segment["label"]]
            row[0] += int(present[i, g]); row[1] += int(absent[i, g]); row[2] += int(not evidence[i, g])
            if present[i, g]:
                row[3].append(nearest[i, g])
        per_label = {label: {"present": p, "absent": a, "unmeasurable": u,
                             "occurrence": p / (p + a) if p + a else None,
                             "median_hz": float(np.median(v)) if v else None} for label, (p, a, u, v) in sorted(labels.items())}
        shared = [label for label, row in per_label.items() if row["occurrence"] is not None and row["occurrence"] >= min_occurrence]
        with_evidence = [label for label, row in per_label.items() if row["occurrence"] is not None]
        medians = [row["median_hz"] for row in per_label.values() if row["median_hz"] is not None]
        out.append({"grid_hz": float(grid[g]), "median_hz": float(np.nanmedian(nearest[:, g])), "occurrence": float(occurrence[g]),
                    "segments_with_evidence": int(n[g]), "segments": len(segments), "labels_shared": shared,
                    "labels_with_evidence": len(with_evidence),
                    "shared_fraction": len(shared) / len(with_evidence) if with_evidence else None,
                    "label_median_spread_hz": float(np.ptp(medians)) if len(medians) >= 2 else None,
                    "lobe_hz": lobe, "per_label": per_label})
    return out


__all__ = ["QUANTILES", "RobustProfile", "ProfileStore", "recurrent_frequencies"]
