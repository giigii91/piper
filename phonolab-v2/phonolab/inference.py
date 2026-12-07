"""Etapa D3: inferența pereche pe unități independente pentru o relație și intrările ei.

Why a *paired* bootstrap: the held-out verdict of D2 compared the 95% interval of the relation's unit share
with the intervals of its inputs computed in *separate* bootstraps (a marginal non-overlap rule). Relation
and inputs are measured on the same segments of the same units, so their estimation errors are strongly
correlated; separate intervals ignore that correlation (too conservative for a large reduction, and blind to
which units drive it). Here every replicate draws one multiset of units, and the relation and *every* input
are re-decomposed on exactly the same resampled rows (one projector per replicate, shared by all columns).

Inference for ``Delta = min_k U_k - U_rel``: ``min`` is not a smooth function where two inputs have nearly
equal shares, and the percentile bootstrap of a minimum is then unreliable. The decision uses the
**intersection-union test** (Berger 1982): ``H0: exists k with U_k <= U_rel`` is rejected only when *every*
one-sided test ``U_k - U_rel <= 0`` is rejected at level ``alpha`` -- valid at level ``alpha`` without any
multiplicity correction across ``k`` and whatever the dependence between the inputs, including identical or
nearly identical inputs. Its p-value is ``max_k p_k``; ``p_k`` is the bootstrap percentile p-value
``(1 + #{d_k* <= 0}) / (B_valid + 1)``. The percentile interval of ``Delta`` is reported as a description
only. Multiple relations: Benjamini-Hochberg over the IUT p-values.

Artificial reductions (requirement 23): adding residual noise to a property lowers its unit share *and* its
label share by the same factor. The dimensionless index ``phi = U / (U + P)`` -- the unit's fraction of the
systematic (unit + label) variance -- is unchanged by added noise and by any change of scale, and falls only
when the unit part is really removed (or the label part really grows). A reduction is ``TRUE_UNIT_REMOVAL``
only if ``Delta`` *and* ``phi_k - phi_rel`` (every k, IUT) are significant; otherwise it is
``ARTIFICIAL_RESIDUAL_INFLATION`` (residual share up, label retained), ``JOINT_REMOVAL`` (the label part is
lost too), ``SCALE_ONLY`` (an identical decomposition) or ``UNDECIDED``. Residual variance is the model's
mean square error, never ``1 - sum(omega^2)``.

Rank robustness (requirement 32): the same replicates are evaluated on the rank-normal scores of every
column (computed once on the held-out rows); raw and rank conclusions are reported with their differences.
"""

from __future__ import annotations

import math
from collections import Counter

import numpy as np

from .decompose import EFFECT_SIZE, Design, Projector, _shares
from scipy.stats import norm, rankdata, t as t_dist, theilslopes

ALPHA = 0.05
#: valid replicates required for an interval (else INSUFFICIENT_EVIDENCE)
MIN_VALID_FRACTION = 0.5


def rank_normal(values: np.ndarray) -> np.ndarray:
    ranks = rankdata(values)
    return norm.ppf((ranks - 0.375) / (len(values) + 0.25))


def _eligible(present: np.ndarray, design: Design, min_unit_rows: int = 2) -> np.ndarray:
    counts = Counter(design.unit[present].tolist())
    return present & np.isin(design.unit, [u for u, c in counts.items() if c >= min_unit_rows])


def _point(share: dict) -> dict:
    """Unit / label shares, phi, residual share of one ``_shares`` result."""
    if share.get("status") != "ESTIMATED":
        return {"status": share.get("status"), "reason": share.get("reason")}
    u = share["unit_total"]
    p = (share["blocks"].get("label") or {}).get("omega2") or 0.0
    var_total = share["ss_total"] / max(share["n"] - 1, 1)
    return {"status": "ESTIMATED", "unit": u, "label": p, "phi": (u / (u + p)) if u + p > 0 else math.nan,
            "residual": share["mse"] / var_total if var_total > 0 else math.nan}


