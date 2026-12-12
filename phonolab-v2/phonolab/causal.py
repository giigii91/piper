"""Causal measurement engine: one incremental implementation for offline causal analysis and streaming.

Every causal result is computed by :class:`CausalEngine` from frames delivered in time order. The offline
causal description (:func:`describe_causal`) feeds the frames of an :class:`~phonolab.measurement.Analysis`
into the engine; :class:`StreamAnalyzer` feeds the frames of audio pushed in chunks. Both therefore run the
same code on the same coefficients, and the tests check that they agree.

Physical time and availability
------------------------------
* A frame of a causal analysis ends at its *anchor* (the newest sample) and is centred
  ``size/2 - 1`` samples earlier. Resolutions are compared at the same **window centre** (the physical time
  the measurement describes), never at the same frame index or window end.
* Every value carries ``available_s``: the time of the newest sample it depends on. A value is never
  revised after that time, so two signals with the same past give identical values wherever
  ``available_s`` precedes the first difference (prefix tests).

Causal definitions (latency declared by ``available_s``)
---------------------------------------------------------
* points and local reliability flags (``flags``): the point's own frame (``local_available_s``). The local
  measurement and everything derived from the locally valid points (fits, phase deviation, onset, offset,
  pair moments) are computed as soon as the frame arrives: they never wait for the longer resolutions;
* cross-resolution evidence (``cross``, ``cross_flags`` = ``UNRESOLVED`` / ``AMBIGUOUS``,
  :mod:`phonolab.crossres`): for every longer resolution, the frame nearest the same window centre (with
  the frames of the half window before it, for the interval stationarity test: past only) and the lobe
  residual of this resolution over that frame's window (latency: about half the longest window plus this
  resolution's window; ``available_s`` states it). It qualifies a point (confirmed individual component
  or not) but never removes it from the local measurements;
* slope, curvature: causal quadratic fit over the newest ``2 * half_width + 1`` locally valid points of a
  gap-free run (:func:`phonolab.tracking.causal_fit_point`);
* phase deviation: across a gap, the medians of up to ``half_width`` clean points on each side (latency:
  ``half_width`` points after the gap);
* onset: half of the plateau, the plateau being the median clean amplitude during the first window
  length after the first clean point; searched over at most ``2 * span`` frames before it;
* offset: half of the median clean amplitude during the last window length; known once the track has
  ended;
* relations: running (Welford) moments over the common clean frames of two tracks that overlap in time;
  final when both tracks have ended. Pairs that never share a frame are ordered by the events list;
* transients: one window of look-ahead plus the energy slope after the event (see
  :func:`phonolab.tracking.transient_at`); distributed regions: the frame itself; region trajectories:
  complete when they can no longer continue.

Memory
------
``keep_history=False`` keeps only what pending results still need: the frame rows of the newest few
windows (and of tracks whose onset or offset is pending), the newest clean points of each active track,
the evidence frames of the longer resolutions that unfinalized points can still use (plus half a window
before them, for the interval stationarity test) and the running moments of active pairs. Completed results are handed out through :meth:`CausalEngine.drain`.
"""

from __future__ import annotations

import bisect
import math
from collections import deque

import numpy as np

from . import crossres
from .fourier import SpectralEngine, window_values
from .measurement import (LOBE_HALF_WIDTH, UNRESOLVED, Analysis, MeasureConfig, Peaks, Resolution,
                          require_engine_precision, window_response)
from .tracking import (MIN_RELATION_POINTS, FrameStore, RegionLinker, _crossing, causal_fit_point, centre_shift,
                       evidence_mask, fit_half_width, local_valid, make_tracker, model_parameters, region_frame,
                       region_summary, transient_at)

POINT_COLUMNS = ("frame", "frame_time", "time", "frequency", "amplitude", "phase", "snr_db", "flags", "cross",
                 "cross_flags", "local_available_s", "available_s",
                 "level_db", "frequency_slope", "frequency_slope_se", "frequency_curvature", "frequency_curvature_se",
                 "amplitude_slope", "amplitude_slope_se", "amplitude_curvature", "phase_deviation")
_QUANTITIES = ("frequency_distance_hz", "frequency_ratio", "amplitude_difference_db", "amplitude_ratio")


# ----------------------------------------------------------------------------------------- pair moments

class _PairMoments:
    """Running moments (Welford) of the relations of every pair of tracks that share locally valid frames
    (``n``), and the number of those frames where the longer resolutions confirm both points (``n_confirmed``,
    added when the cross-resolution evidence is final)."""

    def __init__(self):
        self.slots: dict[tuple[int, int], int] = {}
        self.partners: dict[int, set] = {}
        self.capacity = 0
        self.free: list[int] = []
        self.data: dict[str, np.ndarray] = {}
        self._grow(64)

    _FIELDS = (["n", "n_confirmed", "mean_t", "m2_t", "n2", "mean_da", "mean_db", "m2_da", "m2_db", "c_ab", "prev_a", "prev_b"]
               + [f"{q}_{k}" for q in _QUANTITIES for k in ("mean", "m2", "c", "min", "max")])

    def _grow(self, capacity: int) -> None:
        for name in self._FIELDS:
            values = np.zeros(capacity)
            if name in self.data:
                values[:self.capacity] = self.data[name]
            self.data[name] = values
        self.free.extend(range(capacity - 1, self.capacity - 1, -1))
        self.capacity = capacity

    def _slot(self, key: tuple[int, int]) -> int:
        slot = self.slots.get(key)
        if slot is None:
            if not self.free:
                self._grow(2 * self.capacity)
            slot = self.free.pop()
            for name in self._FIELDS:
                self.data[name][slot] = 0.0
            for q in _QUANTITIES:
                self.data[f"{q}_min"][slot] = np.inf
                self.data[f"{q}_max"][slot] = -np.inf
            self.data["prev_a"][slot] = np.nan
            self.slots[key] = slot
            self.partners.setdefault(key[0], set()).add(key[1])
            self.partners.setdefault(key[1], set()).add(key[0])
        return slot

    def update(self, ids: list[int], frequencies: np.ndarray, amplitudes: np.ndarray, time: float) -> None:
        """One frame: the locally valid points of all tracks (ids ascending = creation order)."""
        count = len(ids)
        if count < 2:
            return
        a, b = np.triu_indices(count, 1)
        slots = np.asarray([self._slot((ids[i], ids[j])) for i, j in zip(a.tolist(), b.tolist())])
        fa, fb, aa, ab = frequencies[a], frequencies[b], amplitudes[a], amplitudes[b]
        level = 20 * np.log10(ab / aa)
        values = {"frequency_distance_hz": fb - fa, "frequency_ratio": fb / fa, "amplitude_difference_db": level,
                  "amplitude_ratio": 10 ** (level / 20)}
        d = self.data
        n = d["n"][slots] + 1
        d["n"][slots] = n
        delta_t = time - d["mean_t"][slots]
        d["mean_t"][slots] += delta_t / n
        d["m2_t"][slots] += delta_t * (time - d["mean_t"][slots])
        for q, x in values.items():
            delta = x - d[f"{q}_mean"][slots]
            d[f"{q}_mean"][slots] += delta / n
            after = x - d[f"{q}_mean"][slots]
            d[f"{q}_m2"][slots] += delta * after
            d[f"{q}_c"][slots] += delta_t * after
            d[f"{q}_min"][slots] = np.minimum(d[f"{q}_min"][slots], x)
            d[f"{q}_max"][slots] = np.maximum(d[f"{q}_max"][slots], x)
        # co-modulation: frequency steps between consecutive common frames
        previous = np.isfinite(d["prev_a"][slots])
        if previous.any():
            s = slots[previous]
            da, db = fa[previous] - d["prev_a"][s], fb[previous] - d["prev_b"][s]
            n2 = d["n2"][s] + 1
            d["n2"][s] = n2
            delta_a = da - d["mean_da"][s]
            d["mean_da"][s] += delta_a / n2
            delta_b = db - d["mean_db"][s]
            d["mean_db"][s] += delta_b / n2
            d["m2_da"][s] += delta_a * (da - d["mean_da"][s])
            d["m2_db"][s] += delta_b * (db - d["mean_db"][s])
            d["c_ab"][s] += delta_a * (db - d["mean_db"][s])
        d["prev_a"][slots], d["prev_b"][slots] = fa, fb

    def confirm(self, ids: list[int]) -> None:
        """One frame whose cross-resolution evidence is final: the tracks whose point there is confirmed."""
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                slot = self.slots.get((min(a, b), max(a, b)))
                if slot is not None:
                    self.data["n_confirmed"][slot] += 1

    def entry(self, key: tuple[int, int]) -> dict:
        slot = self.slots[key]
        d = self.data
        n = int(d["n"][slot])
        entry = {"a": key[0], "b": key[1], "common_frames": n, "confirmed_common_frames": int(d["n_confirmed"][slot])}
        if n >= 2:
            for q in _QUANTITIES:
                trend = float(d[f"{q}_c"][slot] / d["m2_t"][slot]) if n >= 3 and d["m2_t"][slot] > 0 else None
                entry[q] = {"mean": float(d[f"{q}_mean"][slot]), "std": float(math.sqrt(max(d[f"{q}_m2"][slot], 0.0) / n)),
                            "min": float(d[f"{q}_min"][slot]), "max": float(d[f"{q}_max"][slot]), "trend_per_s": trend}
            if n >= 5:
                m2a, m2b = d["m2_da"][slot], d["m2_db"][slot]
                entry["frequency_comodulation"] = (float(d["c_ab"][slot] / math.sqrt(m2a * m2b))
                                                   if m2a > 0 and m2b > 0 else None)
        return entry

    def release(self, key: tuple[int, int]) -> None:
        slot = self.slots.pop(key)
        self.free.append(slot)
        for track in key:
            partners = self.partners.get(track)
            if partners is not None:
                partners.discard(key[1] if track == key[0] else key[0])
                if not partners:
                    del self.partners[track]

    @property
    def active(self) -> int:
        return len(self.slots)


