"""Etapa D3: contraste între foneme (unul-contra-restului, pe perechi), perechile cele mai grele, grupurile
formate din date și cele trei căi de descoperire (cerințele 24 și 28).

Contrast of labels ``a`` and ``b`` on one property, inside every unit that has both (the unit's own level
cancels in the difference, whatever its size)::

    d_u(a, b) = (mean_u(a) - mean_u(b)) / s

``s`` is the pooled within-cell standard deviation (unit x label cells with >= 2 rows) of the property:
``d`` is dimensionless. Across units (independent): mean, standard error, Student-t interval and p-value
(df = units - 1), the share of units whose sign agrees with the mean and the counterexample units. A pair is
*separated* when its BH-corrected p-value passes and the lower bound of ``|d|`` reaches ``D_MIN`` -- the
standardised difference equivalent to the stage-D effect size (omega^2 = d^2 / (d^2 + 4) -> ``d =
2 sqrt(e / (1 - e))`` = 0.505 for e = 0.06; not a new threshold). One-vs-rest: ``a`` against the mean of the
unit's other labels.

Hardest pairs: the pairs whose best separation over all properties is smallest. Groups: the connected
components of the graph "no property separates a from b" -- phonemes the measured space does not yet tell
apart, found from the data, never declared.

Paths (requirement 24): NATIVE_STABILITY -- a property with a bounded small unit share and a phonetic
effect (class LABEL with intervals; gain > 0 is not required); CANCELLATION -- a relation whose reduction
of the unit share is significant (see :mod:`phonolab.cancellation`); COMPLEMENTARY -- properties whose
*separated pairs* complete each other: R1 AND R2 separate pairs that neither separates alone (greedy cover
of the pairs; no thresholds or predicates are optimised here).
"""

from __future__ import annotations

import math
import warnings
from collections import Counter
from collections import defaultdict

import numpy as np
from scipy.stats import t as t_dist

from .decompose import EFFECT_SIZE

D_MIN = 2 * math.sqrt(EFFECT_SIZE / (1 - EFFECT_SIZE))


def _bh_mask(p: np.ndarray, alpha: float = 0.05) -> np.ndarray:
    flat = p.ravel()
    ok = np.isfinite(flat)
    out = np.zeros(flat.shape, dtype=bool)
    if not ok.any():
        return out.reshape(p.shape)
    idx = np.flatnonzero(ok)
    order = idx[np.argsort(flat[idx])]
    m = len(order)
    passed = flat[order] <= alpha * np.arange(1, m + 1) / m
    if passed.any():
        out[order[: np.flatnonzero(passed).max() + 1]] = True
    return out.reshape(p.shape)


def cell_means(values: np.ndarray, present: np.ndarray, unit: np.ndarray, label: np.ndarray, labels: list[str],
               units: list[str]) -> tuple[np.ndarray, float]:
    """Unit x label matrix of means (NaN where absent) and the pooled within-cell SD."""
    rows = present & np.isfinite(values)
    ui = {u: i for i, u in enumerate(units)}
    li = {lab: j for j, lab in enumerate(labels)}
    U, L = len(units), len(labels)
    r_u = np.array([ui[u] for u in unit[rows]], dtype=np.int64)
    r_l = np.array([li[lab] for lab in label[rows]], dtype=np.int64)
    y = values[rows]
    cell = r_u * L + r_l
    n = np.bincount(cell, minlength=U * L).astype(float)
    s1 = np.bincount(cell, weights=y, minlength=U * L)
    s2 = np.bincount(cell, weights=y * y, minlength=U * L)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = s1 / n
        ss = s2 - n * mean ** 2
    ok = n >= 2
    df = float(np.sum(n[ok] - 1))
    sd = math.sqrt(max(float(np.sum(ss[ok])), 0.0) / df) if df > 0 else math.nan
    return np.where(n > 0, mean, np.nan).reshape(U, L), sd


