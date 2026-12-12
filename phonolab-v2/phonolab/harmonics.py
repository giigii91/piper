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
* **Appearance / disappearance / modification of periodicity** (D10): adaptive subintervals (component spans,
  refined where a component that goes on changes its frequency) with the *effective* frequency, level and
  phase of each component inside each of them (:func:`subinterval_table`, from the stored trajectory points);
  the sieve on those values against a null that keeps the dependence between the subintervals (component-level
  draws shared by all the subintervals of a component); UNKNOWN subintervals kept, never crossed by a declared
  transition; distinct counts of appearances, disappearances, modifications and of the segments carrying them.
  D11 (PAS 9): a subinterval's values come only from the frames where *all* its components are observed (real
  intersection, internal gaps and successive observations excluded, nothing interpolated; UNKNOWN
  ``no_common_support`` otherwise), with overlapping windows counted once and the component errors taken as
  possibly correlated. The segment-level sieve above uses the representative value of each whole component:
  it describes the segment's set of components and is *not* a claim of simultaneous periodicity -- only the
  subinterval analysis makes that claim.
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
from collections import Counter, defaultdict
from itertools import combinations

import numpy as np
from scipy.stats import binomtest, spearmanr

from .reslabels import COMPONENT_NAME, resolution_ms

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
    pattern = re.compile(rf"^{re.escape(mode)}:{re.escape(resolution)}:crank(\d+):f$")   # DSR-22: "." is literal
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


def sieve_members(f: np.ndarray, se: np.ndarray, *, correlated: bool = False) -> tuple[float, float, int, float, np.ndarray]:
    """(h, g, decided, score, order) of one segment (module docstring). For each candidate ``g`` the decided
    components and their chance-hit probabilities ``p_k = 2 tol_k / g``; ``score = -log10`` of the
    probability of at least the observed hits by chance (Poisson-binomial tail). The candidate with the
    largest score is kept. ``order`` (aligned with ``f``): harmonic number ``m`` of an explained component,
    0 = decided but not explained, -1 = undecided (window not informative, no uncertainty or absent). NaN
    when no candidate decides at least two components. ``correlated`` (D11): the errors of the components may be
    correlated (measured on the same frames, correlation not known) -- the tolerance adds the two SEs linearly
    (the bound ``|rho| = 1``) instead of in quadrature."""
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
        tol = 2 * ((se[1:] + m * sg) if correlated else np.hypot(se[1:], m * sg))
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


def harmonic_analysis(eventset, rows: np.ndarray, design, mask: np.ndarray, *, modes=None,
                      resolutions=None, null_rounds: int = 20, bands=DEFAULT_BANDS, seed: int = 0,
                      pair_features: dict | None = None) -> dict:
    """Recurrent ratios, harmonic sieve, recurrent bands and co-evolution per (mode, resolution) on the
    rows in ``mask`` (see the module docstring). ``modes`` / ``resolutions`` default to every one the event
    set carries (D10: no mode or resolution is left out of the harmonic and non-harmonic co-evolution)."""
    rng = np.random.default_rng(seed)
    # DSR-22 (L13): every resolution label, integer (res16) or decimal (res8.5, res7.98186), one common parser
    components = [m for name in eventset.names for m in [COMPONENT_NAME.match(name)]
                  if m and m["prop"] == "f" and "~" not in m["sel"]]
    if modes is None:
        modes = sorted({m["mode"] for m in components if re.fullmatch(r"\w+", m["mode"])})
    sub_tables = getattr(eventset, "subintervals", None) or {}
    global_rows = np.asarray(rows)[np.asarray(mask, dtype=bool)]
    if resolutions is None:
        resolutions = sorted({m["res"] for m in components if re.fullmatch(r"\w+", m["mode"])}, key=resolution_ms)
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
                      for sfx in ("L", "L_se", "fs", "fs_se")}
            stored = sub_tables.get((mode, res))
            if stored is None:
                # D10: the representative values of the whole components are never used in their place
                periodic_summary = {"status": "SUBINTERVAL_TABLES_MISSING",
                                    "note": "event set collected before the effective per-subinterval tables; "
                                            "collect the events again (no STFT is recomputed)"}
            else:
                tabs = {i: stored[int(g_row)] for i, g_row in enumerate(global_rows) if int(g_row) in stored}
                periodic_summary, periodic_states[(mode, res)] = periodicity_subintervals(
                    tabs, label, unit, rng=np.random.default_rng([seed, 10, len(periodic_states)]),
                    null_rounds=null_rounds, return_states=True)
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
        # D10: per mode and resolution (pairs of different modes / resolutions share their samples: they are
        # not pooled into one test), with the eligible (mode, resolution) that carry no pair listed
        by_key = defaultdict(dict)
        for name, item in pair_features.items():
            by_key[":".join(name.split(":")[:2])][name] = item
        estimated = sorted(k for k, v in out.items() if isinstance(v, dict) and v.get("status") == "ESTIMATED")
        out["co_evolution"] = {"by_mode_resolution": {k: co_evolution(v) for k, v in sorted(by_key.items())},
                               "eligible": estimated,
                               "eligible_without_pairs": sorted(set(estimated) - set(by_key)),
                               "note": "not pooled across modes / resolutions (dependent samples)"}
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
#: fields of the per-subinterval table of one segment and resolution (:func:`subinterval_table`): one row per
#: (subinterval, spanned component); ``crank`` 0 marks a subinterval that no component spans
SUBINTERVAL_FIELDS = ("sub", "lo", "hi", "crank", "f", "f_se", "L", "L_se", "points", "independent", "phc",
                      "order", "plv", "plv_n", "common")
