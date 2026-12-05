"""Incremental (sliding) DFT computed from samples, with verified anchors.

For frames that advance by a constant hop ``h`` the rectangular spectrum obeys,
for every bin ``k`` of an ``N``-point DFT,

    X_{t+1}[k] = e^{2 pi i k h / N} (X_t[k] + sum_{j<h} (x[p_t + N + j] - x[p_t + j]) e^{-2 pi i k j / N}),

an exact identity: ``h`` samples enter, ``h`` leave, and the frame origin moves
by ``h``. Anchored at a direct FFT ``X_a`` of frame ``a``, the frame ``a + s``
is

    X_{a+s}[k] = R_s[k] (X_a[k] + sum_{u<s} conj(R_u[k]) D_u[k]),  R_s[k] = e^{2 pi i (s h k mod N) / N},

with ``D_u = d_u @ E`` (``E[j, k] = e^{-2 pi i (j k mod N) / N}``, BLAS for
``h > 1``). Angles are reduced modulo ``N`` in integers, so the tables have no
phase drift.

Windows. A periodic generalized-cosine window (Hann, Hamming, Blackman,
Blackman-Harris, flat-top, rectangular) has a DFT with ``2M + 1`` nonzero bins:
``w[n] = sum_{|m|<=M} W[m] e^{2 pi i m n / N}``. Then exactly

    DFT(x w)[k] = sum_{|m|<=M} W[m] X[k - m],

where ``X[-j] = conj(X[j])`` and ``X[N - j] = conj(X[j])`` (real input). The
kernel is derived numerically from the very window the engine uses and is
accepted only if it reconstructs that window to rounding; other windows
(Bartlett) have no short kernel and use the direct FFT.

Verification. Runs are split into blocks of at most ``interval`` steps whose
endpoints are direct FFTs (shared by neighbouring blocks). Each block's
recurrence must reproduce the next anchor within ``64 eps max|X|``; a block
that does not is recomputed with direct FFTs. Anchor frames are always direct.
"""


from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

#: Largest kernel half-width searched for a generalized-cosine window.
MAX_KERNEL_HALF_WIDTH = 8
#: Check tolerance, in units of machine epsilon times the anchors' magnitude.
CHECK_FACTOR = 64
#: Bytes of one complex working array processed at once (kept cache-sized).
CHUNK_BYTES = 1 << 19


@dataclass(frozen=True)
class Kernel:
    """Frequency-domain window kernel: ``DFT(x w)[k] = sum_m weights[m] X[k - offsets[m]]``."""

    offsets: tuple[int, ...]
    weights: tuple[complex, ...]
    symmetric: bool  # even window: real weights with weights(m) == weights(-m)

    @property
    def taps(self) -> int:
        return len(self.offsets)

    @property
    def half_width(self) -> int:
        return max(abs(m) for m in self.offsets)

    @property
    def identity(self) -> bool:
        return self.offsets == (0,) and self.weights == (1.0,)


def window_kernel(window: np.ndarray) -> Kernel | None:
    """The short spectral kernel of ``window`` (a periodic generalized-cosine window), or None."""
    values = np.ascontiguousarray(window, dtype=np.float64)
    return _window_kernel(values.tobytes(), len(values))


