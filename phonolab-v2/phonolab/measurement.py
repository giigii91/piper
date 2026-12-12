"""Stage C: synchronized multi-resolution complex STFT and per-coefficient measurements.

For each record and each resolution the original complex STFT ``X_h`` (computed by
:class:`phonolab.fourier.SpectralEngine`, so the same cache, precision and CPU/CUDA backends are used)
is kept unchanged and can be inverted (:meth:`Resolution.istft`). Three companion transforms of the
same frames are computed with the same backend:

* ``X_dh`` with the analytic time derivative of the window,
* ``X_th`` with the window multiplied by the local time ``tau`` (seconds from the frame centre),
* ``X_p`` of the frames shifted one sample into the past (so the measurement stays causal).

From them, without discarding anything, every time-frequency coefficient gets:

* the reassigned (instantaneous) frequency ``f - Im(X_dh / X_h) / 2 pi`` (exact for a stationary
  complex exponential, Auger and Flandrin 1995);
* an independent estimate from the one-sample phase advance ``arg(X_h conj(X_p)) sr / 2 pi``
  (exact for a complex exponential, unambiguous up to Nyquist);
* the reassigned time ``t + Re(X_th / X_h)`` (the energy centroid in time: an impulse at ``t0`` gives
  ``t0`` in every bin);
* the window-corrected amplitude ``2 |X_h| / |W(f_k - f, c)|`` and the phase at the frame centre, where
  ``W(nu, c)`` is the window response to a component whose frequency changes at the measured chirp rate
  ``c`` (``c = 0``, the ordinary window transform, unless the chirp model predicts the neighbour
  coefficients better than the stationary model);
* a signal-to-floor ratio against a frame-local noise floor (a quantile of the frame's power, never
  below the noise the sample format itself adds; causal: it never uses later frames);
* format-adaptive floors (C6, replacing the universal -100 dBFS floor): from the samples of each frame's
  own dependency ``[start - 1, start + size)`` the format is *measured* (exact 2-adic valuation of every
  sample: a frame whose samples are integer multiples of ``Delta = 2^v`` spanning at most 32 bits is
  fixed point -- PCM 8/16/24/32 at any gain that is a power of two --; otherwise floating point, float32
  when every sample is float32-representable, else float64). The quantization (or rounding) error then
  has a demonstrated bound ``|E_k| <= (Delta / 2) sum |w|`` (``u |x|_max sum |w|`` for floats, ``u`` the unit
  roundoff). AC-01 (L19): the bound uses the L1 norm of the effective window (``|E_k| <= sum |w[n]| |e[n]|``
  at every bin, attained at DC by ``e[n] = (Delta / 2) sign(w[n])`` and at Nyquist by
  ``(Delta / 2) sign(w[n] (-1)^n)``), not the signed sum ``sum w``: the two are equal for windows with
  non-negative weights (Hann, Blackman, Blackman-Harris...) and differ by 16.6 % for the flat-top window,
  whose negative weights the predictions keep. PAS 9: this bound is kept whatever noise the frame holds --
  the Widrow condition (noise variance ``>= Delta^2 + Delta^2 / 12``) is only *observed* (:attr:`Resolution.dither_condition_observed`),
  it does not prove that the noise was an independent dither added before quantization (noise added after
  it, correlated or signal-dependent noise satisfy it as well), so it never removes the deterministic
  bound (:data:`DITHER_STATUS`). What is measured is the grid of the *decoded* samples of each frame
  (:data:`FORMAT_INTERPRETATION`): one grid is compatible with several original formats (a 16-bit grid is
  also a 24-bit file with zero low bits, or a file scaled by a power of two; a float32 frame may hold a
  converted integer file), so it is never reported as the confirmed original format. The FFT rounding of the
  engine precision adds ``u_e (log2 N + 1) sqrt(N sum w^2) |x|_max``. A coefficient whose power is not
  above ``artifact_floor = (format bound + precision bound)^2`` may be entirely an artifact of the format
  or of the computation (:attr:`Resolution.artifact_floor`); the same per-frame values are computed
  offline and in streaming (they depend on the frame's samples only);
* reliability flags (bit mask) that say why a value is not a measurement:

  ``BELOW_FLOOR``      amplitude too close to zero (under the noise floor by ``snr_db`` or not above the
                       artifact floor of the format and of the computation);
  ``OUTSIDE_LOBE``     the reassigned frequency leaves the main lobe of the bin (leakage of another bin);
  ``IF_INCONSISTENT``  the two frequency estimates disagree (several components or noise in the lobe);
  ``NONSTATIONARY``    the energy centroid is far from the frame centre (onset, offset or transient);
  ``INTERFERENCE``     the reassigned points ``(t, f)`` of the central bins of a peak's lobe are not
                       collinear *beyond their measurement uncertainty*: a single component with
                       log-linear amplitude and linear frequency modulation puts every reassigned point
                       exactly on its instantaneous-frequency line, for any window; the covariance of
                       the six coordinates is propagated exactly (first order) from the frame's noise
                       variance, the format and precision bounds and the leakage of the other components,
                       and the Mahalanobis distance ``D^2`` to the set of collinear configurations is
                       tested against ``chi^2_1(1 - interference_alpha)`` (C6, replacing the fixed
                       tolerance 0.002: a false alarm rate ``alpha`` per peak at every SNR, so weak
                       components are no longer cut into fragments by their own noise); also a component
                       closer than half a main lobe to 0 Hz or Nyquist, which overlaps its own mirror image;
  ``TRUNCATED``        the window extends before the start (or after the end) of the recording, where
                       zeros were supplied: the frame measures a truncated signal;
  The two multiresolution flags below (:data:`CROSS_FLAGS`) are kept apart from the local flags, in a track
  point's ``cross_flags`` (C7): a point with local ``flags == 0`` stays a valid local measurement.

  ``UNRESOLVED``       (tracks, across resolutions) both this resolution and a longer window show two
                       components inside this point's main lobe and window, and the point's sinusoid does
                       not describe the lobe: the point is a mixture (:mod:`phonolab.crossres`);
  ``AMBIGUOUS``        (tracks, across resolutions) a longer window shows content this point does not
                       describe, but the data do not decide what it is: another measured component may
                       account for it, only unreliable longer peaks show it, two components shown before
                       are inferred to cross, or the same samples are several lines at the longer scale and
                       one modulated component at this scale (both interpretations kept): the point is not
                       confirmed as one individual component.

Every flagged coefficient and peak also carries ``causes`` (bit mask, :data:`CAUSE_NAMES`) that separates
*physical limits demonstrated* by the measurement (:data:`PHYSICAL_CAUSES`: below the noise of the
recording, below the quantization bound of a *certified* original format, overlap with the mirror image,
non-collinearity demonstrated at level ``alpha``) from *limits of the estimator* (:data:`ESTIMATOR_CAUSES`:
rounding of the computation, an untestable point, an estimator assumption not verified -- OUTSIDE_LOBE,
IF_INCONSISTENT, NONSTATIONARY --, missing samples -- TRUNCATED) and from *limits of interpretation*
(:data:`INTERPRETATION_CAUSES`, AC-03, L19: below the bound of the grid observed in the decoded samples while
the original quantization is not certified -- the grid justifies the prudent threshold, it does not show
which quantization the signal had when it was recorded; :class:`QuantizationCertificate`). A peak rejected
for an estimator or interpretation limit is not evidence that the component is absent or mixed.

A peak is placed at its reassigned time and frequency; the direction of the reassigned points gives
a local chirp rate (Hz/s) when the window is long enough for the points to spread in time.

A coefficient with flags is never turned into a trajectory point; nothing is interpolated where the
measurement is not possible.

All resolutions share one time grid: the anchors (frame centres, or frame ends for the causal
alignment) of every resolution include the multiples of the base hop, so the matrices are synchronized
(:meth:`Analysis.aligned`).
"""

from __future__ import annotations

import hashlib
import json
import math
from numbers import Integral, Real
from dataclasses import asdict, dataclass, field
from functools import cached_property, lru_cache

import numpy as np

from .fourier import SpectralEngine, WindowSpec, gather_frames, window_values

#: Periodic generalized-cosine windows: ``w[n] = sum_k (-1)^k a_k cos(2 pi k n / N)``.
COSINE_WINDOWS = {
    "hann": (0.5, 0.5),
    "hamming": (0.54, 0.46),
    "blackman": (0.42, 0.5, 0.08),
    "blackman-harris": (0.35875, 0.48829, 0.14128, 0.01168),
    "nuttall": (0.3635819, 0.4891775, 0.1365995, 0.0106411),
    "flat-top": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368),
}
#: Half width of the main lobe, in bins (first zero of the window transform).
LOBE_HALF_WIDTH = {"hann": 2.0, "hamming": 2.0, "blackman": 3.0, "blackman-harris": 4.0, "nuttall": 4.0,
                   "flat-top": 5.0}

#: Reliability thresholds of the flags. They are *not* research parameters: a configuration may only make
#: them stricter than the audited defaults (+1: only larger values, -1: only smaller values), so that no
#: search relaxes a flag to obtain more points.
#: ``interference_alpha`` is the false-alarm rate of the INTERFERENCE test: a larger alpha flags more peaks.
RELIABILITY_THRESHOLDS = {"snr_db": +1, "if_tolerance_bins": -1, "nonstationary_fraction": -1,
                          "interference_alpha": +1, "min_chirp_spread": +1}
