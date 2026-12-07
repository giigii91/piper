"""Etapa D: căutarea automată a relațiilor care reduc efectul unității și păstrează diferențele dintre foneme.

Base properties come from :func:`phonolab.events.segment_features` (every component without an upper rank,
dynamic pair relations, physically matched cross-resolution correspondences, bands, ...) -- never deleted:
a property dominated by the unit may take part in a relation that cancels it. Candidate relations are the
typed expressions of :mod:`phonolab.grammar` (units, scales and domains checked; no fixed rank or band span;
equivalent expressions removed; uncertainty propagated, rows with a denominator indistinguishable from zero
UNMEASURABLE, relations whose measurement variance reaches their total variance UNMEASURABLE). Fitted
coefficients (``lambda`` of ``log b - lambda log a`` and ``b - lambda a``: the slope of the unit effects of
``b`` on those of ``a``; medians of interactions) use the *discovery* units only.

Scoring (scale-free shares of :mod:`phonolab.decompose`): ``U`` = unit share (``unit_total``: the larger of
the share adjusted for duration / position / context and the share after the label only, so that a unit
effect mediated by the duration -- a speaking-rate factor -- still counts), ``P`` = label share.
``gain = min(U_inputs) - U_relation``, ``retention = P_relation / max(P_inputs)``. A relation whose label
share falls under ``effect_size`` is a **collapse** (a constant-like formula that removes the phonetic
differences together with the unit), never a result.

Protocol against selection bias: the TRAIN units are split once, deterministically by unit id, into
*discovery* and *held-out* units. Relations are generated, fitted (lambda) and ranked on discovery only;
the selected ones are re-estimated on held-out units with bootstrap intervals over units and the
within-unit label test of C3 (Benjamini-Hochberg over the evaluated relations). VALIDATION is never used.
Both in discovery and on held-out units a relation is compared with its inputs on exactly the relation's
own eligible rows (the same observations). Discovery scores are computed on the raw
values *and* on their rank-normal scores: a relation whose reduction or label share exists only on the raw
values (a few extreme values, e.g. a ratio of differences with a denominator near zero) is
``OUTLIER_DRIVEN`` and is not selected. ``REDUCES_UNIT_EFFECT_HELD_OUT`` requires
the upper 95% bound of the relation's unit share to lie below the lower bound of every input's (separate
bootstraps: a conservative non-overlap rule), the within-unit label test to pass BH and its lower bound to
reach ``effect_size``. Every status is exploratory (UNVERIFIED corpus): it is not an accepted invariant.
"""

from __future__ import annotations

import hashlib
import math
import numpy as np
from scipy.stats import norm, rankdata

from .decompose import EFFECT_SIZE, Design, decompose


