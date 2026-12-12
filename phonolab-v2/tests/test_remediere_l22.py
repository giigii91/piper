"""L22: AC-06 (slope ratio on a common span), AC-20 (amplitude acceleration on irregular anchors), AC-22 (an
inflection sampled exactly at zero), AC-27 (exported derivative and its time on one anchor).

Synthetic stimuli only. Every expected value comes from an independent reference: the analytic derivatives of
the synthetic polynomials, the second divided difference of a quadratic (2a on any grid), the sign structure of
the imposed curvature. Tolerances are fixed before running: float64 rounding of a few operations (1e-9 relative
for GLS derivatives of exact polynomials, 1e-12 for divided differences)."""
import math
import os
import tempfile

import numpy as np
import pytest

from phonolab import events as ev
from phonolab import trajectory as tj

HOP, WIN, LOBE = 0.004, 0.016, 250.0


# ----------------------------------------------------------------------------------------------- helpers
def _traj(comp, frames, f_of_t, level_of_t=None, snr=40.0):
    frames = np.asarray(frames, dtype=float)
    t = frames * HOP
    f = f_of_t(t)
    level = np.full(len(t), 60.0) if level_of_t is None else level_of_t(t)
    phase = np.cumsum(2 * np.pi * f * HOP)
    return np.column_stack([np.full(len(t), comp), frames, t, f, level, phase, np.full(len(t), snr),
                            np.zeros(len(t))]).astype(float)


def _row(p):
    r = np.full(len(ev.COMPONENT_FIELDS), np.nan)
    r[ev.CF["first_s"]], r[ev.CF["last_s"]] = p[0, 2], p[-1, 2]
    r[ev.CF["frequency_hz"]] = float(np.median(p[:, 3]))
    return r


def _relations(pa, pb):
    da = tj.component_dynamics(pa, lobe_hz=LOBE, hop_s=HOP, window_s=WIN)
    db = tj.component_dynamics(pb, lobe_hz=LOBE, hop_s=HOP, window_s=WIN)
    out = ev.pair_relations(pa, pb, _row(pa), _row(pb), hop_s=HOP, window_s=WIN, lobe_hz=LOBE, da=da, db=db)
    return out, da, db


def _gls_centre(times, frames):
    pick = tj.stride_points(np.asarray(frames, dtype=float), max(1, int(round(tj.GLS_STRIDE * WIN / HOP))))
    return float(np.mean(np.asarray(times)[pick]))


# ----------------------------------------------------------------------------------------------- AC-06
def test_ac06_disjoint_components_have_no_slope_ratio():
    """Nonzero, demonstrated slopes on disjoint intervals: no common frame, so no simultaneous relation."""
    pa = _traj(0, np.arange(0, 75), lambda t: 1000 + 500 * t)
    pb = _traj(1, np.arange(150, 225), lambda t: 2500 - 1000 * t)
    out, da, db = _relations(pa, pb)
    assert abs(da["fs"]) > 2 * da["fs_se"] and abs(db["fs"]) > 2 * db["fs_se"]   # both slopes demonstrated
    assert math.isnan(out["rsr"]) and math.isnan(out["rsr_se"])
    assert math.isnan(out["lr"]) and out["ovl"] == 0.0


def test_ac06_partial_intersection_ratio_is_the_ratio_on_the_common_span():
    """A quadratic and a linear component sharing the second half of the first one: the ratio equals the
    analytic ratio of the derivatives at the common GLS centre, not the ratio of the whole-component slopes."""
    pa = _traj(0, np.arange(0, 150), lambda t: 1000 + 2000 * t ** 2)       # f' = 4000 t
    pb = _traj(1, np.arange(75, 150), lambda t: 3000 + 600 * t)            # f' = 600
    out, da, db = _relations(pa, pb)
    ia, _ = ev._common(pa, pb)
    centre = _gls_centre(pa[ia, 2], pa[ia, 1])
    reference = 600.0 / (4000.0 * centre)
    assert out["rsr"] == pytest.approx(reference, rel=1e-9)
    whole = db["fs"] / da["fs"]
    assert abs(whole - reference) > 0.1          # the old value was measurably different (0.503 vs 0.335)
    assert out["rsr_se"] > 0 and math.isfinite(out["rsr_se"])


