"""Etapele D3 / D4: contraste între foneme (unul-contra-restului, pe perechi), perechile cele mai grele, grupurile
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

Exclusivity (requirement 13, D4; :func:`exclusivity`): beyond the mean contrast, the overlap of the
distributions (AUC, OVL) of each label against the others on unit-centred values, the rival class (the most
overlapping other label), the measurability of the property for the label and for the others, and unit
bootstrap intervals of the best properties; rare labels are kept and flagged.
"""

from __future__ import annotations

import math
import warnings
from collections import Counter
from collections import defaultdict

import numpy as np
from scipy.stats import t as t_dist

from .decompose import EFFECT_SIZE
from .surfaces import ABSENT, EXCLUDED, PRESENT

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
    exclusive = exclusivity(columns, list(per), design, mask, min_units=min_units, top=top, sensitive=sensitive)
    for item in cover["steps"]:
        index = item.pop("pairs_added_index")
        item["pairs_added_examples"] = [pairs[i] for i in index[:8]]
        # D10: every pair the step adds, with its discovery direction (the held-out check, :func:`verify_cover`)
        mean = per[item["feature"]]["mean"]
        item["pairs_added_pairs"] = [{"pair": list(pairs[i]), "d": float(mean[iu[0][i], iu[1][i]])} for i in index]
    return {"properties": len(per), "labels": labels, "pairs": len(pairs), "pairs_tested": int(tested.sum()),
            "d_min": D_MIN, "separated_pairs_any": int(np.sum(best > 0)),
            "hardest_pairs": [{"pair": p, "best_lower_abs_d": float(v), "feature": best_name[pairs.index(p)]}
                              for v, p in hardest[: 3 * top]],
            "never_separated": [p for v, p in hardest if v == 0],
            "groups_not_separated": sorted((g for g in groups.values() if len(g) > 1), key=lambda g: (-len(g), g)),
            "one_vs_rest": {lab: sorted(items, key=lambda x: -x["lower_abs"])[:top] for lab, items in sorted(by_label.items())},
            "labels_without_one_vs_rest_property": [lab for lab in labels if lab not in by_label],
            "counterexamples": counter[:top * 3],
            "complementary": cover, "exclusivity": exclusive,
            "separated_by_feature": {name: len(s) for name, s in sorted(sep.items(), key=lambda x: -len(x[1]))[:50]}}


def _auc(a: np.ndarray, b: np.ndarray) -> float:
    """P(A > B) + P(A = B) / 2 (Mann-Whitney, ties shared)."""
    from scipy.stats import rankdata

    if not len(a) or not len(b):
        return math.nan
    ranks = rankdata(np.concatenate([a, b]))
    return float((ranks[: len(a)].sum() - len(a) * (len(a) + 1) / 2) / (len(a) * len(b)))


