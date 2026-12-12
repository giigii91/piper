"""Lossless complex Fourier storage and bounded, reusable spectral tiles."""

from __future__ import annotations

from collections import OrderedDict
from contextlib import nullcontext
from dataclasses import dataclass
from functools import cached_property, lru_cache
import hashlib
from itertools import chain, islice
import math
from time import perf_counter
from typing import Iterable, Iterator

import numpy as np
from scipy import fft, signal

from .hardware import FFTBackend, default_memory_limit, retry_batches
from .incremental import Kernel, incremental_run, uniform_runs, window_kernel
from .pipeline import pipelined_batches


WINDOWS = {
    "rectangular": "boxcar",
    "hann": "hann",
    "hamming": "hamming",
    "blackman": "blackman",
    "blackman-harris": "blackmanharris",
    "flat-top": "flattop",
    "nuttall": "nuttall",
    "bartlett": "bartlett",
}
INITIAL_SIZES = (2, 4, 8, 16, 32, 64, 80, 128, 160, 256, 320, 480, 512, 640, 960, 1024, 1920, 2048, 3840, 4096)


def window_sizes(
    minimum: int,
    maximum: int,
    strategy: str = "exhaustive",
    *,
    cursor: int = 0,
    priorities: dict[int, float] | None = None,
) -> Iterator[int]:
    """All lengths remain eligible. A cursor resumes a fixed strategy and priority map."""
    if minimum < 2 or maximum < minimum or not 0 <= cursor <= maximum - minimum + 1:
        raise ValueError("Invalid window range or cursor")
    if strategy == "exhaustive":
        return iter(range(minimum + cursor, maximum + 1))
    if strategy not in ("progressive", "adaptive"):
        raise ValueError("Unknown window strategy")
    ordered = [length for length in INITIAL_SIZES if minimum <= length <= maximum]
    if strategy == "adaptive":
        priority = {} if priorities is None else priorities
        if not all(math.isfinite(value) for value in priority.values()):
            raise ValueError("Window priorities must be finite")
        ranked = sorted((length for length in priority if minimum <= length <= maximum), key=lambda length: (-priority[length], length))
        ordered = list(dict.fromkeys(chain(ranked, ordered)))
    selected = set(ordered)
    order = chain(ordered, (length for length in range(minimum, maximum + 1) if length not in selected))
    return islice(order, cursor, None)


@dataclass(frozen=True)
class WindowSpec:
    size: int
    hop: int
    window: str = "rectangular"
    alignment: str = "centered"

    def __post_init__(self) -> None:
        aliases = {"boxcar": "rectangular", "blackmanharris": "blackman-harris", "flattop": "flat-top"}
        name = self.window.lower().replace("_", "-")
        name = aliases.get(name, name)
        if self.size < 2 or self.hop < 1:
            raise ValueError("Window size must be at least two samples and hop must be positive")
        if name not in WINDOWS:
            raise ValueError(f"Unknown window {self.window!r}")
        if self.alignment not in ("centered", "causal", "left"):
            raise ValueError("Alignment must be centered, causal or left")
        object.__setattr__(self, "window", name)

    @property
    def offset(self) -> int:
        if self.alignment == "centered":
            return self.size // 2
        if self.alignment == "causal":
            return self.size - 1
        return 0

    @property
    def overlap(self) -> int:
        return max(0, self.size - self.hop)


#: ``batched``: direct FFT of every frame (default, bit-identical to earlier versions).
#: ``sliding``: incremental DFT on every run of >= 3 equally spaced frames (windows with a short spectral kernel).
#: ``auto``: incremental only where a one-time measurement on this machine shows it is faster.
ALGORITHMS = ("batched", "sliding", "auto")
#: Shortest run the ``auto`` policy transforms incrementally.
AUTO_MIN_RUN = 16
#: Speedup the ``auto`` policy requires before choosing the incremental path.
AUTO_MIN_SPEEDUP = 1.1

_DECISIONS: dict = {}


def _segment(samples: np.ndarray, lower: int, upper: int, dtype: np.dtype) -> np.ndarray:
    """Samples ``[lower, upper)`` as ``dtype``, zero outside the recording (like the direct path)."""
    segment = np.zeros((upper - lower, samples.shape[1]), dtype=dtype)
    first, last = max(lower, 0), min(upper, len(samples))
    if last > first:
        segment[first - lower:last - lower] = samples[first:last]
    return segment


def gather_frames(samples: np.ndarray, starts: np.ndarray, size: int, taper: np.ndarray, dtype) -> np.ndarray:
    """Fused CPU frame builder: tapered frames ``[frame, sample, channel]`` with zeros outside the audio.

    One gather from a strided window view of the samples, then one taper
    multiply, instead of building an index array, a validity mask, clipping,
    gathering, casting and zeroing separately. The values (including the sign
    of zeros under negative taper coefficients) are those of the unfused
    builder; ``None`` is returned when padding would copy far more samples
    than the frames hold (sparse frames hanging over an edge).
    """
    dtype = np.dtype(dtype)
    count, channels = len(starts), samples.shape[1]
    if not count:
        return np.empty((0, size, channels), dtype=dtype)
    # min/max, not first/last: the frame positions need not be sorted.
    lower, upper = int(starts.min()), int(starts.max()) + size
    if lower >= 0 and upper <= len(samples):
        source = samples[lower:upper]
    else:
        if upper - lower > 4 * count * size + 4096:
            return None
        source = np.zeros((upper - lower, channels), dtype=samples.dtype)
        first, last = max(lower, 0), min(upper, len(samples))
        if last > first:
            source[first - lower:last - lower] = samples[first:last]
    windows = np.lib.stride_tricks.as_strided(
        source, shape=(len(source) - size + 1, size, channels),
        strides=(source.strides[0], source.strides[0], source.strides[1]), writeable=False)
    # Basic advanced indexing of the strided view: a fresh contiguous copy
    # (``np.take`` on such a view is an order of magnitude slower).
    frames = windows[starts - lower]
    if frames.dtype != dtype:
        frames = frames.astype(dtype)  # the same cast as the unfused builder
    frames *= taper[None, :, None]
    return frames