def variance_profile(y: np.ndarray, sub: Design, share: dict) -> dict:
    """Variance diagnostics of one column (requirement 23), every quantity dimensionless or labelled with its
    unit; ``share`` is the full ``_shares`` result on the same rows."""
    if share.get("status") != "ESTIMATED":
        return {"status": share.get("status")}
    blocks = share["blocks"]
    n = share["n"]
    total = share["ss_total"]
    labels, li = np.unique(sub.label, return_inverse=True)
    means = np.bincount(li, weights=y) / np.bincount(li)
    within = float(np.sum((y - means[li]) ** 2))
    var_total = total / max(n - 1, 1)
    residual = share["mse"] / var_total if var_total > 0 else math.nan
    label = (blocks.get("label") or {}).get("omega2")
    # per-class stability: share of the label's own variance explained by the unit (eta^2 within the label)
    per_class = []
    for k in range(len(labels)):
        rows = li == k
        yl, ul = y[rows], sub.unit[rows]
        if len(set(ul.tolist())) < 3 or rows.sum() < 6:
            continue
        uu, ui = np.unique(ul, return_inverse=True)
        um = np.bincount(ui, weights=yl) / np.bincount(ui)
        ss = float(np.sum((yl - yl.mean()) ** 2))
        if ss > 0:
            per_class.append(float(np.sum((um[ui] - yl.mean()) ** 2)) / ss)
    return {"status": "ESTIMATED", "rows": n, "ss_total": total, "variance_total": var_total, "mse": share["mse"],
            "residual_share": residual,
            "unit_adjusted": (blocks.get("unit") or {}).get("omega2"), "unit_marginal": share.get("unit_marginal"),
            "unit_total": share.get("unit_total"), "label_adjusted": label, "label_marginal": share.get("label_marginal"),
            "within_label_ss_fraction": within / total if total > 0 else math.nan,
            "between_label_ss_fraction": (total - within) / total if total > 0 else math.nan,
            "label_signal_to_residual": (label / residual) if label is not None and residual and residual > 0 else None,
            "interaction": (blocks.get("interaction") or {}).get("omega2"),
            "duration": (blocks.get("duration") or {}).get("omega2"), "prev": (blocks.get("prev") or {}).get("omega2"),
            "next": (blocks.get("next") or {}).get("omega2"),
            "unit_within_class_eta2_median": float(np.median(per_class)) if per_class else None,
            "unit_within_class_eta2_max": float(np.max(per_class)) if per_class else None,
            "classes_checked": len(per_class)}


def _p_greater(draws: np.ndarray) -> float:
    """One-sided bootstrap percentile p-value of ``H0: parameter <= 0`` from the replicate values."""
    draws = draws[np.isfinite(draws)]
    if not len(draws):
        return math.nan
    return float((1 + np.sum(draws <= 0)) / (len(draws) + 1))


def _ci(draws: np.ndarray) -> list | None:
    draws = draws[np.isfinite(draws)]
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))] if len(draws) >= 20 else None


