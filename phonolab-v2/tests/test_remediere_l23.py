"""L23 (AC-25, AC-26, AC-32): selection of the polynomial degree of a GLS derivative and the bound of each segment.

* AC-25: the Hausman comparison of two degrees uses the variance of the *contrast* of the two estimators, computed
  from their weight vectors under each admissible covariance (and on the same jackknife replicates), checked here
  against an independent computation (direct GLS weights on the unwhitened covariance, explicit delete-one refits);
* AC-26: a missing higher degree no longer hides a lower degree that is fitted and adequate;
* AC-32: every indexed segment exports the bound of its stability with the unit of the slope, kept through the
  event cache and the event set.

Synthetic data only. New names of the code are reached through the modules inside the tests (never imported at
module level), so the file is collected on the code before L23.
"""
import math
import os
import re
import tempfile

import numpy as np
import pytest

from phonolab import events as ev
from phonolab import trajectory as tj

HOP, WIN, LOBE = 0.004, 0.016, 250.0
SR = 16000


# ----------------------------------------------------------------------------------------------- reference (AC-25)
def _reference_setup(times, sd, frames, hop, window, kind):
    """Points and admissible covariances ``D R_j D`` (unwhitened), as :func:`gls_fits` selects them."""
    step = max(1, int(round(tj.GLS_STRIDE * window / hop)))
    pick = tj.stride_points(frames, step)
    t, s, fr = times[pick], sd[pick], frames[pick]
    lag = (fr[:, None] - fr[None, :]) * hop
    covariances = [np.diag(s) @ R @ np.diag(s) for R in tj.correlation_family(lag, window, "blackman-harris", kind)]
    return pick, t, covariances


def _reference_weights(t, V, degree, k, centre, half):
    """Row of the k-th derivative at ``centre`` of the GLS polynomial of ``degree`` with covariance ``V``:
    ``k!/half^k [(X'V^-1 X)^-1 X'V^-1]_k`` (no whitening, no factorisation shared with the code)."""
    X = np.vander((t - centre) / half, degree + 1, increasing=True)
    Vi = np.linalg.inv(V)
    W = np.linalg.solve(X.T @ Vi @ X, X.T @ Vi)
    return W[k] * math.factorial(k) / half ** k, X, W


def _reference_chi2(t, y, covariances, degree, centre, half):
    """Reduced chi-square: ``r'V_w^-1 r`` over the largest expectation an admissible covariance gives it."""
    Vw = covariances[-1]
    _, X, W = _reference_weights(t, Vw, degree, 0, centre, half)
    A = np.eye(len(t)) - X @ W
    Vi = np.linalg.inv(Vw)
    r = A @ y
    return float(r @ Vi @ r) / max(float(np.trace(A.T @ Vi @ A @ V)) for V in covariances)


def _reference_deletion(t, y, Vw, degree, k, i, centre, half):
    """k-th derivative of the GLS polynomial refitted without point i (covariance of the remaining points),
    taken at the mean time of the remaining points."""
    keep = np.arange(len(t)) != i
    tt, yy, VV = t[keep], y[keep], Vw[np.ix_(keep, keep)]
    X = np.vander((tt - centre) / half, degree + 1, increasing=True)
    Vi = np.linalg.inv(VV)
    beta = np.linalg.solve(X.T @ Vi @ X, X.T @ Vi @ yy)
    poly = np.polynomial.Polynomial(beta).deriv(k) if k else np.polynomial.Polynomial(beta)
    return float(poly((tt.mean() - centre) / half)) / half ** k


def _reference_contrast(times, values, sd, frames, kind, low, high, k, hop=HOP, window=WIN):
    pick, t, covariances = _reference_setup(times, sd, frames, hop, window, kind)
    y = np.asarray(values, dtype=float)[pick]
    centre, half = float(t.mean()), float(np.ptp(t) / 2)
    wl, _, _ = _reference_weights(t, covariances[-1], low, k, centre, half)
    wh, _, _ = _reference_weights(t, covariances[-1], high, k, centre, half)
    g = wh - wl
    out = {"diff": float(g @ y), "per_model": [float(g @ V @ g) for V in covariances],
           "naive": [float(wh @ V @ wh - wl @ V @ wl) for V in covariances],
           "inflation": max(1.0, _reference_chi2(t, y, covariances, high, centre, half)), "jackknife": None,
           "n": len(t)}
    n = len(t)
    if n >= high + 4:
        reps = np.array([_reference_deletion(t, y, covariances[-1], high, k, i, centre, half)
                         - _reference_deletion(t, y, covariances[-1], low, k, i, centre, half) for i in range(n)])
        out["jackknife"] = (n - 1) / n * float(np.sum((reps - reps.mean()) ** 2))
    return out


