"""Etapa C (remedieri C2): descriptori de suprafață spectrală, regiuni distribuite, gradienți, curburi,
relații de energie, tranziente și relații între rezoluții -- pe un interval de timp, cu stări explicite și
cu intervalul acustic de dependență cunoscut.

Nothing here is specific to a phoneme: no fixed frequency list, no formants, no LPC/MFCC, no learned model.
Every descriptor is a measurement of the complex STFT surface of one resolution (``phonolab.measurement``),
of its peaks and of the tracks of ``phonolab.tracking``, over a set of frames selected by *physical time*.

Units
-----
Energies are mean squares of the signal (full scale = 1): the one-sided Parseval sum
``E = (|X_0|^2 + 2 sum_{0<k<N/2} |X_k|^2 + |X_{N/2}|^2) / (N sum w^2)`` (:func:`bin_weights`). A stationary
sinusoid of amplitude ``A`` has ``E = A^2 / 2`` at every resolution and every window (up to the leakage
of the window, known in closed form). The per-frame artifact floor of the measurement (format +
precision, ``Resolution.artifact_floor``, C6: it replaces the universal -100 dBFS floor) is, as the
amplitude ``A_f`` of a sinusoid whose bin reaches it, ``E_f = A_f^2 / 2`` in these units
(:func:`floor_energy`, one value per frame); the raw per-bin floor is only compared with raw ``|X_k|^2``.

States
------
* ``PRESENT`` - measured, the value is finite;
* ``ABSENT`` - the structure is not there *and* the measurement could have shown it: every selected frame
  is above the floor and every candidate that could hide it is clean (see each rule below); value NaN;
* ``UNMEASURABLE`` - the information does not allow a decision (too few frames, a frame below the floor,
  flagged peaks that may hide a structure, missing frames, an interval shorter than the window);
* ``EXCLUDED`` - a declared rule excluded the row or value (e.g. a segment not verified in its source).
NaN, near-zero amplitudes, unresolved components and missing data never become ``ABSENT``.

Modes and dependency
--------------------
* ``internal`` (dependency ``INTERNAL``) - :func:`phonolab.measurement.analyze_interior` of the interval's
  samples only: every frame, its lag sample, every track, fit, flag, transient and region use samples of
  the interval only; the result is a function of the interval's samples (position and context duration
  do not matter). :func:`interval_descriptors` refuses ``internal`` on any other analysis.
* ``isolated`` (``INTERIOR_ZERO_PADDED``) - the interval analysed alone with its edge frames zero padded:
  only the interval's samples, plus the *assumption* that the outside is silent.
* ``context`` (``CONTEXT_DEPENDENT``) - the whole recording analysed and described once; frames whose window
  centre lies inside the interval; windows, lag samples, tracks, fits, flags, transients read the
  neighbours. Available as context properties; never used as internal properties.

Cross-resolution relations compare resolutions at the same physical time (window centre, matched within
half the longer hop), on the frames both resolutions measure; never by frame index.
"""

from __future__ import annotations

import math

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from .measurement import LOBE_HALF_WIDTH, TRUNCATED, Analysis, Resolution, cosine_window_response
from .tracking import confirmed_mask, local_valid, region_frame

ABSENT, PRESENT, UNMEASURABLE, EXCLUDED = 0, 1, 2, 3
STATE_NAMES = {ABSENT: "ABSENT", PRESENT: "PRESENT", UNMEASURABLE: "UNMEASURABLE", EXCLUDED: "EXCLUDED"}
#: a trajectory is "long" with a run of at least this many consecutive clean (and mixture-checked) points
#: inside the interval -- consecutive frames, no gap, no flagged / UNRESOLVED / unchecked point in between
LONG_TRACK_POINTS = 5
MODES = ("internal", "context", "isolated")
DEPENDENCY = {"internal": "INTERNAL", "isolated": "INTERIOR_ZERO_PADDED", "context": "CONTEXT_DEPENDENT"}
#: octave band edges (Hz) for the relative-energy relations (generic, not phoneme specific)
OCTAVE_EDGES = (0.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)
SURFACES_REVISION = "C7"

#: name -> (minimal number of frames, units, family)
SURFACE_CATALOGUE = {
    "alive_fraction": (1, "fraction", "coverage"),
    "energy_db": (1, "dB re full-scale mean square", "energy"),
    "centroid_hz": (1, "Hz", "spectral shape"), "spread_hz": (1, "Hz", "spectral shape"),
    "skewness": (1, "1", "spectral shape"), "kurtosis": (1, "1", "spectral shape"),
    "entropy": (1, "1 (normalised)", "spectral shape"), "flatness": (1, "1", "spectral shape"),
    "spectral_slope_db_per_octave": (1, "dB/octave", "spectral shape"),
    **{f"band{index}_rel_db": (1, "dB re interval energy", "band energy") for index in range(len(OCTAVE_EDGES) - 1)},
    "spectral_gradient_db_per_khz": (1, "dB/kHz", "spectral derivative"),
    "spectral_curvature_db_per_khz2": (1, "dB/kHz^2", "spectral derivative"),
    "energy_slope_db_per_s": (3, "dB/s", "temporal derivative"),
    "centroid_slope_hz_per_s": (3, "Hz/s", "temporal derivative"),
    "energy_curvature_db_per_s2": (5, "dB/s^2", "temporal derivative"),
    "surface_mixed_db_per_s_khz": (3, "dB/(s kHz)", "surface derivative"),
    "surface_saddle_fraction": (3, "fraction", "surface derivative"),
    "flux_db": (2, "dB per frame step", "temporal derivative"),
    "energy_displacement_hz_per_ms": (2, "Hz/ms", "temporal derivative"),
    "centroid_drift_hz_per_ms": (2, "Hz/ms", "temporal derivative"),
    "regions_per_frame": (1, "count/frame", "regions"), "region_energy_fraction": (1, "fraction", "regions"),
    "region_change_per_ms": (2, "count/ms", "regions"), "region_bandwidth_hz": (1, "Hz", "regions"),
    "peaks_per_frame": (1, "count/frame", "peaks"), "peak_energy_fraction": (1, "fraction", "peaks"),
    "peak_frame_coverage": (1, "fraction", "peaks"), "excluded_peak_fraction": (1, "fraction", "peaks"),
    "tracks": (1, "count", "tracks"), "long_tracks": (LONG_TRACK_POINTS, "count", "tracks"),
    "track_slope_abs_hz_per_s": (3, "Hz/s", "tracks"), "track_ratio": (1, "1", "tracks"),
    "track_level_difference_db": (1, "dB", "tracks"), "track_energy_fraction": (1, "fraction", "tracks"),
    "track_frame_coverage": (1, "fraction", "tracks"),
    "clean_track_points": (1, "count", "track continuity"),
    "max_consecutive_clean_points": (1, "count", "track continuity"),
    "clean_track_duration_ms": (1, "ms", "track continuity"),
    "max_continuous_duration_ms": (1, "ms", "track continuity"),
    "track_interruptions": (2, "count", "track continuity"),
    "interruption_duration_ms": (2, "ms", "track continuity"),
    "track_coverage": (1, "fraction", "track continuity"),
    "unresolved_check_coverage": (1, "fraction", "tracks"),
    # valid local track points (researchable) that the longer resolutions do not confirm as one individual
    # component (UNRESOLVED / AMBIGUOUS / unchecked): evidence, reported instead of silently dropped (C7)
    "unconfirmed_track_points": (1, "count", "tracks"),
    "transients": (1, "count", "transients"), "transient_coverage": (1, "fraction", "transients"),
}
SURFACE_DESCRIPTORS = {name: item[0] for name, item in SURFACE_CATALOGUE.items()}
CROSS_CATALOGUE = {
    "energy_change_db": "dB", "centroid_change_hz": "Hz", "slope_change_db_per_octave": "dB/octave",
    "energy_slope_change_db_per_s": "dB/s", "energy_curvature_change_db_per_s2": "dB/s^2",
    "track_count_change": "count", "peak_persistence": "fraction", "peak_persistence_coverage": "fraction",
    "peak_persistence_excluded": "count", "peak_persist_confirmed": "fraction", "peak_absence_confirmed": "fraction",
    "clean_peak_persistence": "fraction", "flux_ratio_log": "1",
}
CROSS_DESCRIPTORS = tuple(CROSS_CATALOGUE)
SUPPORT_FIELDS = ("frames", "alive_frames", "dependency_start_s", "dependency_stop_s", "history_start_s",
                  "history_stop_s")
