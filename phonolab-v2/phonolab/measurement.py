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
* a signal-to-floor ratio against a frame-local floor (a quantile of the frame's power, so the
  measurement is causal: it never uses later frames);
* reliability flags (bit mask) that say why a value is not a measurement:

  ``BELOW_FLOOR``      amplitude too close to zero (under the floor or the absolute floor);
  ``OUTSIDE_LOBE``     the reassigned frequency leaves the main lobe of the bin (leakage of another bin);
  ``IF_INCONSISTENT``  the two frequency estimates disagree (several components or noise in the lobe);
  ``NONSTATIONARY``    the energy centroid is far from the frame centre (onset, offset or transient);
  ``INTERFERENCE``     the reassigned points ``(t, f)`` of the central bins of a peak's lobe are not
                       collinear (a single stationary or linearly modulated component gives
                       collinear points; two components in one lobe, e.g. at a crossing, do not);
                       also a component closer than half a main lobe to 0 Hz or Nyquist, which
                       overlaps its own mirror image;
  ``TRUNCATED``        the window extends before the start (or after the end) of the recording, where
                       zeros were supplied: the frame measures a truncated signal;
  ``UNRESOLVED``       (tracks, across resolutions) a longer window demonstrates, inside this point's main
                       lobe and window, a component that this resolution did not measure: the point is a
                       mixture, not a component (:mod:`phonolab.crossres`, analysis by synthesis);
  ``AMBIGUOUS``        (tracks, across resolutions) a longer window shows content this resolution did not
                       describe, but its unmeasured content could account for it, or two components shown
                       before are inferred to cross here: neither one component nor a mixture is
                       demonstrated.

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
from dataclasses import asdict, dataclass, field
from functools import cached_property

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
RELIABILITY_THRESHOLDS = {"snr_db": +1, "absolute_floor_dbfs": +1, "if_tolerance_bins": -1,
                          "nonstationary_fraction": -1, "interference_tolerance": -1, "min_chirp_spread": +1}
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
FLAG_NAMES = {BELOW_FLOOR: "below_floor", OUTSIDE_LOBE: "outside_lobe", IF_INCONSISTENT: "if_inconsistent",
              NONSTATIONARY: "nonstationary", INTERFERENCE: "interference", UNRESOLVED: "unresolved",
              TRUNCATED: "truncated", AMBIGUOUS: "ambiguous"}


def flag_names(flags: int) -> list[str]:
    return [name for bit, name in FLAG_NAMES.items() if int(flags) & bit]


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
    absolute_floor_dbfs: float = -100.0
    if_tolerance_bins: float = 0.05
    nonstationary_fraction: float = 0.125
    interference_tolerance: float = 0.002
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


