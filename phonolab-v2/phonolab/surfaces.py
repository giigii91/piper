"""Etapa C (remedieri 2-3): descriptori de suprafață spectrală, regiuni distribuite, gradienți, curburi,
relații de energie, tranziente și relații între rezoluții -- pe un interval de timp, cu stări explicite.

Nothing here is specific to a phoneme: no fixed frequency list, no formants, no LPC/MFCC, no learned model.
Every descriptor is a measurement of the complex STFT surface ``P(t, f) = |X(t, f)|^2`` of one resolution
(``phonolab.measurement``), of its peaks and of the tracks of ``phonolab.tracking``, over a set of frames
selected by *physical time* (window centre) inside an interval.

States
------
Every descriptor is a pair (state, value):

* ``PRESENT`` - measured, the value is finite;
* ``ABSENT`` - measurable (enough admissible frames with energy above the floor) and the structure is not
  there (no track, no transient, fewer than two regions ...); the value is NaN;
* ``UNMEASURABLE`` - not enough admissible frames for this descriptor (interval shorter than the window in
  ``internal`` mode, too few frames for a gradient, energy below the floor ...). Never read as absence.

Frame selection (``mode``)
--------------------------
* ``internal`` - frames whose whole window lies inside the interval (no sample of the neighbours);
* ``context`` - frames whose window *centre* lies inside the interval; the window may extend into the
  neighbouring sounds (their samples are real audio, not zeros);
* ``isolated`` - the interval analysed alone (``record_start``/end of a separate analysis): frames with the
  centre inside, including the zero-padded edge frames (flagged ``TRUNCATED`` in the peaks).

Cross-resolution relations
--------------------------
Resolutions are compared at the same physical time: the window centre ``anchor - offset + size // 2``
(causal frames end at their anchor, so equal anchors are *different* instants). See :func:`frame_centres`.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .measurement import LOBE_HALF_WIDTH, TRUNCATED, Analysis, Resolution
from .tracking import EXCLUDED as EXCLUDED_FLAGS
from .tracking import region_frame

ABSENT, PRESENT, UNMEASURABLE = 0, 1, 2
#: a trajectory is "long" with at least this many clean points inside the interval
LONG_TRACK_POINTS = 5
STATE_NAMES = {ABSENT: "ABSENT", PRESENT: "PRESENT", UNMEASURABLE: "UNMEASURABLE"}
MODES = ("internal", "context", "isolated")
#: octave band edges (Hz) for the relative-energy relations (generic, not phoneme specific)
OCTAVE_EDGES = (0.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)

#: name -> minimal number of admissible frames
SURFACE_DESCRIPTORS = {
    "energy_db": 1,
    "centroid_hz": 1, "spread_hz": 1, "skewness": 1, "kurtosis": 1, "entropy": 1, "flatness": 1,
    "spectral_slope_db_per_octave": 1,
    **{f"band{index}_rel_db": 1 for index in range(len(OCTAVE_EDGES) - 1)},
    "spectral_gradient_db_per_khz": 1, "spectral_curvature_db_per_khz2": 1,
    "energy_slope_db_per_s": 3, "centroid_slope_hz_per_s": 3, "energy_curvature_db_per_s2": 5,
    "surface_mixed_db_per_s_khz": 3, "surface_saddle_fraction": 3,
    "flux_db": 2, "energy_displacement_hz_per_ms": 2, "centroid_drift_hz_per_ms": 2,
    "regions_per_frame": 1, "region_energy_fraction": 1, "region_change_per_ms": 2, "region_bandwidth_hz": 1,
    "peaks_per_frame": 1, "peak_energy_fraction": 1,
    "tracks": 1, "long_tracks": 5, "track_slope_abs_hz_per_s": 3, "track_ratio": 1, "track_level_difference_db": 1,
    "track_energy_fraction": 1,
    "transients": 1,
}
CROSS_DESCRIPTORS = ("energy_change_db", "centroid_change_hz", "slope_change_db_per_octave",
                     "energy_slope_change_db_per_s", "energy_curvature_change_db_per_s2",
                     "track_count_change", "peak_persistence", "flux_ratio_log")


@dataclass
class Measured:
    """Descriptor values (NaN unless PRESENT) and their states, aligned with ``names``."""

    names: list[str]
    values: np.ndarray
    states: np.ndarray

    def as_dict(self) -> dict:
        return {name: (STATE_NAMES[int(state)], float(value)) for name, value, state in
                zip(self.names, self.values, self.states)}

    def get(self, name: str) -> tuple[int, float]:
        index = self.names.index(name)
        return int(self.states[index]), float(self.values[index])


def frame_centres(resolution: Resolution) -> np.ndarray:
    """Physical time (s) of every frame: the centre of its window (anchor-independent)."""
    spec = resolution.spec
    return (resolution.anchors - spec.offset + spec.size // 2) / resolution.sample_rate


def select_frames(resolution: Resolution, start_s: float, end_s: float, mode: str) -> np.ndarray:
    """Frames of ``resolution`` that measure the interval in ``mode`` (see the module docstring)."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    rate, size = resolution.sample_rate, resolution.spec.size
    first = resolution.anchors - resolution.spec.offset          # first sample of the window
    centres = frame_centres(resolution)
    if mode == "internal":
        start, stop = int(round(start_s * rate)), int(round(end_s * rate))
        inside = (first >= start) & (first + size <= stop)
    else:
        inside = (centres >= start_s - 1e-12) & (centres < end_s - 1e-12)
    if mode != "isolated":
        # frames that would read zeros outside the record are never used as audio of the context
        inside &= (first >= resolution.record_start) & (first + size <= resolution.length)
    return np.flatnonzero(inside)


