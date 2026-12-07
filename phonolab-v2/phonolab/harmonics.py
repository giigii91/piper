"""Etapa D3: identitatea fizică a componentelor și a frecvențelor recurente (cerința 29).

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
* **Co-evolution.** The co-modulation (``fco``) of component pairs whose mean ratio is near an integer vs.
  far from one.

Identity is never assigned by ``crank`` index: every quantity uses the measured frequencies.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict

import numpy as np
from scipy.stats import binomtest, spearmanr

Z_PEAK = 4.0
BINS_PER_OCTAVE = 48
OCTAVES = 3.0
DEFAULT_BANDS = ((118.0, 132.0), (132.0, 149.0), (210.0, 236.0))
INFORMATIVE = 0.5
ALPHA = 0.05


def component_matrix(eventset, mode: str, resolution: str, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(segments x components) frequencies and their standard errors (NaN where absent), every ``crank``."""
    pattern = re.compile(rf"^{mode}:{resolution}:crank(\d+):f$")
    ranks = sorted(int(m.group(1)) for name in eventset.names for m in [pattern.match(name)] if m)
    F = np.full((len(rows), len(ranks)), np.nan)
    S = np.full((len(rows), len(ranks)), np.nan)
    for j, k in enumerate(ranks):
        v, s = eventset.column(f"{mode}:{resolution}:crank{k}:f")
        ok = s[rows] == 1
        F[:, j] = np.where(ok, v[rows], np.nan)
        name = f"{mode}:{resolution}:crank{k}:f_se"
        if name in eventset._position:
            ve, se_ = eventset.column(name)
            S[:, j] = np.where(se_[rows] == 1, ve[rows], np.nan)
    return F, S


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


def sieve_score(f: np.ndarray, se: np.ndarray) -> tuple[float, float, int, float]:
    """(h, g, decided, score) of one segment (module docstring). For each candidate ``g`` the decided
    components and their chance-hit probabilities ``p_k = 2 tol_k / g``; ``score = -log10`` of the
    probability of at least the observed hits by chance (Poisson-binomial tail). The candidate with the
    largest score is kept. NaN when no candidate decides at least two components."""
    ok = np.isfinite(f) & (f > 0) & np.isfinite(se)
    f, se = f[ok], se[ok]
    if len(f) < 3:
        return math.nan, math.nan, 0, math.nan
    order = np.argsort(f)
    f, se = f[order], se[order]
    best = (math.nan, math.nan, 0, -1.0)
    for n in range(1, 5):
        g, sg = f[0] / n, se[0] / n
        m = np.round(f[1:] / g)
        tol = 2 * np.hypot(se[1:], m * sg)
        chance = 2 * tol / g
        decided = (m >= 1) & (chance < INFORMATIVE)
        d = int(decided.sum())
        if d < 2:
            continue
        hit = (np.abs(f[1:] - m * g) <= tol)[decided]
        score = -math.log10(max(_tail(chance[decided], int(hit.sum())), 1e-300))
        if score > best[3]:
            best = (float(np.mean(hit)), g, d, score)
    return best if best[3] >= 0 else (math.nan, math.nan, 0, math.nan)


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
            for i in range(len(F)):
                k = int(np.isfinite(F[i]).sum())
                if k >= 3 and k in nulls:
                    hv, gv, _, sv = sieve_score(F[i], S[i])
                    if math.isfinite(sv):
                        h[i], g[i] = hv, gv
                        v = nulls[k]
                        pval[i] = (len(v) - np.searchsorted(v, sv - 1e-12, side="left") + 1) / (len(v) + 1)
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
    if pair_features:
        out["co_evolution"] = co_evolution(pair_features)
    return out


def co_evolution(pairs: dict) -> dict:
    """``pairs[name] = (lr values, fco values)`` (component pairs): median co-modulation for mean ratios
    within 50 cents of an integer vs. more than 150 cents from every integer."""
    near, far = [], []
    for lr, fco in pairs.values():
        ok = np.isfinite(lr) & np.isfinite(fco)
        ratio = np.exp(np.abs(lr[ok]))
        cents = np.abs(1200 * np.log2(ratio / np.maximum(np.round(ratio), 1)))
        near.extend(fco[ok][cents <= 50].tolist())
        far.extend(fco[ok][cents >= 150].tolist())
    return {"near_integer": {"n": len(near), "fco_median": float(np.median(near)) if near else None},
            "far_from_integer": {"n": len(far), "fco_median": float(np.median(far)) if far else None}}


__all__ = ["sieve_score", "harmonic_analysis", "sieve", "component_matrix", "co_evolution", "DEFAULT_BANDS"]
