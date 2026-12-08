"""Etapa D: evenimentele individuale ale unui segment (nu numai descriptorii agregați ai etapei C).

Revision D2 (completarea arhitecturii: spațiul de cercetare fără limite structurale fixe).

For one phonetic interval in one mode (``internal`` / ``isolated`` / ``context``, the analyses of
:mod:`phonolab.surfaces`) and every resolution:

* **components** -- *every* trajectory with at least :data:`MIN_COMPONENT_POINTS` clean points inside the
  interval's frames (clean = a valid *local* measurement: no flag of the point's own resolution, revision
  D6). The multiresolution evidence (``cross_flags``: UNRESOLVED / AMBIGUOUS, or no longer frame could
  check the point) does not remove a point: it is reported per component (``confirmed_points``: points the
  longer resolutions confirm as one individual component) and makes the interval not ``complete`` and the
  ``rank`` of the components above such a component uncertain. A component is a measured trajectory, not a
  confirmed individual physical component unless ``confirmed_points == clean_points``. There is no limit on
  their number: the count is what the data, the resolution and the reliability give. Per component
  (:data:`COMPONENT_FIELDS`): median frequency / level with their *propagated* standard errors, frequency
  and level slope / curvature (D7: the GLS derivatives of the most informative measurable segment,
  :func:`entry_dynamics`; never a fit across an interval that no measured window covers), first / last /
  level-maximum times with their physical time uncertainty (half a window), start / middle / end thirds,
  rising / falling fractions and direction changes counted between *independent* windows (one window
  apart) of the same continuously measured piece and only beyond the measurement uncertainty, span, phase
  coherence (circular mean of the
  phase advance left after removing the measured frequency: time-shift invariant), order crossings with
  the other components, and the dominance of the component in its band;
* **trajectories** -- every clean point of every component (frame, time, frequency, level, phase at the
  window centre, SNR), so every later relation can be computed from the measured trajectories; the complex
  STFT itself is not stored -- it is regenerated exactly from the PCM and the configuration (the cache key
  is the acoustic identity + :class:`~phonolab.measurement.MeasureConfig` + revisions);
* **peak clusters**, **bands** (third octave, UNMEASURABLE when narrower than two main lobes or below the
  floor), **transients**, **regions**, evidence scalars (alive / flagged fractions, ``complete``).

Per-point measurement uncertainty (white-noise calibration, re-checked by ``stage-d-audit``):
``sd(f) = KAPPA_F * lobe_hz / sqrt(2 snr)``, ``sd(L) = KAPPA_L * 8.686 / sqrt(2 snr)`` (``snr`` linear,
per point). A median over ``n_eff`` independent windows has ``se = sd / sqrt(n_eff)`` (consecutive frames of
one window overlap: they are not independent); the residual scatter of a quadratic fit is used instead
when it is larger (a component that moves irregularly is less certain than its SNR says).

:func:`segment_features` turns them into named scalar features with PRESENT / ABSENT / UNMEASURABLE states:

* component selectors without an upper rank: ``rank`` (k-th component by frequency, PRESENT only if no
  flagged / untracked peak lies below it *and* it never changes its frequency order with another component
  inside the interval: the rank is then certain), ``crank`` (k-th clean component, exploratory: a hidden
  lower component or a crossing would shift it) and ``lrank`` (k-th strongest by median level,
  UNMEASURABLE when its level is not distinguishable from its neighbours' in that order);
* **dynamic pair relations** ``{selector}{a}~{b}`` of every pair of components, on their *common* frames
  (the same times for both): mean, slope and curvature of ``log(f_b/f_a)``, mean and slope of
  ``L_b - L_a``, co-modulation of the detrended frequencies and levels, level lag, phase coupling
  (correlation of the phase residual increments: time-shift invariant), and the order of their onsets /
  level maxima / offsets (+1, 0, -1; 0 = not separable beyond one window: the physical time resolution);
* **cross-resolution correspondence** ``x{A}~{B}``: components of two resolutions are matched by
  *physics* -- frequency within the larger main lobe plus twice the combined standard error, and
  overlapping time spans -- never by rank index. One-to-one matches give ``log(f_B/f_A)``,
  ``L_B - L_A`` and the slope difference (named by the ``crank`` index at the longer window, labelled as
  such); one-to-many and many-to-one groups are ambiguous (UNMEASURABLE), counted as evidence;
* bands, energy, the strongest region, the first transient; evidence counts (never decomposed).

No phoneme-specific feature exists here: selectors are relative orders, never frequency lists.

Cache: :class:`EventCache` (SQLite), key = acoustic identity (:func:`phonolab.context.measurement_key`
fields) + :data:`EVENTS_REVISION`; metadata never enters a key.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import sqlite3
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Mapping

import numpy as np

from .measurement import LOBE_HALF_WIDTH, MEASUREMENT_REVISION, MeasureConfig
from .tracking import confirmed_mask, local_valid
from .surfaces import (MODES, PRESENT, UNMEASURABLE, energy_spectrum, floor_energy, frame_centres,
                       select_frames, unresolved_coverage)
from .trajectory import (DYNAMIC_FEATURES, PAIR_DYNAMIC_FEATURES, TRAJECTORY_REVISION, _design, piece_ids, shape_unit,
                         bartlett, component_dynamics, pair_dynamics)

EVENTS_REVISION = "D7"
#: revision of the features derived from the stored events (:func:`segment_features`): part of the identity of
#: an event set (analysis checkpoint), not of the measurement cache (no STFT is recomputed when it changes)
FEATURES_REVISION = f"{EVENTS_REVISION}+{TRAJECTORY_REVISION}"
#: clean points inside the interval for a trajectory to count as a component
MIN_COMPONENT_POINTS = 3
#: independent windows (one window apart) needed for correlations / lags between trajectories
MIN_INDEPENDENT = 4
#: per-point uncertainty calibration (white noise, 16-64 ms windows, 29-55 dB peak SNR: measured ratios
#: 0.23-0.27 for the frequency and 1.00-1.18 for the level; conservative values above every measured one;
#: re-checked by tests/test_stage_d2.py and stage-d-audit). Part of the cache key.
KAPPA_F = 0.30
KAPPA_L = 1.3
DB = 20 / math.log(10)
#: third-octave band edges (Hz), generic (not phoneme specific)
BAND_EDGES = tuple(float(62.5 * 2 ** (k / 3)) for k in range(0, 23))
COMPONENT_FIELDS = ("frequency_hz", "frequency_se_hz", "level_db", "level_se_db",
                    "frequency_slope_hz_per_s", "frequency_slope_se", "frequency_curvature_hz_per_s2",
                    "frequency_curvature_se", "level_slope_db_per_s", "level_slope_se", "level_curvature_db_per_s2",
                    "level_curvature_se", "first_s", "last_s", "peak_time_s", "clean_points", "longest_run",
                    "frequency_start_hz", "frequency_mid_hz", "frequency_end_hz", "level_start_db", "level_mid_db",
                    "level_end_db", "frequency_rise_fraction", "frequency_fall_fraction", "frequency_turns",
                    "level_rise_fraction", "level_fall_fraction", "level_turns", "span_fraction", "phase_coherence",
                    "crossings", "band_dominance_db", "independent_windows", "time_se_s", "confirmed_points")
CF = {name: i for i, name in enumerate(COMPONENT_FIELDS)}
TRAJECTORY_FIELDS = ("component", "frame", "time_s", "frequency_hz", "level_db", "phase_rad", "snr_db", "group_delay_s")
CLUSTER_FIELDS = ("frequency_hz", "clean_frames", "flagged_frames", "level_db")
#: per component property -> (feature suffix, unit). Suffixes ending in ``_se`` / names with ``count`` are
#: evidence (uncertainties, counts): kept for the propagation of uncertainty, never decomposed.
COMPONENT_FEATURES = {
    "frequency_hz": ("f", "Hz"), "frequency_se_hz": ("f_se", "Hz"), "level_db": ("L", "dB"), "level_se_db": ("L_se", "dB"),
    "frequency_slope_hz_per_s": ("fs", "Hz/s"), "frequency_slope_se": ("fs_se", "Hz/s"),
    "frequency_curvature_hz_per_s2": ("fc", "Hz/s^2"), "frequency_curvature_se": ("fc_se", "Hz/s^2"),
    "level_slope_db_per_s": ("Ls", "dB/s"), "level_slope_se": ("Ls_se", "dB/s"),
    "level_curvature_db_per_s2": ("Lc", "dB/s^2"), "level_curvature_se": ("Lc_se", "dB/s^2"),
    "first_s": ("ton", "s"), "last_s": ("toff", "s"), "peak_time_s": ("tmax", "s"),
    "frequency_start_hz": ("fa", "Hz"), "frequency_mid_hz": ("fm", "Hz"), "frequency_end_hz": ("fe", "Hz"),
    "level_start_db": ("La", "dB"), "level_mid_db": ("Lm", "dB"), "level_end_db": ("Le", "dB"),
    "frequency_rise_fraction": ("frise", "1"), "frequency_fall_fraction": ("ffall", "1"),
    "frequency_turns": ("fturn", "count"), "level_rise_fraction": ("Lrise", "1"), "level_fall_fraction": ("Lfall", "1"),
    "level_turns": ("Lturn", "count"), "span_fraction": ("span", "1"), "phase_coherence": ("phc", "1"),
    "crossings": ("cross_count", "count"), "band_dominance_db": ("Lb", "dB"), "time_se_s": ("t_se", "s"),
}
#: per-component trajectory features added in revision D4 (GLS derivatives with the overlap covariance,
#: located shape events, interruptions, phase / group delay; :func:`phonolab.trajectory.component_dynamics`).
#: ``fs`` / ``fc`` / ``Ls`` / ``Lc`` and their standard errors are replaced by the GLS values.
for _suffix, _unit in DYNAMIC_FEATURES.items():
    if _suffix not in {s for s, _ in COMPONENT_FEATURES.values()}:
        COMPONENT_FEATURES[f"dynamic:{_suffix}"] = (_suffix, _unit)
#: event orders of two components: (suffix, event of a, event of b); +1 = a before b, -1 = b before a, both
#: demonstrated beyond the time bounds of the two events; 0 = simultaneous within one window (demonstrated:
#: same frame, neither event censored by the interval edge); not emitted = not decidable (UNMEASURABLE)
ORDERS = (("o_on", "on", "on"), ("o_max", "max", "max"), ("o_off", "off", "off"), ("o_fmax", "fmax", "fmax"),
          ("o_fmin", "fmin", "fmin"), ("o_Lmin", "Lmin", "Lmin"), ("o_turn", "turn", "turn"),
          ("o_on_max", "on", "max"), ("o_max_on", "max", "on"), ("o_off_on", "off", "on"), ("o_on_off", "on", "off"))
#: dynamic pair relation suffix -> unit
PAIR_FEATURES = {"lr": "1", "lr_s": "1/s", "lr_c": "1/s^2", "dL": "dB", "dL_s": "dB/s", "fco": "1", "Lco": "1",
                 "Llag": "s", "phx": "1", "rph_c": "1", "rph_s": "1", "rph_R": "1",
                 **PAIR_DYNAMIC_FEATURES, **{name: "order" for name, _, _ in ORDERS}}
#: relations of three components (consecutive in frequency order): spacing ratio log(f_c/f_b) / log(f_b/f_a)
TRIPLET_FEATURES = {"sr": "1", "sr_se": "1", "sr_s": "1/s"}
#: relations of the whole set of components of one segment and resolution
GROUP_FEATURES = {"fspan": "1", "Lmed": "dB", "gcm": "1", "gcm_n_count": "count"}
#: cross-resolution suffix -> unit (one-to-one matches by crank at the longer window; groups by the
#: component at the shorter window, ``brank``)
CROSS_FEATURES = {"lf": "1", "lf_se": "1", "dL": "dB", "dL_se": "dB", "dfs": "Hz/s", "dfs_se": "Hz/s",
                  "match_reliab": "1", "glf": "1", "gdL": "dB", "gn_count": "count", "slf": "1", "sn_count": "count",
                  "gvalid": "order", "svalid": "order"}
SELECTORS = ("rank", "crank", "lrank", "brank")
PAIR_SELECTORS = ("rank", "crank", "lrank")
#: pairs among the certain components ordered by level (lrank): D5 removed the limit of 4 (None = every pair)
LRANK_PAIRS = None


# ----------------------------------------------------------------------------------------- helpers

def _piece_scatter(times: np.ndarray, values: np.ndarray, piece: np.ndarray, n_eff: int) -> float:
    """Residual scatter of quadratic fits *inside* each continuously measured piece with at least five points
    (pooled over the pieces; never a fit across an unmeasured interval), as a standard error of the median
    over ``n_eff`` independent windows; 0 when no piece allows it."""
    total, dof = 0.0, 0
    for p in np.unique(piece):
        sel = piece == p
        t, v = times[sel], values[sel]
        if len(t) < 5 or np.ptp(t) <= 0:
            continue
        t0 = t - t.mean()
        residual = v - np.polyval(np.polyfit(t0, v, 2), t0)
        total += float(np.sum(residual ** 2))
        dof += len(t) - 3
    if dof <= 0:
        return 0.0
    return float(np.sqrt(total / dof / n_eff)) * math.sqrt(math.pi / 2)


def _thirds(times: np.ndarray, values: np.ndarray) -> tuple[float, float, float]:
    if len(times) < 3 or np.ptp(times) <= 0:
        return math.nan, math.nan, math.nan
    edges = times.min() + np.ptp(times) * np.array([1 / 3, 2 / 3])
    parts = (times <= edges[0], (times > edges[0]) & (times <= edges[1]), times > edges[1])
    return tuple(float(np.median(values[p])) if p.any() else math.nan for p in parts)


def _independent(frames: np.ndarray, step: int) -> np.ndarray:
    """Positions of points at least one window apart (greedy from the first): independent windows."""
    chosen, last = [], None
    for i, frame in enumerate(frames):
        if last is None or frame - last >= step:
            chosen.append(i)
            last = frame
    return np.asarray(chosen, dtype=np.int64)


def _directions(values: np.ndarray, sd: np.ndarray, picked: np.ndarray,
                piece: np.ndarray | None = None) -> tuple[float, float, float]:
    """Rising / falling fractions of the steps between independent windows of the same continuously measured
    piece (``piece``: a step across an unmeasured interval is not a step) and the direction changes inside
    the pieces; a step counts only beyond twice its measurement uncertainty (else no change is detected --
    not a demonstrated stability)."""
    if len(picked) < 2:
        return math.nan, math.nan, math.nan
    step = np.diff(values[picked])
    limit = 2 * np.sqrt(sd[picked][1:] ** 2 + sd[picked][:-1] ** 2)
    sign = np.where(step > limit, 1, np.where(step < -limit, -1, 0))
    ids = np.zeros(len(picked), dtype=np.int64) if piece is None else np.asarray(piece)[picked]
    inside = ids[1:] == ids[:-1]
    if not inside.any():
        return math.nan, math.nan, math.nan
    turns, possible = 0, False
    for p in np.unique(ids[1:][inside]):
        own = sign[inside & (ids[1:] == p)]
        if len(own) >= 2:
            possible = True
            signed = own[own != 0]
            turns += int(np.sum(signed[1:] != signed[:-1]))
    return (float(np.mean(sign[inside] > 0)), float(np.mean(sign[inside] < 0)),
            float(turns) if possible else math.nan)


def _wrap(x: np.ndarray) -> np.ndarray:
    return (x + np.pi) % (2 * np.pi) - np.pi


def _phase_residuals(frames, times, frequencies, phases) -> tuple[np.ndarray, np.ndarray]:
    """Phase advance minus 2 pi x the trapezoid of the measured frequency between consecutive frames
    (positions of the later point and the residuals). Absolute phase never enters: time-shift invariant."""
    consecutive = np.flatnonzero(np.diff(frames) == 1)
    dt = times[consecutive + 1] - times[consecutive]
    advance = 2 * np.pi * 0.5 * (frequencies[consecutive] + frequencies[consecutive + 1]) * dt
    return consecutive + 1, _wrap(phases[consecutive + 1] - phases[consecutive] - advance)


def _sd_points(snr_db: np.ndarray, lobe_hz: float) -> tuple[np.ndarray, np.ndarray]:
    snr = 10 ** (np.asarray(snr_db, dtype=float) / 10)
    root = np.sqrt(2 * np.maximum(snr, 1e-300))
    return KAPPA_F * lobe_hz / root, KAPPA_L * DB / root


def _band_index(frequency: float) -> int:
    for j, (low, high) in enumerate(zip(BAND_EDGES[:-1], BAND_EDGES[1:])):
        if low <= frequency < high:
            return j
    return -1


# ----------------------------------------------------------------------------------------- components

def _components(tracks, frames, checked, start_s, frame_times, *, lobe_hz: float, step: int, window_s: float,
                duration_s: float, band_abs_db: np.ndarray) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Component table (sorted by median frequency), trajectories, the count of points that are not valid
    local measurements (``unclean``) and the count of valid local points of the components that the longer
    resolutions do not confirm as one individual component (``unconfirmed``: UNRESOLVED / AMBIGUOUS, or
    not checked)."""
    selected = np.zeros(int(frames.max()) + 1, dtype=bool)
    verified = np.zeros_like(selected)
    selected[frames] = True
    verified[frames] = True if checked is None else np.asarray(checked, dtype=bool)
    rows, paths, unclean, unconfirmed = [], [], 0, 0
    for track in tracks:
        arrays = track["arrays"]
        frame = np.asarray(arrays["frame"])
        index = np.minimum(frame, frames.max())
        inside = (frame <= frames.max()) & selected[index]
        # valid local measurements stay researchable whatever the longer windows show (C7 / D6)
        mask = inside & local_valid(arrays["flags"])
        confirmed = mask & confirmed_mask(arrays) & verified[index]
        unclean += int((inside & ~mask).sum())
        unconfirmed += int((mask & ~confirmed).sum())
        if mask.sum() < MIN_COMPONENT_POINTS:
            continue
        n_confirmed = float(confirmed.sum())
        fr = frame[mask]
        f = np.asarray(arrays["frequency"], dtype=float)[mask]
        amp = np.asarray(arrays["amplitude"], dtype=float)[mask]
        phase = np.asarray(arrays["phase"], dtype=float)[mask]
        snr = np.asarray(arrays["snr_db"], dtype=float)[mask]
        # group delay -d phi / d omega of the point = its reassigned time minus the window centre
        group_delay = (np.asarray(arrays["time"], dtype=float)[mask] - np.asarray(arrays["frame_time"], dtype=float)[mask]
                       if "time" in arrays and "frame_time" in arrays else np.full(int(mask.sum()), np.nan))
        level = 20 * np.log10(np.maximum(amp, 1e-300))
        times = frame_times[fr] - start_s
        n = len(f)
        sd_f, sd_l = _sd_points(snr, lobe_hz)
        picked = _independent(fr, step)
        n_eff = max(1, len(picked))
        # standard error of the medians: per-point uncertainty over the independent windows, or the
        # residual scatter of quadratic fits inside the measured pieces when larger (irregular motion)
        se_f = float(np.sqrt(np.mean(sd_f ** 2) / n_eff)) * math.sqrt(math.pi / 2)
        se_l = float(np.sqrt(np.mean(sd_l ** 2) / n_eff)) * math.sqrt(math.pi / 2)
        # continuously measured pieces (D7): no fit, step or direction change spans an interval that no
        # measured window covers
        piece = piece_ids(fr, step)
        for values, name in ((f, "f"), (level, "l")):
            scatter = _piece_scatter(times, values, piece, n_eff)
            if name == "f":
                se_f = max(se_f, scatter)
            else:
                se_l = max(se_l, scatter)
        # slopes / curvatures: placeholders, always replaced by the GLS derivatives of the measurable segments
        # (:func:`entry_dynamics` -> :func:`phonolab.trajectory.component_dynamics`) before any use
        fs = fs_se = fc = fc_se = ls = ls_se = lc = lc_se = math.nan
        runs = np.split(np.arange(n), np.flatnonzero(np.diff(fr) != 1) + 1)
        f_rise, f_fall, f_turn = _directions(f, sd_f, picked, piece)
        l_rise, l_fall, l_turn = _directions(level, sd_l, picked, piece)
        position, residuals = _phase_residuals(fr, times, f, phase)
        coherence = float(abs(np.mean(np.exp(1j * residuals)))) if len(residuals) >= 3 else math.nan
        median_f = float(np.median(f))
        band = _band_index(median_f)
        dominance = math.nan
        if band >= 0 and np.isfinite(band_abs_db[band]):
            dominance = float(10 * math.log10(max(float(np.median(amp)) ** 2 / 2, 1e-300)) - band_abs_db[band])
        rows.append([median_f, se_f, float(np.median(level)), se_l, fs, fs_se, fc, fc_se, ls, ls_se, lc, lc_se,
                     float(times.min()), float(times.max()), float(times[np.argmax(amp)]), float(n),
                     float(max(len(r) for r in runs)), *_thirds(times, f), *_thirds(times, level),
                     f_rise, f_fall, f_turn, l_rise, l_fall, l_turn,
                     float(np.ptp(times) / duration_s) if duration_s > 0 else math.nan, coherence,
                     0.0, dominance, float(n_eff), window_s / 2, n_confirmed])
        paths.append(np.column_stack([np.full(n, len(rows) - 1, dtype=float), fr.astype(float), times, f, level, phase,
                                      snr, group_delay]))
    if not rows:
        return np.zeros((0, len(COMPONENT_FIELDS))), np.zeros((0, len(TRAJECTORY_FIELDS))), unclean, unconfirmed
    table = np.asarray(rows, dtype=float)
    order = np.argsort(table[:, 0], kind="stable")
    rename = np.empty(len(order), dtype=float)
    rename[order] = np.arange(len(order))
    table = table[order]
    trajectory = np.concatenate(paths)
    trajectory[:, 0] = rename[trajectory[:, 0].astype(int)]
    trajectory = trajectory[np.lexsort((trajectory[:, 1], trajectory[:, 0]))]
    table[:, CF["crossings"]] = _crossings(trajectory, len(table), lobe_hz)
    return table, trajectory, unclean, unconfirmed