def _weighted_moments(frequencies: np.ndarray, weights: np.ndarray) -> tuple[float, float, float, float]:
    total = weights.sum()
    p = weights / total
    centroid = float(p @ frequencies)
    deviation = frequencies - centroid
    spread = float(np.sqrt(p @ deviation ** 2))
    if spread <= 0:
        return centroid, 0.0, np.nan, np.nan
    skewness = float(p @ deviation ** 3) / spread ** 3
    kurtosis = float(p @ deviation ** 4) / spread ** 4
    return centroid, spread, skewness, kurtosis


def _wasserstein(frequencies: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
    """W1 distance (Hz) between two normalised spectra on the same frequency grid."""
    ca, cb = np.cumsum(a / a.sum()), np.cumsum(b / b.sum())
    step = np.diff(frequencies, append=frequencies[-1])
    return float(np.sum(np.abs(ca - cb) * step))


def _polyfit(t: np.ndarray, y: np.ndarray, degree: int) -> np.ndarray:
    centred = t - t.mean()
    return np.polyfit(centred, y, degree)


def surface_descriptors(resolution: Resolution, frames: np.ndarray, *, tracks: list | None = None,
                        transients: list | None = None, start_s: float = 0.0, end_s: float = np.inf,
                        peaks=None) -> Measured:
    """All :data:`SURFACE_DESCRIPTORS` of one resolution over ``frames`` (see :func:`select_frames`).

    ``tracks``/``transients`` are those of ``phonolab.tracking.describe`` for this resolution (``None``:
    the track/transient descriptors are UNMEASURABLE: they were not computed, which is not absence)."""
    names = list(SURFACE_DESCRIPTORS)
    values = np.full(len(names), np.nan)
    states = np.full(len(names), UNMEASURABLE, dtype=np.int8)
    position = {name: index for index, name in enumerate(names)}

    def put(name, value, *, absent=False):
        index = position[name]
        if absent:
            states[index] = ABSENT
        elif value is not None and np.isfinite(value):
            values[index], states[index] = float(value), PRESENT

    frames = np.asarray(frames, dtype=np.int64)
    count = len(frames)
    if count == 0:
        return Measured(names, values, states)
    rate = resolution.sample_rate
    frequencies = resolution.frequencies
    usable_bins = (frequencies > 0) & (frequencies < rate / 2)
    f = frequencies[usable_bins]
    # Parseval normalisation: 2 * sum_{k>0} |X_k|^2 / (N sum w^2) is the mean square of the windowed signal,
    # so energies of different resolutions are comparable (a stationary signal has the same energy)
    scale = 2.0 / (resolution.spec.size * float(np.sum(resolution.window ** 2)))
    power = resolution.power[frames][:, usable_bins] * scale
    floor = resolution.absolute_floor * scale
    frame_energy = power.sum(axis=1)
    alive = frame_energy > floor * power.shape[1]
    if not alive.any():
        return Measured(names, values, states)          # silence below the absolute floor: unmeasurable
    power, frames_alive = power[alive], frames[alive]
    count = len(frames_alive)
    centres = frame_centres(resolution)[frames_alive]
    mean_power = power.mean(axis=0)
    total = float(mean_power.sum())
    put("energy_db", 10 * np.log10(total))
    centroid, spread, skewness, kurtosis = _weighted_moments(f, mean_power)
    put("centroid_hz", centroid)
    put("spread_hz", spread)
    put("skewness", skewness)
    put("kurtosis", kurtosis)
    p = mean_power / total
    with np.errstate(divide="ignore", invalid="ignore"):
        put("entropy", float(-(p[p > 0] * np.log(p[p > 0])).sum() / np.log(len(p))))
        put("flatness", float(np.exp(np.mean(np.log(mean_power + 1e-300))) / np.mean(mean_power)))
    level = 10 * np.log10(np.maximum(mean_power, floor))
    octave = np.log2(f)
    put("spectral_slope_db_per_octave", float(np.polyfit(octave, level, 1)[0]))
    for index in range(len(OCTAVE_EDGES) - 1):
        band = (f >= OCTAVE_EDGES[index]) & (f < OCTAVE_EDGES[index + 1])
        if band.any():
            energy = float(mean_power[band].sum())
            if energy > floor * int(band.sum()):
                put(f"band{index}_rel_db", 10 * np.log10(energy / total))
            else:
                put(f"band{index}_rel_db", None, absent=True)     # measurable band, no energy above the floor
    bin_khz = resolution.bin_hz / 1000
    gradient = np.diff(level) / bin_khz
    put("spectral_gradient_db_per_khz", float(np.mean(np.abs(gradient))))
    put("spectral_curvature_db_per_khz2", float(np.mean(np.diff(level, 2)) / bin_khz ** 2) if len(level) > 2 else None)
    energy_db = 10 * np.log10(power.sum(axis=1))
    frame_centroids = (power @ f) / power.sum(axis=1)
    if count >= 3:
        put("energy_slope_db_per_s", float(_polyfit(centres, energy_db, 1)[0]))
        put("centroid_slope_hz_per_s", float(_polyfit(centres, frame_centroids, 1)[0]))
        surface = 10 * np.log10(np.maximum(power, floor))
        dt = float(np.median(np.diff(centres))) if count > 1 else np.nan
        dtt = np.diff(surface, 2, axis=0) / dt ** 2
        dff = np.diff(surface, 2, axis=1) / bin_khz ** 2
        dtf = np.diff(np.diff(surface, axis=0), axis=1) / (dt * bin_khz)
        put("surface_mixed_db_per_s_khz", float(np.mean(dtf)))
        rows, columns = min(dtt.shape[0], dtf.shape[0]), min(dff.shape[1], dtf.shape[1], dtt.shape[1])
        if rows and columns:
            hessian_det = dtt[:rows, :columns] * dff[:rows, :columns] - dtf[:rows, :columns] ** 2
            above = surface[1:1 + rows, 1:1 + columns] > 10 * np.log10(floor) + 1e-9
            if above.any():
                put("surface_saddle_fraction", float(np.mean(hessian_det[above] < 0)))
    if count >= 5:
        put("energy_curvature_db_per_s2", float(2 * _polyfit(centres, energy_db, 2)[0]))
    if count >= 2:
        step_ms = np.diff(centres) * 1000
        level_frames = 10 * np.log10(np.maximum(power, floor))
        put("flux_db", float(np.mean(np.sqrt(np.mean(np.diff(level_frames, axis=0) ** 2, axis=1)))))
        displacement = [_wasserstein(f, power[i], power[i + 1]) for i in range(count - 1)]
        put("energy_displacement_hz_per_ms", float(np.mean(np.asarray(displacement) / step_ms)))
        put("centroid_drift_hz_per_ms", float(np.mean(np.diff(frame_centroids) / step_ms)))
    # distributed regions (the same definition as phonolab.tracking.region_frame)
    region_counts, region_energy, bandwidths = [], [], []
    for frame in frames_alive:
        found = region_frame(resolution.power[frame], int(frame), 0.0, config=resolution.config,
                             frequencies=frequencies, bin_hz=resolution.bin_hz, window=resolution.spec.window,
                             absolute_floor=floor)
        region_counts.append(len(found))
        energy = sum(10 ** (item["energy_db"] / 10) for item in found)
        region_energy.append(energy / float(resolution.power[frame].sum()))
        bandwidths.extend(item["bandwidth_hz"] for item in found)
    put("regions_per_frame", float(np.mean(region_counts)))
    put("region_energy_fraction", float(np.mean(region_energy)))
    if bandwidths:
        put("region_bandwidth_hz", float(np.median(bandwidths)))
    else:
        put("region_bandwidth_hz", None, absent=True)
    if count >= 2:
        put("region_change_per_ms", float(np.sum(np.abs(np.diff(region_counts))) / max(np.ptp(centres) * 1000, 1e-9)))
    # individual structures: clean peaks of these frames
    if peaks is None:
        peaks = resolution.peaks()
    chosen = np.isin(peaks.frame, frames_alive)
    clean = chosen & ((peaks.flags & EXCLUDED_FLAGS) == 0)
    put("peaks_per_frame", float(clean.sum() / count))
    # energy of a sinusoid of amplitude A over the positive bins (Parseval): A^2 / 4 * N * sum(w^2)
    to_energy = 0.5                                   # mean square of a sinusoid of amplitude A: A^2 / 2
    selected_power = float(power.sum())
    peak_energy = float(np.sum(peaks.amplitude[clean] ** 2)) * to_energy
    put("peak_energy_fraction", min(1.0, peak_energy / selected_power))
    # tracks: clean points inside the frames
    if tracks is not None:
        selected_frames = set(frames_alive.tolist())
        inside = []
        for track in tracks:
            arrays = track["arrays"]
            mask = np.fromiter((frame in selected_frames for frame in arrays["frame"]), bool, len(arrays["frame"]))
            mask &= (arrays["flags"] & EXCLUDED_FLAGS) == 0
            if mask.any():
                slope = np.asarray(track["frequency"]["slope_hz_per_s"])[mask]
                inside.append((float(np.median(arrays["frequency"][mask])), float(np.median(arrays["amplitude"][mask])),
                               int(mask.sum()), slope[np.isfinite(slope)],
                               float(np.sum(arrays["amplitude"][mask] ** 2)) * to_energy))
        put("tracks", float(len(inside)))
        if count >= 5:
            long_tracks = sum(1 for item in inside if item[2] >= LONG_TRACK_POINTS)
            put("long_tracks", float(long_tracks) if long_tracks else None, absent=not long_tracks)
        slopes = np.concatenate([item[3] for item in inside]) if inside else np.empty(0)
        if len(slopes):
            put("track_slope_abs_hz_per_s", float(np.median(np.abs(slopes))))
        elif count >= 3:
            put("track_slope_abs_hz_per_s", None, absent=True)
        if len(inside) >= 2:
            strongest = sorted(inside, key=lambda item: -item[1])[:2]
            low, high = sorted(strongest, key=lambda item: item[0])
            put("track_ratio", high[0] / low[0] if low[0] > 0 else None)
            put("track_level_difference_db", 20 * np.log10(high[1] / low[1]))
        else:
            put("track_ratio", None, absent=True)
            put("track_level_difference_db", None, absent=True)
        put("track_energy_fraction", min(1.0, sum(item[4] for item in inside) / selected_power))
    if transients is not None:
        # a transient needs one window of look-ahead and one lag on each side: shorter intervals cannot show one
        span = float(np.ptp(centres)) if count > 1 else 0.0
        needed = 2 * resolution.spec.hop * max(1, resolution.spec.size // resolution.spec.hop) / rate
        hits = [item for item in transients if start_s <= item["time_s"] < end_s]
        if hits:
            put("transients", float(len(hits)))
        elif span >= needed:
            put("transients", None, absent=True)
    for name in ("tracks",):
        index = position[name]
        if states[index] == PRESENT and values[index] == 0:
            states[index], values[index] = ABSENT, np.nan
    return Measured(names, values, states)


def peak_persistence(short: Resolution, long: Resolution, frames_short: np.ndarray, peaks_short=None,
                     peaks_long=None) -> float | None:
    """Fraction of the clean peaks of the short resolution (in ``frames_short``) that have a clean peak of
    the long resolution within the long main-lobe half width, at the same window centre (+- half a long
    hop). ``None`` when no clean short peak exists."""
    peaks_short = short.peaks() if peaks_short is None else peaks_short
    peaks_long = long.peaks() if peaks_long is None else peaks_long
    chosen = np.isin(peaks_short.frame, frames_short) & ((peaks_short.flags & EXCLUDED_FLAGS) == 0)
    if not chosen.any():
        return None
    centres_short = frame_centres(short)[peaks_short.frame[chosen]]
    clean_long = (peaks_long.flags & EXCLUDED_FLAGS) == 0
    centres_long = frame_centres(long)
    long_frames = np.searchsorted(centres_long, centres_short)
    lobe = LOBE_HALF_WIDTH[long.spec.window] * long.bin_hz
    half_hop = long.spec.hop / long.sample_rate / 2
    by_frame: dict[int, np.ndarray] = {}
    for frame in np.unique(peaks_long.frame[clean_long]):
        by_frame[int(frame)] = peaks_long.frequency[clean_long & (peaks_long.frame == frame)]
    found = 0
    for centre, candidate, frequency in zip(centres_short, long_frames, peaks_short.frequency[chosen]):
        hit = False
        for frame in (candidate - 1, candidate):
            if 0 <= frame < len(centres_long) and abs(centres_long[frame] - centre) <= half_hop + 1e-12:
                near = by_frame.get(int(frame))
                if near is not None and np.any(np.abs(near - frequency) <= lobe):
                    hit = True
        found += hit
    return found / int(chosen.sum())


def cross_resolution(short: Measured, long: Measured, persistence: float | None) -> Measured:
    """Relations between two resolutions of the same interval and mode (see :data:`CROSS_DESCRIPTORS`)."""
    names = list(CROSS_DESCRIPTORS)
    values = np.full(len(names), np.nan)
    states = np.full(len(names), UNMEASURABLE, dtype=np.int8)

    def pair(name, a, b, function):
        index = names.index(name)
        sa, va = short.get(a)
        sb, vb = long.get(b)
        if sa == UNMEASURABLE or sb == UNMEASURABLE:
            return
        if sa == PRESENT and sb == PRESENT:
            value = function(va, vb)
            if np.isfinite(value):
                values[index], states[index] = value, PRESENT
                return
        states[index] = ABSENT

    pair("energy_change_db", "energy_db", "energy_db", lambda a, b: b - a)
    pair("centroid_change_hz", "centroid_hz", "centroid_hz", lambda a, b: b - a)
    pair("slope_change_db_per_octave", "spectral_slope_db_per_octave", "spectral_slope_db_per_octave", lambda a, b: b - a)
    pair("energy_slope_change_db_per_s", "energy_slope_db_per_s", "energy_slope_db_per_s", lambda a, b: b - a)
    pair("energy_curvature_change_db_per_s2", "energy_curvature_db_per_s2", "energy_curvature_db_per_s2", lambda a, b: b - a)
    pair("flux_ratio_log", "flux_db", "flux_db", lambda a, b: np.log(a / b) if a > 0 and b > 0 else np.nan)
    index = names.index("track_count_change")
    sa, va = short.get("tracks")
    sb, vb = long.get("tracks")
    if sa != UNMEASURABLE and sb != UNMEASURABLE:
        values[index] = (vb if sb == PRESENT else 0.0) - (va if sa == PRESENT else 0.0)
        states[index] = PRESENT
    index = names.index("peak_persistence")
    if short.get("energy_db")[0] != UNMEASURABLE and long.get("energy_db")[0] != UNMEASURABLE:
        if persistence is None:
            states[index] = ABSENT
        else:
            values[index], states[index] = persistence, PRESENT
    return Measured(names, values, states)


def interval_descriptors(analysis: Analysis, start_s: float, end_s: float, mode: str, *,
                         description: dict | None = None, peaks: list | None = None,
                         offset_s: float = 0.0) -> tuple[list[str], np.ndarray, np.ndarray]:
    """Every surface descriptor of every resolution and the relations of consecutive resolutions, for one
    interval, as flat ``(names, values, states)``; names are ``mode:res<ms>:<descriptor>`` and
    ``mode:x<ms>-<ms>:<relation>``. ``offset_s`` is added to the interval when the analysis does not start
    at time 0 of the interval's timeline (isolated analyses use 0 .. duration)."""
    names, values, states = [], [], []
    measured, chosen = [], []
    peaks = peaks if peaks is not None else [resolution.peaks() for resolution in analysis.resolutions]
    for index, resolution in enumerate(analysis.resolutions):
        frames = select_frames(resolution, start_s + offset_s, end_s + offset_s, mode)
        result = description["resolutions"][index] if description is not None else None
        item = surface_descriptors(resolution, frames, tracks=result["tracks"] if result else None,
                                   transients=result["transients"] if result else None,
                                   start_s=start_s + offset_s, end_s=end_s + offset_s, peaks=peaks[index])
        measured.append(item)
        chosen.append(frames)
        label = f"{mode}:res{resolution.spec.size * 1000 / resolution.sample_rate:g}"
        names += [f"{label}:{name}" for name in item.names]
        values.append(item.values)
        states.append(item.states)
    for index in range(len(measured) - 1):
        short, long = analysis.resolutions[index], analysis.resolutions[index + 1]
        persistence = peak_persistence(short, long, chosen[index], peaks[index], peaks[index + 1]) if len(chosen[index]) else None
        item = cross_resolution(measured[index], measured[index + 1], persistence)
        label = (f"{mode}:x{short.spec.size * 1000 / short.sample_rate:g}-"
                 f"{long.spec.size * 1000 / long.sample_rate:g}")
        names += [f"{label}:{name}" for name in item.names]
        values.append(item.values)
        states.append(item.states)
    return names, np.concatenate(values), np.concatenate(states)


__all__ = ["ABSENT", "PRESENT", "UNMEASURABLE", "STATE_NAMES", "MODES", "SURFACE_DESCRIPTORS",
           "CROSS_DESCRIPTORS", "Measured", "frame_centres", "select_frames", "surface_descriptors",
           "peak_persistence", "cross_resolution", "interval_descriptors", "TRUNCATED"]