def contrasts(values: np.ndarray, present: np.ndarray, unit: np.ndarray, label: np.ndarray, *, labels: list[str],
              units: list[str], min_units: int = 5) -> dict | None:
    """Pairwise and one-vs-rest within-unit standardised contrasts of one property (see the module docstring)."""
    M, sd = cell_means(values, present, unit, label, labels, units)
    if not math.isfinite(sd) or sd <= 0:
        return None
    Z = M / sd
    D = Z[:, :, None] - Z[:, None, :]                                     # U x L x L
    n = np.sum(np.isfinite(D), axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        with warnings.catch_warnings():               # pairs never observed together give NaN, handled below
            warnings.simplefilter("ignore", RuntimeWarning)
            mean = np.nanmean(np.where(n[None] > 0, D, np.nan), axis=0)
            sdd = np.nanstd(np.where(n[None] > 1, D, np.nan), axis=0, ddof=1)
        se = sdd / np.sqrt(n)
        tstat = mean / se
    df = np.maximum(n - 1, 1)
    p = np.where(n >= min_units, 2 * t_dist.sf(np.abs(tstat), df), np.nan)
    p = np.where(np.isfinite(p), p, np.nan)
    p[(n >= min_units) & (se == 0) & (mean != 0)] = 0.0
    half = t_dist.ppf(0.975, df) * se
    lower_abs = np.maximum(np.abs(mean) - half, 0.0)
    agree = np.nansum(np.sign(D) == np.sign(mean)[None], axis=0) / np.maximum(n, 1)
    # one-vs-rest: label against the mean of the unit's other labels
    rest = []
    for j in range(len(labels)):
        others = np.delete(Z, j, axis=1)
        # units with no other label give NaN (excluded below), without numpy's empty-slice warning
        seen = np.isfinite(others).sum(axis=1)
        d = Z[:, j] - np.nansum(np.where(np.isfinite(others), others, 0.0), axis=1) / np.where(seen > 0, seen, np.nan)
        d = d[np.isfinite(d)]
        if len(d) >= min_units:
            m, s = float(d.mean()), float(d.std(ddof=1)) / math.sqrt(len(d))
            pv = float(2 * t_dist.sf(abs(m / s), len(d) - 1)) if s > 0 else (0.0 if m != 0 else 1.0)
            hw = float(t_dist.ppf(0.975, len(d) - 1)) * s
            rest.append({"label": labels[j], "units": len(d), "d": m, "ci95": [m - hw, m + hw], "p_value": pv,
                         "agreeing_fraction": float(np.mean(np.sign(d) == np.sign(m))) if m != 0 else 0.0})
    return {"sd_within": sd, "n": n, "mean": mean, "lower_abs": lower_abs, "p": p, "agree": agree, "rest": rest, "D": D}


def analyze_contrasts(columns: dict, names: list[str], design, mask: np.ndarray, *, min_units: int = 5,
                      alpha: float = 0.05, top: int = 10, sensitive: set | None = None, shares: dict | None = None) -> dict:
    """Contrasts of every property in ``names`` on the rows in ``mask`` (discovery): separated pairs per
    property (BH over every property x pair test), the hardest pairs, data-driven groups, per-label best
    properties (one-vs-rest), counterexample units, the complementary cover."""
    unit, label = design.unit[mask], design.label[mask]
    labels = sorted(set(label.tolist()))
    units = sorted(set(unit.tolist()))
    L = len(labels)
    iu = np.triu_indices(L, 1)
    per = {}
    p_all = []
    for name in names:
        values, present = columns[name]
        c = contrasts(values[mask], present[mask], unit, label, labels=labels, units=units, min_units=min_units)
        if c is None:
            continue
        c.pop("D")                                   # U x L x L: recomputed only for the reported pairs
        per[name] = c
        p_all.append(c["p"][iu])
    if not per:
        return {"properties": 0}
    P = np.vstack(p_all)
    passed = _bh_mask(P, alpha)
    sep = {}
    best = np.zeros(len(iu[0]))
    best_name = [None] * len(iu[0])
    rest_p, rest_items = [], []
    for k, (name, c) in enumerate(per.items()):
        low = c["lower_abs"][iu]
        ok = passed[k] & (low >= D_MIN)
        sep[name] = set(np.flatnonzero(ok).tolist())
        better = ok & (low > best)
        best = np.where(better, low, best)
        for i in np.flatnonzero(better):
            best_name[i] = name
        for item in c["rest"]:
            rest_p.append(item["p_value"])
            rest_items.append((name, item))
    rest_pass = _bh_mask(np.asarray(rest_p, dtype=float), alpha) if rest_p else np.zeros(0, dtype=bool)
    by_label = defaultdict(list)
    for ok, (name, item) in zip(rest_pass, rest_items):
        lower = min(abs(item["ci95"][0]), abs(item["ci95"][1])) if item["ci95"][0] * item["ci95"][1] > 0 else 0.0
        if ok and lower >= D_MIN:
            by_label[item["label"]].append({"feature": name, **item, "lower_abs": lower,
                                            "unit_total": (shares or {}).get(name, {}).get("unit_total"),
                                            "recording_sensitive": bool(sensitive and _sensitive(name, sensitive))})
    pairs = [(labels[a], labels[b]) for a, b in zip(*iu)]
    tested = np.isfinite(P).any(axis=0)
    hardest = sorted(((best[i], pairs[i]) for i in range(len(pairs)) if tested[i]), key=lambda x: (x[0], x[1]))
    # groups: connected components of "not separated by any property"
    parent = list(range(L))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, (a, b) in enumerate(zip(*iu)):
        if tested[i] and best[i] == 0:
            parent[find(a)] = find(b)
    groups = defaultdict(list)
    for j in range(L):
        groups[find(j)].append(labels[j])
    # counterexamples: units whose sign disagrees with the mean for separated pairs (most separating property)
    counter = []
    for i in np.argsort(-best)[: 3 * top]:
        name = best_name[i]
        if name is None:
            continue
        values, present = columns[name]
        c = contrasts(values[mask], present[mask], unit, label, labels=labels, units=units, min_units=min_units)
        a, b = iu[0][i], iu[1][i]
        d = c["D"][:, a, b]
        m = c["mean"][a, b]
        bad = [units[u] for u in np.flatnonzero(np.isfinite(d) & (np.sign(d) != np.sign(m)))]
        counter.append({"pair": pairs[i], "feature": name, "d": float(m), "units": int(c["n"][a, b]),
                        "agreeing_fraction": float(c["agree"][a, b]),
                        "counterexample_units": len(bad), "counterexample_examples": bad[:5]})
    cover = complementary_cover(sep, len(pairs), sensitive=sensitive)
    for item in cover["steps"]:
        item["pairs_added_examples"] = [pairs[i] for i in item.pop("pairs_added_index")[:8]]
    return {"properties": len(per), "labels": labels, "pairs": len(pairs), "pairs_tested": int(tested.sum()),
            "d_min": D_MIN, "separated_pairs_any": int(np.sum(best > 0)),
            "hardest_pairs": [{"pair": p, "best_lower_abs_d": float(v), "feature": best_name[pairs.index(p)]}
                              for v, p in hardest[: 3 * top]],
            "never_separated": [p for v, p in hardest if v == 0],
            "groups_not_separated": sorted((g for g in groups.values() if len(g) > 1), key=lambda g: (-len(g), g)),
            "one_vs_rest": {lab: sorted(items, key=lambda x: -x["lower_abs"])[:top] for lab, items in sorted(by_label.items())},
            "labels_without_one_vs_rest_property": [lab for lab in labels if lab not in by_label],
            "counterexamples": counter[:top * 3],
            "complementary": cover,
            "separated_by_feature": {name: len(s) for name, s in sorted(sep.items(), key=lambda x: -len(x[1]))[:50]}}


def _sensitive(name: str, sensitive: set) -> bool:
    return name.rsplit(":", 1)[-1] in sensitive


def complementary_cover(sep: dict, n_pairs: int, *, sensitive: set | None = None, steps: int = 12) -> dict:
    """Greedy cover of the separated pairs: each step adds the property separating the most pairs not yet
    separated (recording-sensitive phase properties are not used). A step's property is COMPLEMENTARY to the
    previous ones: together (R1 AND R2 ...) they separate pairs none of them separates alone."""
    usable = {n: s for n, s in sep.items() if s and not (sensitive and _sensitive(n, sensitive))}
    covered: set = set()
    out = []
    for _ in range(steps):
        if not usable:
            break
        name, s = max(usable.items(), key=lambda kv: (len(kv[1] - covered), kv[0]))
        gain = s - covered
        if not gain:
            break
        out.append({"feature": name, "pairs_alone": len(s), "pairs_added": len(gain), "pairs_added_index": sorted(gain)})
        covered |= s
        usable.pop(name)
    best_single = max((len(s) for s in usable.values()), default=0)
    best_single = max(best_single, max((x["pairs_alone"] for x in out), default=0))
    return {"steps": out, "pairs_covered": len(covered), "pairs_total": n_pairs, "best_single_property": best_single,
            "complementary_gain": len(covered) - best_single}


def paths(results: dict, cancellation: dict | None, contrast: dict | None, *, sensitive: set | None = None,
          held_out: dict | None = None) -> dict:
    """The three discovery paths (requirement 24) with their values, uncertainty and provenance.

    NATIVE_STABILITY: features classified LABEL on discovery (unit share bounded below the effect size, the
    within-unit label test passed), with their held-out re-estimation when one exists (``held_out``;
    exploratory, see the protocol). Features whose discovery decomposition is numerically identical
    (the same values measured in two modes, e.g. a component at 64 ms with a full-support window in both
    ``internal`` and ``isolated``) are listed once, with ``identical_to``."""
    held_out = held_out or {}
    native, seen = [], {}
    for name, r in sorted(results.items()):
        if r.get("class") == "LABEL" and r.get("unit_total_ci95") is not None:
            label = (r.get("blocks", {}).get("label") or {}).get("omega2")
            key = (r.get("rows"), r.get("units"), r.get("unit_total"), label, r.get("labels_covered"))
            if key in seen:
                seen[key]["identical_to"].append(name)
                continue
            h = held_out.get(name) or {}
            item = {"feature": name, "unit_total": r.get("unit_total"), "unit_total_ci95": r.get("unit_total_ci95"),
                    "unit_ci95": (r.get("blocks", {}).get("unit") or {}).get("ci95"), "label": label,
                    "within_label_ci95": (r.get("within_unit_label_test") or {}).get("effect_ci95"),
                    "labels_covered": r.get("labels_covered"), "coverage_biased": r.get("coverage_biased"),
                    "recording_sensitive": bool(sensitive and _sensitive(name, sensitive)),
                    "held_out_class": h.get("class") if h else None,
                    "held_out_unit_total_ci95": h.get("unit_total_ci95") if h else None,
                    "held_out_within_label_ci95": ((h.get("within_unit_label_test") or {}).get("effect_ci95")) if h else None,
                    "identical_to": [],
                    "provenance": "discovery decomposition (bootstrap over units, within-unit label test, BH)"
                                  + ("; held-out re-estimation (exploratory)" if h else "")}
            seen[key] = item
            native.append(item)
    cancel = []
    for e in (cancellation or {}).get("evaluated", []):
        cancel.append({"relation": e["name"], "path": e.get("path"), "status": e["status"],
                       "reduction_type": e.get("reduction_type"), "lambda": e.get("lambda"),
                       "delta": ((e.get("paired") or {}).get("raw") or {}).get("delta"),
                       "delta_ci95": ((e.get("paired") or {}).get("raw") or {}).get("delta_ci95"),
                       "provenance": "discovery relation, held-out paired re-estimation"})
    comp = (contrast or {}).get("complementary") or {}
    covered = Counter(min(int(x["labels_covered"] or 0), 10) for x in native)
    return {"NATIVE_STABILITY": {
                "count": len(native), "duplicates_removed": sum(len(x["identical_to"]) for x in native),
                "held_out_classes": dict(Counter(x["held_out_class"] or "NOT_RE_ESTIMATED" for x in native).most_common()),
                "labels_covered_distribution": {("10+" if k == 10 else str(k)): v for k, v in sorted(covered.items())},
                "coverage_biased": sum(1 for x in native if x["coverage_biased"]),
                "items": sorted(native, key=lambda x: -(x["label"] or 0))},
            "CANCELLATION": {"count": len(cancel), "items": cancel},
            "COMPLEMENTARY": {"count": len(comp.get("steps", [])), "cover": comp},
            "note": "none of these is an accepted invariant: discovery / compromised held-out evidence only"}


__all__ = ["D_MIN", "cell_means", "contrasts", "analyze_contrasts", "complementary_cover", "paths"]