def test_ac06_full_intersection_witness_keeps_its_value():
    """Control: on identical frames the common span is the whole component, the value is unchanged; the SE
    adds the cross-covariance bound (zero for components whose window correlation is zero)."""
    pa = _traj(0, np.arange(0, 150), lambda t: 1000 + 2000 * t ** 2)
    pb = _traj(1, np.arange(0, 150), lambda t: 3000 + 600 * t)
    out, da, db = _relations(pa, pb)
    assert out["rsr"] == pytest.approx(db["fs"] / da["fs"], rel=1e-12)
    independent = abs(out["rsr"]) * math.hypot(da["fs_se"] / da["fs"], db["fs_se"] / db["fs"])
    assert out["rsr_se"] >= independent * (1 - 1e-12)
    assert out["rho_f"] == pytest.approx(0.0, abs=1e-12)
    assert out["rsr_se"] == pytest.approx(independent, rel=1e-9)


def test_ac06_cross_covariance_bound_enters_the_standard_error():
    t = np.arange(0, 120) * HOP
    frames = np.arange(0, 120, dtype=float)
    sd = np.full(len(t), 0.5)
    fa, fb = 1000 + 300 * t, 1100 + 330 * t
    r0, e0 = tj.common_slope_ratio(t, fa, sd, fb, sd, frames, hop_s=HOP, window_s=WIN, rho=0.0)
    r1, e1 = tj.common_slope_ratio(t, fa, sd, fb, sd, frames, hop_s=HOP, window_s=WIN, rho=0.6)
    assert r0 == pytest.approx(1.1, rel=1e-9) and r1 == r0
    da = tj.derivatives(t, fa, sd, frames, hop_s=HOP, window_s=WIN, window="blackman-harris", kind="frequency", max_order=1)
    db = tj.derivatives(t, fb, sd, frames, hop_s=HOP, window_s=WIN, window="blackman-harris", kind="frequency", max_order=1)
    qa, qb = da["d1_se"] / da["d1"], db["d1_se"] / db["d1"]
    assert e0 == pytest.approx(abs(r0) * math.sqrt(qa ** 2 + qb ** 2), rel=1e-9)
    assert e1 == pytest.approx(abs(r0) * math.sqrt(qa ** 2 + qb ** 2 + 2 * 0.6 * abs(qa * qb)), rel=1e-9)
    # an undemonstrated slope (constant frequency) gives no ratio
    assert all(math.isnan(v) for v in tj.common_slope_ratio(t, np.full(len(t), 1000.0), sd, fb, sd, frames,
                                                              hop_s=HOP, window_s=WIN, rho=0.0))


def test_ac06_disjoint_glides_emit_no_ratio_in_the_d_features():
    """End to end (synthetic audio -> measure_events -> segment_features, the D feature table): two glides in
    disjoint thirds of the interval (no overlap) emit no ``rsr``; the overlap feature says 0."""
    rate = 16000
    t = np.arange(int(1.2 * rate)) / rate

    def glide(f0, slope, a, b):
        m = (t >= a) & (t < b)
        tt = t - a
        w = np.zeros_like(t)
        w[m] = 0.3 * np.sin(2 * np.pi * (f0 * tt + 0.5 * slope * tt ** 2))[m]
        return w

    x = glide(800, 100, 0.02, 0.50) + glide(2000, -150, 0.70, 1.18)
    feats = ev.segment_features(ev.measure_events(x, rate, 0, len(x), "isolated"))
    overlap = {k: v for k, v in feats.items() if k.endswith(":ovl")}
    assert overlap and all(v[1] == 0.0 for v in overlap.values())       # the pair is there, without overlap
    assert not [k for k in feats if k.endswith(":rsr") or k.endswith(":rsr_se")]


# ----------------------------------------------------------------------------------------------- AC-20
def _tensor(anchors, amplitude, rate):
    from phonolab.fourier import SpectralAxes, SpectralTensor, WindowSpec

    spec = WindowSpec(8, 1, "hann")
    coeff = (np.asarray(amplitude, dtype=float)[:, None, None] * np.exp(0.3j)).astype(np.complex128)
    axes = SpectralAxes(np.asarray(anchors, dtype=np.int64), np.asarray(anchors, dtype=np.int64),
                        np.fft.rfftfreq(spec.size, 1 / rate)[:1], rate, spec)
    return SpectralTensor(coeff, axes, int(anchors[-1]) + spec.size)