def split_units(units, held_out_fraction: float = 1 / 3, salt: str = "stage-d") -> tuple[set, set]:
    """Deterministic split of unit ids (hash), independent of their order and of any result."""
    discovery, held = set(), set()
    for unit in sorted(set(units)):
        h = int(hashlib.sha256(f"{salt}:{unit}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
        (held if h < held_out_fraction else discovery).add(unit)
    return discovery, held


from .grammar import ambiguity, evaluate as _evaluate_typed, extreme_audit, fingerprint, generate, stability  # noqa: E402


def evaluate(relation: dict, columns: dict, duration: np.ndarray, lam: float | None = None, **kwargs):
    """Values and PRESENT mask of one relation (see :func:`phonolab.grammar.evaluate`)."""
    if "medians" not in kwargs and relation.get("medians") is not None:
        kwargs["medians"] = relation["medians"]
    return _evaluate_typed(relation, columns, duration, lam, **kwargs)


def cancelled_inputs(relation: dict) -> list[str]:
    """Inputs whose unit effect the relation is meant to cancel (denominators of rates are context)."""
    if relation["op"] == "relrate":
        return relation["inputs"][0::2]
    if relation["op"] == "ratio":
        return relation["inputs"][1:]
    return list(relation["inputs"])


def _unit_effects(y: np.ndarray, present: np.ndarray, design: Design) -> dict:
    """Unit effects of ``y`` after the label effect (least squares, unit + label dummies)."""
    rows = np.flatnonzero(present)
    if len(rows) < 5:
        return {}
    units, ui = np.unique(design.unit[rows], return_inverse=True)
    labels, li = np.unique(design.label[rows], return_inverse=True)
    X = np.zeros((len(rows), len(units) + len(labels) - 1))
    X[np.arange(len(rows)), ui] = 1
    if len(labels) > 1:
        mask = li > 0
        X[np.flatnonzero(mask), len(units) + li[mask] - 1] = 1
    coef = np.linalg.lstsq(X, y[rows], rcond=None)[0]
    return dict(zip(units.tolist(), coef[:len(units)]))


def fit_lambda(columns: dict, relation: dict, design: Design, mask: np.ndarray | None = None) -> float:
    """Slope of the unit effects of ``log b`` on those of ``log a`` (``power``) or of ``b`` on ``a``
    (``lin``), rows in ``mask`` only (discovery units)."""
    a, b = relation["inputs"]
    linear = relation["op"] == "lin"
    with np.errstate(invalid="ignore"):
        present = columns[a][1] & columns[b][1] & np.isfinite(columns[a][0]) & np.isfinite(columns[b][0])
        if not linear:
            present = present & (columns[a][0] > 0) & (columns[b][0] > 0)
    if mask is not None:
        present = present & mask
    transform = (lambda x: x) if linear else np.log  # noqa: E731
    ua = _unit_effects(transform(np.where(present, columns[a][0], 1.0)), present, design)
    ub = _unit_effects(transform(np.where(present, columns[b][0], 1.0)), present, design)
    common = sorted(set(ua) & set(ub))
    if len(common) < 5:
        return 1.0
    xa, xb = np.array([ua[u] for u in common]), np.array([ub[u] for u in common])
    va = np.var(xa)
    return float(np.cov(xa, xb, bias=True)[0, 1] / va) if va > 0 else 1.0


def _shares(result: dict) -> tuple[float, float]:
    if result.get("status") != "ESTIMATED":
        return math.nan, math.nan
    return result["unit_total"], (result["blocks"].get("label", {}).get("omega2") or 0.0)


def rank_normal(values: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """Rank-based inverse normal scores of ``values[rows]`` (Blom); other entries NaN. Insensitive to the
    heavy tails a ratio of differences produces when its denominator nears zero."""
    out = np.full(len(values), np.nan)
    idx = np.flatnonzero(rows)
    if len(idx):
        ranks = rankdata(values[idx])
        out[idx] = norm.ppf((ranks - 0.375) / (len(idx) + 0.25))
    return out


def _both(values, present, design, mask, mode, min_units, cache):
    """(unit, label) shares on the raw values and on their rank-normal scores (rows ``present & mask``)."""
    rows = present & mask
    raw = _shares(decompose(values, rows, design, mode=mode, min_units=min_units, cache=cache))
    ranked = _shares(decompose(rank_normal(values, rows), rows, design, mode=mode, min_units=min_units, cache=cache))
    return raw, ranked


def fit_coefficients(relation: dict, columns: dict, design: Design, mask: np.ndarray) -> dict:
    """Coefficients of a relation fitted on the rows in ``mask`` (discovery units only)."""
    out = {"lambda": None, "medians": None}
    if relation["op"] in ("power", "lin"):
        out["lambda"] = fit_lambda(columns, relation, design, mask)
    elif relation["op"] == "interaction":
        medians = []
        for name in relation["inputs"]:
            values, present = columns[name]
            take = present & mask & np.isfinite(values)
            medians.append(float(np.median(values[take])) if take.any() else 0.0)
        out["medians"] = medians
    return out


def discover(columns: dict, design: Design, relations: list[dict], *, discovery: set, mode: str = "source_recording",
             effect_size: float = EFFECT_SIZE, min_units: int = 12, progress=None) -> list[dict]:
    """Point scores of every relation on the discovery units only (no interval: ranking, not inference).

    The relation and its inputs are decomposed on exactly the relation's eligible discovery rows, on the raw
    values and on their rank-normal scores; a relation is a CANDIDATE only if it reduces the unit share and
    keeps the label share on both (``OUTLIER_DRIVEN`` / ``RANK_ONLY`` otherwise, with the extreme audit).
    A relation whose propagated measurement variance reaches its total variance is ``UNMEASURABLE``."""
    in_disc = np.isin(design.unit, list(discovery))
    cache: dict = {}

    def judge(u_r, p_r, u_in, p_in):
        gain = min(u_in) - u_r
        status = "COLLAPSE" if p_r < effect_size else "CANDIDATE" if gain > 0 else "NO_REDUCTION"
        return gain, status

    scored = []
    for index, relation in enumerate(relations):
        coefficients = fit_coefficients(relation, columns, design, in_disc)
        lam = coefficients["lambda"]
        values, present, extra = evaluate(relation, columns, design.duration, lam, medians=coefficients["medians"],
                                          with_uncertainty=True)
        rows = present & in_disc
        chosen = values[rows]
        base = {**relation, **coefficients, "rows": int(len(chosen))}
        numeric = stability(values, present, extra, in_disc)
        base["stability"] = numeric
        base["fingerprint"] = fingerprint(values, rows)
        if len(chosen) and np.ptp(chosen) <= 1e-12 * max(1.0, float(np.max(np.abs(chosen)))):
            scored.append({**base, "status": "CONSTANT"})
            continue
        if numeric.get("status") == "UNMEASURABLE":
            scored.append({**base, "status": "UNMEASURABLE", "reason": "measurement variance >= total variance"})
            continue
        (u_r, p_r), (ur_r, pr_r) = _both(values, present, design, in_disc, mode, min_units, cache)
        inputs = [_both(columns[name][0], present, design, in_disc, mode, min_units, cache) for name in cancelled_inputs(relation)]
        u_in = [raw[0] for raw, _ in inputs if math.isfinite(raw[0])]
        p_in = [raw[1] for raw, _ in inputs if math.isfinite(raw[1])]
        ur_in = [ranked[0] for _, ranked in inputs if math.isfinite(ranked[0])]
        pr_in = [ranked[1] for _, ranked in inputs if math.isfinite(ranked[1])]
        if not math.isfinite(u_r) or not u_in or not math.isfinite(ur_r) or not ur_in:
            scored.append({**base, "status": "INSUFFICIENT"})
            continue
        gain, status = judge(u_r, p_r, u_in, p_in)
        gain_rank, status_rank = judge(ur_r, pr_r, ur_in, pr_in)
        reason = None
        if status == "CANDIDATE" and status_rank != "CANDIDATE":
            status, reason = "OUTLIER_DRIVEN", "reduction / label share present on the raw values only"
        elif status != "CANDIDATE" and status_rank == "CANDIDATE":
            status, reason = "RANK_ONLY", "reduction / label share present on the rank-normal scores only"
        audit = extreme_audit(values, present, extra, in_disc, ambiguity(relation, columns))
        retention = p_r / max(p_in) if p_in and max(p_in) > 0 else math.nan
        scored.append({**base, "unit_share": u_r, "label_share": p_r, "inputs_unit_share": u_in,
                       "inputs_label_share": p_in, "gain": gain, "retention": retention, "status": status,
                       "reason": reason, "rank_unit_share": ur_r, "rank_label_share": pr_r, "rank_gain": gain_rank,
                       "rank_status": status_rank, "extremes": audit})
        if progress and index % 200 == 0:
            progress(index, len(relations))
    return scored


def select(scored: list[dict], top: int) -> list[dict]:
    """Best candidates by label share minus unit share (discovery scores only)."""
    candidates = [s for s in scored if s["status"] == "CANDIDATE"]
    key = lambda s: (-min(s["label_share"] - s["unit_share"], s["rank_label_share"] - s["rank_unit_share"]), s["name"])  # noqa: E731
    return sorted(candidates, key=key)[:top]


def search(columns: dict, design: Design, relations: list[dict], *, discovery: set, held_out: set,
           mode: str = "source_recording", top: int = 40, effect_size: float = EFFECT_SIZE, bootstrap: int = 200,
           test_bootstrap: int = 999, min_units: int = 12, rng: np.random.Generator | None = None,
           progress=None, scored: list[dict] | None = None) -> dict:
    """Discovery ranking (or the given ``scored``) and held-out confirmation (see the module docstring)."""
    if scored is None:
        scored = discover(columns, design, relations, discovery=discovery, mode=mode, effect_size=effect_size,
                          min_units=min_units, progress=progress)
    selected = select(scored, top)
    out = confirm(columns, design, selected, held_out=held_out, mode=mode, effect_size=effect_size, bootstrap=bootstrap,
                  test_bootstrap=test_bootstrap, min_units=min_units, rng=rng)
    out["summary"].update({"relations": len(relations), "discovery_units": len(discovery),
                           "by_status_discovery": {s: sum(1 for x in scored if x["status"] == s)
                                                   for s in sorted({x["status"] for x in scored})}})
    out["discovery"] = scored
    return out


def confirm(columns: dict, design: Design, selected: list[dict], *, held_out: set, mode: str = "source_recording",
            effect_size: float = EFFECT_SIZE, bootstrap: int = 200, test_bootstrap: int = 999, min_units: int = 12,
            rng: np.random.Generator | None = None, independence: str = "INDEPENDENT") -> dict:
    """Re-estimation of the selected relations on the held-out units (intervals, within-unit test, BH)."""
    rng = rng or np.random.default_rng(0)
    in_held = np.isin(design.unit, list(held_out))
    cache: dict = {}
    evaluated = []
    p_values = []
    for item in selected:
        values, present, extra = evaluate(item, columns, design.duration, item.get("lambda"), medians=item.get("medians"),
                                          with_uncertainty=True)
        result = decompose(values, present & in_held, design, mode=mode, min_units=min_units, bootstrap=bootstrap,
                           within_test=True, test_bootstrap=test_bootstrap, rng=rng)
        u_r, p_r = _shares(result)
        entry = {k: item.get(k) for k in ("name", "op", "inputs", "family", "lambda", "medians")}
        entry["held_out_stability"] = stability(values, present, extra, in_held)
        entry["discovery"] = {k: item.get(k) for k in ("unit_share", "label_share", "gain", "retention", "rank_unit_share",
                                                       "rank_label_share", "rank_gain", "rows")}
        if result.get("status") != "ESTIMATED":
            entry.update(held_out={"status": result.get("status"), "reason": result.get("reason")}, status="INSUFFICIENT")
            evaluated.append(entry)
            continue
        inputs = []
        for name in cancelled_inputs(item):
            # the inputs on exactly the relation's held-out rows (paired comparison)
            r_in = decompose(columns[name][0], present & in_held, design, mode=mode, min_units=min_units,
                             bootstrap=bootstrap, rng=rng, cache=cache)
            inputs.append(r_in)
        label_block = result["blocks"]["label"]
        rows = present & in_held
        rank_result = decompose(rank_normal(values, rows), rows, design, mode=mode, min_units=min_units, cache=cache)
        rank_u, rank_p = _shares(rank_result)
        u_inputs = [r["unit_total"] for r in inputs if r.get("status") == "ESTIMATED"]
        test = result.get("within_unit_label_test") or {}
        entry["held_out"] = {"rows": result["rows"], "units": result["units"], "unit_share": u_r,
                             "unit_share_ci95": result.get("unit_total_ci95"), "label_share": p_r,
                             "label_share_ci95": label_block.get("ci95"), "inputs_unit_share": u_inputs,
                             "inputs_unit_share_ci95": [r.get("unit_total_ci95") for r in inputs if r.get("status") == "ESTIMATED"],
                             "unit_share_adjusted": result["blocks"]["unit"].get("omega2"),
                             "unit_share_marginal": result.get("unit_marginal"),
                             "duration_share": (result["blocks"].get("duration") or {}).get("omega2"),
                             "rank_unit_share": rank_u, "rank_label_share": rank_p,
                             "gain": (min(u_inputs) - u_r) if u_inputs else None,
                             "within_unit_label_effect": test.get("effect"), "within_unit_label_ci95": test.get("effect_ci95"),
                             "within_unit_label_p": test.get("p_value"), "label_coverage_biased": result.get("coverage_biased")}
        p_values.append(test.get("p_value") if test.get("status") == "TESTED" else math.nan)
        evaluated.append(entry)
    # BH over the evaluated relations
    finite = [i for i, p in enumerate(p_values) if p is not None and math.isfinite(p)]
    passed = set()
    if finite:
        order = sorted(finite, key=lambda i: p_values[i])
        m = len(order)
        k_max = max((rank for rank, i in enumerate(order, 1) if p_values[i] <= 0.05 * rank / m), default=0)
        passed = set(order[:k_max])
    j = 0
    for entry in evaluated:
        if "status" in entry:
            continue
        held = entry["held_out"]
        unit_hi = (held["unit_share_ci95"] or [held["unit_share"]] * 2)[1]
        inputs_lo = [ci[0] for ci in held["inputs_unit_share_ci95"] if ci]
        label_lo = (held["within_unit_label_ci95"] or [0.0, 0.0])[0]
        label_ok = j in passed and label_lo >= effect_size
        if held["label_share"] < effect_size and not label_ok:
            entry["status"] = "COLLAPSE_HELD_OUT"
        elif label_ok and inputs_lo and unit_hi < min(inputs_lo):
            entry["status"] = "REDUCES_UNIT_EFFECT_HELD_OUT"
        elif label_ok and held["gain"] is not None and held["gain"] > 0:
            entry["status"] = "REDUCTION_NOT_SEPARATED_FROM_UNCERTAINTY"
        else:
            entry["status"] = "NOT_CONFIRMED"
        entry["within_unit_label_bh"] = j in passed
        j += 1
    summary = {"held_out_units": len(held_out), "selected": len(selected), "held_out_independence": independence,
               "by_status_held_out": {s: sum(1 for x in evaluated if x["status"] == s) for s in sorted({x["status"] for x in evaluated})}}
    return {"summary": summary, "evaluated": evaluated}


__all__ = ["split_units", "generate", "evaluate", "cancelled_inputs", "fit_lambda", "fit_coefficients", "discover", "select",
           "confirm", "search"]
