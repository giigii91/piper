"""L24 (AC-11, AC-29, AC-30, ST-11): temporal support of the relations.

* AC-11: the time derivatives of the level tilt keep the octave (dB per octave and second) and the unit
  validator of the grammar never combines them with a level slope (dB/s);
* AC-29: the divergence test of a group of k members holds its level for every admissible covariance of the
  members (correlation bounds of unknown sign), checked algebraically and through ``group_relations``;
* AC-30: Bartlett's effective size uses autocorrelations at physical lags (an interruption is not compressed),
  checked against an explicit sum over the pairs at each lag;
* ST-11: the per-subinterval counts use windows without a common sample, ``ceil`` of the lengths in samples,
  checked against integer arithmetic.

Synthetic data only. New names of the code are reached through the modules inside the tests (never imported at
module level), so the file is collected on the code before L24.
"""
import math

import numpy as np
import pytest
from scipy.stats import beta, chi2

from phonolab import events as ev
from phonolab import grammar as gr
from phonolab import harmonics as hm
from phonolab import trajectory as tj

SR = 16000
STEM = "isolated:res32:crank1~2~3:"


# ======================================================================================================= AC-11
def test_ac11_group_tilt_derivatives_keep_the_octave():
    units = {p: ev.feature_units(STEM + p) for p in ("Ltilt", "Ltilt_se", "Ltilt_s", "Ltilt_s_se", "Ltilt_s_ub",
                                                      "Ltilt_c", "Ltilt_c_se")}
    assert units == {"Ltilt": "dB/oct", "Ltilt_se": "dB/oct", "Ltilt_s": "dB/(oct s)", "Ltilt_s_se": "dB/(oct s)",
                     "Ltilt_s_ub": "dB/(oct s)", "Ltilt_c": "dB/(oct s^2)", "Ltilt_c_se": "dB/(oct s^2)"}
    # controls: the other relation trajectories of a group are unchanged
    assert ev.feature_units(STEM + "gL_s") == "dB/s" and ev.feature_units(STEM + "gL_c") == "dB/s^2"
    assert ev.feature_units(STEM + "sr1_s") == "1/s" and ev.feature_units(STEM + "sr1_c") == "1/s^2"


def test_ac11_indexed_tilt_segments_keep_the_octave():
    expect = {"Ltilt_seg1_v": "dB/oct", "Ltilt_seg1_d1": "dB/(oct s)", "Ltilt_seg1_d1_se": "dB/(oct s)",
              "Ltilt_seg1_ub": "dB/(oct s)", "Ltilt_seg1_d2": "dB/(oct s^2)", "Ltilt_seg1_d3": "dB/(oct s^3)",
              "Ltilt_run1_rate": "dB/(oct s)", "Ltilt_seg1_t": "s"}
    assert {p: tj.shape_unit(p) for p in expect} == expect
    # controls: level, spacing ratio and group level segments keep their units
    assert tj.shape_unit("Lseg1_d2") == "dB/s^2" and tj.shape_unit("gL_seg1_d1") == "dB/s"
    assert tj.shape_unit("sr1_seg1_d2") == "1/s^2" and tj.shape_unit("fseg1_d3") == "Hz/s^3"


def test_ac11_unit_validator_distinguishes_the_tilt_rate_from_a_level_slope():
    dims = {u: gr.UNITS[u][0] for u in ("dB/oct", "dB/(oct s)", "dB/(oct s^2)", "dB/s", "dB", "s")}
    # independent composition: d/dt divides by a second, the octave stays in the denominator
    assert dims["dB/(oct s)"] == tuple(a - b for a, b in zip(dims["dB/oct"], dims["s"]))
    assert dims["dB/(oct s^2)"] == tuple(a - 2 * b for a, b in zip(dims["dB/oct"], dims["s"]))
    assert dims["dB/(oct s)"] != dims["dB/s"] and dims["dB/oct"] != dims["dB"]
    refused = [gr._rel("x", "diff", [STEM + "Ltilt_s", STEM + "gL_s"], "t"),
               gr._rel("x", "diff", [STEM + "Ltilt_c", STEM + "gL_c"], "t"),
               gr._rel("x", "diff", [STEM + "Ltilt", STEM + "gL"], "t")]
    assert not any(gr._typed(r) for r in refused)
    # control: the same property of two groups is still comparable
    other = "isolated:res32:crank2~3~4:"
    assert gr._typed(gr._rel("x", "diff", [STEM + "Ltilt_s", other + "Ltilt_s"], "t"))