@pytest.mark.parametrize("anchors", [[0, 1000, 3000], [0, 1000, 3000, 4000, 8000], [0, 500, 600, 2600, 2700]])
def test_ac20_quadratic_acceleration_is_2a_on_irregular_anchors(anchors):
    rate = 1000
    anchors = np.asarray(anchors)
    t = anchors / rate
    a, b, c = 3.0, -2.0, 50.0
    T = _tensor(anchors, a * t ** 2 + b * t + c, rate)
    acc = T.property("amplitude_acceleration")[:, 0, 0]
    vel = T.property("amplitude_velocity")[:, 0, 0]
    assert np.isnan(acc[:2]).all() and np.isnan(vel[0])
    np.testing.assert_allclose(acc[2:], 2 * a, rtol=1e-12)
    # the velocity is the derivative at the midpoint of each anchor interval (exact for a quadratic)
    np.testing.assert_allclose(vel[1:], 2 * a * 0.5 * (t[1:] + t[:-1]) + b, rtol=1e-12)


def test_ac20_units_follow_the_physical_time_axis():
    """Same anchors in samples, double sample rate: times halve, the acceleration of A(n) quadruples."""
    anchors = np.array([0, 1000, 3000, 4000])
    n = anchors.astype(float)
    amplitude = 2e-6 * n ** 2 + 1.0
    acc1 = _tensor(anchors, amplitude, 1000).property("amplitude_acceleration")[2:, 0, 0]
    acc2 = _tensor(anchors, amplitude, 2000).property("amplitude_acceleration")[2:, 0, 0]
    np.testing.assert_allclose(acc1, 2 * 2e-6 * 1000 ** 2, rtol=1e-12)
    np.testing.assert_allclose(acc2, 4 * acc1, rtol=1e-12)


def test_ac20_uniform_witness_keeps_the_former_values():
    rate = 16000
    anchors = np.arange(0, 20) * 160
    t = anchors / rate
    amplitude = 0.3 + 5 * t - 40 * t ** 2 + 100 * t ** 3
    acc = _tensor(anchors, amplitude, rate).property("amplitude_acceleration")[:, 0, 0]
    dt = np.diff(t)
    vel = np.diff(amplitude) / dt
    former = np.diff(vel) / dt[1:]
    np.testing.assert_allclose(acc[2:], former, rtol=1e-12)


def test_ac20_engine_tensor_on_irregular_anchors():
    """End to end: a quadratic signal through SpectralEngine.at with irregular anchors; the DC coefficient is
    sum_n w[n] x(anchor + n), a quadratic in the anchor time with leading coefficient a * sum(w), so its
    acceleration is 2 a sum(w) on every grid (uniform anchors give the same)."""
    from phonolab.fourier import SpectralEngine, WindowSpec, window_values

    rate = 1000
    a, b, c = 3.0, -2.0, 50.0
    n = np.arange(20000)
    x = a * (n / rate) ** 2 + b * (n / rate) + c
    spec = WindowSpec(64, 1, "hann")
    engine = SpectralEngine(precision="float64")
    reference = 2 * a * float(np.sum(window_values(spec)))
    for anchors in (np.array([2000, 3000, 5000, 6000, 10000]), np.arange(2000, 7000, 1000)):
        acc = engine.at(x, rate, spec, anchors).property("amplitude_acceleration")[:, 0, 0]
        np.testing.assert_allclose(acc[2:], reference, rtol=1e-9)


# ----------------------------------------------------------------------------------------------- AC-22
def test_ac22_first_sign_change_skips_exact_zeros_only():
    from phonolab.tracking import first_sign_change

    t = np.arange(6, dtype=float)
    assert first_sign_change(t[:3], [1.0, 0.0, -1.0]) == pytest.approx(1.0)
    assert first_sign_change(t[:4], [2.0, 0.0, 0.0, -1.0]) == pytest.approx(2.0)   # 0 + 2 / 3 * 3
    assert first_sign_change(t[:3], [1.0, 0.0, 1.0]) is None
    assert first_sign_change(t[:3], [1.0, float("nan"), -1.0]) is None           # unmeasured: as before
    assert first_sign_change(t[:2], [0.0, 0.0]) is None
    # without zeros: exactly the former rule (first adjacent pair with a negative product)
    rng = np.random.default_rng(22)
    for _ in range(200):
        v = rng.normal(size=8)
        tt = np.cumsum(rng.uniform(0.5, 2.0, size=8))
        signs = np.sign(v)
        change = np.flatnonzero(signs[:-1] * signs[1:] < 0)
        former = None if not len(change) else float(
            tt[change[0]] + v[change[0]] / (v[change[0]] - v[change[0] + 1]) * (tt[change[0] + 1] - tt[change[0]]))
        assert first_sign_change(tt, v) == former