# asymmetric grid with overlapping windows (1 ms hop, 16 ms window): a dense run then widening gaps
_FRAMES25 = np.concatenate([np.arange(0, 40), 40 + np.cumsum([6, 9, 13, 17, 22, 30])]).astype(float)


def _signal25(kind):
    t = _FRAMES25 * 0.001
    sd = np.random.default_rng(5).uniform(0.5, 2.0, len(t))
    tc = t - t.mean()
    y = 100 + 30 * tc + 2e5 * tc ** 3 + 3 * sd * np.random.default_rng(6).standard_normal(len(t))
    return t, y, sd


# ----------------------------------------------------------------------------------------------- AC-25
@pytest.mark.parametrize("kind", ["frequency", "level"])
@pytest.mark.parametrize("k,m", [(1, 1), (2, 2), (1, 2)])
def test_ac25_contrast_variance_is_the_quadratic_form_under_each_admissible_covariance(kind, k, m):
    t, y, sd = _signal25(kind)
    fits = tj.gls_fits(t, y, sd, _FRAMES25, hop_s=0.001, window_s=WIN, kind=kind, degrees=(1, 2, 3, 4, 5))
    got = tj.hausman_contrast(fits, m, k)
    ref = _reference_contrast(t, y, sd, _FRAMES25, kind, m, m + 2, k, hop=0.001)
    assert len(ref["per_model"]) == (2 if kind == "frequency" else 1)       # two admissible covariances (frequency)
    assert got["diff"] == pytest.approx(ref["diff"], rel=1e-8)
    assert got["diff"] == pytest.approx(fits[m + 2][f"d{k}"] - fits[m][f"d{k}"], rel=1e-8)
    assert got["per_model"] == pytest.approx(ref["per_model"], rel=1e-8)
    assert got["inflation"] == pytest.approx(ref["inflation"], rel=1e-8)
    # the decision uses the worst admissible covariance, inflated by the scale of the higher degree
    assert got["variance"] == pytest.approx(max(ref["per_model"]) * ref["inflation"], rel=1e-8)
    assert tj._stable_derivative(fits, m, k) is (abs(ref["diff"]) <= 2 * math.sqrt(got["variance"]))


def test_ac25_difference_of_variances_holds_only_for_the_working_covariance():
    """Algebra of the identity (reference only): Var(h - l) = Var(h) - Var(l) under the working covariance R_w of
    the GLS weights, not under the other admissible frequency covariance R_w' (cross term != Var(l))."""
    t, y, sd = _signal25("frequency")
    ref = _reference_contrast(t, y, sd, _FRAMES25, "frequency", 1, 3, 1, hop=0.001)
    working, other = ref["per_model"][-1], ref["per_model"][0]
    # the identity holds to the numerical tolerance under R_w and fails beyond that same tolerance under R_w'
    # (on this grid by about 2 %; the size depends on the design)
    assert ref["naive"][-1] == pytest.approx(working, rel=1e-6)
    assert ref["naive"][0] != pytest.approx(other, rel=1e-6)
    # the code never forms the difference of the two (inflated, maximised, jackknifed) squared standard errors
    fits = tj.gls_fits(t, y, sd, _FRAMES25, hop_s=0.001, window_s=WIN, kind="frequency", degrees=(1, 2, 3))
    old = abs(fits[3]["d1_se"] ** 2 - fits[1]["d1_se"] ** 2)
    assert tj.hausman_contrast(fits, 1, 1)["variance"] != pytest.approx(old, rel=1e-6)


@pytest.mark.parametrize("kind", ["frequency", "level"])
def test_ac25_common_jackknife_equals_explicit_deletions(kind):
    t, y, sd = _signal25(kind)
    fits = tj.gls_fits(t, y, sd, _FRAMES25, hop_s=0.001, window_s=WIN, kind=kind, degrees=(1, 2, 3, 4, 5))
    for k, m in ((1, 1), (2, 2), (1, 2)):
        got = tj.hausman_contrast(fits, m, k)
        ref = _reference_contrast(t, y, sd, _FRAMES25, kind, m, m + 2, k, hop=0.001)
        assert ref["jackknife"] is not None
        assert got["jackknife"] == pytest.approx(ref["jackknife"], rel=1e-6)


def _cubic_component(frames, c3, snr=30.0):
    frames = np.asarray(frames, dtype=float)
    t = frames * HOP
    n = len(t)
    level = 60 + 10 * (t - 0.03) + c3 * (t - 0.03) ** 3
    points = np.column_stack([np.zeros(n), frames, t, np.full(n, 1000.0), level,
                              np.cumsum(np.full(n, 2 * np.pi * 1000 * HOP)), np.full(n, snr), np.zeros(n)])
    return points, t