SF = {name: i for i, name in enumerate(SUBINTERVAL_FIELDS)}
#: subinterval states (UNKNOWN keeps its reason; never dropped)
SUBINTERVAL_STATES = ("HARMONIC", "NOT_HARMONIC", "UNKNOWN")
UNKNOWN_REASONS = ("no_component", "no_common_support", "unmeasured_component", "fewer_than_3_components",
                   "no_null_for_k", "no_decided_candidate")
#: D11 (PAS 9): independent windows in which every spanned component of a subinterval is observed *at the same
#: frames*, below which no simultaneous value exists (the effective values are then UNKNOWN, never assembled from
#: components observed one after the other, never interpolated)
COMMON_MIN_WINDOWS = 1


def _z_bonferroni(tests: int, alpha: float = ALPHA) -> float:
    """Two-sided normal quantile at ``alpha`` shared by ``tests`` tests (Bonferroni: valid under any
    dependence between them)."""
    from scipy.stats import norm

    return float(norm.isf(alpha / (2 * max(int(tests), 1))))


def _effective(part: np.ndarray, lo: float, hi: float, *, lobe_hz: float, step: int,
               frames: np.ndarray | None = None) -> dict | None:
    """Effective values of one component inside ``[lo, hi)`` from its own trajectory points (D10): median
    frequency and level with the standard error over the independent windows of the subinterval (per-point
    calibrated uncertainty, or the spread of those windows about the median when larger -- motion left inside
    the subinterval is uncertainty of its effective value, never hidden), the coherence of the phase residuals
    (absolute phase never enters) and the frames / phases for the phase locking. None: no point inside.
    ``frames`` (D11): only the points at these frames (the common support of the components compared)."""
    from .events import _independent, _phase_residuals, _sd_points

    t = part[:, 2]
    sel = (t >= lo) & (t < hi)
    if frames is not None:
        sel &= np.isin(part[:, 1].astype(np.int64), frames)
    if not sel.any():
        return None
    p = part[sel]
    frames = p[:, 1].astype(np.int64)
    times, f, level, phase, snr = p[:, 2], p[:, 3], p[:, 4], p[:, 5], p[:, 6]
    sd_f, sd_l = _sd_points(snr, lobe_hz)
    picked = _independent(frames, step)
    n_eff = max(1, len(picked))
    root = math.sqrt(math.pi / 2)
    se_f = float(np.sqrt(np.mean(sd_f ** 2) / n_eff)) * root
    se_l = float(np.sqrt(np.mean(sd_l ** 2) / n_eff)) * root
    if len(picked) >= 2:
        se_f = max(se_f, float(np.std(f[picked], ddof=1)) * root / math.sqrt(n_eff))
        se_l = max(se_l, float(np.std(level[picked], ddof=1)) * root / math.sqrt(n_eff))
    _, residuals = _phase_residuals(frames, times, f, phase)
    phc = float(abs(np.mean(np.exp(1j * residuals)))) if len(residuals) >= 3 else math.nan
    return {"f": float(np.median(f)), "f_se": se_f, "L": float(np.median(level)), "L_se": se_l,
            "points": float(len(f)), "independent": float(n_eff), "phc": phc, "frames": frames, "phase": phase}


