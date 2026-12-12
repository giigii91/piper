"""Etapa D4: inventarul incertitudinii pe familie și sensibilitatea la perturbări (cerințele 11 și 26).

**Inventory** (:func:`inventory`). Every feature of the event set (and every aggregated descriptor) gets
one uncertainty status, from the same rules the grammar uses (:func:`phonolab.grammar.se_name`):

* ``PROPAGATED`` -- its standard-error feature exists; relations built on it carry a propagated SE (delta
  method, worst case ``|rho| = 1`` for inputs measured on the same component);
* ``SE_NAMED_MISSING`` -- the rule names an SE feature that the event set does not contain (no row could
  measure it): relations on it are UNCERTAINTY_UNDETERMINED;
* ``BOUNDED`` -- tri-state event orders: the sign is emitted only beyond the conservative time bounds of
  both events (censoring respected), so the value carries no SE but is never asserted inside its bound;
* ``DISCRETE`` -- counts of events that were each gated by their own uncertainty (twice the combined SE);
  the count itself is exact given the gate;
* ``IS_UNCERTAINTY`` -- the feature is itself a standard error / time bound;
* ``UNDETERMINED`` -- continuous values without a propagated SE (aggregated surface descriptors of stage C,
  shares, correlations): the grammar marks their relations UNCERTAINTY_UNDETERMINED and never treats the
  missing SE as zero.

**Perturbation sensitivity** (:func:`perturbation_sensitivity`). Synthetic voiced-like signals are measured
through the whole chain on ``realizations`` independent white-noise realisations at a fixed SNR. Per
feature, the empirical variance across realisations is compared with the predicted one (mean of the squared
SE): ``(n - 1) s^2 / se^2`` against the chi-square quantiles ``0.001`` / ``0.999`` with ``n - 1`` degrees of
freedom -- UNDERESTIMATED (the SE claims more precision than the measurement has), OVERESTIMATED
(conservative) or CONSISTENT. Under a correct SE each flag has probability 0.001 per feature. The same is
done for a sample of grammar relations (their propagated SE vs their spread) and, for the UNDETERMINED
families, the empirical spread itself is reported (it is the only available measure of their stability). A
(mode, resolution) whose number of components changes between realisations is not compared (indices would
point to different physical components) and is reported as unstable. No epsilon is used anywhere: a zero
predicted SE with a non-zero spread is UNDERESTIMATED, a zero spread with a zero SE is CONSISTENT.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

import numpy as np
from scipy.stats import chi2

from .events import feature_units, measure_events, parse_feature, segment_features
from .grammar import Columns, evaluate, evaluate_fitted, generate, se_name
from .measurement import MeasureConfig
from .reslabels import RES_TOKEN
from .trajectory import SHAPE_INDEXED

ALPHA = 0.001
STATUSES = ("PROPAGATED", "SE_NAMED_MISSING", "BOUNDED", "DISCRETE", "IS_UNCERTAINTY", "UNDETERMINED")
#: DSR-22 (L13): every resolution label (``res8.5`` too): a decimal stem used to escape the stability mask
_CRANK = re.compile(rf"^(?P<stem>[^:]+:{RES_TOKEN}):crank(?P<k>\d+):f$")


def family(name: str) -> str:
    """Family of a feature: kind and property; the indexed trajectory events (D5) of every index k are one
    family (``fmax<k>_t``), never one family per index."""
    info = parse_feature(name)
    if info["kind"] == "band":
        return "band"
    prop = info["property"] or ""
    match = SHAPE_INDEXED.match(prop)
    if match:
        q, kind, _, field = match.groups()
        prop = f"{q}{kind}<k>_{field}"
    # D8: the indexed members of a group relation (``sr<m>``, ``Llag<m>``, ``flag<m>``) and the alternative
    # identities of a correspondence (``alt<r>_``) are one family each
    if info["kind"] == "group":
        prop = re.sub(r"^(sr|Llag|flag)\d+", r"\1<m>", prop)
    if info["kind"] == "cross":
        prop = re.sub(r"^alt\d+_", "alt<r>_", prop)
    return f"{info['kind']}:{prop}"


def status_of(name: str, names: set) -> str:
    """Uncertainty status of one feature (module docstring)."""
    info = parse_feature(name)
    prop = info["property"] or ""
    if prop.endswith("_se") or prop.endswith("_ub") or prop.endswith("chi") or prop in ("rho_f", "rho_L"):
        # standard errors, demonstrated bounds (|d1| + 2 SE), the error-correlation bounds of a pair and the
        # reduced chi-squares of the D8 verifications (agreement with the measurement uncertainty)
        return "IS_UNCERTAINTY"
    se, _ = se_name(name)
    if se is not None:
        return "PROPAGATED" if se in names else "SE_NAMED_MISSING"
    if prop.startswith("o_"):
        return "BOUNDED"
    if feature_units(name) in ("count", "order"):
        return "DISCRETE"
    return "UNDETERMINED"


#: D9 (requirement 26): why a family keeps the explicit status UNDETERMINED -- the mathematical reason no
#: measurement standard error is computed for it (matched in order on ``kind:property``; never "assumed exact")
UNDETERMINED_JUSTIFICATION = (
    (r"^aggregated:", "stage C surface summaries (medians, slopes, fractions over regions / tracks): the "
     "per-frame values and their overlap correlation are not kept in stage D, and the dispersion of the frames "
     "mixes true variation with noise -- it is not an estimate of the measurement error"),
    (r"^component:(frise|ffall|Lrise|Lfall|span|cover)$", "fractions of decided steps / of the measured span: "
     "discontinuous functions of significance decisions on correlated windows (no derivative, so no delta "
     "method); their law needs repeated noise realisations"),
    (r"^(component|pair|group):.*(up|down|stable|undec|_up|_down|_stable|_undec)$", "lengths of decided runs: "
     "sums of widths of runs fixed by threshold decisions (discontinuous in the data, no delta method)"),
    (r"^(component|pair|group):.*(phc|phv|apc|phx|rph_\w|qpc_\w|gphx)$", "circular statistics of phase: the noise "
     "variance of a mean resultant length / circular mean depends on the unknown true phase dispersion "
     "(non-central law), not identifiable from one realisation"),
    (r"^component:(gd|gd_on|gd_off|gd_sd)$", "group delay = derivative of the phase over frequency: its error "
     "needs the noise cross-covariance of neighbouring bins, which is not stored"),
    (r"^component:Lb$", "band dominance (TS-07): the component's power over its band's energy on the component's "
     "own frames; the support (frames with a valid point) and the band (third octave of the median frequency) are "
     "discrete selections, so no delta-method SE is defined"),
    (r"^(pair|group):.*(co|cor|cof|opp|gfco|gLco|gcm)$", "correlations of two short autocorrelated series: the "
     "sampling law of the sample correlation is that of the *trajectory* variability (Bartlett n_B stored as "
     "evidence), not a measurement error of the value"),
    (r"^(pair|group):.*(Llag|flag)(\d+|<m>)?$", "lags at the maximum of a cross-correlation: an argmax (discontinuous)"),
    (r"^cross:", "correspondence verifications (reduced chi-squares, reliabilities, group / split checks): test "
     "statistics of the match, not measurements with a noise SE"),
    (r"^segment:gcm$", "mean of the adjacent pair co-modulations (correlations: see above)"),
    (r"^segment:", "segment quantities defined by a discrete selection of components or regions"),
    (r"", "no propagation model: the value is a non-differentiable or selection-dependent function of the "
     "measurements"))


def justification(family_name: str) -> str:
    for pattern, text in UNDETERMINED_JUSTIFICATION:
        if re.search(pattern, family_name):
            return text
    return UNDETERMINED_JUSTIFICATION[-1][1]


def inventory(names, aggregated_names=()) -> dict:
    """Per family: the number of features in each uncertainty status, and the families without any
    propagated SE (module docstring)."""
    pool = set(names)
    per_family = defaultdict(Counter)
    for name in names:
        per_family[family(name)][status_of(name, pool)] += 1
    for name in aggregated_names:
        per_family[family(f"aggregated:{name}")]["UNDETERMINED"] += 1
    families = {f: {s: c[s] for s in STATUSES if c[s]} for f, c in sorted(per_family.items())}
    totals = Counter()
    for c in per_family.values():
        totals.update(c)
    without = sorted(f for f, c in per_family.items() if c["UNDETERMINED"] + c["SE_NAMED_MISSING"] > 0
                     and c["PROPAGATED"] == 0)
    undetermined = sorted(f for f, c in per_family.items() if c["UNDETERMINED"] > 0)
    return {"families": families, "totals": {s: totals[s] for s in STATUSES},
            "families_without_propagated_se": without,
            "undetermined_families": undetermined,
            # D9: the explicit unknown state carries its mathematical reason
            "undetermined_justification": {f: justification(f) for f in undetermined}}


def _signal(kind: str, sr: int, seconds: float) -> np.ndarray:
    from .phase_audit import _source

    return _source(kind, sr, seconds)


def _stable_rows(rows: list[dict]) -> tuple[list[int], dict]:
    """Per (mode, resolution) the realisations whose number of components equals the most frequent one."""
    counts = defaultdict(list)
    for r, row in enumerate(rows):
        seen = defaultdict(int)
        for name in row:
            m = _CRANK.match(name)
            if m:
                seen[m["stem"]] = max(seen[m["stem"]], int(m["k"]))
        for stem, k in seen.items():
            counts[stem].append((r, k))
    keep = {}
    for stem, items in counts.items():
        modal = Counter(k for _, k in items).most_common(1)[0][0]
        keep[stem] = {r for r, k in items if k == modal}
    return list(range(len(rows))), keep


_LN2 = math.log(2.0)


def _rms(values: np.ndarray) -> float:
    """Root mean square without squaring underflow or overflow (AC-34, L21): ``m sqrt(mean((x / m)^2))`` with
    ``m = max |x|``; the same value as ``sqrt(mean(x^2))`` whenever that is representable."""
    values = np.abs(np.asarray(values, dtype=np.float64))
    top = float(np.max(values)) if values.size else 0.0
    if top == 0.0 or not math.isfinite(top):
        return top
    return top * float(np.sqrt(np.mean((values / top) ** 2)))


def _chi_square_verdict(log_stat: float, df: int) -> str | None:
    """Verdict of a chi-square statistic given by its natural logarithm (``-inf`` for an exact zero). A NaN
    statistic gives no verdict (``None``), never CONSISTENT: an undefined comparison is not a measured agreement."""
    if math.isnan(log_stat) or df < 1:
        return None
    if log_stat > math.log(chi2.ppf(1 - ALPHA, df)):
        return "UNDERESTIMATED"
    if log_stat < math.log(chi2.ppf(ALPHA, df)):
        return "OVERESTIMATED"
    if not math.isfinite(log_stat):    # unreachable: +inf is above and -inf below every quantile
        return None
    return "CONSISTENT"


def _log_residuals(values: np.ndarray, se: np.ndarray, centre: float | None) -> float:
    """``ln sum(((x_i - c) / se_i)^2)`` (``se_i > 0``), with ``c`` the inverse-variance mean when ``centre`` is
    None. AC-34 (L21): values are scaled by a power of two (exact), the weights are relative to the smallest SE
    (in (0, 1], their sum at least 1) and every term is summed in the log domain, so no square, inverse weight,
    centre or ratio overflows, underflows to 0 or becomes inf / inf. ``-inf`` only for exactly equal values."""
    points = values if centre is None else np.append(values, centre)
    top = float(np.max(np.abs(points)))
    if top == 0.0:
        return -math.inf
    exponent = int(np.frexp(top)[1])
    scaled = np.ldexp(values, -exponent)                     # |scaled| <= 1, exact
    log_se = np.log(se)
    # an underflow here is only of a relative weight or term below 2^-1074 of a sum that is at least 1 (its exact
    # limit 0 is the representable answer); log(0) of an exactly zero residual is -inf by definition
    with np.errstate(under="ignore", divide="ignore"):
        if centre is None:
            weights = np.exp(-2.0 * (log_se - float(np.min(log_se))))
            centre_scaled = float(np.sum(weights * scaled) / np.sum(weights))
        else:
            centre_scaled = float(np.ldexp(centre, -exponent))
        terms = 2.0 * (np.log(np.abs(scaled - centre_scaled)) - log_se) + 2.0 * exponent * _LN2
        if np.isnan(terms).any():
            return math.nan
        finite = terms[np.isfinite(terms)]
        if not finite.size:
            return -math.inf
        top_term = float(np.max(finite))
        return top_term + math.log(float(np.sum(np.exp(finite - top_term))))


def _verdict(n: int, sd: float, se: float) -> str | None:
    if n < 2 or not (math.isfinite(sd) and math.isfinite(se)):
        return None   # no degrees of freedom or an undefined spread: no verdict (never CONSISTENT by default)
    if se == 0:
        return "CONSISTENT" if sd == 0 else "UNDERESTIMATED"
    # AC-34 (L21): (n - 1) sd^2 / se^2 compared in the log domain (se = 1e-200 squares to 0 in float64)
    log_stat = -math.inf if sd == 0 else math.log(n - 1) + 2.0 * (math.log(abs(sd)) - math.log(abs(se)))
    return _chi_square_verdict(log_stat, n - 1)


def _verdict_each(values: np.ndarray, se: np.ndarray) -> str | None:
    """The same chi-square test with one predicted SE per realisation (heteroscedastic): the statistic is
    sum(((x_i - x_w) / se_i)^2) with x_w the inverse-variance mean, chi-square with n - 1 degrees of freedom
    if every se_i is right. With equal SEs it is exactly :func:`_verdict` (no relaxation): a realisation
    whose own measurement is poorer is compared with its own SE instead of the pooled one. The statistic is
    computed by :func:`_log_residuals` (AC-34): finite for every finite input, whatever the scale of the SEs."""
    values, se = np.asarray(values, dtype=np.float64), np.abs(np.asarray(se, dtype=np.float64))
    known = np.isfinite(se) & np.isfinite(values)
    values, se = values[known], se[known]
    if len(values) < 2:
        return None
    zero = se == 0
    if zero.any():
        # an exact claim fixes the centre: other exact claims must equal it, the rest must agree within SE
        if np.ptp(values[zero]) > 0:
            return "UNDERESTIMATED"
        centre, df = float(values[zero][0]), int((~zero).sum())
        if df == 0:
            return "CONSISTENT"
        return _chi_square_verdict(_log_residuals(values[~zero], se[~zero], centre), df)
    return _chi_square_verdict(_log_residuals(values, se, None), len(values) - 1)


def _summarise(items: list[dict]) -> dict:
    out = {}
    by = defaultdict(list)
    for it in items:
        by[it["family"]].append(it)
    for fam, rows in sorted(by.items()):
        ratios = [r["ratio"] for r in rows if r.get("ratio") is not None and math.isfinite(r["ratio"])]
        verdicts = Counter(r["verdict"] for r in rows if r.get("verdict"))
        n = sum(verdicts.values())
        cell = {"features": len(rows)}
        if n:
            cell.update({"compared": n, "ratio_median": float(np.median(ratios)) if ratios else None,
                         "ratio_p90": float(np.percentile(ratios, 90)) if ratios else None,
                         **{f"share_{v.lower()}": verdicts[v] / n for v in ("CONSISTENT", "UNDERESTIMATED", "OVERESTIMATED")}})
        spreads = [r["sd"] for r in rows if r.get("verdict") is None]
        if spreads:
            cell["undetermined_sd_median"] = float(np.median(spreads))
            agree = [r["modal_share"] for r in rows if r.get("modal_share") is not None]
            if agree:
                cell["discrete_modal_share_median"] = float(np.median(agree))
        out[fam] = cell
    return out


def perturbation_sensitivity(sr: int = 16000, seconds: float = 0.3, resolutions=(0.016, 0.032), realizations: int = 12,
                             snr_db: float = 30.0, seed: int = 0, signals=("vibrato", "steady", "glide"),
                             relations: int = 1500, mode: str = "isolated", details: bool = False) -> dict:
    """Predicted SE vs empirical spread under independent noise realisations (module docstring)."""
    from .surfaces import measure_interval

    rng = np.random.default_rng(seed)
    config = MeasureConfig(resolutions_s=tuple(resolutions))
    features, relation_items, unstable = [], [], []
    coefficient_skipped = Counter()
    for kind in signals:
        clean = _signal(kind, sr, seconds)
        sd_noise = np.std(clean) * 10 ** (-snr_db / 20)
        rows, aggregated = [], []
        for _ in range(realizations):
            x = clean + rng.normal(0, sd_noise, len(clean))
            rows.append(segment_features(measure_events(x, sr, 0, len(x), mode, config)))
            measured = measure_interval(x, sr, 0, len(x), mode, config)
            aggregated.append({n: (int(s), float(v)) for n, v, s in zip(measured.names, measured.values, measured.states)})
        _, keep = _stable_rows(rows)
        names = sorted(set().union(*rows))
        pool = set(names)
        columns = Columns(window=config.window)          # D9: the effective window of this measurement
        for name in names:
            stem = ":".join(name.split(":")[:2])
            take = keep.get(stem)
            if take is not None and len(take) < realizations - 2:
                unstable.append(f"{kind}/{stem}")
                continue
            values = np.full(realizations, np.nan)
            present = np.zeros(realizations, dtype=bool)
            for r, row in enumerate(rows):
                if (take is None or r in take) and name in row and row[name][0] == 1:
                    values[r], present[r] = row[name][1], True
            columns[name] = (values, present)
        for name, (values, present) in columns.items():
            n = int(present.sum())
            if n < realizations - 2:
                continue
            status = status_of(name, pool)
            if status == "IS_UNCERTAINTY":
                continue
            v = values[present]
            sd = float(np.std(v, ddof=1))
            item = {"family": family(name), "status": status, "sd": sd, "name": f"{kind}/{name}", "n": n}
            se_feature, factor = se_name(name)
            if status == "PROPAGATED" and se_feature in columns:
                se_v, se_p = columns[se_feature]
                both = present & se_p
                if both.sum() >= realizations - 2:
                    se = _rms(se_v[both] * factor)   # AC-34: no underflow of se^2
                    item.update({"se": se, "ratio": sd / se if se > 0 else (0.0 if sd == 0 else math.inf),
                                 "verdict": _verdict_each(values[both], se_v[both] * factor)})
            if status in ("DISCRETE", "BOUNDED"):
                item["modal_share"] = Counter(v.tolist()).most_common(1)[0][1] / n
            features.append(item)
        for name in sorted(set().union(*aggregated)):
            vals = [row[name][1] for row in aggregated if name in row and row[name][0] == 1]
            if len(vals) >= realizations - 2:
                features.append({"family": family(f"aggregated:{name}"), "status": "UNDETERMINED",
                                 "sd": float(np.std(vals, ddof=1))})
        # grammar relations on the stable features: propagated SE vs spread
        generated = generate([n for n in columns if status_of(n, pool) != "IS_UNCERTAINTY"])
        if len(generated) > relations:
            generated = [generated[i] for i in sorted(rng.choice(len(generated), relations, replace=False))]
        duration = np.full(realizations, seconds)
        for relation in generated:
            if not all(i in columns for i in relation["inputs"]):
                continue
            if relation["op"] in ("power", "lin"):
                # D11: lambda is a slope over independent units; the realizations of one segment do not
                # identify it, and lambda = 1 would silently be another operator (logratio / diff, tested apart)
                coefficient_skipped["COEFFICIENT_NOT_IDENTIFIABLE_IN_PERTURBATION"] += 1
                continue
            if relation["op"] == "interaction":
                # the medians are constants of the definition here (fixed over the realizations, their own SE
                # 0): the audit compares the *measurement* error with the spread, both of one segment
                take = np.logical_and.reduce([columns[i][1] for i in relation["inputs"]])
                if not take.any():
                    continue
                fitted = {**relation, "medians": [float(np.median(columns[i][0][take])) for i in relation["inputs"]],
                          "medians_se": [0.0, 0.0]}
                values, present, extra = evaluate_fitted(fitted, columns, duration, with_uncertainty=True)
            else:
                values, present, extra = evaluate(relation, columns, duration, with_uncertainty=True)
            n = int(present.sum())
            if n < realizations - 2:
                continue
            sd = float(np.std(values[present], ddof=1))
            known = bool(np.all(np.isfinite(extra["se"][present])))   # D9: every row's SE, not the column
            item = {"family": f"relation:{relation['family']}", "status": "PROPAGATED" if known else "UNDETERMINED",
                    "sd": sd}
            if known:
                se = _rms(extra["se"][present])   # AC-34: no underflow of se^2
                item.update({"se": se, "ratio": sd / se if se > 0 else (0.0 if sd == 0 else math.inf),
                             "verdict": _verdict_each(values[present], extra["se"][present]), "dependent_inputs": bool(extra["dependent_inputs"])})
            relation_items.append(item)
    verdicts = Counter(i["verdict"] for i in features if i.get("verdict"))
    rel_verdicts = Counter(i["verdict"] for i in relation_items if i.get("verdict"))
    return {"signals": list(signals), "realizations": realizations, "snr_db": snr_db, "alpha": ALPHA,
            "resolutions_s": list(resolutions), "mode": mode, "unstable_component_sets": sorted(set(unstable)),
            "features": {"compared": sum(verdicts.values()), **{k.lower(): v for k, v in verdicts.items()},
                         "per_family": _summarise(features)},
            "relations": {"evaluated": len(relation_items), "compared": sum(rel_verdicts.values()),
                          "not_evaluated": dict(coefficient_skipped),
                          **{k.lower(): v for k, v in rel_verdicts.items()}, "per_family": _summarise(relation_items)},
            **({"items": features + relation_items} if details else {})}


__all__ = ["inventory", "status_of", "perturbation_sensitivity", "STATUSES", "family"]
