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
from collections import Counter, defaultdict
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
    #: DSR-23: physical identity of every row -- SHA-256 of the source PCM and of the segment PCM ("" unknown).
    #: The discovery / held-out split keeps rows sharing one of them on one side
    #: (:func:`phonolab.cancellation.split_design`)
    source_pcm: np.ndarray | None = None
    segment_pcm: np.ndarray | None = None

    def __post_init__(self):
        for name in ("source_pcm", "segment_pcm"):
            if getattr(self, name) is None:
                setattr(self, name, np.full(len(self.unit), ""))
        for name in ("unit", "label", "prev", "next", "condition", "recording", "segment_id", "source_pcm",
                     "segment_pcm"):
            setattr(self, name, np.asarray(getattr(self, name)).astype(str))
        self.duration = np.asarray(self.duration, dtype=float)
        self.position = np.asarray(self.position, dtype=float)

    def subset(self, rows: np.ndarray) -> "Design":
        return Design(*(getattr(self, name)[rows] for name in ("unit", "label", "duration", "position", "prev", "next",
                                                              "condition", "recording", "segment_id", "source_pcm",
                                                              "segment_pcm")))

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


_INVERSE: dict = {}


def _inverse(groups: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    key = id(groups)
    hit = _INVERSE.get(key)
    if hit is not None and hit[0] is groups:
        return hit[1], hit[2]
    _, inverse = np.unique(groups, return_inverse=True)
    sizes = np.bincount(inverse).astype(float)
    if len(_INVERSE) > 64:
        _INVERSE.clear()
    _INVERSE[key] = (groups, inverse, sizes)
    return inverse, sizes


def _demean(matrix: np.ndarray, groups: np.ndarray) -> np.ndarray:
    inverse, sizes = _inverse(groups)
    if matrix.shape[1] == 1:
        means = np.bincount(inverse, weights=matrix[:, 0]) / sizes
        return matrix - means[inverse][:, None]
    sums = np.zeros((len(sizes), matrix.shape[1]))
    np.add.at(sums, inverse, matrix)
    return matrix - (sums / sizes[:, None])[inverse]


def _orthonormal(matrix: np.ndarray, relative: float) -> np.ndarray:
    gram = matrix.T @ matrix
    w, v = np.linalg.eigh(gram)
    good = w > relative * max(float(w[-1]), 0.0)
    return matrix @ (v[:, good] / np.sqrt(w[good]))


def _basis(matrix: np.ndarray) -> np.ndarray:
    """Orthonormal basis of the column space (rank revealed on the normalised Gram matrix, then a second
    Gram pass that restores orthonormality to rounding precision -- CholeskyQR2-like)."""
    if matrix.shape[1] == 0:
        return np.zeros((matrix.shape[0], 0))
    norms = np.sqrt(np.sum(matrix ** 2, axis=0))
    keep = norms > 1e-12 * max(float(norms.max()), 1e-300)
    if not keep.any():
        return np.zeros((matrix.shape[0], 0))
    q = _orthonormal(matrix[:, keep] / norms[keep], 1e-10)
    return _orthonormal(q, 1e-6) if q.shape[1] else q


class _Models(dict):
    """Model bases built on first use (a bootstrap replicate needs only a few of them)."""

    def __init__(self, builders: dict):
        super().__init__()
        self.builders = builders

    def __contains__(self, key) -> bool:
        return key in self.builders

    def __missing__(self, key):
        value = self.builders[key]()
        self[key] = value
        return value


class Projector:
    """Orthonormal bases of every model of one design (one row set), built lazily."""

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

        def stack(names):
            parts = [blocks[name] for name in names if name in blocks and blocks[name].shape[1]]
            return np.concatenate(parts, axis=1) if parts else np.zeros((n, 0))

        def absorbed(groups, names):
            return lambda: ("absorb", groups, _basis(_demean(stack(names), groups)))

        def plain(names):
            return lambda: ("plain", None, _basis(np.concatenate([np.ones((n, 1)), stack(names)], axis=1)))

        others = [name for name in blocks if name != "recording"]
        absorb = design.recording if nested else design.unit
        # main model: absorb the finest unit level (recording when nested, which spans the speaker)
        builders = {"main": absorbed(absorb, others)}
        for name in others:
            builders[f"main-{name}"] = absorbed(absorb, [other for other in others if other != name])
        if nested:
            # without the recording block: absorb the speaker; without both: intercept only
            builders["main-recording"] = absorbed(design.unit, others)
            builders["main-recording-unit"] = plain(others)
        else:
            builders["main-unit"] = plain(others)
        cells = np.char.add(np.char.add(absorb, "\x1f"), design.label)      # nested inside the main model
        builders["cells"] = absorbed(cells, [o for o in others if o != "label"])
        builders["unit_only"] = lambda: ("absorb", design.unit, np.zeros((n, 0)))
        builders["unit_label"] = absorbed(design.unit, ["label"])
        builders["label_only"] = plain(["label"])
        self.models = _Models(builders)
        self._groups = {"absorb": absorb, "cells": cells, "unit": design.unit}
        self._group_count: dict = {}

    def group_count(self, groups) -> int:
        key = id(groups)
        if key not in self._group_count:
            self._group_count[key] = len(set(groups.tolist()))
        return self._group_count[key]

    def rank(self, model: str) -> int:
        kind, groups, basis = self.models[model]
        return (self.group_count(groups) if kind == "absorb" else 0) + basis.shape[1]

    def rss(self, model: str, y: np.ndarray) -> np.ndarray:
        """Residual sum of squares of ``y`` (n,) or (n, m) under ``model``."""
        kind, groups, basis = self.models[model]
        Y = y[:, None] if y.ndim == 1 else y
        if kind == "absorb":
            Y = _demean(Y, groups)
        coef = basis.T @ Y
        out = np.sum(Y ** 2, axis=0) - np.sum(coef ** 2, axis=0)
        return np.maximum(out, 0.0) if y.ndim > 1 else max(float(out[0]), 0.0)


def _shares(projector: Projector, y: np.ndarray, only: tuple | None = None) -> dict:
    """Unique SS, rank increase, omega^2 of every block for one property vector (``only``: these blocks,
    no interaction -- the bootstrap replicates)."""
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
        if only is not None and name not in only:
            continue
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
    if nested and "unit" in blocks and "recording" in blocks:
        _components(projector, blocks, mse, total)
    # interaction from replicated cells (skipped in bootstrap replicates)
    if only is None:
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
        # unit share after the label only: includes unit effects mediated by duration / position / context
        # (a speaking-rate factor reaches time measurements through the duration); speaker + recording together
        df_u = projector.rank("unit_label") - projector.rank("label_only")
        if df_u > 0:
            out["unit_marginal"] = float(max(projector.rss("label_only", y) - rss_ul - df_u * mse_ul, 0.0) / (total + mse_ul))
    within = projector.rss("unit_only", y)
    out["within_unit_ss_fraction"] = within / total
    # target of the cancellation search: the larger of the adjusted and the marginal unit share
    out["unit_total"] = max(blocks.get("unit", {}).get("omega2") or 0.0, out.get("unit_marginal") or 0.0)
    out["blocks"] = blocks
    out["mse"] = mse
    out["status"] = "ESTIMATED"
    return out


def _components(projector: Projector, blocks: dict, mse: float, total: float) -> None:
    """Variance components of the nested random speaker / recording levels (ANOVA estimators with the
    unbalanced coefficients of Searle, Casella & McCulloch 1992, ch. 3-4), as shares of the total variance.

    With few recordings per speaker the fixed-effect omega^2 of the recording block only sees the
    *within-speaker* part of the channel variance; ``component_share`` estimates the whole recording-level
    variance and the speaker-level variance beyond it."""
    design = projector.design
    n = projector.n
    rec_sizes = Counter(design.recording.tolist())
    by_speaker = defaultdict(list)
    for recording, size in rec_sizes.items():
        speaker = design.unit[np.flatnonzero(design.recording == recording)[0]]
        by_speaker[speaker].append(size)
    speakers, recordings = len(by_speaker), len(rec_sizes)
    n_s = {s: sum(sizes) for s, sizes in by_speaker.items()}
    within = sum(sum(x * x for x in sizes) / n_s[s] for s, sizes in by_speaker.items())
    all_rec = sum(x * x for x in rec_sizes.values()) / n
    df_rec, df_spk = recordings - speakers, speakers - 1
    rec, spk = blocks["recording"], blocks["unit"]
    var_total = total / max(n - 1, 1)
    sigma_rec = 0.0
    if df_rec > 0 and rec["df"] > 0:
        k_rec = (n - within) / df_rec
        sigma_rec = max((rec["ss"] / rec["df"] - mse) / k_rec, 0.0) if k_rec > 0 else 0.0
        rec["component_share"] = float(sigma_rec / var_total) if var_total > 0 else None
    else:
        rec["component_share"] = None
    if df_spk > 0 and spk["df"] > 0:
        k_spk = (n - sum(v * v for v in n_s.values()) / n) / df_spk
        k_rec_in_spk = (within - all_rec) / df_spk
        sigma_spk = max((spk["ss"] / spk["df"] - mse - k_rec_in_spk * sigma_rec) / k_spk, 0.0) if k_spk > 0 else 0.0
        spk["component_share"] = float(sigma_spk / var_total) if var_total > 0 else None
    else:
        spk["component_share"] = None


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
              cache: dict | None = None, population: np.ndarray | None = None,
              effect_bootstrap: int | None = None) -> dict:
    """Effect decomposition of one property (see the module docstring).

    ``population``: the eligible rows of the subset analysed (e.g. the discovery or the held-out units);
    the per-label coverage is PRESENT rows / eligible rows *of that population* (default: every row).
    ``effect_bootstrap``: replicates of the within-unit label effect's interval (default 400 when
    ``bootstrap`` is set, else 0)."""
    if mode not in UNIT_LABEL:
        raise ValueError(f"mode must be one of {tuple(UNIT_LABEL)}")
    rng = rng or np.random.default_rng(0)
    y = np.asarray(y, dtype=float)
    pop = np.ones(len(y), dtype=bool) if population is None else np.asarray(population, dtype=bool)
    rows = np.asarray(present, dtype=bool) & np.isfinite(y) & pop
    # units with too few values carry no within-unit information
    counts = Counter(design.unit[rows].tolist())
    rows &= np.isin(design.unit, [u for u, c in counts.items() if c >= min_unit_rows])
    labels_all = Counter(design.label[pop].tolist())
    labels_present = Counter(design.label[rows].tolist())
    coverage = {label: labels_present.get(label, 0) / count for label, count in sorted(labels_all.items())}
    values = [v for v in coverage.values() if v > 0]
    result = {"mode": mode, "unit_meaning": UNIT_LABEL[mode], "rows": int(rows.sum()), "rows_total": len(rows),
              "rows_population": int(pop.sum()),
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
        draws = {"unit": [], "label": [], "recording": [], "unit_marginal": [], "unit_total": []}
        for _ in range(bootstrap):
            chosen = rng.choice(units, len(units), replace=True)
            take = np.concatenate([index[u] for u in chosen])
            relabel = np.repeat([f"{u}#{i}" for i, u in enumerate(chosen)], [len(index[u]) for u in chosen])
            boot = sub.subset(take)
            boot.unit = relabel
            boot.recording = np.char.add(np.char.add(boot.recording, "#"), relabel) if nested else relabel
            try:
                shares = _shares(Projector(boot, nested=nested, context_min=context_min), yy[take],
                                 only=("unit", "label", "recording"))
            except np.linalg.LinAlgError:
                continue
            if shares.get("status") != "ESTIMATED":
                continue
            for name in draws:
                block = shares["blocks"].get(name)
                if block and block.get("omega2") is not None:
                    draws[name].append(block["omega2"])
            for name in ("unit_marginal", "unit_total"):
                if shares.get(name) is not None:
                    draws[name].append(shares[name])
        for name in ("unit_marginal", "unit_total"):
            values = draws.pop(name)
            if name in result and len(values) >= max(20, bootstrap // 2):
                result[f"{name}_ci95"] = [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]
        for name, values in draws.items():
            if name in result["blocks"] and len(values) >= max(20, bootstrap // 2):
                result["blocks"][name]["ci95"] = [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]
                result["blocks"][name]["bootstrap_used"] = len(values)
    if within_test:
        cluster = sub.unit
        test = neighbour_effect(yy, sub.label, sub.recording if nested else sub.unit,
                                {"duration": sub.duration, "position": sub.position}, clusters=cluster,
                                position=sub.position, bootstrap=test_bootstrap, effect_bootstrap=(400 if bootstrap else 0) if effect_bootstrap is None else effect_bootstrap,
                                min_clusters=min_units, rng=rng)
        result["within_unit_label_test"] = {k: test.get(k) for k in ("status", "reason", "p_value", "effect", "effect_ci95",
                                                                     "informative_clusters", "groups_used", "dropped_groups")}
    return result


def classify(result: dict, *, effect_size: float = EFFECT_SIZE, label_dependent: bool | None = None) -> str:
    """Type of a property from its decomposition (exploratory; see docs/ETAPA-D.md):

    INSUFFICIENT, INSUFFICIENT_EVIDENCE (an interval needed by the decision is missing: a point estimate is
    never used in its place), DURATION_OR_CONTEXT, UNIT, LABEL, UNIT_AND_LABEL, BOUNDED_SMALL (no block above
    ``effect_size``), UNRESOLVED (intervals too wide to decide). ``UNIT`` means recording in the
    ``source_recording`` mode. ``label_dependent``: the within-unit label test passed the multiple-test
    correction (None: use the interval of the effect alone)."""
    if result.get("status") != "ESTIMATED":
        return "INSUFFICIENT"
    blocks = result["blocks"]
    unit = blocks.get("unit", {})
    if unit.get("identifiable") == "NON_IDENTIFIABLE":
        return "UNRESOLVED"
    unit_ci = unit.get("ci95")
    test = result.get("within_unit_label_test") or {}
    label_ci = test.get("effect_ci95") if test.get("status") == "TESTED" else None
    if label_ci is None:
        label_ci = blocks.get("label", {}).get("ci95")
    if unit_ci is None or label_ci is None:
        return "INSUFFICIENT_EVIDENCE"
    label_on = label_ci[0] >= effect_size and label_dependent is not False
    duration_context = max((blocks.get(name, {}).get("omega2") or 0.0) for name in ("duration", "prev", "next"))
    marginal = result.get("label_marginal") or 0.0
    adjusted = blocks.get("label", {}).get("omega2") or 0.0
    if marginal >= effect_size and adjusted < effect_size / 2 and duration_context >= effect_size:
        return "DURATION_OR_CONTEXT"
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