def _histograms(z: np.ndarray, groups: np.ndarray, count: int) -> np.ndarray:
    """Per group, the share of its values in each of ``bins`` equal-count bins of the pooled values (bins =
    the square root of the smallest group size, between 5 and 20: the overlap estimator's resolution follows
    the data it has)."""
    sizes = np.bincount(groups, minlength=count)
    smallest = int(sizes[sizes > 0].min()) if (sizes > 0).any() else 0
    bins = int(min(20, max(5, round(math.sqrt(max(smallest, 1))))))
    edges = np.unique(np.quantile(z, np.linspace(0, 1, bins + 1)))
    which = np.clip(np.searchsorted(edges, z, side="right") - 1, 0, max(len(edges) - 2, 0))
    H = np.zeros((count, max(len(edges) - 1, 1)))
    np.add.at(H, (groups, which), 1.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return H / H.sum(axis=1, keepdims=True)


def exclusivity(columns: dict, names: list[str], design, mask: np.ndarray, *, min_units: int = 5, top: int = 10,
                bootstrap: int = 200, seed: int = 0, sensitive: set | None = None) -> dict:
    """Exclusivity of each property for each phoneme beyond the mean contrast (requirement 13).

    Values are centred within units (the unit's mean of its label cell means is removed, then divided by the
    pooled within-cell SD), so a speaker / recording level never separates labels. Per property and label:

    * ``auc`` -- P(value of the label > value of the other labels) on the centred values; the separation
      potential is ``2 |auc - 1/2|`` (0 = identical distributions, 1 = disjoint);
    * ``ovl`` -- overlap coefficient of the two distributions (sum of the minima of their shares over
      equal-count bins of the pooled values; 1 = identical, 0 = disjoint);
    * the RIVAL class -- the other label whose distribution overlaps the label's most (pairwise OVL);
    * D11 (PAS 9), the four states kept apart: ``measurable`` -- the share of the label's non-EXCLUDED rows
      where the property's state was *decided* (PRESENT or ABSENT; UNMEASURABLE rows are a property of the sound,
      reported, never imputed, and never counted as absences), against the other labels' share; ``presence`` --
      PRESENT / (PRESENT + ABSENT), the same for the rival; a column stored without states has no ABSENT rows
      (:func:`phonolab.grammar.column_states`).

    The ``top`` properties of each label by potential get a unit bootstrap interval of the AUC (units
    resampled with replacement). Labels with fewer than ``min_units`` units are kept and flagged RARE (their
    intervals are reported, never used to drop them). Recording-sensitive phase properties are flagged."""
    rng = np.random.default_rng(seed)
    unit, label = design.unit[mask], design.label[mask]
    labels = sorted(set(label.tolist()))
    units = sorted(set(unit.tolist()))
    li = {lab: j for j, lab in enumerate(labels)}
    ui = {u: i for i, u in enumerate(units)}
    lab_idx = np.array([li[x] for x in label], dtype=np.int64)
    unit_idx = np.array([ui[x] for x in unit], dtype=np.int64)
    L = len(labels)
    per_label = defaultdict(list)
    measurability = defaultdict(list)
    centred_of = {}
    from .grammar import column_states

    for name in names:
        values, present = columns[name]
        v, ok = values[mask], present[mask] & np.isfinite(values[mask])
        if ok.sum() < 10:
            continue
        st = column_states(columns, name)[mask]
        decided_of = np.bincount(lab_idx[(st == PRESENT) | (st == ABSENT)], minlength=L)
        present_of = np.bincount(lab_idx[st == PRESENT], minlength=L)
        eligible_of = np.bincount(lab_idx[st != EXCLUDED], minlength=L)
        M, sd = cell_means(v, ok, unit, label, labels, units)
        if not math.isfinite(sd) or sd <= 0:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            centre = np.nanmean(M, axis=1)
        z = (v[ok] - centre[unit_idx[ok]]) / sd
        g = lab_idx[ok]
        good = np.isfinite(z)
        z, g = z[good], g[good]
        if len(z) < 10:
            continue
        H = _histograms(z, g, L)
        overlap = np.minimum(H[:, None, :], H[None, :, :]).sum(axis=2)
        counts = np.bincount(g, minlength=L)
        centred_of[name] = (z, g, unit_idx[ok][good])

        def share(num, den, j=None):
            if j is None:
                return float(num.sum() / den.sum()) if den.sum() else math.nan
            if j < 0:
                return math.nan
            return float(num[j] / den[j]) if den[j] else math.nan

        def rest_share(num, den, j):
            d = den.sum() - den[j]
            return float((num.sum() - num[j]) / d) if d else math.nan

        for j in range(L):
            own = share(decided_of, eligible_of, j)
            other = rest_share(decided_of, eligible_of, j)
            measurability[labels[j]].append((name, own, other))
            if counts[j] < 2 or counts.sum() - counts[j] < 2:
                continue
            a, b = z[g == j], z[g != j]
            auc = _auc(a, b)
            rest = np.where(np.arange(L) != j)[0]
            pooled = _histograms(z, (g != j).astype(np.int64), 2)       # 0 = the label, 1 = the others
            ovl = float(np.minimum(pooled[0], pooled[1]).sum())
            seen = [k for k in rest if counts[k] >= 2]
            rival = max(seen, key=lambda k: overlap[j, k]) if seen else None
            per_label[labels[j]].append({
                "feature": name, "auc": auc, "potential": abs(2 * auc - 1), "ovl": ovl,
                "rival": labels[rival] if rival is not None else None,
                "rival_ovl": float(overlap[j, rival]) if rival is not None else None,
                "rival_presence": share(present_of, decided_of, rival) if rival is not None else None,
                "rows": int(counts[j]), "measurable": own, "measurable_other": other,
                "presence": share(present_of, decided_of, j), "presence_other": rest_share(present_of, decided_of, j),
                "unmeasurable_rows": int(eligible_of[j] - decided_of[j]),
                "basis": "auc / ovl / rival on the PRESENT values; measurable = decided / non-excluded; presence = "
                         "PRESENT / decided",
                "recording_sensitive": bool(sensitive and _sensitive(name, sensitive))})
    out = {}
    label_units = {lab: len(set(unit[label == lab].tolist())) for lab in labels}

    def label_units_of(lab):
        return label_units[lab]
    for lab in labels:
        items = sorted(per_label.get(lab, []), key=lambda x: (-x["potential"], x["feature"]))
        best = items[:top]
        for item in best[:5]:
            z, g, uu = centred_of[item["feature"]]
            j = li[lab]
            members = [np.flatnonzero(uu == u) for u in np.unique(uu)]
            boot = []
            for _ in range(bootstrap):
                pick = np.concatenate([members[k] for k in rng.integers(0, len(members), len(members))])
                a, b = z[pick][g[pick] == j], z[pick][g[pick] != j]
                if len(a) and len(b):
                    boot.append(_auc(a, b))
            if len(boot) >= 20:
                item["auc_ci95"] = [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]
                item["auc_ci_excludes_half"] = bool(item["auc_ci95"][0] > 0.5 or item["auc_ci95"][1] < 0.5)
            if label_units_of(lab) < min_units:
                item["rare_research"] = rare_label_evidence(z, g, uu, j, item.get("auc"), boot)
        gaps = sorted(measurability.get(lab, []), key=lambda x: -(x[2] - x[1]))
        rivals = Counter(item["rival"] for item in items[:50] if item["rival"])
        out[lab] = {"units": label_units[lab], "rare": label_units[lab] < min_units, "properties": len(items),
                    "max_potential": best[0]["potential"] if best else None, "best": best,
                    "most_frequent_rival": rivals.most_common(1)[0][0] if rivals else None,
                    "rivals_top50": dict(rivals.most_common(5)),
                    "unmeasurable_here_measurable_elsewhere": [
                        {"feature": n, "measurable": own, "measurable_other": other} for n, own, other in gaps[:top]
                        if other - own > 0]}
    return {"labels": labels, "rare_labels": [lab for lab in labels if label_units[lab] < min_units],
            "min_units": min_units, "bootstrap": bootstrap, "per_label": out,
            "rival_pairs": sorted({tuple(sorted((lab, v["most_frequent_rival"]))) for lab, v in out.items()
                                   if v["most_frequent_rival"]})}


def rare_label_evidence(z: np.ndarray, g: np.ndarray, units: np.ndarray, j: int, auc: float | None,
                        boot: list) -> dict:
    """Exploratory evidence for a RARE label (fewer units than the inference needs; D5): never a confirmation,
    never discarded. Inside each unit that has the label, the label's median centred value against the
    median of the unit's other labels (a within-unit comparison: the speaker / recording cancels); the share
    of those units where the label is higher, the exact two-sided sign test (exploratory, uncorrected), and
    the number of units at which the unit-bootstrap interval of the AUC would exclude 1/2 if the observed
    effect and per-unit spread held (``n (1.96 se / |auc - 1/2|)^2``; None when the effect is nil)."""
    from scipy.stats import binomtest

    signs = []
    for u in np.unique(units[g == j]):
        here = units == u
        own, other = z[here & (g == j)], z[here & (g != j)]
        if len(own) and len(other):
            d = float(np.median(own) - np.median(other))
            if d != 0:
                signs.append(d > 0)
    n = len(signs)
    out = {"status": "EXPLORATORY_RARE", "units_compared": n,
           "within_unit_higher_share": float(np.mean(signs)) if n else None,
           "sign_test_p": float(binomtest(int(sum(signs)), n, 0.5).pvalue) if n else None}
    if auc is not None and len(boot) >= 20 and abs(auc - 0.5) > 0:
        se = float(np.std(boot, ddof=1))
        units_now = len(np.unique(units))
        out["units_needed_for_auc_interval_to_exclude_half"] = (
            int(math.ceil(units_now * (1.96 * se / abs(auc - 0.5)) ** 2)) if se > 0 else units_now)
    else:
        out["units_needed_for_auc_interval_to_exclude_half"] = None
    return out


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


def _common_pair_tests(columns: dict, features: list[str], design, mask: np.ndarray, labels: list[str],
                       min_units: int) -> dict:
    """D11: within-unit contrasts of several properties on a *common* universe -- for every label pair, the
    held-out units where every property has both labels measured; each property tested on exactly those units
    (same units, same pairs, same t test as :func:`contrasts`). Pairs with fewer than ``min_units`` common units
    (or a property without a within-cell SD) are outside the universe."""
    unit, label = design.unit[mask], design.label[mask]
    units = sorted(set(unit.tolist()))
    iu = np.triu_indices(len(labels), 1)
    Z = []
    for name in features:
        values, present = columns[name]
        M, sd = cell_means(values[mask], present[mask], unit, label, list(labels), units)
        Z.append(M / sd if math.isfinite(sd) and sd > 0 else np.full_like(M, np.nan))
    Z = np.stack(Z)                                                   # S x U x L
    D = Z[:, :, iu[0]] - Z[:, :, iu[1]]                               # S x U x P
    common = np.all(np.isfinite(D), axis=0)                           # U x P
    n = common.sum(axis=0)
    universe = n >= min_units
    S, P = D.shape[0], D.shape[2]
    mean, p, lower = np.full((S, P), np.nan), np.full((S, P), np.nan), np.zeros((S, P))
    for k in np.flatnonzero(universe):
        rows = common[:, k]
        d = D[:, rows, k]                                             # S x n
        m = d.mean(axis=1)
        se = d.std(axis=1, ddof=1) / math.sqrt(n[k])
        with np.errstate(invalid="ignore", divide="ignore"):
            tstat = m / se
        pk = 2 * t_dist.sf(np.abs(tstat), n[k] - 1)
        pk = np.where(se == 0, np.where(m != 0, 0.0, 1.0), pk)
        mean[:, k], p[:, k] = m, pk
        lower[:, k] = np.maximum(np.abs(m) - t_dist.ppf(0.975, n[k] - 1) * np.where(se > 0, se, 0.0), 0.0)
    return {"pairs": [(labels[i], labels[j]) for i, j in zip(*iu)], "universe": universe, "units": n,
            "mean": mean, "p": p, "lower_abs": lower, "held_out_units": len(units)}


def verify_cover(columns: dict, cover: dict | None, design, mask: np.ndarray, *, labels: list[str] | None,
                 min_units: int = 5, alpha: float = 0.05) -> dict:
    """Held-out check of the complementary cover (D10, requirement 24; exploratory, see the protocol).

    Two questions, kept apart (D11, PAS 9):

    * **reproduction** -- every pair a step added on discovery is re-tested on the ``mask`` rows (held-out) with
      the same within-unit contrast and rule (BH over these step x added-pair tests, ``|d|`` lower bound >=
      :data:`D_MIN`) and must keep its discovery direction;
    * **complementarity** -- the union of the steps and the best single step are judged on *one* universe: the
      label pairs testable for every step on the same held-out units (:func:`_common_pair_tests`: per pair, the
      units where every step's property has both labels), one BH family over every step x universe pair, the
      same :data:`D_MIN` criterion; gain = pairs separated by the union minus those of the best single step.

    Nothing is selected on held-out: the steps (and the best-single candidates) are the discovery cover's."""
    steps = (cover or {}).get("steps") or []
    if not steps or not labels:
        return {"status": "NO_COVER", "steps": []}
    unit, label = design.unit[mask], design.label[mask]
    units = sorted(set(unit.tolist()))
    index = {lab: j for j, lab in enumerate(labels)}
    # reproduction of the pairs each step added (own BH family)
    tests, per_step = [], []
    for step in steps:
        values, present = columns[step["feature"]]
        c = contrasts(values[mask], present[mask], unit, label, labels=list(labels), units=units, min_units=min_units)
        per_step.append(c)
        for item in step.get("pairs_added_pairs") or []:
            a, b = (index.get(x) for x in item["pair"])
            p = math.nan if c is None or a is None or b is None else float(c["p"][a, b])
            tests.append(p)
    passed = _bh_mask(np.asarray(tests, dtype=float), alpha) if tests else np.zeros(0, dtype=bool)
    out, k, reproduced = [], 0, set()
    for step, c in zip(steps, per_step):
        replicated, opposite, untestable = [], 0, 0
        for item in step.get("pairs_added_pairs") or []:
            a, b = (index.get(x) for x in item["pair"])
            ok = bool(passed[k]) if math.isfinite(tests[k]) else None
            k += 1
            if ok is None:
                untestable += 1
                continue
            d = float(c["mean"][a, b])
            if ok and c["lower_abs"][a, b] >= D_MIN and np.sign(d) == np.sign(item["d"]):
                replicated.append(tuple(item["pair"]))
            elif ok and np.sign(d) != np.sign(item["d"]):
                opposite += 1
        reproduced |= set(replicated)
        out.append({"feature": step["feature"], "pairs_added": len(step.get("pairs_added_pairs") or []),
                    "replicated_held_out": len(replicated), "opposite_direction": opposite, "untestable": untestable})
    # complementarity on one universe (same pairs, units, BH family and criterion for the union and every step)
    common = _common_pair_tests(columns, [s["feature"] for s in steps], design, mask, list(labels), min_units)
    universe = common["universe"]
    P = np.where(universe[None, :], common["p"], np.nan)
    separated = _bh_mask(P, alpha) & (common["lower_abs"] >= D_MIN) & universe[None, :]
    alone = separated.sum(axis=1)
    union = int(np.any(separated, axis=0).sum())
    best_single = int(alone.max()) if len(alone) else 0
    for item, count in zip(out, alone):
        item["separated_alone_common_universe"] = int(count)
    gain = union - best_single
    testable = bool(universe.any())
    return {"status": ("NOT_TESTABLE_HELD_OUT" if not testable else
                       "COMPLEMENTARY_REPLICATED_HELD_OUT" if union and gain > 0 else "COMPLEMENTARITY_NOT_REPLICATED"),
            "steps": out,
            "reproduction": {"pairs_reproduced": len(reproduced), "tests": len(tests),
                             "testable": int(sum(1 for p in tests if math.isfinite(p))),
                             "rule": "pairs added on discovery, re-tested on held-out: BH over these tests, D_MIN, "
                                     "discovery direction kept"},
            "complementarity": {"universe_pairs": int(universe.sum()), "pairs_total": len(common["pairs"]),
                                "union_separated": union, "best_single_step": best_single,
                                "best_single_feature": steps[int(np.argmax(alone))]["feature"] if len(alone) and best_single else None,
                                "gain": gain, "bh_tests": int(np.isfinite(P).sum()),
                                "min_common_units": int(common["units"][universe].min()) if testable else None,
                                "rule": "one universe (pairs testable for every step on the same held-out units), one "
                                        "BH family over steps x universe pairs, |d| lower bound >= D_MIN for the "
                                        "union and for every single step"},
            "pairs_replicated": len(reproduced), "best_single_step_held_out": best_single,
            "complementary_gain_held_out": gain, "held_out_units": len(units),
            "rule": "reproduction of the discovery pairs and held-out complementarity kept apart; nothing selected "
                    "on held-out"}


def paths(results: dict, cancellation: dict | None, contrast: dict | None, *, sensitive: set | None = None,
          held_out: dict | None = None, phase: dict | None = None, acoustic: dict | None = None,
          independence: str | None = None, cover_held_out: dict | None = None) -> dict:
    """The three discovery paths (requirement 24) with their values, uncertainty and provenance.

    NATIVE_STABILITY: features classified LABEL on discovery (unit share bounded below the effect size, the
    within-unit label test passed), with their held-out re-estimation when one exists (``held_out``;
    exploratory, see the protocol). Features whose discovery decomposition is numerically identical
    (the same values measured in two modes, e.g. a component at 64 ms with a full-support window in both
    ``internal`` and ``isolated``) are listed once, with ``identical_to``.

    D10 (requirement 24): every item of the three paths carries the three separate judgements -- statistical
    (held-out reproduction / confirmation), acoustic (propagated measurement variance against the total:
    ``acoustic``, name -> {"discovery", "held_out"} :func:`phonolab.grammar.stability`) and the independence of
    the validation units (``independence``) -- with its phase-audit class (``phase``) and, for the
    cancellation path, its selection history. ``cover_held_out``: :func:`verify_cover`."""
    from .cancellation import validation_independence
    from .grammar import acoustic_class

    held_out = held_out or {}
    phase = phase or {}
    acoustic = acoustic or {}
    independent = validation_independence(independence)

    def phase_class(name):
        return (phase.get(name.rsplit(":", 1)[-1]) or {}).get("class")

    def acoustic_of(name, part):
        numeric = (acoustic.get(name) or {}).get(part)
        return None if numeric is None else {"status": numeric.get("status"), "class": acoustic_class(numeric),
                                             "reliability": numeric.get("reliability"),
                                             "se_rows_known": numeric.get("se_rows_known"),
                                             "se_rows_undetermined": numeric.get("se_rows_undetermined")}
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
                    "identical_to": [], "phase_class": phase_class(name),
                    "acoustic_discovery": acoustic_of(name, "discovery"), "acoustic_held_out": acoustic_of(name, "held_out"),
                    "provenance": "discovery decomposition (bootstrap over units, within-unit label test, BH)"
                                  + ("; held-out re-estimation (exploratory)" if h else "")}
            acoustic_now = item["acoustic_held_out"] or item["acoustic_discovery"] or {}
            item["verdict"] = {
                "statistical": ("NOT_RE_ESTIMATED" if not h else "REPRODUCED_HELD_OUT_EXPLORATORY"
                                if h.get("class") == "LABEL" else "NOT_REPRODUCED_HELD_OUT"),
                "acoustic": {"ACOUSTICALLY_RELIABLE": "RELIABLE", "UNMEASURABLE": "UNRELIABLE"}.get(
                    acoustic_now.get("class"), "UNDETERMINED"),
                "validation_independence": independent if h else "NOT_VALIDATED"}
            seen[key] = item
            native.append(item)
    cancel = []
    for e in (cancellation or {}).get("evaluated", []):
        cancel.append({"relation": e["name"], "path": e.get("path"), "status": e["status"],
                       "reduction_type": e.get("reduction_type"), "lambda": e.get("lambda"),
                       "delta": ((e.get("paired") or {}).get("raw") or {}).get("delta"),
                       "delta_ci95": ((e.get("paired") or {}).get("raw") or {}).get("delta_ci95"),
                       "verdict": e.get("verdict"), "evidence": e.get("evidence"),
                       "acoustic_class": (e.get("acoustic_reliability") or {}).get("class"),
                       "phase_classes": e.get("phase_classes"), "phase_compensated": bool(e.get("phase_compensated")),
                       "history": e.get("history"), "current_validity": e.get("current_validity"),
                       "provenance": "discovery relation, held-out paired re-estimation"})
    history = (cancellation or {}).get("history") or {}
    comp = (contrast or {}).get("complementary") or {}
    for step in comp.get("steps", []):
        step["phase_class"] = phase_class(step["feature"])
        step["acoustic_discovery"] = acoustic_of(step["feature"], "discovery")
    cover_check = cover_held_out or {"status": "NOT_VERIFIED"}
    covered = Counter(min(int(x["labels_covered"] or 0), 10) for x in native)
    verdicts = {key: dict(Counter("|".join((x.get("verdict") or {}).get(k, "NONE") for k in
                                           ("statistical", "acoustic", "validation_independence")) for x in items))
                for key, items in (("NATIVE_STABILITY", native), ("CANCELLATION", cancel))}
    return {"checks": {
                "NATIVE_STABILITY": "RAN" if results else "NO_RESULTS",
                "CANCELLATION": "RAN" if cancellation else "NOT_RUN (--no-cancellation)",
                "COMPLEMENTARY": ("RAN" if comp.get("steps") else "NO_COVER") + f"; held-out: {cover_check.get('status')}",
                "validation_independence": independent, "verdicts": verdicts},
            "NATIVE_STABILITY": {
                "count": len(native), "duplicates_removed": sum(len(x["identical_to"]) for x in native),
                "held_out_classes": dict(Counter(x["held_out_class"] or "NOT_RE_ESTIMATED" for x in native).most_common()),
                "labels_covered_distribution": {("10+" if k == 10 else str(k)): v for k, v in sorted(covered.items())},
                "coverage_biased": sum(1 for x in native if x["coverage_biased"]),
                "items": sorted(native, key=lambda x: -(x["label"] or 0))},
            "CANCELLATION": {"count": len(cancel), "items": cancel,
                             "previously_selected_not_current": [
                                 {k: p.get(k) for k in ("name", "last_status", "last_verdict", "ever_confirmed",
                                                        "discovery_status_now", "current_validity")}
                                 for p in history.get("previously_selected_not_current", [])]},
            "COMPLEMENTARY": {"count": len(comp.get("steps", [])), "cover": comp, "held_out": cover_check,
                              "validation_independence": independent if cover_held_out else "NOT_VALIDATED"},
            "note": "none of these is an accepted invariant: discovery / compromised held-out evidence only"}


__all__ = ["D_MIN", "cell_means", "contrasts", "analyze_contrasts", "complementary_cover", "verify_cover", "paths"]