def _refine(parts: list, spans: np.ndarray, lo: float, hi: float, *, lobe_hz: float, step: int, window_s: float,
            depth: int = 0) -> list[tuple[float, float]]:
    """``[lo, hi)`` split at its midpoint while the effective frequency of a component spanning both halves
    differs between them beyond the two-sided ``ALPHA`` level shared by the components compared (Bonferroni),
    each half at least one window long (D10: a change of periodicity can happen while every component goes on
    and only moves in frequency). A split only refines the subintervals; it is not itself a transition."""
    if hi - lo < 2 * window_s or depth >= 32:
        return [(lo, hi)]
    mid = lo + (hi - lo) / 2
    z = []
    for c in np.flatnonzero((spans[:, 0] < mid) & (spans[:, 1] > mid)):
        a = _effective(parts[c], lo, mid, lobe_hz=lobe_hz, step=step)
        b = _effective(parts[c], mid, hi, lobe_hz=lobe_hz, step=step)
        if a and b and a["f_se"] > 0 and b["f_se"] > 0:
            z.append(abs(a["f"] - b["f"]) / math.hypot(a["f_se"], b["f_se"]))
    if not z or max(z) <= _z_bonferroni(len(z)):
        return [(lo, hi)]
    kw = {"lobe_hz": lobe_hz, "step": step, "window_s": window_s, "depth": depth + 1}
    return _refine(parts, spans, lo, mid, **kw) + _refine(parts, spans, mid, hi, **kw)


def _phase_locking(ref: dict, other: dict, n_ref: int, n_other: int, step: int) -> tuple[float, int]:
    """Phase locking of two explained components of orders ``n_ref`` / ``n_other`` on their common
    independent frames: ``R = |mean exp(i (n_ref phi_other - n_other phi_ref))|``. Exactly invariant to a
    time-origin shift (``2 pi g tau`` cancels), to the polarity (a constant ``(n_ref - n_other) pi``) and to the
    gain; a channel / room phase response that varies with time lowers it (condition of validity)."""
    from .events import _independent

    common, ia, ib = np.intersect1d(ref["frames"], other["frames"], return_indices=True)
    if len(common) < 3:
        return math.nan, int(len(common))
    picked = _independent(common, step)
    if len(picked) < 3:
        return math.nan, int(len(picked))
    psi = n_ref * other["phase"][ib[picked]] - n_other * ref["phase"][ia[picked]]
    return float(abs(np.mean(np.exp(1j * psi)))), int(len(picked))


def _rayleigh_p(r: float, n: int) -> float:
    """Rayleigh test of a mean resultant length ``r`` over ``n`` independent phases (Zar's approximation)."""
    if not (math.isfinite(r) and n >= 3):
        return math.nan
    rn = r * n
    return float(min(1.0, math.exp(math.sqrt(1 + 4 * n + 4 * (n * n - rn * rn)) - (1 + 2 * n))))


def disjoint_step(window_s: float, hop_s: float) -> int:
    """Smallest frame distance at which two analysis windows share no sample (ST-11, L24):
    ``ceil(window / hop)`` on the lengths in samples. Both durations are integer sample counts over the same
    sample rate, so their quotient is the exact ratio of the counts up to the rounding of three floating-point
    operations (relative error below ``2 eps``); a quotient that close to an integer is that integer (a
    non-integer ratio ``p / q`` of sample counts is at least ``1 / q`` away from any integer, more than the
    tolerance ``2 eps p / q`` for any window shorter than 2**51 samples). At 17 ms / 4 ms
    (272 / 64 samples) this is 5 -- ``round`` gave 4, and two windows 16 ms apart then share 1 ms; for a whole
    ratio (16 ms / 4 ms) it is unchanged.

    Windows without a common sample are *not overlapping*; that does not make their errors statistically
    independent (the signal and the noise may be correlated beyond one window). The counts built on them
    (``independent``, ``plv_n``, ``n_common``) are numbers of non-overlapping windows."""
    if not (hop_s > 0 and window_s > 0):
        return 1
    ratio = window_s / hop_s
    nearest = round(ratio)
    if abs(ratio - nearest) <= 2 * np.finfo(float).eps * max(1.0, ratio):
        return max(1, int(nearest))
    return max(1, math.ceil(ratio))