#: AC-04 (L12): the domain of every numeric field, checked before the stricter-only rule (a comparison with NaN is
#: false, so NaN passed that rule and switched a flag off). ``(low, low_open, high, high_open, integer)``; ``None``
#: is unbounded on that side, but every value must be finite (an infinite threshold is not a threshold). The
#: bounds follow from how each field is used: a tolerance, fraction, count or width below 0 has no meaning (0 is
#: the strictest admissible value), probabilities and quantiles lie in (0, 1) / [0, 1], a gate must be positive
#: and a local fit needs at least one neighbour on each side.
FIELD_DOMAINS = {
    "hop_s": (0.0, True, None, False, False),
    "snr_db": (None, False, None, False, False),
    "floor_quantile": (0.0, True, 1.0, True, False),
    "if_tolerance_bins": (0.0, False, None, False, False),
    "nonstationary_fraction": (0.0, False, None, False, False),
    "interference_alpha": (0.0, True, 1.0, True, False),
    "min_chirp_spread": (0.0, False, None, False, False),
    "gate_bins": (0.0, True, None, False, False),
    "max_gap_frames": (0, False, None, False, True),
    "max_occlusion_s": (0.0, False, None, False, False),
    "merge_lobes": (0.0, False, None, False, False),
    "fit_half_width": (1, False, None, False, True),
    "fit_windows": (0.0, False, None, False, False),
    "region_snr_db": (None, False, None, False, False),
    "region_floor_quantile": (0.0, False, 1.0, False, False),
    "min_region_lobes": (0.0, False, None, False, False),
    "transient_flux_db": (None, False, None, False, False),
}


def _domain_problem(name: str, value) -> str | None:
    """Why ``value`` is outside the domain of field ``name`` (None: inside)."""
    low, low_open, high, high_open, integer = FIELD_DOMAINS[name]
    kind = Integral if integer else Real
    if isinstance(value, bool) or not isinstance(value, kind):
        return f"{name}={value!r} must be {'an integer' if integer else 'a real number'}"
    if not math.isfinite(value):
        return f"{name}={value!r} must be finite"
    if low is not None and (value <= low if low_open else value < low):
        return f"{name}={value!r} must be {'>' if low_open else '>='} {low}"
    if high is not None and (value >= high if high_open else value > high):
        return f"{name}={value!r} must be {'<' if high_open else '<='} {high}"
    return None


#: Numerical settings (they change rounding, not what is measured).
NUMERIC_SETTINGS = ("precision",)
#: Researchable parameters: what is measured and how measurements are linked; free within their domain.
RESEARCH_PARAMETERS = ("resolutions_s", "hop_s", "window", "alignment", "floor_quantile", "gate_bins",
                       "max_gap_frames", "max_occlusion_s", "merge_lobes", "fit_half_width", "fit_windows",
                       "region_snr_db", "region_floor_quantile", "min_region_lobes", "transient_flux_db")
#: Longest analysis window accepted (240 ms) and the shortest (8 samples).
MAX_RESOLUTION_S = 0.24
MIN_WINDOW_SAMPLES = 8
#: Resolution sets used by the exploration (all within the bounds above).
RESOLUTION_PRESETS = {
    "default": (0.004, 0.008, 0.016, 0.032, 0.064),
    "short": (0.001, 0.002, 0.004, 0.008),
    "extended": (0.002, 0.004, 0.008, 0.016, 0.032, 0.064, 0.128, 0.24),
}

BELOW_FLOOR, OUTSIDE_LOBE, IF_INCONSISTENT, NONSTATIONARY, INTERFERENCE, UNRESOLVED, TRUNCATED = 1, 2, 4, 8, 16, 32, 64
AMBIGUOUS = 128
#: Multiresolution flags (``phonolab.crossres``): they never enter a point's local ``flags`` but its
#: ``cross_flags``; every other bit describes the local measurement.
CROSS_FLAGS = UNRESOLVED | AMBIGUOUS
LOCAL_FLAGS = BELOW_FLOOR | OUTSIDE_LOBE | IF_INCONSISTENT | NONSTATIONARY | INTERFERENCE | TRUNCATED
FLAG_NAMES = {BELOW_FLOOR: "below_floor", OUTSIDE_LOBE: "outside_lobe", IF_INCONSISTENT: "if_inconsistent",
              NONSTATIONARY: "nonstationary", INTERFERENCE: "interference", UNRESOLVED: "unresolved",
              TRUNCATED: "truncated", AMBIGUOUS: "ambiguous"}


def flag_names(flags: int) -> list[str]:
    return [name for bit, name in FLAG_NAMES.items() if int(flags) & bit]


#: Why a coefficient or peak is flagged (bit mask, independent of the flag bits). Physical limits are
#: demonstrated by the data; estimator limits say only that this estimator cannot decide.
CAUSE_NOISE = 1          # physical: under the noise floor of the recording by less than snr_db
CAUSE_FORMAT = 2         # physical: not above the quantization bound of a certified original format (AC-03)
CAUSE_PRECISION = 4      # estimator: not above the rounding bound of the computation (or X = 0)
CAUSE_IMAGE = 8          # physical: closer than half a main lobe to the component's own mirror image
CAUSE_NONCOLLINEAR = 16  # physical: reassigned points not collinear, demonstrated at level interference_alpha
CAUSE_UNTESTABLE = 32    # estimator: the collinearity test cannot be computed (non-finite points / covariance)
CAUSE_MODEL = 64         # estimator: OUTSIDE_LOBE, IF_INCONSISTENT or NONSTATIONARY (assumption not verified)
CAUSE_TRUNCATED = 128    # estimator: samples of the window do not exist (record or stream edge)
CAUSE_GRID = 256         # interpretation: not above the bound of the grid observed in the decoded samples, and
                         # not shown to be below the bound of a certified original quantization (AC-03, L19)
CAUSE_NAMES = {CAUSE_NOISE: "noise", CAUSE_FORMAT: "format", CAUSE_PRECISION: "precision", CAUSE_IMAGE: "image",
               CAUSE_NONCOLLINEAR: "noncollinear", CAUSE_UNTESTABLE: "untestable", CAUSE_MODEL: "model",
               CAUSE_TRUNCATED: "truncated", CAUSE_GRID: "format_grid"}
PHYSICAL_CAUSES = CAUSE_NOISE | CAUSE_FORMAT | CAUSE_IMAGE | CAUSE_NONCOLLINEAR
ESTIMATOR_CAUSES = CAUSE_PRECISION | CAUSE_UNTESTABLE | CAUSE_MODEL | CAUSE_TRUNCATED
INTERPRETATION_CAUSES = CAUSE_GRID


def cause_names(causes: int) -> list[str]:
    return [name for bit, name in CAUSE_NAMES.items() if int(causes) & bit]


#: Smallest power that has a phase (ratios X_d / X_h exist above it).
POWER_TINY = float(np.finfo(np.float64).tiny * 1e10)
#: Unit roundoff (round to nearest) of the sample formats and of the engine precisions.
UNIT_ROUNDOFF = {"float32": 2.0 ** -24, "float64": 2.0 ** -53}
#: A frame is fixed point when its samples are integer multiples of 2^v with magnitudes below 2^32
#: (every PCM container up to 32 bits, at any power-of-two gain).
FIXED_POINT_BITS = 32
_ZERO_VALUATION = 1 << 20    # an exact zero constrains no grid


def chi2_1_quantile(alpha: float) -> float:
    """Upper ``alpha`` point of chi-square with one degree of freedom: ``erfc(sqrt(q / 2)) = alpha``."""
    low, high = 0.0, 1.0
    while math.erfc(math.sqrt(high / 2)) > alpha:
        high *= 2
    for _ in range(200):
        middle = (low + high) / 2
        if math.erfc(math.sqrt(middle / 2)) > alpha:
            low = middle
        else:
            high = middle
    return high