@pytest.mark.parametrize("frames", [[0, 4, 8, 12, 16, 20], [0, 2, 4, 8, 12, 16, 20, 24],
                                    [0, 1, 2, 3, 4, 8, 12, 16, 20]])
@pytest.mark.parametrize("c3", [1e5, 1e6, 1e7])
def test_ac25_exported_slope_of_a_cubic_is_the_analytic_derivative(frames, c3):
    """An exact cubic (no noise) inside one measured piece: the slope exported by :func:`component_dynamics`
    (``Ls`` / ``Lseg1_d1``, at ``Ls_t``) equals the analytic derivative 10 + 3 c3 (t - 0.03)^2 at that time, for
    every amplitude -- the degree-1 slope (biased on these grids) is never accepted as stable. The third grid is
    the control on which the code before L23 already chose the cubic."""
    points, t = _cubic_component(frames, c3)
    d = tj.component_dynamics(points, lobe_hz=LOBE, hop_s=HOP, window_s=WIN)
    when = t[0] + d["Ls_t"]
    truth = 10 + 3 * c3 * (when - 0.03) ** 2
    assert d["Ls_lim"] == 0.0 and d["Lnseg"] == 1.0
    assert d["Ls"] == pytest.approx(truth, rel=1e-6, abs=1e-6)
    assert d["Lseg1_d1"] == d["Ls"]


def test_ac25_jackknife_of_the_contrast_is_reported_not_a_floor():
    """On the exact cubic, the jackknife of the contrast grows with the amplitude of the motion tested (the
    deletion replicates of the inadequate lower degree follow its bias), the variance under the tested hypothesis
    does not: a floor by the jackknife would make the verdict independent of the amplitude."""
    frames = np.array([0, 1, 2, 3, 4, 8, 12, 16, 20], dtype=float)
    t = frames * HOP
    sd = np.full(len(t), 0.25)
    out = []
    for c3 in (1e5, 1e6):
        y = 60 + 10 * (t - 0.03) + c3 * (t - 0.03) ** 3
        fits = tj.gls_fits(t, y, sd, frames, hop_s=HOP, window_s=WIN, kind="level", degrees=(1, 2, 3))
        out.append(tj.hausman_contrast(fits, 1, 1))
        assert tj._stable_derivative(fits, 1, 1) is False
    small, large = out
    assert large["jackknife"] == pytest.approx(100 * small["jackknife"], rel=1e-6)
    assert large["variance"] == pytest.approx(small["variance"], rel=1e-9)
    assert large["jackknife"] > large["variance"]
    assert abs(large["diff"]) > 2 * math.sqrt(large["variance"])


def test_ac25_identity_control_on_the_working_covariance():
    """Control: one admissible covariance (level), no excess scatter (exact line: no inflation), too few points
    for a jackknife -- the variance of the contrast is the difference of the two variances, as before L23."""
    frames = np.array([0, 4, 8, 12, 24, 40], dtype=float)
    t = frames * HOP
    sd = np.array([0.1, 0.2, 0.1, 0.3, 0.1, 0.2])
    y = 60 + 25 * t
    fits = tj.gls_fits(t, y, sd, frames, hop_s=HOP, window_s=WIN, kind="level", degrees=(1, 2, 3))
    got = tj.hausman_contrast(fits, 1, 1)
    assert got["inflation"] == 1.0 and got["jackknife"] is None
    assert got["variance"] == pytest.approx(fits[3]["d1_se"] ** 2 - fits[1]["d1_se"] ** 2, rel=1e-6)


# ----------------------------------------------------------------------------------------------- AC-26
_FRAMES26 = np.array([0, 4, 8, 12, 16], dtype=float)        # one window apart: five independent observations


def _parabola(noise):
    t = _FRAMES26 * HOP
    sd = np.full(5, 0.1)
    y = 60 + 40 * t + 3000 * t ** 2 + (sd * np.random.default_rng(23).standard_normal(5) if noise else 0.0)
    return t, y, sd