def subinterval_table(components: np.ndarray, parts: list, *, lobe_hz: float, window_s: float,
                      hop_s: float) -> np.ndarray:
    """Per-subinterval *effective* values of one segment and resolution (D10, rows of
    :data:`SUBINTERVAL_FIELDS`), from the stored trajectory points (no STFT is recomputed).

    Subintervals: the component spans ``[first, last + hop)`` give the boundaries (one constant set of spanned
    components each), refined where a spanned component changes its effective frequency (:func:`_refine`).
    D11 (PAS 9): a component's span may have internal gaps and components may be observed one after the other
    inside one subinterval, so the effective values come only from the *common support*: the frames at which
    every spanned component has a point (their real intersection; ``common`` = its independent windows, at least
    :data:`COMMON_MIN_WINDOWS`). Without it every value of the subinterval stays NaN (UNKNOWN
    ``no_common_support``): no simultaneous periodicity is ever assembled from non-simultaneous measurements and
    nothing is interpolated. Per spanned component on that support: effective frequency / level and their SE
    (overlapping windows counted once: independent windows one window apart), points, independent windows,
    phase coherence (:func:`_effective`). With at least three components: the sieve on the effective values with
    the component errors taken as possibly correlated (same frames, correlation not known: linear tolerance,
    ``sieve_members(correlated=True)``; harmonic order ``order``, the lowest member at ``n``) and the phase
    locking ``plv`` of each explained member with the lowest explained one (:func:`_phase_locking` on the same
    common frames, ``plv_n`` independent frames). The decision against the null is made in
    :func:`periodicity_subintervals`."""
    from .events import CF, _independent

    width = len(SUBINTERVAL_FIELDS)
    count = len(components)
    if count == 0 or not hop_s > 0:
        return np.zeros((0, width))
    step = disjoint_step(window_s, hop_s)       # ST-11 (L24): windows without a common sample
    spans = np.column_stack([components[:, CF["first_s"]], components[:, CF["last_s"]] + hop_s])
    edges = np.unique(spans.ravel())
    pieces: list = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        if hi > lo:
            pieces += _refine(parts, spans, float(lo), float(hi), lobe_hz=lobe_hz, step=step, window_s=window_s)
    rows = []
    for j, (lo, hi) in enumerate(pieces):
        spanned = np.flatnonzero((spans[:, 0] < hi) & (spans[:, 1] > lo))
        if not len(spanned):
            rows.append([j, lo, hi, 0] + [math.nan] * (width - 4))
            continue
        own = []
        for c in spanned:
            t = parts[c][:, 2]
            own.append(np.unique(parts[c][(t >= lo) & (t < hi), 1].astype(np.int64)))
        common = own[0]
        for frames in own[1:]:
            common = np.intersect1d(common, frames)
        n_common = len(_independent(common, step)) if len(common) else 0
        if n_common >= COMMON_MIN_WINDOWS:
            eff = [_effective(parts[c], lo, hi, lobe_hz=lobe_hz, step=step, frames=common) for c in spanned]
        else:
            eff = [None] * len(spanned)                  # UNKNOWN: no simultaneous observation of all of them
        f = np.asarray([e["f"] if e else math.nan for e in eff])
        se = np.asarray([e["f_se"] if e else math.nan for e in eff])
        order = np.full(len(spanned), -1, dtype=int)
        plv, plv_n = np.full(len(spanned), math.nan), np.zeros(len(spanned))
        if len(spanned) >= 3 and all(e is not None for e in eff):
            _, _, _, score, order = sieve_members(f, se, correlated=True)
            explained = np.flatnonzero(order >= 1)
            if math.isfinite(score) and len(explained) >= 2:
                ref = explained[np.argmin(f[explained])]
                for x in explained:
                    if x != ref:
                        plv[x], plv_n[x] = _phase_locking(eff[ref], eff[x], int(order[ref]), int(order[x]), step)
        for x, c in enumerate(spanned):
            e = eff[x] or {}
            rows.append([j, lo, hi, c + 1, e.get("f", math.nan), e.get("f_se", math.nan), e.get("L", math.nan),
                         e.get("L_se", math.nan), e.get("points", 0.0), e.get("independent", 0.0),
                         e.get("phc", math.nan), float(order[x]), plv[x], plv_n[x], float(n_common)])
    return np.asarray(rows, dtype=float).reshape(-1, width)


def _median(x) -> float | None:
    x = np.asarray([v for v in x if v is not None and math.isfinite(v)], dtype=float)
    return float(np.median(x)) if len(x) else None


def _tilt(m: np.ndarray, level: np.ndarray, se: np.ndarray) -> tuple[float, float] | None:
    """WLS slope of the level over ``log2`` of the harmonic order (dB per octave) and its SE inflated by the
    reduced chi-square; None without three explained components of two distinct orders with a known SE."""
    if len(m) < 3 or len(set(m.tolist())) < 2 or not np.all(np.isfinite(se) & (se > 0)):
        return None
    X = np.column_stack([np.ones(len(m)), np.log2(m)])
    W = 1 / se ** 2
    try:
        cov = np.linalg.inv(X.T @ (X * W[:, None]))
    except np.linalg.LinAlgError:
        return None
    beta = cov @ (X.T @ (W * level))
    resid = level - X @ beta
    df = len(m) - 2
    chi = float(np.sum(W * resid ** 2) / df) if df > 0 else 1.0
    return float(beta[1]), float(math.sqrt(cov[1, 1] * max(1.0, chi)))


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


