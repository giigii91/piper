"""L21 — AC-02, AC-23, AC-34 (numai stimuli sintetici).

* **AC-02:** puterea și avansul de fază ale coeficienților unui motor float32 (complex64) se formează după promovarea
  exactă la complex128. Același ton la câștigurile 1e-26 (pătratul în float32 face underflow la 0) și 1e18 (pătratul
  și produsul ``X · conj(Xp)`` fac overflow), comparat cu o referință independentă: FFT-ul float64 al acelorași cadre.
  Diferența admisă este borna de precizie declarată de cod (``precision_floor``), nu o toleranță aleasă după rulare.
  Controale: câștigul 0,3 (aceleași măști și frecvențe în limita rotunjirii float32) și precizia float64 (valori
  identice bit cu bit cu formula veche).
* **AC-23:** motorul primit din afară de ``StreamAnalyzer`` trebuie să aibă precizia configurației: nepotrivirea
  (float32 cu float64, float64 cu float32, un motor fără ``dtype``) este semnalată la construcție, înainte de primul
  cadru, ca offline. Motorul compatibil furnizat din afară dă exact rezultatul motorului implicit; stimulul conține un
  ton slab (3e-10 lângă 0,3) sensibil la precizie.
* **AC-34:** verdictul χ² cu SE de 1e-200 și la capetele float64, comparat cu o referință exactă (``Fraction``,
  statistica comparată cu cuantilele în domeniul logaritmic). (1, 2) nu este CONSISTENT; valorile egale dau o
  statistică exactă 0 (OVERESTIMATED, ca la orice SE); un NaN intermediar nu dă CONSISTENT. Controlul: valori
  compatibile cu SE de 1e-200 sunt CONSISTENT (refuzul tuturor SE mici nu trece testul), iar verdictul nu depinde de
  scara comună a valorilor și a SE.

Numele noi (``require_engine_precision``, ``_log_residuals``, ``_chi_square_verdict``, ``_rms``) se importă în
interiorul testelor: pe codul vechi fiecare test eșuează la propria aserțiune.
"""
from __future__ import annotations

import math
from fractions import Fraction

import numpy as np
import pytest
from scipy.stats import chi2

from phonolab import events as events_module
from phonolab import measurement as measurement_module
from phonolab import uncertainty
from phonolab.causal import StreamAnalyzer
from phonolab.fourier import SpectralEngine, WindowSpec, window_values
from phonolab.measurement import POWER_TINY, MeasureConfig, Resolution, analyze, analyze_interior

RATE = 16000


# ============================================================================================ AC-02