def paired_unit_bootstrap(relation: np.ndarray, inputs: list[np.ndarray], present: np.ndarray, design: Design, *,
                          names: list[str] | None = None, bootstrap: int = 200, mode: str = "source_recording",
                          min_units: int = 12, effect_size: float = EFFECT_SIZE, context_min: int = 5,
                          rng: np.random.Generator | None = None, rank: bool = True) -> dict:
    """Paired unit bootstrap of the relation and its inputs on exactly the same rows (see the module docstring).

    ``relation`` and every ``inputs[k]`` are full-length vectors; ``present`` the relation's eligible rows
    (the inputs must be finite there). Returns point estimates, the replicate distributions' summaries, the
    IUT p-values (raw and rank), the variance profiles and the reduction type."""
    rng = rng or np.random.default_rng(0)
    names = names or [f"input{k}" for k in range(len(inputs))]
    rows = np.asarray(present, dtype=bool) & np.isfinite(relation)
    for x in inputs:
        rows &= np.isfinite(x)
    rows = _eligible(rows, design)
    idx = np.flatnonzero(rows)
    sub = design.subset(idx)
    units = np.unique(sub.unit)
    out = {"_rows": rows, "rows": int(len(idx)), "units": int(len(units)), "replicates": bootstrap, "inputs": names}
    if len(units) < min_units or not inputs:
        out.update(status="INSUFFICIENT_EVIDENCE",
                   reason=f"{len(units)} units (< {min_units})" if inputs else "no input to compare")
        return out
    nested = mode == "confirmed_speaker"
    raw = [relation[idx]] + [x[idx] for x in inputs]
    columns = {"raw": raw}
    if rank:
        columns["rank"] = [rank_normal(c) for c in raw]
    projector = Projector(sub, nested=nested, context_min=context_min)
    point, profiles = {}, []
    for kind, cols in columns.items():
        full = [_shares(projector, c) for c in cols]
        point[kind] = [_point(s) for s in full]
        if kind == "raw":
            profiles = [variance_profile(c, sub, s) for c, s in zip(cols, full)]
    failed = [names[k] for k, p in enumerate(point["raw"][1:]) if p["status"] != "ESTIMATED"]
    if point["raw"][0]["status"] != "ESTIMATED" or failed:
        out.update(status="INSUFFICIENT_EVIDENCE", point=point, variance=profiles,
                   reason=("relation not estimable" if point["raw"][0]["status"] != "ESTIMATED"
                           else f"inputs not estimable: {failed}"))
        return out
    index = {u: np.flatnonzero(sub.unit == u) for u in units}
    m = len(raw)
    quantities = ("unit", "label", "phi", "residual")

    def replicate(take, design_b, store, row):
        """Shares of every column on the rows ``take`` with the design ``design_b``; False if any fails."""
        try:
            proj = Projector(design_b, nested=nested, context_min=context_min)
            for kind, cols in columns.items():
                for k, c in enumerate(cols):
                    s = _point(_shares(proj, c[take], only=("unit", "label", "recording")))
                    if s["status"] != "ESTIMATED":
                        invalid[f"{kind}:{s.get('reason') or s['status']}"] += 1
                        return False
                    for q in quantities:
                        store[kind][q][row, k] = s[q]
        except np.linalg.LinAlgError:
            invalid["singular projector"] += 1
            return False
        return True

    draws = {kind: {q: np.full((bootstrap, m), np.nan) for q in quantities} for kind in columns}
    invalid = Counter()
    valid = np.zeros(bootstrap, dtype=bool)
    for b in range(bootstrap):
        chosen = rng.choice(units, len(units), replace=True)
        take = np.concatenate([index[u] for u in chosen])
        boot = sub.subset(take)
        boot.unit = np.repeat([f"{u}#{i}" for i, u in enumerate(chosen)], [len(index[u]) for u in chosen])
        boot.recording = np.char.add(np.char.add(boot.recording, "#"), boot.unit) if nested else boot.unit
        valid[b] = replicate(take, boot, draws, b)
    # delete-one-unit jackknife (the percentile bootstrap of variance shares under-covers with few units)
    jack = {kind: {q: np.full((len(units), m), np.nan) for q in quantities} for kind in columns}
    jack_ok = np.zeros(len(units), dtype=bool)
    for i, u in enumerate(units):
        take = np.flatnonzero(sub.unit != u)
        jack_ok[i] = replicate(take, sub.subset(take), jack, i)
    n_valid = int(valid.sum())
    out.update(valid_replicates=n_valid, invalid_replicates=bootstrap - n_valid, invalid_reasons=dict(invalid),
               jackknife_valid=int(jack_ok.sum()), variance=profiles)
    if n_valid < max(20, int(MIN_VALID_FRACTION * bootstrap)) or jack_ok.sum() < len(units) - 1:
        out.update(status="INSUFFICIENT_EVIDENCE", point=point,
                   reason=f"{n_valid} valid replicates of {bootstrap}, {int(jack_ok.sum())} of {len(units)} jackknife")
        return out
    df = len(units) - 1
    results = {}
    for kind in columns:
        d = {q: draws[kind][q][valid] for q in quantities}
        j = {q: jack[kind][q][jack_ok] for q in quantities}
        pt = point[kind]
        est = {q: np.array([p[q] for p in pt]) for q in quantities}

        def test(stat, boot_values, jack_values):
            """One-sided test of ``stat > 0``: t with SE = max(bootstrap SD, jackknife SE), df = units - 1."""
            se = _se(boot_values, jack_values)
            if not math.isfinite(stat) or not math.isfinite(se):
                return {"value": stat, "se": se, "ci95": None, "p_value": math.nan,
                        "percentile_ci95": _ci(boot_values), "percentile_p": _p_greater(boot_values)}
            half = float(t_dist.ppf(0.975, df)) * se
            p = float(t_dist.sf(stat / se, df)) if se > 0 else (0.0 if stat > 0 else 1.0)
            return {"value": stat, "se": se, "ci95": [stat - half, stat + half], "p_value": p,
                    "percentile_ci95": _ci(boot_values), "percentile_p": _p_greater(boot_values)}

        per_input = []
        for k in range(len(inputs)):
            c = 1 + k
            diff = test(float(est["unit"][c] - est["unit"][0]), d["unit"][:, c] - d["unit"][:, 0], j["unit"][:, c] - j["unit"][:, 0])
            phi = test(float(est["phi"][c] - est["phi"][0]), d["phi"][:, c] - d["phi"][:, 0], j["phi"][:, c] - j["phi"][:, 0])
            label = test(float(est["label"][c] - est["label"][0]), d["label"][:, c] - d["label"][:, 0],
                         j["label"][:, c] - j["label"][:, 0])
            resid = test(float(est["residual"][0] - est["residual"][c]), d["residual"][:, 0] - d["residual"][:, c],
                         j["residual"][:, 0] - j["residual"][:, c])
            per_input.append({"input": names[k], "unit_share": float(est["unit"][c]),
                              "unit_share_ci95": _interval(est["unit"][c], d["unit"][:, c], j["unit"][:, c], df),
                              "label_share": float(est["label"][c]), "phi": float(est["phi"][c]),
                              "residual_share": float(est["residual"][c]),
                              "difference": diff["value"], "difference_se": diff["se"], "difference_ci95": diff["ci95"],
                              "p_value": diff["p_value"], "percentile_difference_ci95": diff["percentile_ci95"],
                              "percentile_p_value": diff["percentile_p"],
                              "phi_difference": phi["value"], "phi_difference_ci95": phi["ci95"], "phi_p_value": phi["p_value"],
                              "label_loss": label["value"], "label_loss_ci95": label["ci95"], "label_loss_p_value": label["p_value"],
                              "residual_increase": resid["value"], "residual_increase_ci95": resid["ci95"],
                              "residual_increase_p_value": resid["p_value"]})
        u_in = est["unit"][1:]
        best = float(np.min(u_in))
        delta = test(best - float(est["unit"][0]), np.min(d["unit"][:, 1:], axis=1) - d["unit"][:, 0],
                     np.min(j["unit"][:, 1:], axis=1) - j["unit"][:, 0])
        ambiguous = None
        if len(inputs) >= 2:
            order = np.argsort(u_in)
            a, b2 = 1 + order[0], 1 + order[1]
            gap = test(float(est["unit"][b2] - est["unit"][a]), d["unit"][:, b2] - d["unit"][:, a], j["unit"][:, b2] - j["unit"][:, a])
            ambiguous = bool(gap["ci95"] is None or gap["ci95"][0] <= 0)
        scale = max(1.0, float(np.nanmax(np.abs(d["unit"]))))
        identical = bool(np.all(np.abs(d["unit"][:, 1:] - d["unit"][:, :1]) <= 1e-9 * scale)
                         and np.all(np.abs(d["label"][:, 1:] - d["label"][:, :1]) <= 1e-9 * scale))
        mins = np.min(d["unit"][:, 1:], axis=1)
        results[kind] = {
            "relation_unit_share": float(est["unit"][0]),
            "relation_unit_share_ci95": _interval(est["unit"][0], d["unit"][:, 0], j["unit"][:, 0], df),
            "relation_label_share": float(est["label"][0]),
            "relation_label_share_ci95": _interval(est["label"][0], d["label"][:, 0], j["label"][:, 0], df),
            "relation_phi": float(est["phi"][0]), "relation_residual_share": float(est["residual"][0]),
            "delta": delta["value"], "delta_se": delta["se"], "delta_ci95": delta["ci95"],
            "delta_percentile_ci95": delta["percentile_ci95"],
            "relative_reduction": delta["value"] / best if best > 0 else None,
            "relative_reduction_percentile_ci95": _ci((mins - d["unit"][:, 0]) / mins) if np.all(mins > 0) else None,
            "per_input": per_input,
            "p_iut": max(item["p_value"] for item in per_input),
            "phi_p_iut": max(item["phi_p_value"] for item in per_input),
            "argmin_ambiguous": ambiguous, "identical_decomposition": identical}
    out["raw"], out["rank"] = results["raw"], results.get("rank")
    out["status"] = "ESTIMATED"
    out["inference"] = ("one-sided t, SE = max(bootstrap SD, jackknife SE), df = units - 1; IUT over the inputs; "
                        "percentile bootstrap reported as a diagnostic")
    out["marginal_rule_diagnostic"] = _marginal_rule(results["raw"])
    return out