def _curve(kind, t1=0.20, t2=0.24):
    def c(time):
        time = np.asarray(time, dtype=float)
        if kind == "+0-":
            return np.where(time < t1, 1.0, np.where(time < t2, 0.0, -1.0))
        if kind == "+0+":
            return np.where(time < t1, 1.0, np.where(time < t2, 0.0, 1.0))
        return np.where(time < 0.5 * (t1 + t2), 1.0, -1.0)
    return c


def _tone():
    rate = 16000
    t = np.arange(int(0.5 * rate)) / rate
    return 0.3 * np.sin(2 * np.pi * 1000 * t), rate


@pytest.mark.parametrize("kind,count", [("+0-", 1), ("+0+", 0), ("+-", 1)])
def test_ac22_offline_descriptors(monkeypatch, kind, count):
    """The real fits of a measured tone with the curvature replaced by +1 / 0 / -1 (SE 0.01): the descriptors
    report one inflection on the support between the last + and the first - point, none for +, 0, +."""
    from phonolab import tracking as tr
    from phonolab.measurement import MeasureConfig, analyze

    curve = _curve(kind)
    original = tr.trajectory_fits
    seen = {}

    def patched(data, config, frames_per_window, *, causal=False):
        out = original(data, config, frames_per_window, causal=causal)
        f = out["frequency"]
        ok = np.isfinite(f["curvature"])
        f["curvature"] = np.where(ok, curve(data["time"]), np.nan)
        f["curvature_se"] = np.where(ok, 0.01, np.nan)
        seen["time"], seen["curv"] = np.asarray(data["time"]), f["curvature"]
        return out

    monkeypatch.setattr(tr, "trajectory_fits", patched)
    x, rate = _tone()
    desc = tr.describe(analyze(x, rate, MeasureConfig(resolutions_s=(0.016,))))
    tracks = [tk for tk in desc["resolutions"][0]["tracks"] if tk["clean_points"] > 20]
    assert len(tracks) == 1
    found = tracks[0]["frequency_inflections"]
    assert len(found) == count
    if count and kind == "+0-":
        time, curv = seen["time"], seen["curv"]
        last_plus = time[np.flatnonzero(curv > 0)[-1]]
        first_minus = time[np.flatnonzero(curv < 0)[0]]
        assert last_plus < found[0] < first_minus
        assert found[0] == pytest.approx(0.5 * (last_plus + first_minus), rel=1e-12)


@pytest.mark.parametrize("kind,count", [("+0-", 1), ("+0+", 0), ("+-", 1)])
def test_ac22_streaming_engine(monkeypatch, kind, count):
    from phonolab import causal as ca
    from phonolab.measurement import MeasureConfig

    curve = _curve(kind)
    original = ca.causal_fit_point

    def patched(times, values):
        out = original(times, values)
        if math.isfinite(out["curvature"]):
            out["curvature"] = float(curve(times[-1]))
            out["curvature_se"] = 0.001
        return out

    monkeypatch.setattr(ca, "causal_fit_point", patched)
    x, rate = _tone()
    stream = ca.StreamAnalyzer(rate, MeasureConfig(resolutions_s=(0.016,), alignment="causal"), history="full")
    for k in range(0, len(x), 1000):
        stream.push(x[k:k + 1000])
    stream.finish()
    tracks = [tk for tk in stream.describe()["resolutions"][0]["tracks"] if tk["clean_points"] > 20]
    assert len(tracks) == 1
    found = tracks[0]["frequency_inflections"]
    assert len(found) == count
    if count:
        assert 0.19 < found[0] < 0.25


# ----------------------------------------------------------------------------------------------- AC-27
_FRAMES = np.concatenate([np.arange(0, 40), [43, 47]]).astype(float)   # asymmetric, gaps inside one piece


