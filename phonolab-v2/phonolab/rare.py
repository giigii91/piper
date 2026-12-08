"""Etapa D (D10, cerința 13): calea matematică exploratorie a fonemelor rare.

The decomposition and the relation search need a property PRESENT in ``min_units`` (12) discovery units: a
label carried by fewer units -- or a property carried by fewer units because it is specific to a few labels --
never reaches them, and the contrasts (AUC) only look at the properties already selected. This module is the
exploratory path for them; it never confirms anything.

* **Statistic.** Within-unit and paired: for every discovery unit that carries the label *and* other labels,
  the difference between the label's segments and the same unit's other segments -- of the presence rate of
  the property and, where it is present on both sides, of its median value (Hodges-Lehmann over units, scaled
  by the median within-unit MAD of the other labels). The unit is the independent observation (its segments
  are summarised first, never counted as independent); the test is the exact two-sided sign test over units.
  Nothing is assumed about the distribution, and no unit effect can create a difference (each unit is compared
  with itself).
* **States (D11, PAS 9).** The four states PRESENT / ABSENT / UNMEASURABLE / EXCLUDED are kept: the presence
  rate of one side of a unit is PRESENT / (PRESENT + ABSENT) -- UNMEASURABLE and EXCLUDED rows are outside its
  denominator (an unmeasurable row is not an absence) and are counted per side; a unit side without any
  decided row gives no presence difference (``units_undecided``).
* **Tiers (D11).** Kept apart: *research* (the property / relation is admitted and evaluated: present in at
  least one row of the compared units, on either side -- a property characterised by its absence at the label
  is admitted), *descriptive estimate* (at least one compared unit: the Hodges-Lehmann estimate and the counts),
  *statistical test* (at least :data:`RARE_MIN_UNITS` non-tied units: with ``n`` units the smallest two-sided
  p-value of the sign test is ``2^(1-n)``, below 6 no data can reach 0.05 -- an exact floor, not a tuning
  choice) and *final confirmation* (never here, unchanged). A label or property below the statistical floor is
  evaluated and reported as INSUFFICIENT_EVIDENCE, never dropped.
* **Scope.** Every property of a rare label (fewer than ``min_units`` discovery units), eligible or not, and
  every property excluded by the global ``min_units`` eligibility for every label -- not only the properties
  the decomposition selected; no minimum of PRESENT units of the label is required.
* **Multiplicity.** BH over every test of one label (presence and value of every property / relation).
* **Held-out.** The candidates are re-tested on held-out units (exploratory replication). The final
  confirmation criteria are not relaxed: the rare path never sets a CONFIRMED status; a candidate keeps
  ``final_confirmation = NOT_CONFIRMABLE_BELOW_MIN_UNITS`` unless its label has ``min_units`` held-out units,
  and then only the standard held-out analysis can confirm it.
"""

from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

from .surfaces import ABSENT, EXCLUDED, PRESENT, UNMEASURABLE

ALPHA = 0.05
RARE_REVISION = "R2"
#: D11: the eligibility tiers of the rare path (module docstring), weakest first
TIERS = ("RESEARCH", "DESCRIPTIVE", "STATISTICAL", "FINAL_CONFIRMATION")


def exact_sign_floor(alpha: float = ALPHA) -> int:
    """Smallest number of units at which the two-sided exact sign test can reach ``alpha``."""
    n = 1
    while 2 * 0.5 ** n > alpha:
        n += 1
    return n


#: units below which no within-unit sign test can reach ALPHA (2^(1-n) > ALPHA): 6 for 0.05
RARE_MIN_UNITS = exact_sign_floor()


def sign_p(pos: int, neg: int) -> float:
    """Exact two-sided sign test (ties excluded before)."""
    from scipy.stats import binom

    n = pos + neg
    if n == 0:
        return math.nan
    k = max(pos, neg)
    return float(min(1.0, 2 * binom.sf(k - 1, n, 0.5)))


def _hodges_lehmann(d: np.ndarray) -> float:
    i, j = np.triu_indices(len(d))
    return float(np.median((d[i] + d[j]) / 2)) if len(d) else math.nan