def _se(boot_values: np.ndarray, jack_values: np.ndarray) -> float:
    b = boot_values[np.isfinite(boot_values)]
    j = jack_values[np.isfinite(jack_values)]
    if len(b) < 20 or len(j) < 3:
        return math.nan
    n = len(j)
    jse = math.sqrt((n - 1) / n * float(np.sum((j - j.mean()) ** 2)))
    return max(float(np.std(b, ddof=1)), jse)


def _interval(value: float, boot_values: np.ndarray, jack_values: np.ndarray, df: int) -> list | None:
    se = _se(boot_values, jack_values)
    if not math.isfinite(se) or not math.isfinite(value):
        return None
    half = float(t_dist.ppf(0.975, df)) * se
    return [float(value) - half, float(value) + half]


def _marginal_rule(raw: dict) -> dict:
    """The D2 rule (upper bound of the relation's interval below every input's lower bound) -- diagnostic only."""
    hi = (raw["relation_unit_share_ci95"] or [None, None])[1]
    los = [(item["unit_share_ci95"] or [None])[0] for item in raw["per_input"]]
    if hi is None or any(lo is None for lo in los):
        return {"status": "NO_INTERVAL"}
    return {"status": "SEPARATED" if hi < min(los) else "OVERLAP", "relation_hi": hi, "inputs_lo_min": min(los)}