def _dynamics(f=None, level=None, frames=_FRAMES):
    t = frames * HOP
    fv = f(t) if f is not None else np.full(len(t), 1000.0)
    lv = level(t) if level is not None else np.full(len(t), -20.0)
    p = np.column_stack([np.zeros(len(t)), frames, t, fv, lv, np.cumsum(2 * np.pi * fv * HOP),
                         np.full(len(t), 60.0), np.zeros(len(t))])
    return tj.component_dynamics(p, lobe_hz=LOBE, hop_s=HOP, window_s=WIN), t


@pytest.mark.parametrize("name,fun,d1,d2,q", [
    ("quadratic f", lambda u: 1000 + 2000 * u ** 2, lambda u: 4000 * u, lambda u: 4000 + 0 * u, "f"),
    ("cubic f", lambda u: 1000 + 30000 * u ** 3, lambda u: 90000 * u ** 2, lambda u: 180000 * u, "f"),
    ("quadratic L", lambda u: -20 + 300 * u ** 2, lambda u: 600 * u, lambda u: 600 + 0 * u, "L"),
])
def test_ac27_exported_derivative_and_time_share_one_anchor(name, fun, d1, d2, q):
    d, t = _dynamics(f=fun if q == "f" else None, level=fun if q == "L" else None)
    when = d[f"{q}s_t"] + t[0]
    assert when == pytest.approx(_gls_centre(t, _FRAMES), rel=1e-12)
    assert abs(when - 0.5 * (t[0] + t[-1])) > 0.01              # the grid is asymmetric: the two centres differ
    assert d[f"{q}s"] == pytest.approx(d1(when), rel=1e-9)
    assert d[f"{q}c"] == pytest.approx(d2(when), rel=1e-9)


def test_ac27_value_and_time_after_serialization():
    from phonolab.stage_d import EventSet

    d, t = _dynamics(f=lambda u: 1000 + 2000 * u ** 2)
    names = ["isolated:res16:rank1:fs", "isolated:res16:rank1:fs_t"]
    es = EventSet(names, np.array([0, 0]), np.array([0, 1]), np.array([d["fs"], d["fs_t"]]), np.array([1, 1]),
                  [{"id": "u0"}])
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "events.npz")
        es.save(path)
        back = EventSet.load(path)
    slope, when = back.column(names[0])[0][0], back.column(names[1])[0][0]
    assert slope == pytest.approx(4000 * (t[0] + when), rel=1e-9)


def test_ac27_uniform_symmetric_grid_keeps_the_midpoint():
    frames = np.arange(0, 42, dtype=float)
    d, t = _dynamics(f=lambda u: 1000 + 2000 * u ** 2, frames=frames)
    assert d["fs_t"] == pytest.approx(0.5 * (t[-1] - t[0]), rel=1e-12)
    assert d["fs"] == pytest.approx(4000 * (t[0] + d["fs_t"]), rel=1e-9)


# ----------------------------------------------------------------------------------------------- revisions
def test_l22_revisions_change_every_cache_key(monkeypatch):
    from phonolab import measurement

    from phonolab import stage_d

    # the revisions differ from the ones before L22 (C10, D9-L20, D9), whatever later lots set them to: nothing
    # produced before L22 is reused (a later bump must not break this test, see the L21 adaptation)
    assert measurement.MEASUREMENT_REVISION != "C10"
    assert ev.EVENTS_REVISION != "D9-L20" and tj.TRAJECTORY_REVISION != "D9"
    assert ev.FEATURES_REVISION.startswith(f"{ev.EVENTS_REVISION}+{tj.TRAJECTORY_REVISION}+")
    # the D provenance check compares the same values
    assert (stage_d.MEASUREMENT_REVISION, stage_d.EVENTS_REVISION, stage_d.FEATURES_REVISION) == (
        measurement.MEASUREMENT_REVISION, ev.EVENTS_REVISION, ev.FEATURES_REVISION)
    config = measurement.MeasureConfig()
    identity = {"pcm_sha256": "4" * 64, "sample_rate": 16000, "length": 8000, "channels": 1, "channel_used": 0}
    new_keys = (config.key(), ev.events_key(config, identity, "internal", 100, 2000))
    monkeypatch.setattr(measurement, "MEASUREMENT_REVISION", "C10")
    monkeypatch.setattr(ev, "MEASUREMENT_REVISION", "C10")
    old_keys = (config.key(), ev.events_key(config, identity, "internal", 100, 2000))
    assert old_keys[0] != new_keys[0] and old_keys[1] != new_keys[1]
