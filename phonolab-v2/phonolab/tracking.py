"""Stage C: component trajectories, descriptors, events, relations, transients and distributed regions.

Everything here consumes the per-resolution measurements of :mod:`phonolab.measurement` and never
creates a value where the measurement was not possible:

* :class:`Tracker` links peaks frame by frame (no fixed number of components, no frequency list). The
  frequency of every track is predicted from its own recent *clean* points (least-squares line in
  reassigned time), and peaks are assigned by minimum cost (Hungarian algorithm) inside a gate. Peaks
  flagged ``INTERFERENCE`` (two components in one lobe, e.g. at a crossing), ``IF_INCONSISTENT`` or
  ``OUTSIDE_LOBE`` are not attached to any track: the tracks have a gap there instead of an invented
  point, and keep their identity across the crossing because the prediction follows each track's own
  slope. ``NONSTATIONARY`` peaks (onsets, offsets) are attached as edge points but never used for
  prediction or fits. A track whose gap exceeds ``max_gap_frames`` ends.
* :func:`descriptors` fits local quadratics to the clean points of a track (frequency and log
  amplitude in reassigned time) and returns value, slope, curvature (second derivative) and their
  standard errors, inflection points, onset/offset times (half-amplitude crossings), duration and the
  phase deviation from the integrated frequency (phase jumps). Fits never span a gap.
* :func:`relations` compares tracks on their common clean frames (frequency distance and ratio,
  amplitude difference and ratio, co-modulation, onset order with uncertainty).
* :func:`transients` finds broadband onsets without stable peaks (spectral flux) and locates them with
  the reassigned time; :func:`regions` / :func:`region_tracks` describe distributed energy (noise
  bands) by edges, centroid, bandwidth, flatness and energy trajectories.
* :class:`StreamAnalyzer` produces, from audio pushed in arbitrary chunks, exactly the peaks and tracks
  of the offline causal analysis (``alignment="causal"``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment

from .measurement import (BELOW_FLOOR, IF_INCONSISTENT, INTERFERENCE, LOBE_HALF_WIDTH, NONSTATIONARY, OUTSIDE_LOBE,
                          TRUNCATED, UNRESOLVED,
                          Analysis, MeasureConfig, Peaks, Resolution)
from .fourier import SpectralEngine

EXCLUDED = INTERFERENCE | IF_INCONSISTENT | OUTSIDE_LOBE | BELOW_FLOOR
MIN_RELATION_POINTS = 5


# ----------------------------------------------------------------------------------------- tracks

@dataclass
class Track:
    id: int
    frames: list = field(default_factory=list)
    frame_times: list = field(default_factory=list)
    times: list = field(default_factory=list)
    frequencies: list = field(default_factory=list)
    amplitudes: list = field(default_factory=list)
    phases: list = field(default_factory=list)
    snr_db: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    gap: int = 0
    ended: bool = False
    last_slope: float = 0.0   # Hz/s of the latest prediction line
    clean_index: list = field(default_factory=list)  # positions of points appended with flags 0

    def append(self, peaks: Peaks, row: int) -> None:
        if int(peaks.flags[row]) == 0:
            self.clean_index.append(len(self.frames))
        self.frames.append(int(peaks.frame[row]))
        self.frame_times.append(float(peaks.frame_time[row]))
        self.times.append(float(peaks.time[row]))
        self.frequencies.append(float(peaks.frequency[row]))
        self.amplitudes.append(float(peaks.amplitude[row]))
        self.phases.append(float(peaks.phase[row]))
        self.snr_db.append(float(peaks.snr_db[row]))
        self.flags.append(int(peaks.flags[row]))
        self.gap = 0

    def arrays(self) -> dict:
        return {"frame": np.asarray(self.frames, dtype=np.int64), "frame_time": np.asarray(self.frame_times),
                "time": np.asarray(self.times), "frequency": np.asarray(self.frequencies),
                "amplitude": np.asarray(self.amplitudes), "phase": np.asarray(self.phases),
                "snr_db": np.asarray(self.snr_db), "flags": np.asarray(self.flags, dtype=np.int64)}

    def clean_points(self, count: int) -> tuple[np.ndarray, np.ndarray]:
        """The newest ``count`` points that were clean when appended (the tracker's own view)."""
        clean = self.clean_index[-count:][::-1]
        return (np.asarray([self.times[index] for index in clean]),
                np.asarray([self.frequencies[index] for index in clean]))

    def predict(self, time: float, points: int = 8) -> tuple[float, float]:
        """Predicted frequency at ``time`` (least-squares line through the last clean points) and its
        standard error (zero for exactly linear points)."""
        t, f = self.clean_points(points)
        count = len(t)
        self.last_slope = 0.0
        if count == 0:
            return self.frequencies[-1], float("inf")
        if count < 3:
            return float(f[0]), float("inf") if count == 1 else abs(float(f[0] - f[-1]))
        t, f = t.tolist(), f.tolist()   # a few points: plain floats are faster than array reductions
        centre = sum(t) / count
        mean = sum(f) / count
        x = [value - centre for value in t]
        sxx = sum(value * value for value in x)
        if sxx <= 0:
            return mean, float("inf")
        slope = sum(a * (b - mean) for a, b in zip(x, f)) / sxx
        self.last_slope = slope
        variance = sum((b - mean - slope * a) ** 2 for a, b in zip(x, f)) / (count - 2)
        error = math.sqrt(variance * (1 / count + (time - centre) ** 2 / sxx))
        return mean + slope * (time - centre), error


class Tracker:
    """Online peak-to-track assignment; the same object serves offline and streaming analysis.

    * Active tracks accept peaks within ``gate_bins`` bins of their prediction (widening with the gap).
    * Two tracks whose predictions come closer than the main-lobe half width (widened, for each track, by
      half the frequency its chirp sweeps during one window) cannot be separated at this
      resolution: the peaks between them are *merged* (one peak for two components) and are attached to
      neither track. The tracks stay *occluded* (no points) for up to ``max_occlusion_s`` and are
      reconnected to the peaks that reappear on their own predicted lines.
    * New tracks start only from clean peaks (flags 0).
    """

    def __init__(self, resolution_bin_hz: float, config: MeasureConfig, lobe_bins: float):
        self.bin_hz, self.config, self.lobe_bins = resolution_bin_hz, config, lobe_bins
        self.tracks: list[Track] = []
        self.active: list[Track] = []
        self.rejected = 0
        self.merged = 0
        self.merged_points: list[tuple[float, float]] = []  # (frame time, frequency) of merged peaks

    def _gate(self, track: Track, error: float) -> float:
        base = self.config.gate_bins * self.bin_hz
        if track.gap <= self.config.max_gap_frames:
            return base * (1 + track.gap)
        return base + 3 * error if np.isfinite(error) else 0.0

    def step(self, peaks: Peaks) -> None:
        """Process the peaks of exactly one frame (``peaks.frame`` all equal)."""
        usable = np.flatnonzero((peaks.flags & EXCLUDED) == 0)
        self.rejected += len(peaks) - len(usable)
        candidates = peaks.take(usable)
        assigned_tracks, assigned_peaks = set(), set()
        if len(candidates):
            time = float(np.median(candidates.time))
            predictions = [track.predict(time) for track in self.active]
            merged = np.zeros(len(candidates), dtype=bool)
            # Two components are unresolvable when their main lobes overlap: the static half width plus,
            # for each, half the frequency it sweeps during one window (a chirp widens its lobe).
            base = self.config.merge_lobes * self.lobe_bins * self.bin_hz
            window_s = 1.0 / self.bin_hz
            sweeps = [0.5 * abs(track.last_slope) * window_s for track in self.active]
            for i in range(len(self.active)):
                for j in range(i + 1, len(self.active)):
                    (fi, _), (fj, _) = predictions[i], predictions[j]
                    separation = base + sweeps[i] + sweeps[j]
                    if abs(fi - fj) < separation:
                        low, high = min(fi, fj) - separation / 2, max(fi, fj) + separation / 2
                        merged |= (candidates.frequency >= low) & (candidates.frequency <= high)
            self.merged += int(merged.sum())
            self.merged_points.extend(zip(candidates.frame_time[merged].tolist(), candidates.frequency[merged].tolist()))
            if self.active:
                cost = np.full((len(self.active), len(candidates)), np.inf)
                for row, (track, (predicted, error)) in enumerate(zip(self.active, predictions)):
                    gate = self._gate(track, error)
                    distance = np.abs(candidates.frequency - predicted)
                    level = np.abs(20 * np.log10(candidates.amplitude / track.amplitudes[-1]))
                    cost[row] = np.where((distance <= gate) & ~merged, distance / self.bin_hz + level / 6.0, np.inf)
                # only rows / columns with an admissible pair enter the assignment
                admissible = np.isfinite(cost)
                keep_rows, keep_columns = np.flatnonzero(admissible.any(axis=1)), np.flatnonzero(admissible.any(axis=0))
                pairs = []
                if len(keep_rows) == 1 and len(keep_columns) == 1:
                    pairs = [(keep_rows[0], keep_columns[0])]
                elif len(keep_rows) and len(keep_columns):
                    sub = cost[np.ix_(keep_rows, keep_columns)]
                    rows, columns = linear_sum_assignment(np.where(np.isfinite(sub), sub, 1e12))
                    pairs = [(keep_rows[row], keep_columns[column]) for row, column in zip(rows, columns)]
                for row, column in pairs:
                    if np.isfinite(cost[row, column]):
                        self.active[row].append(candidates, column)
                        assigned_tracks.add(row)
                        assigned_peaks.add(column)
            for column in range(len(candidates)):
                if column not in assigned_peaks and not merged[column] and candidates.flags[column] == 0:
                    track = Track(len(self.tracks))
                    track.append(candidates, column)
                    self.tracks.append(track)
                    assigned_tracks.add(len(self.active))
                    self.active.append(track)
        frame_step = self.config.max_gap_frames
        still = []
        for row, track in enumerate(self.active):
            if row not in assigned_tracks:
                track.gap += 1
            # an occluded track survives while its own prediction stays more precise than the gate
            occluded_ok = (track.gap * self._hop_s <= self.config.max_occlusion_s
                           and len(track.clean_points(3)[0]) >= 3
                           and track.predict(track.times[-1] + track.gap * self._hop_s)[1]
                           <= self.config.gate_bins * self.bin_hz / 3)
            if track.gap > frame_step and not occluded_ok:
                track.ended = True
            else:
                still.append(track)
        self.active = still

    _hop_s = 0.0

    def run(self, peaks: Peaks) -> list[Track]:
        if not len(peaks):
            return self.tracks
        order = np.argsort(peaks.frame, kind="stable")
        peaks = peaks.take(order)
        boundaries = np.flatnonzero(np.diff(peaks.frame)) + 1
        for chunk in np.split(np.arange(len(peaks)), boundaries):
            self.step(peaks.take(chunk))
        return self.tracks


def make_tracker(resolution_bin_hz: float, hop_s: float, config: MeasureConfig, window: str) -> Tracker:
    tracker = Tracker(resolution_bin_hz, config, LOBE_HALF_WIDTH[window])
    tracker._hop_s = hop_s
    return tracker


def track_resolution(resolution: Resolution) -> list[Track]:
    tracker = make_tracker(resolution.bin_hz, resolution.spec.hop / resolution.sample_rate, resolution.config,
                           resolution.spec.window)
    return tracker.run(resolution.peaks())


# ----------------------------------------------------------------------------------------- descriptors

def local_fit(t: np.ndarray, y: np.ndarray, half_width: int, *, causal: bool = False, degree: int = 2) -> dict:
    """Local polynomial (least squares) at every point: value, first and second derivative, standard errors.

    ``causal`` uses the points ``[i - 2 * half_width, i]`` (derivatives at the newest point, no future);
    otherwise ``[i - half_width, i + half_width]``. Points with fewer than ``degree + 2`` neighbours are NaN.
    """
    t = np.asarray(t, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    count = len(t)
    out = {key: np.full(count, np.nan) for key in ("value", "slope", "curvature", "value_se", "slope_se", "curvature_se")}
    if count < degree + 2:
        return out
    # all windows at once: rows = evaluation points, columns = window positions (masked at the edges)
    index = np.arange(count)
    lower = np.maximum(0, index - (2 * half_width if causal else half_width))
    upper = np.minimum(count - 1, index + (0 if causal else half_width))
    width = int((upper - lower).max()) + 1
    positions = lower[:, None] + np.arange(width)[None, :]
    mask = positions <= upper[:, None]
    positions = np.minimum(positions, count - 1)
    x = np.where(mask, t[positions] - t[:, None], 0.0)
    values = np.where(mask, y[positions], 0.0)
    scale = np.maximum(np.max(np.abs(x), axis=1, keepdims=True), 1e-300)   # conditioning: x / scale in [-1, 1]
    u = x / scale
    powers = np.stack([u ** p for p in range(degree + 1)], axis=2) * mask[:, :, None]
    normal = np.einsum("nwp,nwq->npq", powers, powers)
    rhs = np.einsum("nwp,nw->np", powers, values)
    points = mask.sum(axis=1)
    usable = (points >= degree + 2) & (np.abs(np.linalg.det(normal)) > 1e-12)
    if not usable.any():
        return out
    inverse = np.linalg.inv(normal[usable])
    coefficients = np.einsum("npq,nq->np", inverse, rhs[usable])
    fitted = np.einsum("nwp,np->nw", powers[usable], coefficients)
    rss = np.sum(((values[usable] - fitted) * mask[usable]) ** 2, axis=1)
    variance = rss / (points[usable] - (degree + 1))
    se = np.sqrt(np.maximum(np.diagonal(inverse, axis1=1, axis2=2), 0.0) * variance[:, None])
    s = scale[usable, 0]
    out["value"][usable], out["value_se"][usable] = coefficients[:, 0], se[:, 0]
    out["slope"][usable], out["slope_se"][usable] = coefficients[:, 1] / s, se[:, 1] / s
    if degree >= 2:
        out["curvature"][usable], out["curvature_se"][usable] = 2 * coefficients[:, 2] / s ** 2, 2 * se[:, 2] / s ** 2
    return out


def fit_half_width(config: MeasureConfig, frames_per_window: float) -> int:
    """Half width (frames) of the local fits: ``fit_half_width`` frames, and at least ``fit_windows``
    window lengths."""
    return int(max(config.fit_half_width, math.ceil(config.fit_windows * frames_per_window)))


def _segments(frames: np.ndarray, max_step: int = 1) -> list[np.ndarray]:
    """Index runs of consecutive frames (no gap): fits and derivatives never span a gap."""
    if not len(frames):
        return []
    cuts = np.flatnonzero(np.diff(frames) > max_step) + 1
    return np.split(np.arange(len(frames)), cuts)


def _crossing(times: np.ndarray, values: np.ndarray, level: float, rising: bool) -> float:
    """Linear interpolation of the first crossing of ``level`` (rising) or the last (falling)."""
    order = range(len(values) - 1) if rising else range(len(values) - 2, -1, -1)
    for index in order:
        a, b = values[index], values[index + 1]
        if rising and a < level <= b or (not rising and a >= level > b):
            return float(times[index] + (level - a) / (b - a) * (times[index + 1] - times[index]))
    return float("nan")


def trajectory_fits(data: dict, config: MeasureConfig, frames_per_window: float, *, causal: bool = False) -> dict:
    """Per-point local quadratic fits of frequency and log amplitude over the clean points of one track.

    Fit scale: at least one window length on each side (``fit_half_width``). Points closer than a window
    share most of their samples, so their errors are correlated; the least-squares standard errors are
    multiplied by sqrt(frames per window) (effective number of independent points = points / frames per
    window). Fits never span a gap. Deterministic: the stored track points regenerate them exactly."""
    count = len(data["frame"])
    clean_index = np.flatnonzero(np.asarray(data["flags"]) == 0)
    with np.errstate(divide="ignore"):
        level = 20 * np.log10(np.asarray(data["amplitude"], dtype=np.float64))
    keys = ("value", "slope", "curvature", "slope_se", "curvature_se")
    frequency = {key: np.full(count, np.nan) for key in keys}
    amplitude = {key: np.full(count, np.nan) for key in keys}
    half_width = fit_half_width(config, frames_per_window)
    inflation = math.sqrt(max(1.0, frames_per_window))
    for segment in _segments(np.asarray(data["frame"])[clean_index], max_step=1):
        index = clean_index[segment]
        if len(index) < 4:
            continue
        fit_f = local_fit(data["time"][index], data["frequency"][index], half_width, causal=causal)
        fit_a = local_fit(data["time"][index], level[index], half_width, causal=causal)
        for key in keys:
            factor = inflation if key.endswith("_se") else 1.0
            frequency[key][index] = fit_f[key] * factor
            amplitude[key][index] = fit_a[key] * factor
    return {"frequency": frequency, "amplitude": amplitude, "level_db": level, "half_width": half_width}


def phase_deviation(data: dict, config: MeasureConfig, half_width: int, bin_hz: float | None,
                    hop_s: float) -> tuple[np.ndarray, list[dict]]:
    """Phase advance minus 2 pi x integrated frequency between consecutive clean points, and the jumps."""
    clean_index = np.flatnonzero(np.asarray(data["flags"]) == 0)
    # phase deviation between consecutive clean points: phase advance minus 2 pi * integrated frequency.
    # Across a gap the mean frequency is the average of the medians of up to ``half_width`` clean points on
    # each side (exact for a linear trajectory, insensitive to the slightly perturbed points at the edge of
    # the gap); without a gap the trapezoid of the two points. A gap is bridged only while the frequency
    # tolerance (``if_tolerance_bins``) keeps the integrated advance within pi / 4.
    jumps, deviation = [], np.full(len(data["frame"]), np.nan)
    tolerance_hz = config.if_tolerance_bins * (bin_hz or 0.0)
    longest = 1 / (8 * tolerance_hz) if tolerance_hz > 0 else (config.max_gap_frames + 1) * hop_s
    frequencies = data["frequency"]
    for position, (a, b) in enumerate(zip(clean_index[:-1], clean_index[1:])):
        dt = data["frame_time"][b] - data["frame_time"][a]
        gap = data["frame"][b] - data["frame"][a]
        if dt > longest + 1e-12:
            continue
        if gap > 1:
            before = clean_index[max(0, position + 1 - half_width):position + 1]
            after = clean_index[position + 1:position + 1 + half_width]
            count = min(len(before), len(after))
            mean_frequency = 0.5 * (np.median(frequencies[before[-count:]]) + np.median(frequencies[after[:count]]))
        else:
            mean_frequency = 0.5 * (frequencies[a] + frequencies[b])
        advance = 2 * np.pi * mean_frequency * dt
        residual = (data["phase"][b] - data["phase"][a] - advance + np.pi) % (2 * np.pi) - np.pi
        deviation[b] = residual
        if abs(residual) > 0.3:
            jumps.append({"time_s": float(0.5 * (data["frame_time"][a] + data["frame_time"][b])),
                          "after_s": float(data["frame_time"][a]), "before_s": float(data["frame_time"][b]),
                          "radians": float(residual)})
    return deviation, jumps


def descriptors(track: Track, config: MeasureConfig, hop_s: float, *, causal: bool = False,
                resolution: Resolution | None = None) -> dict:
    """Measured trajectory descriptors of one track (clean points only for fits)."""
    data = track.arrays()
    clean = data["flags"] == 0
    result = {"id": track.id, "points": int(len(data["frame"])), "clean_points": int(clean.sum()),
              "first_frame": int(data["frame"][0]), "last_frame": int(data["frame"][-1])}
    clean_index = np.flatnonzero(clean)
    frames_per_window = resolution.spec.size / resolution.spec.hop if resolution is not None else 1.0
    fits = trajectory_fits(data, config, frames_per_window, causal=causal)
    frequency, amplitude, level, half_width = fits["frequency"], fits["amplitude"], fits["level_db"], fits["half_width"]
    result["frequency"] = {"mean": float(np.mean(data["frequency"][clean])) if clean.any() else None,
                           "slope_hz_per_s": frequency["slope"], "slope_se": frequency["slope_se"],
                           "curvature_hz_per_s2": frequency["curvature"], "curvature_se": frequency["curvature_se"]}
    result["amplitude"] = {"db": level, "slope_db_per_s": amplitude["slope"], "slope_se": amplitude["slope_se"],
                           "curvature_db_per_s2": amplitude["curvature"]}
    # inflection points: the curvature is significant (|value| > 2 SE) with one sign, then significant with
    # the other sign, within one gap-free run; the inflection is the zero crossing between the two (the
    # curvature is necessarily small next to the crossing, so significance is required on the flanks only)
    inflections = []
    curvature, se = frequency["curvature"], frequency["curvature_se"]
    for segment in _segments(data["frame"][clean_index], max_step=1):
        index = clean_index[segment]
        values, errors = curvature[index], se[index]
        significant = np.flatnonzero(np.isfinite(values) & (np.abs(values) > 2 * errors))
        for a, b in zip(significant[:-1], significant[1:]):
            if np.sign(values[a]) == np.sign(values[b]):
                continue
            between = np.arange(a, b + 1)
            signs = np.sign(values[between])
            change = np.flatnonzero(signs[:-1] * signs[1:] < 0)
            if not len(change):
                continue
            k = between[change[0]]
            t0, t1 = data["time"][index[k]], data["time"][index[k + 1]]
            c0, c1 = values[k], values[k + 1]
            inflections.append(float(t0 + c0 / (c0 - c1) * (t1 - t0)))
    result["frequency_inflections"] = inflections
    result["fit_half_width_frames"] = half_width
    # onset / offset: half-plateau crossings of the amplitude envelope of the STFT coefficient at the
    # component's own frequency (measured coefficients, not trajectory points), before the first and after
    # the last clean point. Plateau = median of the clean amplitudes. The search runs from one window
    # length before the track's first point (flagged or not) up to its first clean point, so flagged edge
    # points (unresolved, nonstationary) do not hide the crossing; symmetric for the offset.
    onset = offset = float("nan")
    if resolution is not None and clean.any():
        plateau = float(np.median(data["amplitude"][clean]))
        span = resolution.spec.size // resolution.spec.hop + 2
        first, last = clean_index[0], clean_index[-1]
        for edge, rising in ((first, True), (last, False)):
            frame = int(data["frame"][edge])
            frequency = float(data["frequency"][edge])
            column = int(round(frequency / resolution.bin_hz))
            rows = (np.arange(max(0, int(data["frame"][0]) - span), frame + 1) if rising
                    else np.arange(frame, min(len(resolution.times), int(data["frame"][-1]) + span + 1)))
            transform = abs(resolution.window_transform(np.array([resolution.frequencies[column] - frequency]))[0])
            envelope = 2 * np.abs(resolution.X[rows, column]) / transform
            value = _crossing(resolution.times[rows], envelope, 0.5 * plateau, rising=rising)
            if rising:
                onset = value
            else:
                offset = value
    result["onset_s"] = onset
    result["offset_s"] = offset
    result["onset_resolved"] = bool(np.isfinite(onset))
    result["offset_resolved"] = bool(np.isfinite(offset))
    result["duration_s"] = offset - onset if np.isfinite(onset) and np.isfinite(offset) else float("nan")
    result["time_uncertainty_s"] = hop_s / 2
    deviation, jumps = phase_deviation(data, config, half_width, resolution.bin_hz if resolution is not None else None, hop_s)
    result["phase_deviation"] = deviation
    result["phase_jumps"] = jumps
    result["arrays"] = data
    return result


def relations(described: list[dict], hop_s: float) -> list[dict]:
    """Pairwise relations on common clean frames; onset order only when separated beyond the uncertainty."""
    output = []
    for i in range(len(described)):
        for j in range(i + 1, len(described)):
            a, b = described[i], described[j]
            fa, fb = a["arrays"], b["arrays"]
            common, ia, ib = np.intersect1d(fa["frame"][fa["flags"] == 0], fb["frame"][fb["flags"] == 0], return_indices=True)
            ia = np.flatnonzero(fa["flags"] == 0)[ia]
            ib = np.flatnonzero(fb["flags"] == 0)[ib]
            entry = {"a": a["id"], "b": b["id"], "common_frames": int(len(common))}
            if len(common) >= 2:
                distance = fb["frequency"][ib] - fa["frequency"][ia]
                ratio = fb["frequency"][ib] / fa["frequency"][ia]
                level = 20 * np.log10(fb["amplitude"][ib] / fa["amplitude"][ia])
                times = fa["frame_time"][ia]
                entry.update({
                    "frequency_distance_hz": _summary(times, distance),
                    "frequency_ratio": _summary(times, ratio),
                    "amplitude_difference_db": _summary(times, level),
                    "amplitude_ratio": _summary(times, 10 ** (level / 20)),
                })
                if len(common) >= 5:
                    da, db = np.diff(fa["frequency"][ia]), np.diff(fb["frequency"][ib])
                    entry["frequency_comodulation"] = (float(np.corrcoef(da, db)[0, 1])
                                                       if np.std(da) > 0 and np.std(db) > 0 else None)
            for key in ("onset_s", "offset_s"):
                if np.isfinite(a[key]) and np.isfinite(b[key]):
                    difference = b[key] - a[key]
                    uncertainty = a["time_uncertainty_s"] + b["time_uncertainty_s"]
                    entry[key.replace("_s", "_difference_s")] = difference
                    entry[key.replace("_s", "_order")] = ("simultaneous" if abs(difference) <= uncertainty
                                                          else "a_first" if difference > 0 else "b_first")
            output.append(entry)
    return output


def _summary(times: np.ndarray, values: np.ndarray) -> dict:
    trend = float(np.polyfit(times - times.mean(), values, 1)[0]) if len(values) >= 3 and np.ptp(times) > 0 else None
    return {"mean": float(np.mean(values)), "std": float(np.std(values)), "min": float(np.min(values)),
            "max": float(np.max(values)), "trend_per_s": trend}


def event_order(described: list[dict]) -> list[dict]:
    """Appearance and disappearance events in time order, each with its uncertainty."""
    events = []
    for item in described:
        if np.isfinite(item["onset_s"]):
            events.append({"time_s": item["onset_s"], "kind": "appears", "track": item["id"],
                           "uncertainty_s": item["time_uncertainty_s"]})
        if np.isfinite(item["offset_s"]):
            events.append({"time_s": item["offset_s"], "kind": "disappears", "track": item["id"],
                           "uncertainty_s": item["time_uncertainty_s"]})
    return sorted(events, key=lambda event: event["time_s"])


# ----------------------------------------------------------------------------------------- transients and regions

def transients(resolution: Resolution) -> list[dict]:
    """Broadband onsets: spectral flux peaks, located by the power-weighted median reassigned time."""
    config = resolution.config
    level = 10 * np.log10(resolution.power + resolution.absolute_floor)
    # flux against the frame one window length earlier (windows that do not overlap): the same onset gives
    # a comparable flux at every resolution, instead of being spread over size/hop small increments
    lag = max(1, resolution.spec.size // resolution.spec.hop)
    flux = np.zeros(len(level))
    if len(level) > lag:
        flux[lag:] = np.mean(np.maximum(level[lag:] - level[:-lag], 0.0), axis=1)
    energy = 10 * np.log10(resolution.power.sum(axis=1) + resolution.absolute_floor)
    events = []
    for frame in range(lag, len(flux)):
        window = flux[max(0, frame - lag):frame + lag + 1]
        if flux[frame] < config.transient_flux_db or flux[frame] < window.max() or np.argmax(window) != frame - max(0, frame - lag):
            continue
        # bins that carry the new energy (risen by the flux threshold over the pre-onset frame); their
        # reassigned times, power weighted, place the event. The candidate frame with the smallest
        # spread of those times is the one whose window sees the event best.
        before = level[frame - lag]
        best = None
        for candidate in range(frame - lag + 1, min(len(flux), frame + lag + 1)):
            new = (level[candidate] - before >= config.transient_flux_db) & (resolution.power[candidate] > resolution.absolute_floor)
            if new.sum() < 3:
                continue
            reassigned = resolution.times[candidate] + resolution.time_shift[candidate, new]
            weights = resolution.power[candidate, new]
            order = np.argsort(reassigned)
            cumulative = np.cumsum(weights[order]) / weights.sum()
            median = float(reassigned[order][min(len(order) - 1, np.searchsorted(cumulative, 0.5))])
            spread = float(np.sqrt(np.average((reassigned - median) ** 2, weights=weights)))
            if best is None or spread < best[1]:
                best = (median, spread, candidate, new)
        if best is None:
            continue
        median, spread, candidate, new = best
        frequencies = resolution.frequencies[new]
        weights = resolution.power[candidate, new]
        # energy trajectory after the event, from the first frame whose window lies entirely after it
        # (for an exponential decay the windowed energy then decays at exactly the same rate)
        start = int(np.searchsorted(resolution.times, median + resolution.spec.size / resolution.sample_rate))
        stop = start + max(20, lag)
        following, times = energy[start:stop], resolution.times[start:stop]
        decay = float(np.polyfit(times, following, 1)[0]) if len(following) >= 3 else None
        events.append({"frame": int(frame), "time_s": median, "time_spread_s": spread, "flux_db": float(flux[frame]),
                       "low_hz": float(frequencies.min()), "high_hz": float(frequencies.max()),
                       "centroid_hz": float(np.average(frequencies, weights=weights)),
                       "energy_slope_db_per_s": decay, "resolution": resolution.spec.size})
    return events


def regions(resolution: Resolution, smooth_bins: int = 2, gap_bins: int = 2) -> list[dict]:
    """Per frame: contiguous bands of energy wider than a few main lobes (distributed, not peaks)."""
    config = resolution.config
    power = resolution.power
    kernel = np.ones(2 * smooth_bins + 1) / (2 * smooth_bins + 1)
    smoothed = np.apply_along_axis(lambda row: np.convolve(row, kernel, mode="same"), 1, power)
    floor = np.maximum(np.quantile(power, config.region_floor_quantile, axis=1), resolution.absolute_floor)
    with np.errstate(divide="ignore"):
        mask = 10 * np.log10(smoothed / floor[:, None]) >= config.region_snr_db
    minimum = config.min_region_lobes * 2 * LOBE_HALF_WIDTH[resolution.spec.window]
    found = []
    for frame in range(len(power)):
        bins = np.flatnonzero(mask[frame])
        if not len(bins):
            continue
        for run in np.split(bins, np.flatnonzero(np.diff(bins) > gap_bins + 1) + 1):
            low, high = int(run[0]), int(run[-1])
            if high - low + 1 < minimum:
                continue
            values = power[frame, low:high + 1]
            frequencies = resolution.frequencies[low:high + 1]
            centroid = float(np.average(frequencies, weights=values))
            # half-power edges: outermost frequencies where the smoothed power reaches half the in-band
            # median level (interpolated); the low/high detection edges include the skirts above the floor
            level = smoothed[frame, low:high + 1]
            half = 0.5 * float(np.median(level))
            inside = np.flatnonzero(level >= half)
            edges = []
            for index, step in ((inside[0], -1), (inside[-1], 1)):
                neighbour = index + step
                if 0 <= neighbour < len(level) and level[index] != level[neighbour]:
                    fraction = (level[index] - half) / (level[index] - level[neighbour])
                    edges.append(float(frequencies[index] + step * fraction * resolution.bin_hz))
                else:
                    edges.append(float(frequencies[index]))
            found.append({"frame": frame, "time_s": float(resolution.times[frame]),
                          "low_hz": float(resolution.frequencies[low]), "high_hz": float(resolution.frequencies[high]),
                          "half_power_low_hz": edges[0], "half_power_high_hz": edges[1],
                          "centroid_hz": centroid,
                          "bandwidth_hz": float(np.sqrt(np.average((frequencies - centroid) ** 2, weights=values))),
                          "energy_db": float(10 * np.log10(values.sum())),
                          "flatness": float(np.exp(np.mean(np.log(values + 1e-300))) / np.mean(values)),
                          "peakiness_db": float(10 * np.log10(values.max() / values.mean()))})
    return found


def region_tracks(found: list[dict], hop_s: float, overlap: float = 0.3) -> list[dict]:
    """Link per-frame regions with overlapping bands into trajectories (edges, centroid, energy)."""
    tracks: list[list[dict]] = []
    active: list[list[dict]] = []
    for frame in sorted({item["frame"] for item in found}):
        current = [item for item in found if item["frame"] == frame]
        used = set()
        next_active = []
        for track in active:
            last = track[-1]
            best, best_overlap = None, 0.0
            for index, item in enumerate(current):
                if index in used:
                    continue
                shared = min(last["high_hz"], item["high_hz"]) - max(last["low_hz"], item["low_hz"])
                width = min(last["high_hz"] - last["low_hz"], item["high_hz"] - item["low_hz"])
                fraction = shared / width if width > 0 else 0.0
                if fraction > best_overlap:
                    best, best_overlap = index, fraction
            if best is not None and best_overlap >= overlap and frame - last["frame"] <= 2:
                track.append(current[best])
                used.add(best)
                next_active.append(track)
        for index, item in enumerate(current):
            if index not in used:
                track = [item]
                tracks.append(track)
                next_active.append(track)
        active = next_active
    output = []
    for track in tracks:
        times = np.asarray([item["time_s"] for item in track])
        energy = np.asarray([item["energy_db"] for item in track])
        linear = 10 ** (energy / 10)
        plateau = float(np.median(linear))
        onset = _crossing(times, linear, 0.5 * plateau, rising=True) if len(track) > 1 else float("nan")
        offset = _crossing(times, linear, 0.5 * plateau, rising=False) if len(track) > 1 else float("nan")
        output.append({"frames": len(track), "start_s": float(times[0]), "end_s": float(times[-1]),
                       "onset_s": onset, "offset_s": offset,
                       "low_hz": float(np.median([item["low_hz"] for item in track])),
                       "high_hz": float(np.median([item["high_hz"] for item in track])),
                       "half_power_low_hz": float(np.median([item["half_power_low_hz"] for item in track])),
                       "half_power_high_hz": float(np.median([item["half_power_high_hz"] for item in track])),
                       "centroid_hz": float(np.median([item["centroid_hz"] for item in track])),
                       "bandwidth_hz": float(np.median([item["bandwidth_hz"] for item in track])),
                       "flatness": float(np.median([item["flatness"] for item in track])),
                       "energy_slope_db_per_s": float(np.polyfit(times, energy, 1)[0]) if len(track) >= 3 else None,
                       "trajectory": {"time_s": times.tolist(), "energy_db": energy.tolist(),
                                      "centroid_hz": [item["centroid_hz"] for item in track]}})
    return output


# ----------------------------------------------------------------------------------------- analysis of one record

def mark_unresolved(analysis: Analysis, peaks: list[Peaks], trackers: list[Tracker]) -> int:
    """Flag track points that are mixtures: at the same anchor a longer resolution shows two or more peaks
    within this resolution's main lobe, or its tracker merged two predicted tracks there.

    A single peak flagged as interference at a longer resolution is *not* evidence of a mixture: a strongly
    nonlinear frequency or amplitude modulation also bends the reassigned points of one component."""
    marked = 0
    rate = analysis.sample_rate
    evidence = []
    for found, tracker in zip(peaks, trackers):
        merged = np.asarray(tracker.merged_points).reshape(-1, 2)
        # peaks that measure a component (reassigned frequency inside the lobe, consistent with the
        # phase-lag frequency, energy centred in the frame): splatter around an abrupt event (a phase jump,
        # an onset) is not a second component
        # (a truncated frame at the record's edge is off-centre because of the zeros, not because of an event)
        event = ((found.flags & NONSTATIONARY) != 0) & ((found.flags & TRUNCATED) == 0)
        measured = found.take(((found.flags & (OUTSIDE_LOBE | IF_INCONSISTENT | BELOW_FLOOR)) == 0) & ~event)
        evidence.append({"peaks": (np.rint(measured.frame_time * rate).astype(np.int64), measured.frequency),
                         "merged": (np.rint(merged[:, 0] * rate).astype(np.int64), merged[:, 1])})
    for index, resolution in enumerate(analysis.resolutions[:-1]):
        width = LOBE_HALF_WIDTH[resolution.spec.window] * resolution.bin_hz
        for track in trackers[index].tracks:
            anchors = np.rint(np.asarray(track.frame_times) * rate).astype(np.int64)
            frequencies = np.asarray(track.frequencies)
            for longer, longer_resolution in zip(evidence[index + 1:], analysis.resolutions[index + 1:]):
                half_hop = longer_resolution.spec.hop // 2
                for kind, needed in (("peaks", 2), ("merged", 1)):
                    where, values = longer[kind]
                    if not len(where) or not len(anchors):
                        continue
                    order = np.argsort(where, kind="stable")
                    where, values = where[order], values[order]
                    lower = np.searchsorted(where, anchors - half_hop, side="left")
                    upper = np.searchsorted(where, anchors + half_hop, side="right")
                    span = int((upper - lower).max())
                    if span < needed:
                        continue
                    positions = lower[:, None] + np.arange(span)[None, :]
                    inside = positions < upper[:, None]
                    close = inside & (np.abs(values[np.minimum(positions, len(values) - 1)] - frequencies[:, None]) <= width)
                    for point in np.flatnonzero(close.sum(axis=1) >= needed):
                        if not track.flags[point] & UNRESOLVED:
                            track.flags[point] |= UNRESOLVED
                            marked += 1
    return marked


def describe(analysis: Analysis, *, causal: bool = False) -> dict:
    """Tracks, descriptors, events and relations of every resolution, plus transients and regions."""
    hop_s = analysis.base_hop / analysis.sample_rate
    output = {"resolutions": []}
    all_peaks = [resolution.peaks() for resolution in analysis.resolutions]
    trackers = []
    for resolution, peaks in zip(analysis.resolutions, all_peaks):
        tracker = make_tracker(resolution.bin_hz, resolution.spec.hop / resolution.sample_rate, resolution.config,
                               resolution.spec.window)
        tracker.run(peaks)
        trackers.append(tracker)
    all_tracks = [tracker.tracks for tracker in trackers]
    output["unresolved_points"] = mark_unresolved(analysis, all_peaks, trackers)
    for resolution, tracks in zip(analysis.resolutions, all_tracks):
        described = [descriptors(track, analysis.config, resolution.spec.hop / analysis.sample_rate, causal=causal,
                                 resolution=resolution)
                     for track in tracks if track.flags.count(0) >= 1]
        output["resolutions"].append({
            "size": resolution.spec.size, "hop": resolution.spec.hop, "seconds": resolution.spec.size / analysis.sample_rate,
            "tracks": described, "events": event_order(described),
            "relations": relations([item for item in described if item["clean_points"] >= MIN_RELATION_POINTS], hop_s),
            "transients": transients(resolution), "regions": region_tracks(regions(resolution), hop_s)})
    return output


# ----------------------------------------------------------------------------------------- streaming

class StreamAnalyzer:
    """Causal analysis of audio pushed in chunks: the same peaks and tracks as the offline causal analysis."""

    def __init__(self, sample_rate: int, config: MeasureConfig | None = None, engine: SpectralEngine | None = None):
        config = config or MeasureConfig(alignment="causal")
        if config.alignment != "causal":
            raise ValueError("Streaming needs alignment='causal'")
        self.sample_rate, self.config = sample_rate, config
        self.engine = engine or SpectralEngine("cpu", precision=config.precision)
        self.specs = config.specs(sample_rate)
        self.buffer = np.zeros(0)
        self.origin = 0
        self.received = 0
        self.next_frame = [0] * len(self.specs)
        self.trackers = [make_tracker(sample_rate / spec.size, spec.hop / sample_rate, config, spec.window)
                         for spec in self.specs]
        self.peaks: list[list[Peaks]] = [[] for _ in self.specs]
        self.latency_samples = [spec.size - 1 for spec in self.specs]

    def push(self, chunk: np.ndarray) -> list[Peaks]:
        """Append audio; return, per resolution, the peaks of the frames completed by this chunk."""
        chunk = np.asarray(chunk, dtype=np.float64)
        self.buffer = np.concatenate((self.buffer, chunk))
        self.received += len(chunk)
        produced = []
        for index, spec in enumerate(self.specs):
            last_anchor = self.received - 1
            frames = np.arange(self.next_frame[index], last_anchor // spec.hop + 1, dtype=np.int64)
            if not len(frames):
                produced.append(Peaks.empty())
                continue
            anchors = frames * spec.hop
            resolution = Resolution(self.buffer, self.sample_rate, spec, self.config, self.engine,
                                    anchors=anchors, origin=self.origin)
            peaks = resolution.peaks()
            peaks.frame = frames[peaks.frame]
            for frame in frames:
                self.trackers[index].step(peaks.take(peaks.frame == frame))
            self.peaks[index].append(peaks)
            self.next_frame[index] = int(frames[-1]) + 1
            produced.append(peaks)
        # keep only the history the next frames need (their window and the one-sample lag)
        needed = min(self.next_frame[i] * spec.hop - spec.offset - 1 for i, spec in enumerate(self.specs))
        drop = max(0, needed - self.origin)
        if drop:
            self.buffer = self.buffer[drop:]
            self.origin += drop
        return produced

    def all_peaks(self, index: int) -> Peaks:
        return Peaks.concatenate(self.peaks[index])

    def tracks(self, index: int) -> list[Track]:
        return self.trackers[index].tracks


def latency_report(config: MeasureConfig, sample_rate: int, timings: dict | None = None) -> list[dict]:
    """Audio needed before / after each measured quantity, minimal latency and causal feasibility."""
    rows = []
    for spec in config.specs(sample_rate):
        size, hop = spec.size, spec.hop
        half = fit_half_width(config, size / hop)
        centred_future = size - 1 - spec.size // 2 if config.alignment == "centered" else 0
        past = size - 1 - centred_future
        base = {"resolution_samples": size, "hop_samples": hop}
        per_frame = (timings or {}).get(size)
        entries = [
            ("complex_stft", past, centred_future, True),
            ("instantaneous_frequency_reassigned", past, centred_future, True),
            ("instantaneous_frequency_phase_lag", past + 1, centred_future, True),
            ("reassigned_time", past, centred_future, True),
            ("amplitude_phase", past, centred_future, True),
            ("peaks_and_flags", past + 1, centred_future, True),
            ("tracking_online", past + 1, centred_future, True),
            ("slope_curvature_centred_fit", past + half * hop, centred_future + half * hop, False),
            ("slope_curvature_causal_fit", past + 2 * half * hop, centred_future, True),
            ("onset_half_amplitude", past, centred_future + size, False),
            ("offset_half_amplitude", past + size, centred_future + size, False),
            ("phase_jump", past + hop, centred_future, True),
            ("transient_time", past + 2 * hop, centred_future + size + 2 * hop, False),
            ("distributed_region_frame", past, centred_future, True),
            ("relations_common_frames", past, centred_future, True),
        ]
        for name, before, after, causal in entries:
            rows.append({**base, "quantity": name, "past_samples": int(before), "future_samples": int(after),
                         "minimal_latency_s": after / sample_rate,
                         "causal_feasible": causal,
                         "frame_memory_bytes": int(4 * (size // 2 + 1) * 16),
                         "compute_s_per_second_of_audio": per_frame})
    return rows