def reduction_type(paired: dict, *, significant: bool, phi_significant: bool, label_retained: bool | None,
                   alpha: float = ALPHA) -> str:
    """Requirement 23: TRUE_UNIT_REMOVAL / ARTIFICIAL_RESIDUAL_INFLATION / JOINT_REMOVAL / SCALE_ONLY /
    NO_SIGNIFICANT_REDUCTION / UNDECIDED (raw scores; ``label_retained`` from the within-unit label test)."""
    raw = paired.get("raw")
    if paired.get("status") != "ESTIMATED" or raw is None:
        return "INSUFFICIENT_EVIDENCE"
    if raw["identical_decomposition"]:
        return "SCALE_ONLY"
    if not significant:
        return "NO_SIGNIFICANT_REDUCTION"
    if phi_significant and label_retained:
        return "TRUE_UNIT_REMOVAL"
    lost = all((item["label_loss_p_value"] or 1.0) <= alpha for item in raw["per_input"])
    inflated = all((item["residual_increase_p_value"] or 1.0) <= alpha for item in raw["per_input"])
    if label_retained is False or (lost and not phi_significant and raw["relation_label_share"] < EFFECT_SIZE):
        return "JOINT_REMOVAL"
    if inflated and not phi_significant:
        return "ARTIFICIAL_RESIDUAL_INFLATION"
    return "UNDECIDED"


def bh(p_values: list[float], alpha: float = ALPHA) -> list[bool]:
    """Benjamini-Hochberg decisions (NaN never passes)."""
    finite = sorted((p, i) for i, p in enumerate(p_values) if p is not None and math.isfinite(p))
    m, k_max = len(finite), 0
    for rank, (p, _) in enumerate(finite, 1):
        if p <= alpha * rank / m:
            k_max = rank
    passed = {i for _, i in finite[:k_max]}
    return [i in passed for i in range(len(p_values))]


