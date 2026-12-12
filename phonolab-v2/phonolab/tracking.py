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

from .measurement import (AMBIGUOUS, BELOW_FLOOR, CAUSE_NAMES, CROSS_FLAGS, ESTIMATOR_CAUSES, IF_INCONSISTENT,
                          INTERPRETATION_CAUSES,
                          INTERFERENCE, LOBE_HALF_WIDTH, NONSTATIONARY, OUTSIDE_LOBE, PHYSICAL_CAUSES, POWER_TINY,
                          TRUNCATED, UNRESOLVED, Analysis, MeasureConfig, Peaks, Resolution)

EXCLUDED = INTERFERENCE | IF_INCONSISTENT | OUTSIDE_LOBE | BELOW_FLOOR
MIN_RELATION_POINTS = 5


def local_valid(flags) -> np.ndarray:
    """Valid *local* measurements: no flag of the point's own resolution (the multiresolution flags,
    kept in ``cross_flags``, do not enter). Such points stay usable for research -- fits, relations, stage D
    -- whatever the longer windows show; they are not, by themselves, confirmed individual components."""
    return (np.asarray(flags) & ~CROSS_FLAGS) == 0


def confirmed_mask(arrays: dict) -> np.ndarray:
    """Points that are valid local measurements *and* not shown by a longer resolution to be a mixture or
    an undecided superposition (``cross_flags == 0``): confirmed individual components as far as the
    configured resolutions can check. A point no longer frame could check (status ``unavailable``, or the
    longest resolution) is not contradicted, but not checked either: the consumers that need the check
    require its coverage as well (:func:`phonolab.surfaces.unresolved_coverage`)."""
    flags = np.asarray(arrays["flags"])
    cross = np.asarray(arrays.get("cross_flags", np.zeros(len(flags), dtype=np.int64)))
    return local_valid(flags) & ((cross & CROSS_FLAGS) == 0)


# ----------------------------------------------------------------------------------------- tracks

def _cross_words(cross: list, positions: int) -> np.ndarray:
    from .crossres import to_words

    return to_words(cross, positions)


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
    flags: list = field(default_factory=list)   # local flags of the point's own resolution only
    cross: list = field(default_factory=list)   # packed cross-resolution statuses (phonolab.crossres.unpack)
    cross_flags: list = field(default_factory=list)   # UNRESOLVED / AMBIGUOUS from the longer resolutions
    gap: int = 0
    ended: bool = False
    last_slope: float = 0.0   # Hz/s of the latest prediction line
    clean_index: list = field(default_factory=list)  # absolute positions of points appended with flags 0
    base: int = 0             # absolute position of ``frames[0]`` (points before it were trimmed away)
    cross_positions: int = 0  # AC-18: longer resolutions whose statuses ``cross`` packs (set with the evidence)

    def append(self, peaks: Peaks, row: int) -> None:
        if int(peaks.flags[row]) == 0:
            self.clean_index.append(self.base + len(self.frames))
        self.frames.append(int(peaks.frame[row]))
        self.frame_times.append(float(peaks.frame_time[row]))
        self.times.append(float(peaks.time[row]))
        self.frequencies.append(float(peaks.frequency[row]))
        self.amplitudes.append(float(peaks.amplitude[row]))
        self.phases.append(float(peaks.phase[row]))
        self.snr_db.append(float(peaks.snr_db[row]))
        self.flags.append(int(peaks.flags[row]))
        self.cross.append(0)
        self.cross_flags.append(0)
        self.gap = 0

    def arrays(self) -> dict:
        return {"frame": np.asarray(self.frames, dtype=np.int64), "frame_time": np.asarray(self.frame_times),
                "time": np.asarray(self.times), "frequency": np.asarray(self.frequencies),
                "amplitude": np.asarray(self.amplitudes), "phase": np.asarray(self.phases),
                "snr_db": np.asarray(self.snr_db), "flags": np.asarray(self.flags, dtype=np.int64),
                # AC-18 (L13): exact for any number of longer resolutions (crossres.to_words / from_words)
                "cross": _cross_words(self.cross, self.cross_positions),
                "cross_flags": np.asarray(self.cross_flags, dtype=np.int64)}

    def clean_points(self, count: int) -> tuple[np.ndarray, np.ndarray]:
        """The newest ``count`` points that were clean when appended (the tracker's own view)."""
        clean = self.clean_index[-count:][::-1]
        return (np.asarray([self.times[index - self.base] for index in clean]),
                np.asarray([self.frequencies[index - self.base] for index in clean]))

    @property
    def end(self) -> int:
        """Absolute position after the newest point."""
        return self.base + len(self.frames)

    def trim(self, keep_from: int) -> None:
        """Forget the points before absolute position ``keep_from`` (bounded-memory streaming); the
        prediction needs only the newest clean points, which the caller keeps."""
        drop = min(len(self.frames), keep_from - self.base)
        if drop <= 0:
            return
        for name in ("frames", "frame_times", "times", "frequencies", "amplitudes", "phases", "snr_db", "flags", "cross",
                     "cross_flags"):
            del getattr(self, name)[:drop]
        self.base += drop
        self.clean_index = [index for index in self.clean_index if index >= self.base]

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
        #: excluded peaks by cause (a peak counts under each of its causes): physical limits demonstrated
        #: vs estimator limits -- the gaps a track has where it is not the component that is missing
        self.rejected_by_cause = {name: 0 for name in CAUSE_NAMES.values()}
        self.rejected_physical = 0       # at least one physical cause
        self.rejected_estimator_only = 0  # only estimator causes
        #: AC-03 (L19): only limits of interpretation (the decoded grid's bound without a certified quantization)
        self.rejected_interpretation_only = 0
        self.merged = 0
        self.merged_points: list[tuple[float, float]] = []  # (frame time, frequency) of merged peaks
        self.created = 0   # track ids: creation order (stable when finished tracks are handed out)

    def _gate(self, track: Track, error: float) -> float:
        base = self.config.gate_bins * self.bin_hz
        if track.gap <= self.config.max_gap_frames:
            return base * (1 + track.gap)
        return base + 3 * error if np.isfinite(error) else 0.0

    def step(self, peaks: Peaks) -> None:
        """Process the peaks of exactly one frame (``peaks.frame`` all equal)."""
        excluded = (peaks.flags & EXCLUDED) != 0
        usable = np.flatnonzero(~excluded)
        self.rejected += len(peaks) - len(usable)
        if excluded.any():
            causes = peaks.causes[excluded]
            for bit, name in CAUSE_NAMES.items():
                self.rejected_by_cause[name] += int(np.count_nonzero(causes & bit))
            physical = (causes & PHYSICAL_CAUSES) != 0
            self.rejected_physical += int(np.count_nonzero(physical))
            estimator = (causes & ESTIMATOR_CAUSES) != 0
            self.rejected_estimator_only += int(np.count_nonzero(~physical & estimator))
            self.rejected_interpretation_only += int(np.count_nonzero(
                ~physical & ~estimator & ((causes & INTERPRETATION_CAUSES) != 0)))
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
                    track = Track(self.created)
                    self.created += 1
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

    def rejection_summary(self) -> dict:
        return {"total": int(self.rejected), "physical": int(self.rejected_physical),
                "estimator_only": int(self.rejected_estimator_only),
                "interpretation_only": int(self.rejected_interpretation_only),
                "by_cause": {name: int(value) for name, value in self.rejected_by_cause.items()}}

    def run(self, peaks: Peaks, frame_count: int | None = None) -> list[Track]:
        """Step every frame in order. With ``frame_count`` the frames without any peak are stepped too
        (time passes for the active tracks: their gap grows), as in streaming."""
        order = np.argsort(peaks.frame, kind="stable")
        peaks = peaks.take(order)
        if frame_count is None:
            if not len(peaks):
                return self.tracks
            boundaries = np.flatnonzero(np.diff(peaks.frame)) + 1
            for chunk in np.split(np.arange(len(peaks)), boundaries):
                self.step(peaks.take(chunk))
            return self.tracks
        bounds = np.searchsorted(peaks.frame, np.arange(frame_count + 1))
        for frame in range(frame_count):
            self.step(peaks.take(slice(bounds[frame], bounds[frame + 1])))
        return self.tracks