# ----------------------------------------------------------------------------------------- one track

class _TrackState:
    """Finalized points and pending causal results of one track."""

    def __init__(self, track_id: int, first_frame: int, half_width: int):
        self.id = track_id
        self.first_frame = first_frame
        self.next_local = 0                  # absolute position of the next point to measure locally
        self.next_final = 0                  # absolute position of the next point whose cross evidence is final
        self.columns = {name: [] for name in POINT_COLUMNS}
        self.column_base = 0                 # absolute position of columns[...][0]
        self.points = 0
        self.clean = 0                       # locally valid points
        self.confirmed = 0                   # locally valid and confirmed by the longer resolutions
        self.unresolved = 0                  # locally valid, UNRESOLVED
        self.ambiguous = 0                   # locally valid, AMBIGUOUS
        self.frequency_sum = 0.0
        self.last_frame = None
        self.last_available = 0
        self.run: deque = deque(maxlen=2 * half_width + 1)   # (time, frequency, level) of the current clean run
        self.run_frame = None
        self.inflection_buffer: list = []    # (time, curvature, se) since the last significant curvature
        self.inflections: list[float] = []
        self.before: deque = deque(maxlen=half_width)        # frequencies of the newest clean points
        self.last_clean = None               # (position, frame, frame_time, phase, frequency)
        self.pending_phase: list[dict] = []
        self.jumps: list[dict] = []
        self.onset = None                    # dict while pending, then the result
        self.onset_done = False
        self.onset_value = float("nan")
        self.onset_available = None
        self.offset_amplitudes: deque = deque()   # (frame, amplitude) of clean points in the last window
        self.last_clean_frame = None
        self.ended_frame = None
        self.done_sample = 0
        self.emitted = False

    def column_set(self, position: int, name: str, value) -> None:
        self.columns[name][position - self.column_base] = value