N, F = 512, 1000.0
SPEC = WindowSpec(N, N // 4, "hann")
F32 = MeasureConfig(precision="float32", resolutions_s=(0.032,))


def _tone(gain, length=4000):
    n = np.arange(length)
    return gain * np.cos(2 * np.pi * F * n / RATE + 0.4)


def _reference(x, resolution, frames):
    """Independent float64 FFT of the same frames (window and lag sample from the engine definition)."""
    w = window_values(SPEC, np.float64)
    starts = np.asarray(resolution.starts)[frames]
    X = np.fft.rfft(np.stack([x[s:s + N] for s in starts]) * w, axis=1)
    Xp = np.fft.rfft(np.stack([x[s - 1:s - 1 + N] for s in starts]) * w, axis=1)
    return X, Xp


@pytest.mark.parametrize("gain", [1e-26, 1e18])
def test_ac02_power_and_phase_advance_match_the_float64_reference_at_extreme_gains(gain):
    x = _tone(gain)
    assert np.all(np.isfinite(x.astype(np.float32))) and np.all(np.abs(x.astype(np.float32)) < 3e38)
    r = Resolution(x, RATE, SPEC, F32, SpectralEngine("cpu", precision="float32"))
    assert r.X.dtype == np.complex64
    frames = np.arange(4, len(r.anchors) - 4)
    k = int(round(F * N / RATE))
    ref, refp = _reference(x, r, frames)
    power = r.power[frames]
    assert np.all(np.isfinite(power)) and np.all(power[:, k] > 0)
    # declared bound of the float32 transform (per frame, amplitude units)
    bound = np.sqrt(r.precision_floor[frames])
    assert np.all(np.abs(np.sqrt(power[:, k]) - np.abs(ref[:, k])) <= bound)
    assert np.all(r._valid[frames, k])
    assert np.array_equal(r._valid, r.power > POWER_TINY)
    # one-sample phase advance: angle error at most the sum of the two coefficient errors over |X|
    lag = r.frequency_lag[frames, k]
    lag_ref = np.mod(np.angle(ref[:, k] * np.conj(refp[:, k])), 2 * np.pi) * RATE / (2 * np.pi)
    angle_bound = 2 * bound / np.abs(ref[:, k]) * RATE / (2 * np.pi)
    assert np.all(np.isfinite(lag)) and np.all(np.abs(lag - lag_ref) <= angle_bound)
    # reassigned frequency and time shift are finite where the point is valid
    assert np.all(np.isfinite(r.frequency[frames, k])) and np.all(np.isfinite(r.time_shift[frames, k]))
    assert abs(float(np.median(r.frequency[frames, k])) - F) < RATE / N / 2


def test_ac02_ordinary_gain_keeps_masks_and_frequencies():
    """Control: at gain 0.3 the promoted values differ from the float32 squares only by float32 rounding."""
    x = _tone(0.3)
    r = Resolution(x, RATE, SPEC, F32, SpectralEngine("cpu", precision="float32"))
    with np.errstate(all="ignore"):
        legacy_power = (r.X.real ** 2 + r.X.imag ** 2).astype(np.float64)
        legacy_lag = np.angle(r.X * np.conj(r.Xp))
    big = legacy_power > 1e-6 * legacy_power.max()
    assert np.all(np.abs(r.power[big] / legacy_power[big] - 1) <= 4 * 2.0 ** -24)
    assert np.array_equal(r._valid, legacy_power > POWER_TINY)
    k = int(round(F * N / RATE))
    lag = np.mod(legacy_lag[:, k], 2 * np.pi) * RATE / (2 * np.pi)
    assert np.allclose(r.frequency_lag[:, k], lag, rtol=0, atol=1e-3)


def test_ac02_float64_precision_is_bit_identical_to_the_previous_formula():
    config = MeasureConfig(precision="float64", resolutions_s=(0.032,))
    x = _tone(0.3) + _tone(1e-9)
    r = Resolution(x, RATE, SPEC, config, SpectralEngine("cpu", precision="float64"))
    assert r.X.dtype == np.complex128
    assert np.array_equal(r.power, r.X.real ** 2 + r.X.imag ** 2)
    angle = np.angle(r.X * np.conj(r.Xp))
    values = np.mod(angle, 2 * np.pi) * RATE / (2 * np.pi)
    values = np.where(values > RATE / 2, values - RATE, values)
    assert np.array_equal(r.frequency_lag, np.where(r._valid, values, np.nan), equal_nan=True)


def test_ac02_measurement_revision_changes_every_cache_key(monkeypatch):
    """C10: the float32 measurements change by their rounding; measurement keys, event keys and the D revision check
    change with the revision, so nothing measured under C9 is reused.

    Adapted in L22: the revision was pinned to "C10", which a later legitimate bump (C11, L22) breaks without
    touching the property checked. The criterion is kept: the current revision is not C9, the measurement and
    event keys differ from those under C9, and stage D checks the same revision."""
    assert measurement_module.MEASUREMENT_REVISION != "C9"
    config = MeasureConfig()
    identity = {"pcm_sha256": "2" * 64, "sample_rate": RATE, "length": 8000, "channels": 1, "channel_used": 0}
    current = (config.key(), events_module.events_key(config, identity, "internal", 100, 2000))
    with monkeypatch.context() as legacy:
        legacy.setattr(measurement_module, "MEASUREMENT_REVISION", "C9")
        legacy.setattr(events_module, "MEASUREMENT_REVISION", "C9")
        old = (config.key(), events_module.events_key(config, identity, "internal", 100, 2000))
    assert old[0] != current[0] and old[1] != current[1]
    from phonolab import stage_d
    assert stage_d.MEASUREMENT_REVISION == measurement_module.MEASUREMENT_REVISION


# ============================================================================================ AC-23

def _stimulus(length=8000):
    """Precision-sensitive: a loud tone and a weak one 1e-9 below it."""
    n = np.arange(length)
    return 0.3 * np.cos(2 * np.pi * 1000 * n / RATE + 0.2) + 3e-10 * np.cos(2 * np.pi * 3000 * n / RATE + 1.1)


def _stream(config, engine):
    x = _stimulus()
    stream = StreamAnalyzer(RATE, config, engine)
    for start in range(0, len(x), 1000):
        stream.push(x[start:start + 1000])
    stream.finish()
    X = [np.concatenate([row[2].X for row in stream.frame_rows[index]]) for index in range(len(stream.specs))]
    peaks = [stream.all_peaks(index) for index in range(len(stream.specs))]
    return X, peaks


def _same_peaks(a, b):
    return all(np.array_equal(getattr(a, f), getattr(b, f), equal_nan=np.asarray(getattr(a, f)).dtype.kind == "f")
               for f in a.FIELDS)


@pytest.mark.parametrize("config_precision,engine_precision", [("float64", "float32"), ("float32", "float64")])
def test_ac23_incompatible_engine_is_refused_before_the_first_frame(config_precision, engine_precision):
    config = MeasureConfig(alignment="causal", resolutions_s=(0.016, 0.032), precision=config_precision)
    engine = SpectralEngine("cpu", precision=engine_precision)
    before = dict(engine.stats)
    with pytest.raises(ValueError, match="Engine precision differs from the measurement precision"):
        StreamAnalyzer(RATE, config, engine)
    assert dict(engine.stats) == before                       # no frame was transformed
    with pytest.raises(ValueError, match="Engine precision differs"):
        analyze(_stimulus(), RATE, config, engine=engine)
    with pytest.raises(ValueError, match="Engine precision differs"):
        analyze_interior(_stimulus(), RATE, config, engine=engine)
    with pytest.raises(ValueError, match="Engine precision differs"):
        Resolution(_stimulus(), RATE, config.specs(RATE)[0], config, engine)


def test_ac23_engine_without_declared_precision_is_refused():
    class Anonymous:
        pass

    config = MeasureConfig(alignment="causal", resolutions_s=(0.016,))
    with pytest.raises(ValueError, match="Engine precision differs"):
        StreamAnalyzer(RATE, config, Anonymous())


@pytest.mark.parametrize("precision", ["float64", "float32"])
def test_ac23_compatible_external_engine_gives_the_reference_result(precision):
    config = MeasureConfig(alignment="causal", resolutions_s=(0.016, 0.032), precision=precision)
    X_default, peaks_default = _stream(config, None)
    X_external, peaks_external = _stream(config, SpectralEngine("cpu", precision=precision))
    for a, b in zip(X_default, X_external):
        assert a.dtype == np.dtype("complex64" if precision == "float32" else "complex128")
        assert np.array_equal(a, b)
    assert all(_same_peaks(a, b) for a, b in zip(peaks_default, peaks_external))


def test_ac23_the_stimulus_is_sensitive_to_the_precision():
    """The weak tone (3e-10) is resolved with float64 and lost in the float32 rounding: a float32 engine accepted
    under a float64 configuration would have changed the result while declaring the float64 bound."""
    x64, p64 = _stream(MeasureConfig(alignment="causal", resolutions_s=(0.016, 0.032)), None)
    x32, p32 = _stream(MeasureConfig(alignment="causal", resolutions_s=(0.016, 0.032), precision="float32"), None)
    near64 = np.sum(np.abs(p64[1].frequency - 3000) < 20)
    near32 = np.sum(np.abs(p32[1].frequency - 3000) < 20)
    assert near64 > 0 and near32 == 0


# ============================================================================================ AC-34

def _reference_verdict(values, se):
    """Exact statistic in rationals (no rounding), compared with the chi-square quantiles in log space."""
    v = [Fraction(float(x)) for x in values]
    s = [Fraction(float(q)) for q in se]
    w = [1 / (q * q) for q in s]
    centre = sum(wi * vi for wi, vi in zip(w, v)) / sum(w)
    stat = sum(((vi - centre) / si) ** 2 for vi, si in zip(v, s))
    df = len(v) - 1
    if stat == 0:
        return "OVERESTIMATED"
    log_stat = math.log(stat.numerator) - math.log(stat.denominator)
    if log_stat > math.log(chi2.ppf(1 - uncertainty.ALPHA, df)):
        return "UNDERESTIMATED"
    if log_stat < math.log(chi2.ppf(uncertainty.ALPHA, df)):
        return "OVERESTIMATED"
    return "CONSISTENT"


CASES = {
    "incompatible (1, 2), SE 1e-200": ([1.0, 2.0], [1e-200, 1e-200]),
    "identical (1, 1), SE 1e-200": ([1.0, 1.0], [1e-200, 1e-200]),
    "repeated (1, 2, 2, 1), SE 1e-200": ([1.0, 2.0, 2.0, 1.0], [1e-200] * 4),
    "compatible (0, 1e-200), SE 1e-200": ([0.0, 1e-200], [1e-200, 1e-200]),
    "compatible (3, 4.5, 2) e-200, SE 1e-200": ([3e-200, 4.5e-200, 2e-200], [1e-200] * 3),
    "heteroscedastic (1, 1 + 1e-15), SE (1e-200, 1e-14)": ([1.0, 1.0 + 1e-15], [1e-200, 1e-14]),
    "ends (1e308, -1e308), SE 1e300": ([1e308, -1e308], [1e300, 1e300]),
    "ends (1.7e308, 1.7e308), SE 1e307": ([1.7e308, 1.7e308], [1e307, 1e307]),
    "ends (1.7e308, 1.6e308), SE 1e307": ([1.7e308, 1.6e308], [1e307, 1e307]),
    "control (1, 2), SE 1": ([1.0, 2.0], [1.0, 1.0]),
    "control (1, 1.1, 0.9), SE 0.1": ([1.0, 1.1, 0.9], [0.1, 0.1, 0.1]),
}


@pytest.mark.parametrize("name", list(CASES))
def test_ac34_verdict_matches_the_exact_reference(name):
    values, se = CASES[name]
    with np.errstate(all="raise"):        # no intermediate overflow, underflow to 0 or invalid operation
        got = uncertainty._verdict_each(np.array(values), np.array(se))
    assert got == _reference_verdict(values, se)


def test_ac34_incompatible_values_with_tiny_errors_are_never_consistent():
    assert uncertainty._verdict_each(np.array([1.0, 2.0]), np.full(2, 1e-200)) == "UNDERESTIMATED"
    assert uncertainty._verdict(2, 0.7071067811865476, 1e-200) == "UNDERESTIMATED"


def test_ac34_small_errors_are_not_refused_wholesale():
    """Control: tiny SEs with values that agree within them give CONSISTENT, not a refusal (None)."""
    assert uncertainty._verdict_each(np.array([3e-200, 4.5e-200, 2e-200]), np.full(3, 1e-200)) == "CONSISTENT"
    assert uncertainty._verdict(12, 1e-200, 1e-200) == "CONSISTENT"


@pytest.mark.parametrize("scale", [1e-200, 1e-300, 1e290])
def test_ac34_verdict_does_not_depend_on_a_common_scale(scale):
    rng = np.random.default_rng(21)
    for sd, se in ((1.0, 1.0), (3.0, 1.0), (0.1, 1.0)):
        v = rng.normal(0, 1, 12)
        v = (v - v.mean()) / v.std(ddof=1) * sd
        expected = uncertainty._verdict_each(v, np.full(12, se))
        assert expected == uncertainty._verdict(12, sd, se)
        with np.errstate(all="raise"):
            assert uncertainty._verdict_each(v * scale, np.full(12, se * scale)) == expected
        assert uncertainty._verdict(12, sd * scale, se * scale) == expected
    values = np.array([8.1, 2.9, -6.3, -1418.0, -5.7, -14.4, -6.7, 8.1])
    errors = np.array([11.7, 11.0, 11.3, 745.0, 11.1, 17.4, 10.8, 11.4])
    assert uncertainty._verdict_each(values * scale, errors * scale) == "CONSISTENT"


def test_ac34_a_nan_intermediate_cannot_give_consistent(monkeypatch):
    from phonolab.uncertainty import _chi_square_verdict

    assert _chi_square_verdict(math.nan, 3) is None
    assert uncertainty._verdict(5, math.nan, 1.0) is None
    assert uncertainty._verdict(5, 1.0, math.nan) is None
    assert uncertainty._verdict(1, 1.0, 1.0) is None          # no degrees of freedom: chi2.ppf(., 0) is NaN
    monkeypatch.setattr(uncertainty, "_log_residuals", lambda *args: math.nan)
    assert uncertainty._verdict_each(np.array([1.0, 2.0, 3.0]), np.ones(3)) is None
    assert uncertainty._verdict_each(np.array([1.0, 1.0, 2.0]), np.array([0.0, 1.0, 1.0])) is None


def test_ac34_exact_claims_and_existing_contract_are_kept():
    assert uncertainty._verdict(12, 1.0, 1.0) == "CONSISTENT"
    assert uncertainty._verdict(12, 3.0, 1.0) == "UNDERESTIMATED"
    assert uncertainty._verdict(12, 0.1, 1.0) == "OVERESTIMATED"
    assert uncertainty._verdict(12, 0.0, 0.0) == "CONSISTENT" and uncertainty._verdict(12, 0.1, 0.0) == "UNDERESTIMATED"
    assert uncertainty._verdict_each(np.array([1.0, 2.0]), np.zeros(2)) == "UNDERESTIMATED"
    assert uncertainty._verdict_each(np.array([1.0, np.nan]), np.ones(2)) is None
    # an exact claim fixes the centre; a tiny SE around it is compared without underflow
    assert uncertainty._verdict_each(np.array([1.0, 1.0 + 2.0 ** -52]), np.array([0.0, 1e-200])) == "UNDERESTIMATED"
    assert uncertainty._verdict_each(np.array([0.0, 1e-200]), np.array([0.0, 1e-200])) == "CONSISTENT"


def test_ac34_reported_rms_error_does_not_underflow():
    from phonolab.uncertainty import _rms

    assert _rms(np.full(4, 1e-200)) == pytest.approx(1e-200, rel=1e-15)
    assert _rms(np.array([3.0, 4.0])) == pytest.approx(math.sqrt(12.5), rel=1e-15)
    assert _rms(np.array([1e300, 1e300])) == pytest.approx(1e300, rel=1e-15)