CROSS_SUPPORT_FIELDS = ("matched_frames", "matched_start_s", "matched_stop_s")


@dataclass
class Measured:
    """Descriptor values (NaN unless PRESENT) and their states, aligned with ``names``."""

    names: list[str]
    values: np.ndarray
    states: np.ndarray
    support: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {name: (STATE_NAMES[int(state)], float(value)) for name, value, state in
                zip(self.names, self.values, self.states)}

    def get(self, name: str) -> tuple[int, float]:
        index = self.names.index(name)
        return int(self.states[index]), float(self.values[index])


@dataclass
class IntervalMeasures:
    """Flat descriptors of one interval (``mode:res<ms>:<name>``, ``mode:x<ms>-<ms>:<relation>``) and their
    support (frames, alive frames, acoustic dependency interval and history interval in seconds relative
    to the interval start, matched frames of every relation)."""

    names: list[str]
    values: np.ndarray
    states: np.ndarray
    support_names: list[str]
    support: np.ndarray

    def get(self, name: str) -> tuple[int, float]:
        index = self.names.index(name)
        return int(self.states[index]), float(self.values[index])

    def supported(self, name: str) -> float:
        return float(self.support[self.support_names.index(name)])


# ----------------------------------------------------------------------------------------- units

def bin_weights(size: int, bins: int) -> np.ndarray:
    """One-sided Parseval weights of the rfft bins: 1 for DC and (even ``size``) Nyquist, 2 otherwise."""
    weights = np.full(bins, 2.0)
    weights[0] = 1.0
    if size % 2 == 0:
        weights[-1] = 1.0
    return weights


def energy_spectrum(resolution: Resolution, frames: np.ndarray) -> np.ndarray:
    """Per-bin energy (mean-square units) of ``frames``: rows sum to the frame's windowed mean square."""
    size = resolution.spec.size
    scale = bin_weights(size, len(resolution.frequencies)) / (size * float(np.sum(resolution.window ** 2)))
    return resolution.power[frames] * scale[None, :]


def floor_energy(resolution: Resolution, frames: np.ndarray | None = None) -> np.ndarray:
    """Per frame (``frames``, default all): energy ``A_f^2 / 2`` of a sinusoid whose bin is at the frame's
    artifact floor (format + precision; the same units as :func:`energy_spectrum`)."""
    floor = np.asarray(resolution.artifact_floor, dtype=np.float64)
    if frames is not None:
        floor = floor[np.asarray(frames, dtype=np.int64)]
    amplitude = 2 * np.sqrt(floor) / resolution.window_sum
    return amplitude ** 2 / 2


def band_floor_energy(resolution: Resolution, frames: np.ndarray, band: np.ndarray) -> np.ndarray:
    """INT-06 (L19): per frame of ``frames``, the largest energy (units of :func:`energy_spectrum`) that the errors
    admitted for the frame can put into the bins ``band`` -- a deterministic bound, with no assumption on how the
    error is spread over the bins.

    With ``e[n]`` the error of the analysed samples (``|e[n]| <= b``, ``b`` = :attr:`Resolution.sample_error_bound`)
    and ``E_k = sum_n w[n] e[n] exp(-i 2 pi k n / N)``, the band receives ``sum_{k in B} c_k |E_k|^2 / (N sum w^2)``
    (``c_k`` the one-sided Parseval weights, :func:`bin_weights`). Two bounds hold for every such ``e``:

    * Parseval: ``sum_{k=0}^{N/2} c_k |E_k|^2 = N sum_n w[n]^2 e[n]^2 <= N b^2 sum w^2`` -- the whole windowed
      mean square of the error, ``b^2``, may lie in one band (an error coherent with a sinusoid of the band);
    * per bin (AC-01): ``|E_k| <= b sum |w|``, so the band receives at most ``(b sum |w|)^2 C_B / (N sum w^2)``,
      ``C_B = sum_{k in B} c_k`` (smaller only when ``C_B < N sum w^2 / (sum |w|)^2``: for Hann, a lone DC or
      Nyquist bin).

    The rounding of the computed transform is bounded by the precision bound ``P`` of the frame
    (:attr:`Resolution.precision_floor` ``= P^2``, a bound of the norm of the whole error vector): at most
    ``2 P^2`` (one-sided weights) or ``P^2 C_B`` in the band. The two errors add in the weighted norm (triangle
    inequality), so the bound is ``(min(b sqrt(N sum w^2), b sum |w| sqrt(C_B)) + min(sqrt(2) P, P sqrt(C_B)))^2
    / (N sum w^2)``. It replaces the uniform share ``F m / K`` of the frame's sinusoid floor, which assumed the
    error spread evenly over the ``K`` bins; the dither that would justify a stochastic share is never proven
    (:data:`phonolab.measurement.DITHER_STATUS`)."""
    frames = np.asarray(frames, dtype=np.int64)
    size = resolution.spec.size
    window = np.asarray(resolution.window, dtype=np.float64)
    norm = size * float(np.sum(window ** 2))
    weight = float(bin_weights(size, len(resolution.frequencies))[np.asarray(band, dtype=bool)].sum())
    b = np.asarray(resolution.sample_error_bound, dtype=np.float64)[frames]
    precision = np.sqrt(np.asarray(resolution.precision_floor, dtype=np.float64)[frames])
    l1 = float(np.sum(np.abs(window)))
    fmt = np.minimum(b * math.sqrt(norm), b * l1 * math.sqrt(weight))
    computation = np.minimum(math.sqrt(2.0) * precision, precision * math.sqrt(weight))
    return (fmt + computation) ** 2 / norm