def _segment_subintervals(table: np.ndarray) -> list[dict]:
    """The subintervals of one stored table (:func:`subinterval_table`), in time order."""
    T = np.asarray(table, dtype=float)
    if T.size % len(SUBINTERVAL_FIELDS):
        raise ValueError("subinterval table of another layout (collected before D11: collect the events again)")
    T = T.reshape(-1, len(SUBINTERVAL_FIELDS))
    out = []
    for j in np.unique(T[:, SF["sub"]]):
        R = T[T[:, SF["sub"]] == j]
        comp = R[R[:, SF["crank"]] > 0]
        out.append({"lo": float(R[0, SF["lo"]]), "hi": float(R[0, SF["hi"]]),
                    "crank": comp[:, SF["crank"]].astype(int), "f": comp[:, SF["f"]], "se": comp[:, SF["f_se"]],
                    "L": comp[:, SF["L"]], "L_se": comp[:, SF["L_se"]], "plv": comp[:, SF["plv"]],
                    "plv_n": comp[:, SF["plv_n"]],
                    "common": float(comp[0, SF["common"]]) if len(comp) else 0.0})
    out.sort(key=lambda s: s["lo"])
    return out


def _sieve_state(f: np.ndarray, se: np.ndarray) -> tuple[float, float, float, np.ndarray]:
    """(score, g, SE of g, orders) of the sieve on effective values (D11: components measured on the same
    frames, errors possibly correlated -- the same rule in the observed values and in the null)."""
    _, g, _, score, order = sieve_members(f, se, correlated=True)
    if not math.isfinite(score):
        return math.nan, math.nan, math.nan, order
    low = int(np.nanargmin(np.where(order >= 1, f, np.nan))) if np.any(order >= 1) else -1
    sg = float(se[low] / order[low]) if low >= 0 and order[low] >= 1 else math.nan
    return float(score), float(g), sg, order


def _measurable(sub: dict) -> str | None:
    """None when the sieve can be run on the subinterval, else the reason it is UNKNOWN."""
    k = len(sub["crank"])
    if k == 0:
        return "no_component"
    if sub.get("common", 0.0) < COMMON_MIN_WINDOWS:
        return "no_common_support"                       # D11: never assembled from successive observations
    if not np.all(np.isfinite(sub["f"]) & (sub["f"] > 0) & np.isfinite(sub["se"]) & (sub["se"] >= 0)):
        return "unmeasured_component"
    if k < 3:
        return "fewer_than_3_components"
    return None


def _walk(states: list[str], subs: list[dict], gs: list[tuple[float, float]] | None = None) -> dict:
    """Transitions of one segment (D10). A transition is measured only between two *adjacent* decided
    subintervals; a change between two decided subintervals separated by UNKNOWN ones is counted apart
    (``unresolved_across_unknown``: when and whether it happened is not measured). Harmonic runs: maximal runs
    of HARMONIC subintervals; runs separated only by UNKNOWN ones may be one (``runs_min``) or several
    (``runs_max``). ``gs``: (g, SE) per subinterval, for the modification of a periodicity that goes on."""
    out = {"appear": 0, "disappear": 0, "modified": 0, "unresolved_across_unknown": 0, "same_components_change": 0}
    for j in range(len(states) - 1):
        a, b = states[j], states[j + 1]
        if a == "UNKNOWN" or b == "UNKNOWN":
            continue
        if a != b:
            out["appear" if b == "HARMONIC" else "disappear"] += 1
            if set(subs[j]["crank"].tolist()) == set(subs[j + 1]["crank"].tolist()):
                out["same_components_change"] += 1
        elif a == "HARMONIC" and gs is not None:
            (g1, s1), (g2, s2) = gs[j], gs[j + 1]
            if all(math.isfinite(v) for v in (g1, s1, g2, s2)) and abs(g1 - g2) > _z_bonferroni(1) * math.hypot(s1, s2):
                out["modified"] += 1
    decided = [(j, s) for j, s in enumerate(states) if s != "UNKNOWN"]
    for (ja, sa), (jb, sb) in zip(decided[:-1], decided[1:]):
        if jb > ja + 1 and sa != sb:
            out["unresolved_across_unknown"] += 1
    runs_max, runs_min, previous = 0, 0, None
    for j, s in enumerate(states):
        if s == "HARMONIC" and (j == 0 or states[j - 1] != "HARMONIC"):
            runs_max += 1
        if s != "UNKNOWN":
            if s == "HARMONIC" and previous != "HARMONIC":
                runs_min += 1
            previous = s
    out.update(runs_min=runs_min, runs_max=runs_max)
    out["changes"] = out["appear"] + out["disappear"]
    return out