def _calibrated_decision(key, rfft, interval: int, kernel: Kernel) -> dict:
    """Measure, once per process and configuration, direct versus incremental on synthetic noise."""
    if key in _DECISIONS:
        return _DECISIONS[key]
    size, hop, _, precision, channels = key
    dtype = np.dtype(precision)
    complex_dtype = np.dtype(np.complex64 if dtype == np.float32 else np.complex128)
    frames = 4 * interval + 1
    rng = np.random.default_rng(size * 7919 + hop)
    segment = rng.standard_normal(((frames - 1) * hop + size, channels)).astype(dtype)
    taper = np.real(np.exp(2j * np.pi * (np.outer(np.arange(size), kernel.offsets) % size) / size)
                    @ np.asarray(kernel.weights)).astype(dtype)
    starts = np.arange(frames) * hop

    def direct():
        block = segment[starts[:, None] + np.arange(size)]
        block *= taper[None, :, None]
        return rfft(block)

    def incremental():
        return incremental_run(segment, size, hop, frames, interval, rfft, complex_dtype, kernel, taper)[0]

    timings = {"direct": [], "incremental": []}
    for _ in range(2):
        direct(), incremental()
    for _ in range(5):
        for name, function in (("direct", direct), ("incremental", incremental)):
            then = perf_counter()
            function()
            timings[name].append(perf_counter() - then)
    speedup = float(np.median(timings["direct"]) / max(np.median(timings["incremental"]), 1e-12))
    decision = {"incremental": speedup >= AUTO_MIN_SPEEDUP, "measured_speedup": speedup, "frames": frames}
    _DECISIONS[key] = decision
    return decision


@lru_cache(maxsize=64)
def _window(name: str, size: int, dtype: str) -> np.ndarray:
    values = signal.get_window(WINDOWS[name], size, fftbins=True).astype(dtype)
    values.setflags(write=False)
    return values


def window_values(spec: WindowSpec, dtype: str | np.dtype = "float64") -> np.ndarray:
    return _window(spec.window, spec.size, np.dtype(dtype).name)


def _samples_2d(samples: np.ndarray, xp=np) -> tuple[np.ndarray, bool]:
    samples = xp.asarray(samples)
    mono = samples.ndim == 1
    if mono:
        samples = samples[:, None]
    if samples.ndim != 2 or samples.shape[0] == 0 or samples.shape[1] == 0 or samples.dtype.kind not in "iuf":
        raise ValueError("Audio must be a nonempty real array shaped as [sample, channel]")
    return samples, mono


def _frequencies(size: int, sample_rate: int) -> np.ndarray:
    frequencies = fft.rfftfreq(size, d=1 / sample_rate)
    frequencies.setflags(write=False)
    return frequencies


@dataclass(frozen=True)
class SpectralAxes:
    anchors: np.ndarray
    starts: np.ndarray
    frequencies: np.ndarray
    sample_rate: int
    spec: WindowSpec

    @property
    def available_at(self) -> np.ndarray:
        """Latest sample required by each coefficient, before external stream buffering."""
        return self.starts + self.spec.size - 1

    @property
    def time_seconds(self) -> np.ndarray:
        return self.anchors / self.sample_rate

    def bin_for_frequency(self, frequency_hz: float, *, tolerance_hz: float | None = None) -> int:
        """Resolve a physical frequency on this grid or reject excessive mismatch."""
        if not math.isfinite(frequency_hz) or not 0 <= frequency_hz <= self.sample_rate / 2:
            raise ValueError("Frequency must lie in the sampled signal's Nyquist interval")
        if tolerance_hz is not None and (not math.isfinite(tolerance_hz) or tolerance_hz < 0):
            raise ValueError("Frequency tolerance must be finite and nonnegative")
        nearest = min(len(self.frequencies) - 1, round(frequency_hz * self.spec.size / self.sample_rate))
        if tolerance_hz is not None and abs(self.frequencies[nearest] - frequency_hz) > tolerance_hz:
            raise ValueError("The closest FFT bin falls outside the specified frequency tolerance")
        return nearest


@dataclass(frozen=True)
class FFTRecord:
    coefficients: np.ndarray
    sample_rate: int
    length: int
    mono_input: bool

    @property
    def frequencies(self) -> np.ndarray:
        return _frequencies(self.length, self.sample_rate)

    def ifft(self) -> np.ndarray:
        values = fft.irfft(self.coefficients, n=self.length, axis=0)
        return values[:, 0] if self.mono_input else values

    def full_spectrum(self) -> np.ndarray:
        stop = -1 if self.length % 2 == 0 else None
        return np.concatenate((self.coefficients, self.coefficients[1:stop][::-1].conj()), axis=0)


def forward_fft(samples: np.ndarray, sample_rate: int, precision: str = "float64") -> FFTRecord:
    samples, mono = _samples_2d(samples)
    if sample_rate < 1 or precision not in ("float32", "float64"):
        raise ValueError("Positive sample rate and float32 or float64 precision required")
    coefficients = fft.rfft(samples.astype(precision, copy=False), axis=0)
    coefficients.setflags(write=False)
    return FFTRecord(coefficients, sample_rate, len(samples), mono)