def test_ac11_no_relation_combines_the_tilt_with_the_level_of_a_group():
    names = [s + p for s in (STEM, "isolated:res32:crank2~3~4:")
             for p in ("Ltilt", "Ltilt_s", "Ltilt_c", "gL", "gL_s", "gL_c", "sr1", "sr1_s")]
    relations = list(gr.generate(names))
    for stream in gr.lazy_families(names).values():
        relations += list(stream())
    mixed, across = [], []
    for rel in relations:
        props = [ev.parse_feature(n)["property"] for n in rel["inputs"]]
        if any(p.startswith("Ltilt") for p in props) and any(p.startswith("gL") for p in props):
            mixed.append(rel["name"])
        if props and all(p == "Ltilt_s" for p in props):
            across.append(rel["name"])
    assert mixed == []
    assert across                                   # control: tilt rates of two groups still compared


def test_ac11_the_chain_exports_the_tilt_rate_with_its_octave():
    t = np.arange(int(0.3 * SR)) / SR
    x = sum((0.3 / m) * (1 + 0.5 * m * t) * np.sin(2 * np.pi * 200 * m * t) for m in (1, 2, 3))
    x = x + np.random.default_rng(0).normal(0, 1e-4, len(t))
    from phonolab.measurement import MeasureConfig

    feats = ev.segment_features(ev.measure_events(x, SR, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.032,))))
    tilt = {n: v for n, v in feats.items() if ":Ltilt" in n and v[0] == 1}
    rates = [n for n in tilt if n.endswith(("Ltilt_s", "Ltilt_seg1_d1", "Ltilt_run1_rate"))]
    assert len(rates) == 3
    assert all(ev.feature_units(n) == "dB/(oct s)" for n in rates)
    assert all(ev.feature_units(n) == "dB/(oct s^2)" for n in tilt if n.endswith(("Ltilt_c", "Ltilt_seg1_d2")))
    # the tilt of 1/m amplitudes growing as (1 + 0.5 m t) rises: the rate is positive and measured
    assert tilt[rates[0]][1] > 0


# ======================================================================================================= AC-29
def _bounds(k, r):
    return (1 - r) * np.eye(k) + r * np.ones((k, k))