def _split(trajectory: np.ndarray, count: int) -> list[np.ndarray]:
    index = trajectory[:, 0].astype(int)
    edges = np.searchsorted(index, np.arange(count + 1))
    return [trajectory[edges[k]:edges[k + 1]] for k in range(count)]


def _common(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    _, ia, ib = np.intersect1d(a[:, 1], b[:, 1], assume_unique=True, return_indices=True)
    return ia, ib


def _crossings(trajectory: np.ndarray, count: int, lobe_hz: float) -> np.ndarray:
    """Changes of frequency order with every other component on common frames, beyond twice the combined
    per-point uncertainty (a component inside the uncertainty of another is not ordered at that frame)."""
    parts = _split(trajectory, count)
    out = np.zeros(count)
    for a, b in combinations(range(count), 2):
        ia, ib = _common(parts[a], parts[b])
        if len(ia) < 2:
            continue
        pa, pb = parts[a][ia], parts[b][ib]
        sa, _ = _sd_points(pa[:, 6], lobe_hz)
        sb, _ = _sd_points(pb[:, 6], lobe_hz)
        d = pb[:, 3] - pa[:, 3]
        limit = 2 * np.sqrt(sa ** 2 + sb ** 2)
        sign = np.where(d > limit, 1, np.where(d < -limit, -1, 0))
        signed = sign[sign != 0]
        changes = float(np.sum(signed[1:] != signed[:-1]))
        out[a] += changes
        out[b] += changes
    return out


def _clusters(peaks, frames, lobe_hz) -> np.ndarray:
    chosen = np.isin(peaks.frame, frames)
    f = np.asarray(peaks.frequency)[chosen]
    if not len(f):
        return np.zeros((0, len(CLUSTER_FIELDS)))
    clean = (np.asarray(peaks.flags)[chosen] == 0)
    level = 20 * np.log10(np.maximum(np.asarray(peaks.amplitude)[chosen], 1e-300))
    frame = np.asarray(peaks.frame)[chosen]
    order = np.argsort(f)
    f, clean, level, frame = f[order], clean[order], level[order], frame[order]
    cut = np.flatnonzero(np.diff(f) > lobe_hz) + 1
    rows = []
    for part in np.split(np.arange(len(f)), cut):
        c = clean[part]
        rows.append((float(np.median(f[part][c] if c.any() else f[part])), float(len(set(frame[part][c].tolist()))),
                     float(len(set(frame[part][~c].tolist()))), float(np.median(level[part][c])) if c.any() else math.nan))
    return np.asarray(rows, dtype=float)


def _bands(resolution, frames, alive) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Band levels relative to the interval energy (dB), their states, the absolute band energies (dB of
    mean-square units, the units of a sinusoid's ``A^2/2``; NaN where unmeasurable) and the standard errors of
    the relative levels: the frame-to-frame scatter of the band share over the independent windows of the
    interval (consecutive frames overlap and are not counted as independent), by the delta method."""
    values = np.full(len(BAND_EDGES) - 1, np.nan)
    absolute = np.full(len(BAND_EDGES) - 1, np.nan)
    se = np.full(len(BAND_EDGES) - 1, np.nan)
    states = np.full(len(BAND_EDGES) - 1, UNMEASURABLE, dtype=np.int8)
    if not alive.any():
        return values, states, absolute, se
    per_frame = energy_spectrum(resolution, frames[alive])
    energy = per_frame.mean(axis=0)
    total = float(energy.sum())
    frame_total = per_frame.sum(axis=1)
    step = max(1, int(round(resolution.spec.size / resolution.spec.hop)))
    independent = max(1, len(_independent(np.asarray(frames)[alive], step)))
    lobe = LOBE_HALF_WIDTH[resolution.spec.window] * resolution.bin_hz
    # per-bin share of the mean (over the alive frames) of the frames' artifact floors
    floor = float(np.mean(floor_energy(resolution, np.asarray(frames)[alive]))) / max(len(resolution.frequencies), 1)
    for j, (low, high) in enumerate(zip(BAND_EDGES[:-1], BAND_EDGES[1:])):
        if high - low < 2 * lobe or high > resolution.sample_rate / 2:
            continue                                   # narrower than the main lobe: not separable
        band = (resolution.frequencies >= low) & (resolution.frequencies < high)
        e = float(energy[band].sum())
        if e > floor * band.sum() and total > 0:
            values[j], states[j] = 10 * math.log10(e / total), PRESENT
            absolute[j] = 10 * math.log10(e)
            if independent >= 2:
                share = per_frame[:, band].sum(axis=1) / e - frame_total / total
                se[j] = float(10 / math.log(10) * np.std(share, ddof=1) / math.sqrt(independent))
    return values, states, absolute, se


def _empty_entry(entry: dict) -> dict:
    entry.update(alive_fraction=0.0, complete=False, unconfirmed_points=0,
                 components=np.zeros((0, len(COMPONENT_FIELDS))),
                 trajectories=np.zeros((0, len(TRAJECTORY_FIELDS))),
                 clusters=np.zeros((0, len(CLUSTER_FIELDS))), bands=np.full(len(BAND_EDGES) - 1, np.nan),
                 band_states=np.full(len(BAND_EDGES) - 1, UNMEASURABLE, dtype=np.int8),
                 band_se=np.full(len(BAND_EDGES) - 1, np.nan),
                 flagged_fraction=math.nan, transients=np.zeros(0), regions=np.zeros((0, 4)), energy_db=math.nan)
    return entry


def segment_events(analysis, description, start_s: float, end_s: float, mode: str, peaks=None) -> dict:
    """Events of the interval ``[start_s, end_s)`` (analysis timeline) in ``mode``; see the module docstring."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    peaks = peaks if peaks is not None else [resolution.peaks() for resolution in analysis.resolutions]
    out = {"mode": mode, "duration_s": end_s - start_s, "resolutions": []}
    for index, resolution in enumerate(analysis.resolutions):
        frames = select_frames(resolution, start_s, end_s, mode)
        label = f"{resolution.spec.size * 1000 / resolution.sample_rate:g}"
        entry = {"label": label, "frames": int(len(frames)), "lobe_hz": LOBE_HALF_WIDTH[resolution.spec.window] * resolution.bin_hz,
                 "hop_s": resolution.spec.hop / resolution.sample_rate,
                 "window_s": resolution.spec.size / resolution.sample_rate, "window": resolution.spec.window}
        if len(frames):
            centres = frame_centres(resolution)
            entry["first_frame_s"] = float(centres[frames[0]] - start_s)
            entry["last_frame_s"] = float(centres[frames[-1]] - start_s)
        if not len(frames):
            out["resolutions"].append(_empty_entry(entry))
            continue
        energy = energy_spectrum(resolution, frames).sum(axis=1)
        alive = energy > floor_energy(resolution, frames)
        checked = unresolved_coverage(analysis, index, frames)
        result = description["resolutions"][index]
        frame_times = frame_centres(resolution)
        bands, band_states, band_abs, band_se = _bands(resolution, frames, alive)
        step = max(1, int(round(resolution.spec.size / resolution.spec.hop)))
        components, trajectories, unclean, unconfirmed = _components(
            result["tracks"], frames, checked, start_s, frame_times, lobe_hz=entry["lobe_hz"], step=step,
            window_s=entry["window_s"], duration_s=end_s - start_s, band_abs_db=band_abs)
        clusters = _clusters(peaks[index], frames, entry["lobe_hz"])
        chosen = np.isin(peaks[index].frame, frames)
        flagged = int(np.sum(np.asarray(peaks[index].flags)[chosen] != 0))
        frame_set = set(frames.tolist())
        hits = [item["time_s"] - start_s for item in result["transients"] if item["frame"] in frame_set]
        regions = []
        for item in result["regions"]:
            times = np.asarray(item["trajectory"]["time_s"])
            inside = (times >= start_s) & (times < end_s)
            if inside.any():
                centroid = np.asarray(item["trajectory"]["centroid_hz"])[inside]
                # standard error of the median centroid: its scatter over the independent windows (NaN with < 2)
                n_ind = len(centroid) * resolution.spec.hop / resolution.spec.size
                centroid_se = (float(np.std(centroid, ddof=1) / math.sqrt(n_ind) * math.sqrt(math.pi / 2))
                               if n_ind >= 2 and len(centroid) >= 2 else math.nan)
                regions.append((float(np.median(centroid)), item["bandwidth_hz"],
                                float(np.median(np.asarray(item["trajectory"]["energy_db"])[inside])), centroid_se))
        entry.update(alive_fraction=float(alive.mean()), components=components, trajectories=trajectories,
                     clusters=clusters, bands=bands, band_states=band_states, band_se=band_se,
                     flagged_fraction=flagged / max(int(chosen.sum()), 1) if chosen.any() else 0.0,
                     unconfirmed_points=int(unconfirmed),
                     complete=bool(alive.all() and flagged == 0 and unclean == 0 and unconfirmed == 0),
                     transients=np.asarray(hits, dtype=float), regions=np.asarray(regions, dtype=float).reshape(-1, 4),
                     energy_db=float(10 * math.log10(max(float(energy[alive].mean()) if alive.any() else 0.0, 1e-300))))
        out["resolutions"].append(entry)
    return out


def measure_events(samples: np.ndarray, sample_rate: int, start: int, stop: int, mode: str, config=None, *,
                   context: tuple | None = None) -> dict:
    """:func:`segment_events` of ``[start, stop)`` of a recording (same analyses as ``measure_interval``)."""
    from .measurement import analyze, analyze_interior
    from .tracking import describe

    if mode == "internal":
        piece = analyze_interior(np.asarray(samples)[start:stop], sample_rate, config)
        return segment_events(piece, describe(piece), 0.0, (stop - start) / sample_rate, "internal")
    if mode == "isolated":
        piece = analyze(np.asarray(samples)[start:stop], sample_rate, config)
        return segment_events(piece, describe(piece), 0.0, (stop - start) / sample_rate, "isolated")
    if context is None:
        full = analyze(samples, sample_rate, config)
        context = (full, describe(full), [resolution.peaks() for resolution in full.resolutions])
    full, description, peaks = context
    return segment_events(full, description, start / sample_rate, stop / sample_rate, "context", peaks=peaks)


# ----------------------------------------------------------------------------------------- features

def parse_feature(name: str) -> dict:
    """Structure of a feature name of :func:`segment_features` (mode, resolution or resolution pair,
    selector, rank / rank pair / rank triplet, property); ``aggregated:`` names are the stage C descriptors
    of :class:`phonolab.context.ContextTable` (kind ``aggregated``)."""
    if name.startswith("aggregated:"):
        info = parse_feature(name[len("aggregated:"):])
        info.update(name=name, kind="aggregated", mode="aggregated:" + info["mode"])
        return info
    parts = name.split(":")
    out = {"name": name, "mode": parts[0], "resolution": parts[1] if len(parts) > 1 else "", "selector": None,
           "rank": None, "pair": None, "triplet": None, "property": parts[-1], "kind": "segment"}
    if out["resolution"].startswith("x"):
        out["kind"] = "cross"
        out["resolutions"] = tuple(out["resolution"][1:].replace("-", "~").split("~"))
    if len(parts) == 4:
        head = parts[2]
        selector = head.rstrip("0123456789~")
        for candidate in SELECTORS:
            if head.startswith(candidate) and head[len(candidate):len(candidate) + 1].isdigit():
                selector = candidate
        rest = head[len(selector):]
        out["selector"] = selector
        if rest.count("~") == 2:
            out.update(triplet=tuple(int(x) for x in rest.split("~")), kind="triplet")
        elif "~" in rest:
            a, b = rest.split("~")
            out.update(pair=(int(a), int(b)), kind="pair")
        else:
            out["rank"] = int(rest)
            if out["kind"] != "cross":
                out["kind"] = "component"
    elif parts[-1].startswith("band"):
        out["kind"] = "band"
    return out


def _detrended(times: np.ndarray, values: np.ndarray) -> np.ndarray:
    return values - np.polyval(np.polyfit(times - times.mean(), values, 1), times - times.mean())


def _corr(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 5 or np.std(x) <= 0 or np.std(y) <= 0:
        return math.nan
    return float(np.corrcoef(x, y)[0, 1])


def _order3(ta: float, ba: float, ca: str | None, tb: float, bb: float, cb: str | None, margin: float) -> float:
    """Order of two event times with bounds ``ba`` / ``bb`` (the true time lies within ``t +- b``) and the
    censoring of each (``"early"``: an onset at the first frame of the interval, the true time may be earlier;
    ``"late"``: an offset at the last frame). +1 / -1 only when demonstrated beyond both bounds and not undone
    by a censoring; 0 only when the two times are equal within ``margin`` once the bounds are added (and
    neither is censored); NaN otherwise (not decidable: UNMEASURABLE, never mixed with simultaneity)."""
    if not all(math.isfinite(x) for x in (ta, ba, tb, bb)):
        return math.nan
    d, bound = tb - ta, ba + bb
    if d > bound and ca != "late" and cb != "early":
        return 1.0
    if d < -bound and ca != "early" and cb != "late":
        return -1.0
    if ca is None and cb is None and abs(d) + bound <= margin:
        return 0.0
    return math.nan


def _events_of(row: np.ndarray, dynamics: dict, window_s: float, edges: tuple | None, hop_s: float) -> dict:
    """Event times of one component with their bounds and censoring (see :func:`_order3`)."""
    half = window_s / 2
    first, last = row[CF["first_s"]], row[CF["last_s"]]
    early = edges is not None and first <= edges[0] + hop_s / 2
    late = edges is not None and last >= edges[1] - hop_s / 2
    get = dynamics.get
    return {"on": (first, get("ton_se", half), "early" if early else None),
            "off": (last, get("toff_se", half), "late" if late else None),
            "max": (get("tLmax", math.nan), get("tLmax_se", math.nan), None),
            "fmax": (get("tfmax", math.nan), get("tfmax_se", math.nan), None),
            "fmin": (get("tfmin", math.nan), get("tfmin_se", math.nan), None),
            "Lmin": (get("tLmin", math.nan), get("tLmin_se", math.nan), None),
            "turn": (get("tfturn", math.nan), window_s, None)}


def pair_relations(pa: np.ndarray, pb: np.ndarray, ca: np.ndarray, cb: np.ndarray, *, hop_s: float,
                   window_s: float, lobe_hz: float, window: str = "blackman-harris", da: dict | None = None,
                   db: dict | None = None, edges: tuple | None = None) -> dict[str, float]:
    """Dynamic relations of two components (trajectories ``pa``, ``pb``; table rows ``ca``, ``cb``;
    trajectory features ``da``, ``db`` of :func:`phonolab.trajectory.component_dynamics`) on their common
    frames; see the module docstring. ``edges`` = times of the first / last frame of the interval (for the
    censoring of onsets / offsets). NaN = not measurable with these points."""
    out = {name: math.nan for name in PAIR_FEATURES}
    da = da if da is not None else {}
    db = db if db is not None else {}
    ea, eb = _events_of(ca, da, window_s, edges, hop_s), _events_of(cb, db, window_s, edges, hop_s)
    for key, event_a, event_b in ORDERS:
        out[key] = _order3(*ea[event_a], *eb[event_b], window_s)
    # temporal overlap of the two components (common span / union span)
    union = max(ca[CF["last_s"]], cb[CF["last_s"]]) - min(ca[CF["first_s"]], cb[CF["first_s"]])
    common = min(ca[CF["last_s"]], cb[CF["last_s"]]) - max(ca[CF["first_s"]], cb[CF["first_s"]])
    if union > 0:
        out["ovl"] = float(max(common, 0.0) / union)
    # ratio of the frequency slopes when both are demonstrated (relations between derivatives)
    fs_a, se_a = da.get("fs", math.nan), da.get("fs_se", math.nan)
    fs_b, se_b = db.get("fs", math.nan), db.get("fs_se", math.nan)
    if all(math.isfinite(x) for x in (fs_a, se_a, fs_b, se_b)) and abs(fs_a) > 2 * se_a and abs(fs_b) > 2 * se_b:
        out["rsr"] = fs_b / fs_a
        out["rsr_se"] = abs(out["rsr"]) * math.hypot(se_a / fs_a, se_b / fs_b)
    ia, ib = _common(pa, pb)
    if len(ia) < MIN_COMPONENT_POINTS:
        return out
    a, b = pa[ia], pb[ib]
    times = a[:, 2]
    out["lr"] = float(np.mean(np.log(b[:, 3] / a[:, 3])))
    out["dL"] = float(np.mean(b[:, 4] - a[:, 4]))
    for key, value in pair_dynamics(a, b, lobe_hz=lobe_hz, hop_s=hop_s, window_s=window_s, window=window).items():
        if math.isfinite(value):
            out[key] = value
    # co-modulation, lag and phase coupling: correlations of autocorrelated series, measurable only with a
    # Bartlett effective sample size >= MIN_BARTLETT (overlapping windows are never counted as independent)
    # and a variation above the measurement uncertainty of both components (else they would correlate
    # measurement noise)
    if len(ia) >= 5 and np.ptp(times) > 0:
        sfa, sla = _sd_points(a[:, 6], lobe_hz)
        sfb, slb = _sd_points(b[:, 6], lobe_hz)
        fa, fb = _detrended(times, a[:, 3]), _detrended(times, b[:, 3])
        if np.var(fa) > np.mean(sfa ** 2) and np.var(fb) > np.mean(sfb ** 2):
            out["fco"] = bartlett(fa, fb, times)[0]
        la, lb = _detrended(times, a[:, 4]), _detrended(times, b[:, 4])
        if np.var(la) > np.mean(sla ** 2) and np.var(lb) > np.mean(slb ** 2):
            out["Lco"] = bartlett(la, lb, times)[0]
            if math.isfinite(out["Lco"]) and np.all(np.diff(a[:, 1]) == 1):
                lags = range(-(len(ia) // 3), len(ia) // 3 + 1)
                scores = [np.corrcoef(la[max(0, -k):len(la) - max(0, k)], lb[max(0, k):len(lb) - max(0, -k)])[0, 1]
                          for k in lags]
                out["Llag"] = float(list(lags)[int(np.nanargmax(scores))] * hop_s)
        posa, ra = _phase_residuals(a[:, 1], times, a[:, 3], a[:, 5])
        _, rb = _phase_residuals(b[:, 1], times, b[:, 3], b[:, 5])
        # amplitude and phase noise are the two quadratures of the same complex noise: sd(phase) = sd(A)/A
        spa = sla[posa] / DB if len(posa) else sla
        spb = slb[posa] / DB if len(posa) else slb
        if (len(ra) == len(rb) and len(ra) >= 5 and np.var(ra) > 2 * np.mean(spa ** 2)
                and np.var(rb) > 2 * np.mean(spb ** 2)):
            out["phx"] = bartlett(ra, rb, times[posa])[0]
    # relative phase of a harmonic pair: psi = phi_b - h phi_a (h = the integer nearest f_b / f_a >= 2) at the
    # same window centres; a time shift tau adds 2 pi (f_b - h f_a) tau = 0, so psi is time-shift invariant
    # (absolute phases are not). Measurable only when psi is consistent: Rayleigh test over the effective
    # number of independent windows (n_eff R^2 > 3, p < 0.05); its value is the circular mean and coherence R.
    h = int(round(float(np.median(b[:, 3] / a[:, 3]))))
    design = _design(times, np.ones(len(times)), a[:, 1], hop_s=hop_s, window_s=window_s, window=window, kind="level")
    n_eff = design["n_eff"] if design else 0.0
    if h >= 2 and n_eff >= MIN_INDEPENDENT:
        psi = np.exp(1j * (b[:, 5] - h * a[:, 5]))
        mean = complex(np.mean(psi))
        coherence = abs(mean)
        if n_eff * coherence ** 2 > 3:
            out["rph_c"], out["rph_s"], out["rph_R"] = mean.real / coherence, mean.imag / coherence, coherence
    return out


def triplet_relations(ab: dict, bc: dict) -> dict[str, float]:
    """Spacing ratio of three components a < b < c, ``log(f_c/f_b) / log(f_b/f_a)`` from the pair relations
    (``lr`` of b~c over ``lr`` of a~b) with its standard error (worst case for the dependence through b: the
    relative errors add linearly) and its rate of change; NaN when the denominator is not distinguishable
    from zero."""
    out = {name: math.nan for name in TRIPLET_FEATURES}
    x, y = ab.get("lr", math.nan), bc.get("lr", math.nan)
    sx, sy = ab.get("lr_se", math.nan), bc.get("lr_se", math.nan)
    if not all(math.isfinite(v) for v in (x, y, sx, sy)) or abs(x) <= 2 * sx:
        return out
    out["sr"] = y / x
    out["sr_se"] = abs(out["sr"]) * (sx / abs(x) + sy / max(abs(y), 1e-300)) if y != 0 else sy / abs(x)
    xs, ys = ab.get("lr_s", math.nan), bc.get("lr_s", math.nan)
    if math.isfinite(xs) and math.isfinite(ys):
        out["sr_s"] = (ys * x - y * xs) / x ** 2
    return out


#: physical states of a correspondence group (D5); only VALID groups give group relations
GROUP_STATES = ("VALID", "SUCCESSIVE", "RESOLVABLE", "ENERGY_EXCESS", "ENERGY_DEFICIT", "SIMULTANEOUS_PIECES")


def _spans_overlap(rows: np.ndarray, half: float) -> bool:
    """Every two of the components overlap in time (each span widened by the half window)."""
    return float(np.min(rows[:, CF["last_s"]]) + half) >= float(np.max(rows[:, CF["first_s"]]) - half)


def _group_state(kind: str, single: np.ndarray, members: np.ndarray, *, window_b: str | None, bin_b: float,
                 half_a: float, half_b: float) -> str:
    """Physical validation of one correspondence group (D5).

    ``many_one`` (one component of the shorter window B covering several of the longer window A): the
    members must be simultaneous (otherwise B saw successive components, not a merge: SUCCESSIVE); their
    frequency spread must lie within B's two-component resolution (the -6 dB width of its main lobe, plus
    twice the largest SE; otherwise B would have separated them: RESOLVABLE); and B's level -- the median
    of a beating sum, which for random relative phase is the power sum of the members seen through B's
    window response -- must lie between the power sum attenuated by the window at each member's offset and
    the plain power sum, within three combined standard errors (ENERGY_DEFICIT / ENERGY_EXCESS).
    ``one_many`` (one component of A seen as several of B): the pieces must follow each other in time;
    simultaneous pieces in one A lobe contradict A's finer frequency resolution (SIMULTANEOUS_PIECES)."""
    if kind == "one_many":
        order = members[np.argsort(members[:, CF["first_s"]])]
        for a, b in zip(order[:-1], order[1:]):
            # overlapping beyond the two half windows (the smearing of each span) = simultaneous
            if float(a[CF["last_s"]]) - float(b[CF["first_s"]]) > 2 * half_b:
                return "SIMULTANEOUS_PIECES"
        return "VALID"
    if not _spans_overlap(members, half_a):
        return "SUCCESSIVE"
    if window_b is not None and bin_b > 0:
        from .crossres import resolution_bins

        limit = resolution_bins(window_b) * bin_b + 2 * float(np.max(members[:, CF["frequency_se_hz"]]))
        if float(np.ptp(members[:, 0])) > limit:
            return "RESOLVABLE"
    power = 10 ** (members[:, CF["level_db"]] / 10)
    upper = 10 * math.log10(power.sum())
    lower = upper
    if window_b is not None and bin_b > 0:
        from .measurement import cosine_window_response

        size = 4096
        gain = np.abs(cosine_window_response(window_b, size, size * bin_b, members[:, 0] - single[0]))
        gain /= abs(cosine_window_response(window_b, size, size * bin_b, 0.0))
        lower = 10 * math.log10(max(float(np.sum(power * gain ** 2)), 1e-300))
    sigma = 3 * math.hypot(float(single[CF["level_se_db"]]), float(np.max(members[:, CF["level_se_db"]])))
    level = float(single[CF["level_db"]])
    if level > upper + sigma:
        return "ENERGY_EXCESS"
    if level < lower - sigma:
        return "ENERGY_DEFICIT"
    return "VALID"


def _match(ca: np.ndarray, cb: np.ndarray, lobe_a: float, lobe_b: float, half_a: float, half_b: float,
           *, dyn_a: list | None = None, dyn_b: list | None = None, window_b: str | None = None,
           bin_b: float = 0.0) -> tuple[dict, dict, dict]:
    """Physical correspondence of the components of two resolutions (A = the longer window). A candidate
    pair needs a frequency within the larger main lobe plus twice the combined standard error and
    overlapping time spans (each widened by its half window); it is *consistent* when, in addition, the
    levels and (where both are measured) the frequency slopes agree within three combined standard errors.
    One-to-one matches are the consistent candidates with no other candidate on either side; a component of
    B with several candidates in A is a many-to-one group (one coarse component covering several fine ones),
    a component of A with several in B a one-to-many group. Rank indices are never used.

    Returns (one-to-one matches a -> (b, reliability), groups, counts of the correspondence types)."""
    candidates, inconsistent = [], 0
    for i, row in enumerate(ca):
        for j, other in enumerate(cb):
            tolerance = max(lobe_a, lobe_b) + 2 * math.hypot(row[CF["frequency_se_hz"]], other[CF["frequency_se_hz"]])
            overlap = (min(row[CF["last_s"]] + half_a, other[CF["last_s"]] + half_b)
                       - max(row[CF["first_s"]] - half_a, other[CF["first_s"]] - half_b))
            if abs(row[0] - other[0]) <= tolerance and overlap > 0:
                z = [abs(row[0] - other[0]) / tolerance]
                se_l = math.hypot(row[CF["level_se_db"]], other[CF["level_se_db"]])
                gap_l = abs(row[CF["level_db"]] - other[CF["level_db"]])
                z_level = gap_l / (3 * se_l) if se_l > 0 else (0.0 if gap_l == 0 else math.inf)
                z.append(z_level)
                if dyn_a is not None and dyn_b is not None:
                    fa, sa = dyn_a[i].get("fs", math.nan), dyn_a[i].get("fs_se", math.nan)
                    fb, sb = dyn_b[j].get("fs", math.nan), dyn_b[j].get("fs_se", math.nan)
                    if all(math.isfinite(v) for v in (fa, sa, fb, sb)) and math.hypot(sa, sb) > 0:
                        z.append(abs(fa - fb) / (3 * math.hypot(sa, sb)))
                consistent = max(z) <= 1.0
                inconsistent += int(not consistent)
                candidates.append((i, j, consistent, max(z)))
    degree_a, degree_b = Counter(i for i, _, _, _ in candidates), Counter(j for _, j, _, _ in candidates)
    matches, groups = {}, {"many_one": {}, "one_many": {}}
    counts = {"matched": 0, "one_many": 0, "many_one": 0, "unmatched": 0, "inconsistent": inconsistent}
    for i, j, consistent, z in candidates:
        if degree_a[i] == 1 and degree_b[j] == 1 and consistent:
            matches[i] = (j, 1.0 - z)
            counts["matched"] += 1
    for j, d in degree_b.items():
        if d > 1:
            groups["many_one"][j] = sorted(i for i, jj, _, _ in candidates if jj == j)
    for i, d in degree_a.items():
        if d > 1:
            groups["one_many"][i] = sorted(j for ii, j, _, _ in candidates if ii == i)
    counts["one_many"] = len(groups["one_many"])
    counts["many_one"] = len(groups["many_one"])
    # physical validation of every group (D5): the state of each, and the count per state
    groups["state"] = {}
    for kind, single, other in (("many_one", cb, ca), ("one_many", ca, cb)):
        for key, members in groups[kind].items():
            state = _group_state(kind, single[key], other[members], window_b=window_b, bin_b=bin_b,
                                 half_a=half_a, half_b=half_b)
            groups["state"][(kind, key)] = state
            counts[f"group_{state.lower()}"] = counts.get(f"group_{state.lower()}", 0) + 1
    counts["unmatched"] = (len(ca) - len(degree_a)) + (len(cb) - len(degree_b))
    return matches, groups, counts


def _power_mean(rows: np.ndarray) -> tuple[float, float]:
    """Power-sum level (dB) and power-weighted mean frequency of several components."""
    power = 10 ** (rows[:, CF["level_db"]] / 10)
    return float(10 * math.log10(power.sum())), float(np.sum(power * rows[:, 0]) / power.sum())


def _doubtful(components: np.ndarray, clusters: np.ndarray, lobe: float) -> np.ndarray:
    """Clusters not explained by a component (within one lobe) or carrying flagged peaks."""
    doubtful = []
    for row in clusters:
        explained = len(components) and np.min(np.abs(components[:, 0] - row[0])) <= lobe
        if row[2] > 0 or not explained:
            doubtful.append(row[0])
    return np.asarray(doubtful)


def selections(components: np.ndarray, doubtful: np.ndarray, lobe: float) -> dict[str, list[tuple[int, bool]]]:
    """For every selector, the ordered list of (component row, certain?)."""
    out = {}
    count = len(components)
    out["crank"] = [(i, True) for i in range(count)]
    # a component not confirmed as one individual component (some valid points UNRESOLVED / AMBIGUOUS /
    # unchecked) at or below a component may be several: the rank above it is uncertain
    mixed = components[:, CF["confirmed_points"]] < components[:, CF["clean_points"]] if count else np.zeros(0, bool)
    out["rank"] = [(i, (not np.any(doubtful < components[i, 0] + lobe)) and components[i, CF["crossings"]] == 0
                    and not np.any(mixed & (components[:, 0] < components[i, 0] + lobe)))
                   for i in range(count)]
    by_level = sorted(range(count), key=lambda i: (-components[i, CF["level_db"]], i))
    levels = []
    for position, i in enumerate(by_level):
        certain = True
        for other in (position - 1, position + 1):
            if 0 <= other < count:
                j = by_level[other]
                limit = 2 * math.hypot(components[i, CF["level_se_db"]], components[j, CF["level_se_db"]])
                if abs(components[i, CF["level_db"]] - components[j, CF["level_db"]]) <= limit:
                    certain = False
        levels.append((i, certain))
    out["lrank"] = levels
    return out


_TABLE_DYNAMICS = (("frequency_slope_hz_per_s", "fs"), ("frequency_slope_se", "fs_se"),
                   ("frequency_curvature_hz_per_s2", "fc"), ("frequency_curvature_se", "fc_se"),
                   ("level_slope_db_per_s", "Ls"), ("level_slope_se", "Ls_se"),
                   ("level_curvature_db_per_s2", "Lc"), ("level_curvature_se", "Lc_se"))


def _trajectory_table(entry: dict) -> np.ndarray:
    """Stored trajectories as a 2-D table (revisions before D4 have no group-delay column)."""
    raw = np.asarray(entry.get("trajectories", np.zeros((0, len(TRAJECTORY_FIELDS)))))
    if raw.ndim == 2:
        return raw
    return raw.reshape(-1, len(TRAJECTORY_FIELDS))


def entry_dynamics(entry: dict) -> tuple[np.ndarray, list[np.ndarray], list[dict]]:
    """Component table with the GLS derivatives (overlap covariance) in place of the inflated ones, the
    trajectory of each component and its trajectory features (:func:`phonolab.trajectory.component_dynamics`).
    Recomputed from the stored points: no STFT is needed when only these features change."""
    components = np.array(np.asarray(entry["components"]).reshape(-1, len(COMPONENT_FIELDS)), dtype=float)
    parts = _split(_trajectory_table(entry), len(components))
    window_s = float(entry.get("window_s") or 0.0)
    hop_s = float(entry.get("hop_s") or 0.0)
    window = str(entry.get("window") or "blackman-harris")
    dynamics = [component_dynamics(part, lobe_hz=float(entry["lobe_hz"]), hop_s=hop_s, window_s=window_s, window=window)
                for part in parts]
    edges = ((float(entry["first_frame_s"]), float(entry["last_frame_s"]))
             if entry.get("first_frame_s") is not None and entry.get("last_frame_s") is not None else None)
    for i, d in enumerate(dynamics):
        for field, key in _TABLE_DYNAMICS:
            components[i, CF[field]] = d[key]
        d["ton_se"], d["toff_se"] = _edge_bounds(components[i], d, window_s, hop_s, edges)
    return components, parts, dynamics


def _edge_bounds(row: np.ndarray, dynamics: dict, window_s: float, hop_s: float, edges: tuple | None) -> tuple[float, float]:
    """Time bounds of the onset and offset of a component. An onset (offset) is located to within half a
    window only when it is *demonstrated*: the level rises after it (falls before it) beyond its uncertainty
    on independent windows, or it is censored by the interval edge. Otherwise the component may have been
    present but not clean (interference, a detection dropout) up to the edge, and the bound reaches the edge
    (D4 perturbation study: an interfered partial lost its last 85 ms in one of twelve noise realisations)."""
    half = window_s / 2
    first, last = float(row[CF["first_s"]]), float(row[CF["last_s"]])
    if edges is None:
        return half, half
    early = first <= edges[0] + hop_s / 2
    late = last >= edges[1] - hop_s / 2
    on = half if early or dynamics.get("Ldir1") == 1 else max(first - edges[0], 0.0) + half
    off = half if late or dynamics.get("LdirN") == -1 else max(edges[1] - last, 0.0) + half
    return on, off


def segment_features(events: dict) -> dict[str, tuple[int, float]]:
    """Named scalar features (state, value) of one segment-mode (see the module docstring). Only features
    with something to say are emitted; a feature not emitted is UNMEASURABLE (``ABSENT`` of a rank above
    the certain component count is implied, see :func:`implied_absent`)."""
    out: dict[str, tuple[int, float]] = {}
    mode = events["mode"]
    entries = events["resolutions"]
    refreshed = []
    for entry in entries:
        prefix = f"{mode}:res{entry['label']}"
        components, parts, dynamics = entry_dynamics(entry)
        refreshed.append((components, dynamics))
        clusters = np.asarray(entry["clusters"]).reshape(-1, len(CLUSTER_FIELDS))
        complete, lobe = bool(entry["complete"]), float(entry["lobe_hz"])
        frames = entry["frames"]
        window_s = float(entry.get("window_s") or 0.0)
        hop_s = float(entry.get("hop_s") or 0.0)
        window = str(entry.get("window") or "blackman-harris")
        edges = ((float(entry["first_frame_s"]), float(entry["last_frame_s"]))
                 if entry.get("first_frame_s") is not None and entry.get("last_frame_s") is not None else None)
        doubtful = _doubtful(components, clusters, lobe)
        chosen = selections(components, doubtful, lobe)
        values_of = []
        for i in range(len(components)):
            values = {suffix: float(components[i, CF[field]]) for field, (suffix, _) in COMPONENT_FEATURES.items()
                      if field in CF}
            values.update(dynamics[i])
            values_of.append(values)
        cache: dict = {}

        def relation(i, j):
            if (i, j) not in cache:
                cache[(i, j)] = pair_relations(parts[i], parts[j], components[i], components[j], hop_s=hop_s,
                                               window_s=window_s, lobe_hz=lobe, window=window, da=dynamics[i],
                                               db=dynamics[j], edges=edges)
            return cache[(i, j)]

        for selector, order in chosen.items():
            for k, (i, certain) in enumerate(order, 1):
                if not certain:
                    continue
                for suffix, value in values_of[i].items():
                    if np.isfinite(value):
                        out[f"{prefix}:{selector}{k}:{suffix}"] = (PRESENT, value)
            if selector in PAIR_SELECTORS:
                listed = list(enumerate(order, 1))
                if selector == "lrank" and LRANK_PAIRS is not None:
                    listed = listed[:LRANK_PAIRS]
                for (ka, (i, ok_a)), (kb, (j, ok_b)) in combinations(listed, 2):
                    if not (ok_a and ok_b):
                        continue
                    for suffix, value in relation(i, j).items():
                        if np.isfinite(value):
                            out[f"{prefix}:{selector}{ka}~{kb}:{suffix}"] = (PRESENT, value)
            if selector in ("rank", "crank"):
                # relations of three components: every triplet a < b < c of certain components in the order of
                # the selector (D5: not only consecutive ones), each from the pair relations on common frames
                certain = [(k, i) for k, (i, ok) in enumerate(order, 1) if ok]
                for (ka, i), (kb, j), (kc, m) in combinations(certain, 3):
                    for suffix, value in triplet_relations(relation(i, j), relation(j, m)).items():
                        if np.isfinite(value):
                            out[f"{prefix}:{selector}{ka}~{kb}~{kc}:{suffix}"] = (PRESENT, value)
        # the set of components as a whole (exploratory, like crank: a hidden component would change it)
        if len(components) >= 2 and components[0, 0] > 0:
            out[f"{prefix}:fspan"] = (PRESENT, float(math.log(components[-1, 0] / components[0, 0])))
        if len(components):
            out[f"{prefix}:Lmed"] = (PRESENT, float(np.median(components[:, CF["level_db"]])))
        co = [relation(i, i + 1)["Lco"] for i in range(len(components) - 1)]
        co = [c for c in co if math.isfinite(c)]
        if co:
            out[f"{prefix}:gcm"] = (PRESENT, float(np.mean(co)))
            out[f"{prefix}:gcm_n_count"] = (PRESENT, float(len(co)))
        band_se = np.asarray(entry.get("band_se", np.full(len(entry["bands"]), np.nan)), dtype=float)
        for j, (value, state) in enumerate(zip(entry["bands"], entry["band_states"])):
            out[f"{prefix}:band{j}_db"] = (int(state), float(value))
            if int(state) == PRESENT and j < len(band_se) and np.isfinite(band_se[j]):
                out[f"{prefix}:band{j}_db_se"] = (PRESENT, float(band_se[j]))
        out[f"{prefix}:components"] = ((PRESENT, float(len(components))) if frames and complete
                                       else (UNMEASURABLE, math.nan))
        certain_count = frames and complete and not len(doubtful)
        out[f"{prefix}:certain_count"] = (PRESENT, float(len(components))) if certain_count else (UNMEASURABLE, math.nan)
        out[f"{prefix}:energy_db"] = (PRESENT, float(entry["energy_db"])) if np.isfinite(entry["energy_db"]) else (UNMEASURABLE, math.nan)
        regions = np.asarray(entry["regions"])
        regions = regions.reshape(-1, regions.shape[-1] if regions.ndim == 2 else 3)
        if len(regions):
            strongest = regions[np.argmax(regions[:, 2])]
            out[f"{prefix}:region_centroid_hz"] = (PRESENT, float(strongest[0]))
            out[f"{prefix}:region_bandwidth_hz"] = (PRESENT, float(strongest[1]))
            if len(strongest) > 3 and np.isfinite(strongest[3]):
                out[f"{prefix}:region_centroid_hz_se"] = (PRESENT, float(strongest[3]))
        hits = np.asarray(entry["transients"])
        if len(hits):
            out[f"{prefix}:first_transient_s"] = (PRESENT, float(hits.min()))
    # physical cross-resolution correspondence (every pair of resolutions with components)
    for a, b in combinations(range(len(entries)), 2):
        if float(entries[a].get("window_s") or 0) < float(entries[b].get("window_s") or 0):
            a, b = b, a                                  # A = the longer window (finer frequency)
        ea, eb = entries[a], entries[b]
        (ca, dyn_a), (cb, dyn_b) = refreshed[a], refreshed[b]
        if not len(ca) or not len(cb) or not ea.get("window_s"):
            continue
        prefix = f"{mode}:x{ea['label']}~{eb['label']}"
        matches, groups, counts = _match(ca, cb, float(ea["lobe_hz"]), float(eb["lobe_hz"]), float(ea["window_s"]) / 2,
                                         float(eb["window_s"]) / 2, dyn_a=dyn_a, dyn_b=dyn_b, window_b=eb.get("window"),
                                         bin_b=1.0 / float(eb["window_s"]))
        for key, value in counts.items():
            out[f"{prefix}:{key}_count"] = (PRESENT, float(value))
        for i, (j, reliability) in matches.items():
            fa, fb = ca[i, 0], cb[j, 0]
            positive = fa > 0 and fb > 0
            values = {"lf": math.log(fb / fa) if positive else math.nan,
                      "lf_se": math.hypot(ca[i, CF["frequency_se_hz"]] / fa, cb[j, CF["frequency_se_hz"]] / fb) if positive else math.nan,
                      "dL": cb[j, CF["level_db"]] - ca[i, CF["level_db"]],
                      "dL_se": math.hypot(ca[i, CF["level_se_db"]], cb[j, CF["level_se_db"]]),
                      "dfs": cb[j, CF["frequency_slope_hz_per_s"]] - ca[i, CF["frequency_slope_hz_per_s"]],
                      "dfs_se": math.hypot(ca[i, CF["frequency_slope_se"]], cb[j, CF["frequency_slope_se"]]),
                      "match_reliab": reliability}
            for suffix, value in values.items():
                if np.isfinite(value):
                    out[f"{prefix}:crank{i + 1}:{suffix}"] = (PRESENT, float(value))
        # one coarse component (B) covering several fine ones (A): energy conservation and frequency centre
        # (D5: only physically validated groups; the state of every group is a feature of its own)
        for j, members in groups["many_one"].items():
            valid = groups["state"][("many_one", j)] == "VALID"
            out[f"{prefix}:brank{j + 1}:gvalid"] = (PRESENT, float(valid))
            out[f"{prefix}:brank{j + 1}:gn_count"] = (PRESENT, float(len(members)))
            if not valid:
                continue
            level, centre = _power_mean(ca[members])
            if centre > 0 and cb[j, 0] > 0:
                out[f"{prefix}:brank{j + 1}:glf"] = (PRESENT, float(math.log(cb[j, 0] / centre)))
            out[f"{prefix}:brank{j + 1}:gdL"] = (PRESENT, float(cb[j, CF["level_db"]] - level))
        # one fine component (A) seen as several pieces at the shorter window (B)
        for i, members in groups["one_many"].items():
            valid = groups["state"][("one_many", i)] == "VALID"
            out[f"{prefix}:crank{i + 1}:svalid"] = (PRESENT, float(valid))
            out[f"{prefix}:crank{i + 1}:sn_count"] = (PRESENT, float(len(members)))
            if not valid:
                continue
            _, centre = _power_mean(cb[members])
            if centre > 0 and ca[i, 0] > 0:
                out[f"{prefix}:crank{i + 1}:slf"] = (PRESENT, float(math.log(centre / ca[i, 0])))
    return out


def implied_absent(name: str, certain_counts: dict[str, float]) -> bool:
    """A ``rank`` / ``crank`` component feature of rank k is ABSENT (not merely unmeasured) when the
    interval's evidence is complete and certain (``certain_count`` PRESENT) and holds fewer than k components."""
    info = parse_feature(name)
    if info["kind"] != "component" or info["selector"] not in ("rank", "crank"):
        return False
    count = certain_counts.get(f"{info['mode']}:{info['resolution']}")
    return count is not None and math.isfinite(count) and count < info["rank"]


#: units of the stage C aggregated descriptors, by the suffix of their name (longest suffix first)
AGGREGATED_UNITS = (("_db_per_s_khz", "dB/(s kHz)"), ("_db_per_khz2", "dB/kHz^2"), ("_db_per_khz", "dB/kHz"),
                    ("_db_per_octave", "dB/oct"), ("_db_per_s2", "dB/s^2"), ("_db_per_s", "dB/s"),
                    ("_hz_per_ms", "Hz/ms"), ("_hz_per_s", "Hz/s"), ("_per_ms", "1/ms"), ("_rel_db", "dB"),
                    ("_db", "dB"), ("_hz", "Hz"), ("_ms", "ms"), ("_change_db", "dB"), ("_log", "1"))
#: dimensionless (fractions, ratios, shape statistics) or counts among the aggregated descriptors
AGGREGATED_COUNTS = ("tracks", "transients", "long_tracks", "track_interruptions", "clean_track_points",
                     "max_consecutive_clean_points")


def aggregated_unit(prop: str) -> str:
    for suffix, unit in AGGREGATED_UNITS:
        if prop.endswith(suffix):
            return unit
    if prop in AGGREGATED_COUNTS:
        return "count"
    return "1"


def feature_units(name: str) -> str:
    """Physical unit of a feature (for the typed relation grammar)."""
    info = parse_feature(name)
    prop = info["property"]
    if info["kind"] == "aggregated":
        return aggregated_unit(prop)
    shape = shape_unit(prop) if prop else None
    if shape is not None and info["kind"] in ("pair", "component"):
        return shape
    if info["kind"] == "pair":
        return PAIR_FEATURES.get(prop, "?")
    if info["kind"] == "triplet":
        return TRIPLET_FEATURES.get(prop, "?")
    if info["kind"] == "cross":
        return CROSS_FEATURES.get(prop, "count" if prop.endswith("_count") else "?")
    if info["kind"] == "component":
        for suffix, unit in COMPONENT_FEATURES.values():
            if suffix == prop:
                return unit
        return CROSS_FEATURES.get(prop, "count" if prop.endswith("_count") else "?")
    if info["kind"] == "band":
        return "dB"
    return {"energy_db": "dB", "region_centroid_hz": "Hz", "region_centroid_hz_se": "Hz", "region_bandwidth_hz": "Hz",
            "first_transient_s": "s", "components": "count", "certain_count": "count", **GROUP_FEATURES}.get(prop, "?")


# ----------------------------------------------------------------------------------------- cache

def events_key(config: MeasureConfig, identity: Mapping, mode: str, start: int, stop: int) -> str:
    text = json.dumps({"config": config.to_dict(), "config_key": config.key(), "measurement": MEASUREMENT_REVISION,
                       "events": EVENTS_REVISION,
                       "uncertainty": [KAPPA_F, KAPPA_L],
                       "source": {key: identity[key] for key in ("pcm_sha256", "sample_rate", "length", "channels",
                                                                 "channel_used")},
                       "mode": mode, "interval": [int(start), int(stop)]}, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def _pack(events: dict) -> bytes:
    arrays, meta = {}, {"mode": events["mode"], "duration_s": events["duration_s"], "resolutions": []}
    for i, entry in enumerate(events["resolutions"]):
        scalars = {}
        for key, value in entry.items():
            if isinstance(value, np.ndarray):
                arrays[f"{i}:{key}"] = value
            else:
                scalars[key] = value
        meta["resolutions"].append(scalars)
    buffer = io.BytesIO()
    np.savez_compressed(buffer, meta=np.asarray(json.dumps(meta)), **arrays)
    return buffer.getvalue()


def _unpack(blob: bytes) -> dict:
    with np.load(io.BytesIO(blob), allow_pickle=False) as data:
        meta = json.loads(str(data["meta"]))
        for i, entry in enumerate(meta["resolutions"]):
            for key in data.files:
                if key.startswith(f"{i}:"):
                    entry[key.split(":", 1)[1]] = data[key]
    return meta


class EventCache:
    """SQLite store of :func:`segment_events` keyed by acoustic identity (:func:`events_key`)."""

    def __init__(self, path: str | Path):
        path = Path(path)
        if path.suffix != ".sqlite":
            path.mkdir(parents=True, exist_ok=True)
            path = path / "events.sqlite"
        self.path = path
        self.connection = sqlite3.connect(path)
        self.connection.execute("CREATE TABLE IF NOT EXISTS events (key TEXT PRIMARY KEY, mode TEXT, blob BLOB)")

    def get(self, key: str) -> dict | None:
        row = self.connection.execute("SELECT blob FROM events WHERE key = ?", (key,)).fetchone()
        return None if row is None else _unpack(row[0])

    def put(self, key: str, events: dict) -> None:
        with self.connection:
            self.connection.execute("INSERT OR REPLACE INTO events VALUES (?, ?, ?)", (key, events["mode"], _pack(events)))

    def count(self) -> int:
        return int(self.connection.execute("SELECT COUNT(*) FROM events").fetchone()[0])

    def close(self) -> None:
        self.connection.close()


__all__ = ["EVENTS_REVISION", "FEATURES_REVISION", "MIN_COMPONENT_POINTS", "KAPPA_F", "KAPPA_L", "BAND_EDGES", "COMPONENT_FIELDS",
           "TRAJECTORY_FIELDS", "CLUSTER_FIELDS", "COMPONENT_FEATURES", "PAIR_FEATURES", "CROSS_FEATURES", "SELECTORS",
           "TRIPLET_FEATURES", "GROUP_FEATURES", "ORDERS", "entry_dynamics", "triplet_relations", "aggregated_unit",
           "segment_events", "measure_events", "segment_features", "parse_feature", "pair_relations", "selections",
           "implied_absent", "feature_units", "events_key", "EventCache"]