@dataclass(frozen=True)
class SpectralTensor:
    """A tile with dimensions frame, RFFT component, audio channel."""

    coefficients: np.ndarray
    axes: SpectralAxes
    signal_length: int
    mono_input: bool = False
    origin: int = 0

    @property
    def array_module(self):
        if not isinstance(self.coefficients, np.ndarray):
            import cupy

            return cupy
        return np

    def to_host(self) -> SpectralTensor:
        xp = self.array_module
        if xp is np:
            return self
        values = xp.asnumpy(self.coefficients)
        values.setflags(write=False)
        return SpectralTensor(values, self.axes, self.signal_length, self.mono_input, self.origin)

    @property
    def starts(self) -> np.ndarray:
        return self.axes.starts

    @property
    def positions(self) -> np.ndarray:
        return self.axes.starts

    @property
    def anchors(self) -> np.ndarray:
        return self.axes.anchors

    @property
    def frequencies(self) -> np.ndarray:
        return self.axes.frequencies

    @property
    def spec(self) -> WindowSpec:
        return self.axes.spec

    @property
    def metadata(self) -> dict:
        spec = self.axes.spec
        return {
            "sample_rate": self.axes.sample_rate,
            "signal_length": self.signal_length,
            "sample_origin": self.origin,
            "channels": self.coefficients.shape[-1],
            "window": spec.window,
            "window_convention": "periodic",
            "size": spec.size,
            "hop": spec.hop,
            "overlap": spec.overlap,
            "alignment": spec.alignment,
            "spectrum": "rfft",
            "dtype": str(self.coefficients.dtype),
            "positions_in_samples": self.starts,
            "frame_anchors_in_samples": self.anchors,
            "frequencies_hz": self.frequencies,
            "padding": "zero",
        }

    def full_spectrum(self) -> np.ndarray:
        stop = -1 if self.axes.spec.size % 2 == 0 else None
        xp = self.array_module
        with nullcontext() if xp is np else xp.cuda.Device(self.coefficients.device.id):
            return xp.concatenate((self.coefficients, self.coefficients[:, 1:stop][:, ::-1].conj()), axis=1)

    def istft(self, *, rows_per_block: int = 256) -> np.ndarray:
        """Inverse by windowed overlap-add divided by actual squared-window coverage."""
        return inverse_stft_blocks((self,), rows_per_block=rows_per_block)

    @cached_property
    def _time(self) -> np.ndarray:
        return self.array_module.asarray(self.axes.time_seconds[:, None, None])

    @cached_property
    def _time_delta(self) -> np.ndarray:
        return self.array_module.diff(self._time, axis=0)

    @cached_property
    def _amplitude(self) -> np.ndarray:
        return self.array_module.abs(self.coefficients)

    @cached_property
    def _phase_delta(self) -> np.ndarray:
        xp = self.array_module
        output = xp.full(self.coefficients.shape, np.nan, dtype=self.coefficients.real.dtype)
        delta = xp.diff(xp.angle(self.coefficients), axis=0)
        output[1:] = (delta + np.pi) % (2 * np.pi) - np.pi
        return output

    def _derivative(self, values: np.ndarray) -> np.ndarray:
        xp = self.array_module
        output = xp.full(values.shape, np.nan, dtype=np.result_type(values.dtype, self._time_delta.dtype))
        output[1:] = xp.diff(values, axis=0) / self._time_delta
        return output

    def _second_derivative(self, velocity: np.ndarray) -> np.ndarray:
        """AC-20 (L22): second divided difference on the actual anchors. ``velocity[i]`` is the secant slope over
        ``[t[i-1], t[i]]`` (the exact derivative at that interval's midpoint for a quadratic); two successive
        secants are ``(t[i] - t[i-2]) / 2`` apart (the distance between those midpoints), not the last step:
        ``a[i] = (v[i] - v[i-1]) / ((t[i] - t[i-2]) / 2)`` = 2 x the second divided difference, exactly 2a for
        ``A = a t^2 + b t + c`` on any grid. On a uniform grid the two half steps are equal and the value is the
        one of the former rule."""
        xp = self.array_module
        delta = self._time_delta
        output = xp.full(velocity.shape, np.nan, dtype=np.result_type(velocity.dtype, delta.dtype))
        if velocity.shape[0] >= 3:
            output[2:] = xp.diff(velocity[1:], axis=0) / (0.5 * (delta[1:] + delta[:-1]))
        return output

    def property(self, name: str, *, activity_threshold: float = 0.0) -> np.ndarray:
        """Full trajectories; undefined derivatives and unobserved event times are NaN.

        ``amplitude_velocity`` (and ``growth_rate`` / ``decay_rate``) at row i is the secant slope over the
        anchors ``[t[i-1], t[i]]``: an estimate at the midpoint of that interval, stored at row i.
        ``amplitude_acceleration`` at row i is the second divided difference over ``[t[i-2], t[i]]`` (AC-20:
        exact 2a for a quadratic amplitude on irregular anchors too), stored at row i; rows without enough
        anchors are NaN. Units: amplitude per second and per second squared.

        Phase-derived displacements lie within half the frame sampling rate of
        the nominal bin; longer frame intervals can alias true displacements.
        """
        xp = self.array_module
        with nullcontext() if xp is np else xp.cuda.Device(self.coefficients.device.id):
            return self._property(name, activity_threshold, xp)

    def _property(self, name, activity_threshold, xp):
        if name in ("complex", "coefficient"):
            return self.coefficients
        if name == "real":
            return self.coefficients.real
        if name in ("imag", "imaginary"):
            return self.coefficients.imag
        if name == "amplitude":
            return self._amplitude
        if name == "phase":
            return xp.angle(self.coefficients)
        if name in ("frequency", "nominal_frequency"):
            return xp.broadcast_to(xp.asarray(self.frequencies)[None, :, None], self.coefficients.shape)
        if name in ("time", "time_seconds"):
            return xp.broadcast_to(self._time, self.coefficients.shape)
        if name == "energy":
            return self._amplitude**2
        if name == "phase_delta":
            return self._phase_delta
        if name in ("amplitude_velocity", "amplitude_acceleration", "growth_rate", "decay_rate"):
            velocity = self._derivative(self._amplitude)
            if name == "amplitude_acceleration":
                return self._second_derivative(velocity)
            if name == "growth_rate":
                return xp.maximum(velocity, 0)
            if name == "decay_rate":
                return xp.maximum(-velocity, 0)
            return velocity
        if name in ("observed_frequency", "frequency_shift"):
            if not math.isfinite(activity_threshold) or activity_threshold < 0:
                raise ValueError("Activity threshold must be finite and nonnegative")
            nominal = xp.asarray(self.frequencies)[None, :, None]
            advance = self._phase_delta[1:] - 2 * np.pi * nominal * self._time_delta
            displacement = (advance + np.pi) % (2 * np.pi) - np.pi
            shift = xp.full(self.coefficients.shape, np.nan)
            valid = (self._amplitude[1:] > activity_threshold) & (self._amplitude[:-1] > activity_threshold)
            shift[1:] = xp.where(valid, displacement / (2 * np.pi * self._time_delta), np.nan)
            return shift + nominal if name == "observed_frequency" else shift
        if name not in ("active", "onset", "offset", "onset_time", "offset_time", "duration", "persistence"):
            raise KeyError(f"Unknown spectral property {name!r}")
        if not math.isfinite(activity_threshold) or activity_threshold < 0:
            raise ValueError("Activity threshold must be finite and nonnegative")
        active = self._amplitude > activity_threshold
        if name == "active":
            return active
        if not len(active):
            return active if name in ("onset", "offset") else active.astype(float)
        previous = xp.concatenate((xp.zeros_like(active[:1]), active[:-1]))
        onset = active & ~previous
        offset = ~active & previous
        if name == "onset":
            return onset
        if name == "offset":
            return offset
        if name == "persistence":
            return xp.cumsum(active, axis=0) / xp.arange(1, len(active) + 1)[:, None, None]
        events = offset if name == "offset_time" else onset
        latest = xp.where(events, self._time, -np.inf)
        if xp is np:
            latest = np.maximum.accumulate(latest, axis=0)
        else:
            stride = 1
            while stride < len(latest):
                latest[stride:] = xp.maximum(latest[stride:], latest[:-stride])
                stride *= 2
        if name == "duration":
            return xp.where(active, self._time - latest, 0.0)
        return xp.where(xp.isfinite(latest), latest, np.nan)


