"""Etapa D: separarea surselor de variație ale unei proprietăți (unitate, fonem, condiție, durată, context,
interacțiune unitate x fonem), pe date incomplete și dezechilibrate.

Model (one scalar property ``y`` of the segments where it is PRESENT)::

    y = unit + [recording within speaker] + label + condition + b1*duration + b2*position
        + prev neighbour + next neighbour + error                                 (main model)
    y = unit x label cells + the same covariates                                  (interaction model)

* ``unit`` is the analysis unit: the source recording (``source_recording``: speaker, microphone, channel
  and session are confounded in it -- never reported as "timbre") or a confirmed person / contributor
  account (``confirmed_speaker``), in which case the recordings of a speaker form a nested block
  (channel / session / microphone) whose variation is separated from the speaker's.
* **Unique contribution** of each block (Type II): SS_b = RSS(main without b) - RSS(main); its degrees of
  freedom are the rank increase it brings. Rank 0: the block is **NON_IDENTIFIABLE** (fully confounded with
  the others, e.g. a declared condition constant per recording); a rank below its number of free levels:
  **PARTIAL**. The nested speaker block is sequential (speaker before recording) and tested against the
  recording mean square (classical nested ANOVA): with recordings of one speaker only, it is
  NON_IDENTIFIABLE.
* **Bias-corrected share** (omega^2): max(SS_b - df_b * MS_error, 0) / (SS_total + MS_error), where
  MS_error = RSS(main) / df_residual -- the share is ~0 for a block without effect whatever its number of
  levels (a raw eta^2 of 97 recording levels is far from 0 under pure noise).
* ``label_marginal`` is the label share of the model ``unit + label`` only: a label effect that disappears
  once duration and context are adjusted is reported as **DURATION_OR_CONTEXT**.
* Interaction: identifiable only from cells with replicates; its rank increase over the main model is
  reported (0: NON_IDENTIFIABLE).
* Uncertainty: bootstrap over the independent units (whole units resampled, duplicates relabelled), so
  every within-unit dependence is kept. Within-unit inference on the label effect reuses the
  dependence-robust test of stage C3 (:func:`phonolab.context.neighbour_effect`).

Projections are computed once per (row mask, model) and reused for every property with the same rows.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from dataclasses import dataclass

import numpy as np

from .context import neighbour_effect

EFFECT_SIZE = 0.06
BLOCKS = ("unit", "recording", "label", "condition", "duration", "position", "prev", "next")
UNIT_LABEL = {"source_recording": "recording (speaker, microphone, channel and session confounded)",
              "confirmed_speaker": "confirmed speaker"}


@dataclass
class Design:
    """Row metadata of the segments (aligned with the property vectors)."""

    unit: np.ndarray
    label: np.ndarray
    duration: np.ndarray
    position: np.ndarray
    prev: np.ndarray
    next: np.ndarray
    condition: np.ndarray
    recording: np.ndarray
    segment_id: np.ndarray

    def __post_init__(self):
        for name in ("unit", "label", "prev", "next", "condition", "recording", "segment_id"):
            setattr(self, name, np.asarray(getattr(self, name)).astype(str))
        self.duration = np.asarray(self.duration, dtype=float)
        self.position = np.asarray(self.position, dtype=float)

    def subset(self, rows: np.ndarray) -> "Design":
        return Design(*(getattr(self, name)[rows] for name in ("unit", "label", "duration", "position", "prev", "next",
                                                              "condition", "recording", "segment_id")))

    def __len__(self) -> int:
        return len(self.unit)


def _dummies(values: np.ndarray, min_count: int = 1) -> np.ndarray:
    counts = Counter(values.tolist())
    kept = sorted(level for level, count in counts.items() if count >= min_count)
    pooled = np.where(np.isin(values, kept), values, "\0other")
    levels = sorted(set(pooled.tolist()))
    if len(levels) <= 1:
        return np.zeros((len(values), 0))
    index = {level: i for i, level in enumerate(levels)}
    out = np.zeros((len(values), len(levels)))
    out[np.arange(len(values)), [index[v] for v in pooled]] = 1.0
    return out[:, 1:]                         # reference level dropped


def _demean(matrix: np.ndarray, groups: np.ndarray) -> np.ndarray:
    _, inverse = np.unique(groups, return_inverse=True)
    sums = np.zeros((inverse.max() + 1, matrix.shape[1]))
    np.add.at(sums, inverse, matrix)
    sizes = np.bincount(inverse).astype(float)[:, None]
    return matrix - (sums / sizes)[inverse]


def _basis(matrix: np.ndarray) -> np.ndarray:
    if matrix.shape[1] == 0:
        return np.zeros((matrix.shape[0], 0))
    u, s, _ = np.linalg.svd(matrix, full_matrices=False)
    tol = max(matrix.shape) * np.finfo(float).eps * (s[0] if len(s) else 0.0)
    return u[:, s > max(tol, 1e-10 * (s[0] if len(s) else 0.0))]


class Projector:
    """Orthonormal bases of every model of one design (one row set)."""

    def __init__(self, design: Design, *, nested: bool, context_min: int = 5):
        self.design, self.nested = design, nested
        n = len(design)
        covariates = {"duration": design.duration[:, None] - design.duration.mean(),
                      "position": design.position[:, None] - design.position.mean()}
        blocks = {"label": _dummies(design.label), "condition": _dummies(design.condition),
                  "prev": _dummies(design.prev, context_min), "next": _dummies(design.next, context_min), **covariates}
        if nested:
            blocks["recording"] = _dummies(design.recording)
        self.blocks = blocks
        self.free = {"unit": len(set(design.unit)) - 1, "recording": len(set(design.recording)) - len(set(design.unit)),
                     **{name: block.shape[1] for name, block in blocks.items() if name != "recording"}}
        self.n = n
        self.models: dict = {}

        def stack(names):
            parts = [blocks[name] for name in names if name in blocks and blocks[name].shape[1]]
            return np.concatenate(parts, axis=1) if parts else np.zeros((n, 0))

        others = [name for name in blocks if name != "recording"]
        absorb = design.recording if nested else design.unit
        # main model: absorb the finest unit level (recording when nested, which spans the speaker)
        self.models["main"] = ("absorb", absorb, _basis(_demean(stack(others), absorb)))
        for name in others:
            rest = [other for other in others if other != name]
            self.models[f"main-{name}"] = ("absorb", absorb, _basis(_demean(stack(rest), absorb)))
        if nested:
            # without the recording block: absorb the speaker; without both: intercept only
            self.models["main-recording"] = ("absorb", design.unit, _basis(_demean(stack(others), design.unit)))
            self.models["main-recording-unit"] = ("plain", None, _basis(np.concatenate([np.ones((n, 1)), stack(others)], axis=1)))
        else:
            self.models["main-unit"] = ("plain", None, _basis(np.concatenate([np.ones((n, 1)), stack(others)], axis=1)))
        cells = np.char.add(np.char.add(absorb, "\x1f"), design.label)      # nested inside the main model
        self.models["cells"] = ("absorb", cells, _basis(_demean(stack([o for o in others if o != "label"]), cells)))
        self.models["unit_only"] = ("absorb", design.unit, np.zeros((n, 0)))
        self.models["unit_label"] = ("absorb", design.unit, _basis(_demean(blocks["label"], design.unit)))
        self.group_count = {key: len(set(groups.tolist())) if kind == "absorb" else 0
                            for key, (kind, groups, _) in self.models.items()}

    def rank(self, model: str) -> int:
        kind, groups, basis = self.models[model]
        return (self.group_count[model] if kind == "absorb" else 0) + basis.shape[1]

    def rss(self, model: str, y: np.ndarray) -> np.ndarray:
        """Residual sum of squares of ``y`` (n,) or (n, m) under ``model``."""
        kind, groups, basis = self.models[model]
        Y = y[:, None] if y.ndim == 1 else y
        if kind == "absorb":
            Y = _demean(Y, groups)
        coef = basis.T @ Y
        out = np.sum(Y ** 2, axis=0) - np.sum(coef ** 2, axis=0)
        return np.maximum(out, 0.0) if y.ndim > 1 else max(float(out[0]), 0.0)


def _shares(projector: Projector, y: np.ndarray) -> dict:
    """Unique SS, rank increase, omega^2 of every block for one property vector."""
    n = projector.n
    total = float(np.sum((y - y.mean()) ** 2))
    rss_main = projector.rss("main", y)
    rank_main = projector.rank("main")
    df_res = n - rank_main
    out = {"n": n, "ss_total": total, "df_residual": df_res}
    if df_res < 2 or total <= 0:
        out["status"] = "INSUFFICIENT"
        out["reason"] = "no residual degrees of freedom" if df_res < 2 else "constant property"
        return out
    mse = rss_main / df_res
    blocks = {}
    nested = projector.nested
    for name in BLOCKS:
        if name == "unit":
            if nested:
                rss_without = projector.rss("main-recording-unit", y)
                rss_with = projector.rss("main-recording", y)
                df = projector.rank("main-recording") - projector.rank("main-recording-unit")
                ss = rss_without - rss_with
                # tested against the recording-within-speaker mean square (nested design)
                df_rec = rank_main - projector.rank("main-recording")
                ss_rec = rss_with - rss_main
                error = ss_rec / df_rec if df_rec > 0 else math.nan
                error = max(error, mse) if math.isfinite(error) else mse
            else:
                df = rank_main - projector.rank("main-unit")
                ss = projector.rss("main-unit", y) - rss_main
                error = mse
        elif name == "recording":
            if not nested:
                continue
            df = rank_main - projector.rank("main-recording")
            ss = projector.rss("main-recording", y) - rss_main
            error = mse
        else:
            if f"main-{name}" not in projector.models:
                continue
            df = rank_main - projector.rank(f"main-{name}")
            ss = projector.rss(f"main-{name}", y) - rss_main
            error = mse
        free = projector.free.get(name, 0)
        state = "NON_IDENTIFIABLE" if df <= 0 else "PARTIAL" if df < free else "IDENTIFIABLE"
        if free == 0:
            state = "NON_IDENTIFIABLE"                  # a single level: nothing varies
        blocks[name] = {"df": int(df), "free_levels": int(free), "identifiable": state, "ss": float(max(ss, 0.0)),
                        "omega2": float(max(ss - df * error, 0.0) / (total + mse)) if df > 0 else None}
    # interaction from replicated cells
    rss_cells = projector.rss("cells", y)
    df_int = projector.rank("cells") - rank_main
    if df_int > 0 and n - projector.rank("cells") >= 2:
        mse_cells = rss_cells / (n - projector.rank("cells"))
        ss_int = max(rss_main - rss_cells, 0.0)
        blocks["interaction"] = {"df": int(df_int), "identifiable": "IDENTIFIABLE", "ss": ss_int,
                                 "omega2": float(max(ss_int - df_int * mse_cells, 0.0) / (total + mse_cells))}
    else:
        blocks["interaction"] = {"df": max(int(df_int), 0), "identifiable": "NON_IDENTIFIABLE", "omega2": None,
                                 "reason": "no replicated unit x label cell beyond the main model"}
    # label share without duration / position / context / condition
    rss_u, rss_ul = projector.rss("unit_only", y), projector.rss("unit_label", y)
    df_l = projector.rank("unit_label") - projector.rank("unit_only")
    if df_l > 0 and n - projector.rank("unit_label") >= 2:
        mse_ul = rss_ul / (n - projector.rank("unit_label"))
        out["label_marginal"] = float(max(rss_u - rss_ul - df_l * mse_ul, 0.0) / (total + mse_ul))
    within = projector.rss("unit_only", y)
    out["within_unit_ss_fraction"] = within / total
    out["blocks"] = blocks
    out["mse"] = mse
    out["status"] = "ESTIMATED"
    return out


def _cached_projector(cache: dict | None, design: Design, rows: np.ndarray, nested: bool, context_min: int) -> Projector:
    key = (hashlib.sha1(np.packbits(rows).tobytes()).hexdigest(), len(rows), nested, context_min)
    if cache is not None and key in cache:
        return cache[key]
    projector = Projector(design.subset(np.flatnonzero(rows)), nested=nested, context_min=context_min)
    if cache is not None:
        cache[key] = projector
    return projector


def decompose(y: np.ndarray, present: np.ndarray, design: Design, *, mode: str = "source_recording",
              min_units: int = 12, min_unit_rows: int = 2, context_min: int = 5, bootstrap: int = 0,
              within_test: bool = False, test_bootstrap: int = 999, rng: np.random.Generator | None = None,
              cache: dict | None = None) -> dict:
    """Effect decomposition of one property (see the module docstring)."""
    if mode not in UNIT_LABEL:
        raise ValueError(f"mode must be one of {tuple(UNIT_LABEL)}")
    rng = rng or np.random.default_rng(0)
    y = np.asarray(y, dtype=float)
    rows = np.asarray(present, dtype=bool) & np.isfinite(y)
    # units with too few values carry no within-unit information
    counts = Counter(design.unit[rows].tolist())
    rows &= np.isin(design.unit, [u for u, c in counts.items() if c >= min_unit_rows])
    labels_all = Counter(design.label.tolist())
    labels_present = Counter(design.label[rows].tolist())
    coverage = {label: labels_present.get(label, 0) / count for label, count in sorted(labels_all.items())}
    values = [v for v in coverage.values() if v > 0]
    result = {"mode": mode, "unit_meaning": UNIT_LABEL[mode], "rows": int(rows.sum()), "rows_total": len(rows),
              "units": len(set(design.unit[rows].tolist())), "labels": len(labels_present),
              "label_coverage": coverage,
              "coverage_biased": bool(values and min(values) < 0.5 * max(values)) or any(v == 0 for v in coverage.values()),
              "missing_labels": sorted(label for label, v in coverage.items() if v == 0)}
    if result["units"] < min_units:
        result.update(status="INSUFFICIENT", reason=f"{result['units']} units with >= {min_unit_rows} values (< {min_units})")
        return result
    nested = mode == "confirmed_speaker"
    projector = _cached_projector(cache, design, rows, nested, context_min)
    sub = design.subset(np.flatnonzero(rows))
    yy = y[rows]
    result.update(_shares(projector, yy))
    if result["status"] != "ESTIMATED":
        return result
    if bootstrap:
        units = np.unique(sub.unit)
        index = {u: np.flatnonzero(sub.unit == u) for u in units}
        draws = {"unit": [], "label": [], "recording": []}
        for _ in range(bootstrap):
            chosen = rng.choice(units, len(units), replace=True)
            take = np.concatenate([index[u] for u in chosen])
            relabel = np.repeat([f"{u}#{i}" for i, u in enumerate(chosen)], [len(index[u]) for u in chosen])
            boot = sub.subset(take)
            boot.unit = relabel
            boot.recording = np.char.add(np.char.add(boot.recording, "#"), relabel) if nested else relabel
            try:
                shares = _shares(Projector(boot, nested=nested, context_min=context_min), yy[take])
            except np.linalg.LinAlgError:
                continue
            if shares.get("status") != "ESTIMATED":
                continue
            for name in draws:
                block = shares["blocks"].get(name)
                if block and block.get("omega2") is not None:
                    draws[name].append(block["omega2"])
        for name, values in draws.items():
            if name in result["blocks"] and len(values) >= max(20, bootstrap // 2):
                result["blocks"][name]["ci95"] = [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]
                result["blocks"][name]["bootstrap_used"] = len(values)
    if within_test:
        cluster = sub.unit
        test = neighbour_effect(yy, sub.label, sub.recording if nested else sub.unit,
                                {"duration": sub.duration, "position": sub.position}, clusters=cluster,
                                position=sub.position, bootstrap=test_bootstrap, effect_bootstrap=400 if bootstrap else 0,
                                min_clusters=min_units, rng=rng)
        result["within_unit_label_test"] = {k: test.get(k) for k in ("status", "reason", "p_value", "effect", "effect_ci95",
                                                                     "informative_clusters", "groups_used", "dropped_groups")}
    return result


def classify(result: dict, *, effect_size: float = EFFECT_SIZE, label_dependent: bool | None = None) -> str:
    """Type of a property from its decomposition (exploratory; see docs/ETAPA-D.md):

    INSUFFICIENT, DURATION_OR_CONTEXT, UNIT, LABEL, UNIT_AND_LABEL, BOUNDED_SMALL (no block above
    ``effect_size``), UNRESOLVED (intervals too wide to decide). ``UNIT`` means recording in the
    ``source_recording`` mode. ``label_dependent``: the within-unit label test passed the multiple-test
    correction (None: use the interval of the effect alone)."""
    if result.get("status") != "ESTIMATED":
        return "INSUFFICIENT"
    blocks = result["blocks"]
    unit = blocks.get("unit", {})
    unit_ci = unit.get("ci95") or [unit.get("omega2") or 0.0] * 2
    test = result.get("within_unit_label_test") or {}
    label_ci = test.get("effect_ci95") if test.get("status") == "TESTED" else None
    if label_ci is None:
        block = blocks.get("label", {})
        label_ci = block.get("ci95") or [block.get("omega2") or 0.0] * 2
    label_on = label_ci[0] >= effect_size and label_dependent is not False
    duration_context = max((blocks.get(name, {}).get("omega2") or 0.0) for name in ("duration", "prev", "next"))
    marginal = result.get("label_marginal") or 0.0
    adjusted = blocks.get("label", {}).get("omega2") or 0.0
    if marginal >= effect_size and adjusted < effect_size / 2 and duration_context >= effect_size:
        return "DURATION_OR_CONTEXT"
    if unit.get("identifiable") == "NON_IDENTIFIABLE":
        return "UNRESOLVED"
    if unit_ci[0] >= effect_size and label_on:
        return "UNIT_AND_LABEL"
    if unit_ci[0] >= effect_size and label_ci[1] < effect_size:
        return "UNIT"
    if label_on and unit_ci[1] < effect_size:
        return "LABEL"
    if unit_ci[1] < effect_size and label_ci[1] < effect_size:
        return "BOUNDED_SMALL"
    return "UNRESOLVED"


__all__ = ["EFFECT_SIZE", "BLOCKS", "UNIT_LABEL", "Design", "Projector", "decompose", "classify"]