class _ResolutionState:
    def __init__(self, engine: "CausalEngine", index: int, spec, first_frame: int):
        config, rate = engine.config, engine.sample_rate
        self.engine, self.index, self.spec, self.config, self.rate = engine, index, spec, config, rate
        self.cross_positions = len(engine.specs) - index - 1     # AC-18: statuses packed per point
        self.bin_hz = rate / spec.size
        self.hop_s = spec.hop / rate
        self.lobe_hz = LOBE_HALF_WIDTH[spec.window] * self.bin_hz
        self.shift = centre_shift(spec)
        self.window = window_values(spec, config.precision)
        self.frequencies = np.fft.rfftfreq(spec.size, d=1 / rate)
        self.frames_per_window = spec.size / spec.hop
        self.window_frames = int(math.ceil(self.frames_per_window))
        self.half_width = fit_half_width(config, self.frames_per_window)
        self.inflation = math.sqrt(max(1.0, self.frames_per_window))
        self.span = spec.size // spec.hop + 2
        self.reach = 2 * self.span
        tolerance_hz = config.if_tolerance_bins * self.bin_hz
        self.longest_bridge = 1 / (8 * tolerance_hz) if tolerance_hz > 0 else (config.max_gap_frames + 1) * self.hop_s
        lag = max(1, spec.size // spec.hop)
        self.store = FrameStore(lag, first_frame)
        self.first_frame = first_frame
        self.tracker = make_tracker(self.bin_hz, self.hop_s, config, spec.window)
        self.frame_points: dict[int, list] = {}
        self.last_centre = -math.inf
        self.window64 = window_values(spec, "float64")
        last = index == len(engine.specs) - 1
        #: lobe residual of this resolution (evidence for its own points against longer resolutions)
        self.residual = None if last else crossres.LobeResidual(spec, rate, self.window64)
        #: evidence this resolution gives to shorter ones: one LongFrame per frame (window centre order)
        self.long_centres: list[int] = []
        self.long_frames: list[crossres.LongFrame] = []
        self.spectra: dict = {}              # memo of residual transforms over this resolution's frames
        self.last_mixture: dict[int, int] = {}
        self.ambiguous = 0
        self.cross_tally = {name: 0 for name in crossres.STATUS_NAMES}
        self.finalized = first_frame
        self.tracks: dict[int, object] = {}
        self.states: dict[int, _TrackState] = {}
        self.previous_active: set[int] = set()
        self.next_transient = first_frame
        self.linker = RegionLinker()
        self.pairs = _PairMoments()
        self.done_info: dict[int, dict] = {}
        self.unresolved = 0
        self.peaks_kept: list[Peaks] = []

    # ------------------------------------------------------------------------------- ingest one frame
    def ingest(self, frame: int, anchor: int, peaks: Peaks, power: np.ndarray, magnitude: np.ndarray,
               time_shift: np.ndarray, spectrum: np.ndarray, floor: float, artifact_floor: float) -> None:
        """One frame: its peaks, matrix rows, noise floor and artifact floor (both from
        :class:`~phonolab.measurement.Resolution`, the same per-frame values offline and in streaming)."""
        if frame != self.store.end:
            raise ValueError(f"frames must arrive in order (expected {self.store.end}, got {frame})")
        time = anchor / self.rate
        self.store.append(anchor, time, power, magnitude, time_shift, artifact_floor)
        if self.engine.keep_history:
            self.peaks_kept.append(peaks)
        tracker = self.tracker
        tracker.step(peaks)
        centre = anchor + self.shift
        start = anchor - self.spec.offset
        floor = float(floor)
        if self.residual is not None:
            # valid local measurements claim their lobes (as offline: :func:`phonolab.tracking.lobe_residual`)
            clean = peaks.take(np.flatnonzero(local_valid(peaks.flags)))
            frequency, chirp = model_parameters(clean, centre, self.rate)
            self.residual.add_frame(start, spectrum, frequency, chirp, clean.amplitude, clean.phase, clean.bin,
                                    clean.frequency)
        merged = np.asarray([frequency for _, frequency in tracker.merged_points], dtype=np.float64)
        tracker.merged_points.clear()
        if self.index > 0:
            measured = peaks.take(np.flatnonzero(evidence_mask(peaks.flags)))
            single = self._line_fit_later(measured, centre, np.array(spectrum, dtype=np.complex128), floor)
            self.long_centres.append(centre)
            self.long_frames.append(crossres.LongFrame(centre, start, measured.frequency, measured.bin,
                                                       np.asarray(spectrum)[measured.bin], floor, merged, self.lobe_hz,
                                                       self.bin_hz, self.spec.size, measured.chirp_rate,
                                                       measured.time * self.rate, self.spec.hop,
                                                       lambda c=centre: self._history(c),
                                                       local_valid(measured.flags),
                                                       crossres.resolution_bins(self.spec.window) * self.bin_hz,
                                                       single))
        appended = []
        active_ids = set()
        for track in tracker.active:
            active_ids.add(track.id)
            if track.id not in self.tracks:
                self.tracks[track.id] = track
                self.states[track.id] = _TrackState(track.id, frame, self.half_width)
            if track.frames and track.frames[-1] == frame:
                appended.append((track, track.end - 1))
        for track_id in self.previous_active - active_ids:
            self.states[track_id].ended_frame = frame
        self.previous_active = active_ids
        self.frame_points[frame] = appended
        # local measurements: final at this frame's newest sample, whatever the longer resolutions show
        valid_ids, valid_frequencies, valid_amplitudes = [], [], []
        for track, position in sorted(appended, key=lambda item: item[0].id):
            local = position - track.base
            if self._add_point(self.states[track.id], track, position, anchor):
                valid_ids.append(track.id)
                valid_frequencies.append(track.frequencies[local])
                valid_amplitudes.append(track.amplitudes[local])
        self.pairs.update(valid_ids, np.asarray(valid_frequencies), np.asarray(valid_amplitudes), time)
        self.last_centre = centre
        # distributed regions of this frame (causal: this frame only)
        found = region_frame(power, frame, time, config=self.config, frequencies=self.frequencies, bin_hz=self.bin_hz,
                             window=self.spec.window, artifact_floor=float(artifact_floor))
        for item in found:
            self.engine._emit(self, "region_frames", {**item, "available_s": time})
        for order, track, known in self.linker.step(frame, found):
            self._emit_region(order, track, known)

    def _history(self, centre: int) -> list:
        """Evidence frames of this resolution whose centres lie in ``[centre - size // 2, centre)``, oldest
        first (as offline: :func:`phonolab.tracking._history_of`; :meth:`_trim` keeps them)."""
        lo = bisect.bisect_left(self.long_centres, centre - self.spec.size // 2)
        hi = bisect.bisect_left(self.long_centres, centre)
        return self.long_frames[lo:hi]

    def _emit_region(self, order: int, track: list[dict], known_frame: int) -> None:
        summary = region_summary(track)
        anchor = self.store.row("anchors", known_frame) if self.store.base <= known_frame < self.store.end else None
        if anchor is None:
            anchor = self.engine.length - 1
        self.engine._emit(self, "regions", {"order": order, **summary, "available_s": anchor / self.rate})

    def _line_fit_later(self, measured: Peaks, centre: int, spectrum: np.ndarray, floor: float):
        """:func:`phonolab.crossres.line_fit` of one longer frame, evaluated only if a decision needs it."""
        def compute():
            frequency, chirp = model_parameters(measured, centre, self.rate)
            return crossres.line_fit(self.window64, spectrum, self.rate, frequency, chirp, measured.amplitude,
                                     measured.phase, measured.bin, floor, self.config.snr_db,
                                     int(LOBE_HALF_WIDTH[self.spec.window]))
        return compute

    # ------------------------------------------------------------------------------- finalization
    def _residual_frame_start(self, centre: int, longer: "_ResolutionState") -> int:
        """Start of the last frame of this resolution that overlaps the window of the latest longer frame
        that can be the nearest to ``centre`` (its lobe residual is final once that frame is in)."""
        last_sample = centre + longer.spec.hop // 2 - longer.spec.size // 2 + longer.spec.size - 1
        phase = (-self.spec.offset) % self.spec.hop
        return last_sample - ((last_sample - phase) % self.spec.hop)

    def available_sample(self, frame: int) -> int:
        """Newest sample that a point of ``frame`` depends on (own frame and cross-resolution evidence: the
        longer frames at the same window centre and this resolution's lobe residual over their windows)."""
        anchor = self.store.row("anchors", frame)
        centre = anchor + self.shift
        newest = anchor
        for longer in self.engine.states[self.index + 1:]:
            newest = max(newest, centre + longer.spec.hop // 2 - longer.shift,
                         self._residual_frame_start(centre, longer) + self.spec.offset)
        if self.engine.finished:
            newest = min(newest, self.engine.length - 1)
        return int(newest)

    def ready(self, frame: int) -> bool:
        if self.engine.finished:
            return True
        centre = self.store.row("anchors", frame) + self.shift
        for longer in self.engine.states[self.index + 1:]:
            if longer.last_centre < centre + longer.spec.hop // 2:
                return False
            if self.residual.final_to is None or self.residual.final_to < self._residual_frame_start(centre, longer):
                return False
        return True

    def _nearest_long(self, longer: "_ResolutionState", centre: int):
        centres = longer.long_centres
        if not centres:
            return None
        k = bisect.bisect_left(centres, centre)
        best = None
        for j in (k - 1, k):                  # ties: the earlier frame (as offline)
            if 0 <= j < len(centres) and (best is None or abs(centres[j] - centre) < abs(centres[best] - centre)):
                best = j
        if abs(centres[best] - centre) > longer.spec.hop // 2:
            return None
        return longer.long_frames[best]

    def _cross_evidence(self, track_id: int, frequency: float, centre: int) -> list[int]:
        statuses = []
        for longer in self.engine.states[self.index + 1:]:
            frame = self._nearest_long(longer, centre)
            if frame is None:                 # no longer frame at this centre: nothing is claimed
                statuses.append(crossres.UNAVAILABLE)
                continue
            status, _ = crossres.classify(self.residual, frame, frequency, centre, self.config.snr_db, longer.window64,
                                          longer.spectra, (self.index, frame.centre), self.spec.hop)
            if (status not in (crossres.MIXTURE, crossres.ALTERNATIVES)
                    and crossres.crossing(frame, frequency, self.lobe_hz)):
                last = self.last_mixture.get(track_id)
                if last is not None and last >= centre - longer.spec.size:
                    status = crossres.CROSSING
            statuses.append(status)
        if crossres.MIXTURE in statuses or crossres.ALTERNATIVES in statuses:
            self.last_mixture[track_id] = centre
        return statuses

    def finalize(self, frame: int) -> None:
        """Cross-resolution evidence of the points of ``frame`` (their local values are already final):
        ``cross``, ``cross_flags`` and ``available_s``. The local flags are never changed."""
        available = self.available_sample(frame)
        anchor = self.store.row("anchors", frame)
        centre = anchor + self.shift
        confirmed_ids = []
        for track, position in sorted(self.frame_points.pop(frame, []), key=lambda item: item[0].id):
            local = position - track.base
            state = self.states[track.id]
            flag = 0
            if self.residual is not None:
                statuses = self._cross_evidence(track.id, track.frequencies[local], int(centre))
                track.cross[local] = crossres.pack(statuses)
                decisive = crossres.combined(statuses)
                self.cross_tally[crossres.STATUS_NAMES[decisive]] += 1
                flag = crossres.flag_of(decisive)
                track.cross_flags[local] = flag
                if flag == UNRESOLVED:
                    self.unresolved += 1
                elif flag:
                    self.ambiguous += 1
            state.column_set(position, "cross", track.cross[local])
            state.column_set(position, "cross_flags", flag)
            state.column_set(position, "available_s", available / self.rate)
            if local_valid(track.flags[local]):
                if flag == UNRESOLVED:
                    state.unresolved += 1
                elif flag:
                    state.ambiguous += 1
                else:
                    state.confirmed += 1
                    confirmed_ids.append(track.id)
            state.next_final = position + 1
            state.last_available = available
        self.pairs.confirm(confirmed_ids)
        self.finalized = frame + 1

    def _add_point(self, state: _TrackState, track, position: int, anchor: int) -> bool:
        """Local measurement of one point (final at ``anchor``, its frame's newest sample); returns whether
        it is locally valid. The cross-resolution columns are set by :meth:`finalize`."""
        local = position - track.base
        frame = track.frames[local]
        amplitude = track.amplitudes[local]
        flags = track.flags[local]
        available = anchor
        with np.errstate(divide="ignore"):
            level = float(20 * np.log10(amplitude))
        values = {"frame": frame, "frame_time": track.frame_times[local], "time": track.times[local],
                  "frequency": track.frequencies[local], "amplitude": amplitude, "phase": track.phases[local],
                  "snr_db": track.snr_db[local], "flags": flags, "cross": 0, "cross_flags": 0,
                  "local_available_s": available / self.rate, "level_db": level}
        for name in POINT_COLUMNS:
            state.columns[name].append(values.get(name, float("nan")))
        state.next_local = position + 1
        state.points += 1
        state.last_frame = frame
        if not local_valid(flags):
            return False
        # ---- locally valid point: causal fits on the current gap-free run
        state.clean += 1
        state.frequency_sum += values["frequency"]
        if state.run_frame is None or frame - state.run_frame != 1:
            state.run.clear()
            state.inflection_buffer = []
        state.run_frame = frame
        state.run.append((values["time"], values["frequency"], level))
        times = np.fromiter((item[0] for item in state.run), float, len(state.run))
        fit_f = causal_fit_point(times, np.fromiter((item[1] for item in state.run), float, len(state.run)))
        fit_a = causal_fit_point(times, np.fromiter((item[2] for item in state.run), float, len(state.run)))
        state.column_set(position, "frequency_slope", fit_f["slope"])
        state.column_set(position, "frequency_slope_se", fit_f["slope_se"] * self.inflation)
        state.column_set(position, "frequency_curvature", fit_f["curvature"])
        state.column_set(position, "frequency_curvature_se", fit_f["curvature_se"] * self.inflation)
        state.column_set(position, "amplitude_slope", fit_a["slope"])
        state.column_set(position, "amplitude_slope_se", fit_a["slope_se"] * self.inflation)
        state.column_set(position, "amplitude_curvature", fit_a["curvature"])
        self._inflection(state, values["time"], fit_f["curvature"], fit_f["curvature_se"] * self.inflation)
        # ---- phase deviation against the previous clean point
        for pending in state.pending_phase:
            if len(pending["after"]) < self.half_width:
                pending["after"].append(values["frequency"])
                pending["available"] = available
        if state.last_clean is not None:
            a_position, a_frame, a_time, a_phase, a_frequency = state.last_clean
            dt = values["frame_time"] - a_time
            if dt <= self.longest_bridge + 1e-12:
                item = {"position": position, "a_time": a_time, "b_time": values["frame_time"], "dt": dt,
                        "phase_step": values["phase"] - a_phase, "available": available}
                if frame - a_frame > 1:
                    item.update(before=list(state.before), after=[values["frequency"]])
                    state.pending_phase.append(item)
                else:
                    item["mean_frequency"] = 0.5 * (a_frequency + values["frequency"])
                    self._phase(state, item)
        state.before.append(values["frequency"])
        state.last_clean = (position, frame, values["frame_time"], values["phase"], values["frequency"])
        self._resolve_phase(state, final=False)
        # ---- onset / offset bookkeeping
        if state.onset is None and not state.onset_done:
            column = int(round(values["frequency"] / self.bin_hz))
            state.onset = {"edge": frame, "frequency": values["frequency"], "column": column, "amplitudes": [amplitude],
                           "rows_from": max(self.first_frame, state.first_frame - self.span, frame - self.reach)}
        elif state.onset is not None and frame <= state.onset["edge"] + self.window_frames:
            state.onset["amplitudes"].append(amplitude)
        state.last_clean_frame = frame
        state.offset_amplitudes.append((frame, amplitude, values["frequency"]))
        while state.offset_amplitudes and state.offset_amplitudes[0][0] < frame - self.window_frames:
            state.offset_amplitudes.popleft()
        return True

    def _inflection(self, state: _TrackState, time: float, curvature: float, se: float) -> None:
        """Significant curvature of one sign, then significant curvature of the other sign within one run:
        the inflection is the first zero crossing between them (same rule as the offline descriptors)."""
        significant = np.isfinite(curvature) and abs(curvature) > 2 * se
        buffer = state.inflection_buffer
        if not buffer:
            if significant:
                buffer.append((time, curvature))
            return
        buffer.append((time, curvature))
        if not significant:
            return
        if np.sign(buffer[0][1]) != np.sign(curvature):
            values = np.asarray([item[1] for item in buffer])
            signs = np.sign(values)
            change = np.flatnonzero(signs[:-1] * signs[1:] < 0)
            if len(change):
                k = int(change[0])
                (t0, c0), (t1, c1) = buffer[k], buffer[k + 1]
                state.inflections.append(float(t0 + c0 / (c0 - c1) * (t1 - t0)))
        state.inflection_buffer = [(time, curvature)]

    def _phase(self, state: _TrackState, item: dict) -> None:
        advance = 2 * np.pi * item["mean_frequency"] * item["dt"]
        residual = (item["phase_step"] - advance + np.pi) % (2 * np.pi) - np.pi
        state.column_set(item["position"], "phase_deviation", float(residual))
        if abs(residual) > 0.3:
            state.jumps.append({"time_s": float(0.5 * (item["a_time"] + item["b_time"])), "after_s": float(item["a_time"]),
                                "before_s": float(item["b_time"]), "radians": float(residual),
                                "available_s": item["available"] / self.rate})

    def _resolve_phase(self, state: _TrackState, final: bool) -> None:
        still = []
        for item in state.pending_phase:
            if len(item["after"]) >= self.half_width or final:
                count = min(len(item["before"]), len(item["after"]))
                item["mean_frequency"] = 0.5 * (np.median(item["before"][-count:]) + np.median(item["after"][:count]))
                if len(item["after"]) < self.half_width:   # fewer points after the gap: known once the track ended
                    item["available"] = max(item["available"], state.done_sample)
                self._phase(state, item)
            else:
                still.append(item)
        state.pending_phase = still

    # ------------------------------------------------------------------------------- onset / offset
    def _envelope_crossing(self, rows: range, column: int, frequency: float, level: float, rising: bool) -> float:
        transform = abs(window_response(self.window, self.rate, np.array([self.frequencies[column] - frequency]))[0])
        envelope = np.asarray([self.store.row("magnitude", row)[column] for row in rows]) * 2 / transform
        times = self.store.values("times", rows.start, rows.stop)
        return _crossing(times, envelope, level, rising=rising)

    def _try_onset(self, state: _TrackState, done: bool) -> None:
        onset = state.onset
        if onset is None or state.onset_done:
            return
        limit = onset["edge"] + self.window_frames
        # local values only: known once the frame ``limit`` is in (no cross-resolution latency)
        by_time = self.store.end > limit or self.engine.finished
        if not (by_time or done):
            return
        plateau = float(np.median(onset["amplitudes"]))
        rows = range(onset["rows_from"], onset["edge"] + 1)
        state.onset_value = self._envelope_crossing(rows, onset["column"], onset["frequency"], 0.5 * plateau, True)
        candidates = []
        if limit < self.store.end:
            candidates.append(int(self.store.row("anchors", limit)))
        elif self.engine.finished:
            candidates.append(self.engine.length - 1)
        if done or self._track_done(state):
            # the track is complete (all its points final): the onset is known at its completion, whichever
            # of the two conditions the caller saw first (stream and offline call in different orders)
            candidates.append(self._done_sample(state))
        state.onset_available = min(candidates) if candidates else state.done_sample
        state.onset_done = True
        state.onset = None
        if np.isfinite(state.onset_value):
            self.engine._emit(self, "events", {"time_s": state.onset_value, "kind": "appears", "track": state.id,
                                               "uncertainty_s": self.engine.hop_s / 2,
                                               "available_s": state.onset_available / self.rate})

    def _track_done(self, state: _TrackState) -> bool:
        track = self.tracks[state.id]
        ended = state.ended_frame is not None or self.engine.finished
        return ended and state.next_final == track.end

    def _done_sample(self, state: _TrackState) -> int:
        """Newest sample a complete track depends on: its end and the availability of its last point."""
        if state.ended_frame is not None and state.ended_frame < self.store.end:
            ended_sample = self.store.row("anchors", state.ended_frame)
        else:
            ended_sample = self.engine.length - 1
        return max(ended_sample, state.last_available)

    def _offset_rows(self, state: _TrackState) -> range | None:
        if state.last_clean_frame is None:
            return None
        last = min(state.last_frame + self.span, state.last_clean_frame + self.reach)
        return range(state.last_clean_frame, min(last + 1, self.store.end))

    def _complete(self, state: _TrackState) -> bool:
        """Finish a track whose points are all final; ``False`` while frames it needs are missing."""
        if state.last_clean_frame is not None and not self.engine.finished:
            last = min(state.last_frame + self.span, state.last_clean_frame + self.reach)
            if self.store.end <= last:
                return False
        state.done_sample = self._done_sample(state)
        self._try_onset(state, done=True)
        if state.onset_available is None:     # never had a clean point: no onset, known when the track ended
            state.onset_available = state.done_sample
        self._resolve_phase(state, final=True)
        offset, offset_available = float("nan"), state.done_sample
        rows = self._offset_rows(state)
        if rows is not None and len(rows):
            plateau = float(np.median([amplitude for _, amplitude, _ in state.offset_amplitudes]))
            frequency = state.offset_amplitudes[-1][2]
            column = int(round(frequency / self.bin_hz))
            offset = self._envelope_crossing(rows, column, frequency, 0.5 * plateau, False)
            offset_available = max(offset_available, self.store.row("anchors", rows.stop - 1))
        state.emitted = True
        # a track whose points were all flagged is reported too (with no clean point): whether a track
        # exists in the output must not depend on audio after its points
        if np.isfinite(offset):
            self.engine._emit(self, "events", {"time_s": offset, "kind": "disappears", "track": state.id,
                                               "uncertainty_s": self.engine.hop_s / 2,
                                               "available_s": offset_available / self.rate})
        self._emit_points(state, upto=state.next_final)
        onset = state.onset_value
        available = max(offset_available, state.onset_available or 0, state.done_sample)
        summary = {"id": state.id, "points": state.points, "clean_points": state.clean,
                   "confirmed_points": state.confirmed, "unresolved_points": state.unresolved,
                   "ambiguous_points": state.ambiguous,
                   "first_frame": int(state.first_frame), "last_frame": int(state.last_frame),
                   "frequency_mean": state.frequency_sum / state.clean if state.clean else float("nan"),
                   "frequency_inflections": list(state.inflections), "fit_half_width_frames": self.half_width,
                   "onset_s": onset, "offset_s": offset, "onset_resolved": bool(np.isfinite(onset)),
                   "offset_resolved": bool(np.isfinite(offset)),
                   "duration_s": offset - onset if np.isfinite(onset) and np.isfinite(offset) else float("nan"),
                   "time_uncertainty_s": self.engine.hop_s / 2,
                   "phase_jumps": sorted(state.jumps, key=lambda jump: jump["after_s"]),
                   "onset_available_s": state.onset_available / self.rate, "offset_available_s": offset_available / self.rate,
                   "available_s": available / self.rate, "causal": True}
        if self.engine.keep_history:
            summary["columns"] = {name: (crossres.to_words(values, self.cross_positions) if name == "cross"
                                         else np.asarray(values)) for name, values in state.columns.items()}
        self.engine._emit(self, "tracks", summary)
        self.done_info[state.id] = {"clean": state.clean, "onset_s": onset, "offset_s": offset,
                                    "uncertainty": self.engine.hop_s / 2, "available": available}
        for partner in sorted(self.pairs.partners.get(state.id, set()).copy()):
            if partner in self.done_info:
                key = (min(state.id, partner), max(state.id, partner))
                self._emit_relation(key)
        if not self.pairs.partners.get(state.id):
            self.done_info.pop(state.id, None)
        return True

    def _emit_relation(self, key: tuple[int, int]) -> None:
        a, b = self.done_info[key[0]], self.done_info[key[1]]
        entry = self.pairs.entry(key)
        self.pairs.release(key)
        for track in key:
            if track not in self.pairs.partners and self.states.get(track) is None:
                self.done_info.pop(track, None)
        if a["clean"] < MIN_RELATION_POINTS or b["clean"] < MIN_RELATION_POINTS:
            return
        for name in ("onset_s", "offset_s"):
            if np.isfinite(a[name]) and np.isfinite(b[name]):
                difference = b[name] - a[name]
                uncertainty = a["uncertainty"] + b["uncertainty"]
                entry[name.replace("_s", "_difference_s")] = difference
                entry[name.replace("_s", "_order")] = ("simultaneous" if abs(difference) <= uncertainty
                                                       else "a_first" if difference > 0 else "b_first")
        entry["available_s"] = max(a["available"], b["available"]) / self.rate
        self.engine._emit(self, "relations", entry)

    def _emit_points(self, state: _TrackState, upto: int) -> None:
        """Hand out the finished point rows before absolute position ``upto`` (bounded memory)."""
        if self.engine.keep_history:
            return
        pending = min((item["position"] for item in state.pending_phase), default=upto)
        upto = min(upto, pending)
        count = upto - state.column_base
        if count <= 0:
            return
        chunk = {name: (crossres.to_words(values[:count], self.cross_positions) if name == "cross"
                        else np.asarray(values[:count])) for name, values in state.columns.items()}
        for values in state.columns.values():
            del values[:count]
        state.column_base = upto
        self.engine._emit(self, "points", {"track": state.id, **chunk})

    # ------------------------------------------------------------------------------- advance
    def advance(self) -> None:
        engine = self.engine
        for state in list(self.states.values()):
            if state.emitted:
                continue
            self._try_onset(state, done=False)
            if self._track_done(state):
                if self._complete(state):
                    del self.states[state.id]
                    track = self.tracks.pop(state.id)
                    if not engine.keep_history:
                        self.tracker.tracks = [item for item in self.tracker.tracks if item is not track]
            else:
                self._emit_points(state, upto=state.next_final)
        while self.next_transient < self.store.end:
            found = transient_at(self.store, self.next_transient, config=self.config, frequencies=self.frequencies,
                                 size=self.spec.size, sample_rate=self.rate, final=engine.finished)
            if found == "wait":
                break
            if isinstance(found, dict):
                engine._emit(self, "transients", found)
            self.next_transient += 1
        if engine.finished:
            for order, track, _ in self.linker.finish(self.store.end):
                self._emit_region(order, track, self.store.end)
        self._trim()

    def _trim(self) -> None:
        """Forget rows, evidence and track points that no pending result needs."""
        engine = self.engine
        keep = min(self.next_transient - self.store.lag, self.store.end - self.store.lag, self.finalized)
        for state in self.states.values():
            if state.onset is not None:
                keep = min(keep, state.onset["rows_from"])
            elif not state.onset_done:
                track = self.tracks[state.id]
                next_frame = (track.frames[state.next_local - track.base] if state.next_local < track.end
                              else self.store.end)
                keep = min(keep, max(self.first_frame, state.first_frame - self.span, next_frame - self.reach))
            if state.last_clean_frame is not None:
                keep = min(keep, state.last_clean_frame)
        self.store.drop_before(keep)
        # evidence given to the shorter resolutions: the oldest unfinalized frame of a shorter resolution
        # needs this resolution's frames from (its centre - half hop) on, and each of those frames the
        # frames of the half window before it (interval stationarity, :meth:`_history`)
        oldest = math.inf
        for shorter in engine.states[:self.index]:
            if shorter.finalized < shorter.store.end:
                oldest = min(oldest, shorter.store.row("anchors", shorter.finalized) + shorter.shift)
            else:
                oldest = min(oldest, shorter.last_centre + shorter.spec.hop)
        if oldest < math.inf:
            cut = bisect.bisect_left(self.long_centres, oldest - self.spec.hop // 2 - self.spec.size // 2)
            if cut:
                limit = self.long_centres[cut - 1]
                del self.long_centres[:cut]
                del self.long_frames[:cut]
                for key in [key for key in self.spectra if key[1] <= limit]:
                    del self.spectra[key]
        elif self.index == 0:
            self.long_centres.clear()
            self.long_frames.clear()
            self.spectra.clear()
        # this resolution's lobe residual: from the window of the earliest longer frame an unfinalized
        # point can use
        if self.residual is not None:
            if self.finalized < self.store.end:
                first = self.store.row("anchors", self.finalized) + self.shift
            else:
                first = self.last_centre + self.spec.hop
            reach = max(longer.spec.hop // 2 + longer.spec.size // 2 for longer in engine.states[self.index + 1:])
            self.residual.trim(first - reach - self.spec.hop)
        if engine.keep_history:
            return
        for track_id, track in self.tracks.items():
            state = self.states[track_id]
            clean = track.clean_index
            keep_from = min(state.next_final, clean[-8] if len(clean) >= 8 else (clean[0] if clean else state.next_final))
            track.trim(keep_from)

    def retained(self) -> dict:
        return {"rows": len(self.store.times), "tracks": len(self.tracks),
                "track_points": sum(len(track.frames) for track in self.tracks.values()),
                "final_columns": sum(len(state.columns["frame"]) for state in self.states.values()),
                "pairs": self.pairs.active, "evidence_frames": len(self.long_centres),
                "residual_samples": 0 if self.residual is None else len(self.residual.numerator),
                "pending_frames": len(self.frame_points), "done_info": len(self.done_info),
                "tracker_tracks": len(self.tracker.tracks)}


# ----------------------------------------------------------------------------------------- engine

class CausalEngine:
    """Incremental causal measurements of every resolution (see the module documentation)."""

    def __init__(self, sample_rate: int, config: MeasureConfig, specs=None, *, keep_history: bool = True,
                 first_frames=None):
        if config.alignment != "causal":
            raise ValueError("The causal engine needs alignment='causal'")
        self.sample_rate, self.config = sample_rate, config
        self.specs = list(specs if specs is not None else config.specs(sample_rate))
        self.keep_history = keep_history
        self.hop_s = max(1, round(config.hop_s * sample_rate)) / sample_rate
        self.finished = False
        self.length = 0
        first_frames = first_frames or [0] * len(self.specs)
        self.states = [_ResolutionState(self, index, spec, first) for index, (spec, first) in enumerate(zip(self.specs, first_frames))]
        self.outputs = self._empty()
        self.history = self._empty() if keep_history else None

    @staticmethod
    def _empty() -> list[dict]:
        return []

    def _emit(self, state: _ResolutionState, kind: str, item: dict) -> None:
        record = {"resolution": state.index, "size": state.spec.size, "kind": kind, "item": item}
        self.outputs.append(record)
        if self.history is not None:
            self.history.append(record)

    def ingest(self, index: int, frames: np.ndarray, anchors: np.ndarray, peaks: Peaks, power: np.ndarray,
               magnitude: np.ndarray, time_shift: np.ndarray, spectrum: np.ndarray, floor: np.ndarray,
               artifact_floor: np.ndarray) -> None:
        """Frames (absolute indices, in order) of resolution ``index`` with their peaks and matrix rows
        (``spectrum``: the complex coefficients; ``floor`` / ``artifact_floor``: the per-frame noise floor
        and format + precision floor of :class:`~phonolab.measurement.Resolution`)."""
        order = np.argsort(peaks.frame, kind="stable")
        peaks = peaks.take(order)
        bounds = np.searchsorted(peaks.frame, np.concatenate((frames, [frames[-1] + 1])) if len(frames) else frames)
        state = self.states[index]
        for row, frame in enumerate(frames):
            state.ingest(int(frame), int(anchors[row]), peaks.take(slice(bounds[row], bounds[row + 1])),
                         power[row], magnitude[row], time_shift[row], spectrum[row], floor[row],
                         artifact_floor[row])

    def advance(self, received_samples: int | None = None) -> None:
        if received_samples is not None:
            self.length = max(self.length, int(received_samples))
        for state in self.states:
            while state.finalized < state.store.end and state.ready(state.finalized):
                state.finalize(state.finalized)
        for state in self.states:
            state.advance()

    def finish(self, length: int) -> None:
        self.length = int(length)
        self.finished = True
        self.advance()

    def drain(self) -> list[dict]:
        out, self.outputs = self.outputs, []
        return out

    def retained(self) -> list[dict]:
        return [state.retained() for state in self.states]

    @property
    def unresolved(self) -> int:
        return sum(state.unresolved for state in self.states)

    @property
    def ambiguous(self) -> int:
        return sum(state.ambiguous for state in self.states)

    def cross_resolution(self) -> list[dict]:
        return [{"size": state.spec.size, "points_by_status": dict(state.cross_tally)}
                for state in self.states[:-1]]

    def describe(self) -> dict:
        """The causal description in the structure of :func:`phonolab.tracking.describe` (needs the
        complete history: ``keep_history=True``)."""
        if self.history is None:
            raise ValueError("describe() needs keep_history=True; use drain() for bounded-memory streaming")
        return assemble(self.history, self)


def assemble(records: list[dict], engine: CausalEngine) -> dict:
    """Group emitted records (tracks with their point columns, events, relations, transients, regions) into
    the per-resolution structure of the offline description."""
    output = {"resolutions": [], "unresolved_points": engine.unresolved, "ambiguous_points": engine.ambiguous,
              "cross_resolution": engine.cross_resolution(), "causal": True}
    for state in engine.states:
        mine = [record for record in records if record["resolution"] == state.index]
        tracks = []
        columns_by_track: dict[int, dict] = {}
        for record in mine:
            if record["kind"] == "points":
                item = record["item"]
                target = columns_by_track.setdefault(item["track"], {name: [] for name in POINT_COLUMNS})
                for name in POINT_COLUMNS:
                    target[name].append(item[name])
        for record in mine:
            if record["kind"] != "tracks":
                continue
            summary = dict(record["item"])
            columns = summary.pop("columns", None)
            if columns is None:
                parts = columns_by_track.get(summary["id"], {name: [] for name in POINT_COLUMNS})
                columns = {name: np.concatenate(values) if values else np.zeros(0) for name, values in parts.items()}
            tracks.append(_track_dict(summary, columns, len(engine.states) - state.index - 1))
        tracks.sort(key=lambda item: item["id"])
        events = sorted((record["item"] for record in mine if record["kind"] == "events"), key=lambda item: item["time_s"])
        relations = sorted((record["item"] for record in mine if record["kind"] == "relations"),
                           key=lambda item: (item["a"], item["b"]))
        transients = sorted((record["item"] for record in mine if record["kind"] == "transients"),
                            key=lambda item: item["frame"])
        regions = [{key: value for key, value in record["item"].items() if key != "order"}
                   for record in sorted((record for record in mine if record["kind"] == "regions"),
                                        key=lambda record: record["item"]["order"])]
        output["resolutions"].append({"size": state.spec.size, "hop": state.spec.hop,
                                      "seconds": state.spec.size / engine.sample_rate, "tracks": tracks,
                                      "events": events, "relations": relations, "transients": transients,
                                      "regions": regions,
                                      "rejected_peaks": state.tracker.rejection_summary()})
    return output


def _track_dict(summary: dict, columns: dict, cross_positions: int = 0) -> dict:
    arrays = {"frame": np.asarray(columns["frame"], dtype=np.int64),
              "frame_time": np.asarray(columns["frame_time"], dtype=np.float64),
              "time": np.asarray(columns["time"], dtype=np.float64),
              "frequency": np.asarray(columns["frequency"], dtype=np.float64),
              "amplitude": np.asarray(columns["amplitude"], dtype=np.float64),
              "phase": np.asarray(columns["phase"], dtype=np.float64),
              "snr_db": np.asarray(columns["snr_db"], dtype=np.float64),
              "flags": np.asarray(columns["flags"], dtype=np.int64),
              # AC-18 (L13): the packed statuses stay exact (never through float64, never wrapped)
              "cross": crossres.to_words(columns["cross"], cross_positions),
              "cross_flags": np.asarray(columns["cross_flags"], dtype=np.int64),
              "local_available_s": np.asarray(columns["local_available_s"], dtype=np.float64),
              "available_s": np.asarray(columns["available_s"], dtype=np.float64)}
    item = {key: value for key, value in summary.items() if key != "frequency_mean"}
    item["frequency"] = {"mean": summary["frequency_mean"],
                         "slope_hz_per_s": np.asarray(columns["frequency_slope"], dtype=np.float64),
                         "slope_se": np.asarray(columns["frequency_slope_se"], dtype=np.float64),
                         "curvature_hz_per_s2": np.asarray(columns["frequency_curvature"], dtype=np.float64),
                         "curvature_se": np.asarray(columns["frequency_curvature_se"], dtype=np.float64)}
    item["amplitude"] = {"db": np.asarray(columns["level_db"], dtype=np.float64),
                         "slope_db_per_s": np.asarray(columns["amplitude_slope"], dtype=np.float64),
                         "slope_se": np.asarray(columns["amplitude_slope_se"], dtype=np.float64),
                         "curvature_db_per_s2": np.asarray(columns["amplitude_curvature"], dtype=np.float64)}
    item["phase_deviation"] = np.asarray(columns["phase_deviation"], dtype=np.float64)
    item["arrays"] = arrays
    return item


# ----------------------------------------------------------------------------------------- offline causal

def describe_causal(analysis: Analysis) -> dict:
    """Causal description of an analysed record: its frames fed, in order, to the causal engine."""
    engine = CausalEngine(analysis.sample_rate, analysis.config, [resolution.spec for resolution in analysis.resolutions])
    for index, resolution in enumerate(analysis.resolutions):
        frames = np.arange(len(resolution.times), dtype=np.int64)
        engine.ingest(index, frames, resolution.anchors, resolution.peaks(), resolution.power, np.abs(resolution.X),
                      resolution.time_shift, resolution.X, resolution.floor, resolution.artifact_floor)
    engine.finish(analysis.length)
    return engine.describe()


# ----------------------------------------------------------------------------------------- streaming

class StreamAnalyzer:
    """Causal analysis of audio pushed in chunks: the same peaks, tracks, flags, causal descriptors,
    relations, transients and regions as the offline causal analysis.

    ``history="full"`` keeps every result (``describe()``, ``all_peaks``, ``tracks``) for offline audit;
    ``history="bounded"`` keeps only what pending results need and hands finished results out through
    :meth:`drain` (memory independent of the stream length).

    Lost audio: ``push(chunk, start_sample=s)`` with ``s`` after the expected sample ends the current
    segment (every pending result is completed with the audio received) and starts a new one at ``s``;
    windows reaching before ``s`` are ``TRUNCATED``. Nothing is interpolated across the gap. ``restart()``
    does the same explicitly. Times stay absolute (samples since the stream start)."""

    def __init__(self, sample_rate: int, config: MeasureConfig | None = None, engine: SpectralEngine | None = None,
                 *, history: str = "full"):
        config = config or MeasureConfig(alignment="causal")
        if config.alignment != "causal":
            raise ValueError("Streaming needs alignment='causal'")
        if history not in ("full", "bounded"):
            raise ValueError("history must be 'full' or 'bounded'")
        self.sample_rate, self.config = sample_rate, config
        self.engine = engine or SpectralEngine("cpu", precision=config.precision)
        # AC-23 (L21): the same guard as offline, before the first chunk; the precision bound of every frame
        # comes from ``config.precision``, so an engine of another precision is refused, never used
        require_engine_precision(self.engine, config)
        self.specs = config.specs(sample_rate)
        self.keep = history == "full"
        self.latency_samples = [spec.size - 1 for spec in self.specs]
        self.segments: list[dict] = []
        self.received = 0
        self._pending: list[dict] = []
        self._start(0)

    def _start(self, start: int) -> None:
        self.buffer = np.zeros(0)
        self.origin = start
        self.record_start = start
        self.received = start
        self.next_frame = [-(-start // spec.hop) for spec in self.specs]
        self.causal = CausalEngine(self.sample_rate, self.config, self.specs, keep_history=self.keep,
                                   first_frames=list(self.next_frame))
        self.peaks: list[list[Peaks]] = [[] for _ in self.specs]
        self.frame_rows: list[list[tuple]] = [[] for _ in self.specs]
        self.segments.append({"start_sample": start, "engine": self.causal})

    def push(self, chunk: np.ndarray, start_sample: int | None = None) -> list[Peaks]:
        """Append audio; return, per resolution, the peaks of the frames completed by this chunk."""
        if start_sample is not None and start_sample != self.received:
            if start_sample < self.received:
                raise ValueError(f"Overlapping audio: sample {start_sample} was already received (next is {self.received})")
            self.restart(start_sample)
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
                                    anchors=anchors, origin=self.origin, record_start=self.record_start)
            peaks = resolution.peaks()
            peaks.frame = frames[peaks.frame]
            self.causal.ingest(index, frames, anchors, peaks, resolution.power, np.abs(resolution.X), resolution.time_shift,
                               resolution.X, resolution.floor, resolution.artifact_floor)
            if self.keep:
                self.peaks[index].append(peaks)
                self.frame_rows[index].append((anchors, resolution.power, resolution))
            self.next_frame[index] = int(frames[-1]) + 1
            produced.append(peaks)
        self.causal.advance(self.received)
        # keep only the audio the next frames need (their window and the one-sample lag)
        needed = min(self.next_frame[i] * spec.hop - spec.offset - 1 for i, spec in enumerate(self.specs))
        drop = max(0, needed - self.origin)
        if drop:
            self.buffer = self.buffer[drop:]
            self.origin += drop
        return produced

    def restart(self, at_sample: int | None = None) -> None:
        """End the current segment (complete every pending result) and start a new one at ``at_sample``."""
        at_sample = self.received if at_sample is None else int(at_sample)
        if at_sample < self.received:
            raise ValueError("A stream cannot restart in the past")
        self.causal.finish(self.received)
        self._pending.extend(self.causal.drain())
        self._start(at_sample)

    def finish(self) -> None:
        self.causal.finish(self.received)

    def drain(self) -> list[dict]:
        """Finished results since the previous call (records ``{"resolution", "size", "kind", "item"}``)."""
        out = self._pending + self.causal.drain()
        self._pending = []
        return out

    def describe(self) -> dict:
        """Description of the current segment (``history="full"``; call :meth:`finish` first)."""
        return self.causal.describe()

    def all_peaks(self, index: int) -> Peaks:
        if not self.keep:
            raise ValueError("all_peaks needs history='full'")
        return Peaks.concatenate(self.peaks[index])

    def tracks(self, index: int):
        return self.causal.states[index].tracker.tracks

    def analysis_view(self) -> Analysis:
        """The current segment as an :class:`~phonolab.measurement.Analysis` of :class:`StreamFrames`
        (``history="full"``): the power rows, anchors and peaks the stream computed, frame numbers counted
        from the stream's sample 0 -- what the surface descriptors of :mod:`phonolab.surfaces` read."""
        if not self.keep:
            raise ValueError("analysis_view needs history='full'")
        views = [StreamFrames(self, index) for index in range(len(self.specs))]
        return Analysis(self.sample_rate, self.config, views, max(1, round(self.config.hop_s * self.sample_rate)),
                        self.received, kind="record")

    def retained(self) -> dict:
        """What the analyzer currently holds (bounded-memory checks)."""
        return {"buffer_samples": len(self.buffer), "resolutions": self.causal.retained(),
                "history_records": len(self.causal.history) if self.causal.history is not None else 0}


class StreamFrames:
    """One resolution of a stream segment with the attributes the surface descriptors use. Row ``j`` is
    the frame with anchor ``j * hop`` (frames before the segment start are empty rows that are never
    selected: :func:`phonolab.surfaces.select_frames` requires the window inside the received audio)."""

    def __init__(self, stream: "StreamAnalyzer", index: int):
        spec = stream.specs[index]
        rows = stream.frame_rows[index]
        self.spec, self.sample_rate, self.config = spec, stream.sample_rate, stream.config
        first = int(rows[0][0][0]) // spec.hop if rows else stream.next_frame[index]
        count = (int(rows[-1][0][-1]) // spec.hop + 1) if rows else first
        bins = spec.size // 2 + 1
        self.anchors = np.arange(count, dtype=np.int64) * spec.hop
        self.power = np.zeros((count, bins))
        #: per-frame artifact floor (format + precision) of the frames the stream measured; the empty rows
        #: before the segment have no samples: nothing in them is above an infinite floor
        self.artifact_floor = np.full(count, np.inf)
        self.floor = np.full(count, np.inf)
        # INT-06 (L19): the per-frame sample error bound and precision floor the band bound
        # (:func:`phonolab.surfaces.band_floor_energy`) reads; infinite on the empty rows, as the artifact floor
        self.sample_error_bound = np.full(count, np.inf)
        self.precision_floor = np.full(count, np.inf)
        for anchors, power, resolution in rows:
            self.power[anchors // spec.hop] = power
            self.artifact_floor[anchors // spec.hop] = resolution.artifact_floor
            self.floor[anchors // spec.hop] = resolution.floor
            self.sample_error_bound[anchors // spec.hop] = resolution.sample_error_bound
            self.precision_floor[anchors // spec.hop] = resolution.precision_floor
        reference = rows[0][2] if rows else None
        self.window = window_values(spec, np.dtype(stream.config.precision)) if reference is None else reference.window
        self.window_sum = float(np.sum(self.window))
        self.frequencies = np.arange(bins) * stream.sample_rate / spec.size
        self.record_start = stream.record_start
        # windows that start before the segment start are excluded by record_start; the empty rows before
        # ``first`` have windows before it as well
        self.record_stop = stream.received
        self._first = first
        self._peaks = Peaks.concatenate(stream.peaks[index]) if stream.peaks[index] else Peaks.empty()
        self.length = stream.received

    @property
    def bin_hz(self) -> float:
        return self.sample_rate / self.spec.size

    def peaks(self) -> Peaks:
        return self._peaks


# ----------------------------------------------------------------------------------------- comparisons

def _walk(a, b, path: str, out: dict) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            out["mismatches"].append(f"{path}: keys {sorted(set(a) ^ set(b))}")
        for key in sorted(set(a) & set(b), key=str):
            _walk(a[key], b[key], f"{path}.{key}", out)
        return
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            out["mismatches"].append(f"{path}: length {len(a)} != {len(b)}")
            return
        for index, (x, y) in enumerate(zip(a, b)):
            _walk(x, y, f"{path}[{index}]", out)
        return
    if a is None or b is None or isinstance(a, (str, bool)) or isinstance(b, (str, bool)):
        if a != b:
            out["mismatches"].append(f"{path}: {a!r} != {b!r}")
        return
    x, y = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    if x.shape != y.shape:
        out["mismatches"].append(f"{path}: shape {x.shape} != {y.shape}")
        return
    if not np.array_equal(np.isnan(x), np.isnan(y)) or not np.array_equal(np.isinf(x), np.isinf(y)):
        out["mismatches"].append(f"{path}: NaN/inf pattern differs")
        return
    finite = np.isfinite(x)
    if finite.any():
        out["max_abs_difference"] = max(out["max_abs_difference"], float(np.max(np.abs(x[finite] - y[finite]))))
    out["values"] += int(x.size)


def compare_descriptions(a: dict, b: dict) -> dict:
    """Every field of two descriptions: structure, NaN pattern, largest absolute difference."""
    out = {"max_abs_difference": 0.0, "mismatches": [], "values": 0}
    _walk(a, b, "", out)
    out["identical_structure"] = not out["mismatches"]
    return out


def available_before(description: dict, cutoff_s: float) -> dict:
    """The part of a causal description that is final before ``cutoff_s``: point rows, track summaries,
    events, relations, transients and regions whose ``available_s`` precedes it."""
    out = []
    for result in description["resolutions"]:
        tracks = {}
        for track in result["tracks"]:
            rows = track["arrays"]["available_s"] < cutoff_s
            if not rows.any():
                continue
            entry = {"arrays": {key: value[rows] for key, value in track["arrays"].items()},
                     "frequency": {key: value[rows] for key, value in track["frequency"].items() if key != "mean"},
                     "amplitude": {key: value[rows] for key, value in track["amplitude"].items()},
                     "phase_deviation": track["phase_deviation"][rows],
                     "phase_jumps": [jump for jump in track["phase_jumps"] if jump["available_s"] < cutoff_s]}
            if track["available_s"] < cutoff_s:
                entry["summary"] = {key: value for key, value in track.items()
                                    if key not in ("arrays", "frequency", "amplitude", "phase_deviation", "phase_jumps")}
                entry["summary"]["frequency_mean"] = track["frequency"]["mean"]
            for key in ("onset", "offset"):
                if track[f"{key}_available_s"] < cutoff_s:
                    entry[f"{key}_s"] = track[f"{key}_s"]
            tracks[track["id"]] = entry
        out.append({"size": result["size"], "tracks": tracks,
                    "events": [item for item in result["events"] if item["available_s"] < cutoff_s],
                    "relations": [item for item in result["relations"] if item["available_s"] < cutoff_s],
                    "transients": [item for item in result["transients"] if item["available_s"] < cutoff_s],
                    "regions": [item for item in result["regions"] if item["available_s"] < cutoff_s]})
    return {"resolutions": out}
