"""Etapele D3 / D4: identitatea fizică a componentelor și a frecvențelor recurente (cerința 29).

Nothing here assumes periodicity or normalises by an f0: harmonic structure is *tested* against a null,
per segment, and its absence (whisper, voiceless consonants, noise) is a result, not a failure.

* **Recurrent ratios.** All ratios ``f_j / f_i`` (``f_j > f_i``, up to 3 octaves) between the components of
  one segment, pooled (log2, 1/48-octave bins), compared with a null that keeps every unit's frequency
  distribution but breaks the co-occurrence inside a segment (component frequencies shuffled across the
  segments of the same unit and resolution). Peaks are bins whose count exceeds the null by more than
  ``Z_PEAK`` null standard deviations; each is described by its ratio and its distance (cents) to the
  nearest integer and to the nearest simple fraction -- reported, never imposed.
* **Harmonic sieve.** For a segment with ``K`` components, candidates ``g = f_low / n`` (``n = 1..4``); a
  component is explained when ``|f_k - m g| <= tol = 2 * hypot(se_k, m * se_g)`` (its own calibrated
  uncertainty) for an integer ``m``. The window grows with the harmonic order ``m``: once ``2 tol / g``
  (the chance that an unrelated frequency falls inside it) reaches ``INFORMATIVE`` (one half), the
  component cannot discriminate harmonic from unrelated and is *undecided* -- left out of the
  denominator, never counted as explained. (D3 defect fixed: counted as explained, those windows made the
  null itself reach ``h = 1``, its 95th percentile was 1 for every ``K`` and no segment could be judged.)
  A candidate is scored by the chance probability of its hits: with ``p_k = 2 tol_k / g`` for each decided
  component, ``score = -log10 P(at least the observed hits)`` (Poisson-binomial tail), so two hits in wide
  windows weigh less than six in narrow ones; the most surprising candidate is kept, and ``h`` (share of
  its decided components explained, at least two decided) is reported. The same score on the shuffled
  segments gives the null for each ``K`` (this absorbs the maximum over candidates); per segment the
  p-value is ``(#null >= score + 1) / (#null + 1)``, HARMONIC when below 0.05. Under the
  null about 5 % of segments are HARMONIC: the fraction is reported next to that level, with an aggregate
  test (observed mean ``h`` against the mean ``h`` of every null round).
* **Recurrent bands** (e.g. 118-132, 132-149, 210-236 Hz): how often a component lies in the band, how often
  it is the sieve's ``g`` itself or one of its multiples, and how its frequency co-varies with ``g``
  across segments (intonation dependence); ``g`` within-unit variation and its rank correlation with the
  position of the segment in the recording.
* **Co-evolution** (D4: not only ``fco``). For component pairs whose mean ratio is near an integer vs. far
  from one: the co-modulation ``fco``, the stationarity of the *instantaneous* log-ratio (its GLS slope
  ``lr_s`` within twice its SE), the ratio of the two slopes ``rsr`` (1 for a fixed ratio) and the shares of
  co-directional / opposite frequency steps on independent windows (``fcof`` / ``fopp``).
* **Amplitude relations of the series** (D4): the tilt of the level over ``log2`` of the harmonic order (dB
  per octave, WLS with chi-square inflation), the level of each order relative to the strongest and the share
  of segments without a component at ``g`` (missing fundamental).
* **Appearance / disappearance of periodicity** (D4): the sieve on the components active in each third of
  the segment, against the null of the same component count; changes between decided thirds compared with
  their chance level.
* **Recurrent aperiodic components** (D4): components the sieve does not explain, in 1/6-octave bands; a
  label recurs in a band when its segments carry them more often than the same speaker's segments of other
  labels (paired sign test over units, BH).
* **Intonation** (D4): the relative slope (cents/s) of the lowest explained component inside harmonic
  segments, RISING / FALLING only beyond twice its SE; unmeasurable slopes are counted as such.
* **Sounds without periodicity**: labels without harmonic evidence and, per label, the share of segments the
  sieve cannot decide (fewer than three components) -- a result, not a failure.

Identity is never assigned by ``crank`` index: every quantity uses the measured frequencies.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from itertools import combinations

import numpy as np
from scipy.stats import binomtest, spearmanr

Z_PEAK = 4.0
BINS_PER_OCTAVE = 48
OCTAVES = 3.0
DEFAULT_BANDS = ((118.0, 132.0), (132.0, 149.0), (210.0, 236.0))
INFORMATIVE = 0.5
ALPHA = 0.05


def component_matrix(eventset, mode: str, resolution: str, rows: np.ndarray, suffix: str = "f"
                     ) -> tuple[np.ndarray, np.ndarray]:
    """(segments x components) values of ``suffix`` (default the frequencies) and their standard errors
    (``suffix_se``; NaN where absent), every ``crank`` -- the columns are aligned with the frequency matrix."""
    pattern = re.compile(rf"^{mode}:{resolution}:crank(\d+):f$")
    ranks = sorted(int(m.group(1)) for name in eventset.names for m in [pattern.match(name)] if m)
    F = np.full((len(rows), len(ranks)), np.nan)
    S = np.full((len(rows), len(ranks)), np.nan)
    for j, k in enumerate(ranks):
        name = f"{mode}:{resolution}:crank{k}:{suffix}"
        if name in eventset._position:
            v, s = eventset.column(name)
            F[:, j] = np.where(s[rows] == 1, v[rows], np.nan)
        name = f"{mode}:{resolution}:crank{k}:{suffix}_se"
        if name in eventset._position:
            ve, se_ = eventset.column(name)
            S[:, j] = np.where(se_[rows] == 1, ve[rows], np.nan)
    return F, S


def _null_p(null: np.ndarray, score: float) -> float:
    """Upper-tail p-value of a sieve score against the sorted null scores of the same component count."""
    return float((len(null) - np.searchsorted(null, score - 1e-12, side="left") + 1) / (len(null) + 1))


def _ratios(F: np.ndarray) -> np.ndarray:
    out = []
    for row in F:
        f = np.sort(row[np.isfinite(row) & (row > 0)])
        if len(f) >= 2:
            r = np.log2(f[None, :] / f[:, None])[np.triu_indices(len(f), 1)]
            out.append(r[(r > 0) & (r <= OCTAVES)])
    return np.concatenate(out) if out else np.zeros(0)


def _shuffle(F: np.ndarray, S: np.ndarray, unit: np.ndarray, rng) -> tuple[np.ndarray, np.ndarray]:
    """Component frequencies (with their SE) shuffled across the segments of each unit; counts kept."""
    G, GS = np.full_like(F, np.nan), np.full_like(S, np.nan)
    for u in np.unique(unit):
        idx = np.flatnonzero(unit == u)
        pool_mask = np.isfinite(F[idx])
        pool_f, pool_s = F[idx][pool_mask], S[idx][pool_mask]
        if not len(pool_f):
            continue
        perm = rng.permutation(len(pool_f))
        pool_f, pool_s = pool_f[perm], pool_s[perm]
        pos = 0
        for i in idx:
            k = int(np.isfinite(F[i]).sum())
            G[i, :k], GS[i, :k] = pool_f[pos:pos + k], pool_s[pos:pos + k]
            pos += k
    return G, GS


def _simple_fraction(r: float, q_max: int = 4) -> tuple[str, float]:
    best = None
    for q in range(1, q_max + 1):
        p = round(r * q)
        if p <= 0:
            continue
        cents = 1200 * math.log2(r / (p / q))
        if best is None or abs(cents) < abs(best[1]):
            best = (f"{p}/{q}", cents)
    return best


def _tail(p: np.ndarray, hits: int) -> float:
    """P(X >= hits) for X a sum of independent Bernoulli(p_k) (Poisson-binomial, exact recursion)."""
    dist = np.zeros(len(p) + 1)
    dist[0] = 1.0
    for q in p:
        dist[1:] = dist[1:] * (1 - q) + dist[:-1] * q
        dist[0] *= 1 - q
    return float(dist[hits:].sum())


def sieve_members(f: np.ndarray, se: np.ndarray) -> tuple[float, float, int, float, np.ndarray]:
    """(h, g, decided, score, order) of one segment (module docstring). For each candidate ``g`` the decided
    components and their chance-hit probabilities ``p_k = 2 tol_k / g``; ``score = -log10`` of the
    probability of at least the observed hits by chance (Poisson-binomial tail). The candidate with the
    largest score is kept. ``order`` (aligned with ``f``): harmonic number ``m`` of an explained component,
    0 = decided but not explained, -1 = undecided (window not informative, no uncertainty or absent). NaN
    when no candidate decides at least two components."""
    order_out = np.full(len(f), -1, dtype=int)
    ok = np.isfinite(f) & (f > 0) & np.isfinite(se)
    index = np.flatnonzero(ok)
    f, se = f[ok], se[ok]
    if len(f) < 3:
        return math.nan, math.nan, 0, math.nan, order_out
    order = np.argsort(f)
    f, se, index = f[order], se[order], index[order]
    best = (math.nan, math.nan, 0, -1.0, None)
    for n in range(1, 5):
        g, sg = f[0] / n, se[0] / n
        m = np.round(f[1:] / g)
        tol = 2 * np.hypot(se[1:], m * sg)
        chance = 2 * tol / g
        decided = (m >= 1) & (chance < INFORMATIVE)
        d = int(decided.sum())
        if d < 2:
            continue
        hits = np.abs(f[1:] - m * g) <= tol
        hit = hits[decided]
        score = -math.log10(max(_tail(chance[decided], int(hit.sum())), 1e-300))
        if score > best[3]:
            members = np.full(len(f), -1, dtype=int)
            members[0] = n                                   # the lowest component defines g = f_low / n
            members[1:] = np.where(decided, np.where(hits, m, 0), -1)
            best = (float(np.mean(hit)), g, d, score, members)
    if best[3] < 0:
        return math.nan, math.nan, 0, math.nan, order_out
    order_out[index] = best[4]
    return best[0], best[1], best[2], best[3], order_out


def sieve_score(f: np.ndarray, se: np.ndarray) -> tuple[float, float, int, float]:
    """(h, g, decided, score) of one segment (:func:`sieve_members`)."""
    return sieve_members(f, se)[:4]


def sieve(f: np.ndarray, se: np.ndarray) -> tuple[float, float, int]:
    """(h, g, decided): share of the decided components explained by the most surprising candidate
    ``g`` (:func:`sieve_score`)."""
    h, g, d, _ = sieve_score(f, se)
    return h, g, d


def harmonic_analysis(eventset, rows: np.ndarray, design, mask: np.ndarray, *, modes=("internal",),
                      resolutions=None, null_rounds: int = 20, bands=DEFAULT_BANDS, seed: int = 0,
                      pair_features: dict | None = None) -> dict:
    """Recurrent ratios, harmonic sieve, recurrent bands and co-evolution per (mode, resolution) on the
    rows in ``mask`` (see the module docstring)."""
    rng = np.random.default_rng(seed)
    if resolutions is None:
        resolutions = sorted({m.group(1) for name in eventset.names for m in [re.match(r"^\w+:(res\d+):crank\d+:f$", name)] if m},
                             key=lambda r: int(r[3:]))
    unit, label, position = design.unit[mask], design.label[mask], design.position[mask]
    out = {}
    periodic_states: dict = {}
    for mode in modes:
        for res in resolutions:
            F, S = component_matrix(eventset, mode, res, rows)
            F, S = F[mask], S[mask]
            counts = np.isfinite(F).sum(axis=1)
            if (counts >= 2).sum() < 30:
                out[f"{mode}:{res}"] = {"status": "INSUFFICIENT", "segments_with_2_components": int((counts >= 2).sum())}
                continue
            # bins centred on k / 48 octave: an exact simple ratio (2/1 = 1 octave) lies at a bin centre, not on
            # an edge where its counts would split between two bins reported at +-12.5 cents
            edges = (np.arange(int(OCTAVES * BINS_PER_OCTAVE) + 2) - 0.5) / BINS_PER_OCTAVE
            observed = np.histogram(_ratios(F), edges)[0]
            null_hist, null_h, null_means = [], defaultdict(list), []
            for _ in range(null_rounds):
                G, GS = _shuffle(F, S, unit, rng)
                null_hist.append(np.histogram(_ratios(G), edges)[0])
                round_h = []
                for i in range(len(G)):
                    k = int(np.isfinite(G[i]).sum())
                    if k >= 3:
                        hv, _, _, sv = sieve_score(G[i], GS[i])
                        if math.isfinite(sv):
                            null_h[k].append(sv)
                            round_h.append(hv)
                null_means.append(float(np.mean(round_h)) if round_h else math.nan)
            null_hist = np.asarray(null_hist, dtype=float)
            mu, sd = null_hist.mean(axis=0), null_hist.std(axis=0, ddof=1)
            z = np.where(sd > 0, (observed - mu) / np.where(sd > 0, sd, 1), 0.0)
            peaks = []
            for b in np.flatnonzero(z > Z_PEAK):
                ratio = 2 ** ((edges[b] + edges[b + 1]) / 2)
                frac, cents = _simple_fraction(ratio)
                nearest = max(1, round(ratio))
                peaks.append({"ratio": float(ratio), "z": float(z[b]), "observed": int(observed[b]), "null_mean": float(mu[b]),
                              "nearest_integer": nearest, "cents_from_integer": float(1200 * math.log2(ratio / nearest)),
                              "nearest_simple_fraction": frac, "cents_from_fraction": float(cents)})
            # sieve on the real segments
            h = np.full(len(F), np.nan)
            g = np.full(len(F), np.nan)
            pval = np.full(len(F), np.nan)
            harmonic = np.zeros(len(F), dtype=bool)
            nulls = {k: np.sort(np.asarray(v)) for k, v in null_h.items() if len(v) >= 20}
            members = np.full(F.shape, -1, dtype=int)
            for i in range(len(F)):
                k = int(np.isfinite(F[i]).sum())
                if k >= 3 and k in nulls:
                    hv, gv, _, sv, mem = sieve_members(F[i], S[i])
                    if math.isfinite(sv):
                        h[i], g[i] = hv, gv
                        members[i] = mem
                        pval[i] = _null_p(nulls[k], sv)
                        harmonic[i] = pval[i] < ALPHA
            tested = np.isfinite(pval)
            nm = np.asarray([x for x in null_means if math.isfinite(x)])
            observed_mean = float(np.mean(h[tested])) if tested.any() else math.nan
            aggregate = {"observed_mean_h": observed_mean,
                         "null_mean_h": float(nm.mean()) if len(nm) else None,
                         "null_sd_h": float(nm.std(ddof=1)) if len(nm) > 1 else None,
                         "z": (float((observed_mean - nm.mean()) / nm.std(ddof=1)) if len(nm) > 1 and nm.std(ddof=1) > 0 else None),
                         "p_rounds": float((np.sum(nm >= observed_mean) + 1) / (len(nm) + 1)) if len(nm) else None}
            per_label = {}
            for lab in sorted(set(label.tolist())):
                sel = tested & (label == lab)
                if sel.sum() >= 5:
                    per_label[lab] = {"segments": int(sel.sum()), "harmonic_fraction": float(harmonic[sel].mean()),
                                      "h_median": float(np.median(h[sel])),
                                      "binomial_p": float(binomtest(int(harmonic[sel].sum()), int(sel.sum()), ALPHA,
                                                                    alternative="greater").pvalue)}
            # harmonic evidence per label: fraction above the null level (one-sided binomial), BH over labels
            labs = sorted(per_label)
            pv = np.asarray([per_label[lab]["binomial_p"] for lab in labs])
            if len(pv):
                order = np.argsort(pv)
                ranked = pv[order] * len(pv) / np.arange(1, len(pv) + 1)
                passed = np.zeros(len(pv), dtype=bool)
                below = np.flatnonzero(ranked <= ALPHA)
                if len(below):
                    passed[order[: below.max() + 1]] = True
                for lab, ok in zip(labs, passed):
                    per_label[lab]["harmonic_evidence_bh"] = bool(ok)
            # intonation: g within units (harmonic segments only)
            spread, rho = [], []
            for u in np.unique(unit):
                sel = harmonic & (unit == u)
                if sel.sum() >= 5:
                    gu = g[sel]
                    spread.append(float(np.std(np.log2(gu)) * 1200))
                    if np.ptp(position[sel]) > 0:
                        rho.append(float(spearmanr(position[sel], gu)[0]))
            band_out = {}
            for lo, hi in bands:
                inband = (F >= lo) & (F <= hi)
                has = inband.any(axis=1)
                is_g = np.zeros(len(F), dtype=bool)
                multiple = np.zeros(len(F), dtype=bool)
                fb = np.full(len(F), np.nan)
                for i in np.flatnonzero(has & harmonic):
                    j = np.flatnonzero(inband[i])[0]
                    fb[i] = F[i, j]
                    if not np.isfinite(S[i, j]):
                        continue                         # no uncertainty: the identity is not decided
                    m = round(F[i, j] / g[i])
                    tol = 2 * S[i, j]
                    if m == 1 and abs(F[i, j] - g[i]) <= tol:
                        is_g[i] = True
                    elif m >= 2 and abs(F[i, j] - m * g[i]) <= m * tol:
                        multiple[i] = True
                both = has & harmonic & np.isfinite(fb) & ~is_g
                band_out[f"{lo:.0f}-{hi:.0f}Hz"] = {
                    "segments_with_component": int(has.sum()), "share_of_segments": float(has.mean()),
                    "in_harmonic_segments": int((has & harmonic).sum()),
                    "is_sieve_g": int(is_g.sum()), "is_multiple_of_g": int(multiple.sum()),
                    "units_with_component": len(set(unit[has].tolist())),
                    "labels_with_component": len(set(label[has].tolist())),
                    "spearman_with_g_when_not_g": (float(spearmanr(fb[both], g[both])[0]) if both.sum() >= 10 and np.ptp(fb[both]) > 0
                                                   else None)}
            out[f"{mode}:{res}"] = {
                "status": "ESTIMATED", "segments": int(len(F)), "segments_with_3_components": int((np.isfinite(F).sum(axis=1) >= 3).sum()),
                "ratio_peaks": sorted(peaks, key=lambda p: -p["z"])[:20], "null_rounds": null_rounds,
                "segments_decided": int(tested.sum()), "segments_undecided": int((np.isfinite(F).sum(axis=1) >= 3).sum() - tested.sum()),
                "harmonic_segments": int(harmonic.sum()), "harmonic_fraction": float(harmonic[tested].mean()) if tested.any() else None,
                "harmonic_fraction_under_null": ALPHA, "aggregate_h_test": aggregate, "informative_window": INFORMATIVE,
                "per_label": per_label,
                "labels_with_harmonic_evidence": sorted(lab for lab, v in per_label.items() if v.get("harmonic_evidence_bh")),
                "labels_without_harmonic_evidence": sorted(lab for lab, v in per_label.items() if not v.get("harmonic_evidence_bh")),
                "g_within_unit_spread_cents_median": float(np.median(spread)) if spread else None,
                "g_position_spearman_median": float(np.median(rho)) if rho else None, "units_with_g": len(spread),
                "bands": band_out}
            values = {sfx: component_matrix(eventset, mode, res, rows, sfx)[0][mask]
                      for sfx in ("L", "L_se", "ton", "toff", "fs", "fs_se")}
            periodic_summary, periodic_states[(mode, res)] = periodicity_subintervals(
                F, S, values["ton"], values["toff"], nulls, label, unit, return_states=True)
            out[f"{mode}:{res}"].update({
                "series_amplitudes": series_amplitudes(values["L"], values["L_se"], members, harmonic, label),
                "periodicity_subintervals": periodic_summary,
                "aperiodic_recurrence": aperiodic_recurrence(F, members, tested, harmonic, unit, label),
                "intonation": intonation(F, values["fs"], values["fs_se"], members, harmonic, label),
                "undecidable": {lab: {"segments": int((label == lab).sum()),
                                      "fewer_than_3_components": float(np.mean(counts[label == lab] < 3)),
                                      "not_decided": float(np.mean(~tested[label == lab]))}
                                for lab in sorted(set(label.tolist()))}})
    if pair_features:
        out["co_evolution"] = co_evolution(pair_features)
    # the periodicity state of the same segment and time at every pair of resolutions (D5)
    by_mode = defaultdict(dict)
    for (mode, res), states in periodic_states.items():
        by_mode[mode][res] = states
    out["periodicity_coevolution"] = {mode: periodicity_coevolution(st) for mode, st in by_mode.items() if len(st) >= 2}
    return out


SUBINTERVALS = 3
APERIODIC_BINS_PER_OCTAVE = 6
APERIODIC_BASE_HZ = 62.5
SERIES_ORDERS = 8


def _median(x) -> float | None:
    x = np.asarray([v for v in x if v is not None and math.isfinite(v)], dtype=float)
    return float(np.median(x)) if len(x) else None


def series_amplitudes(L: np.ndarray, L_se: np.ndarray, members: np.ndarray, harmonic: np.ndarray,
                      label: np.ndarray) -> dict:
    """Amplitude relations of the harmonic series of each HARMONIC segment: the weighted least-squares slope of
    the level over ``log2(m)`` (dB per octave of harmonic order, standard error inflated by the reduced
    chi-square, at least three explained components with two distinct orders) and the level of each order
    ``m`` relative to the strongest explained component; ``missing_fundamental`` = the lowest component is
    ``n g`` with ``n > 1`` (no component at ``g``). Per label: medians, shares of significant tilts."""
    per_label = defaultdict(lambda: {"slopes": [], "neg": 0, "pos": 0, "fitted": 0, "profile": defaultdict(list),
                                     "missing": 0, "harmonic": 0})
    for i in np.flatnonzero(harmonic):
        cell = per_label[label[i]]
        cell["harmonic"] += 1
        explained = np.flatnonzero((members[i] >= 1) & np.isfinite(L[i]))
        if len(explained) and members[i][explained].min() > 1:
            cell["missing"] += 1
        if len(explained) < 2:
            continue
        m = members[i][explained].astype(float)
        level = L[i][explained]
        for mm, lv in zip(m, level - level.max()):
            if mm <= SERIES_ORDERS:
                cell["profile"][int(mm)].append(float(lv))
        se = L_se[i][explained]
        if len(explained) < 3 or len(set(m.tolist())) < 2 or not np.all(np.isfinite(se) & (se > 0)):
            continue
        X = np.column_stack([np.ones(len(m)), np.log2(m)])
        W = 1 / se ** 2
        A = X.T @ (X * W[:, None])
        try:
            cov = np.linalg.inv(A)
        except np.linalg.LinAlgError:
            continue
        beta = cov @ (X.T @ (W * level))
        resid = level - X @ beta
        df = len(m) - 2
        chi = float(np.sum(W * resid ** 2) / df) if df > 0 else 1.0
        slope, slope_se = float(beta[1]), float(math.sqrt(cov[1, 1] * max(1.0, chi)))
        cell["fitted"] += 1
        cell["slopes"].append(slope)
        if abs(slope) > 2 * slope_se:
            cell["neg" if slope < 0 else "pos"] += 1
    out = {}
    for lab, cell in sorted(per_label.items()):
        n = cell["fitted"]
        out[lab] = {"harmonic_segments": cell["harmonic"], "segments_fitted": n,
                    "tilt_db_per_octave_median": _median(cell["slopes"]),
                    "share_falling": cell["neg"] / n if n else None, "share_rising": cell["pos"] / n if n else None,
                    "missing_fundamental_share": cell["missing"] / cell["harmonic"] if cell["harmonic"] else None,
                    "relative_level_db_by_order": {m: {"n": len(v), "median": float(np.median(v))}
                                                   for m, v in sorted(cell["profile"].items())}}
    return out


def periodicity_subintervals(F: np.ndarray, S: np.ndarray, ton: np.ndarray, toff: np.ndarray, nulls: dict,
                             label: np.ndarray, unit: np.ndarray | None = None, *, return_states: bool = False):
    """Appearance / disappearance of periodicity inside a segment (D5: adaptive, clustered).

    The subintervals are not a fixed number of equal parts: their boundaries are the onsets and offsets of
    the segment's own components, so each subinterval has one constant set of active components (the
    periodicity can change only where a component starts or stops). Each subinterval with at least three
    active components and a null of that size is HARMONIC / NOT (sieve against the null of the same
    component count); the others are undecided. A change between consecutive decided subintervals is an
    appearance (not -> harmonic) or a disappearance. Under the null each decided part is HARMONIC with
    probability ``ALPHA``; ``1 - ALPHA^d - (1 - ALPHA)^d`` is the chance of a change among ``d`` parts.

    Segments of one unit (speaker / recording) are not independent: per label the excess of changes over
    chance is tested with the unit as the cluster (sum over units of observed - expected, cluster-robust
    variance, Student t with units - 1 degrees of freedom); the segment-level binomial is kept only as a
    reference. ``return_states``: also the decided states per segment, ``{row: [(t0, t1, harmonic), ...]}``,
    for the co-evolution across resolutions (:func:`periodicity_coevolution`)."""
    from scipy.stats import t as student

    per_label = defaultdict(lambda: {"analysed": 0, "appear": 0, "disappear": 0, "all_h": 0, "all_n": 0, "chance": [],
                                     "parts": [], "units": defaultdict(lambda: [0.0, 0.0])})
    states_of = {}
    for i in range(len(F)):
        ok = np.isfinite(F[i]) & np.isfinite(ton[i]) & np.isfinite(toff[i])
        if ok.sum() < 3:
            continue
        a, b = float(np.min(ton[i][ok])), float(np.max(toff[i][ok]))
        if not b > a:
            continue
        edges = np.unique(np.clip(np.concatenate([ton[i][ok], toff[i][ok]]), a, b))
        states = []
        for lo, hi in zip(edges[:-1], edges[1:]):
            if not hi > lo:
                continue
            active = ok & (ton[i] < hi) & (toff[i] > lo)
            k = int(active.sum())
            if k < 3 or k not in nulls:
                continue
            _, _, _, score, _ = sieve_members(np.where(active, F[i], np.nan), np.where(active, S[i], np.nan))
            if math.isfinite(score):
                states.append((float(lo), float(hi), bool(_null_p(nulls[k], score) < ALPHA)))
        if states:
            states_of[i] = states
        flags = [h for _, _, h in states]
        if not flags:
            continue                     # one decided part: no change is possible (its chance is 0), counted
        cell = per_label[label[i]]
        cell["analysed"] += 1
        cell["parts"].append(len(flags))
        d = len(flags)
        chance = 1 - ALPHA ** d - (1 - ALPHA) ** d
        cell["chance"].append(chance)
        steps = list(zip(flags[:-1], flags[1:]))
        appear, disappear = any((not x) and y for x, y in steps), any(x and not y for x, y in steps)
        cell["appear"] += appear
        cell["disappear"] += disappear
        cell["all_h"] += all(flags)
        cell["all_n"] += not any(flags)
        key = unit[i] if unit is not None else i
        cell["units"][key][0] += float(appear or disappear)
        cell["units"][key][1] += chance
    out = {}
    for lab, cell in sorted(per_label.items()):
        n = cell["analysed"]
        diffs = np.asarray([o - e for o, e in cell["units"].values()])
        m = len(diffs)
        clustered = None
        if m >= 2 and np.sum(diffs ** 2) > 0:
            tstat = float(diffs.sum() / math.sqrt(np.sum(diffs ** 2) * m / (m - 1)))
            clustered = {"units": m, "t": tstat, "p_one_sided": float(student.sf(tstat, m - 1))}
        out[lab] = {"segments_analysed": n, "subintervals": "adaptive (component onsets / offsets)",
                    "decided_parts_median": float(np.median(cell["parts"])),
                    "share_appearance": cell["appear"] / n, "share_disappearance": cell["disappear"] / n,
                    "share_always_harmonic": cell["all_h"] / n, "share_never_harmonic": cell["all_n"] / n,
                    "chance_of_a_change": float(np.mean(cell["chance"])),
                    "change_unit_clustered": clustered,
                    "change_binomial_p_segments_as_independent": float(binomtest(
                        int(min(n, cell["appear"] + cell["disappear"])), n, min(1.0, float(np.mean(cell["chance"]))),
                        alternative="greater").pvalue)}
    return (out, states_of) if return_states else out


def periodicity_coevolution(states: dict) -> dict:
    """Co-evolution of the periodicity state across resolutions (D5): for every pair of resolutions (``states``:
    resolution -> {row: [(t0, t1, harmonic)]}) and every decided subinterval of the first, the state of the
    second at its centre time; the share of agreement, and the shares harmonic at only one of the two (a
    periodicity one window length sees and the other does not), over the times both decided."""
    out = {}
    keys = sorted(states, key=lambda r: int(re.sub(r"\D", "", r) or 0))
    for ra, rb in combinations(keys, 2):
        agree = only_a = only_b = both = 0
        for row, parts in states[ra].items():
            other = states[rb].get(row)
            if not other:
                continue
            for lo, hi, ha in parts:
                centre = (lo + hi) / 2
                match = [h for a, b, h in other if a <= centre < b]
                if not match:
                    continue
                both += 1
                agree += ha == match[0]
                only_a += ha and not match[0]
                only_b += match[0] and not ha
        out[f"{ra}~{rb}"] = {"compared_parts": both, "agreement": agree / both if both else None,
                             "harmonic_only_at_" + ra: only_a / both if both else None,
                             "harmonic_only_at_" + rb: only_b / both if both else None}
    return out


def _bh(p: np.ndarray) -> np.ndarray:
    q = np.full(len(p), np.nan)
    if not len(p):
        return q
    order = np.argsort(p)
    ranked = p[order] * len(p) / np.arange(1, len(p) + 1)
    q[order] = np.minimum.accumulate(ranked[::-1])[::-1].clip(max=1.0)
    return q


def aperiodic_recurrence(F: np.ndarray, members: np.ndarray, tested: np.ndarray, harmonic: np.ndarray,
                         unit: np.ndarray, label: np.ndarray, *, min_units: int = 5, top: int = 30) -> dict:
    """Recurrent APERIODIC components: components of decided segments that the sieve does not explain
    (every component of a non-harmonic segment, the unexplained ones of a harmonic segment), in
    1/``APERIODIC_BINS_PER_OCTAVE``-octave bands. For a label and a band, each unit gives the share of its
    segments of that label with such a component in the band (x) and the same share over its segments of the
    other labels (y); recurrence is a paired one-sided sign test of x > y over the units (the speaker is held
    fixed), BH over every (label, band); at least ``min_units`` informative units."""
    aperiodic = np.isfinite(F) & tested[:, None] & (~harmonic[:, None] | (members == 0))
    with np.errstate(divide="ignore", invalid="ignore"):
        band = np.floor(APERIODIC_BINS_PER_OCTAVE * np.log2(F / APERIODIC_BASE_HZ))
    bands = sorted({int(b) for b in band[aperiodic] if np.isfinite(b) and b >= 0})
    has = np.zeros((len(F), len(bands)), dtype=bool)
    for j, b in enumerate(bands):
        has[:, j] = np.any(aperiodic & (band == b), axis=1)
    tests = []
    labels = sorted(set(label[tested].tolist()))
    units = np.unique(unit[tested])
    for lab in labels:
        for j, b in enumerate(bands):
            pos = neg = 0
            xs, ys = [], []
            for u in units:
                own = tested & (unit == u) & (label == lab)
                rest = tested & (unit == u) & (label != lab)
                if not own.any() or not rest.any():
                    continue
                x, y = float(has[own, j].mean()), float(has[rest, j].mean())
                xs.append(x)
                ys.append(y)
                pos += x > y
                neg += x < y
            if pos + neg >= min_units:
                lo = APERIODIC_BASE_HZ * 2 ** (b / APERIODIC_BINS_PER_OCTAVE)
                tests.append({"label": lab, "band_hz": [round(lo, 1), round(lo * 2 ** (1 / APERIODIC_BINS_PER_OCTAVE), 1)],
                              "units": len(xs), "positive": pos, "negative": neg,
                              "share_own_median": float(np.median(xs)), "share_other_median": float(np.median(ys)),
                              "p": float(binomtest(pos, pos + neg, 0.5, alternative="greater").pvalue)})
    q = _bh(np.asarray([t["p"] for t in tests]))
    for t, qv in zip(tests, q):
        t["q_bh"] = float(qv)
    recurrent = sorted((t for t in tests if t["q_bh"] <= ALPHA), key=lambda t: (t["p"], t["label"]))
    per_label = defaultdict(int)
    for t in recurrent:
        per_label[t["label"]] += 1
    return {"tests": len(tests), "recurrent": len(recurrent), "recurrent_bands_per_label": dict(sorted(per_label.items())),
            "labels_with_recurrent_aperiodic": sorted(per_label), "top": recurrent[:top],
            "aperiodic_components": int(aperiodic.sum()), "bands_per_octave": APERIODIC_BINS_PER_OCTAVE}


def intonation(F: np.ndarray, fs: np.ndarray, fs_se: np.ndarray, members: np.ndarray, harmonic: np.ndarray,
               label: np.ndarray) -> dict:
    """Intonation inside HARMONIC segments: the relative frequency slope of the lowest explained component
    (``1200 / ln 2 * f' / f``, cents per second, GLS slope with the overlap covariance); RISING / FALLING
    when beyond twice its standard error, otherwise not demonstrated; an unmeasurable slope (``n_eff`` too
    small) is counted as such, never as flat."""
    per_label = defaultdict(lambda: {"harmonic": 0, "measured": 0, "rise": 0, "fall": 0, "cents": []})
    k = 1200 / math.log(2)
    for i in np.flatnonzero(harmonic):
        cell = per_label[label[i]]
        cell["harmonic"] += 1
        explained = np.flatnonzero(members[i] >= 1)
        if not len(explained):
            continue
        j = explained[np.argmin(members[i][explained])]
        if not (np.isfinite(fs[i, j]) and np.isfinite(fs_se[i, j]) and F[i, j] > 0):
            continue
        cell["measured"] += 1
        r, se = fs[i, j] / F[i, j], fs_se[i, j] / F[i, j]
        cell["cents"].append(k * r)
        if abs(r) > 2 * se:
            cell["rise" if r > 0 else "fall"] += 1
    out = {}
    for lab, cell in sorted(per_label.items()):
        n = cell["measured"]
        out[lab] = {"harmonic_segments": cell["harmonic"], "slope_measurable": n,
                    "slope_unmeasurable_share": 1 - n / cell["harmonic"] if cell["harmonic"] else None,
                    "cents_per_s_median": _median(cell["cents"]),
                    "share_rising": cell["rise"] / n if n else None, "share_falling": cell["fall"] / n if n else None}
    return out


def co_evolution(pairs: dict) -> dict:
    """Co-evolution of component pairs whose mean ratio lies within 50 cents of an integer vs. more than 150
    cents from every integer. ``pairs[name]`` is ``(lr, fco)`` or a dict with ``lr`` and any of ``fco``
    (co-modulation), ``lr_s`` / ``lr_s_se`` (slope of the instantaneous log-ratio: a harmonic pair keeps it
    stationary while both frequencies move; D6 separates the pairs where a variation is demonstrated,
    ``|lr_s| > 2 SE``, from those stable only *down to the bound* ``|lr_s| + 2 SE`` -- reported as its
    median -- and an unmeasured slope counts in neither: it is not evidence of stability), ``fcof`` / ``fopp`` (shares of co-directional / opposite
    frequency steps on independent windows), ``rsr`` / ``rsr_se`` (ratio of the two slopes: 1 for a fixed
    ratio). Each statistic is reported with the number of pairs where it was measurable."""
    groups = {"near_integer": defaultdict(list), "far_from_integer": defaultdict(list)}
    for item in pairs.values():
        item = {"lr": item[0], "fco": item[1]} if isinstance(item, tuple) else item
        lr = np.asarray(item["lr"], dtype=float)
        ok = np.isfinite(lr)
        ratio = np.exp(np.abs(lr))
        cents = np.abs(1200 * np.log2(ratio / np.maximum(np.round(ratio), 1)))
        for group, sel in (("near_integer", ok & (cents <= 50)), ("far_from_integer", ok & (cents >= 150))):
            cell = groups[group]
            cell["n"].append(int(sel.sum()))
            for key in ("fco", "fcof", "fopp"):
                if key in item:
                    v = np.asarray(item[key], dtype=float)[sel]
                    cell[key].extend(v[np.isfinite(v)].tolist())
            if "lr_s" in item and "lr_s_se" in item:
                v, e = np.asarray(item["lr_s"], dtype=float)[sel], np.asarray(item["lr_s_se"], dtype=float)[sel]
                m = np.isfinite(v) & np.isfinite(e)
                cell["lr_s_bounded"].extend((np.abs(v[m]) <= 2 * e[m]).tolist())
                cell["lr_s_variation"].extend((np.abs(v[m]) > 2 * e[m]).tolist())
                cell["lr_s_ub"].extend((np.abs(v[m]) + 2 * e[m])[np.abs(v[m]) <= 2 * e[m]].tolist())
            if "rsr" in item and "rsr_se" in item:
                v, e = np.asarray(item["rsr"], dtype=float)[sel], np.asarray(item["rsr_se"], dtype=float)[sel]
                m = np.isfinite(v) & np.isfinite(e)
                cell["rsr"].extend(v[m].tolist())
                cell["rsr_one"].extend((np.abs(v[m] - 1) <= 2 * e[m]).tolist())
    out = {}
    for group, cell in groups.items():
        row = {"n": int(sum(cell["n"])), "fco_median": _median(cell["fco"]), "fco_n": len(cell["fco"])}
        for key in ("fcof", "fopp", "rsr"):
            row[f"{key}_median"], row[f"{key}_n"] = _median(cell[key]), len(cell[key])
        for key in ("lr_s_bounded", "lr_s_variation", "rsr_one"):
            row[f"{key}_share"] = float(np.mean(cell[key])) if cell[key] else None
            row[f"{key}_n"] = len(cell[key])
        # the bound down to which the stable log-ratios are demonstrated stable (1/s)
        row["lr_s_ub_median"] = _median(cell["lr_s_ub"])
        out[group] = row
    return out


__all__ = ["sieve_score", "sieve_members", "harmonic_analysis", "sieve", "component_matrix", "co_evolution",
           "series_amplitudes", "periodicity_subintervals", "periodicity_coevolution", "aperiodic_recurrence", "intonation", "DEFAULT_BANDS"]