@pytest.mark.parametrize("noise", [False, True])
def test_ac26_missing_cubic_does_not_suppress_the_slope(noise):
    t, y, sd = _parabola(noise)
    fits = tj.gls_fits(t, y, sd, _FRAMES26, hop_s=HOP, window_s=WIN, kind="level", degrees=(1, 2, 3, 4, 5))
    assert fits["n_eff"] == pytest.approx(5.0)
    assert not fits[1]["adequate"] and fits[2]["adequate"] and 3 not in fits       # rejected, accepted, missing
    d = tj.derivatives(t, y, sd, _FRAMES26, hop_s=HOP, window_s=WIN, window="blackman-harris", kind="level")
    truth = 40 + 2 * 3000 * d["centre"]                       # analytic derivative at the anchor of the fit
    assert d["d1_deg"] == 2.0 and d["d1_lim"] == 0.0
    assert d["d1"] == fits[2]["d1"] and d["d1_se"] == fits[2]["d1_se"]
    if noise:
        assert abs(d["d1"] - truth) <= 3 * d["d1_se"]
    else:
        assert d["d1"] == pytest.approx(truth, rel=1e-9)
    # the reason of the decision: adequacy of degree 2, after the undecidable comparison of degree 1 with 3
    assert d["d1_rule"] == tj.RULE_ADEQUATE and d["d1_open"] == 1.0


def test_ac26_slope_reaches_the_component_features():
    t, y, sd = _parabola(False)
    snr = 30.0
    points = np.column_stack([np.zeros(5), _FRAMES26, t, np.full(5, 1000.0), y,
                              np.cumsum(np.full(5, 2 * np.pi * 1000 * HOP)), np.full(5, snr), np.zeros(5)])
    d = tj.component_dynamics(points, lobe_hz=LOBE, hop_s=HOP, window_s=WIN)
    when = t[0] + d["Ls_t"]
    assert d["Ls"] == pytest.approx(40 + 6000 * when, rel=1e-9)
    assert d["Lseg1_d1"] == d["Ls"] and d["Lseg1_lim"] == 0.0 and d["Ls_lim"] == 0.0
    assert d["Lstab"] == 1.0 and d["Ls_ub"] == pytest.approx(abs(d["Ls"]) + 2 * d["Ls_se"])


def test_ac26_no_degree_left_keeps_the_information_limit():
    """Negative control: on five points a cubic with little noise rejects degrees 1 and 2, the cubic cannot be
    fitted: no slope, reason LIMIT_INFORMATION, both comparisons undecidable."""
    t = _FRAMES26 * HOP
    sd = np.full(5, 0.01)
    y = 60 + 40 * t + 2e6 * (t - 0.03) ** 3
    d = tj.derivatives(t, y, sd, _FRAMES26, hop_s=HOP, window_s=WIN, window="blackman-harris", kind="level")
    assert math.isnan(d["d1"]) and d["d1_lim"] == tj.LIMIT_INFORMATION
    assert math.isnan(d["d1_rule"]) and d["d1_open"] == 2.0


def test_ac26_controls_adequate_line_and_model_limit():
    t = _FRAMES26 * HOP
    sd = np.full(5, 0.1)
    d = tj.derivatives(t, 60 + 40 * t, sd, _FRAMES26, hop_s=HOP, window_s=WIN, window="blackman-harris",
                       kind="level")
    assert d["d1"] == pytest.approx(40.0) and d["d1_deg"] == 1.0
    assert d["d1_rule"] == tj.RULE_ADEQUATE and d["d1_open"] == 0.0
    # a vibrato no low polynomial follows, with every comparison decidable: LIMIT_MODEL, as before L23
    frames = np.arange(0, 400, dtype=float)
    tt = frames * 0.001
    d = tj.derivatives(tt, 440 + 20 * np.sin(2 * np.pi * 5 * tt), np.full(400, 0.05), frames, hop_s=0.001,
                       window_s=WIN, window="blackman-harris", kind="frequency")
    assert math.isnan(d["d1"]) and d["d1_lim"] == tj.LIMIT_MODEL and d["d1_open"] == 0.0


# ----------------------------------------------------------------------------------------------- AC-32
def _two_piece_component():
    first, second = np.arange(0, 80), np.arange(200, 240)
    frames = np.concatenate([first, second]).astype(float)
    t = frames * HOP
    snr = np.where(frames < 100, 50.0, 14.0)                  # a precise piece, then a short noisy one
    f, level = np.full(len(t), 1000.0), np.full(len(t), -20.0)
    points = np.column_stack([np.zeros(len(t)), frames, t, f, level, np.cumsum(2 * np.pi * f * HOP), snr,
                              np.zeros(len(t))])
    return tj.component_dynamics(points, lobe_hz=LOBE, hop_s=HOP, window_s=WIN)