def periodicity_subintervals(tables: dict, label: np.ndarray, unit: np.ndarray | None = None, *, rng=None,
                             null_rounds: int = 20, return_states: bool = False):
    """Appearance, disappearance and modification of periodicity inside a segment (D10).

    ``tables``: row -> :func:`subinterval_table` of one mode and resolution. Every subinterval uses the
    *effective* frequencies, levels and phases of its own trajectory points (never the representative value of
    the whole component), and its boundaries include the points where a component that goes on changes its
    frequency, so a periodicity that changes without any onset / offset is seen.

    State of each subinterval: HARMONIC / NOT_HARMONIC (sieve on the effective values against the null of the
    same component count) or UNKNOWN with its reason (:data:`UNKNOWN_REASONS`) -- an unknown subinterval is kept
    in the sequence, never removed, and no transition is declared across it (:func:`_walk`). Counts: appearances
    and disappearances (each transition), distinct segments with each / both / any, modifications of a
    periodicity that goes on (``g`` moved beyond its SE between adjacent HARMONIC subintervals), changes with an
    unchanged component set, harmonic runs (bounds), changes unresolved across unknown subintervals.

    Null (no independence between subintervals is assumed): in each round every component of a segment is
    replaced by the reference frequency of a component drawn from the same unit (within-unit permutation, as for
    the segment sieve) *once for all its subintervals*, keeping its own relative motion and relative SE; the
    subintervals of one segment therefore share their draws exactly as the real ones share their components.
    The null of the scores per component count and the null distribution of the transition counts both come from
    these rounds; per label the observed number of segments with a change is compared with the rounds (Monte
    Carlo p) and, with the unit as the cluster, with its expectation (cluster-robust t). ``return_states``:
    also ``{row: [(t0, t1, state)]}`` for :func:`periodicity_coevolution`."""
    from scipy.stats import t as student

    rng = np.random.default_rng(0) if rng is None else rng
    segments = {i: _segment_subintervals(t) for i, t in tables.items()}
    segments = {i: s for i, s in segments.items() if s}
    reference = {}
    for i, subs in segments.items():
        values = defaultdict(list)
        for s in subs:
            for c, f in zip(s["crank"], s["f"]):
                if math.isfinite(f) and f > 0:
                    values[int(c)].append(f)
        reference[i] = {c: float(np.median(v)) for c, v in values.items()}
    units = np.asarray(unit) if unit is not None else np.arange(len(label))
    by_unit = defaultdict(list)
    for i in segments:
        by_unit[units[i]].append(i)
    reasons = {i: [_measurable(s) for s in subs] for i, subs in segments.items()}
    # null rounds: component-level draws within the unit (shared by all the subintervals of a component)
    null_scores = []
    for _ in range(max(int(null_rounds), 0)):
        scores = {}
        for u, idx in by_unit.items():
            pool = np.asarray([f for i in idx for f in reference[i].values()])
            if not len(pool):
                continue
            pool = pool[rng.permutation(len(pool))]
            pos = 0
            for i in idx:
                drawn = {}
                for c in sorted(reference[i]):
                    drawn[c] = pool[pos]
                    pos += 1
                for j, (s, why) in enumerate(zip(segments[i], reasons[i])):
                    if why is not None:
                        continue
                    factor = np.asarray([drawn[int(c)] / reference[i][int(c)] for c in s["crank"]])
                    sc, g, sg, _ = _sieve_state(s["f"] * factor, s["se"] * factor)
                    scores[(i, j)] = (len(s["crank"]), sc, g, sg)
        null_scores.append(scores)
    pooled = defaultdict(list)
    for scores in null_scores:
        for k, sc, _, _ in scores.values():
            if math.isfinite(sc):
                pooled[k].append(sc)
    nulls = {k: np.sort(np.asarray(v)) for k, v in pooled.items() if len(v) >= 20}

    def decide(i, j, item):
        why = reasons[i][j]
        if why is not None:
            return "UNKNOWN", why
        k, sc = item[0], item[1]
        if k not in nulls:
            return "UNKNOWN", "no_null_for_k"
        if not math.isfinite(sc):
            return "UNKNOWN", "no_decided_candidate"
        return ("HARMONIC" if _null_p(nulls[k], sc) < ALPHA else "NOT_HARMONIC"), None

    observed, states_of, unknown = {}, {}, Counter()
    per_sub = Counter()
    phase_cell = defaultdict(lambda: {"tested": 0, "locked": 0, "plv": []})
    tilt_cell = defaultdict(lambda: {"tilts": [], "changes": 0, "compared": 0})
    freq_cell = defaultdict(lambda: {"adjacent": 0, "frequency_change": 0, "with_state_change": 0,
                                     "with_modification": 0})
    for i, subs in segments.items():
        states, gs, tilts = [], [], []
        for j, s in enumerate(subs):
            item = ((len(s["crank"]),) + _sieve_state(s["f"], s["se"])[:3]) if reasons[i][j] is None else (0, math.nan)
            state, why = decide(i, j, item)
            states.append(state)
            gs.append((item[2], item[3]) if len(item) > 2 else (math.nan, math.nan))
            per_sub[state] += 1
            if why:
                unknown[why] += 1
            tilt = None
            if state == "HARMONIC":
                order = _sieve_state(s["f"], s["se"])[3]
                explained = np.flatnonzero(order >= 1)
                tilt = _tilt(order[explained].astype(float), s["L"][explained], s["L_se"][explained])
                if tilt:
                    tilt_cell[label[i]]["tilts"].append(tilt[0])
                tested = [x for x in explained if s["plv_n"][x] >= 3 and math.isfinite(s["plv"][x])]
                for x in tested:
                    cell = phase_cell[label[i]]
                    cell["tested"] += 1
                    cell["plv"].append(float(s["plv"][x]))
                    cell["locked"] += _rayleigh_p(float(s["plv"][x]), int(s["plv_n"][x])) < ALPHA / len(tested)
            tilts.append(tilt)
        walk = _walk(states, subs, gs)
        for j in range(len(subs) - 1):
            if states[j] == "UNKNOWN" or states[j + 1] == "UNKNOWN":
                continue
            a, b = subs[j], subs[j + 1]
            common = [(x, y) for x, ca in enumerate(a["crank"]) for y, cb in enumerate(b["crank"]) if ca == cb]
            z = [abs(a["f"][x] - b["f"][y]) / math.hypot(a["se"][x], b["se"][y]) for x, y in common
                 if math.hypot(a["se"][x], b["se"][y]) > 0]
            cell = freq_cell[label[i]]
            cell["adjacent"] += 1
            if z and max(z) > _z_bonferroni(len(z)):
                cell["frequency_change"] += 1
                cell["with_state_change"] += states[j] != states[j + 1]
                if states[j] == states[j + 1] == "HARMONIC":
                    g1, s1 = gs[j]
                    g2, s2 = gs[j + 1]
                    cell["with_modification"] += bool(all(math.isfinite(v) for v in (g1, s1, g2, s2))
                                                      and abs(g1 - g2) > _z_bonferroni(1) * math.hypot(s1, s2))
            if tilts[j] and tilts[j + 1]:
                tilt_cell[label[i]]["compared"] += 1
                (t1, e1), (t2, e2) = tilts[j], tilts[j + 1]
                tilt_cell[label[i]]["changes"] += abs(t1 - t2) > _z_bonferroni(1) * math.hypot(e1, e2)
        observed[i] = walk
        states_of[i] = [(s["lo"], s["hi"], st) for s, st in zip(subs, states)]
    # null transitions: the same decisions and the same walk on every round
    null_any = defaultdict(list)
    for scores in null_scores:
        for i, subs in segments.items():
            states = [decide(i, j, scores.get((i, j), (0, math.nan)))[0] for j in range(len(subs))]
            null_any[i].append(_walk(states, subs)["changes"] > 0)
    per_label = defaultdict(lambda: {"analysed": 0, "appear": 0, "disappear": 0, "both": 0, "any": 0,
                                     "appear_total": 0, "disappear_total": 0, "modified": 0, "modified_total": 0,
                                     "same_components": 0, "unresolved": 0, "runs_min": [], "runs_max": [],
                                     "decided_parts": [], "expected": [], "units": defaultdict(lambda: [0.0, 0.0]),
                                     "rounds": np.zeros(len(null_scores))})
    for i, walk in observed.items():
        decided = sum(st != "UNKNOWN" for _, _, st in states_of[i])
        if not decided:
            continue
        cell = per_label[label[i]]
        cell["analysed"] += 1
        cell["decided_parts"].append(decided)
        cell["appear"] += walk["appear"] > 0
        cell["disappear"] += walk["disappear"] > 0
        cell["both"] += walk["appear"] > 0 and walk["disappear"] > 0
        cell["any"] += walk["changes"] > 0
        cell["appear_total"] += walk["appear"]
        cell["disappear_total"] += walk["disappear"]
        cell["modified"] += walk["modified"] > 0
        cell["modified_total"] += walk["modified"]
        cell["same_components"] += walk["same_components_change"]
        cell["unresolved"] += walk["unresolved_across_unknown"]
        cell["runs_min"].append(walk["runs_min"])
        cell["runs_max"].append(walk["runs_max"])
        expected = float(np.mean(null_any[i])) if null_any[i] else math.nan
        cell["expected"].append(expected)
        cell["units"][units[i]][0] += float(walk["changes"] > 0)
        cell["units"][units[i]][1] += expected if math.isfinite(expected) else 0.0
        if null_any[i]:
            cell["rounds"] += np.asarray(null_any[i], dtype=float)
    out = {}
    for lab, cell in sorted(per_label.items()):
        n = cell["analysed"]
        diffs = np.asarray([o - e for o, e in cell["units"].values()])
        m = len(diffs)
        clustered = None
        if m >= 2 and np.sum(diffs ** 2) > 0:
            tstat = float(diffs.sum() / math.sqrt(np.sum(diffs ** 2) * m / (m - 1)))
            clustered = {"units": m, "t": tstat, "p_one_sided": float(student.sf(tstat, m - 1))}
        rounds = cell["rounds"]
        fc, ph, tl = freq_cell.get(lab, {}), phase_cell.get(lab), tilt_cell.get(lab)
        out[lab] = {
            "segments_analysed": n,
            "subintervals": "adaptive: component spans + effective frequency changes (D10)",
            "decided_parts_median": float(np.median(cell["decided_parts"])),
            "segments_with_appearance": cell["appear"], "segments_with_disappearance": cell["disappear"],
            "segments_with_both": cell["both"], "segments_with_any_change": cell["any"],
            "appearances_total": cell["appear_total"], "disappearances_total": cell["disappear_total"],
            "share_appearance": cell["appear"] / n, "share_disappearance": cell["disappear"] / n,
            "share_any_change": cell["any"] / n,
            "segments_with_modification": cell["modified"], "modifications_total": cell["modified_total"],
            "changes_with_unchanged_components": cell["same_components"],
            "changes_unresolved_across_unknown": cell["unresolved"],
            "harmonic_runs_median_bounds": [float(np.median(cell["runs_min"])), float(np.median(cell["runs_max"]))],
            "expected_share_any_change_null": (float(np.nanmean(cell["expected"]))
                                               if np.isfinite(cell["expected"]).any() else None),
            "monte_carlo_p_any_change": (float((np.sum(rounds >= cell["any"]) + 1) / (len(rounds) + 1))
                                         if len(rounds) else None),
            "change_unit_clustered": clustered,
            "adjacent_decided_pairs": fc.get("adjacent", 0),
            "adjacent_with_frequency_change": fc.get("frequency_change", 0),
            "frequency_change_with_state_change": fc.get("with_state_change", 0),
            "frequency_change_with_periodicity_modified": fc.get("with_modification", 0),
            "phase_locking": ({"members_tested": ph["tested"], "locked": ph["locked"],
                               "plv_median": _median(ph["plv"])} if ph else None),
            "series_tilt": ({"subintervals_fitted": len(tl["tilts"]), "tilt_db_per_octave_median": _median(tl["tilts"]),
                             "adjacent_compared": tl["compared"], "adjacent_tilt_changes": tl["changes"]}
                            if tl else None)}
    summary = {"labels": out, "subintervals_by_state": dict(per_sub), "unknown_by_reason": dict(unknown),
               "segments_with_tables": len(segments), "null_rounds": int(null_rounds),
               "null_component_counts": sorted(int(k) for k in nulls),
               "null": "component-level within-unit draws shared by the subintervals of each component "
                       "(their dependence is kept; no independence between subintervals is assumed)",
               "unknown_rule": "UNKNOWN subintervals are kept; no transition is declared across them"}
    return (summary, states_of) if return_states else summary