def inverse_stft_blocks(tiles: Iterable[SpectralTensor], *, rows_per_block: int = 256) -> np.ndarray:
    """Inverse one ordered time grid without materializing its complex coefficients."""
    if rows_per_block < 1:
        raise ValueError("rows_per_block must be positive")
    iterator = iter(tiles)
    first = next(iterator, None)
    if first is None:
        raise ValueError("At least one STFT tile is required")
    if first.array_module is not np:
        raise ValueError("Transfer tiles explicitly with to_host() for CPU inverse STFT")
    spec = first.axes.spec
    dtype = first.coefficients.real.dtype
    channels = first.coefficients.shape[2]
    values = np.zeros((first.signal_length, channels), dtype=dtype)
    squared_overlap = np.zeros(first.signal_length, dtype=dtype)
    window = window_values(spec, dtype)
    offsets = np.arange(spec.size)
    weights = window**2
    latest = None
    expected = (first.axes.sample_rate, spec, first.signal_length, first.origin, first.mono_input, channels, first.coefficients.dtype)
    for tile in chain((first,), iterator):
        actual = (tile.axes.sample_rate, tile.axes.spec, tile.signal_length, tile.origin, tile.mono_input, tile.coefficients.shape[2], tile.coefficients.dtype)
        if actual != expected or (len(tile.starts) and latest is not None and tile.starts[0] <= latest):
            raise ValueError("STFT tiles must be ordered and share the same signal, window and precision")
        for start in range(0, len(tile.starts), rows_per_block):
            stop = min(start + rows_per_block, len(tile.starts))
            indices = tile.starts[start:stop, None] - first.origin + offsets
            keep = (indices >= 0) & (indices < first.signal_length)
            frames = fft.irfft(tile.coefficients[start:stop], n=spec.size, axis=1)
            frames *= window[None, :, None]
            np.add.at(values, indices[keep], frames[keep])
            np.add.at(squared_overlap, indices[keep], np.broadcast_to(weights, keep.shape)[keep])
        if len(tile.starts):
            latest = tile.starts[-1]
    minimum = (np.finfo(dtype).eps * np.max(np.abs(window))) ** 2
    if np.any(squared_overlap <= minimum):
        raise ValueError("Window and selected frames do not cover every sample for inverse STFT (NOLA)")
    values /= squared_overlap[:, None]
    return values[:, 0] if first.mono_input else values


def _sample_digest(samples: np.ndarray) -> bytes:
    digest = hashlib.blake2b(digest_size=20)
    if samples.flags.c_contiguous:
        digest.update(memoryview(samples).cast("B"))
    else:
        for start in range(0, len(samples), 8192):
            digest.update(memoryview(np.ascontiguousarray(samples[start:start + 8192])).cast("B"))
    return digest.digest()