def sample_statistics(values: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per sample: exact 2-adic valuation ``v`` (``x = n 2^v``, ``n`` odd), float32 representability and
    magnitude. Zeros get a valuation that constrains nothing; non-finite samples belong to no grid."""
    x = np.asarray(values, dtype=np.float64)
    finite = np.isfinite(x)
    safe = np.where(finite, x, 0.0)
    mantissa, exponent = np.frexp(safe)                       # |mantissa| in [0.5, 1)
    integer = np.abs(np.ldexp(mantissa, 53)).astype(np.int64)  # exact: an integer in [2^52, 2^53)
    lowest = (integer & -integer).astype(np.float64)          # lowest set bit, an exact power of two
    trailing = np.where(integer > 0, np.frexp(np.where(integer > 0, lowest, 1.0))[1] - 1, 0)
    valuation = np.where(safe != 0, exponent.astype(np.int64) - 53 + trailing, _ZERO_VALUATION)
    valuation = np.where(finite, valuation, -_ZERO_VALUATION)
    with np.errstate(over="ignore", invalid="ignore"):
        single = finite & (safe.astype(np.float32).astype(np.float64) == safe)
    magnitude = np.where(finite, np.abs(safe), np.inf)
    return valuation, single, magnitude


def frame_reduce(values: np.ndarray, starts: np.ndarray, width: int, reducer, neutral) -> np.ndarray:
    """``reducer`` over ``values[s:s + width]`` for every ``s`` in ``starts`` (positions outside the array
    hold ``neutral``): van Herk / Gil-Werman, two passes over blocks of ``width`` whatever the overlap."""
    starts = np.asarray(starts, dtype=np.int64)
    values = np.asarray(values)
    if not len(starts):
        return np.zeros(0, dtype=values.dtype)
    low = min(0, int(starts.min()))
    high = max(len(values), int(starts.max()) + width)
    blocks = -(-(high - low) // width)
    extended = np.full(blocks * width, neutral, dtype=values.dtype)
    extended[-low:-low + len(values)] = values
    grid = extended.reshape(blocks, width)
    forward = reducer.accumulate(grid, axis=1).ravel()
    backward = reducer.accumulate(grid[:, ::-1], axis=1)[:, ::-1].ravel()
    first = starts - low
    return reducer(backward[first], forward[first + width - 1])


#: PAS 9: what :func:`frame_format` measures -- the grid of the decoded samples, not the original format
FORMAT_INTERPRETATION = {
    "basis": "DECODED_SAMPLE_GRID",
    "original_format": "NOT_CONFIRMED",
    "rule": "the 2-adic valuation and the float32 representability of the decoded samples of each frame; one "
            "grid is compatible with several original formats (bit depth with zero low bits, power-of-two gain, "
            "integer samples stored as float), so the original container or recording format is never inferred "
            "from it"}
#: PAS 9: the Widrow condition is observed, never proven -- the deterministic format bound is always kept
DITHER_STATUS = {
    "condition": "observed noise variance - white format variance >= sum Delta_c^2 / C^2 (Widrow)",
    "status": "NOT_PROVEN",
    "effect": "none: the bound (Delta / 2) sum |w| is kept; the existence of noise is not evidence of an independent "
              "dither added before quantization"}

#: AC-03 (L19): what a :class:`QuantizationCertificate` must attest for the format bound to be a physical cause
QUANTIZATION_ATTESTATION = (
    "every channel of the decoded samples is the direct output of a uniform quantizer of step `step` (full scale "
    "1, round to nearest: error at most step / 2 per sample) applied to the recorded signal, with no operation "
    "(gain, mixing, resampling, filtering, added dither or noise, re-encoding) between that quantizer and the "
    "decoded values")


@dataclass(frozen=True)
class QuantizationCertificate:
    """AC-03 (L19): documented provenance of the quantization of one record's decoded samples.

    It attests :data:`QUANTIZATION_ATTESTATION` (``attests`` must be that statement), declares the operations
    applied after the quantizer (``processing_after_quantization``: must be empty) and is bound to the exact
    decoded samples by ``samples_sha256`` (:func:`samples_digest`). The measurement verifies the binding, the
    statement, the step (a positive power of two, the fixed-point model of :func:`frame_format`) and that every
    sample lies on the certified grid; it cannot verify that the issuer's statement is true -- the certificate
    is provenance declared by ``issuer``, recorded as such. Without an accepted certificate the decoded grid only
    justifies the prudent threshold (:data:`CAUSE_GRID`), never the physical cause :data:`CAUSE_FORMAT`."""

    step: float
    samples_sha256: str
    issuer: str
    attests: str = QUANTIZATION_ATTESTATION
    processing_after_quantization: tuple = ()


def samples_digest(samples: np.ndarray) -> str:
    """SHA-256 of decoded samples (float64, C order, samples x channels, shape included)."""
    values = np.ascontiguousarray(np.asarray(samples, dtype=np.float64))
    values = values[:, None] if values.ndim == 1 else values
    return hashlib.sha256(json.dumps(list(values.shape)).encode() + values.tobytes()).hexdigest()


def verify_quantization(certificate: QuantizationCertificate | None, samples: np.ndarray) -> dict:
    """State of the original quantization of ``samples``: ``CERTIFIED`` (with the step and what is attested),
    ``NOT_PROVIDED`` or ``REJECTED`` with the reason; a rejected certificate counts as absent."""
    if certificate is None:
        return {"state": "NOT_PROVIDED", "reason": "no certificate: the original quantization is not confirmed"}

    def rejected(reason: str) -> dict:
        return {"state": "REJECTED", "reason": reason, "issuer": str(certificate.issuer)}

    step = float(certificate.step)
    if not (math.isfinite(step) and step > 0 and math.frexp(step)[0] == 0.5):
        return rejected("STEP_INVALID: the step must be a positive power of two")
    if certificate.attests != QUANTIZATION_ATTESTATION:
        return rejected("STATEMENT_DIFFERS: the certificate does not attest QUANTIZATION_ATTESTATION")
    if tuple(certificate.processing_after_quantization):
        return rejected("PROCESSING_AFTER_QUANTIZATION: "
                        + ", ".join(map(str, certificate.processing_after_quantization)))
    if str(certificate.samples_sha256) != samples_digest(samples):
        return rejected("DIGEST_MISMATCH: the certificate is bound to other samples")
    values = np.asarray(samples, dtype=np.float64)
    finite = np.isfinite(values)
    if not finite.all() or not np.array_equal(np.round(values / step) * step, values):
        return rejected("OFF_GRID: samples are not integer multiples of the certified step")
    return {"state": "CERTIFIED", "reason": "certificate bound to these samples by SHA-256, statement and grid verified",
            "step": step, "issuer": str(certificate.issuer), "attests": QUANTIZATION_ATTESTATION,
            "samples_sha256": str(certificate.samples_sha256)}


NOT_PROVIDED_QUANTIZATION = verify_quantization(None, np.zeros(1))


def frame_format(channels: np.ndarray, starts: np.ndarray, width: int) -> dict:
    """Format of the samples ``[s, s + width)`` of every frame -- the grid of the *decoded* samples
    (:data:`FORMAT_INTERPRETATION`), not the confirmed original format (``channels``: samples x channels; the
    analysed signal is their mean). Per frame, for the mean signal:

    ``bound_fixed``: bound of the quantization error of the fixed-point channels (``sum Delta_c / 2 / C``);
    ``bound_float``: bound of the rounding error of the floating-point channels (``sum u_c peak_c / C``) and
    of the channel mean (float64);
    ``variance``: variance of that error when it is white (``Delta^2 / 12``, ``u^2 peak^2 / 3`` per channel);
    ``grid``: ``sum Delta_c^2 / C^2`` (the Widrow dither condition compares the input noise with it);
    ``peak``: largest magnitude of the analysed signal; ``fixed``: every non-silent channel is fixed point;
    ``step``: the grid step of a single fixed-point channel (NaN otherwise)."""
    count = channels.shape[1]
    frames = len(starts)
    out = {name: np.zeros(frames) for name in ("bound_fixed", "bound_float", "variance", "grid")}
    fixed_all = np.ones(frames, dtype=bool)
    step = np.full(frames, np.nan)
    for channel in range(count):
        valuation, single, magnitude = sample_statistics(channels[:, channel])
        lowest = frame_reduce(valuation, starts, width, np.minimum, _ZERO_VALUATION)
        peak = frame_reduce(magnitude, starts, width, np.maximum, 0.0)
        float32 = frame_reduce(single.astype(np.int8), starts, width, np.minimum, 1).astype(bool)
        silent = peak == 0
        finite = np.isfinite(peak)
        top = np.frexp(np.where(finite & ~silent, peak, 1.0))[1].astype(np.int64)   # peak < 2^top
        fixed = finite & ~silent & (np.abs(lowest) < _ZERO_VALUATION) & (top - lowest <= FIXED_POINT_BITS)
        delta = np.where(fixed, np.ldexp(1.0, np.where(fixed, lowest, 0).astype(np.int32)), 0.0)
        roundoff = np.where(float32, UNIT_ROUNDOFF["float32"], UNIT_ROUNDOFF["float64"])
        floating = ~fixed & ~silent
        out["bound_fixed"] += delta / 2 / count
        out["variance"] += np.where(fixed, delta ** 2 / 12, 0.0) / count ** 2
        out["grid"] += delta ** 2 / count ** 2
        with np.errstate(invalid="ignore"):
            out["bound_float"] += np.where(floating, roundoff * peak, 0.0) / count
            out["variance"] += np.where(floating, (roundoff * peak) ** 2 / 3, 0.0) / count ** 2
        fixed_all &= fixed | silent
        if count == 1:
            step = np.where(fixed, delta, np.nan)
    mono = channels.mean(axis=1) if count > 1 else channels[:, 0]
    out["peak"] = frame_reduce(np.where(np.isfinite(mono), np.abs(mono), np.inf), starts, width, np.maximum, 0.0)
    if count > 1:                         # the mean itself is rounded to float64
        out["bound_float"] += UNIT_ROUNDOFF["float64"] * out["peak"]
    out["fixed"] = fixed_all
    out["step"] = step
    return out


@lru_cache(maxsize=64)
def window_leakage(name: str, size: int) -> tuple[float, float]:
    """``(lambda, g)`` of a generalized-cosine window, computed on a 16x oversampled grid: ``lambda`` the
    largest ``|W(nu)| / W(0)`` beyond the main lobe (peak sidelobe), ``g = |W(B / 2)| / W(0)`` (worst
    scalloping: a component's largest bin is at least ``g A sum w / 2``). The leakage of a component
    outside the lobe into a bin is therefore at most ``lambda / g`` times that component's largest bin."""
    lobe = LOBE_HALF_WIDTH[name]
    nu = np.arange(int(lobe * 16), size // 2 * 16 + 1) / 16.0
    centre = abs(cosine_window_response(name, size, size, np.zeros(1))[0])
    sidelobe = float(np.max(np.abs(cosine_window_response(name, size, size, nu)))) if len(nu) else 0.0
    half = abs(cosine_window_response(name, size, size, np.full(1, 0.5))[0])
    return sidelobe / centre, float(half / centre)


@lru_cache(maxsize=64)
def _taper_spectra(name: str, size: int, offset: int, sample_rate: int) -> dict:
    """``S_xy(D) = sum_m x[m] y[m] exp(-i 2 pi D m / N)`` of the taper pairs used by the covariance of the
    reassigned coordinates (w: window, d: its time derivative, t: time-weighted window)."""
    window, derivative, weighted = _cosine_tapers(name, size, offset, sample_rate, np.float64)
    tapers = {"w": window, "d": derivative, "t": weighted}
    return {a + b: np.fft.fft(tapers[a] * tapers[b])
            for a, b in (("w", "w"), ("d", "w"), ("d", "d"), ("t", "w"), ("t", "t"), ("t", "d"))}


def collinear_distance(dt: np.ndarray, df: np.ndarray, mtt: np.ndarray, mtf: np.ndarray, mff: np.ndarray,
                       grid: int = 90, iterations: int = 40) -> np.ndarray:
    """Mahalanobis distance from three points to the set of collinear configurations.

    ``dt``, ``df`` (n x 2): differences of the time and frequency coordinates of the outer points from the
    centre point; ``mtt``, ``mtf``, ``mff`` (n x 2 x 2): their covariance blocks. Three points lie on a line
    of direction ``theta`` iff ``e(theta) = -sin(theta) dt + cos(theta) df = 0`` -- two linear constraints
    on the coordinates --, so the squared distance to that set is ``e^T M(theta)^-1 e`` with
    ``M = s^2 M_tt - s c (M_tf + M_tf^T) + c^2 M_ff``; the distance to the collinear manifold is its
    minimum over ``theta`` (grid, then golden section). Under one linearly modulated component with
    Gaussian errors it is chi-square with ``2 - 1 = 1`` degree of freedom. NaN where not computable."""
    count = len(dt)
    out = np.full(count, np.nan)
    if not count:
        return out
    tf_sym = mtf + np.swapaxes(mtf, 1, 2)

    def evaluate(rows, theta):
        s, c = np.sin(theta), np.cos(theta)
        e0 = -s * dt[rows, 0, None] + c * df[rows, 0, None]
        e1 = -s * dt[rows, 1, None] + c * df[rows, 1, None]
        m = [[s * s * mtt[rows, i, j, None] - s * c * tf_sym[rows, i, j, None] + c * c * mff[rows, i, j, None]
              for j in range(2)] for i in range(2)]
        determinant = m[0][0] * m[1][1] - m[0][1] * m[1][0]
        with np.errstate(divide="ignore", invalid="ignore"):
            value = (e0 * e0 * m[1][1] - e0 * e1 * (m[0][1] + m[1][0]) + e1 * e1 * m[0][0]) / determinant
        return np.where((determinant > 0) & np.isfinite(value), value, np.inf)

    angles = np.arange(grid) * np.pi / grid
    golden = (math.sqrt(5) - 1) / 2
    for start in range(0, count, 2048):
        rows = np.arange(start, min(count, start + 2048))
        values = evaluate(rows, np.broadcast_to(angles, (len(rows), grid)))
        best = angles[np.argmin(values, axis=1)]
        low, high = best - np.pi / grid, best + np.pi / grid
        x1, x2 = high - golden * (high - low), low + golden * (high - low)
        f1, f2 = evaluate(rows, x1[:, None])[:, 0], evaluate(rows, x2[:, None])[:, 0]
        for _ in range(iterations):
            left = f1 <= f2                       # the minimum lies in [low, x2]
            high = np.where(left, x2, high)
            low = np.where(left, low, x1)
            next1 = np.where(left, high - golden * (high - low), x2)
            next2 = np.where(left, x1, low + golden * (high - low))
            probe = evaluate(rows, np.where(left, next1, next2)[:, None])[:, 0]
            f1, f2 = np.where(left, probe, f2), np.where(left, f1, probe)
            x1, x2 = next1, next2
        result = np.minimum(np.min(values, axis=1), np.minimum(f1, f2))
        out[rows] = np.where(np.isfinite(result), result, np.nan)
    return out


@dataclass(frozen=True)
class MeasureConfig:
    """Everything that determines a measurement (its :meth:`key` identifies stored results)."""

    resolutions_s: tuple[float, ...] = (0.004, 0.008, 0.016, 0.032, 0.064)
    hop_s: float = 0.001
    window: str = "blackman-harris"
    alignment: str = "centered"
    precision: str = "float64"
    snr_db: float = 15.0
    floor_quantile: float = 0.5
    if_tolerance_bins: float = 0.05
    nonstationary_fraction: float = 0.125
    #: false-alarm rate per peak of the INTERFERENCE (collinearity) test: D^2 > chi^2_1(1 - alpha)
    interference_alpha: float = 1e-3
    min_chirp_spread: float = 0.02
    gate_bins: float = 1.5
    max_gap_frames: int = 4
    max_occlusion_s: float = 0.3
    merge_lobes: float = 1.0
    fit_half_width: int = 4
    fit_windows: float = 1.0
    region_snr_db: float = 6.0
    region_floor_quantile: float = 0.2
    min_region_lobes: float = 3.0
    transient_flux_db: float = 9.0

    def __post_init__(self):
        if self.window not in COSINE_WINDOWS:
            raise ValueError(f"Measurements need a smooth generalized-cosine window: {sorted(COSINE_WINDOWS)}")
        if self.alignment not in ("centered", "causal"):
            raise ValueError("alignment must be centered (research) or causal (streaming)")
        # AC-04 (L12): finiteness and domain of every numeric field first (NaN compares false everywhere)
        resolutions = self.resolutions_s
        if (isinstance(resolutions, (str, bytes)) or not hasattr(resolutions, "__len__") or not len(resolutions)
                or any(isinstance(v, bool) or not isinstance(v, Real) or not math.isfinite(v) or v <= 0
                       for v in resolutions)):
            raise ValueError(f"resolutions_s={resolutions!r} must be finite positive durations (s)")
        problems = [problem for name in FIELD_DOMAINS for problem in [_domain_problem(name, getattr(self, name))]
                    if problem is not None]
        if problems:
            raise ValueError("invalid measurement configuration: " + "; ".join(problems))
        if not self.resolutions_s or min(self.resolutions_s) <= 0 or self.hop_s <= 0:
            raise ValueError("Resolutions and hop must be positive")
        if max(self.resolutions_s) > MAX_RESOLUTION_S + 1e-12:
            raise ValueError(f"Resolutions above {MAX_RESOLUTION_S * 1000:.0f} ms are not supported")
        defaults = type(self).__dataclass_fields__
        for name, direction in RELIABILITY_THRESHOLDS.items():
            default = defaults[name].default
            if (getattr(self, name) - default) * direction < 0:
                raise ValueError(f"{name}={getattr(self, name)} relaxes a reliability flag (audited default {default}); "
                                 "reliability thresholds may only be made stricter")
        if self.precision not in ("float32", "float64") or not 0 < self.floor_quantile < 1:
            raise ValueError("precision float32/float64, floor_quantile in (0, 1)")
        if not 0 < self.interference_alpha < 1:
            raise ValueError("interference_alpha is a probability in (0, 1)")
        object.__setattr__(self, "resolutions_s", tuple(sorted(float(value) for value in self.resolutions_s)))

    def to_dict(self) -> dict:
        return asdict(self)

    def parameter_roles(self) -> dict:
        """Each field by role: reliability threshold (tighten only), numeric setting, research parameter."""
        values = self.to_dict()
        return {"reliability_thresholds": {name: values[name] for name in RELIABILITY_THRESHOLDS},
                "numeric_settings": {name: values[name] for name in NUMERIC_SETTINGS},
                "research_parameters": {name: values[name] for name in RESEARCH_PARAMETERS}}

    @classmethod
    def from_dict(cls, values: dict) -> "MeasureConfig":
        known = {key: value for key, value in values.items() if key in cls.__dataclass_fields__}
        if "resolutions_s" in known:
            known["resolutions_s"] = tuple(known["resolutions_s"])
        return cls(**known)

    def key(self) -> str:
        from . import __version__

        text = json.dumps({"config": self.to_dict(), "version": __version__, "measurement": MEASUREMENT_REVISION},
                          sort_keys=True)
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    def specs(self, sample_rate: int) -> list[WindowSpec]:
        base = max(1, round(self.hop_s * sample_rate))
        specs = []
        for seconds in self.resolutions_s:
            size = max(MIN_WINDOW_SAMPLES, 2 * round(seconds * sample_rate / 2))
            # largest divisor of the base hop not above size / 4: the base grid stays common to all resolutions
            hop = max(divisor for divisor in range(1, base + 1) if base % divisor == 0 and divisor <= max(1, size // 4))
            specs.append(WindowSpec(size, hop, self.window, self.alignment))
        return specs


#: C8 (PAS 9): the deterministic format bound is kept whatever the noise (the Widrow condition is reported as
#: observed, never proven): every cached measurement of C7 must be remeasured.
#: C9 (L19): the format bound uses ``sum |w|`` (AC-01: other floors for windows with negative weights) and the
#: decoded grid gives the interpretation cause ``format_grid`` unless a certificate is accepted (AC-03): no
#: measurement of C8 is reused
#: C10 (L21): squares, products and ratios of complex64 coefficients are formed after promotion to
#: complex128 (AC-02): the float32 measurements of C9 differ by their rounding and are remeasured
#: C11 (L22): an inflection whose curvature is sampled exactly at zero between two significant flanks of
#: opposite sign is detected, offline and in streaming (AC-22): track descriptors of C10 may miss it
MEASUREMENT_REVISION = "C11"


def require_engine_precision(engine, config) -> None:
    """AC-23 (L21): the engine that computes the coefficients must have the precision of the measurement
    configuration, whose unit roundoff gives the declared precision bound. The same guard for offline analysis,
    interior analysis, every :class:`Resolution` and the streaming analyzer; it is raised before any frame."""
    declared = getattr(engine, "dtype", None)
    if declared is None or np.dtype(declared) != np.dtype(config.precision):
        raise ValueError("Engine precision differs from the measurement precision")


def _dirichlet(x: np.ndarray, size: int, sample_rate: int) -> np.ndarray:
    """``G(x) = sum_{n<N} exp(-i 2 pi x (n - N/2) / sr) = exp(i theta / 2) sin(N theta / 2) / sin(theta / 2)``,
    ``theta = 2 pi x / sr`` (even ``N``); the removable singularity at ``theta = 2 pi m`` is ``N (-1)^m``
    times the phase factor."""
    theta = 2 * np.pi * x / sample_rate
    half = theta / 2
    denominator = np.sin(half)
    m = np.round(theta / (2 * np.pi))
    singular = np.abs(theta - 2 * np.pi * m) < 1e-9
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(singular, size * np.cos(np.pi * m * (size - 1)), np.sin(size * half) / denominator)
    return np.exp(1j * half) * ratio


def cosine_window_response(name: str, size: int, sample_rate: int, offset_hz) -> np.ndarray:
    """Closed form of :func:`window_response` for a periodic generalized-cosine window and ``c = 0``:
    ``W(nu) = a_0 G(nu) + sum_{k>0} a_k / 2 [G(nu - k sr/N) + G(nu + k sr/N)]`` (``G``: :func:`_dirichlet`;
    the sign ``(-1)^k`` of the window cancels with the phase ``exp(+-i pi k)`` of the centred time axis)."""
    offset_hz = np.asarray(offset_hz, dtype=np.float64)
    out = np.zeros(offset_hz.shape, dtype=np.complex128)
    for k, a in enumerate(COSINE_WINDOWS[name]):
        if k == 0:
            out += a * _dirichlet(offset_hz, size, sample_rate)
        else:
            shift = k * sample_rate / size
            out += a / 2 * (_dirichlet(offset_hz - shift, size, sample_rate)
                                        + _dirichlet(offset_hz + shift, size, sample_rate))
    return out


def window_response(window: np.ndarray, sample_rate: int, offset_hz, chirp_rate=None, *,
                    cosine: str | None = None) -> np.ndarray:
    """``W(nu, c) = sum_n w[n] exp(-i 2 pi nu tau_n + i pi c tau_n^2)``, ``tau_n = (n - N/2) / sr``: the
    response at bin offset ``nu`` (Hz) of a unit component whose frequency changes at ``c`` Hz/s
    (``c = 0``: the ordinary window transform). ``cosine`` names the generalized-cosine window ``window``
    is (even size): the entries with ``c = 0`` then use the closed form :func:`cosine_window_response`."""
    size = len(window)
    tau = (np.arange(size) - size // 2) / sample_rate
    offset_hz = np.asarray(offset_hz, dtype=np.float64)
    chirp = None if chirp_rate is None else np.broadcast_to(np.asarray(chirp_rate, dtype=np.float64), offset_hz.shape)
    out = np.empty(offset_hz.shape, dtype=np.complex128)
    flat_offset, flat_out = offset_hz.reshape(-1), out.reshape(-1)
    flat_chirp = None if chirp is None else chirp.reshape(-1)
    if cosine is not None and size % 2 == 0:
        still = np.ones(flat_offset.size, dtype=bool) if flat_chirp is None else flat_chirp == 0
        if still.any():
            flat_out[still] = cosine_window_response(cosine, size, sample_rate, flat_offset[still])
        moving = np.flatnonzero(~still)
        if len(moving):
            flat_out[moving] = window_response(window, sample_rate, flat_offset[moving], flat_chirp[moving])
        return out
    # blocks of rows: the (rows x window) phase matrix stays a few MB instead of growing with the record
    block = max(1, (1 << 21) // size)
    for start in range(0, flat_offset.size, block):
        stop = start + block
        argument = -2 * np.pi * np.multiply.outer(flat_offset[start:stop], tau)
        if flat_chirp is not None:
            argument += np.pi * np.multiply.outer(flat_chirp[start:stop], tau ** 2)
        flat_out[start:stop] = np.exp(1j * argument) @ window
    return out


def _cosine_tapers(name: str, size: int, offset: int, sample_rate: int, dtype) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Window, its derivative with respect to time (per second) and the time-weighted window."""
    coefficients = COSINE_WINDOWS[name]
    n = np.arange(size, dtype=np.float64)
    phase = 2 * np.pi * n / size
    window = sum((-1) ** k * a * np.cos(k * phase) for k, a in enumerate(coefficients))
    derivative = sum(-(-1) ** k * a * k * (2 * np.pi * sample_rate / size) * np.sin(k * phase)
                     for k, a in enumerate(coefficients))
    tau = (n - offset) / sample_rate
    return window.astype(dtype), derivative.astype(dtype), (tau * window).astype(dtype)


@dataclass
class Peaks:
    """Spectral peaks of one resolution (one row per peak, any number per frame)."""

    frame: np.ndarray
    bin: np.ndarray
    frame_time: np.ndarray
    time: np.ndarray
    frequency: np.ndarray
    frequency_lag: np.ndarray
    amplitude: np.ndarray
    phase: np.ndarray
    snr_db: np.ndarray
    chirp_rate: np.ndarray
    collinearity: np.ndarray       # descriptive only: RMS distance of the points from their own line
    interference_d2: np.ndarray    # Mahalanobis distance to collinearity (chi^2_1 under one component; NaN: untestable)
    flags: np.ndarray
    causes: np.ndarray             # CAUSE_* bits: physical limit demonstrated vs estimator limit

    FIELDS = ("frame", "bin", "frame_time", "time", "frequency", "frequency_lag", "amplitude", "phase", "snr_db",
              "chirp_rate", "collinearity", "interference_d2", "flags", "causes")
    INTEGER_FIELDS = ("frame", "bin", "flags", "causes")

    @classmethod
    def empty(cls) -> "Peaks":
        return cls(*(np.zeros(0, dtype=np.int64 if name in cls.INTEGER_FIELDS else np.float64)
                     for name in cls.FIELDS))

    @classmethod
    def concatenate(cls, items: list["Peaks"]) -> "Peaks":
        if not items:
            return cls.empty()
        return cls(*(np.concatenate([getattr(item, name) for item in items]) for name in cls.FIELDS))

    def __len__(self) -> int:
        return len(self.frame)

    def take(self, index) -> "Peaks":
        return Peaks(*(getattr(self, name)[index] for name in self.FIELDS))

    @property
    def amplitude_db(self) -> np.ndarray:
        with np.errstate(divide="ignore"):
            return 20 * np.log10(self.amplitude)


class Resolution:
    """One resolution of one record: the original complex STFT and its companion transforms."""

    def __init__(self, samples: np.ndarray, sample_rate: int, spec: WindowSpec, config: MeasureConfig,
                 engine: SpectralEngine, identity=None, anchors: np.ndarray | None = None, origin: int = 0,
                 record_start: int = 0, quantization: dict | None = None):
        """``anchors``/``origin``: only these frames, ``samples`` holding the audio from sample ``origin``
        (streaming); otherwise the whole record. ``record_start``: first sample that exists (a stream
        restarted after lost audio): windows reaching before it are ``TRUNCATED``. ``quantization``: the
        verified state of the original quantization (:func:`verify_quantization`; default NOT_PROVIDED)."""
        require_engine_precision(engine, config)   # AC-23 (L21): before any coefficient is computed
        self.spec, self.sample_rate, self.config = spec, sample_rate, config
        self.quantization = dict(quantization) if quantization is not None else dict(NOT_PROVIDED_QUANTIZATION)
        self.record_start = int(record_start)
        channels = np.asarray(samples, dtype=np.float64)
        channels = channels[:, None] if channels.ndim == 1 else channels
        mono = channels.mean(axis=1) if channels.shape[1] > 1 else channels[:, 0]
        self.length = len(mono)
        self.origin = int(origin)
        #: one past the last sample that exists (absolute); ``length`` is the number of samples supplied
        self.record_stop = self.origin + self.length
        dtype = np.dtype(config.precision)
        self.full_record = anchors is None
        if anchors is None:
            self.tensor = engine.stft(mono, sample_rate, spec, identity=identity)  # the original complex STFT
        else:
            self.tensor = engine.at(mono, sample_rate, spec, np.asarray(anchors, dtype=np.int64), origin=origin,
                                    identity=identity)
        self.X = self.tensor.coefficients[:, :, 0]
        self.anchors = np.asarray(self.tensor.axes.anchors)
        self.starts = np.asarray(self.tensor.axes.starts)
        self.times = self.anchors / sample_rate
        self.frequencies = np.asarray(self.tensor.axes.frequencies)
        window, derivative, weighted = _cosine_tapers(spec.window, spec.size, spec.offset, sample_rate, dtype)
        reference = window_values(spec, dtype)
        if np.max(np.abs(window - reference)) > 64 * np.finfo(dtype).eps:
            raise ValueError("Analytic window differs from the engine window")
        self.window = reference
        self.window_sum = float(np.sum(reference))
        #: AC-01 (L19): ``sum |w|``, the gain of the window for a worst-case bounded sample error
        self.window_l1 = float(np.sum(np.abs(np.asarray(reference, dtype=np.float64))))
        signal2d = mono[:, None].astype(dtype, copy=False)
        frames = []
        local = self.starts - origin
        for taper, starts in ((derivative, local), (weighted, local), (reference, local - 1)):
            built = gather_frames(signal2d, starts, spec.size, taper, dtype)
            if built is None:  # sparse frames over an edge: explicit zero padding
                padded = np.zeros((len(starts), spec.size, 1), dtype=dtype)
                for row, start in enumerate(starts):
                    lower, upper = max(0, start), min(len(mono), start + spec.size)
                    if upper > lower:
                        padded[row, lower - start:upper - start, 0] = signal2d[lower:upper, 0] * taper[lower - start:upper - start]
                built = padded
            frames.append(built)
        stacked = np.concatenate(frames, axis=0)
        transformed = engine.backend.rfft(stacked)[:, :, 0]
        count = len(self.starts)
        self.Xd, self.Xt, self.Xp = transformed[:count], transformed[count:2 * count], transformed[2 * count:]
        engine.stats["fft_frames"] += 3 * count
        # format of every frame's own samples (window and lag sample: [start - 1, start + size)); the same
        # frame gives the same values offline and in streaming
        self.sample_format = frame_format(channels, self.starts - origin - 1, spec.size + 1)

    # --------------------------------------------------------------------------------- per coefficient
    @property
    def bin_hz(self) -> float:
        return self.sample_rate / self.spec.size

    # AC-02 (L21): the coefficients of a float32 engine are complex64; every square, product and ratio of
    # coefficients is formed after an exact promotion to complex128, so an amplitude representable in float32
    # neither underflows (|X| ~ 1e-26 -> |X|^2 below the smallest float32 subnormal) nor overflows (|X| above
    # ~1.8e19) before the float64 result. The FFT keeps its float32 rounding (the declared precision bound);
    # with a float64 engine the promotion is a no-op and the values are unchanged bit for bit.
    @cached_property
    def _X64(self) -> np.ndarray:
        return np.asarray(self.X).astype(np.complex128, copy=False)

    @cached_property
    def power(self) -> np.ndarray:
        X = self._X64
        return X.real ** 2 + X.imag ** 2

    @cached_property
    def _valid(self) -> np.ndarray:
        return self.power > POWER_TINY

    @cached_property
    def frequency(self) -> np.ndarray:
        """Reassigned instantaneous frequency (Hz); NaN where ``X_h`` vanishes."""
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = np.asarray(self.Xd).astype(np.complex128, copy=False) / self._X64
        values = self.frequencies[None, :] - ratio.imag / (2 * np.pi)
        return np.where(self._valid, values, np.nan)

    @cached_property
    def frequency_lag(self) -> np.ndarray:
        """Instantaneous frequency from the one-sample phase advance (Hz, in [0, sr))."""
        angle = np.angle(self._X64 * np.conj(np.asarray(self.Xp).astype(np.complex128, copy=False)))
        values = np.mod(angle, 2 * np.pi) * self.sample_rate / (2 * np.pi)
        values = np.where(values > self.sample_rate / 2, values - self.sample_rate, values)
        return np.where(self._valid, values, np.nan)

    @cached_property
    def time_shift(self) -> np.ndarray:
        """Reassigned time minus frame anchor (seconds) -- the frame's energy centroid offset."""
        with np.errstate(divide="ignore", invalid="ignore"):
            values = (np.asarray(self.Xt).astype(np.complex128, copy=False) / self._X64).real
        # the time-weighted taper is referred to the anchor (tau = (n - offset) / sr), so Re(X_th / X_h) is
        # already the centroid relative to the anchor (2.6.2/C1 added the centre offset a second time, which
        # put every causal centroid half a window away and flagged every causal peak NONSTATIONARY)
        return np.where(self._valid, values, np.nan)

    @property
    def centre_offset(self) -> float:
        """Window centre minus anchor (seconds): 0 centred, -(size/2 - 1)/sr causal."""
        return (self.spec.size // 2 - self.spec.offset) / self.sample_rate

    @property
    def window_energy(self) -> float:
        """``sum w^2``: the per-bin power of unit-variance white noise."""
        return float(np.sum(np.asarray(self.window, dtype=np.float64) ** 2))

    @property
    def quantile_factor(self) -> float:
        """``-ln(1 - q)``: quantile ``q`` of the power of white noise, in units of its mean (exponential law)."""
        return -math.log1p(-self.config.floor_quantile)

    @cached_property
    def _floors(self) -> dict:
        """Per-frame noise floor and the demonstrated bounds of the format and of the computation."""
        fmt, energy, factor = self.sample_format, self.window_energy, self.quantile_factor
        relative = np.quantile(self.power, self.config.floor_quantile, axis=1) if self.power.size else np.zeros(len(self.starts))
        # Widrow: an *independent* dither of standard deviation >= Delta added before quantization would make
        # the error white of variance Delta^2 / 12. The samples cannot show that the observed noise is such a
        # dither (it may follow the quantization, be correlated or depend on the signal): the condition is only
        # reported, the deterministic bound is always kept (PAS 9, DITHER_STATUS)
        observed_variance = relative / (factor * energy)
        dither_observed = (fmt["grid"] > 0) & (observed_variance - fmt["variance"] >= fmt["grid"])
        # AC-01 (L19): |E_k| = |sum w[n] e[n] exp(-i 2 pi k n / N)| <= sum |w[n]| |e[n]| <= b sum |w|
        format_amplitude = self.sample_error_bound * self.window_l1
        if self.quantization.get("state") == "CERTIFIED":
            # AC-03 (L19): the certified quantizer's own bound (step / 2 per channel; the rounding of the
            # channel mean and of floating channels is kept)
            certified = (0.5 * float(self.quantization["step"]) + fmt["bound_float"]) * self.window_l1
        else:
            certified = np.zeros_like(format_amplitude)
        size = self.spec.size
        precision_amplitude = (UNIT_ROUNDOFF[self.config.precision] * (math.log2(size) + 1)
                               * math.sqrt(size * energy) * fmt["peak"])
        noise = np.maximum(np.maximum(relative, fmt["variance"] * energy * factor), POWER_TINY)
        return {"floor": noise, "format_floor": format_amplitude ** 2, "precision_floor": precision_amplitude ** 2,
                "certified_format_floor": certified ** 2,
                "artifact_floor": (format_amplitude + precision_amplitude) ** 2,
                "dither_condition_observed": dither_observed}

    @property
    def sample_error_bound(self) -> np.ndarray:
        """Per frame: the bound ``b`` of the error of every analysed (mean) sample admitted from the decoded grid
        (``sum Delta_c / 2 / C`` + floating rounding, :func:`frame_format`)."""
        return self.sample_format["bound_fixed"] + self.sample_format["bound_float"]

    @property
    def floor(self) -> np.ndarray:
        """Frame-local noise floor (power): the ``floor_quantile`` of the frame's bins, never below the
        same quantile of the white noise the format adds (``Delta^2 / 12`` or ``u^2 |x|^2 / 3`` per sample);
        causal (this frame only)."""
        return self._floors["floor"]

    @property
    def format_floor(self) -> np.ndarray:
        """Per frame: ``((Delta / 2) sum |w|)^2`` (fixed point, whatever the noise: PAS 9) or
        ``(u |x|_max sum |w|)^2`` (floating point): the largest power an error within the bound of the grid of the
        *decoded samples* can produce in one bin (AC-01: the L1 norm of the window). A prudent threshold; it is a
        physical limit only below :attr:`certified_format_floor` (AC-03)."""
        return self._floors["format_floor"]

    @property
    def certified_format_floor(self) -> np.ndarray:
        """Per frame: ``((step / 2) sum |w|)^2`` of an accepted :class:`QuantizationCertificate` (0 without one):
        the power the certified original quantization can produce in one bin."""
        return self._floors["certified_format_floor"]

    @property
    def precision_floor(self) -> np.ndarray:
        """Per frame: rounding bound of the computed transform (engine precision): an estimator limit."""
        return self._floors["precision_floor"]

    @property
    def artifact_floor(self) -> np.ndarray:
        """Per frame: power not above it may be entirely format or computation artifact (triangle
        inequality on the two amplitude bounds). Replaces the universal absolute floor."""
        return self._floors["artifact_floor"]

    @property
    def dither_condition_observed(self) -> np.ndarray:
        """Per frame: the Widrow condition holds for the observed noise -- reported only, NOT a proof of an
        independent dither; it changes no floor (:data:`DITHER_STATUS`)."""
        return self._floors["dither_condition_observed"]

    @property
    def dithered(self) -> np.ndarray:
        """Deprecated name of :attr:`dither_condition_observed` (PAS 9: observed, not proven; no effect)."""
        return self.dither_condition_observed

    @property
    def format_interpretation(self) -> dict:
        """What the per-frame format is (:data:`FORMAT_INTERPRETATION`) and how dither is treated, with the
        number of frames whose observed noise meets the Widrow condition (reported, no effect)."""
        certified = self.quantization.get("state") == "CERTIFIED"
        return {**FORMAT_INTERPRETATION, "original_format": "CERTIFIED" if certified else "NOT_CONFIRMED",
                "original_quantization": dict(self.quantization), "dither": DITHER_STATUS,
                "frames": int(len(self.starts)), "frames_dither_condition_observed": int(np.sum(self.dither_condition_observed))}

    @property
    def noise_variance(self) -> np.ndarray:
        """Per frame: variance of white sample noise that would give the noise floor."""
        return self.floor / (self.quantile_factor * self.window_energy)

    @cached_property
    def snr_db(self) -> np.ndarray:
        with np.errstate(divide="ignore"):
            return 10 * np.log10(self.power / self.floor[:, None])

    def window_transform(self, offset_hz: np.ndarray, chirp_rate: np.ndarray | None = None) -> np.ndarray:
        """``W(nu, c)`` of this resolution's window (see :func:`window_response`)."""
        return window_response(self.window, self.sample_rate, offset_hz, chirp_rate, cosine=self.spec.window)

    @cached_property
    def _reliability(self) -> tuple[np.ndarray, np.ndarray]:
        config = self.config
        flags = np.zeros(self.X.shape, dtype=np.int64)
        causes = np.zeros(self.X.shape, dtype=np.int64)
        power = self.power
        noise = self.snr_db < config.snr_db
        format_bound = self.format_floor[:, None]
        under_grid = (format_bound > 0) & ~(power > format_bound)
        certified_bound = self.certified_format_floor[:, None]
        under_certified = (certified_bound > 0) & ~(power > certified_bound)
        under_artifact = ~(power > self.artifact_floor[:, None])
        flags |= np.where(noise | under_artifact | ~self._valid, BELOW_FLOOR, 0)
        causes |= np.where(noise, CAUSE_NOISE, 0)
        # AC-03 (L19): physical only under the certified quantization; under the decoded grid's bound alone the
        # cause is a limit of interpretation (the flag BELOW_FLOOR is the same: the prudent threshold is kept)
        causes |= np.where(under_certified, CAUSE_FORMAT, 0)
        causes |= np.where(under_grid & ~under_certified, CAUSE_GRID, 0)
        causes |= np.where((under_artifact & ~under_grid & ~under_certified) | ~self._valid, CAUSE_PRECISION, 0)
        with np.errstate(invalid="ignore"):
            outside = np.abs(self.frequency - self.frequencies[None, :]) > LOBE_HALF_WIDTH[self.spec.window] * self.bin_hz
            inconsistent = np.abs(self.frequency - self.frequency_lag) > config.if_tolerance_bins * self.bin_hz
            moving = (np.abs(self.time_shift - self.centre_offset)
                      > config.nonstationary_fraction * self.spec.size / self.sample_rate)
        outside = outside | ~np.isfinite(self.frequency)
        flags |= np.where(outside, OUTSIDE_LOBE, 0)
        # a real component at f has a mirror image at -f (and sr - f): when the distance 2f (or
        # 2 (sr/2 - f)) is under one main-lobe half width, the image's main lobe covers the component's
        # bins -- two components in one lobe, whatever the other resolutions show
        lobe_hz = LOBE_HALF_WIDTH[self.spec.window] * self.bin_hz
        with np.errstate(invalid="ignore"):
            mirrored = (2 * self.frequency < lobe_hz) | (2 * (self.sample_rate / 2 - self.frequency) < lobe_hz)
        flags |= np.where(mirrored, INTERFERENCE, 0)
        causes |= np.where(mirrored, CAUSE_IMAGE, 0)
        flags |= np.where(inconsistent, IF_INCONSISTENT, 0)
        flags |= np.where(moving, NONSTATIONARY, 0)
        causes |= np.where(outside | inconsistent | moving, CAUSE_MODEL, 0)
        truncated = (self.starts < self.record_start) | (self.starts - 1 < self.record_start)
        if self.full_record:
            truncated |= self.starts + self.spec.size > self.length
        flags |= np.where(truncated[:, None], TRUNCATED, 0)
        causes |= np.where(truncated[:, None], CAUSE_TRUNCATED, 0)
        return flags, causes

    @property
    def flags(self) -> np.ndarray:
        """Reliability bit mask for every coefficient (0 = a measurement)."""
        return self._reliability[0]

    @property
    def causes(self) -> np.ndarray:
        """``CAUSE_*`` bits of every coefficient: which flagged conditions are physical limits demonstrated
        by the data and which are limits of the estimator (0 for an unflagged coefficient)."""
        return self._reliability[1]

    # --------------------------------------------------------------------------------- peaks
    def peaks(self) -> Peaks:
        """Local maxima of the power above the floor: no fixed count, no fixed frequency list."""
        power = self.power
        inner = np.zeros(power.shape, dtype=bool)
        inner[:, 1:-1] = (power[:, 1:-1] > power[:, :-2]) & (power[:, 1:-1] >= power[:, 2:])
        candidate = inner & (self.snr_db >= self.config.snr_db) & (power > self.artifact_floor[:, None])
        frame, column = np.nonzero(candidate)
        return self._peak_rows(frame, column)

    def _peak_rows(self, frame: np.ndarray, column: np.ndarray) -> Peaks:
        if not len(frame):
            return Peaks.empty()
        frequency = self.frequency[frame, column]
        flags = self.flags[frame, column].copy()
        # Reassigned points of bins k-1, k, k+1 in units of window duration and bin width: collinear for one
        # stationary or linearly modulated component; their direction is the local chirp rate.
        duration, width = self.spec.size / self.sample_rate, self.bin_hz
        neighbours = np.clip(column[:, None] + np.array([-1, 0, 1])[None, :], 0, self.X.shape[1] - 1)
        rows = frame[:, None]
        points = np.stack(((self.times[rows] + self.time_shift[rows, neighbours]) / duration,
                           self.frequency[rows, neighbours] / width), axis=2)
        finite = np.all(np.isfinite(points), axis=(1, 2))
        points = np.where(finite[:, None, None], points, 0.0)
        centred = points - points.mean(axis=1, keepdims=True)
        _, singular, vectors = np.linalg.svd(centred)
        collinearity = np.where(finite, singular[:, 1] / np.sqrt(3), np.inf)
        direction = vectors[:, 0, :]
        with np.errstate(divide="ignore", invalid="ignore"):
            chirp = direction[:, 1] * width / (direction[:, 0] * duration)
        spread = singular[:, 0] / np.sqrt(3)
        chirp = np.where(finite & (spread >= self.config.min_chirp_spread) & (np.abs(direction[:, 0]) > 1e-9), chirp, np.nan)
        # INTERFERENCE: collinearity tested against the propagated uncertainty of the six coordinates
        distance = self._interference_d2(frame, column, frequency)
        distance = np.where(finite, distance, np.nan)
        noncollinear = distance > chi2_1_quantile(self.config.interference_alpha)
        untestable = ~np.isfinite(distance)
        flags |= np.where(noncollinear | untestable, INTERFERENCE, 0)
        causes = (self.causes[frame, column] | np.where(noncollinear, CAUSE_NONCOLLINEAR, 0)
                  | np.where(untestable, CAUSE_UNTESTABLE, 0))
        # amplitude and phase at the window centre: the measured chirp rate (when the point is a single
        # component) enters the response W(nu, c); the frequency at the centre is the reassigned frequency
        # moved back along the chirp from the reassigned time
        # The chirp rate is kept only if the chirp model predicts the measured neighbour coefficients
        # X[k-1]/X[k], X[k+1]/X[k] better than the stationary model (amplitude modulation also spreads
        # reassigned points, along a direction that is not a frequency change); otherwise NaN.
        shift = self.time_shift[frame, column] - (self.spec.size // 2 - self.spec.offset) / self.sample_rate
        shift = np.nan_to_num(shift)
        candidate = np.isfinite(chirp) & ((flags & INTERFERENCE) == 0)
        accepted = np.zeros(len(chirp), dtype=bool)
        if candidate.any():
            rows, cols = frame[candidate], column[candidate]
            around = np.clip(cols[:, None] + np.array([-1, 0, 1]), 0, self.X.shape[1] - 1)
            # coefficients referred to the window centre (the same factor as for the phase below)
            measured = self.X[rows[:, None], around] * np.exp(2j * np.pi * around * (self.spec.size // 2) / self.spec.size)
            errors = []
            for rate in (np.zeros(candidate.sum()), chirp[candidate]):
                centre_frequency = frequency[candidate] - rate * shift[candidate]
                offsets = self.frequencies[np.clip(cols[:, None] + np.array([-1, 0, 1]), 0, self.X.shape[1] - 1)] - centre_frequency[:, None]
                model = self.window_transform(offsets.ravel(), np.repeat(rate, 3)).reshape(-1, 3)
                with np.errstate(divide="ignore", invalid="ignore"):
                    predicted = model / model[:, 1:2]
                    observed = measured / measured[:, 1:2]
                    errors.append(np.nansum(np.abs(observed - predicted), axis=1))
            accepted[np.flatnonzero(candidate)] = errors[1] < errors[0]
        chirp = np.where(accepted, chirp, np.nan)
        rate = np.where(np.isfinite(chirp), chirp, 0.0)
        centre_frequency = frequency - rate * shift
        offset = self.frequencies[column] - centre_frequency
        transform = self.window_transform(offset, rate)
        amplitude = 2 * np.abs(self.X[frame, column]) / np.abs(transform)
        centre = np.exp(2j * np.pi * column * (self.spec.size // 2) / self.spec.size)
        phase = np.angle(self.X[frame, column] * centre / transform)
        return Peaks(frame.astype(np.int64), column.astype(np.int64), self.times[frame],
                     self.times[frame] + self.time_shift[frame, column], frequency,
                     self.frequency_lag[frame, column], amplitude, phase, self.snr_db[frame, column],
                     chirp, collinearity, distance, flags, causes.astype(np.int64))

    def _interference_d2(self, frame: np.ndarray, column: np.ndarray, frequency: np.ndarray) -> np.ndarray:
        """Mahalanobis distance of the reassigned points of bins ``k-1, k, k+1`` to collinearity.

        Covariance (first order, exact for the linear part): white sample noise ``n`` of variance ``s^2``
        changes ``r_c = X_u(k_c) / X_h(k_c)`` (``u``: derivative taper for frequency, time-weighted taper
        for time) by ``sum_m a_c[m] n[m]``, ``a_c = (u - r_c w) e^{-i 2 pi k_c m / N} / X_h(k_c)``. With
        ``P_cd = sum a_c conj(b_d)`` and ``Q_cd = sum a_c b_d`` -- closed forms in the transforms
        ``S_xy`` of taper products at ``k_c - k_d`` and ``k_c + k_d`` --, ``Cov(Re, Re) = s^2 Re(P + Q) / 2``,
        ``Cov(Im, Im) = s^2 Re(P - Q) / 2``, ``Cov(Re_c, Im_d) = s^2 Im(Q - P) / 2``; time is ``Re(r) / T``,
        frequency ``-Im(r) / (2 pi B)``. ``s^2`` = the frame's noise variance (from its floor) plus the
        perturbations that are not noise, as an equivalent white variance with the same per-bin amplitude
        ``eps`` on ``X_h`` (``eps^2 / sum w^2``): the format and precision bounds, the leakage of the
        strongest component outside the lobe (at most ``lambda / g`` times its largest bin,
        :func:`window_leakage`) and the exact leakage of the component's own mirror image."""
        count = len(frame)
        if not count:
            return np.zeros(0)
        size, columns = self.spec.size, self.X.shape[1]
        spectra = _taper_spectra(self.spec.window, size, self.spec.offset, self.sample_rate)
        index = np.clip(column[:, None] + np.array([-1, 0, 1])[None, :], 0, columns - 1)
        rows = frame[:, None]
        X = self.X[rows, index].astype(np.complex128)
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio_f = self.Xd[rows, index].astype(np.complex128) / X
            ratio_t = self.Xt[rows, index].astype(np.complex128) / X
        offsets = np.arange(3)
        difference = (offsets[:, None] - offsets[None, :]) % size
        total = (index[:, :, None] + index[:, None, :]) % size
        Xc, Xe = X[:, :, None], X[:, None, :]

        def pq(uv, uw, wv, a, b):
            ac, bd = a[:, :, None], b[:, None, :]
            Suv, Suw, Swv, Sww = spectra[uv], spectra[uw], spectra[wv], spectra["ww"]
            with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                P = ((Suv[difference] - np.conj(bd) * Suw[difference] - ac * Swv[difference]
                      + ac * np.conj(bd) * Sww[difference]) / (Xc * np.conj(Xe)))
                Q = ((Suv[total] - bd * Suw[total] - ac * Swv[total] + ac * bd * Sww[total]) / (Xc * Xe))
            return P, Q

        duration, width = size / self.sample_rate, self.bin_hz
        P, Q = pq("tt", "tw", "tw", ratio_t, ratio_t)
        cov_tt = 0.5 * (P + Q).real / duration ** 2
        P, Q = pq("dd", "dw", "dw", ratio_f, ratio_f)
        cov_ff = 0.5 * (P - Q).real / (2 * np.pi * width) ** 2
        P, Q = pq("td", "tw", "dw", ratio_t, ratio_f)
        cov_tf = -0.5 * (Q - P).imag / (duration * 2 * np.pi * width)
        # unit sample variance above; the per-peak variance below scales the distance
        energy = self.window_energy
        lobe = int(LOBE_HALF_WIDTH[self.spec.window])
        unique, inverse = np.unique(frame, return_inverse=True)
        power = self.power[unique]
        left = np.maximum.accumulate(power, axis=1)
        right = np.maximum.accumulate(power[:, ::-1], axis=1)[:, ::-1]
        low, high = column - lobe - 1, column + lobe + 1
        outside = np.maximum(np.where(low >= 0, left[inverse, np.clip(low, 0, columns - 1)], 0.0),
                             np.where(high < columns, right[inverse, np.clip(high, 0, columns - 1)], 0.0))
        sidelobe, scallop = window_leakage(self.spec.window, size)
        with np.errstate(divide="ignore", invalid="ignore"):
            image = (np.abs(X[:, 1]) / np.abs(self.window_transform(self.frequencies[column] - frequency))
                     * np.max(np.abs(self.window_transform(self.frequencies[index] + frequency[:, None])), axis=1))
        eps = sidelobe / scallop * np.sqrt(outside) + image + np.sqrt(self.artifact_floor[frame])
        variance = self.noise_variance[frame] + eps ** 2 / energy
        D = np.array([[1.0, -1.0, 0.0], [0.0, -1.0, 1.0]])      # outer points minus the centre point
        times = (self.times[rows] + self.time_shift[rows, index]) / duration
        freqs = self.frequency[rows, index] / width
        blocks = [np.einsum("ij,pjk,lk->pil", D, block, D) for block in (cov_tt, cov_tf, cov_ff)]
        unit = collinear_distance(times @ D.T, freqs @ D.T, *blocks)
        with np.errstate(divide="ignore", invalid="ignore"):
            out = unit / variance
        return np.where(np.isfinite(out) & (variance > 0), out, np.nan)

    # --------------------------------------------------------------------------------- reconstruction
    def istft(self) -> np.ndarray:
        return self.tensor.istft()


@dataclass
class Analysis:
    """All resolutions of one record on one synchronized time grid."""

    sample_rate: int
    config: MeasureConfig
    resolutions: list[Resolution]
    base_hop: int
    length: int
    timings: dict = field(default_factory=dict)
    #: ``record`` (a whole recording, ``analyze``) or ``interior`` (``analyze_interior``: frames inside only)
    kind: str = "record"

    @property
    def common_anchors(self) -> np.ndarray:
        anchors = self.resolutions[0].anchors
        common = set(anchors[anchors % self.base_hop == 0].tolist())
        for resolution in self.resolutions[1:]:
            common &= set(resolution.anchors.tolist())
        return np.asarray(sorted(common), dtype=np.int64)

    def aligned(self, index: int, values: np.ndarray) -> np.ndarray:
        """Rows of a per-frame matrix of resolution ``index`` at the common anchors."""
        resolution = self.resolutions[index]
        rows = np.searchsorted(resolution.anchors, self.common_anchors)
        return values[rows]

    def resolution(self, seconds: float) -> Resolution:
        return min(self.resolutions, key=lambda item: abs(item.spec.size / self.sample_rate - seconds))


def analyze(samples: np.ndarray, sample_rate: int, config: MeasureConfig | None = None,
            engine: SpectralEngine | None = None, identity=None,
            quantization: QuantizationCertificate | None = None) -> Analysis:
    """Multi-resolution analysis of one record (no information discarded; matrices are not written to disk).
    ``quantization`` (AC-03): an optional certificate of the original quantization of these samples, verified
    here (:func:`verify_quantization`); its state is reported by every resolution."""
    from time import perf_counter

    verified = verify_quantization(quantization, samples)
    config = config or MeasureConfig()
    engine = engine or SpectralEngine("cpu", precision=config.precision)
    require_engine_precision(engine, config)
    resolutions, timings = [], {}
    for spec in config.specs(sample_rate):
        started = perf_counter()
        resolutions.append(Resolution(samples, sample_rate, spec, config, engine, identity=identity,
                                      quantization=verified))
        timings[spec.size] = perf_counter() - started
    return Analysis(sample_rate, config, resolutions, max(1, round(config.hop_s * sample_rate)), len(samples), timings)


def interior_anchors(spec: WindowSpec, length: int) -> np.ndarray:
    """Anchors (on the grid ``j * hop`` of the interval's own timeline) of the frames whose whole
    dependency -- the window ``[first, first + size)`` and the one-sample lag frame used by the phase-advance
    frequency (sample ``first - 1``) -- lies inside ``[0, length)``."""
    first_anchor = spec.offset + 1
    last_anchor = length - spec.size + spec.offset
    if last_anchor < first_anchor:
        return np.zeros(0, dtype=np.int64)
    low = -(-first_anchor // spec.hop) * spec.hop
    return np.arange(low, last_anchor + 1, spec.hop, dtype=np.int64)


def analyze_interior(samples: np.ndarray, sample_rate: int, config: MeasureConfig | None = None,
                     engine: SpectralEngine | None = None, identity=None) -> Analysis:
    """Strictly internal analysis of one interval: ``samples`` are the interval's samples only, and every
    frame of every resolution uses samples of the interval only (:func:`interior_anchors`; no zero padding,
    no neighbour). Times are on the interval's own timeline (sample 0 = first sample of the interval), so
    every result is a function of the interval's samples alone -- independent of the recording around it,
    of the interval's position and of the context duration (``tests/test_stage_c2.py``). A resolution
    whose window (+1 lag sample) is longer than the interval has no frame (its descriptors are
    UNMEASURABLE, never extrapolated)."""
    from time import perf_counter

    config = config or MeasureConfig()
    engine = engine or SpectralEngine("cpu", precision=config.precision)
    require_engine_precision(engine, config)
    mono = np.asarray(samples, dtype=np.float64)
    resolutions, timings = [], {}
    for spec in config.specs(sample_rate):
        started = perf_counter()
        resolutions.append(Resolution(mono, sample_rate, spec, config, engine, identity=identity,
                                      anchors=interior_anchors(spec, len(mono)), origin=0, record_start=0))
        timings[spec.size] = perf_counter() - started
    return Analysis(sample_rate, config, resolutions, max(1, round(config.hop_s * sample_rate)), len(mono), timings,
                    kind="interior")


def reconstruction_error(analysis: Analysis, samples: np.ndarray) -> dict:
    """Maximum absolute error of the inverse STFT of every resolution."""
    reference = np.asarray(samples, dtype=np.float64)
    if reference.ndim > 1:
        reference = reference.mean(axis=1)
    return {resolution.spec.size: float(np.max(np.abs(resolution.istft() - reference))) for resolution in analysis.resolutions}


def amplitude_dbfs(amplitude: float) -> float:
    return 20 * math.log10(amplitude) if amplitude > 0 else -math.inf