# ------------------------------------------------------------------------------------------------- lambda

def _unit_means(y: np.ndarray, sub: Design) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Unit effects after the label effect (least squares) and their sampling variances (residual variance
    / rows of the unit), per unit."""
    units, ui = np.unique(sub.unit, return_inverse=True)
    labels, li = np.unique(sub.label, return_inverse=True)
    X = np.zeros((len(y), len(units) + len(labels) - 1))
    X[np.arange(len(y)), ui] = 1
    if len(labels) > 1:
        mask = li > 0
        X[np.flatnonzero(mask), len(units) + li[mask] - 1] = 1
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ coef
    rank = np.linalg.matrix_rank(X)
    s2 = float(resid @ resid) / max(len(y) - rank, 1)
    sizes = np.bincount(ui).astype(float)
    return units, coef[:len(units)], s2 / sizes, sizes


def lambda_audit(a: np.ndarray, b: np.ndarray, present: np.ndarray, design: Design, *, log: bool = True,
                 reference: float = 1.0, bootstrap: int = 400, rng: np.random.Generator | None = None,
                 min_units: int = 12) -> dict:
    """Requirement 25: estimators of the coefficient of ``b - lambda a`` (``log b - lambda log a`` with
    ``log=True``, arguments divided by ``reference`` so they are dimensionless) from the unit effects.

    * ``ols`` -- Cov(e_a, e_b) / Var(e_a) (the D2 estimator);
    * ``theil_sen`` -- robust slope of the unit effects;
    * ``errors_in_variables`` -- Cov / (Var(e_a) - mean sampling variance of e_a): the attenuation of the
      OLS slope by the measurement noise of the unit effects is removed (identifiable only when the
      corrected denominator is clearly positive; reliability of e_a reported);
    * ``deming`` -- orthogonal-type regression with the ratio of the two sampling variances;
    * unit bootstrap intervals, split-half and per-label-subset stability; references 0, 1/2, 1 only as
      comparisons (never imposed)."""
    rng = rng or np.random.default_rng(0)
    rows = np.asarray(present, dtype=bool) & np.isfinite(a) & np.isfinite(b)
    if log:
        rows &= (a > 0) & (b > 0)
    rows = _eligible(rows, design)
    sub = design.subset(np.flatnonzero(rows))
    xa = np.log(a[rows] / reference) if log else a[rows]
    xb = np.log(b[rows] / reference) if log else b[rows]
    units = np.unique(sub.unit)
    out = {"rows": int(rows.sum()), "units": int(len(units)), "log": log, "reference": reference}
    if len(units) < min_units:
        out["status"] = "INSUFFICIENT_EVIDENCE"
        return out

    def estimate(xa, xb, sub):
        _, ea, va, na = _unit_means(xa, sub)
        _, eb, vb, _ = _unit_means(xb, sub)
        ca, cb = ea - ea.mean(), eb - eb.mean()
        var_a, var_b, cov = float(ca @ ca) / len(ca), float(cb @ cb) / len(cb), float(ca @ cb) / len(ca)
        noise_a, noise_b = float(np.mean(va)), float(np.mean(vb))
        est = {"ols": cov / var_a if var_a > 0 else math.nan,
               "theil_sen": float(theilslopes(eb, ea)[0]) if np.ptp(ea) > 0 else math.nan,
               "reliability_a": 1 - noise_a / var_a if var_a > 0 else math.nan,
               "reliability_b": 1 - noise_b / var_b if var_b > 0 else math.nan,
               "correlation": cov / math.sqrt(var_a * var_b) if var_a > 0 and var_b > 0 else math.nan}
        true_a = var_a - noise_a
        est["errors_in_variables"] = cov / true_a if true_a > 0 else math.nan
        delta = noise_b / noise_a if noise_a > 0 else math.nan
        if math.isfinite(delta) and cov != 0:
            sxx, syy = var_a, var_b
            est["deming"] = (syy - delta * sxx + math.sqrt((syy - delta * sxx) ** 2 + 4 * delta * cov ** 2)) / (2 * cov)
        else:
            est["deming"] = math.nan
        est["rows_per_unit_median"] = float(np.median(na))
        return est

    point = estimate(xa, xb, sub)
    index = {u: np.flatnonzero(sub.unit == u) for u in units}
    draws = []
    for _ in range(bootstrap):
        chosen = rng.choice(units, len(units), replace=True)
        take = np.concatenate([index[u] for u in chosen])
        boot = sub.subset(take)
        boot.unit = np.repeat([f"{u}#{i}" for i, u in enumerate(chosen)], [len(index[u]) for u in chosen])
        try:
            draws.append(estimate(xa[take], xb[take], boot))
        except np.linalg.LinAlgError:
            continue
    ci = {}
    for key in ("ols", "theil_sen", "errors_in_variables", "deming", "reliability_a"):
        v = np.array([d[key] for d in draws])
        ci[key] = _ci(v)
        ci[f"{key}_undefined_replicates"] = int(np.sum(~np.isfinite(v)))
    # stability: random half splits of the units, and leaving out each label in turn
    halves = []
    for _ in range(20):
        perm = rng.permutation(units)
        for part in (perm[: len(units) // 2], perm[len(units) // 2:]):
            keep = np.isin(sub.unit, part)
            if len(part) >= 6:
                halves.append(estimate(xa[keep], xb[keep], sub.subset(np.flatnonzero(keep)))["ols"])
    labels = np.unique(sub.label)
    leave_one = {}
    for label in labels:
        keep = sub.label != label
        if len(np.unique(sub.unit[keep])) >= min_units:
            leave_one[str(label)] = estimate(xa[keep], xb[keep], sub.subset(np.flatnonzero(keep)))["ols"]
    # duration terciles (does the slope depend on the duration?)
    duration = {}
    finite = np.isfinite(sub.duration)
    if finite.sum() > 30:
        q = np.quantile(sub.duration[finite], [1 / 3, 2 / 3])
        for name, keep in (("short", sub.duration <= q[0]), ("mid", (sub.duration > q[0]) & (sub.duration <= q[1])),
                           ("long", sub.duration > q[1])):
            if len(np.unique(sub.unit[keep])) >= min_units:
                duration[name] = estimate(xa[keep], xb[keep], sub.subset(np.flatnonzero(keep)))["ols"]
    lo = np.array([v for v in leave_one.values() if math.isfinite(v)])
    # unit effects that drive the slope (influence: leave-one-unit-out change, diagnostic only)
    _, ea, _, _ = _unit_means(xa, sub)
    _, eb, _, _ = _unit_means(xb, sub)
    influence = []
    for i in range(len(units)):
        keep = np.ones(len(units), dtype=bool)
        keep[i] = False
        ca, cb = ea[keep] - ea[keep].mean(), eb[keep] - eb[keep].mean()
        if ca @ ca > 0:
            influence.append(float(ca @ cb / (ca @ ca)) - point["ols"])
    influence = np.abs(np.array(influence))
    out.update(status="ESTIMATED", point=point, ci95=ci, bootstrap_used=len(draws),
               split_half_ols={"median": float(np.median(halves)) if halves else None,
                               "iqr": [float(np.percentile(halves, 25)), float(np.percentile(halves, 75))] if halves else None},
               leave_one_label_out_ols={"min": float(lo.min()) if len(lo) else None, "max": float(lo.max()) if len(lo) else None,
                                        "labels": len(lo)},
               by_duration_ols=duration,
               max_unit_influence=float(influence.max()) if len(influence) else None,
               identifiable=bool(ci.get("reliability_a") is not None and ci["reliability_a"][0] > 0),
               attenuation_explains=(bool(ci["errors_in_variables"] is not None and ci["ols"] is not None
                                          and ci["errors_in_variables"][0] > ci["ols"][1])
                                     if ci.get("errors_in_variables") and ci.get("ols") else None))
    return out


__all__ = ["ALPHA", "paired_unit_bootstrap", "variance_profile", "reduction_type", "bh", "lambda_audit", "rank_normal"]