def _opposite(k, r):
    """Admissible correlation (|R_mn| = r, PSD) with opposite phase between two subgroups."""
    u = np.array([1.0] * (k // 2) + [-1.0] * (k - k // 2))
    return (1 - r) * np.eye(k) + r * np.outer(u, u)


def _old_inflation(rho):
    off = ~np.eye(len(rho), dtype=bool)
    return 1 + float(np.max(rho[off]))


def _projection_eigenvalues(C, sigma0):
    """Eigenvalues of C^1/2 M C^1/2, M = A'(A Sigma0 A')^-1 A (A: the k - 1 contrasts)."""
    k = len(C)
    A = np.hstack([np.eye(k - 1), -np.ones((k - 1, 1))])
    M = A.T @ np.linalg.solve(A @ sigma0 @ A.T, A)
    L = np.linalg.cholesky(C + 1e-300 * np.eye(k))
    return np.linalg.eigvalsh(L.T @ M @ L)


@pytest.mark.parametrize("k", [2, 3, 4, 8])
def test_ac29_inflation_is_the_largest_eigenvalue_of_the_bounds_and_is_attained(k):
    for r in (0.3, 0.6):
        lam = ev.group_inflation(_bounds(k, r))
        assert lam == pytest.approx(1 + (k - 1) * r, rel=1e-12)          # analytic lambda_max of the bounds
        # attained: the opposite-phase admissible correlation has exactly that eigenvalue
        assert np.linalg.eigvalsh(_opposite(k, r))[-1] == pytest.approx(lam, rel=1e-12)
        if k == 2:
            assert lam == pytest.approx(_old_inflation(_bounds(2, r)), rel=1e-15)   # control: k = 2 unchanged


@pytest.mark.parametrize("k", [2, 3, 4, 8])
def test_ac29_published_bound_covers_every_admissible_covariance(k):
    rng = np.random.default_rng(100 + k)
    s = np.linspace(1.0, 2.0, k)
    D = np.diag(s)
    for r in (0.3, 0.6):
        rho = _bounds(k, r)
        sigma_new = ev.group_inflation(rho) * D @ D
        sigma_old = _old_inflation(rho) * D @ D
        cases = [_opposite(k, r), np.eye(k), _bounds(k, r)]
        # random admissible correlations: random signs, entries within the bounds, PSD
        while len(cases) < 40:
            signs = rng.choice([-1.0, 1.0], size=(k, k))
            R = np.triu(signs * rng.uniform(0, r, size=(k, k)), 1)
            R = R + R.T + np.eye(k)
            if np.linalg.eigvalsh(R)[0] >= 0:
                cases.append(R)
        worst_old = 0.0
        for R in cases:
            C = D @ R @ D
            mu = _projection_eigenvalues(C, sigma_new)
            assert mu[-1] <= 1 + 1e-10, (k, r, mu[-1])                # chi-square(k - 1) dominates
            worst_old = max(worst_old, _projection_eigenvalues(C, sigma_old)[-1])
        if k == 2:
            assert worst_old <= 1 + 1e-10                                # the factor was valid for two members
        else:
            assert worst_old > 1 + 1e-6                                  # 1 + max rho was not


def _fake_group(monkeypatch, d, s, rho, n=4):
    """``group_relations`` on k members whose GLS slopes are ``d`` with SE ``s`` and whose error correlation
    bounds are ``rho`` (the stored trajectories are replaced, the divergence code is the real one)."""
    k = len(d)
    frames = np.arange(n, dtype=float)
    times = frames * 0.004
    f = np.vstack([np.full(n, 100.0 * (m + 1) + 37.0 * m * m) for m in range(k)])   # f1 + f2 != f3
    common = {"frames": frames, "times": times, "f": f, "L": np.zeros((k, n)), "phase": np.zeros((k, n)),
              "sdf": np.ones((k, n)), "sdl": np.ones((k, n)), "rho_f": rho, "rho_L": rho}
    monkeypatch.setattr(ev, "group_series", lambda *a, **kw: ({}, common))
    by_member = {round(float(np.log(f[m, 0])), 9): m for m in range(k)}

    def fake(times_, values, sds, frames_, **kw):
        m = by_member.get(round(float(values[0]), 9))
        if m is None:                                                    # the level series: nothing measured
            return {"d1": math.nan, "d1_se": math.nan, "d2": math.nan, "d2_se": math.nan}
        return {"d1": float(d[m]), "d1_se": float(s[m]), "d2": math.nan, "d2_se": math.nan}

    monkeypatch.setattr(ev, "derivatives", fake)
    row = np.zeros(len(ev.COMPONENT_FIELDS))
    row[ev.CF["first_s"]], row[ev.CF["last_s"]] = times[0], times[-1]
    return ev.group_relations([np.zeros((n, 8))] * k, [row] * k, [{}] * k, hop_s=0.004, window_s=0.016,
                              lobe_hz=60.0)


@pytest.mark.parametrize("k", [3, 4, 8])
def test_ac29_group_relations_uses_the_bound_of_the_whole_group(monkeypatch, k):
    rng = np.random.default_rng(29 + k)
    r = 0.6
    s = np.linspace(0.01, 0.02, k)
    for _ in range(5):
        d = rng.normal(0, 0.03, k)
        out = _fake_group(monkeypatch, d, s, _bounds(k, r))
        # reference: weights 1 / ((1 + (k - 1) r) s^2) (analytic lambda), residuals about the weighted mean
        w = 1 / ((1 + (k - 1) * r) * s ** 2)
        centre = np.sum(w * d) / np.sum(w)
        chi = float(np.sum(w * (d - centre) ** 2)) / (k - 1)
        assert out["lfs_chi"] == pytest.approx(chi, rel=1e-12)
        assert out["lfs_df_count"] == k - 1
        assert out["lfs_div"] == (1.0 if chi > tj.chi2_limit(k - 1) else 0.0)


def test_ac29_two_members_keep_the_previous_statistic(monkeypatch):
    """Control (k = 2 is reached through the same code with a two-member bound matrix)."""
    d, s, r = np.array([0.02, -0.01]), np.array([0.01, 0.015]), 0.6
    out = _fake_group(monkeypatch, d, s, _bounds(2, r))
    w = 1 / ((1 + r) * s ** 2)
    centre = np.sum(w * d) / np.sum(w)
    assert out["lfs_chi"] == pytest.approx(float(np.sum(w * (d - centre) ** 2)), rel=1e-12)


def _rate_ci(hits, n, level=0.999):
    lo = beta.ppf((1 - level) / 2, hits, n - hits + 1) if hits else 0.0
    hi = beta.ppf(1 - (1 - level) / 2, hits + 1, n - hits) if hits < n else 1.0
    return lo, hi


def test_ac29_type_one_error_with_opposite_phase_subgroups():
    """Statistical probe (distinct from the algebra above, with its own uncertainty): realisations under the
    null with the admissible opposite-phase correlation; the statistic is the one checked equal to
    ``group_relations`` above. Clopper-Pearson 99.9 % intervals."""
    rng = np.random.default_rng(2929)
    alpha = tj.ADEQUACY_ALPHA
    k, r, n = 8, 0.6, 400_000
    s = np.linspace(1.0, 2.0, k)
    C = np.diag(s) @ _opposite(k, r) @ np.diag(s)
    z = rng.standard_normal((n, k)) @ np.linalg.cholesky(C).T
    rates = {}
    for name, lam in (("old", _old_inflation(_bounds(k, r))), ("new", ev.group_inflation(_bounds(k, r)))):
        w = 1 / (lam * s ** 2)
        centre = (z @ w) / w.sum()
        q = np.sum(w * (z - centre[:, None]) ** 2, axis=1)
        rates[name] = int(np.sum(q > chi2.ppf(1 - alpha, k - 1)))
    assert _rate_ci(rates["new"], n)[1] <= alpha                 # within the nominal level
    assert _rate_ci(rates["old"], n)[0] > alpha                  # the previous factor exceeded it


# ======================================================================================================= AC-30
def _reference_bartlett(x, y, grid):
    """Correlation and Bartlett size with the autocorrelation at lag L summed over the pairs exactly L grid
    steps apart (explicit double loop, no dense array)."""
    t = grid.astype(float)
    x = x - np.polyval(np.polyfit(t - t.mean(), x, 1), t - t.mean())
    y = y - np.polyval(np.polyfit(t - t.mean(), y, 1), t - t.mean())
    n = len(x)
    lags = max(1, n // 4)

    where = {int(g): i for i, g in enumerate(grid)}

    def acf(z):
        z = z - z.mean()
        den = float(np.sum(z * z))
        # every pair (i, j) with grid[j] - grid[i] == lag, found by lookup of the partner frame
        return [sum(z[i] * z[where[int(g) + lag]] for i, g in enumerate(grid) if int(g) + lag in where) / den
                for lag in range(lags + 1)]

    ax, ay = acf(x), acf(y)
    denominator = 1 + 2 * sum(ax[lag] * ay[lag] for lag in range(1, lags + 1))
    n_b = float(min(n, n / denominator)) if denominator > 0 else float(n)
    return float(np.corrcoef(x, y)[0, 1]), n_b


def _series(grid, seed):
    rng = np.random.default_rng(seed)
    z = np.cumsum(rng.standard_normal(len(grid)))
    return np.sin(grid / 3.0) + 0.3 * z, np.cos(grid / 2.5) + 0.3 * np.roll(z, 1)


@pytest.mark.parametrize("gap", [3, 20, 98])
def test_ac30_autocorrelation_at_physical_lags_across_a_gap(gap):
    hop = 0.004
    base = np.arange(12)
    grid = np.concatenate([base, base + 12 + gap])
    x, y = _series(grid, 30)
    r, n_b = tj.bartlett(x, y, grid * hop + 0.123, hop_s=hop)
    ref = _reference_bartlett(x, y, grid)
    assert r == pytest.approx(ref[0], rel=1e-12)
    assert n_b == pytest.approx(ref[1], rel=1e-12)
    # without hop_s the grid comes from the smallest spacing (one hop here): same value
    assert tj.bartlett(x, y, grid * hop + 0.123)[1] == pytest.approx(ref[1], rel=1e-12)


def test_ac30_pairs_per_lag_follow_the_physical_times():
    """Only the gap changes: the pairs counted at lag 1 are those one hop apart (22 inside the two pieces),
    never the two points on either side of the gap; the compacted sequence had 23."""
    hop = 0.004
    base = np.arange(12)
    for gap in (3, 20, 98):
        grid = np.concatenate([base, base + 12 + gap])
        times = grid * hop
        cells = np.round((times - times.min()) / hop).astype(int)
        pairs = sum(1 for i in range(len(cells)) for j in range(len(cells)) if cells[j] - cells[i] == 1)
        assert pairs == 22
    # and the value moves with the gap only through these pairs (equal to the reference for every gap)
    values = {gap: tj.bartlett(*_series(np.concatenate([base, base + 12 + gap]), 30),
                               np.concatenate([base, base + 12 + gap]) * hop, hop_s=hop)[1] for gap in (3, 20, 98)}
    assert len(set(round(v, 12) for v in values.values())) == 3


def test_ac30_uniform_grid_recovers_the_previous_value():
    """Control: without a gap (and without times) the value is the compacted formula of before."""
    grid = np.arange(30)
    x, y = _series(grid, 31)

    def previous(x, y, t):
        x = x - np.polyval(np.polyfit(t, x, 1), t)
        y = y - np.polyval(np.polyfit(t, y, 1), t)
        n = len(x)

        def acf(z):
            z = z - z.mean()
            full = np.correlate(z, z, mode="full")[n - 1:]
            return full / full[0]

        ax, ay = acf(x), acf(y)
        lags = max(1, n // 4)
        d = 1 + 2 * float(np.sum(ax[1:lags + 1] * ay[1:lags + 1]))
        return float(min(n, n / d)) if d > 0 else float(n)

    t = grid * 0.004
    assert tj.bartlett(x, y, t, hop_s=0.004)[1] == pytest.approx(previous(x, y, t - t.mean()), rel=1e-12)
    assert tj.bartlett(x, y)[1] == pytest.approx(previous(x, y, grid.astype(float)), rel=1e-12)


def test_ac30_every_caller_passes_the_hop_and_gets_the_reference(monkeypatch):
    """End to end: two slowly modulated components interrupted for 20 ms (the tracker bridges the
    interruption, so each component keeps frames on both sides); every Bartlett call of the feature chain
    receives the frame hop, and the calls on gapped series equal the reference."""
    from phonolab.measurement import MeasureConfig

    calls = []
    original = tj.bartlett

    def recorder(x, y, times=None, *, hop_s=None):
        out = original(x, y, times, hop_s=hop_s)
        calls.append((np.array(x), np.array(y), None if times is None else np.array(times), hop_s, out))
        return out

    monkeypatch.setattr(tj, "bartlett", recorder)
    monkeypatch.setattr(ev, "bartlett", recorder)
    t = np.arange(int(0.6 * SR)) / SR
    env = np.where((t > 0.25) & (t < 0.27), 0.0, 1.0)
    mod = 1 + 0.2 * np.sin(2 * np.pi * 3 * t)
    x = env * (0.3 * mod * np.sin(2 * np.pi * (500 * t + 0.5 * np.sin(2 * np.pi * 3 * t)))
               + 0.2 * mod * np.sin(2 * np.pi * (1300 * t + 1.3 * np.sin(2 * np.pi * 3 * t))))
    x = x + np.random.default_rng(0).normal(0, 1e-4, len(t))
    events = ev.measure_events(x, SR, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.016,)))
    ev.segment_features(events)
    hop = events["resolutions"][0]["hop_s"]
    assert calls
    assert all(c[3] == hop for c in calls)
    gapped = [c for c in calls if c[2] is not None
              and np.max(np.diff(np.round((c[2] - c[2].min()) / hop))) > 1]
    assert len(gapped) >= 3 and all(len(c[0]) >= 100 for c in gapped)   # the property is actually reached
    for x_, y_, times, _, (r, n_b) in gapped:
        grid = np.round((times - times.min()) / hop).astype(int)
        assert np.max(np.diff(grid)) > 10                                   # an interruption, not a lost frame
        ref_r, ref_n = _reference_bartlett(x_, y_, grid)
        assert n_b == pytest.approx(ref_n, rel=1e-9)
        assert (math.isnan(r) and ref_n < tj.MIN_BARTLETT) or r == pytest.approx(ref_r, rel=1e-9)


# ======================================================================================================= ST-11
def test_st11_disjoint_step_is_the_ceiling_of_the_sample_lengths():
    assert hm.disjoint_step(272 / SR, 64 / SR) == 5           # 17 ms / 4 ms
    assert hm.disjoint_step(256 / SR, 64 / SR) == 4           # control: whole ratio unchanged
    for sr in (8000, 16000, 22050, 44100, 48000):
        for w in (16, 100, 255, 256, 257, 272, 511, 1024, 2047):
            for h in (1, 7, 16, 32, 64, 100, 128, 255, 256, 441):
                if h <= w:
                    assert hm.disjoint_step(w / sr, h / sr) == -(-w // h), (sr, w, h)


def _harmonic_parts(window_samples, n=60, seed=11):
    hop_s, window_s = 64 / SR, window_samples / SR
    frames = np.arange(n)
    times = frames * hop_s
    rng = np.random.default_rng(seed)
    comps, parts = [], []
    for m in (1, 2, 3):
        f = 200.0 * m + rng.normal(0, 0.5, n)
        phase = np.mod(m * 0.7 + rng.normal(0, 0.3, n), 2 * np.pi)
        parts.append(np.column_stack([np.full(n, m - 1), frames, times, f, np.full(n, -20.0), phase,
                                      np.full(n, 30.0), np.zeros(n)]))
        row = np.zeros(len(ev.COMPONENT_FIELDS))
        row[ev.CF["first_s"]], row[ev.CF["last_s"]] = times[0], times[-1]
        row[ev.CF["frequency_hz"]] = 200.0 * m
        comps.append(row)
    return np.asarray(comps), parts, window_s, hop_s


def test_st11_subinterval_counts_use_windows_without_a_common_sample():
    comps, parts, window_s, hop_s = _harmonic_parts(272)
    table = hm.subinterval_table(comps, parts, lobe_hz=4 / window_s, window_s=window_s, hop_s=hop_s)
    SF = hm.SF
    # reference: frames 0, 5, 10, ... (272 / 64 samples -> 5 hops); 12 of 60
    chosen = ev._independent(np.arange(60), hm.disjoint_step(window_s, hop_s))
    assert list(chosen) == list(range(0, 60, 5))
    assert all((b - a) * 64 >= 272 for a, b in zip(chosen[:-1], chosen[1:]))
    assert set(table[:, SF["independent"]]) == {12.0}
    assert set(table[:, -1]) == {12.0}                                     # n_common
    assert sorted(table[:, SF["plv_n"]]) == [0.0, 12.0, 12.0]              # phases entering the test


def test_st11_standard_errors_and_phase_test_use_the_disjoint_windows():
    comps, parts, window_s, hop_s = _harmonic_parts(272)
    lobe = 4 / window_s
    table = hm.subinterval_table(comps, parts, lobe_hz=lobe, window_s=window_s, hop_s=hop_s)
    SF = hm.SF
    root = math.sqrt(math.pi / 2)
    for row, part in zip(table, parts):
        # reference SE of the effective frequency over the 12 disjoint windows (KAPPA_F lobe / sqrt(2 snr))
        sd_f = ev.KAPPA_F * lobe / math.sqrt(2 * 10 ** (30 / 10))
        picked = part[::5, 3]
        se = max(sd_f / math.sqrt(12) * root, float(np.std(picked, ddof=1)) * root / math.sqrt(12))
        assert row[SF["f_se"]] == pytest.approx(se, rel=1e-12)
    # the phase locking is the circular mean over the same 12 windows
    ref = parts[0][::5, 5]
    for row, part, m in zip(table[1:], parts[1:], (2, 3)):
        psi = 1 * part[::5, 5] - m * ref
        assert row[SF["plv"]] == pytest.approx(abs(np.mean(np.exp(1j * psi))), rel=1e-12)
        assert hm._rayleigh_p(row[SF["plv"]], int(row[SF["plv_n"]])) == hm._rayleigh_p(row[SF["plv"]], 12)


def test_st11_divisible_window_keeps_the_previous_table(monkeypatch):
    """Control: 16 ms / 4 ms -- the table equals the one built with the previous rounding."""
    comps, parts, window_s, hop_s = _harmonic_parts(256)
    new = hm.subinterval_table(comps, parts, lobe_hz=4 / window_s, window_s=window_s, hop_s=hop_s)
    monkeypatch.setattr(hm, "disjoint_step", lambda w, h: max(1, int(round(w / h))))
    old = hm.subinterval_table(comps, parts, lobe_hz=4 / window_s, window_s=window_s, hop_s=hop_s)
    assert np.array_equal(np.nan_to_num(new, nan=-1), np.nan_to_num(old, nan=-1))
    assert set(new[:, hm.SF["independent"]]) == {15.0}


# =================================================================================================== revisions
def test_l24_revision_changes_the_derived_features_only():
    from phonolab import provenance
    from phonolab import stage_d

    assert tj.TRAJECTORY_REVISION not in ("D9", "D9-L22", "D9-L23")
    assert ev.FEATURES_REVISION == f"{ev.EVENTS_REVISION}+{tj.TRAJECTORY_REVISION}+S13"
    assert stage_d.FEATURES_REVISION == ev.FEATURES_REVISION
    modules = ("events", "trajectory", "harmonics", "grammar")
    changed = {("trajectory", "bartlett"), ("trajectory", "shape_unit"), ("trajectory", "_VALUE_UNITS"),
               ("events", "group_relations"), ("events", "group_inflation"), ("events", "COMPONENT_GROUP_FEATURES"),
               ("harmonics", "subinterval_table"), ("harmonics", "disjoint_step")}
    stored = set(provenance.reached(ev.EVENT_PRODUCERS, modules))
    derived = set(provenance.reached(ev.FEATURE_PRODUCERS, modules))
    assert not (stored & changed)
    assert changed <= derived