def bh(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg q-values (NaN kept)."""
    p = np.asarray(p, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.flatnonzero(np.isfinite(p))
    if not len(ok):
        return q
    order = ok[np.argsort(p[ok])]
    m = len(order)
    ranked = p[order] * m / np.arange(1, m + 1)
    q[order] = np.minimum(1.0, np.minimum.accumulate(ranked[::-1])[::-1])
    return q


class LabelUnits:
    """Row groups of one label inside a row mask: per unit carrying the label and other labels, the rows of
    the label and the rows of the other labels (the paired comparison of :func:`contrast`)."""

    def __init__(self, unit: np.ndarray, label: np.ndarray, mask: np.ndarray, target: str):
        self.target = target
        rows = np.flatnonzero(np.asarray(mask, dtype=bool))
        unit, label = np.asarray(unit), np.asarray(label)
        self.label_units = sorted({unit[r] for r in rows if label[r] == target})
        self.label_rows, self.pairs = {}, []
        if not len(rows):
            return
        codes, inverse = np.unique(unit[rows], return_inverse=True)
        order = np.argsort(inverse, kind="stable")
        groups = np.split(rows[order], np.cumsum(np.bincount(inverse, minlength=len(codes)))[:-1])
        wanted = set(self.label_units)
        for u, own in zip(codes, groups):
            if u not in wanted:
                continue
            a, b = own[label[own] == target], own[label[own] != target]
            self.label_rows[u] = a
            if len(a) and len(b):
                self.pairs.append((u, a, b))


def as_states(values: np.ndarray, states: np.ndarray) -> np.ndarray:
    """Four-state codes of a column (D11). A boolean mask has no absences: PRESENT where true (and finite),
    UNMEASURABLE elsewhere -- an absence is never inferred. A PRESENT row without a finite value is UNMEASURABLE."""
    values = np.asarray(values, dtype=float)
    states = np.asarray(states)
    if states.dtype == bool:
        return np.where(states & np.isfinite(values), PRESENT, UNMEASURABLE).astype(np.int8)
    out = states.astype(np.int8).copy()
    out[(out == PRESENT) & ~np.isfinite(values)] = UNMEASURABLE
    return out


def _state_counts(states: np.ndarray) -> dict:
    return {name: int(np.sum(states == code)) for name, code in
            (("PRESENT", PRESENT), ("ABSENT", ABSENT), ("UNMEASURABLE", UNMEASURABLE), ("EXCLUDED", EXCLUDED))}


def contrast(values: np.ndarray, states: np.ndarray, groups: LabelUnits) -> dict:
    """Within-unit paired contrast of one property (or relation) for one label (module docstring). ``states``:
    the four-state codes of every row (a boolean mask is read by :func:`as_states`)."""
    values = np.asarray(values, dtype=float)
    states = as_states(values, states)
    present = states == PRESENT
    decided = present | (states == ABSENT)
    units_present = sum(1 for a in groups.label_rows.values() if present[a].any())
    units_absent = sum(1 for a in groups.label_rows.values() if decided[a].any() and not present[a].any())
    pres_d, val_d, scales = [], [], []
    undecided = present_any = 0
    label_side, other_side = [], []
    for _, a, b in groups.pairs:
        label_side.append(states[a])
        other_side.append(states[b])
        present_any += int(present[a].any() or present[b].any())
        da, db = int(decided[a].sum()), int(decided[b].sum())
        if da and db:
            pres_d.append(float(present[a].sum() / da - present[b].sum() / db))
        else:
            undecided += 1                               # no absence / presence decided on one side
        pa, pb = a[present[a]], b[present[b]]
        if len(pa) and len(pb):
            val_d.append(float(np.median(values[pa]) - np.median(values[pb])))
            if len(pb) >= 2:
                scales.append(1.4826 * float(np.median(np.abs(values[pb] - np.median(values[pb])))))
    pres_d, val_d = np.asarray(pres_d), np.asarray(val_d)
    scale = float(np.median(scales)) if scales else math.nan
    out = {"label_units": len(groups.label_units), "compared_units": len(groups.pairs),
           "units_present": int(units_present), "units_absent": int(units_absent),
           "compared_units_present_any": int(present_any),
           "states": {"label": _state_counts(np.concatenate(label_side)) if label_side else _state_counts(states[:0]),
                      "other": _state_counts(np.concatenate(other_side)) if other_side else _state_counts(states[:0])},
           "presence_rule": "PRESENT / (PRESENT + ABSENT) per side of each unit; UNMEASURABLE and EXCLUDED rows "
                            "outside the denominator"}
    for key, d in (("presence", pres_d), ("value", val_d)):
        pos, neg = int(np.sum(d > 0)), int(np.sum(d < 0))
        testable = pos + neg >= RARE_MIN_UNITS
        item = {"units": int(len(d)), "positive": pos, "negative": neg, "testable": bool(testable),
                "tier": "STATISTICAL" if testable else ("DESCRIPTIVE" if len(d) else "RESEARCH"),
                "p": sign_p(pos, neg) if testable else math.nan,
                "estimate": _hodges_lehmann(d) if len(d) else math.nan}
        if key == "presence":
            item["units_undecided"] = int(undecided)
        if key == "value":
            item["scaled_estimate"] = (item["estimate"] / scale if math.isfinite(scale) and scale > 0
                                       and math.isfinite(item["estimate"]) else math.nan)
        out[key] = item
    ps = [out[k]["p"] for k in ("presence", "value") if math.isfinite(out[k]["p"])]
    out["p_min"] = min(ps) if ps else math.nan
    out["tier"] = max((out[k]["tier"] for k in ("presence", "value")), key=TIERS.index)
    return out


def units_with_presence(eventset, rows: np.ndarray, unit: np.ndarray, row_mask: np.ndarray) -> np.ndarray:
    """Per event feature: distinct units with a PRESENT entry among the ``row_mask`` rows (local to ``rows``),
    from the sparse entries (D11 admission of the rare path: any label of the compared units)."""
    row_of = np.full(len(eventset.meta), -1, dtype=np.int64)
    row_of[np.asarray(rows)] = np.arange(len(rows))
    local = row_of[eventset.rows]
    keep = (eventset.states == PRESENT) & np.isfinite(eventset.values) & (local >= 0)
    keep[keep] &= np.asarray(row_mask, dtype=bool)[local[keep]]
    codes = np.unique(np.asarray(unit, dtype=str), return_inverse=True)[1]
    width = int(codes.max()) + 1 if len(codes) else 1
    pairs = np.unique(eventset.cols[keep].astype(np.int64) * width + codes[local[keep]])
    return np.bincount((pairs // width).astype(np.int64), minlength=len(eventset.names))


def rare_labels(unit: np.ndarray, label: np.ndarray, mask: np.ndarray, min_units: int) -> dict:
    """Labels carried by fewer than ``min_units`` units among the rows in ``mask``: label -> units."""
    units = defaultdict(set)
    for u, lab in zip(unit[mask], label[mask]):
        units[lab].add(u)
    return {lab: len(v) for lab, v in sorted(units.items()) if len(v) < min_units}


def label_presence(eventset, rows: np.ndarray, unit: np.ndarray, label: np.ndarray, mask: np.ndarray,
                   labels: list[str]) -> dict:
    """Per label, per event feature: distinct units of ``mask`` rows with a PRESENT entry of that label (from
    the sparse entries, without building any dense column)."""
    row_of = np.full(len(eventset.meta), -1, dtype=np.int64)
    row_of[np.asarray(rows)] = np.arange(len(rows))
    local = row_of[eventset.rows]
    keep = (eventset.states == PRESENT) & np.isfinite(eventset.values) & (local >= 0)
    keep[keep] &= np.asarray(mask, dtype=bool)[local[keep]]
    unit_codes = np.unique(np.asarray(unit, dtype=str), return_inverse=True)[1]
    label_arr = np.asarray(label, dtype=str)
    out = {}
    width = int(unit_codes.max()) + 1 if len(unit_codes) else 1
    for lab in labels:
        sel = keep.copy()
        sel[sel] &= label_arr[local[sel]] == lab
        pairs = np.unique(eventset.cols[sel].astype(np.int64) * width + unit_codes[local[sel]])
        out[lab] = np.bincount((pairs // width).astype(np.int64), minlength=len(eventset.names))
    return out


def select_candidates(items: dict, alpha: float = ALPHA) -> list[str]:
    """BH over every presence and value test of one label (``items``: name -> :func:`contrast`); the names with
    a q-value below ``alpha`` (sets ``q_presence`` / ``q_value`` / ``status`` on each item). D11 statuses:
    RARE_EXPLORATORY_CANDIDATE, NOT_SIGNIFICANT (statistical tier), INSUFFICIENT_EVIDENCE (descriptive tier
    only: an estimate, no test can reach the level), NO_COMPARABLE_UNITS (research tier: nothing to compare)."""
    names = sorted(items)
    p = np.asarray([items[n][k]["p"] for n in names for k in ("presence", "value")], dtype=float)
    q = bh(p)
    out = []
    for i, n in enumerate(names):
        qp, qv = q[2 * i], q[2 * i + 1]
        items[n]["q_presence"], items[n]["q_value"] = (None if not math.isfinite(qp) else float(qp),
                                                       None if not math.isfinite(qv) else float(qv))
        testable = items[n]["presence"]["testable"] or items[n]["value"]["testable"]
        hit = (math.isfinite(qp) and qp < alpha) or (math.isfinite(qv) and qv < alpha)
        descriptive = items[n]["presence"]["units"] or items[n]["value"]["units"]
        items[n]["status"] = ("RARE_EXPLORATORY_CANDIDATE" if hit else "NOT_SIGNIFICANT" if testable
                              else "INSUFFICIENT_EVIDENCE" if descriptive else "NO_COMPARABLE_UNITS")
        if hit:
            out.append(n)
    return out


def replication(discovery: dict, held: dict, held_label_units: int, min_units: int) -> dict:
    """Held-out re-test of a candidate (exploratory) and its final-confirmation state (criteria unchanged)."""
    agree = {}
    for key in ("presence", "value"):
        d, h = discovery[key], held[key]
        sd = np.sign(d["estimate"]) if math.isfinite(d["estimate"]) else 0
        sh = np.sign(h["estimate"]) if math.isfinite(h["estimate"]) else 0
        agree[key] = bool(sd != 0 and sd == sh) if h["units"] else None
    return {"held_out": held, "same_direction": agree,
            "final_confirmation": ("NOT_CONFIRMABLE_BELOW_MIN_UNITS" if held_label_units < min_units
                                   else "REQUIRES_STANDARD_HELD_OUT_CONFIRMATION"),
            "rule": f"the rare path never confirms: confirmation needs >= {min_units} held-out units of the label "
                    "and the standard held-out analysis (criteria not relaxed)"}


__all__ = ["RARE_MIN_UNITS", "RARE_REVISION", "TIERS", "exact_sign_floor", "sign_p", "bh", "LabelUnits", "as_states",
           "contrast", "rare_labels", "label_presence", "units_with_presence", "select_candidates", "replication"]