MEASUREMENT_REVISION = "C5"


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
    collinearity: np.ndarray
    flags: np.ndarray

    FIELDS = ("frame", "bin", "frame_time", "time", "frequency", "frequency_lag", "amplitude", "phase", "snr_db",
              "chirp_rate", "collinearity", "flags")

    @classmethod
    def empty(cls) -> "Peaks":
        return cls(*(np.zeros(0, dtype=np.int64 if name in ("frame", "bin", "flags") else np.float64)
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
                 record_start: int = 0):
        """``anchors``/``origin``: only these frames, ``samples`` holding the audio from sample ``origin``
        (streaming); otherwise the whole record. ``record_start``: first sample that exists (a stream
        restarted after lost audio): windows reaching before it are ``TRUNCATED``."""
        self.spec, self.sample_rate, self.config = spec, sample_rate, config
        self.record_start = int(record_start)
        mono = np.asarray(samples, dtype=np.float64)
        if mono.ndim > 1:
            mono = mono.mean(axis=1)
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

    # --------------------------------------------------------------------------------- per coefficient
    @property
    def bin_hz(self) -> float:
        return self.sample_rate / self.spec.size

    @cached_property
    def power(self) -> np.ndarray:
        return (self.X.real ** 2 + self.X.imag ** 2).astype(np.float64)

    @cached_property
    def _valid(self) -> np.ndarray:
        tiny = np.finfo(np.float64).tiny * 1e10
        return self.power > tiny

    @cached_property
    def frequency(self) -> np.ndarray:
        """Reassigned instantaneous frequency (Hz); NaN where ``X_h`` vanishes."""
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = self.Xd / self.X
        values = self.frequencies[None, :] - ratio.imag / (2 * np.pi)
        return np.where(self._valid, values, np.nan)

    @cached_property
    def frequency_lag(self) -> np.ndarray:
        """Instantaneous frequency from the one-sample phase advance (Hz, in [0, sr))."""
        angle = np.angle(self.X * np.conj(self.Xp))
        values = np.mod(angle, 2 * np.pi) * self.sample_rate / (2 * np.pi)
        values = np.where(values > self.sample_rate / 2, values - self.sample_rate, values)
        return np.where(self._valid, values, np.nan)

    @cached_property
    def time_shift(self) -> np.ndarray:
        """Reassigned time minus frame anchor (seconds) -- the frame's energy centroid offset."""
        with np.errstate(divide="ignore", invalid="ignore"):
            values = (self.Xt / self.X).real
        # the time-weighted taper is referred to the anchor (tau = (n - offset) / sr), so Re(X_th / X_h) is
        # already the centroid relative to the anchor (2.6.2/C1 added the centre offset a second time, which
        # put every causal centroid half a window away and flagged every causal peak NONSTATIONARY)
        return np.where(self._valid, values, np.nan)

    @property
    def centre_offset(self) -> float:
        """Window centre minus anchor (seconds): 0 centred, -(size/2 - 1)/sr causal."""
        return (self.spec.size // 2 - self.spec.offset) / self.sample_rate

    @cached_property
    def floor(self) -> np.ndarray:
        """Frame-local power floor (quantile over the frame's bins) and absolute floor; causal."""
        relative = np.quantile(self.power, self.config.floor_quantile, axis=1)
        return np.maximum(relative, self.absolute_floor)

    @cached_property
    def absolute_floor(self) -> float:
        amplitude = 10 ** (self.config.absolute_floor_dbfs / 20)
        return (amplitude * self.window_sum / 2) ** 2

    @cached_property
    def snr_db(self) -> np.ndarray:
        with np.errstate(divide="ignore"):
            return 10 * np.log10(self.power / self.floor[:, None])

    def window_transform(self, offset_hz: np.ndarray, chirp_rate: np.ndarray | None = None) -> np.ndarray:
        """``W(nu, c)`` of this resolution's window (see :func:`window_response`)."""
        return window_response(self.window, self.sample_rate, offset_hz, chirp_rate, cosine=self.spec.window)

    @cached_property
    def flags(self) -> np.ndarray:
        """Reliability bit mask for every coefficient (0 = a measurement)."""
        config = self.config
        flags = np.zeros(self.X.shape, dtype=np.int64)
        flags |= np.where((self.snr_db < config.snr_db) | (self.power <= self.absolute_floor) | ~self._valid, BELOW_FLOOR, 0)
        with np.errstate(invalid="ignore"):
            outside = np.abs(self.frequency - self.frequencies[None, :]) > LOBE_HALF_WIDTH[self.spec.window] * self.bin_hz
            inconsistent = np.abs(self.frequency - self.frequency_lag) > config.if_tolerance_bins * self.bin_hz
            moving = (np.abs(self.time_shift - self.centre_offset)
                      > config.nonstationary_fraction * self.spec.size / self.sample_rate)
        flags |= np.where(outside | ~np.isfinite(self.frequency), OUTSIDE_LOBE, 0)
        # a real component at f has a mirror image at -f (and sr - f): when the distance 2f (or
        # 2 (sr/2 - f)) is under one main-lobe half width, the image's main lobe covers the component's
        # bins -- two components in one lobe, whatever the other resolutions show
        lobe_hz = LOBE_HALF_WIDTH[self.spec.window] * self.bin_hz
        with np.errstate(invalid="ignore"):
            mirrored = (2 * self.frequency < lobe_hz) | (2 * (self.sample_rate / 2 - self.frequency) < lobe_hz)
        flags |= np.where(mirrored, INTERFERENCE, 0)
        flags |= np.where(inconsistent, IF_INCONSISTENT, 0)
        flags |= np.where(moving, NONSTATIONARY, 0)
        truncated = (self.starts < self.record_start) | (self.starts - 1 < self.record_start)
        if self.full_record:
            truncated |= self.starts + self.spec.size > self.length
        flags |= np.where(truncated[:, None], TRUNCATED, 0)
        return flags

    # --------------------------------------------------------------------------------- peaks
    def peaks(self) -> Peaks:
        """Local maxima of the power above the floor: no fixed count, no fixed frequency list."""
        power = self.power
        inner = np.zeros(power.shape, dtype=bool)
        inner[:, 1:-1] = (power[:, 1:-1] > power[:, :-2]) & (power[:, 1:-1] >= power[:, 2:])
        candidate = inner & (self.snr_db >= self.config.snr_db) & (power > self.absolute_floor)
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
        flags |= np.where(~(collinearity <= self.config.interference_tolerance), INTERFERENCE, 0)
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
                     chirp, collinearity, flags)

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
            engine: SpectralEngine | None = None, identity=None) -> Analysis:
    """Multi-resolution analysis of one record (no information discarded; matrices are not written to disk)."""
    from time import perf_counter

    config = config or MeasureConfig()
    engine = engine or SpectralEngine("cpu", precision=config.precision)
    if engine.dtype != np.dtype(config.precision):
        raise ValueError("Engine precision differs from the measurement precision")
    resolutions, timings = [], {}
    for spec in config.specs(sample_rate):
        started = perf_counter()
        resolutions.append(Resolution(samples, sample_rate, spec, config, engine, identity=identity))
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
    if engine.dtype != np.dtype(config.precision):
        raise ValueError("Engine precision differs from the measurement precision")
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