@lru_cache(maxsize=64)
def _window_kernel(raw: bytes, size: int) -> Kernel | None:
    window = np.frombuffer(raw, dtype=np.float64)
    if size < 2 or not np.all(np.isfinite(window)):
        return None
    if np.all(window == 1.0):
        return Kernel((0,), (1.0,), True)
    half = min(MAX_KERNEL_HALF_WIDTH, (size - 2) // 4)
    coefficients = np.fft.fft(window) / size
    scale = float(np.max(np.abs(coefficients))) or 1.0
    offsets = np.arange(-half, half + 1)
    weights = coefficients[offsets % size]
    keep = np.abs(weights) > 1e-13 * scale
    offsets, weights = offsets[keep], weights[keep]
    if not len(offsets):
        return None
    eps = np.finfo(np.float64).eps
    even = np.max(np.abs(window - window[(-np.arange(size)) % size])) <= 4 * eps * float(np.max(np.abs(window)))
    if even and np.array_equal(offsets, -offsets[::-1]) and np.max(np.abs(weights.imag)) <= 1e-13 * scale:
        # Even window: the exact kernel is real and even; average the two rounding-level estimates.
        weights = ((weights.real + weights.real[::-1]) / 2).astype(complex)
    reconstructed = np.real(np.exp(2j * np.pi * (np.outer(np.arange(size), offsets) % size) / size) @ weights)
    if np.max(np.abs(reconstructed - window)) > 16 * eps * max(1.0, float(np.max(np.abs(window)))):
        return None
    symmetric = bool(even and np.all(weights.imag == 0) and np.array_equal(offsets, -offsets[::-1]))
    values = tuple(float(value.real) for value in weights) if symmetric else tuple(complex(value) for value in weights)
    return Kernel(tuple(int(m) for m in offsets), values, symmetric)


def _full(spectra, size, index):
    """Bin ``index`` (any integer) of the full DFT, from half spectra of real input."""
    index %= size
    bins = spectra.shape[1]
    return spectra[:, index] if index < bins else np.conjugate(spectra[:, size - index])


def apply_kernel(spectra: np.ndarray, size: int, kernel: Kernel, out: np.ndarray | None = None) -> np.ndarray:
    """Windowed half spectra from rectangular half spectra ``[frame, bin, channel]`` (rfft layout)."""
    if kernel.identity:
        if out is None:
            return spectra
        out[...] = spectra
        return out
    bins = spectra.shape[1]
    output = np.empty_like(spectra) if out is None else out
    real = spectra.real.dtype
    if kernel.symmetric:
        center = kernel.offsets.index(0)
        np.multiply(spectra, real.type(kernel.weights[center]), out=output)
        scratch = None
        for m, weight in zip(kernel.offsets[center + 1:], kernel.weights[center + 1:]):
            weight = real.type(weight)
            # Interior bins: X[k - m] + X[k + m] both inside the half spectrum.
            if bins > 2 * m:
                if scratch is None or scratch.shape[1] != bins - 2 * m:
                    scratch = np.empty((spectra.shape[0], bins - 2 * m, spectra.shape[2]), dtype=spectra.dtype)
                np.add(spectra[:, :bins - 2 * m], spectra[:, 2 * m:], out=scratch)
                scratch *= weight
                output[:, m:bins - m] += scratch
            # Edge bins use the conjugate-symmetric extension.
            for k in list(range(min(m, bins))) + list(range(max(m, bins - m), bins)):
                output[:, k] += weight * (_full(spectra, size, k - m) + _full(spectra, size, k + m))
    else:
        output[...] = 0
        for m, weight in zip(kernel.offsets, kernel.weights):
            lo, hi = max(0, m), min(bins, bins + m)  # k with 0 <= k - m < bins
            if hi > lo:
                output[:, lo:hi] += weight * spectra[:, lo - m:hi - m]
            for k in list(range(0, lo)) + list(range(hi, bins)):
                output[:, k] += weight * _full(spectra, size, k - m)
    output[:, 0].imag = 0
    if size % 2 == 0:
        output[:, -1].imag = 0
    return output


def _real_dtype(complex_dtype):
    return np.float32 if np.dtype(complex_dtype) == np.complex64 else np.float64


@lru_cache(maxsize=16)
def _tables(size: int, hop: int, steps: int, dtype: str):
    """``R_s`` for ``s = 0..steps``, its conjugate, and the entering-sample phases (hop > 1)."""
    bins = size // 2 + 1
    k = np.arange(bins, dtype=np.int64)
    angle = 2 * np.pi / size
    rotation = np.exp(1j * angle * (np.outer(np.arange(steps + 1, dtype=np.int64) * hop, k) % size)).astype(dtype)
    inverse = np.ascontiguousarray(rotation.conj())
    entering = None
    if hop > 1:
        phase = np.exp(-1j * angle * (np.outer(np.arange(hop, dtype=np.int64), k) % size))
        real = _real_dtype(dtype)
        entering = (np.ascontiguousarray(phase.real.astype(real)), np.ascontiguousarray(phase.imag.astype(real)))
        for array in entering:
            array.setflags(write=False)
    for array in (rotation, inverse):
        array.setflags(write=False)
    return rotation, inverse, entering


def _block_spectra(deltas, size, hop, width, out):
    """Write the rotated delta spectra ``conj(R_u) D_u`` of ``deltas`` ``[block, width, hop, channel]`` into ``out``."""
    _, inverse, entering = _tables(size, hop, width, out.dtype.str)
    blocks, _, _, channels = deltas.shape
    bins = size // 2 + 1
    if hop == 1:
        np.multiply(deltas[:, :, 0, None, :], inverse[None, :width, :, None], out=out)
        return out
    real, imag = entering
    flat = np.ascontiguousarray(deltas.transpose(0, 1, 3, 2)).reshape(-1, hop)
    values = np.empty((flat.shape[0], bins), dtype=out.dtype)
    values.real = flat @ real
    values.imag = flat @ imag
    np.multiply(values.reshape(blocks, width, channels, bins).transpose(0, 1, 3, 2), inverse[None, :width, :, None], out=out)
    return out


def incremental_run(segment: np.ndarray, size: int, hop: int, frames: int, interval: int, rfft, complex_dtype,
                    kernel: Kernel | None = None, taper: np.ndarray | None = None,
                    tolerance_factor: float = CHECK_FACTOR, out: np.ndarray | None = None):
    """Windowed spectra of ``frames`` frames starting every ``hop`` samples of ``segment``.

    ``segment`` holds ``(frames - 1) * hop + size`` samples ``[sample, channel]``
    (zeros outside the recording). ``kernel`` is the window's spectral kernel
    and ``taper`` its sample values (used for direct fallbacks); both default
    to the rectangular window. ``out`` (``[frames, bins, channels]``) receives
    the spectra in place. Returns ``(spectra, report)``.
    """
    if frames < 1 or not 0 < hop or size < 2 or segment.ndim != 2 or len(segment) < (frames - 1) * hop + size:
        raise ValueError("The segment must hold (frames - 1) * hop + size samples shaped [sample, channel]")
    kernel = kernel or Kernel((0,), (1.0,), True)
    channels = segment.shape[1]
    bins = size // 2 + 1
    steps = max(1, min(interval, frames - 1))
    anchors = np.unique(np.append(np.arange(0, frames, steps), frames - 1))
    reference = rfft(segment[(anchors * hop)[:, None] + np.arange(size)])
    real_dtype = _real_dtype(complex_dtype)
    eps, tiny = float(np.finfo(real_dtype).eps), float(np.finfo(real_dtype).tiny)
    output = np.empty((frames, bins, channels), dtype=complex_dtype) if out is None else out
    windowed_anchors = apply_kernel(reference, size, kernel)
    report = {"direct_frames": len(anchors), "checks": 0, "fallbacks": 0, "max_check_error": 0.0,
              "incremental_frames": 0}
    if frames < 2:
        output[anchors] = windowed_anchors
        return output, report
    magnitude = np.max(np.abs(reference), axis=(1, 2))
    rotation = _tables(size, hop, steps, np.dtype(complex_dtype).str)[0]
    failed = []
    scratch = None
    for group_start, group_stop in _block_groups(anchors):
        width = int(anchors[group_start + 1] - anchors[group_start])
        per_block = width * bins * channels * np.dtype(complex_dtype).itemsize
        chunk = max(1, CHUNK_BYTES // max(per_block, 1))
        for first in range(group_start, group_stop, chunk):
            last = min(group_stop, first + chunk)
            count = last - first
            origin = int(anchors[first])
            lo, hi = origin * hop, (origin + count * width) * hop
            leaving = segment[lo:hi].reshape(count, width, hop, channels)
            entering = segment[lo + size:hi + size].reshape(count, width, hop, channels)
            # Frames origin+1 .. origin+count*width (block ends included; anchors are rewritten below).
            target = output[origin + 1:origin + 1 + count * width].reshape(count, width, bins, channels)
            if kernel.identity:
                local = target
            else:
                if scratch is None or scratch.size < target.size:
                    scratch = np.empty(target.size, dtype=complex_dtype)
                local = scratch[:target.size].reshape(target.shape)
            _block_spectra(entering - leaving, size, hop, width, local)
            local[:, 0] += reference[first:last]  # folded into the running sum
            np.cumsum(local, axis=1, out=local)
            local *= rotation[None, 1:width + 1, :, None]
            ends = reference[first + 1:last + 1]
            error = np.max(np.abs(local[:, -1] - ends), axis=(1, 2))
            scale = np.maximum(np.maximum(magnitude[first:last], magnitude[first + 1:last + 1]), tiny)
            good = np.isfinite(error) & (error <= tolerance_factor * eps * scale)
            report["checks"] += count
            relative = error[np.isfinite(error)] / scale[np.isfinite(error)]
            if len(relative):
                report["max_check_error"] = max(report["max_check_error"], float(np.max(relative)))
            if not kernel.identity:
                apply_kernel(local.reshape(-1, bins, channels), size, kernel, out=target.reshape(-1, bins, channels))
            report["incremental_frames"] += int(np.count_nonzero(good)) * (width - 1)
            failed.extend(origin + index * width for index in np.flatnonzero(~good))
    if kernel.identity:
        # Real input: DC and (even size) Nyquist are real.
        output[:, 0].imag = 0
        if size % 2 == 0:
            output[:, -1].imag = 0
    output[anchors] = windowed_anchors
    report["fallbacks"] += len(failed)
    for start in failed:
        # One failed block at a time keeps the direct fallback within the block's memory.
        positions = np.arange(start + 1, start + width_of(anchors, start))
        if len(positions):
            frames_direct = segment[(positions * hop)[:, None] + np.arange(size)]
            if taper is not None:
                frames_direct = frames_direct * taper[None, :, None]
            output[positions] = rfft(frames_direct)
            report["direct_frames"] += len(positions)
    return output, report
    magnitude = np.max(np.abs(reference), axis=(1, 2))
    rotation = _tables(size, hop, steps, np.dtype(complex_dtype).str)[0]
    failed = []
    for group_start, group_stop in _block_groups(anchors):
        width = int(anchors[group_start + 1] - anchors[group_start])
        per_block = width * bins * channels * np.dtype(complex_dtype).itemsize
        chunk = max(1, CHUNK_BYTES // max(per_block, 1))
        for first in range(group_start, group_stop, chunk):
            last = min(group_stop, first + chunk)
            count = last - first
            origin = int(anchors[first])
            lo, hi = origin * hop, (origin + count * width) * hop
            leaving = segment[lo:hi].reshape(count, width, hop, channels)
            entering = segment[lo + size:hi + size].reshape(count, width, hop, channels)
            local = _block_spectra(entering - leaving, size, hop, width, complex_dtype)
            np.cumsum(local, axis=1, out=local)
            local += reference[first:last, None]
            local *= rotation[None, 1:width + 1, :, None]
            ends = reference[first + 1:last + 1]
            error = np.max(np.abs(local[:, -1] - ends), axis=(1, 2))
            scale = np.maximum(np.maximum(magnitude[first:last], magnitude[first + 1:last + 1]), tiny)
            good = np.isfinite(error) & (error <= tolerance_factor * eps * scale)
            report["checks"] += count
            relative = error[np.isfinite(error)] / scale[np.isfinite(error)]
            if len(relative):
                report["max_check_error"] = max(report["max_check_error"], float(np.max(relative)))
            if width > 1:
                if np.all(good):
                    target = output[origin + 1:origin + count * width + 1].reshape(count, width, bins, channels)
                    windowed = apply_kernel(local[:, :-1].reshape(-1, bins, channels), size, kernel)
                    target[:, :-1] = windowed.reshape(count, width - 1, bins, channels)
                else:
                    for index in np.flatnonzero(good):
                        start = origin + index * width
                        output[start + 1:start + width] = apply_kernel(local[index, :-1], size, kernel)
            report["incremental_frames"] += int(np.count_nonzero(good)) * (width - 1)
            failed.extend(origin + index * width for index in np.flatnonzero(~good))
    report["fallbacks"] += len(failed)
    for start in failed:
        # One failed block at a time keeps the direct fallback within the block's memory.
        positions = np.arange(start + 1, start + width_of(anchors, start))
        if len(positions):
            frames_direct = segment[(positions * hop)[:, None] + np.arange(size)]
            if taper is not None:
                frames_direct = frames_direct * taper[None, :, None]
            output[positions] = rfft(frames_direct)
            report["direct_frames"] += len(positions)
    return output, report


def width_of(anchors, start):
    index = int(np.searchsorted(anchors, start))
    return int(anchors[index + 1] - anchors[index])


def _block_groups(anchors):
    """Consecutive blocks with equal width, as ``(first, stop)`` index ranges into ``anchors``."""
    widths = np.diff(anchors)
    start = 0
    for index in range(1, len(widths) + 1):
        if index == len(widths) or widths[index] != widths[start]:
            yield start, index
            start = index


def uniform_runs(starts: np.ndarray):
    """Partition sorted ``starts`` greedily into runs ``(first, stop, hop)`` of constant spacing."""
    count = len(starts)
    gaps = np.diff(starts)
    runs, first = [], 0
    while first < count:
        if first == count - 1:
            runs.append((first, count, 0))
            break
        hop = gaps[first]
        changes = np.flatnonzero(gaps[first:] != hop)
        last = first + (int(changes[0]) if len(changes) else count - 1 - first)
        runs.append((first, last + 1, int(hop)))
        first = last + 1
    return runs