def test_ac32_each_segment_keeps_its_bound_and_unit():
    d = _two_piece_component()
    assert d["pieces_count"] == 2.0
    for q, unit in (("f", "Hz/s"), ("L", "dB/s")):
        bounds = []
        for k in (1, 2):
            base = f"{q}seg{k}_"
            assert d[base + "stab"] == 0.0                     # both compatible with zero ...
            assert d[base + "ub"] == pytest.approx(abs(d[base + "d1"]) + 2 * d[base + "d1_se"], rel=1e-12)
            assert tj.shape_unit(f"{q}seg{k}_ub") == unit
            assert ev.feature_units(f"isolated:res16:crank1:{q}seg{k}_ub") == unit
            bounds.append(d[base + "ub"])
        assert bounds[1] > 10 * bounds[0]                      # ... up to different bounds
        assert d[f"{q}s_ub"] in bounds                         # the summary keeps the bound of its segment only


def test_ac32_bound_is_an_uncertainty_not_a_relation_input():
    from phonolab import grammar, uncertainty

    name = "isolated:res16:crank1:Lseg2_ub"
    assert uncertainty.status_of(name, {name}) == "IS_UNCERTAINTY"
    assert uncertainty.family(name) == "component:Lseg<k>_ub"
    assert grammar.SHAPE_INDEXED.match("Lseg2_ub")


def _tone_with_two_pieces():
    from phonolab.measurement import MeasureConfig

    t = np.arange(int(0.6 * SR)) / SR
    amp = np.where(t < 0.25, 0.3, np.where(t < 0.31, 0.0, 0.004))
    x = amp * np.sin(2 * np.pi * 1000 * t) + np.random.default_rng(0).normal(0, 1e-3, len(t))
    return ev.measure_events(x, SR, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.016,)))


def _bounds(features):
    out = {}
    for name, (state, value) in features.items():
        if re.search(r":crank\d+:[fL]seg\d+_(stab|ub)$", name):
            out[name] = (state, value)
    return out


def test_ac32_bounds_after_resume():
    from phonolab.stage_d import EventSet

    events = _tone_with_two_pieces()
    first = _bounds(ev.segment_features(events))
    # every exported state has its bound: |d1| + 2 SE of the same segment
    stable = {}
    for name, (_, ub) in first.items():
        if name.endswith("_ub"):
            assert first[name[:-3] + "_stab"][1] in (0.0, 1.0)
            if first[name[:-3] + "_stab"][1] == 0.0:
                stable[name[:-3]] = ub
    # one component, two pieces, both compatible with zero, up to bounds that differ by more than a factor 10
    levels = sorted(ub for base, ub in stable.items() if re.search(r":crank1:Lseg[12]$", base))
    assert len(levels) == 2 and levels[1] > 10 * levels[0]
    with tempfile.TemporaryDirectory() as tmp:
        cache = ev.EventCache(tmp)
        cache.put("k", events)
        back = cache.get("k")
        cache.close()
        again = _bounds(ev.segment_features(back))
        assert again == first                                  # same bounds and states after the reload
        names = sorted(name for name in again if name.endswith("_ub"))
        es = EventSet(names, np.zeros(len(names), dtype=int), np.arange(len(names)),
                      np.array([again[n][1] for n in names]), np.ones(len(names), dtype=int), [{"id": "u0"}])
        path = os.path.join(tmp, "events.npz")
        es.save(path)
        loaded = EventSet.load(path)
        for name in names:
            assert loaded.column(name)[0][0] == again[name][1]
            assert ev.feature_units(name) in ("Hz/s", "dB/s")


# ----------------------------------------------------------------------------------------------- revisions
def test_l23_revision_changes_the_derived_features_only():
    from phonolab import provenance
    from phonolab import stage_d

    # the revision differs from the ones before L23 (D9, D9-L22), whatever later lots set it to
    assert tj.TRAJECTORY_REVISION not in ("D9", "D9-L22")
    assert ev.FEATURES_REVISION.startswith(f"{ev.EVENTS_REVISION}+{tj.TRAJECTORY_REVISION}+")
    assert stage_d.FEATURES_REVISION == ev.FEATURES_REVISION
    # the stored events do not reach the changed trajectory code (their cache stays valid), the derived features do
    changed = {"gls_fits", "_jackknife", "_stable_derivative", "_polynomial_degree", "derivatives",
               "indexed_segment_features", "SHAPE_INDEXED"}
    stored = {name for module, name in provenance.reached(ev.EVENT_PRODUCERS, ("events", "trajectory"))
              if module == "trajectory"}
    derived = {name for module, name in provenance.reached(ev.FEATURE_PRODUCERS, ("events", "trajectory"))
               if module == "trajectory"}
    assert not (stored & changed)
    assert {"gls_fits", "_jackknife", "_stable_derivative", "_polynomial_degree", "derivatives",
            "indexed_segment_features"} <= derived