def periodicity_coevolution(states: dict) -> dict:
    """Co-evolution of the periodicity state across resolutions (D5 / D10): for every pair of resolutions
    (``states``: resolution -> {row: [(t0, t1, state)]}) and every decided subinterval of the first, the state
    of the second at its centre time; agreement and the shares harmonic at only one of the two over the times
    both decided. UNKNOWN subintervals are never compared; they are counted (``unknown_at_*``)."""
    out = {}
    keys = sorted(states, key=lambda r: int(re.sub(r"\D", "", r) or 0))
    for ra, rb in combinations(keys, 2):
        agree = only_a = only_b = both = unknown_a = unknown_b = 0
        for row, parts in states[ra].items():
            other = states[rb].get(row)
            if not other:
                continue
            for lo, hi, sa in parts:
                if sa == "UNKNOWN":
                    unknown_a += 1
                    continue
                centre = (lo + hi) / 2
                match = [s for a, b, s in other if a <= centre < b]
                if not match:
                    continue
                if match[0] == "UNKNOWN":
                    unknown_b += 1
                    continue
                ha, hb = sa == "HARMONIC", match[0] == "HARMONIC"
                both += 1
                agree += ha == hb
                only_a += ha and not hb
                only_b += hb and not ha
        out[f"{ra}~{rb}"] = {"compared_parts": both, "agreement": agree / both if both else None,
                             "harmonic_only_at_" + ra: only_a / both if both else None,
                             "harmonic_only_at_" + rb: only_b / both if both else None,
                             "unknown_at_" + ra: unknown_a, "unknown_at_" + rb: unknown_b}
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
           "series_amplitudes", "periodicity_subintervals", "periodicity_coevolution", "aperiodic_recurrence", "intonation",
           "DEFAULT_BANDS", "disjoint_step", "subinterval_table", "SUBINTERVAL_FIELDS", "SUBINTERVAL_STATES", "UNKNOWN_REASONS"]