class SpectralEngine:
    """One read-only LRU for Fourier tiles shared across formulas and hop schedules."""

    def __init__(
        self,
        device: str = "auto",
        precision: str = "float64",
        max_memory: int | None = None,
        gpu_count: int | None = None,
        workers: int = 1,
        *,
        batch_rows: int = 256,
        cache_bytes: int | None = None,
        algorithm: str = "batched",
        incremental_check_interval: int = 64,
        pipeline: str | None = None,
    ):
        if precision not in ("float32", "float64"):
            raise ValueError("Use float32 or float64 Fourier precision")
        self.max_memory = default_memory_limit() if max_memory is None else int(max_memory)
        self.cache_limit = self.max_memory // 4 if cache_bytes is None else int(cache_bytes)
        if self.max_memory <= 0 or not 0 <= self.cache_limit <= self.max_memory // 2 or batch_rows < 1:
            raise ValueError("Invalid memory or FFT batch configuration")
        if algorithm not in ALGORITHMS or incremental_check_interval < 2:
            raise ValueError("Invalid Fourier algorithm or incremental check interval")
        self.dtype = np.dtype(precision)
        self.complex_dtype = np.dtype(np.complex64 if precision == "float32" else np.complex128)
        from .pipeline import mode as pipeline_mode
        self.backend = FFTBackend(device, workers=workers, gpu_count=gpu_count, pipeline=pipeline or pipeline_mode())
        self.batch_rows = batch_rows
        self.algorithm = algorithm
        self.incremental_check_interval = incremental_check_interval
        # (size, hop, taps, precision, channels) -> decision of the ``auto`` policy, for reports.
        self.incremental_decisions: dict = {}
        self._cache: OrderedDict = OrderedDict()
        self._cached_bytes = 0
        self.stats = {
            "fft_frames": 0, "fft_transforms": 0, "tiles": 0, "cache_hits": 0,
            "cache_misses": 0, "rows_reused": 0, "cache_bytes": 0, "oom_retries": 0,
            "incremental_frames": 0, "incremental_checks": 0, "incremental_fallbacks": 0,
            "incremental_max_check_error": 0.0, "direct_fft_frames": 0, "incremental_runs": 0,
            "resident_fft_frames": 0, "gpu_audio_upload_bytes": 0, "gpu_metadata_upload_bytes": 0,
            "gpu_frame_upload_bytes": 0, "gpu_coefficient_download_bytes": 0,
            "fft_host_seconds": 0.0, "pipelined_batches": 0,
        }

    def clear_cache(self) -> None:
        self._cache.clear()
        self._cached_bytes = self.stats["cache_bytes"] = 0

    @staticmethod
    def _frame_count(length: int, spec: WindowSpec) -> int:
        span = length - 1
        if spec.alignment == "centered":
            return 1 + (span + spec.hop - 1) // spec.hop
        return 1 + span // spec.hop

    def axes(self, samples: np.ndarray, sample_rate: int, spec: WindowSpec) -> SpectralAxes:
        array, _ = _samples_2d(samples)
        count = self._frame_count(len(array), spec)
        return self._axes(sample_rate, spec, np.arange(count, dtype=np.int64) * spec.hop)

    @staticmethod
    def _axes(sample_rate: int, spec: WindowSpec, anchors: np.ndarray) -> SpectralAxes:
        if sample_rate < 1:
            raise ValueError("Sample rate must be positive")
        anchors.setflags(write=False)
        starts = anchors - spec.offset
        starts.setflags(write=False)
        return SpectralAxes(anchors, starts, _frequencies(spec.size, sample_rate), sample_rate, spec)

    def stft(self, samples: np.ndarray, sample_rate: int, spec: WindowSpec, *, identity: object | None = None) -> SpectralTensor:
        array, _ = _samples_2d(samples)
        return self.block(samples, sample_rate, spec, 0, self._frame_count(len(array), spec), identity=identity)

    def reference(self, samples: np.ndarray, sample_rate: int, size: int = 512, *, identity: object | None = None) -> SpectralTensor:
        return self.stft(samples, sample_rate, WindowSpec(size, size, "rectangular", "left"), identity=identity)

    def rows(
        self, samples: np.ndarray, sample_rate: int, spec: WindowSpec, frame_indices: Iterable[int], *, identity: object | None = None,
    ) -> SpectralTensor:
        array, _ = _samples_2d(samples)
        indices = self._indices(frame_indices)
        if np.any(indices < 0) or np.any(indices >= self._frame_count(len(array), spec)):
            raise IndexError("STFT frame index outside the recording's logical frame grid")
        return self.at(samples, sample_rate, spec, indices * spec.hop, identity=identity)

    def block(
        self, samples: np.ndarray, sample_rate: int, spec: WindowSpec, start: int, stop: int, *, identity: object | None = None,
    ) -> SpectralTensor:
        array, _ = _samples_2d(samples)
        if not 0 <= start <= stop <= self._frame_count(len(array), spec):
            raise IndexError("STFT block outside the recording's logical frame grid")
        self._check_output(stop - start, spec, array.shape[1])
        anchors = np.arange(start, stop, dtype=np.int64) * spec.hop
        return self.at(samples, sample_rate, spec, anchors, identity=identity)

    def iter_blocks(
        self,
        samples: np.ndarray,
        sample_rate: int,
        spec: WindowSpec,
        *,
        rows_per_block: int | None = None,
        identity: object | None = None,
    ) -> Iterator[SpectralTensor]:
        array, _ = _samples_2d(samples)
        count = self._frame_count(len(array), spec)
        identity = _sample_digest(array) if identity is None else identity
        rows = self.batch_rows if rows_per_block is None else rows_per_block
        if rows < 1:
            raise ValueError("rows_per_block must be positive")
        rows = min(rows, max(1, (self.max_memory - self.cache_limit) // (2 * self._output_row_bytes(spec, array.shape[1]))))
        for start in range(0, count, rows):
            yield self.block(samples, sample_rate, spec, start, min(start + rows, count), identity=identity)

    def dual(
        self,
        samples: np.ndarray,
        sample_rate: int,
        size: int,
        window: str = "rectangular",
        fast_hop: int = 1,
        slow_ms: float = 30.0,
        identity: object | None = None,
        *,
        alignment: str = "centered",
    ) -> tuple[SpectralTensor, SpectralTensor]:
        array, _ = _samples_2d(samples)
        fast_spec, slow_spec = self._dual_specs(sample_rate, size, window, fast_hop, slow_ms, alignment)
        fast_count = self._frame_count(len(array), fast_spec)
        slow_count = self._frame_count(len(array), slow_spec)
        self._check_output(fast_count + slow_count, fast_spec, array.shape[1])
        identity = _sample_digest(array) if identity is None else identity
        fast = self.stft(samples, sample_rate, fast_spec, identity=identity)
        anchors = np.arange(slow_count, dtype=np.int64) * slow_spec.hop
        slow = self.at(samples, sample_rate, slow_spec, anchors, identity=identity, _reuse=fast)
        return fast, slow

    @staticmethod
    def _dual_specs(
        sample_rate: int, size: int, window: str, fast_hop: int, slow_ms: float, alignment: str,
    ) -> tuple[WindowSpec, WindowSpec]:
        if sample_rate < 1 or not math.isfinite(slow_ms) or slow_ms <= 0:
            raise ValueError("Sample rate and slow interval must be finite and positive")
        slow_hop = max(1, round(sample_rate * slow_ms / 1000))
        return WindowSpec(size, fast_hop, window, alignment), WindowSpec(size, slow_hop, window, alignment)

    def iter_dual_blocks(
        self,
        samples: np.ndarray,
        sample_rate: int,
        size: int,
        window: str = "rectangular",
        fast_hop: int = 1,
        slow_ms: float = 30.0,
        identity: object | None = None,
        *,
        alignment: str = "centered",
        rows_per_block: int | None = None,
    ) -> Iterator[tuple[SpectralTensor, SpectralTensor]]:
        """Run both grids over bounded time bands and compute their overlap only once."""
        array, _ = _samples_2d(samples)
        fast_spec, slow_spec = self._dual_specs(sample_rate, size, window, fast_hop, slow_ms, alignment)
        fast_count = self._frame_count(len(array), fast_spec)
        slow_count = self._frame_count(len(array), slow_spec)
        identity = _sample_digest(array) if identity is None else identity
        rows = self.batch_rows if rows_per_block is None else rows_per_block
        if rows < 1:
            raise ValueError("rows_per_block must be positive")
        rows = min(rows, max(1, (self.max_memory - self.cache_limit) // (4 * self._output_row_bytes(fast_spec, array.shape[1]))))
        span = rows * min(fast_spec.hop, slow_spec.hop)
        fast_index = slow_index = 0
        while fast_index < fast_count or slow_index < slow_count:
            next_fast = fast_index * fast_spec.hop if fast_index < fast_count else math.inf
            next_slow = slow_index * slow_spec.hop if slow_index < slow_count else math.inf
            stop = min(next_fast, next_slow) + span
            fast_end = min(fast_count, (stop + fast_spec.hop - 1) // fast_spec.hop)
            slow_end = min(slow_count, (stop + slow_spec.hop - 1) // slow_spec.hop)
            fast_anchors = np.arange(fast_index, fast_end, dtype=np.int64) * fast_spec.hop
            slow_anchors = np.arange(slow_index, slow_end, dtype=np.int64) * slow_spec.hop
            self._check_output(len(fast_anchors) + len(slow_anchors), fast_spec, array.shape[1])
            fast = self.at(samples, sample_rate, fast_spec, fast_anchors, identity=identity)
            slow = self.at(samples, sample_rate, slow_spec, slow_anchors, identity=identity, _reuse=fast)
            fast_index, slow_index = fast_end, slow_end
            yield fast, slow

    @staticmethod
    def _indices(values: Iterable[int]) -> np.ndarray:
        array = np.asarray(values if isinstance(values, (tuple, list, range, np.ndarray)) else list(values))
        if array.ndim != 1 or (len(array) and array.dtype.kind not in "iu"):
            raise ValueError("Frame positions must be a one-dimensional sequence of integer sample indices")
        array = array.astype(np.int64, copy=True)
        if np.any(array[1:] <= array[:-1]):
            raise ValueError("Frame positions must be strictly increasing")
        return array

    def _output_row_bytes(self, spec: WindowSpec, channels: int) -> int:
        return (spec.size // 2 + 1) * channels * self.complex_dtype.itemsize + 16

    def _check_output(self, rows: int, spec: WindowSpec, channels: int) -> int:
        output_bytes = rows * self._output_row_bytes(spec, channels)
        if output_bytes > (self.max_memory - self.cache_limit) // 2:
            raise MemoryError("Requested spectral result exceeds this engine's RAM budget. Use rows or iter_blocks.")
        return output_bytes

    def at(
        self,
        samples: np.ndarray,
        sample_rate: int,
        spec: WindowSpec,
        anchors: Iterable[int],
        *,
        identity: object | None = None,
        origin: int = 0,
        device_resident: bool = False,
        device_id: int | None = None,
        _reuse: SpectralTensor | None = None,
    ) -> SpectralTensor:
        """Transform specific absolute sample anchors using only the supplied audio range."""
        xp = self.backend.array_module(device_resident=device_resident)
        if xp is np and device_id is not None:
            raise ValueError("An explicit CUDA device requires device_resident=True on a CUDA backend")
        if xp is np:
            return self._at(samples, sample_rate, spec, anchors, identity, origin, xp, None, _reuse)
        selected = self.backend.resolve_device(device_id)
        with self.backend.context(selected):
            return self._at(samples, sample_rate, spec, anchors, identity, origin, xp, selected, _reuse)

    def to_device(self, samples, device_id=None):
        """Upload audio once for multiple resident FFT requests on one CUDA device."""
        xp = self.backend.array_module(device_resident=True)
        if xp is np:
            return np.asarray(samples)
        identifier = self.backend.resolve_device(device_id)
        with self.backend.context(identifier):
            if isinstance(samples, xp.ndarray):
                if samples.device.id != identifier:
                    raise ValueError("Place input samples on the selected CUDA device")
                return samples
            data = np.asarray(samples)
            available = self.backend.gpu_memory_bytes[self.backend.devices.index(identifier)]
            if data.nbytes > min(self.max_memory // 2, available // 3):
                raise MemoryError("Audio exceeds the device transfer budget. Use a smaller range with its causal history.")
            result = xp.asarray(data)
            self.stats["gpu_audio_upload_bytes"] += data.nbytes
            return result

    def _at(self, samples, sample_rate, spec, anchors, identity, origin, xp, device_id, reuse):
        if identity is None and (xp is np or not isinstance(samples, xp.ndarray)):
            identity = _sample_digest(_samples_2d(samples)[0])
        if device_id is not None:
            samples = self.to_device(samples, device_id)
        samples, mono = _samples_2d(samples, xp)
        axes = self._axes(sample_rate, spec, self._indices(anchors))
        shape = (len(axes.anchors), len(axes.frequencies), samples.shape[1])
        output_bytes = self._check_output(shape[0], spec, shape[2])
        if device_id is not None and output_bytes > self.backend.gpu_memory_bytes[self.backend.devices.index(device_id)] // 3:
            raise MemoryError("Spectral result exceeds the available device tile budget")
        base = (identity, samples.shape, samples.dtype.str, sample_rate, spec.size, spec.window,
                spec.alignment, int(origin), device_id)
        cache_key = None if identity is None else (base, hashlib.blake2b(axes.anchors.tobytes(), digest_size=16).digest())
        exact = self._cache.get(cache_key)
        self.stats["tiles"] += 1
        if exact is not None and np.array_equal(exact[0], axes.anchors):
            self._cache.move_to_end(cache_key)
            self.stats["cache_hits"] += 1
            self.stats["rows_reused"] += len(axes.anchors)
            return SpectralTensor(exact[1] if xp is np else exact[1].copy(), axes, len(samples), mono, origin)

        coefficients = xp.empty(shape, dtype=self.complex_dtype)
        missing = np.ones(shape[0], dtype=bool)
        preferred = [] if reuse is None else [(reuse.anchors, reuse.coefficients)]
        cached = [] if cache_key is None else [value for key, value in reversed(self._cache.items()) if key[0] == base]
        for old_anchors, old_coefficients in chain(preferred, cached):
            if not len(old_anchors) or not np.any(missing):
                continue
            indices = np.flatnonzero(missing)
            locations = np.minimum(np.searchsorted(old_anchors, axes.anchors[indices]), len(old_anchors) - 1)
            found = old_anchors[locations] == axes.anchors[indices]
            coefficients[self._upload_metadata(indices[found], xp)] = old_coefficients[self._upload_metadata(locations[found], xp)]
            missing[indices[found]] = False
        self.stats["rows_reused"] += int(len(missing) - np.count_nonzero(missing))
        if np.any(missing):
            self.stats["cache_misses"] += 1
            self._compute(samples, axes, origin, np.flatnonzero(missing), coefficients, output_bytes, xp, device_id)
        else:
            self.stats["cache_hits"] += 1
        if xp is np:
            coefficients.setflags(write=False)
        if cache_key is not None:
            self._save(cache_key, axes.anchors, coefficients, device_id)
        return SpectralTensor(coefficients, axes, len(samples), mono, origin)

    def _upload_metadata(self, values, xp):
        if xp is np:
            return values
        data = np.asarray(values)
        result = xp.asarray(data)
        self.stats["gpu_metadata_upload_bytes"] += data.nbytes
        return result

    def _compute(
        self, samples: np.ndarray, axes: SpectralAxes, origin: int, rows: np.ndarray, coefficients: np.ndarray, output_bytes: int,
        xp=np, device_id=None,
    ) -> None:
        kernel = self._incremental_kernel(axes.spec, xp, device_id)
        if kernel is not None:
            rows = self._compute_incremental(samples, axes, origin, rows, coefficients, output_bytes, kernel)
            if not len(rows):
                return
        self._compute_direct(samples, axes, origin, rows, coefficients, output_bytes, xp, device_id)

    def _incremental_kernel(self, spec: WindowSpec, xp, device_id):
        """The window's spectral kernel when the incremental path may be used here, else None."""
        if self.algorithm == "batched" or xp is not np or device_id is not None or self.backend.name != "cpu":
            return None
        return window_kernel(window_values(spec, "float64"))

    def _compute_incremental(self, samples, axes, origin, rows, coefficients, output_bytes, kernel) -> np.ndarray:
        """Transform the uniform runs of ``rows`` incrementally; return the rows left for direct FFTs."""
        spec = axes.spec
        size, channels = spec.size, samples.shape[1]
        positions = axes.starts[rows] - origin
        minimum = 3 if self.algorithm == "sliding" else AUTO_MIN_RUN
        bins = size // 2 + 1
        frame_bytes = bins * channels * self.complex_dtype.itemsize * 3 + size * self.dtype.itemsize
        budget = self.max_memory - self.cache_limit - output_bytes
        piece = max(self.incremental_check_interval + 1, budget // max(frame_bytes, 1) if budget > 0 else 0)
        taper = window_values(spec, self.dtype)
        remaining = []
        then = perf_counter()
        try:
            for first, stop, hop in uniform_runs(positions):
                # Too short, no overlap, a memory cap below one verified block, or (auto) not faster
                # here: these frames keep the direct FFT.
                if stop - first < minimum or not 0 < hop < size or budget < frame_bytes * (
                        self.incremental_check_interval + 1) or (
                        self.algorithm == "auto" and not self._incremental_pays(size, hop, kernel, channels)):
                    remaining.append(np.arange(first, stop))
                    continue
                for start in range(first, stop, piece):
                    end = min(stop, start + piece)
                    if end - start < 2:
                        remaining.append(np.arange(start, end))
                        continue
                    lower = int(positions[start])
                    segment = _segment(samples, lower, int(positions[end - 1]) + size, self.dtype)
                    first_row, last_row = int(rows[start]), int(rows[end - 1])
                    # Contiguous rows: the spectra are written straight into the result.
                    target = coefficients[first_row:last_row + 1] if last_row - first_row == end - start - 1 else None
                    values, report = incremental_run(segment, size, hop, end - start, self.incremental_check_interval,
                                                     self.backend.rfft, self.complex_dtype, kernel, taper, out=target)
                    if target is None:
                        coefficients[rows[start:end]] = values
                    frames = end - start
                    self.stats["fft_frames"] += frames
                    self.stats["fft_transforms"] += frames * channels
                    self.stats["direct_fft_frames"] += report["direct_frames"]
                    self.stats["incremental_frames"] += report["incremental_frames"]
                    self.stats["incremental_checks"] += report["checks"]
                    self.stats["incremental_fallbacks"] += report["fallbacks"]
                    self.stats["incremental_runs"] += 1
                    self.stats["incremental_max_check_error"] = max(self.stats["incremental_max_check_error"],
                                                                    report["max_check_error"])
        finally:
            self.stats["fft_host_seconds"] += perf_counter() - then
        return rows[np.concatenate(remaining)] if remaining else rows[:0]

    def _incremental_pays(self, size, hop, kernel, channels) -> bool:
        key = (size, hop, kernel.taps, self.dtype.name, channels)
        decision = _calibrated_decision(key, self.backend.rfft, self.incremental_check_interval, kernel)
        self.incremental_decisions[key] = decision
        return decision["incremental"]

    def _compute_direct(
        self, samples: np.ndarray, axes: SpectralAxes, origin: int, rows: np.ndarray, coefficients: np.ndarray, output_bytes: int,
        xp=np, device_id=None,
    ) -> None:
        spec = axes.spec
        taper = self._upload_metadata(window_values(spec, self.dtype), xp)
        offsets = xp.arange(spec.size)
        working_arrays = 6
        byte_estimate = spec.size * (20 + samples.shape[1] * (samples.dtype.itemsize + working_arrays * self.dtype.itemsize))
        working_budget = self.max_memory - self.cache_limit - output_bytes
        if device_id is not None:
            working_budget -= samples.nbytes
        if byte_estimate > working_budget:
            raise MemoryError("The configured memory cap cannot fit one FFT frame")
        overlap = None if device_id is not None else self.backend.overlap()
        # With a pipeline, ``depth`` batches coexist (one being built, the others in flight):
        # the memory cap is shared between them.
        in_flight = getattr(overlap, "depth", 2) if overlap is not None else 1
        batch_size = min(self.batch_rows, working_budget // (byte_estimate * in_flight))
        if batch_size < 1:
            overlap, batch_size = None, min(self.batch_rows, working_budget // byte_estimate)
        if overlap is not None and self.backend.devices:
            # Round-robin: a whole batch goes to one device, which holds two slots of it.
            device_budget = min(self.backend.gpu_memory_bytes) // 3
            batch_size = max(1, min(batch_size, device_budget // max(2 * byte_estimate, 1)))
        else:
            batch_size = self.backend.bounded_rows(batch_size, byte_estimate, device_id)

        def build(start: int, stop: int):
            if xp is np:
                frames = gather_frames(samples, axes.starts[rows[start:stop]] - origin, spec.size, taper, self.dtype)
                if frames is not None:
                    return frames
            indices = self._upload_metadata(axes.starts[rows[start:stop], None] - origin, xp) + offsets
            valid = (indices >= 0) & (indices < len(samples))
            xp.clip(indices, 0, len(samples) - 1, out=indices)
            frames = samples[indices].astype(self.dtype, copy=False)
            xp.copyto(frames, self.dtype.type(0), where=~valid[..., None])
            frames *= taper[None, :, None]
            return frames

        def compute(start: int, stop: int) -> np.ndarray:
            frames = build(start, stop)
            if device_id is not None:
                return self.backend.rfft_resident(frames)
            return self.backend.rfft(frames)

        def commit(start: int, stop: int, values: np.ndarray) -> None:
            coefficients[self._upload_metadata(rows[start:stop], xp)] = values
            frames = stop - start
            self.stats["fft_frames"] += frames
            self.stats["fft_transforms"] += frames * coefficients.shape[2]
            self.stats["direct_fft_frames"] += frames
            if device_id is not None:
                self.stats["resident_fft_frames"] += frames
            elif self.backend.devices:
                self.stats["gpu_frame_upload_bytes"] += frames * spec.size * coefficients.shape[2] * self.dtype.itemsize
                self.stats["gpu_coefficient_download_bytes"] += values.nbytes

        # Host frames, then a transform in flight while the next frames are built
        # (CUDA streams and pinned double buffers, or one CPU worker thread).
        # Same batches and transforms as the sequential loop: identical values.
        then = perf_counter()
        try:
            if overlap is None:
                self.stats["oom_retries"] += retry_batches(
                    len(rows), batch_size, compute, commit, oom_types=self.backend.oom_types,
                    release=self.backend.release,
                )
            else:
                def finish(token):
                    values = overlap.finish(token)
                    self.stats["pipelined_batches"] += 1
                    return values

                self.stats["oom_retries"] += pipelined_batches(
                    len(rows), batch_size, build, lambda start, stop, frames: overlap.launch(frames),
                    finish, commit, depth=getattr(overlap, "depth", 2), oom_types=self.backend.oom_types,
                    release=self.backend.release, drain=getattr(overlap, "drain", None),
                )
        finally:
            self.stats["fft_host_seconds"] += perf_counter() - then
            self.stats.update(self.backend.stats)

    def _save(self, key: tuple, anchors: np.ndarray, values: np.ndarray, device_id=None) -> None:
        tile_bytes = anchors.nbytes + values.nbytes
        if not tile_bytes or tile_bytes > self.cache_limit:
            return
        if device_id is not None:
            cap = self.backend.gpu_memory_bytes[self.backend.devices.index(device_id)] // 8
            device_keys = [old for old in self._cache if old[0][-1] == device_id]
            device_bytes = sum(self._cache[old][0].nbytes + self._cache[old][1].nbytes for old in device_keys)
            if tile_bytes > cap:
                return
            for old in device_keys:
                if device_bytes + tile_bytes <= cap:
                    break
                old_anchors, old_values = self._cache.pop(old)
                removed = old_anchors.nbytes + old_values.nbytes
                self._cached_bytes -= removed
                device_bytes -= removed
            try:
                values = values.copy()
            except self.backend.oom_types:
                self.stats["cache_bytes"] = self._cached_bytes
                return
        existing = self._cache.pop(key, None)
        if existing is not None:
            self._cached_bytes -= existing[0].nbytes + existing[1].nbytes
        while self._cache and (self._cached_bytes + tile_bytes > self.cache_limit or len(self._cache) >= 512):
            _, (old_anchors, old_values) = self._cache.popitem(last=False)
            self._cached_bytes -= old_anchors.nbytes + old_values.nbytes
        self._cache[key] = (anchors, values)
        self._cached_bytes += tile_bytes
        self.stats["cache_bytes"] = self._cached_bytes


def reconstruction_metrics(reference: np.ndarray, recovered: np.ndarray, pcm: np.ndarray | None = None,
                           pcm_bits: int | None = None) -> dict:
    """Error metrics; with ``pcm`` also exact integer recovery.

    ``pcm_bits=None`` compares in native integer units (``rint(recovered)``);
    otherwise ``recovered`` is in full-scale units and is mapped back with
    ``pcm_from_full_scale`` before the comparison.
    """
    reference = np.asarray(reference, dtype=np.float64)
    recovered = np.asarray(recovered, dtype=np.float64)
    if reference.shape != recovered.shape or not reference.size:
        raise ValueError("Reconstruction shapes must match and be nonempty")
    error = recovered - reference
    norm = float(np.linalg.norm(reference.ravel()))
    residual = float(np.linalg.norm(error.ravel()))
    integer_values = None if pcm is None else np.asarray(pcm).reshape(reference.shape)
    if integer_values is None:
        exact = None
    else:
        from .dataset import pcm_from_full_scale

        grid = np.rint(recovered) if pcm_bits is None else pcm_from_full_scale(recovered, pcm_bits)
        exact = bool(np.array_equal(grid, integer_values))
    logarithmic = None if not norm or not residual else 20 * (math.log10(norm) - math.log10(residual))
    return {
        "max_absolute_error": float(np.max(np.abs(error))),
        "mean_absolute_error": float(np.mean(np.abs(error))),
        "mean_signed_error": float(np.mean(error)),
        "rmse": math.sqrt(float(np.mean(error**2))),
        "relative_l2_error": residual / norm if norm else (None if residual else 0.0),
        "snr_db": logarithmic,
        "snr_status": "finite" if logarithmic is not None else ("positive_infinity" if norm else "undefined_zero_reference"),
        "integer_pcm_recovered_exactly_after_rounding": exact,
    }


def reconstruction_report(
    samples: np.ndarray,
    sample_rate: int,
    *,
    pcm: np.ndarray | None = None,
    size: int = 512,
    spec: WindowSpec | None = None,
    hop: int | None = None,
    window: str | None = None,
    max_memory: int | None = None,
    pcm_bits: int | None = None,
) -> dict:
    if spec is not None and (hop is not None or window is not None):
        raise ValueError("Set either a WindowSpec or its hop and window options")
    if spec is None and (hop is not None or window is not None):
        spec = WindowSpec(size, hop if hop is not None else max(1, size // 4), window or "rectangular")
    reports = {}
    for precision in ("float32", "float64"):
        engine = SpectralEngine("cpu", precision, max_memory=max_memory)
        whole = forward_fft(samples, sample_rate, precision)
        tile = engine.reference(samples, sample_rate, size) if spec is None else engine.stft(samples, sample_rate, spec)
        reports[precision] = {
            "fft_ifft": reconstruction_metrics(samples, whole.ifft(), pcm, pcm_bits),
            "stft_istft": reconstruction_metrics(samples, tile.istft(), pcm, pcm_bits),
            "fft_dtype": str(whole.coefficients.dtype),
            "stft_dtype": str(tile.coefficients.dtype),
        }
    return reports