@lru_cache(maxsize=64)
def leakage_kernel(window: str, size: int) -> np.ndarray:
    """``rho[d]``: the largest ratio between the energy a single component puts into a bin ``d`` bins away and
    the energy it puts into its own nearest bin, over every component frequency (offset in [-1/2, 1/2] of a
    bin), from the closed-form window transform (``rho[0] = 1``). Energy in bin ``j`` can explain at most
    ``e_j rho[|i - j|]`` in bin ``i``."""
    rate = float(size)                                    # 1 Hz per bin
    offsets = np.linspace(-0.5, 0.5, 21)
    own = np.abs(cosine_window_response(window, size, rate, offsets)) ** 2
    distance = np.arange(size // 2 + 1, dtype=np.float64)
    away = np.abs(cosine_window_response(window, size, rate, distance[:, None] + offsets[None, :])) ** 2
    return np.minimum(1.0, np.max(away / own[None, :], axis=1))


def band_leakage(energy: np.ndarray, band: np.ndarray, kernel: np.ndarray) -> float:
    """Upper bound of the energy the bins outside ``band`` can put into the band bins (:func:`leakage_kernel`)."""
    outside = np.where(band, 0.0, energy)
    bins = np.flatnonzero(band)
    length = len(energy)
    distance = np.abs(bins[:, None] - np.arange(length)[None, :])
    weights = kernel[np.minimum(distance, len(kernel) - 1)]
    return float(np.sum(weights @ outside))


# ----------------------------------------------------------------------------------------- frames

def frame_centres(resolution: Resolution) -> np.ndarray:
    """Physical time (s) of every frame: the centre of its window (anchor-independent)."""
    spec = resolution.spec
    return (resolution.anchors - spec.offset + spec.size // 2) / resolution.sample_rate


def frame_centre_samples(resolution: Resolution) -> np.ndarray:
    spec = resolution.spec
    return resolution.anchors - spec.offset + spec.size // 2


def select_frames(resolution: Resolution, start_s: float, end_s: float, mode: str) -> np.ndarray:
    """Frames of ``resolution`` that measure the interval in ``mode`` (see the module docstring)."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    rate, size = resolution.sample_rate, resolution.spec.size
    first = resolution.anchors - resolution.spec.offset          # first sample of the window
    centres = frame_centres(resolution)
    if mode == "internal":
        start, stop = int(round(start_s * rate)), int(round(end_s * rate))
        inside = (first - 1 >= start) & (first + size <= stop)    # window and lag sample inside
    else:
        inside = (centres >= start_s - 1e-12) & (centres < end_s - 1e-12)
    if mode == "context":
        # frames that would read zeros outside the record are never used as audio of the context
        inside &= (first - 1 >= resolution.record_start) & (first + size <= resolution.record_stop)
    return np.flatnonzero(inside)


def _consecutive(resolution: Resolution, frames: np.ndarray) -> np.ndarray:
    """``True`` for each pair (frames[i], frames[i+1]) one hop apart (no missing frame between them)."""
    anchors = resolution.anchors[frames]
    return np.diff(anchors) == resolution.spec.hop


# ----------------------------------------------------------------------------------------- pure surface math

def _moments(frequencies: np.ndarray, weights: np.ndarray) -> tuple[float, float, float, float]:
    total = weights.sum()
    p = weights / total
    centroid = float(p @ frequencies)
    deviation = frequencies - centroid
    spread = float(np.sqrt(p @ deviation ** 2))
    if spread <= 0:
        return centroid, 0.0, np.nan, np.nan
    return centroid, spread, float(p @ deviation ** 3) / spread ** 3, float(p @ deviation ** 4) / spread ** 4


def _wasserstein_rows(frequencies: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """W1 distance (Hz) between normalised spectra, row by row, on the same frequency grid."""
    ca = np.cumsum(a / a.sum(axis=1, keepdims=True), axis=1)
    cb = np.cumsum(b / b.sum(axis=1, keepdims=True), axis=1)
    step = np.diff(frequencies, append=frequencies[-1])
    return np.sum(np.abs(ca - cb) * step[None, :], axis=1)


def _masked_slopes(x: np.ndarray, y: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Least-squares slope of ``y`` on ``x`` per row over the masked columns (NaN with < 3 columns)."""
    count = mask.sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        xm = np.where(mask, x[None, :], 0).sum(axis=1) / count
        ym = np.where(mask, y, 0).sum(axis=1) / count
        dx = np.where(mask, x[None, :] - xm[:, None], 0)
        dy = np.where(mask, y - ym[:, None], 0)
        slope = (dx * dy).sum(axis=1) / (dx ** 2).sum(axis=1)
    return np.where(count >= 3, slope, np.nan)


def spectral_shape(mean_energy: np.ndarray, mean_power: np.ndarray, frequencies: np.ndarray, *,
                   artifact_floor: float, floor_e: float, bin_hz: float, window: str, size: int) -> dict:
    """Shape descriptors of one mean energy spectrum (pure function of the spectrum; see module units).

    ``mean_power``: the same spectrum in raw ``|X|^2`` (compared with the raw per-bin ``artifact_floor``,
    the mean of the frames' format + precision floors: the mean of the frames' artifacts is under it);
    ``floor_e``: the same floor in energy units. Returns ``name -> (state, value)``."""
    out: dict[str, tuple[int, float]] = {}
    total = float(mean_energy.sum())
    if not total > floor_e:
        return out
    out["energy_db"] = (PRESENT, 10 * np.log10(total))
    centroid, spread, skewness, kurtosis = _moments(frequencies, mean_energy)
    for name, value in (("centroid_hz", centroid), ("spread_hz", spread), ("skewness", skewness), ("kurtosis", kurtosis)):
        if np.isfinite(value):
            out[name] = (PRESENT, float(value))
    p = mean_energy / total
    nonzero = p > 0
    out["entropy"] = (PRESENT, float(-(p[nonzero] * np.log(p[nonzero])).sum() / np.log(len(p))))
    # bins above the raw floor: the only levels that are measurements (no clamped / artificial values)
    measurable = mean_power > artifact_floor
    level = np.full(len(mean_energy), np.nan)
    level[measurable] = 10 * np.log10(mean_energy[measurable])
    if measurable.sum() >= 2:
        values = mean_energy[measurable]
        out["flatness"] = (PRESENT, float(np.exp(np.mean(np.log(values))) / np.mean(values)))
    positive = measurable & (frequencies > 0)
    if positive.sum() >= 3:
        out["spectral_slope_db_per_octave"] = (PRESENT, float(np.polyfit(np.log2(frequencies[positive]), level[positive], 1)[0]))
    bin_khz = bin_hz / 1000
    pairs = measurable[1:] & measurable[:-1]
    if pairs.any():
        out["spectral_gradient_db_per_khz"] = (PRESENT, float(np.mean(np.abs(np.diff(level)[pairs])) / bin_khz))
    triples = measurable[2:] & measurable[1:-1] & measurable[:-2]
    if triples.any():
        out["spectral_curvature_db_per_khz2"] = (PRESENT, float(np.mean(np.diff(level, 2)[triples]) / bin_khz ** 2))
    # octave bands. A band narrower than the main lobe (2 half widths) cannot be separated from its
    # neighbours at this resolution: UNMEASURABLE. Otherwise PRESENT above both the floor and the largest
    # energy the bins outside can leak into it (:func:`band_leakage`); ABSENT below the floor (the band then
    # holds less than one floor-level sinusoid, leakage included); in between UNMEASURABLE (could be leakage)
    kernel = leakage_kernel(window, size)
    lobe_hz = 2 * LOBE_HALF_WIDTH[window] * bin_hz
    nyquist = frequencies[-1]
    for index in range(len(OCTAVE_EDGES) - 1):
        band = (frequencies >= OCTAVE_EDGES[index]) & (frequencies < OCTAVE_EDGES[index + 1])
        if not band.any():
            continue
        name = f"band{index}_rel_db"
        width = min(OCTAVE_EDGES[index + 1], nyquist) - OCTAVE_EDGES[index]
        if width < lobe_hz:
            out[name] = (UNMEASURABLE, np.nan)
            continue
        energy = float(mean_energy[band].sum())
        if energy <= floor_e:
            out[name] = (ABSENT, np.nan)
        elif energy > band_leakage(mean_energy, band, kernel):
            out[name] = (PRESENT, float(10 * np.log10(energy / total)))
        else:
            out[name] = (UNMEASURABLE, np.nan)
    return out


def temporal_derivatives(energy: np.ndarray, power: np.ndarray, centres: np.ndarray, consecutive: np.ndarray,
                         alive: np.ndarray, frequencies: np.ndarray, *, artifact_floor, bin_hz: float) -> dict:
    """Temporal, mixed and surface derivatives of the frames of one interval (pure function).

    ``energy``/``power``: per-bin energy and raw power of the frames (rows in time order); ``centres``: real
    window centres (s); ``consecutive[i]``: frames i and i+1 are one hop apart; ``alive``: frame energy
    above the floor; ``artifact_floor``: per-bin raw floor, a scalar or one value per frame (column). Fits over the interval need every frame alive and no missing frame (otherwise the
    energy in the gap is unknown: UNMEASURABLE); finite differences use only consecutive alive frames, with
    their real time step; the surface Hessian uses only 3x3 stencils of bins above the raw floor."""
    out: dict[str, tuple[int, float]] = {}
    count = len(energy)
    floor_rows = np.asarray(artifact_floor, dtype=np.float64)
    floor_rows = floor_rows.reshape(-1, 1) if floor_rows.ndim == 1 else floor_rows
    totals = energy.sum(axis=1)
    complete = bool(alive.all() and (count < 2 or consecutive.all()))
    with np.errstate(divide="ignore", invalid="ignore"):
        energy_db = 10 * np.log10(totals)
        centroids = (energy @ frequencies) / totals
    if complete and count >= 3:
        t = centres - centres.mean()
        out["energy_slope_db_per_s"] = (PRESENT, float(np.polyfit(t, energy_db, 1)[0]))
        out["centroid_slope_hz_per_s"] = (PRESENT, float(np.polyfit(t, centroids, 1)[0]))
    if complete and count >= 5:
        t = centres - centres.mean()
        out["energy_curvature_db_per_s2"] = (PRESENT, float(2 * np.polyfit(t, energy_db, 2)[0]))
    pairs = consecutive & alive[:-1] & alive[1:] if count >= 2 else np.zeros(0, dtype=bool)
    if pairs.any():
        index = np.flatnonzero(pairs)
        step_ms = (centres[index + 1] - centres[index]) * 1000
        measurable = power > floor_rows
        both = measurable[index] & measurable[index + 1]
        with np.errstate(divide="ignore", invalid="ignore"):
            level = 10 * np.log10(energy)
            difference = np.where(both, level[index + 1] - level[index], 0.0)
            rms = np.sqrt((difference ** 2).sum(axis=1) / both.sum(axis=1))
        usable = both.sum(axis=1) > 0
        if usable.any():
            out["flux_db"] = (PRESENT, float(np.mean(rms[usable])))
        displacement = _wasserstein_rows(frequencies, energy[index], energy[index + 1]) / step_ms
        out["energy_displacement_hz_per_ms"] = (PRESENT, float(np.mean(displacement)))
        out["centroid_drift_hz_per_ms"] = (PRESENT, float(np.mean((centroids[index + 1] - centroids[index]) / step_ms)))
    # surface Hessian at interior cells (t, f): frames t-1, t, t+1 consecutive and alive, bins f-1..f+1,
    # all nine cells above the raw floor; central differences, all three derivatives at the same cell
    if count >= 3:
        triple = consecutive[:-1] & consecutive[1:] & alive[:-2] & alive[1:-1] & alive[2:]
        rows = np.flatnonzero(triple) + 1
        if len(rows):
            measurable = power > floor_rows
            with np.errstate(divide="ignore", invalid="ignore"):
                level = np.where(measurable, 10 * np.log10(energy), np.nan)
            dt = (centres[rows + 1] - centres[rows - 1])[:, None] / 2
            df = bin_hz / 1000
            up, mid, down = level[rows + 1], level[rows], level[rows - 1]
            dtt = (up[:, 1:-1] - 2 * mid[:, 1:-1] + down[:, 1:-1]) / dt ** 2
            dff = (mid[:, 2:] - 2 * mid[:, 1:-1] + mid[:, :-2]) / df ** 2
            dtf = (up[:, 2:] - up[:, :-2] - down[:, 2:] + down[:, :-2]) / (4 * dt * df)
            valid = np.isfinite(dtt) & np.isfinite(dff) & np.isfinite(dtf)
            # every stencil cell finite: the corner cells enter dtf, the edge cells dtt / dff
            if valid.any():
                out["surface_mixed_db_per_s_khz"] = (PRESENT, float(np.mean(dtf[valid])))
                determinant = dtt * dff - dtf ** 2
                out["surface_saddle_fraction"] = (PRESENT, float(np.mean(determinant[valid] < 0)))
    return out


# ----------------------------------------------------------------------------------------- one resolution

def _is_clean_peak(flags: np.ndarray) -> np.ndarray:
    """A clean peak: no local reliability flag (peaks never carry the multiresolution flags)."""
    return np.asarray(flags) == 0


def _is_confirmed_point(arrays: dict) -> np.ndarray:
    """A confirmed track point: a valid local measurement that the longer resolutions also confirm as one
    individual component (:func:`phonolab.tracking.confirmed_mask`; the track surfaces describe confirmed
    components; the other valid local points are counted in ``unconfirmed_track_points``)."""
    return confirmed_mask(arrays)


def surface_descriptors(resolution: Resolution, frames: np.ndarray, *, tracks: list | None = None,
                        transients: list | None = None, peaks=None, frame_count: int | None = None,
                        checked: np.ndarray | None = None) -> Measured:
    """All :data:`SURFACE_DESCRIPTORS` of one resolution over ``frames`` (see :func:`select_frames`).

    ``tracks``/``transients``: those of ``phonolab.tracking.describe`` for this resolution (``None``: not
    computed, the descriptors are UNMEASURABLE -- never absence). ``frame_count``: frames of the analysed
    record (transient testability). ``checked``: per selected frame, whether the mixture check
    (``mark_unresolved``) could run there -- a longer resolution has a frame at the same window centre;
    ``None`` = every frame (the longest resolution, which has no longer evidence by construction). A track
    point counts as clean only where it was checked: an unchecked point may be a mixture."""
    names = list(SURFACE_DESCRIPTORS)
    values = np.full(len(names), np.nan)
    states = np.full(len(names), UNMEASURABLE, dtype=np.int8)
    position = {name: index for index, name in enumerate(names)}

    def put(name, state, value=np.nan):
        index = position[name]
        if state == PRESENT and not np.isfinite(value):
            return
        states[index] = state
        values[index] = float(value) if state == PRESENT else np.nan

    frames = np.asarray(frames, dtype=np.int64)
    count = len(frames)
    if count == 0:
        return Measured(names, values, states)
    frequencies = resolution.frequencies
    energy = energy_spectrum(resolution, frames)
    power = resolution.power[frames]
    floor_e = floor_energy(resolution, frames)
    alive = energy.sum(axis=1) > floor_e
    artifact = np.asarray(resolution.artifact_floor, dtype=np.float64)[frames]
    put("alive_fraction", PRESENT, float(alive.mean()))
    if not alive.any():
        return Measured(names, values, states)         # below the absolute floor: nothing is measurable
    all_alive = bool(alive.all())
    # the mean spectrum over every selected frame (silent frames add their own tiny energy: no bias)
    for name, (state, value) in spectral_shape(energy.mean(axis=0), power.mean(axis=0), frequencies,
                                               artifact_floor=float(artifact.mean()), floor_e=float(floor_e.mean()),
                                               bin_hz=resolution.bin_hz, window=resolution.spec.window,
                                               size=resolution.spec.size).items():
        put(name, state, value)
    centres = frame_centres(resolution)[frames]
    consecutive = _consecutive(resolution, frames)
    for name, (state, value) in temporal_derivatives(energy, power, centres, consecutive, alive, frequencies,
                                                     artifact_floor=artifact[:, None],
                                                     bin_hz=resolution.bin_hz).items():
        put(name, state, value)
    # distributed regions (phonolab.tracking.region_frame, raw power with the raw floor)
    region_counts, region_energy, bandwidths = [], [], []
    for frame in frames[alive]:
        found = region_frame(resolution.power[frame], int(frame), 0.0, config=resolution.config,
                             frequencies=frequencies, bin_hz=resolution.bin_hz, window=resolution.spec.window,
                             artifact_floor=float(resolution.artifact_floor[frame]))
        region_counts.append(len(found))
        region_energy.append(sum(10 ** (item["energy_db"] / 10) for item in found) / float(resolution.power[frame].sum()))
        bandwidths.extend(item["bandwidth_hz"] for item in found)
    put("regions_per_frame", PRESENT, float(np.mean(region_counts)))
    put("region_energy_fraction", PRESENT, float(np.mean(region_energy)))
    if bandwidths:
        put("region_bandwidth_hz", PRESENT, float(np.median(bandwidths)))
    elif all_alive:
        put("region_bandwidth_hz", ABSENT)
    if count >= 2:
        counts_by_frame = np.full(count, np.nan)
        counts_by_frame[alive] = region_counts
        pairs = consecutive & alive[:-1] & alive[1:]
        if pairs.any():
            index = np.flatnonzero(pairs)
            step_ms = (centres[index + 1] - centres[index]) * 1000
            put("region_change_per_ms", PRESENT, float(np.mean(np.abs(np.diff(counts_by_frame)[index]) / step_ms)))
    # peaks of these frames
    if peaks is None:
        peaks = resolution.peaks()
    chosen = np.isin(peaks.frame, frames)
    clean = chosen & _is_clean_peak(peaks.flags)
    candidates, clean_count = int(chosen.sum()), int(clean.sum())
    put("excluded_peak_fraction", PRESENT if candidates else UNMEASURABLE,
        (candidates - clean_count) / candidates if candidates else np.nan)
    # eligible frames: above the floor and without a flagged candidate peak -- a flagged peak is missing
    # clean evidence, not a measured zero, so such frames are excluded (coverage reported), never counted as 0
    flagged_frames = set(peaks.frame[chosen & ~clean].tolist())
    eligible = alive & ~np.isin(frames, list(flagged_frames))
    put("peak_frame_coverage", PRESENT, float(eligible.mean()))
    if eligible.any():
        in_eligible = clean & np.isin(peaks.frame, frames[eligible])
        put("peaks_per_frame", PRESENT, int(in_eligible.sum()) / int(eligible.sum()))
        peak_energy = float(np.sum(peaks.amplitude[in_eligible] ** 2)) / 2     # a sinusoid of amplitude A: A^2 / 2
        put("peak_energy_fraction", PRESENT, min(1.0, peak_energy / float(energy[eligible].sum())))
    # tracks: confirmed points (valid local measurement, no UNRESOLVED / AMBIGUOUS, checked) inside the frames
    if tracks is not None:
        selected = np.zeros(int(frames.max()) + 1, dtype=bool)
        verified = np.zeros(int(frames.max()) + 1, dtype=bool)
        selected[frames] = True
        verified[frames] = True if checked is None else np.asarray(checked, dtype=bool)
        if checked is not None:
            put("unresolved_check_coverage", PRESENT, float(np.mean(checked)))
        inside, unclean_points, unconfirmed_points = [], 0, 0
        hop_ms = resolution.spec.hop * 1000 / resolution.sample_rate
        position_of = np.full(int(frames.max()) + 1, -1, dtype=np.int64)
        position_of[frames] = np.arange(count)
        # longest stretch of selected frames one hop apart: a run cannot be longer than this
        breaks = np.flatnonzero(~consecutive) if count >= 2 else np.zeros(0, dtype=np.int64)
        stretch = int(np.max(np.diff(np.concatenate([[-1], breaks, [count - 1]])))) if count else 0
        unclean_frames = np.zeros(count, dtype=bool)
        track_energy = np.zeros(count)
        runs_all, spans, gaps, gap_points, clean_frames = [], 0, 0, 0, np.zeros(count, dtype=bool)
        for track in tracks:
            arrays = track["arrays"]
            frame_index = np.minimum(arrays["frame"], frames.max())
            in_frames = (arrays["frame"] <= frames.max()) & selected[frame_index]
            mask = in_frames & _is_confirmed_point(arrays) & verified[frame_index]
            unclean_points += int((in_frames & ~mask).sum())
            unconfirmed_points += int((in_frames & local_valid(arrays["flags"]) & ~mask).sum())
            unclean_frames[position_of[frame_index[in_frames & ~mask]]] = True
            if mask.any():
                slope = np.asarray(track["frequency"]["slope_hz_per_s"])[mask]
                inside.append((float(np.median(arrays["frequency"][mask])), float(np.median(arrays["amplitude"][mask])),
                               int(mask.sum()), slope[np.isfinite(slope)],
                               float(np.sum(arrays["amplitude"][mask] ** 2)) / 2))
                where = position_of[frame_index[mask]]
                np.add.at(track_energy, where, arrays["amplitude"][mask] ** 2 / 2)
                clean_frames[where] = True
                # runs of consecutive clean points: positions one selected frame apart and one hop apart in
                # time (no track gap, no flagged / unchecked point, no missing frame between them)
                where = np.sort(where)
                linked = (np.diff(where) == 1) & consecutive[where[:-1]] if len(where) >= 2 else np.zeros(0, dtype=bool)
                cut = np.flatnonzero(~linked)
                runs = np.diff(np.concatenate([[-1], cut, [len(where) - 1]]))
                runs_all.append(runs)
                # interruptions: the track's span inside the interval (first to last clean point) minus its
                # clean points; each break between two runs is one interruption
                span = int(where[-1] - where[0] + 1)
                spans += span
                gaps += len(runs) - 1
                gap_points += span - int(mask.sum())
        put("unconfirmed_track_points", PRESENT, float(unconfirmed_points))
        # absence is evidenced only when every frame is above the floor and nothing flagged could hide it
        no_candidate = all_alive and candidates == 0
        fully_clean = all_alive and candidates == clean_count and unclean_points == 0
        track_eligible = eligible & ~unclean_frames
        put("track_frame_coverage", PRESENT, float(track_eligible.mean()))
        if inside:
            put("tracks", PRESENT, float(len(inside)))
            longest = [int(runs.max()) for runs in runs_all]
            put("clean_track_points", PRESENT, float(sum(item[2] for item in inside)))
            put("max_consecutive_clean_points", PRESENT, float(max(longest)))
            put("clean_track_duration_ms", PRESENT, float(clean_frames.sum()) * hop_ms)
            put("max_continuous_duration_ms", PRESENT, float(max(longest)) * hop_ms)
            put("track_coverage", PRESENT, sum(item[2] for item in inside) / spans)
            if count >= 2:
                put("track_interruptions", PRESENT, float(gaps))
                put("interruption_duration_ms", PRESENT, float(gap_points) * hop_ms)
        elif no_candidate:
            put("tracks", ABSENT)
            for name in ("clean_track_points", "max_consecutive_clean_points", "clean_track_duration_ms",
                         "max_continuous_duration_ms"):
                put(name, ABSENT)
        # over the frames without flagged candidates or unclean / unchecked track points (coverage above)
        if inside and track_eligible.any():
            put("track_energy_fraction", PRESENT,
                min(1.0, float(track_energy[track_eligible].sum()) / float(energy[track_eligible].sum())))
        elif no_candidate:
            put("track_energy_fraction", ABSENT)
        if count >= LONG_TRACK_POINTS:
            long_tracks = sum(1 for runs in runs_all if runs.max() >= LONG_TRACK_POINTS)
            if long_tracks:
                put("long_tracks", PRESENT, float(long_tracks))
            elif fully_clean and stretch >= LONG_TRACK_POINTS:
                put("long_tracks", ABSENT)
        slopes = np.concatenate([item[3] for item in inside]) if inside else np.empty(0)
        if len(slopes):
            put("track_slope_abs_hz_per_s", PRESENT, float(np.median(np.abs(slopes))))
        elif no_candidate:
            put("track_slope_abs_hz_per_s", ABSENT)
        if len(inside) >= 2:
            strongest = sorted(inside, key=lambda item: -item[1])[:2]
            low, high = sorted(strongest, key=lambda item: item[0])
            if low[0] > 0:
                put("track_ratio", PRESENT, high[0] / low[0])
            put("track_level_difference_db", PRESENT, 20 * np.log10(high[1] / low[1]))
        elif no_candidate or (len(inside) == 1 and fully_clean):
            put("track_ratio", ABSENT)
            put("track_level_difference_db", ABSENT)
    if transients is not None and frame_count is not None:
        # a frame is testable when the flux reference one window earlier and the local maximum over
        # +- one window exist in the analysed record
        lag = max(1, resolution.spec.size // resolution.spec.hop)
        testable = (frames - lag >= 0) & (frames + lag < frame_count)
        put("transient_coverage", PRESENT, float(testable.mean()))
        hits = [item for item in transients if item["frame"] in set(frames.tolist())]
        if hits:
            put("transients", PRESENT, float(len(hits)))
        elif testable.all() and all_alive:
            put("transients", ABSENT)
    return Measured(names, values, states)


def unresolved_coverage(analysis: Analysis, index: int, frames: np.ndarray) -> np.ndarray | None:
    """Per frame of ``frames`` of resolution ``index``: *every* longer resolution of the same analysis has a
    frame at the same window centre (+- half its hop), so the mixture check ran with all the evidence the
    configuration has. A longer resolution separates only components farther apart than its own lobe: a
    check by 8 ms alone cannot reveal two harmonics 140 Hz apart inside a 4 ms lobe, which only 32 / 64 ms
    separate. ``None`` for the longest resolution (no longer evidence exists by construction)."""
    resolution = analysis.resolutions[index]
    if index == len(analysis.resolutions) - 1:
        return None
    if not len(frames):
        return np.zeros(0, dtype=bool)
    centres = frame_centre_samples(resolution)[frames]
    covered = np.ones(len(frames), dtype=bool)
    for longer in analysis.resolutions[index + 1:]:
        other = np.sort(frame_centre_samples(longer))
        if not len(other):
            return np.zeros(len(frames), dtype=bool)
        position = np.clip(np.searchsorted(other, centres), 1, len(other) - 1) if len(other) > 1 else np.zeros(len(centres), dtype=np.int64)
        nearest = np.minimum(np.abs(other[position] - centres), np.abs(other[np.maximum(position - 1, 0)] - centres))
        covered &= nearest <= longer.spec.hop // 2
    return covered


# ----------------------------------------------------------------------------------------- relations

def match_frames(short: Resolution, long: Resolution, frames_short: np.ndarray, frames_long: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pairs (short frame, long frame) at the same window centre (within half the longer hop), from the
    selected frames of each resolution; ordered by time."""
    if not len(frames_short) or not len(frames_long):
        return np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.int64)
    centres_short = frame_centre_samples(short)[frames_short]
    centres_long = frame_centre_samples(long)[frames_long]
    order = np.argsort(centres_short)
    sorted_short = centres_short[order]
    position = np.clip(np.searchsorted(sorted_short, centres_long), 0, len(sorted_short) - 1)
    candidates = np.stack([np.maximum(position - 1, 0), position], axis=1)
    distance = np.abs(sorted_short[candidates] - centres_long[:, None])
    best = candidates[np.arange(len(centres_long)), np.argmin(distance, axis=1)]
    keep = distance.min(axis=1) <= max(long.spec.hop // 2, 0)
    return frames_short[order[best[keep]]], frames_long[keep]


def cross_resolution(short: Resolution, long: Resolution, frames_short: np.ndarray, frames_long: np.ndarray, *,
                     peaks_short=None, peaks_long=None, tracks_short: list | None = None,
                     tracks_long: list | None = None) -> Measured:
    """Relations between two resolutions on the frames both measure at the same physical time
    (:func:`match_frames`), both above the floor. Same times for both sides in every fit and difference;
    a resolution without a frame at a time is *not* evidence of absence there."""
    names = list(CROSS_DESCRIPTORS)
    values = np.full(len(names), np.nan)
    states = np.full(len(names), UNMEASURABLE, dtype=np.int8)

    def put(name, value):
        if value is not None and np.isfinite(value):
            index = names.index(name)
            values[index], states[index] = float(value), PRESENT

    pair_short, pair_long = match_frames(short, long, frames_short, frames_long)
    support = {"matched_frames": 0, "matched_start_s": np.nan, "matched_stop_s": np.nan}
    if not len(pair_short):
        return Measured(names, values, states, support)
    energy_s, energy_l = energy_spectrum(short, pair_short), energy_spectrum(long, pair_long)
    total_s, total_l = energy_s.sum(axis=1), energy_l.sum(axis=1)
    alive = (total_s > floor_energy(short, pair_short)) & (total_l > floor_energy(long, pair_long))
    pair_short, pair_long = pair_short[alive], pair_long[alive]
    energy_s, energy_l, total_s, total_l = energy_s[alive], energy_l[alive], total_s[alive], total_l[alive]
    count = len(pair_short)
    centres = frame_centres(long)[pair_long]
    support = {"matched_frames": count, "matched_start_s": float(centres.min()) if count else np.nan,
               "matched_stop_s": float(centres.max()) if count else np.nan}
    if not count:
        return Measured(names, values, states, support)
    db_s, db_l = 10 * np.log10(total_s), 10 * np.log10(total_l)
    put("energy_change_db", float(np.median(db_l - db_s)))
    centroid_s = energy_s @ short.frequencies / total_s
    centroid_l = energy_l @ long.frequencies / total_l
    put("centroid_change_hz", float(np.median(centroid_l - centroid_s)))
    slopes = []
    for resolution, energy, frames in ((short, energy_s, pair_short), (long, energy_l, pair_long)):
        positive = resolution.frequencies > 0
        mask = (resolution.power[frames] > np.asarray(resolution.artifact_floor)[frames][:, None]) & positive[None, :]
        with np.errstate(divide="ignore"):
            level = np.where(mask, 10 * np.log10(energy), 0.0)
        slopes.append(_masked_slopes(np.log2(np.where(positive, resolution.frequencies, 1.0)), level, mask))
    both = np.isfinite(slopes[0]) & np.isfinite(slopes[1])
    if both.any():
        put("slope_change_db_per_octave", float(np.median(slopes[1][both] - slopes[0][both])))
    consecutive = np.diff(long.anchors[pair_long]) == long.spec.hop
    complete = bool(consecutive.all())
    if complete and count >= 3:
        t = centres - centres.mean()
        put("energy_slope_change_db_per_s", float(np.polyfit(t, db_l, 1)[0] - np.polyfit(t, db_s, 1)[0]))
    if complete and count >= 5:
        t = centres - centres.mean()
        put("energy_curvature_change_db_per_s2", float(2 * (np.polyfit(t, db_l, 2)[0] - np.polyfit(t, db_s, 2)[0])))
    if count >= 2 and consecutive.any():
        index = np.flatnonzero(consecutive)
        fluxes = []
        for resolution, energy, frames in ((short, energy_s, pair_short), (long, energy_l, pair_long)):
            measurable = resolution.power[frames] > np.asarray(resolution.artifact_floor)[frames][:, None]
            common = measurable[index] & measurable[index + 1]
            with np.errstate(divide="ignore", invalid="ignore"):
                level = 10 * np.log10(energy)
                difference = np.where(common, level[index + 1] - level[index], 0.0)
                rms = np.sqrt((difference ** 2).sum(axis=1) / common.sum(axis=1))
            fluxes.append(float(np.nanmean(rms)) if np.isfinite(rms).any() else np.nan)
        if fluxes[0] > 0 and fluxes[1] > 0:
            put("flux_ratio_log", np.log(fluxes[0] / fluxes[1]))
    # peaks: short clean peaks in matched frames; persistent if the matched long frame has a clean peak
    # within the long main-lobe half width
    peaks_short = short.peaks() if peaks_short is None else peaks_short
    peaks_long = long.peaks() if peaks_long is None else peaks_long
    partner = dict(zip(pair_short.tolist(), pair_long.tolist()))
    chosen = np.isin(peaks_short.frame, pair_short) & _is_clean_peak(peaks_short.flags)
    if chosen.any():
        # each short clean peak: PERSISTS (a clean long peak within the long main-lobe half width), confirmed
        # ABSENT (no long candidate of any kind there) or UNMEASURABLE (only flagged / UNRESOLVED long
        # candidates there: no reliable comparison). The ratio is over the eligible peaks only, reported with
        # its coverage and the excluded count; "clean_peak_persistence" keeps the technical definition
        # (clean long peak found / all short clean peaks), a reliability indicator, not a phonetic property.
        lobe = LOBE_HALF_WIDTH[long.spec.window] * long.bin_hz
        clean_long = _is_clean_peak(peaks_long.flags)
        persist = absent = unmeasurable = 0
        for frame, frequency in zip(peaks_short.frame[chosen], peaks_short.frequency[chosen]):
            same = peaks_long.frame == partner[int(frame)]
            near = same & (np.abs(peaks_long.frequency - frequency) <= lobe)
            if np.any(near & clean_long):
                persist += 1
            elif np.any(near):
                unmeasurable += 1
            else:
                absent += 1
        total = persist + absent + unmeasurable
        put("clean_peak_persistence", persist / total)
        put("peak_persistence_coverage", (persist + absent) / total)
        put("peak_persistence_excluded", float(unmeasurable))
        put("peak_persist_confirmed", persist / total)
        put("peak_absence_confirmed", absent / total)
        if persist + absent:
            put("peak_persistence", persist / (persist + absent))
    if tracks_short is not None and tracks_long is not None:
        counts, evidenced = [], True
        for tracks, frames, peaks in ((tracks_short, pair_short, peaks_short), (tracks_long, pair_long, peaks_long)):
            found = 0
            for track in tracks:
                arrays = track["arrays"]
                if np.any(np.isin(arrays["frame"], frames) & _is_confirmed_point(arrays)):
                    found += 1
                if np.any(np.isin(arrays["frame"], frames) & ~_is_confirmed_point(arrays)):
                    evidenced = False            # a flagged track point: the count is a lower bound only
            in_frames = np.isin(peaks.frame, frames)
            if np.any(in_frames & ~_is_clean_peak(peaks.flags)):
                evidenced = False                # flagged peaks may hide a track on either side: no difference
            counts.append(found)
        if evidenced:
            put("track_count_change", float(counts[1] - counts[0]))
    return Measured(names, values, states, support)


# ----------------------------------------------------------------------------------------- one interval

def _label(resolution: Resolution) -> str:
    from .reslabels import resolution_label

    return resolution_label(resolution.spec.size, resolution.sample_rate)


def interval_descriptors(analysis: Analysis, start_s: float, end_s: float, mode: str, *,
                         description: dict | None = None, peaks: list | None = None) -> IntervalMeasures:
    """Every surface descriptor of every resolution and the relations of consecutive resolutions for one
    interval (times on the analysis's timeline). ``internal`` needs the interior analysis of exactly this
    interval (:func:`phonolab.measurement.analyze_interior`, ``start_s = 0``, ``end_s`` = its duration)."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if mode == "internal":
        if getattr(analysis, "kind", "record") != "interior":
            raise ValueError("Strict internal descriptors need analyze_interior() of the interval itself: a "
                             "record analysis tracks, fits and flags across the interval's edges")
        if abs(start_s) > 1e-12 or abs(end_s * analysis.sample_rate - analysis.length) > 0.5:
            raise ValueError("An interior analysis is measured over its whole interval (0 .. duration)")
    rate = analysis.sample_rate
    names, values, states, support_names, support = [], [], [], [], []
    chosen = []
    peaks = peaks if peaks is not None else [resolution.peaks() for resolution in analysis.resolutions]
    results = description["resolutions"] if description is not None else [None] * len(analysis.resolutions)
    for index, resolution in enumerate(analysis.resolutions):
        frames = select_frames(resolution, start_s, end_s, mode)
        chosen.append(frames)
        result = results[index]
        item = surface_descriptors(resolution, frames, tracks=result["tracks"] if result else None,
                                   transients=result["transients"] if result else None, peaks=peaks[index],
                                   frame_count=len(resolution.anchors),
                                   checked=unresolved_coverage(analysis, index, frames))
        label = f"{mode}:res{_label(resolution)}"
        names += [f"{label}:{name}" for name in item.names]
        values.append(item.values)
        states.append(item.states)
        first = resolution.anchors[frames] - resolution.spec.offset
        energy = energy_spectrum(resolution, frames).sum(axis=1) if len(frames) else np.zeros(0)
        if len(frames):
            dependency = ((first.min() - 1) / rate - start_s, (first.max() + resolution.spec.size) / rate - start_s)
        else:
            dependency = (np.nan, np.nan)
        if mode == "context":
            history = (resolution.record_start / rate - start_s, resolution.record_stop / rate - start_s)
        else:
            history = (0.0, end_s - start_s)
        row = (len(frames), int(np.sum(energy > floor_energy(resolution, frames))), *dependency, *history)
        support_names += [f"{label}:{name}" for name in SUPPORT_FIELDS]
        support += [float(value) for value in row]
    for index in range(len(analysis.resolutions) - 1):
        short, long = analysis.resolutions[index], analysis.resolutions[index + 1]
        item = cross_resolution(short, long, chosen[index], chosen[index + 1], peaks_short=peaks[index],
                                peaks_long=peaks[index + 1],
                                tracks_short=results[index]["tracks"] if results[index] else None,
                                tracks_long=results[index + 1]["tracks"] if results[index + 1] else None)
        label = f"{mode}:x{_label(short)}-{_label(long)}"
        names += [f"{label}:{name}" for name in item.names]
        values.append(item.values)
        states.append(item.states)
        support_names += [f"{label}:{name}" for name in CROSS_SUPPORT_FIELDS]
        matched = item.support
        support += [float(matched["matched_frames"]), matched["matched_start_s"] - start_s,
                    matched["matched_stop_s"] - start_s]
    return IntervalMeasures(names, np.concatenate(values), np.concatenate(states), support_names,
                            np.asarray(support, dtype=np.float64))


def measure_interval(samples: np.ndarray, sample_rate: int, start: int, stop: int, mode: str, config=None, *,
                     engine=None, context: tuple | None = None) -> IntervalMeasures:
    """Descriptors of the interval ``[start, stop)`` (samples) of a recording in ``mode``.

    ``internal``: :func:`~phonolab.measurement.analyze_interior` of ``samples[start:stop]`` only;
    ``isolated``: ``analyze`` of ``samples[start:stop]`` (zero-padded edges); ``context``: the whole
    recording analysed and described (pass ``context=(analysis, description, peaks)`` to reuse it)."""
    from .measurement import analyze, analyze_interior
    from .tracking import describe

    if mode == "internal":
        piece = analyze_interior(np.asarray(samples)[start:stop], sample_rate, config, engine)
        return interval_descriptors(piece, 0.0, (stop - start) / sample_rate, "internal", description=describe(piece))
    if mode == "isolated":
        piece = analyze(np.asarray(samples)[start:stop], sample_rate, config, engine)
        return interval_descriptors(piece, 0.0, (stop - start) / sample_rate, "isolated", description=describe(piece))
    if mode != "context":
        raise ValueError(f"mode must be one of {MODES}")
    if context is None:
        full = analyze(samples, sample_rate, config, engine)
        context = (full, describe(full), [resolution.peaks() for resolution in full.resolutions])
    full, description, peaks = context
    return interval_descriptors(full, start / sample_rate, stop / sample_rate, "context", description=description,
                                peaks=peaks)


def catalogue(config, sample_rate: int, modes=MODES) -> list[dict]:
    """Every descriptor name with its mode, dependency class, resolution (window, hop, bin width, main-lobe
    half width), minimal frames, units and family -- the acoustic interval each one depends on."""
    rows = []
    specs = config.specs(sample_rate)
    for mode in modes:
        for spec in specs:
            label = f"{spec.size * 1000 / sample_rate:g}"
            for name, (minimum, units, family) in SURFACE_CATALOGUE.items():
                rows.append({"name": f"{mode}:res{label}:{name}", "mode": mode, "dependency": DEPENDENCY[mode],
                             "window_ms": spec.size * 1000 / sample_rate, "window_samples": spec.size,
                             "hop_ms": spec.hop * 1000 / sample_rate, "bin_hz": sample_rate / spec.size,
                             "lobe_half_width_hz": LOBE_HALF_WIDTH[spec.window] * sample_rate / spec.size,
                             "min_frames": minimum, "units": units, "family": family,
                             "dependency_interval": ("[segment start, segment stop): every frame window plus its lag sample"
                                                     if mode == "internal" else
                                                     "segment samples plus assumed zeros outside" if mode == "isolated"
                                                     else "whole recording (tracks, fits, flags, transients)")})
        for short, long in zip(specs[:-1], specs[1:]):
            label = f"{short.size * 1000 / sample_rate:g}-{long.size * 1000 / sample_rate:g}"
            for name, units in CROSS_CATALOGUE.items():
                rows.append({"name": f"{mode}:x{label}:{name}", "mode": mode, "dependency": DEPENDENCY[mode],
                             "window_ms": (short.size * 1000 / sample_rate, long.size * 1000 / sample_rate),
                             "matching": "same window centre within half the longer hop, both frames alive",
                             "units": units, "family": "cross-resolution"})
    return rows


__all__ = ["ABSENT", "PRESENT", "UNMEASURABLE", "EXCLUDED", "STATE_NAMES", "MODES", "DEPENDENCY",
           "SURFACE_DESCRIPTORS", "SURFACE_CATALOGUE", "CROSS_DESCRIPTORS", "Measured", "IntervalMeasures",
           "bin_weights", "energy_spectrum", "floor_energy", "band_floor_energy", "leakage_kernel", "band_leakage", "frame_centres", "select_frames",
           "spectral_shape", "temporal_derivatives", "surface_descriptors", "unresolved_coverage", "match_frames",
           "cross_resolution", "interval_descriptors", "measure_interval", "catalogue", "TRUNCATED"]