def make_tracker(resolution_bin_hz: float, hop_s: float, config: MeasureConfig, window: str) -> Tracker:
    tracker = Tracker(resolution_bin_hz, config, LOBE_HALF_WIDTH[window])
    tracker._hop_s = hop_s
    return tracker


def track_resolution(resolution: Resolution) -> list[Track]:
    tracker = make_tracker(resolution.bin_hz, resolution.spec.hop / resolution.sample_rate, resolution.config,
                           resolution.spec.window)
    return tracker.run(resolution.peaks(), len(resolution.times))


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


_FIT_KEYS = ("value", "slope", "curvature", "value_se", "slope_se", "curvature_se")


def causal_fit_point(t: np.ndarray, y: np.ndarray) -> dict:
    """Quadratic least squares through the points ``(t, y)`` (oldest first), evaluated at the newest point:
    value, slope, curvature and standard errors. The causal fit of one point uses only that point and the
    ones before it; the streaming engine and :func:`trajectory_fits` call this same function on the same
    points, so their results are identical. Fewer than 4 points or a singular system: NaN."""
    out = dict.fromkeys(_FIT_KEYS, float("nan"))
    count = len(t)
    if count < 4:
        return out
    t = np.asarray(t, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    x = t - t[-1]
    scale = max(float(np.max(np.abs(x))), 1e-300)
    u = x / scale
    powers = np.stack((np.ones(count), u, u * u), axis=1)
    normal = powers.T @ powers
    if abs(np.linalg.det(normal)) <= 1e-12:
        return out
    inverse = np.linalg.inv(normal)
    coefficients = inverse @ (powers.T @ y)
    residual = y - powers @ coefficients
    variance = float(residual @ residual) / (count - 3)
    se = np.sqrt(np.maximum(np.diagonal(inverse), 0.0) * variance)
    out.update(value=float(coefficients[0]), value_se=float(se[0]), slope=float(coefficients[1] / scale),
               slope_se=float(se[1] / scale), curvature=float(2 * coefficients[2] / scale ** 2),
               curvature_se=float(2 * se[2] / scale ** 2))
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


def first_sign_change(times, values) -> float | None:
    """AC-22 (L22): time of the first zero crossing of ``values`` between two successive *nonzero* values of
    opposite sign, by linear interpolation of those two (``t0 + c0 / (c0 - c1) (t1 - t0)``). Exact zeros between
    them (a zero plateau, e.g. ``+, 0, -``) are skipped: the crossing lies on the support between the last
    value of one sign and the first of the other, which is where the interpolation puts it. A non-finite value
    is not measured, so no crossing is formed across it (as before L22). None when there is no sign change.
    Without zeros it is exactly the previous rule (the first adjacent pair with a negative product)."""
    times = np.asarray(times, dtype=float)
    values = np.asarray(values, dtype=float)
    previous = None
    for k in range(len(values)):
        value = values[k]
        if not math.isfinite(value):
            previous = None
            continue
        if value == 0:
            continue
        if previous is not None and (values[previous] > 0) != (value > 0):
            t0, t1, c0, c1 = times[previous], times[k], values[previous], value
            return float(t0 + c0 / (c0 - c1) * (t1 - t0))
        previous = k
    return None


def trajectory_fits(data: dict, config: MeasureConfig, frames_per_window: float, *, causal: bool = False) -> dict:
    """Per-point local quadratic fits of frequency and log amplitude over the locally valid points of one
    track (:func:`local_valid`: the multiresolution status does not remove a point from its trajectory).

    Fit scale: at least one window length on each side (``fit_half_width``). Points closer than a window
    share most of their samples, so their errors are correlated; the least-squares standard errors are
    multiplied by sqrt(frames per window) (effective number of independent points = points / frames per
    window). Fits never span a gap. Deterministic: the stored track points regenerate them exactly."""
    count = len(data["frame"])
    clean_index = np.flatnonzero(local_valid(data["flags"]))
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
        if causal:
            # point by point on the window [i - 2 * half_width, i]: the same function and the same points as
            # the streaming engine (phonolab.causal), so stored causal results regenerate exactly
            fit_f = {key: np.full(len(index), np.nan) for key in _FIT_KEYS}
            fit_a = {key: np.full(len(index), np.nan) for key in _FIT_KEYS}
            times, values, levels = data["time"][index], data["frequency"][index], level[index]
            for position in range(len(index)):
                lower = max(0, position - 2 * half_width)
                for target, series in ((fit_f, values), (fit_a, levels)):
                    for key, value in causal_fit_point(times[lower:position + 1], series[lower:position + 1]).items():
                        target[key][position] = value
        else:
            fit_f = local_fit(data["time"][index], data["frequency"][index], half_width)
            fit_a = local_fit(data["time"][index], level[index], half_width)
        for key in keys:
            factor = inflation if key.endswith("_se") else 1.0
            frequency[key][index] = fit_f[key] * factor
            amplitude[key][index] = fit_a[key] * factor
    return {"frequency": frequency, "amplitude": amplitude, "level_db": level, "half_width": half_width}


def phase_deviation(data: dict, config: MeasureConfig, half_width: int, bin_hz: float | None,
                    hop_s: float) -> tuple[np.ndarray, list[dict]]:
    """Phase advance minus 2 pi x integrated frequency between consecutive locally valid points, and the jumps."""
    clean_index = np.flatnonzero(local_valid(data["flags"]))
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
    """Measured trajectory descriptors of one track. Fits, onsets and phase use the locally valid points
    (``clean_points``); ``confirmed_points`` counts those the longer resolutions also confirm as one
    individual component, ``unresolved_points`` / ``ambiguous_points`` the others (C7: local quality and
    multiresolution status are reported separately)."""
    data = track.arrays()
    clean = local_valid(data["flags"])
    cross = np.asarray(data["cross_flags"])
    result = {"id": track.id, "points": int(len(data["frame"])), "clean_points": int(clean.sum()),
              "confirmed_points": int(np.sum(confirmed_mask(data))),
              "unresolved_points": int(np.sum(clean & ((cross & UNRESOLVED) != 0))),
              "ambiguous_points": int(np.sum(clean & ((cross & UNRESOLVED) == 0) & ((cross & AMBIGUOUS) != 0))),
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
    # curvature is necessarily small next to the crossing, so significance is required on the flanks only;
    # AC-22: values exactly zero between the flanks do not hide it, :func:`first_sign_change`)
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
            crossing = first_sign_change(data["time"][index[between]], values[between])
            if crossing is not None:
                inflections.append(crossing)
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
    """Pairwise relations on common locally valid frames (``confirmed_common_frames``: both points also
    confirmed by the longer resolutions); onset order only when separated beyond the uncertainty."""
    output = []
    for i in range(len(described)):
        for j in range(i + 1, len(described)):
            a, b = described[i], described[j]
            fa, fb = a["arrays"], b["arrays"]
            va, vb = local_valid(fa["flags"]), local_valid(fb["flags"])
            common, ia, ib = np.intersect1d(fa["frame"][va], fb["frame"][vb], return_indices=True)
            ia = np.flatnonzero(va)[ia]
            ib = np.flatnonzero(vb)[ib]
            both = confirmed_mask(fa)[ia] & confirmed_mask(fb)[ib]
            entry = {"a": a["id"], "b": b["id"], "common_frames": int(len(common)),
                     "confirmed_common_frames": int(both.sum())}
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

class FrameStore:
    """Per-frame rows of one resolution, addressed by absolute frame index.

    Offline the store holds every frame (views of the analysis matrices); in streaming it is a ring that
    the engine trims to the frames still needed (bounded memory). The transient and onset code reads the
    rows through the store, so both paths compute the same values from the same rows."""

    def __init__(self, lag: int, first_frame: int = 0):
        self.lag = lag
        self.first_frame = first_frame          # first frame of the record (flux is zero for the first lag frames)
        self.base = first_frame
        self.power: list = []
        self.magnitude: list = []
        self.time_shift: list = []
        self.level: list = []
        self.artifact_floor: list = []
        self.times: list = []
        self.anchors: list = []
        self.energy: list = []
        self.flux: list = []

    @property
    def end(self) -> int:
        return self.base + len(self.times)

    def append(self, anchor: int, time: float, power: np.ndarray, magnitude: np.ndarray, time_shift: np.ndarray,
               artifact_floor: float) -> None:
        """One frame; ``artifact_floor``: the frame's format + precision floor (power not above it may be
        an artifact), which also regularizes the logarithmic levels."""
        frame = self.end
        regular = max(float(artifact_floor), POWER_TINY)
        level = 10 * np.log10(power + regular)
        flux = 0.0
        if frame - self.lag >= self.first_frame:
            flux = float(np.mean(np.maximum(level - self.level[frame - self.lag - self.base], 0.0)))
        self.power.append(power)
        self.magnitude.append(magnitude)
        self.time_shift.append(time_shift)
        self.level.append(level)
        self.artifact_floor.append(float(artifact_floor))
        self.times.append(float(time))
        self.anchors.append(int(anchor))
        self.energy.append(float(10 * np.log10(power.sum() + regular)))
        self.flux.append(flux)

    def drop_before(self, frame: int) -> None:
        drop = min(len(self.times), frame - self.base)
        if drop <= 0:
            return
        for name in ("power", "magnitude", "time_shift", "level", "artifact_floor", "times", "anchors", "energy", "flux"):
            del getattr(self, name)[:drop]
        self.base += drop

    def row(self, name: str, frame: int):
        return getattr(self, name)[frame - self.base]

    def values(self, name: str, start: int, stop: int) -> np.ndarray:
        """Scalar column (times, anchors, energy, flux) for absolute frames ``[start, stop)`` (clipped)."""
        start, stop = max(start, self.base), min(stop, self.end)
        return np.asarray(getattr(self, name)[start - self.base:stop - self.base]) if stop > start else np.zeros(0)


def store_from_resolution(resolution: Resolution) -> FrameStore:
    """All frames of one analysed record (offline)."""
    lag = max(1, resolution.spec.size // resolution.spec.hop)
    store = FrameStore(lag)
    magnitude = np.abs(resolution.X)
    power, shift, artifact = resolution.power, resolution.time_shift, resolution.artifact_floor
    for frame in range(len(resolution.times)):
        store.append(int(resolution.anchors[frame]), resolution.times[frame], power[frame], magnitude[frame], shift[frame],
                     float(artifact[frame]))
    return store


def transient_at(store: FrameStore, frame: int, *, config: MeasureConfig, frequencies: np.ndarray, size: int,
                 sample_rate: int, final: bool):
    """The broadband onset at ``frame`` (dict), ``None`` (no onset there) or ``"wait"`` (streaming: the
    frames it needs have not arrived yet). Flux against the frame one window length earlier (windows that
    do not overlap), local maximum over +- one window; located by the power-weighted median reassigned time
    of the bins that carry the new energy; energy slope after the event from the first frame whose window
    lies entirely after it. ``available_s`` is the anchor time of the newest frame used."""
    lag = store.lag
    threshold = config.transient_flux_db
    if frame - lag < store.first_frame:
        return None
    if not final and store.end <= frame + lag:
        return "wait"
    flux = store.row("flux", frame)
    if flux < threshold:
        return None
    window = store.values("flux", max(store.first_frame, frame - lag), frame + lag + 1)
    if flux < window.max() or np.argmax(window) != frame - max(store.first_frame, frame - lag):
        return None
    before = store.row("level", frame - lag)
    best = None
    for candidate in range(frame - lag + 1, min(store.end, frame + lag + 1)):
        power = store.row("power", candidate)
        new = (store.row("level", candidate) - before >= threshold) & (power > store.row("artifact_floor", candidate))
        if new.sum() < 3:
            continue
        reassigned = store.row("times", candidate) + store.row("time_shift", candidate)[new]
        weights = power[new]
        order = np.argsort(reassigned)
        cumulative = np.cumsum(weights[order]) / weights.sum()
        median = float(reassigned[order][min(len(order) - 1, np.searchsorted(cumulative, 0.5))])
        spread = float(np.sqrt(np.average((reassigned - median) ** 2, weights=weights)))
        if best is None or spread < best[1]:
            best = (median, spread, candidate, new)
    if best is None:
        return None
    median, spread, candidate, new = best
    times = store.values("times", store.base, store.end)
    start = store.base + int(np.searchsorted(times, median + size / sample_rate))
    stop = start + max(20, lag)
    if not final and store.end < stop:
        return "wait"
    weights = store.row("power", candidate)[new]
    found = frequencies[new]
    following, following_times = store.values("energy", start, stop), store.values("times", start, stop)
    decay = float(np.polyfit(following_times, following, 1)[0]) if len(following) >= 3 else None
    newest = min(store.end, max(stop, frame + lag + 1)) - 1
    return {"frame": int(frame), "time_s": median, "time_spread_s": spread, "flux_db": float(flux),
            "low_hz": float(found.min()), "high_hz": float(found.max()),
            "centroid_hz": float(np.average(found, weights=weights)),
            "energy_slope_db_per_s": decay, "resolution": size,
            "available_s": store.row("anchors", newest) / sample_rate}


def transients(resolution: Resolution) -> list[dict]:
    """Broadband onsets of one analysed record (see :func:`transient_at`)."""
    store = store_from_resolution(resolution)
    events = []
    for frame in range(store.lag, store.end):
        found = transient_at(store, frame, config=resolution.config, frequencies=resolution.frequencies,
                             size=resolution.spec.size, sample_rate=resolution.sample_rate, final=True)
        if isinstance(found, dict):
            events.append(found)
    return events


def region_frame(power: np.ndarray, frame: int, time: float, *, config: MeasureConfig, frequencies: np.ndarray,
                 bin_hz: float, window: str, artifact_floor: float, smooth_bins: int = 2, gap_bins: int = 2) -> list[dict]:
    """Contiguous bands of one frame with energy wider than a few main lobes (distributed, not peaks).
    Uses this frame only (causal). ``artifact_floor``: the frame's format + precision floor (per bin)."""
    kernel = np.ones(2 * smooth_bins + 1) / (2 * smooth_bins + 1)
    smoothed = np.convolve(power, kernel, mode="same")
    floor = max(float(np.quantile(power, config.region_floor_quantile)), float(artifact_floor), POWER_TINY)
    with np.errstate(divide="ignore"):
        mask = 10 * np.log10(smoothed / floor) >= config.region_snr_db
    minimum = config.min_region_lobes * 2 * LOBE_HALF_WIDTH[window]
    found = []
    bins = np.flatnonzero(mask)
    if not len(bins):
        return found
    for run in np.split(bins, np.flatnonzero(np.diff(bins) > gap_bins + 1) + 1):
        low, high = int(run[0]), int(run[-1])
        if high - low + 1 < minimum:
            continue
        values = power[low:high + 1]
        band = frequencies[low:high + 1]
        centroid = float(np.average(band, weights=values))
        # half-power edges: outermost frequencies where the smoothed power reaches half the in-band
        # median level (interpolated); the low/high detection edges include the skirts above the floor
        level = smoothed[low:high + 1]
        half = 0.5 * float(np.median(level))
        inside = np.flatnonzero(level >= half)
        edges = []
        for index, step in ((inside[0], -1), (inside[-1], 1)):
            neighbour = index + step
            if 0 <= neighbour < len(level) and level[index] != level[neighbour]:
                fraction = (level[index] - half) / (level[index] - level[neighbour])
                edges.append(float(band[index] + step * fraction * bin_hz))
            else:
                edges.append(float(band[index]))
        found.append({"frame": frame, "time_s": float(time),
                      "low_hz": float(frequencies[low]), "high_hz": float(frequencies[high]),
                      "half_power_low_hz": edges[0], "half_power_high_hz": edges[1],
                      "centroid_hz": centroid,
                      "bandwidth_hz": float(np.sqrt(np.average((band - centroid) ** 2, weights=values))),
                      "energy_db": float(10 * np.log10(values.sum())),
                      "flatness": float(np.exp(np.mean(np.log(values + 1e-300))) / np.mean(values)),
                      "peakiness_db": float(10 * np.log10(values.max() / values.mean()))})
    return found


def regions(resolution: Resolution, smooth_bins: int = 2, gap_bins: int = 2) -> list[dict]:
    """Per frame: contiguous bands of energy wider than a few main lobes (distributed, not peaks)."""
    found = []
    power = resolution.power
    for frame in range(len(power)):
        found.extend(region_frame(power[frame], frame, resolution.times[frame], config=resolution.config,
                                  frequencies=resolution.frequencies, bin_hz=resolution.bin_hz,
                                  window=resolution.spec.window, artifact_floor=float(resolution.artifact_floor[frame]),
                                  smooth_bins=smooth_bins, gap_bins=gap_bins))
    return found


class RegionLinker:
    """Online linking of per-frame regions with overlapping bands into region trajectories.

    A region trajectory continues into a frame when a region there overlaps its last band by ``overlap``
    (fraction of the narrower band) within 2 frames; frames without any region do not interrupt it. A
    trajectory is complete when it can no longer continue: at a frame with regions that does not continue
    it, or 3 frames after its last region. Offline and streaming use this same object."""

    def __init__(self, overlap: float = 0.3):
        self.overlap = overlap
        self.active: list[list[dict]] = []
        self.created = 0

    def step(self, frame: int, current: list[dict]) -> list[tuple[int, list[dict], int]]:
        """Process one frame (possibly without regions); return the trajectories completed at it as
        ``(creation index, regions, frame at which completion is known)``."""
        completed = []
        if not current:
            still = []
            for order, track in self.active:
                if frame - track[-1]["frame"] > 2:
                    completed.append((order, track, frame))
                else:
                    still.append((order, track))
            self.active = still
            return completed
        used = set()
        next_active = []
        for order, track in self.active:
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
            if best is not None and best_overlap >= self.overlap and frame - last["frame"] <= 2:
                track.append(current[best])
                used.add(best)
                next_active.append((order, track))
            else:
                completed.append((order, track, frame))
        for index, item in enumerate(current):
            if index not in used:
                next_active.append((self.created, [item]))
                self.created += 1
        self.active = next_active
        return completed

    def finish(self, frame: int) -> list[tuple[int, list[dict], int]]:
        completed = [(order, track, frame) for order, track in self.active]
        self.active = []
        return completed


def region_summary(track: list[dict]) -> dict:
    """Edges, centroid, bandwidth, flatness and energy trajectory of one linked region trajectory."""
    times = np.asarray([item["time_s"] for item in track])
    energy = np.asarray([item["energy_db"] for item in track])
    linear = 10 ** (energy / 10)
    plateau = float(np.median(linear))
    onset = _crossing(times, linear, 0.5 * plateau, rising=True) if len(track) > 1 else float("nan")
    offset = _crossing(times, linear, 0.5 * plateau, rising=False) if len(track) > 1 else float("nan")
    return {"frames": len(track), "start_s": float(times[0]), "end_s": float(times[-1]),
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
                           "centroid_hz": [item["centroid_hz"] for item in track]}}


def region_tracks(found: list[dict], hop_s: float, overlap: float = 0.3) -> list[dict]:
    """Link per-frame regions with overlapping bands into trajectories (edges, centroid, energy)."""
    linker = RegionLinker(overlap)
    completed = []
    by_frame: dict[int, list[dict]] = {}
    for item in found:
        by_frame.setdefault(item["frame"], []).append(item)
    for frame in sorted(by_frame):
        completed.extend(linker.step(frame, by_frame[frame]))
    completed.extend(linker.finish(max(by_frame, default=0) + 1))
    return [region_summary(track) for _, track, _ in sorted(completed, key=lambda item: item[0])]


# ----------------------------------------------------------------------------------------- analysis of one record

def evidence_mask(flags: np.ndarray) -> np.ndarray:
    """Peaks that measure a component (reassigned frequency inside the lobe, consistent with the phase-lag
    frequency, energy centred in the frame). Splatter around an abrupt event (a phase jump, an onset) is
    not a second component; a truncated frame at the record's edge is off-centre because of the zeros,
    not because of an event."""
    flags = np.asarray(flags)
    event = ((flags & NONSTATIONARY) != 0) & ((flags & TRUNCATED) == 0)
    return ((flags & (OUTSIDE_LOBE | IF_INCONSISTENT | BELOW_FLOOR)) == 0) & ~event


def centre_shift(spec) -> int:
    """Samples from a frame's anchor to its window centre: 0 centred, -(size/2 - 1) causal. Measurements
    of different resolutions are compared at the same *physical* time (window centre), never at the same
    frame index or window end."""
    return spec.size // 2 - spec.offset


def lobe_residual(resolution: Resolution, peaks: Peaks):
    """Lobe residual of one resolution (:class:`phonolab.crossres.LobeResidual`), every frame in order."""
    from .crossres import LobeResidual
    from .fourier import window_values

    spec, rate = resolution.spec, resolution.sample_rate
    residual = LobeResidual(spec, rate, window_values(spec, "float64"))
    shift = centre_shift(spec)
    # a peak claims one sinusoid for its lobe only when it is a valid local measurement (a flagged peak
    # claims nothing: its lobe is neither explained nor contradicted)
    clean = peaks.take(np.flatnonzero(local_valid(peaks.flags)))
    clean = clean.take(np.argsort(clean.frame, kind="stable"))
    bounds = np.searchsorted(clean.frame, np.arange(len(resolution.times) + 1))
    for frame in range(len(resolution.times)):
        rows = clean.take(slice(bounds[frame], bounds[frame + 1]))
        centre = int(resolution.anchors[frame]) + shift
        frequency, chirp = model_parameters(rows, centre, rate)
        residual.add_frame(int(resolution.starts[frame]), resolution.X[frame], frequency, chirp, rows.amplitude,
                           rows.phase, rows.bin, rows.frequency)
    return residual


def model_parameters(rows: Peaks, centre: int, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """Frequency at the window centre and chirp rate of valid peaks, for the *synthesis* of the lobe model.
    Where no chirp rate was retained (the chirp model did not predict the neighbour coefficients better than
    the stationary one, or the points do not spread) the data selected ``c = 0`` for that frame; this is the
    synthesis model only, never evidence that the component is stationary (``LongFrame.stationary``)."""
    chirp = np.where(np.isfinite(rows.chirp_rate), rows.chirp_rate, 0.0)
    return rows.frequency - chirp * (rows.time - centre / rate), chirp


def long_frames(resolution: Resolution, peaks: Peaks, merged: np.ndarray):
    """Evidence of every frame of a longer resolution (:class:`phonolab.crossres.LongFrame`): the evidence
    peaks (:func:`evidence_mask`) with their local validity (``clean``), and the frames of the half window
    before each one (interval stationarity; past only, as in the causal engine)."""
    from .crossres import LongFrame, line_fit, resolution_bins
    from .fourier import window_values

    rate = resolution.sample_rate
    shift = centre_shift(resolution.spec)
    measured = peaks.take(np.flatnonzero(evidence_mask(peaks.flags)))
    order = np.argsort(measured.frame, kind="stable")
    measured = measured.take(order)
    count = len(resolution.times)
    bounds = np.searchsorted(measured.frame, np.arange(count + 1))
    merged = np.asarray(merged, dtype=np.float64).reshape(-1, 2)
    merged_frames = np.searchsorted(resolution.anchors, np.rint(merged[:, 0] * rate).astype(np.int64))
    merged_order = np.argsort(merged_frames, kind="stable")
    merged_frames, merged_frequency = merged_frames[merged_order], merged[merged_order, 1]
    merged_bounds = np.searchsorted(merged_frames, np.arange(count + 1))
    floor, X = resolution.floor, resolution.X
    lobe_hz = LOBE_HALF_WIDTH[resolution.spec.window] * resolution.bin_hz
    centres = resolution.anchors + shift
    back = resolution.spec.size // 2
    window = window_values(resolution.spec, "float64")
    lobe_bins = int(LOBE_HALF_WIDTH[resolution.spec.window])
    resolve_hz = resolution_bins(resolution.spec.window) * resolution.bin_hz
    frames = []
    for frame in range(count):
        rows = measured.take(slice(bounds[frame], bounds[frame + 1]))
        single = _line_fit_later(window, X, frame, rate, rows, int(centres[frame]), float(floor[frame]),
                                 resolution.config.snr_db, lobe_bins, line_fit)
        frames.append(LongFrame(int(resolution.anchors[frame]) + shift, int(resolution.starts[frame]), rows.frequency,
                                rows.bin, X[frame, rows.bin], float(floor[frame]),
                                merged_frequency[merged_bounds[frame]:merged_bounds[frame + 1]], lobe_hz,
                                resolution.bin_hz, resolution.spec.size, rows.chirp_rate, rows.time * rate,
                                resolution.spec.hop, _history_of(frames, centres, frame, back),
                                local_valid(rows.flags), resolve_hz, single))
    return frames


def _history_of(frames: list, centres: np.ndarray, frame: int, back: int):
    """The frames (built before ``frame``) whose centres lie in ``[centre - back, centre)``, oldest first."""
    first = int(np.searchsorted(centres[:frame], centres[frame] - back, side="left"))
    return lambda: frames[first:frame]


def _line_fit_later(window, X, frame, rate, rows, centre, floor, snr_db, lobe_bins, line_fit):
    """:func:`phonolab.crossres.line_fit` of one frame, evaluated only if a decision needs it."""
    def compute():
        frequency, chirp = model_parameters(rows, centre, rate)
        return line_fit(window, X[frame], rate, frequency, chirp, rows.amplitude, rows.phase, rows.bin, floor,
                        snr_db, lobe_bins)
    return compute


def mark_unresolved(analysis: Analysis, peaks: list[Peaks], trackers: list[Tracker]) -> int:
    """Cross-resolution evidence of every track point (:mod:`phonolab.crossres`, revision C7): the points
    where both resolutions show two components inside the point's lobe get ``UNRESOLVED``; the points whose
    longer-window content admits several physical interpretations (one modulated component or several
    components), shows only unreliable peaks, or where two components shown before are inferred to cross,
    get ``AMBIGUOUS``. These multiresolution flags go to ``track.cross_flags``, never to ``track.flags``
    (the local measurement quality stays separate and researchable, :func:`local_valid`). Each point keeps
    the status found with every longer resolution in ``track.cross``. Returns the number of ``UNRESOLVED``
    points (:func:`cross_resolution_evidence` returns every count)."""
    return cross_resolution_evidence(analysis, peaks, trackers)["unresolved"]


def cross_resolution_evidence(analysis: Analysis, peaks: list[Peaks], trackers: list[Tracker]) -> dict:
    from . import crossres
    from .fourier import window_values

    rate = analysis.sample_rate
    resolutions = analysis.resolutions
    snr_db = analysis.config.snr_db
    count = len(resolutions)
    longer = [None] + [long_frames(resolution, found, tracker.merged_points)
                       for resolution, found, tracker in zip(resolutions[1:], peaks[1:], trackers[1:])]
    windows = [window_values(resolution.spec, "float64") for resolution in resolutions]
    totals = {"unresolved": 0, "ambiguous": 0, "by_resolution": []}
    for index in range(count - 1):
        resolution = resolutions[index]
        model = lobe_residual(resolution, peaks[index])
        shift = centre_shift(resolution.spec)
        statuses: dict[int, list[list[int]]] = {}
        mixtures: dict[int, list[int]] = {}
        centres_of: dict[int, np.ndarray] = {}
        for track in trackers[index].tracks:
            centres = np.rint(np.asarray(track.frame_times) * rate).astype(np.int64) + shift
            centres_of[track.id] = centres
            # UNAVAILABLE until a longer frame is checked (no frame within half a hop: nothing is claimed)
            statuses[track.id] = [[crossres.UNAVAILABLE] * (count - index - 1) for _ in range(len(centres))]
        for offset, target in enumerate(range(index + 1, count)):
            frames = longer[target]
            long_resolution = resolutions[target]
            long_centres = np.asarray([frame.centre for frame in frames], dtype=np.int64)
            half_hop = long_resolution.spec.hop // 2
            spectra: dict = {}
            for track in trackers[index].tracks:
                centres = centres_of[track.id]
                nearest = _nearest(long_centres, centres, half_hop)
                for point, (frame_index, centre) in enumerate(zip(nearest, centres)):
                    if frame_index < 0:
                        continue
                    status, _ = crossres.classify(model, frames[frame_index], track.frequencies[point], int(centre),
                                                  snr_db, windows[target], spectra, frame_index, resolution.spec.hop)
                    statuses[track.id][point][offset] = status
                    # two components shown (demonstrated, or one of the admissible interpretations): a later
                    # merged peak in the lobe may be their crossing
                    if status in (crossres.MIXTURE, crossres.ALTERNATIVES):
                        mixtures.setdefault(track.id, []).append(int(centre))
        # crossings: a merged peak of the longer tracker inside the lobe, after a demonstrated mixture of the
        # same track within one longer window
        for offset, target in enumerate(range(index + 1, count)):
            frames = longer[target]
            long_centres = np.asarray([frame.centre for frame in frames], dtype=np.int64)
            reach = resolutions[target].spec.size
            for track in trackers[index].tracks:
                earlier = sorted(mixtures.get(track.id, []))
                if not earlier:
                    continue
                centres = centres_of[track.id]
                nearest = _nearest(long_centres, centres, resolutions[target].spec.hop // 2)
                for point, (frame_index, centre) in enumerate(zip(nearest, centres)):
                    if frame_index < 0 or statuses[track.id][point][offset] in (crossres.MIXTURE,
                                                                                 crossres.ALTERNATIVES):
                        continue
                    if not crossres.crossing(frames[frame_index], track.frequencies[point], model.lobe_hz):
                        continue
                    k = bisect_left_int(earlier, int(centre))
                    if k > 0 and earlier[k - 1] >= centre - reach:
                        statuses[track.id][point][offset] = crossres.CROSSING
        tally = {name: 0 for name in crossres.STATUS_NAMES}
        for track in trackers[index].tracks:
            track.cross_positions = count - index - 1
            for point, found in enumerate(statuses[track.id]):
                track.cross[point] = crossres.pack(found)
                decisive = crossres.combined(found)
                tally[crossres.STATUS_NAMES[decisive]] += 1
                flag = crossres.flag_of(decisive)
                track.cross_flags[point] = flag                 # separate from the local quality flags
                if flag == UNRESOLVED:
                    totals["unresolved"] += 1
                elif flag:
                    totals["ambiguous"] += 1
        totals["by_resolution"].append({"size": resolution.spec.size, "points_by_status": tally})
    return totals


def bisect_left_int(values: list[int], value: int) -> int:
    import bisect

    return bisect.bisect_left(values, value)


def _nearest(centres: np.ndarray, targets: np.ndarray, half_hop: int) -> np.ndarray:
    """Index of the frame whose centre is nearest each target (ties: the earlier frame), -1 when none is
    within ``half_hop`` samples."""
    if not len(centres):
        return np.full(len(targets), -1, dtype=np.int64)
    right = np.clip(np.searchsorted(centres, targets, side="left"), 0, len(centres) - 1)
    left = np.clip(right - 1, 0, len(centres) - 1)
    use_left = np.abs(centres[left] - targets) <= np.abs(centres[right] - targets)
    chosen = np.where(use_left, left, right)
    return np.where(np.abs(centres[chosen] - targets) <= half_hop, chosen, -1)


def describe(analysis: Analysis, *, causal: bool | None = None) -> dict:
    """Tracks, descriptors, events and relations of every resolution, plus transients and regions.

    ``causal`` (default: ``analysis.config.alignment == "causal"``) runs the causal engine
    (:mod:`phonolab.causal`): every value then uses only audio up to its ``available_s`` and equals the
    streaming result. A causal analysis must never be described with centred (future) fits."""
    if causal is None:
        causal = analysis.config.alignment == "causal"
    if causal:
        if analysis.config.alignment != "causal":
            raise ValueError("A causal description needs a causal analysis (alignment='causal')")
        from .causal import describe_causal

        return describe_causal(analysis)
    if analysis.config.alignment == "causal":
        raise ValueError("A causal analysis is described causally (describe(..., causal=True))")
    hop_s = analysis.base_hop / analysis.sample_rate
    output = {"resolutions": []}
    all_peaks = [resolution.peaks() for resolution in analysis.resolutions]
    trackers = []
    for resolution, peaks in zip(analysis.resolutions, all_peaks):
        tracker = make_tracker(resolution.bin_hz, resolution.spec.hop / resolution.sample_rate, resolution.config,
                               resolution.spec.window)
        tracker.run(peaks, len(resolution.times))
        trackers.append(tracker)
    all_tracks = [tracker.tracks for tracker in trackers]
    evidence = cross_resolution_evidence(analysis, all_peaks, trackers)
    output["unresolved_points"] = evidence["unresolved"]
    output["ambiguous_points"] = evidence["ambiguous"]
    output["cross_resolution"] = evidence["by_resolution"]
    for resolution, tracks, tracker in zip(analysis.resolutions, all_tracks, trackers):
        described = [descriptors(track, analysis.config, resolution.spec.hop / analysis.sample_rate,
                                 resolution=resolution)
                     for track in tracks if track.flags.count(0) >= 1]
        output["resolutions"].append({
            "size": resolution.spec.size, "hop": resolution.spec.hop, "seconds": resolution.spec.size / analysis.sample_rate,
            "tracks": described, "events": event_order(described),
            "relations": relations([item for item in described if item["clean_points"] >= MIN_RELATION_POINTS], hop_s),
            "transients": transients(resolution), "regions": region_tracks(regions(resolution), hop_s),
            "rejected_peaks": tracker.rejection_summary()})
    return output


# ----------------------------------------------------------------------------------------- streaming

def __getattr__(name):
    if name in ("StreamAnalyzer", "CausalEngine"):
        from . import causal

        return getattr(causal, name)
    raise AttributeError(name)


def latency_report(config: MeasureConfig, sample_rate: int, timings: dict | None = None) -> list[dict]:
    """Audio needed before / after each measured quantity, minimal latency and causal feasibility.

    ``future_samples`` counts samples after the physical time the quantity describes (the window centre of
    its frame). For a causal analysis the definitions are those of :mod:`phonolab.causal`; quantities whose
    latency depends on the signal (offset, final relations) report ``latency_kind = "at_track_end"`` and the
    minimal delay after the end of the track. Every causal value also carries its own ``available_s``.
    """
    rows = []
    specs = config.specs(sample_rate)
    causal = config.alignment == "causal"
    for position, spec in enumerate(specs):
        size, hop = spec.size, spec.hop
        half = fit_half_width(config, size / hop)
        lag = max(1, size // hop)
        centre_to_end = size - 1 - size // 2          # window centre -> newest sample of the frame
        past = size // 2
        own = centre_to_end                           # a frame is known once its newest sample is
        base = {"resolution_samples": size, "hop_samples": hop, "alignment": config.alignment}
        per_frame = (timings or {}).get(size)
        # multiresolution confirmation (C7): the nearest frame of every longer resolution (within its hop//2),
        # the frames of the half window before it (interval stationarity: past only) and this resolution's
        # lobe residual over that frame's window -- final once the last frame of this resolution overlapping
        # it is in (newest sample of that frame). The local measurement of a point, its validity and
        # everything computed from the valid local points (fits, phase, onset, offset, pair moments) are
        # final at ``own`` (causal engine); only ``cross`` / ``cross_flags`` (confirmed or not) at
        # ``unresolved``
        unresolved, confirm_past = own, past + 1
        for longer in specs[position + 1:]:
            last_long = longer.hop // 2 + longer.size - 1 - longer.size // 2
            unresolved = max(unresolved, last_long, last_long + size - 1)
            confirm_past = max(confirm_past, longer.hop // 2 + longer.size)
        if causal:
            entries = [
                ("complex_stft", past, own, True, "fixed"),
                ("instantaneous_frequency_reassigned", past, own, True, "fixed"),
                ("instantaneous_frequency_phase_lag", past + 1, own, True, "fixed"),
                ("reassigned_time", past, own, True, "fixed"),
                ("amplitude_phase", past, own, True, "fixed"),
                ("peaks_and_flags", past + 1, own, True, "fixed"),
                ("local_measurement_final", past + 1, own, True, "fixed"),
                ("multiresolution_confirmation", confirm_past, unresolved, True, "fixed"),
                ("flag_unresolved", confirm_past, unresolved, True, "fixed"),
                ("tracking_online", past + 1, own, True, "fixed"),
                ("clean_point", past + 1, own, True, "fixed"),
                ("confirmed_point", confirm_past, unresolved, True, "fixed"),
                ("slope_curvature_causal_fit", past + 2 * half * hop, own, True, "fixed"),
                ("phase_deviation_after_gap", past, own + half * hop, True, "fixed"),
                ("onset_half_amplitude", past + 2 * lag * hop, own + size, True, "fixed"),
                # the track summary (offset included) is handed out once every point is confirmed or not
                ("offset_half_amplitude", past + size, max(own + hop, unresolved), True, "at_track_end"),
                ("transient_time", past + 2 * lag * hop, own + lag * hop + 2 * size + max(20, lag) * hop, True, "fixed"),
                ("distributed_region_frame", past, own, True, "fixed"),
                ("region_trajectory_summary", past, own + hop, True, "at_track_end"),
                ("relations_running_moments", past, own, True, "fixed"),
                ("relations_confirmed_frames", confirm_past, unresolved, True, "fixed"),
                ("relations_final", past, unresolved + hop, True, "at_track_end"),
            ]
        else:
            entries = [
                ("complex_stft", past, own, True, "fixed"),
                ("instantaneous_frequency_reassigned", past, own, True, "fixed"),
                ("instantaneous_frequency_phase_lag", past + 1, own, True, "fixed"),
                ("reassigned_time", past, own, True, "fixed"),
                ("amplitude_phase", past, own, True, "fixed"),
                ("peaks_and_flags", past + 1, own, True, "fixed"),
                ("local_measurement_final", past + 1, own, True, "fixed"),
                ("multiresolution_confirmation", confirm_past, unresolved, False, "fixed"),
                ("flag_unresolved", confirm_past, unresolved, False, "fixed"),
                ("tracking_online", past + 1, own, True, "fixed"),
                ("slope_curvature_centred_fit", past + half * hop, own + half * hop, False, "fixed"),
                ("onset_half_amplitude", past, own + size, False, "fixed"),
                ("offset_half_amplitude", past + size, own + size, False, "at_track_end"),
                ("phase_jump", past + hop, own, True, "fixed"),
                ("transient_time", past + 2 * hop, own + size + 2 * hop, False, "fixed"),
                ("distributed_region_frame", past, own, True, "fixed"),
                ("relations_common_frames", past, own, False, "whole_record"),
            ]
        for name, before, after, feasible, kind in entries:
            rows.append({**base, "quantity": name, "past_samples": int(before), "future_samples": int(after),
                         "future_after_frame_samples": int(after - own),
                         "minimal_latency_s": after / sample_rate, "latency_kind": kind,
                         "causal_feasible": feasible,
                         "frame_memory_bytes": int(4 * (size // 2 + 1) * 16),
                         "compute_s_per_second_of_audio": per_frame})
    return rows
