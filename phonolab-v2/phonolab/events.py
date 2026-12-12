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
  the other components, and the dominance of the component in its band (``Lb``, :func:`band_dominance`:
  the component's power over its own band's energy, both averaged over the same frames with equal weights);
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
* **group relations** ``{selector}{a}~{b}~{c}~...`` (revision D8) of groups of any size k >= 3, computed
  on the frames common to *all* members (never assembled from pair relations measured at different
  instants): spacing ratios, level tilt and total level as whole relation trajectories (segments,
  derivatives, located events), co-modulation and phase coupling, quadratic phase coupling of a triad,
  divergence of the members' slopes / curvatures, lags and the order / span of their events. Groups are
  generated progressively (a group only from measurable sub-groups) within budgets whose remainder is
  counted; :func:`relation_trajectories` returns the relation trajectories themselves;
* **cross-resolution correspondence** ``x{A}~{B}``: components of two resolutions are matched by
  *physics* -- frequency within the larger main lobe plus twice the combined standard error, and
  overlapping time spans -- never by rank index. D8: every one-to-one, one-to-many and many-to-one
  hypothesis is verified on the trajectories (the long window's values predicted from the short one's,
  the coherent sum of merged components with their phases, energy bounds that hold for coherent
  components); every maximal compatible set of hypotheses is an interpretation, a correspondence is
  certain only when every interpretation contains it, and the alternative identities of an ambiguous
  component are kept. Certain one-to-one matches give ``log(f_B/f_A)``, ``L_B - L_A`` and the slope
  difference (named by the ``crank`` index at the longer window, labelled as such);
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
import re
import sqlite3
from itertools import combinations
from pathlib import Path
from typing import Mapping

import numpy as np

from .measurement import LOBE_HALF_WIDTH, MEASUREMENT_REVISION, MeasureConfig
from .reslabels import resolution_label
from .tracking import confirmed_mask, local_valid
from .surfaces import (MODES, PRESENT, UNMEASURABLE, band_floor_energy, energy_spectrum, floor_energy, frame_centres,
                       select_frames, unresolved_coverage)
from .trajectory import (DYNAMIC_FEATURES, PAIR_DYNAMIC_FEATURES, TRAJECTORY_REVISION, _design, piece_ids, shape_unit,
                         bartlett, chi2_limit, component_dynamics, derivatives, pair_dynamics, pair_noise_correlation,
                         pair_series, relation_trajectory, stride_points)

#: D9-L19 (INT-06): a band is PRESENT (and ``Lb`` measurable) only above the largest energy the admitted errors
#: can put into it (:func:`phonolab.surfaces.band_floor_energy`), not above a uniform share of the frame floor;
#: measurement revision C9 (AC-01, AC-03); events of an earlier revision are never reused (other keys)
#: D9-L18 (TS-07): the band dominance ``Lb`` of every component is measured on the component's own frames
#: (:func:`band_dominance`); events of an earlier revision are never reused under this one (other keys)
#: D9 (PAS 9): events of measurement revision C8 (format bound kept under noise) -- new keys, a new producer record
#: D9-L20 (AC-05): an interval with frames but no frame above the measurement floor has no energy value (NaN,
#: UNMEASURABLE, ``energy_reason`` DIGITAL_SILENCE / BELOW_FLOOR; NO_FRAMES without a window) instead of the
#: -3000 dB of ``max(0, 1e-300)``; (AC-15) the multiresolution prediction keeps the sign of the window weights
#: (:func:`_window_shape`) -- events and features of an earlier revision are never reused (other keys)
#: D9-L22: the slope ratio ``rsr`` only on the common frames of the pair (AC-06); the exported time of a GLS
#: derivative is the centre of its fit (AC-27); events of measurement revision C11 (AC-22)
EVENTS_REVISION = "D9-L22"
#: AC-05 (L20): why ``energy_db`` of an interval and resolution is not measured (an empty string when it is):
#: the interval has no frame of this window (NO_FRAMES), every coefficient of every frame is exactly zero -- the
#: windowed samples are zero (DIGITAL_SILENCE) --, or no frame exceeds the measurement floor (BELOW_FLOOR)
ENERGY_REASONS = ("NO_FRAMES", "DIGITAL_SILENCE", "BELOW_FLOOR")
#: revision of the features derived from the stored events (:func:`segment_features`): part of the identity of
#: an event set (analysis checkpoint), not of the measurement cache (no STFT is recomputed when it changes)
#: (S9: censoring flags ``ton_lim`` / ``toff_lim`` for the event chains, complete-level group order with a
#: persistent registry; S10: effective window required, ``fspan_se`` / ``Lmed_se``; S11: per-subinterval tables
#: of effective values for the periodicity, :func:`phonolab.harmonics.subinterval_table`; S12 (D11, PAS 9): the
#: per-subinterval values come only from the common support of the spanned components -- new ``common`` field;
#: the stored measurements are unchanged; S13 (L24): the divergence of a group's derivatives is tested under
#: the covariance bound lambda_max of the members' correlation bounds (AC-29), the per-subinterval counts use
#: windows without a common sample, ceil(window / hop) (ST-11))
FEATURES_REVISION = f"{EVENTS_REVISION}+{TRAJECTORY_REVISION}+S13"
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
#: relations of a group of k >= 3 components on the frames common to *all* of them (D8, :func:`group_relations`;
#: D5's triplet ratio from two pair relations on different frames is gone). Indexed names: ``sr<m>``
#: (m = 1 ... k-2) and ``Llag<m>`` / ``flag<m>`` (m = 2 ... k), units by their base (:func:`_group_base`); the
#: relation trajectories ``sr<m>_``, ``Ltilt_``, ``gL_`` also carry indexed segments / shape events
#: (:data:`phonolab.trajectory.SHAPE_INDEXED`)
GROUP_EVENTS = ("on", "off", "max", "fmax", "fmin", "Lmin")
COMPONENT_GROUP_FEATURES = {"npts_count": "count", "gfco": "1", "gLco": "1", "gphx": "1", "gfco_n_count": "count",
                            "gLco_n_count": "count", "gphx_n_count": "count", "qpc_c": "1", "qpc_s": "1",
                            "qpc_R": "1", "Llag": "s", "flag": "s"}
for _q, (_value, _rate, _curvature) in {"sr": ("1", "1/s", "1/s^2"), "Ltilt": ("dB/oct", "dB/(oct s)", "dB/(oct s^2)"),
                                        "gL": ("dB", "dB/s", "dB/s^2")}.items():
    COMPONENT_GROUP_FEATURES.update({
        _q: _value, f"{_q}_se": _value, f"{_q}_s": _rate, f"{_q}_s_se": _rate, f"{_q}_c": _curvature,
        f"{_q}_c_se": _curvature, f"{_q}_stab": "order", f"{_q}_s_lim": "order", f"{_q}_s_ub": _rate,
        f"{_q}_nseg": "count", f"{_q}_nmax": "count", f"{_q}_nmin": "count", f"{_q}_ninf": "count",
        **{f"{_q}_{key}": "s" for key in ("tmax", "tmin", "stable", "undec", "up", "down")}})
for _q, _unit in (("lfs", "1/s"), ("lfc", "1/s^2"), ("Ls", "dB/s"), ("Lc", "dB/s^2")):
    COMPONENT_GROUP_FEATURES.update({f"{_q}_chi": "1", f"{_q}_div": "order", f"{_q}_ub": _unit,
                                     f"{_q}_df_count": "count"})
for _event in GROUP_EVENTS:
    COMPONENT_GROUP_FEATURES.update({f"{_event}_span": "s", f"{_event}_span_se": "s", f"{_event}_sync": "order",
                                     f"{_event}_first": "order", f"{_event}_last": "order"})
#: D8 cost control of the groups (budgets, never a structural limit: what is left is counted): groups examined
#: per resolution and selector, and frame intersections computed while generating them
GROUP_BUDGET = 256
GROUP_GENERATION_BUDGET = 20000
#: relations of the whole set of components of one segment and resolution (static medians; ``gcm`` is the mean
#: of the adjacent *pair* co-modulations, each on its own common frames -- an aggregate of pair relations, not
#: a simultaneous relation of the set; the simultaneous ones are the group relations ``gLco`` / ``gfco``)
GROUP_FEATURES = {"fspan": "1", "fspan_se": "1", "Lmed": "dB", "Lmed_se": "dB", "gcm": "1", "gcm_n_count": "count"}
#: cross-resolution suffix -> unit (one-to-one matches by crank at the longer window; groups by the
#: component at the shorter window, ``brank``)
CROSS_FEATURES = {"lf": "1", "lf_se": "1", "dL": "dB", "dL_se": "dB", "dfs": "Hz/s", "dfs_se": "Hz/s",
                  "match_reliab": "1", "glf": "1", "gdL": "dB", "gn_count": "count", "slf": "1", "sn_count": "count",
                  "gvalid": "order", "svalid": "order",
                  # D8: trajectory / coherent verification (reduced chi-square, degrees of freedom) of a certain
                  # correspondence, and the alternative identities of an ambiguous component (``alt<r>_*``)
                  "tchi": "1", "tdf_count": "count", "gchi": "1", "gdf_count": "count", "schi": "1",
                  "sdf_count": "count", "nalt_count": "count", "alt_n_count": "count", "alt_lf": "1",
                  "alt_lf_se": "1", "alt_dL": "dB", "alt_dL_se": "dB"}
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


def _band_masks(resolution) -> dict[int, np.ndarray]:
    """Bins of every third-octave band that the resolution can separate (at least two main lobes wide and
    below Nyquist), by band index; the bands left out are UNMEASURABLE at this resolution."""
    lobe = LOBE_HALF_WIDTH[resolution.spec.window] * resolution.bin_hz
    masks = {}
    for j, (low, high) in enumerate(zip(BAND_EDGES[:-1], BAND_EDGES[1:])):
        if high - low < 2 * lobe or high > resolution.sample_rate / 2:
            continue                                   # narrower than the main lobe: not separable
        masks[j] = (resolution.frequencies >= low) & (resolution.frequencies < high)
    return masks


def band_frame_energies(resolution, frames: np.ndarray) -> dict:
    """Per frame of ``frames`` and per separable band: the band's energy (mean-square units, the units of a
    sinusoid's ``A^2/2``, :func:`phonolab.surfaces.energy_spectrum`) and the largest energy the errors admitted
    for the frame can put into the band (INT-06, L19: :func:`phonolab.surfaces.band_floor_energy`, the same
    bound as :func:`_bands`). Columns of bands that cannot be separated at this resolution are NaN."""
    frames = np.asarray(frames)
    per_frame = energy_spectrum(resolution, frames)
    energy = np.full((len(frames), len(BAND_EDGES) - 1), np.nan)
    floor = np.full_like(energy, np.nan)
    for j, band in _band_masks(resolution).items():
        energy[:, j] = per_frame[:, band].sum(axis=1)
        floor[:, j] = band_floor_energy(resolution, frames, band)
    return {"frames": frames, "energy": energy, "floor": floor}


def band_dominance(points: np.ndarray, amplitudes: np.ndarray, band: int, bands: dict,
                   alive: np.ndarray) -> tuple[float, int]:
    """TS-07 (L18): band dominance ``Lb`` of a component, in dB, and the number of frames it uses.

    ``Lb = 10 log10( sum_{t in S} A_t^2 / 2  /  sum_{t in S} E_band(t) )`` where ``S`` is the common support:
    the frames in which the component has a valid local point (``points``, one per frame, with peak amplitude
    ``A_t``) and the interval is eligible (``alive``: energy above the artifact floor); ``E_band(t)`` is the
    energy of the component's own band (the third octave of its median frequency) in frame ``t``. Both powers
    are averaged over the same frames with the same (equal) weights, so the value is the share of the band's
    energy, on the component's own frames, that the component's power explains: about 0 dB for a component
    alone in its band whatever fraction of the interval it occupies, ``10 log10(P_k / sum P)`` for resolved
    components of known powers sharing the band. It is not limited to 0 dB: energy of the component leaking
    out of the band or an amplitude estimate above the band energy give a positive value, which is kept.

    NaN (UNMEASURABLE) when the band cannot be separated at this resolution, when fewer than
    :data:`MIN_COMPONENT_POINTS` frames are common to the component and the eligible frames, or when the band's
    energy on that support does not exceed the largest energy the admitted errors can put into the band
    (INT-06, L19)."""
    if band < 0 or not np.isfinite(bands["energy"][:, band]).any():
        return math.nan, 0
    frames = bands["frames"]
    position = np.searchsorted(frames, points)
    position = np.minimum(position, len(frames) - 1)
    common = (frames[position] == points) & np.asarray(alive, dtype=bool)[position]
    count = int(common.sum())
    if count < MIN_COMPONENT_POINTS:
        return math.nan, count
    band_energy = float(np.mean(bands["energy"][position[common], band]))
    band_floor = float(np.mean(bands["floor"][position[common], band]))
    if not band_energy > band_floor:
        return math.nan, count
    power = float(np.mean(np.asarray(amplitudes, dtype=float)[common] ** 2 / 2))
    return 10 * math.log10(max(power, 1e-300) / band_energy), count


# ----------------------------------------------------------------------------------------- components

def _components(tracks, frames, checked, start_s, frame_times, *, lobe_hz: float, step: int, window_s: float,
                duration_s: float, bands: dict, alive: np.ndarray) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Component table (sorted by median frequency), trajectories, the count of points that are not valid
    local measurements (``unclean``) and the count of valid local points of the components that the longer
    resolutions do not confirm as one individual component (``unconfirmed``: UNRESOLVED / AMBIGUOUS, or
    not checked). ``bands`` / ``alive``: :func:`band_frame_energies` of ``frames`` and their eligibility, for
    the band dominance (:func:`band_dominance`)."""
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
        # TS-07 (L18): the component's power and its band's energy on the same frames, with the same weights
        dominance, _ = band_dominance(fr, amp, band, bands, alive)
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
    # INT-06 (L19): the band is PRESENT only above the largest mean energy the errors admitted for the alive
    # frames can put into it (phonolab.surfaces.band_floor_energy), not above a uniform per-bin share
    living = np.asarray(frames)[alive]
    for j, band in _band_masks(resolution).items():
        e = float(energy[band].sum())
        if e > float(np.mean(band_floor_energy(resolution, living, band))) and total > 0:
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
                 flagged_fraction=math.nan, transients=np.zeros(0), regions=np.zeros((0, 4)), energy_db=math.nan,
                 energy_reason="NO_FRAMES")
    return entry


def interval_energy(energy: np.ndarray, alive: np.ndarray) -> tuple[float, str]:
    """AC-05 (L20): ``(energy_db, reason)`` of an interval from the frame energies and the frames above the
    measurement floor. The energy is the mean of the eligible frames only (a frame under the floor has no measured
    energy: its value is within the errors the format and the arithmetic admit); with no eligible frame there is
    no value -- NaN with its reason (DIGITAL_SILENCE when every frame energy is exactly zero, else BELOW_FLOOR),
    never a finite stand-in that a relation or a profile would take as a measurement."""
    energy = np.asarray(energy, dtype=float)
    alive = np.asarray(alive, dtype=bool)
    if alive.any():
        return float(10 * math.log10(float(energy[alive].mean()))), ""
    return math.nan, ("DIGITAL_SILENCE" if not np.any(energy != 0) else "BELOW_FLOOR")


def segment_events(analysis, description, start_s: float, end_s: float, mode: str, peaks=None) -> dict:
    """Events of the interval ``[start_s, end_s)`` (analysis timeline) in ``mode``; see the module docstring."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    peaks = peaks if peaks is not None else [resolution.peaks() for resolution in analysis.resolutions]
    out = {"mode": mode, "duration_s": end_s - start_s, "resolutions": []}
    # DSR-22 (L13): the label of every window (``res8.5`` for 136 samples at 16 kHz); two windows of one analysis
    # never share a label (it would merge their features)
    labels = [resolution_label(resolution.spec.size, resolution.sample_rate) for resolution in analysis.resolutions]
    if len(set(labels)) != len(labels):
        raise ValueError(f"two resolutions of one analysis have the same label: {labels}")
    for index, resolution in enumerate(analysis.resolutions):
        frames = select_frames(resolution, start_s, end_s, mode)
        label = labels[index]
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
        bands, band_states, _, band_se = _bands(resolution, frames, alive)
        step = max(1, int(round(resolution.spec.size / resolution.spec.hop)))
        components, trajectories, unclean, unconfirmed = _components(
            result["tracks"], frames, checked, start_s, frame_times, lobe_hz=entry["lobe_hz"], step=step,
            window_s=entry["window_s"], duration_s=end_s - start_s, bands=band_frame_energies(resolution, frames),
            alive=alive)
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
                     transients=np.asarray(hits, dtype=float), regions=np.asarray(regions, dtype=float).reshape(-1, 4))
        entry["energy_db"], entry["energy_reason"] = interval_energy(energy, alive)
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
    selector, rank / rank pair / rank group of any size k >= 3, property); ``aggregated:`` names are the stage C
    descriptors of :class:`phonolab.context.ContextTable` (kind ``aggregated``)."""
    if name.startswith("aggregated:"):
        info = parse_feature(name[len("aggregated:"):])
        info.update(name=name, kind="aggregated", mode="aggregated:" + info["mode"])
        return info
    parts = name.split(":")
    out = {"name": name, "mode": parts[0], "resolution": parts[1] if len(parts) > 1 else "", "selector": None,
           "rank": None, "pair": None, "group": None, "property": parts[-1], "kind": "segment"}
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
        if rest.count("~") >= 2:
            out.update(group=tuple(int(x) for x in rest.split("~")), kind="group")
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
    # AC-06 (L22): the ratio of the frequency slopes (``rsr``) is a relation between derivatives on the *common*
    # frames only (:func:`phonolab.trajectory.common_slope_ratio`, via :func:`pair_dynamics` below); the slopes of
    # the whole components were estimated on different intervals and are never divided here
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
            out["fco"] = bartlett(fa, fb, times, hop_s=hop_s)[0]
        la, lb = _detrended(times, a[:, 4]), _detrended(times, b[:, 4])
        if np.var(la) > np.mean(sla ** 2) and np.var(lb) > np.mean(slb ** 2):
            out["Lco"] = bartlett(la, lb, times, hop_s=hop_s)[0]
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
            out["phx"] = bartlett(ra, rb, times[posa], hop_s=hop_s)[0]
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


def _common_all(parts: list[np.ndarray]) -> list[np.ndarray]:
    """Positions, in each trajectory, of the frames measured in *every* one of them (the real temporal
    intersection of all the members; trajectories are sorted by frame)."""
    frames = parts[0][:, 1]
    for part in parts[1:]:
        frames = np.intersect1d(frames, part[:, 1], assume_unique=True)
    return [np.searchsorted(part[:, 1], frames) for part in parts]


def _worst_sd(coefficients: np.ndarray, sd: np.ndarray, rho: np.ndarray) -> np.ndarray:
    """Per-point SD of ``sum_i c_i x_i`` when the errors of the members are correlated through the window
    spectrum with |correlation| <= ``rho`` of unknown sign: the worst case ``a' rho a`` with ``a = |c| sd``."""
    a = np.abs(coefficients) * sd
    return np.sqrt(np.einsum("in,ij,jn->n", a, rho, a))


def group_series(parts: list[np.ndarray], *, lobe_hz: float, window_s: float,
                 window: str = "blackman-harris") -> tuple[dict, dict | None]:
    """Relation trajectories of a group of k >= 3 components (members in increasing frequency) on the frames
    common to *all* of them (D8; a relation of three components is a property of the instants where the three
    are measured together, never a combination of pair relations computed on different frames):

    * ``sr<m>_`` (m = 1 ... k-2): spacing ratio of consecutive log-frequency gaps,
      ``log(f_{m+2}/f_{m+1}) / log(f_{m+1}/f_m)``, at the points where the denominator differs from zero
      beyond twice its SD (elsewhere not measured);
    * ``Ltilt_``: weighted least-squares slope of the members' levels over log2 frequency (dB per octave),
      with the level and frequency errors propagated;
    * ``gL_``: the power sum of the members' levels (dB).

    Every SD takes the worst-case correlation of the members' errors through the window spectrum at their
    separation. Returns (name -> (values, SD, noise kind), the common points: frames, times, f, L, phase,
    per-point SDs and the correlation bounds), or ({}, None) without common frames."""
    k = len(parts)
    idx = _common_all(parts)
    if not len(idx[0]):
        return {}, None
    pts = [part[i] for part, i in zip(parts, idx)]
    frames, times = pts[0][:, 1], pts[0][:, 2]
    f = np.vstack([p[:, 3] for p in pts])
    level = np.vstack([p[:, 4] for p in pts])
    phase = np.vstack([p[:, 5] for p in pts])
    sds = [_sd_points(p[:, 6], lobe_hz) for p in pts]
    sdf, sdl = np.vstack([s[0] for s in sds]), np.vstack([s[1] for s in sds])
    median = np.median(f, axis=1)
    rho_f, rho_l = np.eye(k), np.eye(k)
    for m, n in combinations(range(k), 2):
        separation = abs(float(median[n] - median[m]))
        rho_f[m, n] = rho_f[n, m] = pair_noise_correlation(separation, window_s, window, kind="frequency")
        rho_l[m, n] = rho_l[n, m] = pair_noise_correlation(separation, window_s, window, kind="level")
    common = {"frames": frames, "times": times, "f": f, "L": level, "phase": phase, "sdf": sdf, "sdl": sdl,
              "rho_f": rho_f, "rho_L": rho_l}
    series: dict = {}
    n = len(frames)
    if np.any(f <= 0):
        return series, common
    u, su = np.log(f), sdf / f
    for m in range(k - 2):
        trio = [m, m + 1, m + 2]
        g1, g2 = u[m + 1] - u[m], u[m + 2] - u[m + 1]
        sd_g1 = _worst_sd(np.vstack([-np.ones(n), np.ones(n)]), su[[m, m + 1]], rho_f[np.ix_(trio[:2], trio[:2])])
        ok = np.abs(g1) > 2 * sd_g1
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = np.where(ok, g2 / g1, np.nan)
            sd = _worst_sd(np.vstack([ratio, -(1 + ratio), np.ones(n)]) / g1, su[trio], rho_f[np.ix_(trio, trio)])
        series[f"sr{m + 1}_"] = (ratio, np.where(ok, sd, np.nan), "frequency")
    x = np.log2(f)
    w = 1 / sdl ** 2
    xb = np.sum(w * x, axis=0) / np.sum(w, axis=0)
    yb = np.sum(w * level, axis=0) / np.sum(w, axis=0)
    sxx = np.sum(w * (x - xb) ** 2, axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        tilt = np.sum(w * (x - xb) * (level - yb), axis=0) / sxx
        c_level = w * (x - xb) / sxx
        # d tilt / d x_i (the derivatives through the weighted means cancel)
        c_freq = w * ((level - yb) - 2 * tilt * (x - xb)) / sxx
        # D9: level and frequency errors of one component come from the same STFT coefficients -- their
        # correlation is not known, so the two parts add linearly (never in quadrature)
        sdx = sdf / (f * math.log(2))
        sd_tilt = _worst_sd(c_level, sdl, rho_l) + _worst_sd(c_freq, sdx, rho_f)
    # the denominator sxx must be distinguishable from zero: the octave span of the members beyond twice the
    # combined SD of its two ends; finite positive weights
    span_x = x.max(axis=0) - x.min(axis=0)
    span_sd = sdx[np.argmax(x, axis=0), np.arange(n)] + sdx[np.argmin(x, axis=0), np.arange(n)]
    good = ((sxx > 0) & (span_x > 2 * span_sd) & np.all(np.isfinite(w), axis=0) & np.all(sdl > 0, axis=0))
    series["Ltilt_"] = (np.where(good, tilt, np.nan), np.where(good, sd_tilt, np.nan), "level")
    power = 10 ** (level / 10)
    total = power.sum(axis=0)
    series["gL_"] = (10 * np.log10(total), _worst_sd(power / total, sdl, rho_l), "level")
    return series, common


def group_inflation(rho: np.ndarray) -> float:
    """Factor ``lambda`` with ``D R D <= lambda D^2`` (Loewner order) for *every* correlation matrix ``R`` of the
    members' errors whose entries satisfy ``|R_mn| <= rho_mn`` (bounds of unknown sign, :func:`group_series`):
    ``lambda = lambda_max(rho)`` with unit diagonal (AC-29, L24).

    Proof: for a symmetric ``R``, ``lambda_max(R) <= spectral radius(|R|) <= spectral radius(rho) =
    lambda_max(rho)`` (``|R| <= rho`` entrywise, Perron-Frobenius monotonicity for non-negative matrices), so
    ``R <= lambda I`` and ``D R D <= lambda D^2``. The weighted chi-square of the members around their weighted
    mean under ``Sigma_0 = lambda D^2`` is the quadratic form of the k - 1 contrasts; under any covariance
    below ``Sigma_0`` it is a sum of ``mu_i z_i^2`` with ``mu_i <= 1`` (k - 1 terms), hence stochastically below
    chi-square(k - 1): the level of the divergence test holds for any k and any admissible sign pattern. The
    bound is attained (equality) by members of equal SD whose bounds are equal and whose errors have opposite
    phase between two subgroups; for k = 2 it is ``1 + rho_12``, the factor used before."""
    rho = np.asarray(rho, dtype=float)
    if rho.shape[0] < 2:
        return 1.0
    bounds = np.abs(rho.copy())
    np.fill_diagonal(bounds, 1.0)
    return float(max(1.0, np.linalg.eigvalsh((bounds + bounds.T) / 2)[-1]))


def group_relations(parts: list[np.ndarray], rows: list[np.ndarray], dynamics: list[dict], *, hop_s: float,
                    window_s: float, lobe_hz: float, window: str = "blackman-harris",
                    edges: tuple | None = None) -> dict[str, float]:
    """Dynamic relations of a group of k >= 3 components (members in increasing frequency; D8). Everything
    measured on trajectories uses only the frames common to *all* members (:func:`group_series`):

    * the relation trajectories ``sr<m>``, ``Ltilt``, ``gL`` kept whole as features
      (:func:`phonolab.trajectory.relation_trajectory`: mean, slope / curvature on every measurable segment,
      stability, every located event);
    * co-modulation of the detrended frequencies / levels and coupling of the phase residuals of every two
      members on the common frames (``gfco``, ``gLco``, ``gphx``: means of the Bartlett-measurable
      correlations, with their counts);
    * for k = 3 whose frequencies satisfy f1 + f2 = f3 within the main lobe at every common point: the
      quadratic phase coupling ``psi = phi3 - phi1 - phi2`` (time-shift invariant), measured only when the
      Rayleigh test over the effective number of independent windows is significant (``qpc_c``, ``qpc_s``,
      ``qpc_R``);
    * relations between derivatives: on every continuously measured common piece, the GLS slopes and
      curvatures of log f and L of every member; their divergence (chi-square of the members around their
      weighted mean, summed over the pieces) is ``*_div`` = 1 when demonstrated, 0 when not detected, with the
      bound ``*_ub`` of a divergence that could still be hidden (``lfs`` / ``lfc``: log-frequency slope /
      curvature, ``Ls`` / ``Lc``: level);
    * lags ``Llag<m>`` / ``flag<m>`` of the m-th member's detrended level / frequency behind the first
      (consecutive common frames, Bartlett-measurable correlation);
    * events: for onsets, offsets, level maxima / minima and frequency extremes of the members, the span
      between the earliest and the latest with its bound (none censored), ``*_sync`` (1 = every two
      demonstrated simultaneous, 0 = some two demonstrated not simultaneous) and the member demonstrated
      before (``*_first``) / after (``*_last``) all the others.

    NaN / not emitted = UNMEASURABLE."""
    k = len(parts)
    out: dict[str, float] = {}
    located = [_events_of(rows[m], dynamics[m], window_s, edges, hop_s) for m in range(k)]
    for event in GROUP_EVENTS:
        items = [entry[event] for entry in located]
        if not all(math.isfinite(t) and math.isfinite(b) for t, b, _ in items):
            continue
        order = {}
        for m, n in combinations(range(k), 2):
            order[(m, n)] = _order3(*items[m], *items[n], window_s)
            order[(n, m)] = -order[(m, n)] if math.isfinite(order[(m, n)]) else math.nan
        decided = [order[(m, n)] for m, n in combinations(range(k), 2)]
        if any(v in (1.0, -1.0) for v in decided):
            out[f"{event}_sync"] = 0.0
        elif all(v == 0.0 for v in decided):
            out[f"{event}_sync"] = 1.0
        for m in range(k):
            others = [order[(m, n)] for n in range(k) if n != m]
            if all(v == 1.0 for v in others):
                out[f"{event}_first"] = float(m + 1)
            if all(v == -1.0 for v in others):
                out[f"{event}_last"] = float(m + 1)
        if all(c is None for _, _, c in items):
            times_ = [t for t, _, _ in items]
            lo, hi = int(np.argmin(times_)), int(np.argmax(times_))
            out[f"{event}_span"] = float(times_[hi] - times_[lo])
            out[f"{event}_span_se"] = float(items[hi][1] + items[lo][1])
    series, common = group_series(parts, lobe_hz=lobe_hz, window_s=window_s, window=window)
    if common is None:
        return out
    frames, times = common["frames"], common["times"]
    out["npts_count"] = float(len(frames))
    if len(frames) < MIN_COMPONENT_POINTS or hop_s <= 0 or window_s <= 0:
        return out
    origin = float(times[0])
    for q, (values, sd, kind) in series.items():
        out.update(relation_trajectory(q, times, values, sd, frames, hop_s=hop_s, window_s=window_s, window=window,
                                       kind=kind, origin=origin))
    f, level, phase, sdf, sdl = common["f"], common["L"], common["phase"], common["sdf"], common["sdl"]
    n = len(frames)
    # co-modulation and phase coupling of every two members on the common frames (measurable only above
    # the measurement noise and with a Bartlett effective size >= MIN_BARTLETT, as for a pair)
    if n >= 5 and np.ptp(times) > 0:
        det_f = [_detrended(times, f[m]) for m in range(k)]
        det_l = [_detrended(times, level[m]) for m in range(k)]
        ok_f = [np.var(det_f[m]) > np.mean(sdf[m] ** 2) for m in range(k)]
        ok_l = [np.var(det_l[m]) > np.mean(sdl[m] ** 2) for m in range(k)]
        residual = [_phase_residuals(frames, times, f[m], phase[m]) for m in range(k)]
        ok_p = [len(r) >= 5 and np.var(r) > 2 * np.mean((sdl[m][pos] / DB) ** 2)
                for m, (pos, r) in enumerate(residual)]
        found: dict[str, list] = {"gfco": [], "gLco": [], "gphx": []}
        for m, n2 in combinations(range(k), 2):
            if ok_f[m] and ok_f[n2]:
                found["gfco"].append(bartlett(det_f[m], det_f[n2], times, hop_s=hop_s)[0])
            if ok_l[m] and ok_l[n2]:
                found["gLco"].append(bartlett(det_l[m], det_l[n2], times, hop_s=hop_s)[0])
            if ok_p[m] and ok_p[n2]:
                pos = residual[m][0]
                found["gphx"].append(bartlett(residual[m][1], residual[n2][1], times[pos], hop_s=hop_s)[0])
        for key, values in found.items():
            values = [v for v in values if math.isfinite(v)]
            if values:
                out[key] = float(np.mean(values))
                out[f"{key}_n_count"] = float(len(values))
    # quadratic phase coupling of a triad f1 + f2 = f3 (time-shift invariant: 2 pi (f3 - f1 - f2) tau ~ 0)
    if k == 3:
        tolerance = lobe_hz + 2 * np.sqrt(sdf[0] ** 2 + sdf[1] ** 2 + sdf[2] ** 2)
        if np.all(np.abs(f[0] + f[1] - f[2]) <= tolerance):
            design = _design(times, np.ones(n), frames, hop_s=hop_s, window_s=window_s, window=window, kind="level")
            n_eff = design["n_eff"] if design else 0.0
            if n_eff >= MIN_INDEPENDENT:
                mean = complex(np.mean(np.exp(1j * (phase[2] - phase[0] - phase[1]))))
                coherence = abs(mean)
                if n_eff * coherence ** 2 > 3:
                    out["qpc_c"], out["qpc_s"], out["qpc_R"] = mean.real / coherence, mean.imag / coherence, coherence
    # relations between the derivatives of the members, piece by piece (never across an unmeasured interval)
    step = max(1, int(round(window_s / hop_s)))
    ids = piece_ids(frames, step)
    # AC-29 (L24): the members' errors may be correlated with any sign up to the bounds rho (PSD); every
    # admissible covariance is below lambda_max(bounds) times the diagonal one (group_inflation), which keeps
    # the chi-square of the contrasts within its nominal level for any k (1 + max rho covered only k = 2)
    inflate = {"frequency": group_inflation(common["rho_f"]), "level": group_inflation(common["rho_L"])}
    totals = {q: [0.0, 0, 0.0] for q in ("lfs", "lfc", "Ls", "Lc")}
    for piece in np.unique(ids):
        sel = ids == piece
        if int(sel.sum()) < MIN_COMPONENT_POINTS:
            continue
        for (q1, q2), values, sds, kind in ((("lfs", "lfc"), np.log(f), sdf / f, "frequency"),
                                            (("Ls", "Lc"), level, sdl, "level")):
            fitted = [derivatives(times[sel], values[m][sel], sds[m][sel], frames[sel], hop_s=hop_s,
                                  window_s=window_s, window=window, kind=kind, max_order=2) for m in range(k)]
            for q, order in ((q1, 1), (q2, 2)):
                d = np.array([item[f"d{order}"] for item in fitted])
                s = np.array([item[f"d{order}_se"] for item in fitted])
                if not (np.all(np.isfinite(d)) and np.all(np.isfinite(s)) and np.all(s > 0)):
                    continue
                var = s ** 2 * inflate[kind]
                weight = 1 / var
                centre = float(np.sum(weight * d) / np.sum(weight))
                totals[q][0] += float(np.sum(weight * (d - centre) ** 2))
                totals[q][1] += k - 1
                hi, lo = int(np.argmax(d)), int(np.argmin(d))
                totals[q][2] = max(totals[q][2], float(d[hi] - d[lo]) + 2 * math.sqrt(var[hi] + var[lo]))
    for q, (chi, df, bound) in totals.items():
        if df:
            out[f"{q}_chi"], out[f"{q}_df_count"] = chi / df, float(df)
            if chi / df > chi2_limit(df):
                out[f"{q}_div"] = 1.0
            else:
                out[f"{q}_div"], out[f"{q}_ub"] = 0.0, bound
    # lags behind the first member (consecutive common frames only)
    if np.all(np.diff(frames) == 1) and n >= 9:
        for q, values, sds in (("Llag", level, sdl), ("flag", f, sdf)):
            base = _detrended(times, values[0])
            if np.var(base) <= np.mean(sds[0] ** 2):
                continue
            lags = list(range(-(n // 3), n // 3 + 1))
            for m in range(1, k):
                other = _detrended(times, values[m])
                if np.var(other) <= np.mean(sds[m] ** 2) or not math.isfinite(bartlett(base, other, times, hop_s=hop_s)[0]):
                    continue
                scores = [np.corrcoef(base[max(0, -j):n - max(0, j)], other[max(0, j):n - max(0, -j)])[0, 1]
                          for j in lags]
                if np.any(np.isfinite(scores)):
                    out[f"{q}{m + 1}"] = float(lags[int(np.nanargmax(scores))] * hop_s)
    return out


def group_candidates(frame_sets: dict, members: list, *, evaluate: int | None = None,
                     generate: int | None = None, min_points: int = MIN_COMPONENT_POINTS) -> tuple[list, dict]:
    """Groups of k >= 3 members to examine (D8), generated progressively: a group of size k + 1 is formed
    only from groups of size k (every k-subset present) and kept when its members share at least
    ``min_points`` frames -- the common frames of a group are a subset of those of each sub-group, so a group
    whose sub-group cannot be measured together cannot either (an exact consequence, not an exclusion). No
    size limit. Order of examination: by size, then by the number of common frames (the most information
    first). Cost control by budgets, never by structure: ``generate`` (frame intersections computed) and
    ``evaluate`` (groups examined; default :data:`GROUP_BUDGET`); what they leave out is counted
    (``pending``; ``truncated`` = 1 when generation stopped, the pending count is then a lower bound). D8: a
    size level enters the order only when it was generated completely, so the order never depends on the
    budgets -- a larger budget continues it (the persistent cursor of :class:`GroupLedger`), it never
    reorders what was already examined.

    Returns ([(members tuple, common frame count)], {"groups", "pending", "truncated", "kmax"})."""
    evaluate = GROUP_BUDGET if evaluate is None else evaluate
    generate = GROUP_GENERATION_BUDGET if generate is None else generate
    spent, truncated = 0, False
    level: dict = {}
    for a, b in combinations(sorted(members), 2):
        if spent >= generate:
            truncated = True
            break
        spent += 1
        common = np.intersect1d(frame_sets[a], frame_sets[b], assume_unique=True)
        if len(common) >= min_points:
            level[(a, b)] = common
    ordered: list = []
    while level and not truncated:
        following: dict = {}
        by_prefix: dict = {}
        for key in sorted(level):
            by_prefix.setdefault(key[:-1], []).append(key[-1])
        for prefix, lasts in by_prefix.items():
            for x, y in combinations(lasts, 2):
                candidate = prefix + (x, y)
                if not all(candidate[:i] + candidate[i + 1:] in level for i in range(len(candidate))):
                    continue
                if spent >= generate:
                    truncated = True
                    break
                spent += 1
                common = np.intersect1d(level[prefix + (x,)], frame_sets[y], assume_unique=True)
                if len(common) >= min_points:
                    following[candidate] = common
            if truncated:
                break
        if truncated:
            break                                        # an incomplete level would make the order budget-dependent
        ordered += sorted(((key, len(common)) for key, common in following.items()), key=lambda kv: (-kv[1], kv[0]))
        level = following
    chosen = ordered[:evaluate] if evaluate is not None else ordered
    return chosen, {"groups": len(chosen), "pending": len(ordered) - len(chosen), "truncated": int(truncated),
                    "kmax": max((len(key) for key, _ in chosen), default=0)}


def relation_trajectories(events: dict, *, budget: int | None = None) -> dict[str, dict[str, np.ndarray]]:
    """The relation trajectories themselves (D8: kept, not only their statistics), for every resolution of
    one segment-mode: every pair of components (``crank{a}~{b}``: ``lr``, ``df``, ``dL`` on their common
    frames) and the groups of k >= 3 components that :func:`group_candidates` examines within ``budget``
    (``crank{a}~{b}~...``: ``sr<m>``, ``Ltilt``, ``gL`` on the frames common to all members). Each series is an
    array of rows (frame, time_s, value, SD); key ``{mode}:res{label}:{selector}{ranks}``."""
    out: dict[str, dict[str, np.ndarray]] = {}
    for entry in events["resolutions"]:
        prefix = f"{events['mode']}:res{entry['label']}"
        components, parts, _ = entry_dynamics(entry)
        lobe = float(entry["lobe_hz"])
        window_s = float(entry.get("window_s") or 0.0)
        window = entry_window(entry)
        for i, j in combinations(range(len(components)), 2):
            ia, ib = _common(parts[i], parts[j])
            if not len(ia):
                continue
            a, b = parts[i][ia], parts[j][ib]
            series, _, _ = pair_series(a, b, lobe_hz=lobe, window_s=window_s, window=window)
            out[f"{prefix}:crank{i + 1}~{j + 1}"] = {name: np.column_stack([a[:, 1], a[:, 2], values, sd])
                                                    for name, (values, sd, _) in series.items()}
        chosen, _ = group_candidates({i + 1: parts[i][:, 1] for i in range(len(components))},
                                     list(range(1, len(components) + 1)), evaluate=budget)
        for ranks, _ in chosen:
            series, common = group_series([parts[r - 1] for r in ranks], lobe_hz=lobe, window_s=window_s,
                                          window=window)
            if common is None:
                continue
            out[f"{prefix}:crank{'~'.join(map(str, ranks))}"] = {
                name.rstrip("_"): np.column_stack([common["frames"], common["times"], values, sd])
                for name, (values, sd, _) in series.items()}
    return out


#: physical states of a correspondence hypothesis (D5; D8 adds the trajectory, coherent-energy and phase
#: verdicts); only VALID hypotheses enter an interpretation
GROUP_STATES = ("VALID", "SUCCESSIVE", "RESOLVABLE", "ENERGY_EXCESS", "ENERGY_DEFICIT", "PHASE_INCONSISTENT",
                "SIMULTANEOUS_PIECES", "TRAJECTORY_INCONSISTENT")
#: D8 cost control of the correspondence search (budgets, never structural exclusions: what is not examined
#: is counted and keeps the affected correspondences ambiguous): group hypotheses (subsets) physically
#: tested per pair of resolutions, and search steps per cluster when listing the compatible interpretations
HYPOTHESIS_BUDGET = 4096
INTERPRETATION_BUDGET = 4096
#: a phase is compared only while its SD keeps the 2 pi wrap unambiguous (the condition of
#: :func:`phonolab.trajectory.phase_steps`)
PHASE_WRAP_SD = 0.25


def _spans_overlap(rows: np.ndarray, half: float) -> bool:
    """Every two of the components overlap in time (each span widened by the half window)."""
    return float(np.min(rows[:, CF["last_s"]]) + half) >= float(np.max(rows[:, CF["first_s"]]) - half)


def _required_window(window: str | None) -> str:
    """The effective analysis window (D9): never a default in its place -- every correlation, prediction and
    coherent sum depends on it."""
    if not window:
        raise ValueError("measurement window not recorded: the effective window is required (D9)")
    return str(window)


def entry_window(entry: dict) -> str:
    """The window an entry was measured with (recorded since revision D4; D9: no default is substituted)."""
    return _required_window(entry.get("window"))


def _window_shape(window: str | None, u: np.ndarray) -> np.ndarray:
    """Generalized-cosine window on ``u`` in [0, 1] (zero outside), with its sign.

    AC-15 (L20): the coefficient a window measures is the sum of the samples weighted by the window *with its
    sign* (the flat-top has negative lobes): a prediction of that coefficient keeps the negative weights; only a
    bound of its error takes their modulus (as the format bound of AC-01 does with ``sum |w|``)."""
    from .measurement import COSINE_WINDOWS

    if window not in COSINE_WINDOWS:
        raise ValueError(f"measurement window {window!r} unknown: the effective window is required (D9)")
    coefficients = COSINE_WINDOWS[window]
    u = np.asarray(u, dtype=float)
    w = sum((-1) ** k * a * np.cos(2 * np.pi * k * u) for k, a in enumerate(coefficients))
    return np.where((u >= 0) & (u <= 1), w, 0.0)


def _long_window_prediction(pa: np.ndarray, pb: np.ndarray, *, window_a_s: float, hop_b: float,
                            window_a: str | None, lobe_a: float, lobe_b: float) -> list[dict]:
    """What the longer window A must measure, predicted from the shorter window B's trajectory, at every
    point of A whose *whole* window B measured (every B frame whose centre lies in A's window, ``[t_A - T/2,
    t_A + T/2)``, where the window is not zero is a point of ``pb``; nothing is interpolated across a frame B did
    not measure). The A coefficient is
    the window-weighted sum of the signal B sees, so: amplitude ``sum w a / sum w`` (linear), frequency the
    energy-weighted ``sum w^2 a^2 f / sum w^2 a^2``, phase ``arg sum w a exp(i (phi_b - 2 pi f_A (t - t_A)))``;
    the instantaneous phase at A's centre from the nearest B point is a second phase model -- the phase is
    compared only where the two agree (the chirp of the window then does not matter). SDs: the B points
    overlap, so the weighted sums of their SDs (full correlation, worst case).

    AC-15 (L20): ``w`` is the window with its sign (:func:`_window_shape`): the B points under negative lobes are
    required and weighted negatively, as in the coefficient A measures; the SDs are bounds and take ``|w|``
    (``|sum w e| <= sum |w| |e|``). ``coefficient``: the predicted complex coefficient ``sum w a exp(i psi) / sum w``
    (its argument is the predicted phase; the amplitude stays the phase-free ``sum w a / sum w``). A point whose
    ``sum w a`` is not positive has no level prediction (no value is substituted) and is skipped."""
    out: list[dict] = []
    if not len(pa) or not len(pb) or hop_b <= 0 or window_a_s <= 0:
        return out
    fb, tb = pb[:, 1], pb[:, 2]
    sfb, slb = _sd_points(pb[:, 6], lobe_b)
    sfa, sla = _sd_points(pa[:, 6], lobe_a)
    amp_b = 10 ** (pb[:, 4] / 20)
    for p, row in enumerate(pa):
        ta = float(row[2])
        # AC-15 (L20): A's window covers [t_A - T/2, t_A + T/2) -- the N samples -N/2 .. N/2 - 1 around its centre
        # (frame_centres) --, so the B points are taken on that half-open range, decided on the frame indices (the
        # 1e-9 frame guard absorbs the rounding of an exact index); u only evaluates the shape there
        lo = math.ceil(fb[0] + (ta - window_a_s / 2 - tb[0]) / hop_b - 1e-9)
        hi = math.ceil(fb[0] + (ta + window_a_s / 2 - tb[0]) / hop_b - 1e-9)
        needed = np.arange(lo, hi, dtype=float)
        u = np.clip((tb[0] + (needed - fb[0]) * hop_b - ta) / window_a_s + 0.5, 0.0, 1.0)
        w_all = _window_shape(window_a, u)
        needed, w = needed[w_all != 0], w_all[w_all != 0]
        if not len(needed):
            continue
        pos = np.searchsorted(fb, needed)
        if np.any(pos >= len(fb)) or not np.array_equal(fb[np.minimum(pos, len(fb) - 1)], needed):
            continue
        a, sd_a = amp_b[pos], amp_b[pos] * slb[pos] / DB
        gain = float(np.sum(w))
        amplitude = float(np.sum(w * a) / gain) if gain > 0 else math.nan
        if not amplitude > 0:
            continue
        magnitude = np.abs(w)
        sd_amp = float(np.sum(magnitude * sd_a) / gain)
        energy = (w * a) ** 2
        frequency = float(np.sum(energy * pb[pos, 3]) / np.sum(energy))
        sd_frequency = float(np.sum(energy * sfb[pos]) / np.sum(energy))
        dt = tb[pos] - ta
        terms = w * a * np.exp(1j * (pb[pos, 5] - 2 * np.pi * row[3] * dt))
        total = complex(np.sum(terms))
        item = {"p": p, "f": frequency, "sd_f": sd_frequency, "L": 20 * math.log10(amplitude),
                "sd_L": DB * sd_amp / amplitude, "coefficient": total / gain}
        if abs(total) > 0:
            sd_phase = float(np.sum(magnitude * a * (slb[pos] / DB + 2 * np.pi * sfa[p] * np.abs(dt)))) / abs(total)
            near = int(np.argmin(np.abs(dt)))
            phase_near = float(pb[pos[near], 5] - 2 * np.pi * pb[pos[near], 3] * dt[near])
            sd_near = math.hypot(slb[pos[near]] / DB, 2 * np.pi * sfb[pos[near]] * abs(dt[near]))
            agree = abs(float(_wrap(np.angle(total) - phase_near))) <= 2 * math.hypot(sd_phase, sd_near)
            if agree and sd_phase < PHASE_WRAP_SD and sd_near < PHASE_WRAP_SD:
                item["phase"], item["sd_phase"] = float(np.angle(total)), sd_phase
        item["sd_La"], item["sd_fa"] = float(sla[p]), float(sfa[p])
        out.append(item)
    return out


def _trajectory_test(pa: np.ndarray, pb: np.ndarray, *, window_a_s: float, hop_a: float, hop_b: float,
                     window_a: str | None, lobe_a: float, lobe_b: float) -> tuple[float, int]:
    """Chi-square of A's measured frequency, level and (model-independent) phase against the values
    predicted from B's trajectory (:func:`_long_window_prediction`) on the *independent* A points (one A
    window apart): (chi-square, degrees of freedom); df = 0 when B never measured a whole A window."""
    predicted = _long_window_prediction(pa, pb, window_a_s=window_a_s, hop_b=hop_b, window_a=window_a,
                                        lobe_a=lobe_a, lobe_b=lobe_b)
    if not predicted or hop_a <= 0:
        return 0.0, 0
    positions = np.array([item["p"] for item in predicted])
    keep = stride_points(pa[positions, 1], max(1, int(round(window_a_s / hop_a))))
    chi, df = 0.0, 0
    for item in (predicted[k] for k in keep):
        row = pa[item["p"]]
        chi += ((row[3] - item["f"]) / math.hypot(item["sd_fa"], item["sd_f"])) ** 2
        chi += ((row[4] - item["L"]) / math.hypot(item["sd_La"], item["sd_L"])) ** 2
        df += 2
        if "phase" in item:
            chi += (float(_wrap(row[5] - item["phase"])) / math.hypot(item["sd_La"] / DB, item["sd_phase"])) ** 2
            df += 1
    return chi, df


def _verdict(chi: float, df: int) -> bool | None:
    """True = consistent, False = refuted at ADEQUACY_ALPHA, None = not decidable (no degree of freedom)."""
    if df <= 0:
        return None
    return chi / df <= chi2_limit(df)


def _coherent_test(pb: np.ndarray, members: list[np.ndarray], *, hop_a: float, hop_b: float, window_b: str | None,
                   bin_b: float, lobe_a: float, lobe_b: float) -> dict:
    """Many-to-one check on B's own points (D8): B's coefficient is the *coherent* sum of the A members seen
    through B's window response, ``S = sum g_m a_m exp(i phi_m)``, ``g_m = W_B(f_m - f_B) / W_B(0)``, the A
    phases advanced to B's centre with their measured frequencies (A points at most half an A hop away).
    Where the phases are usable (SD below :data:`PHASE_WRAP_SD`, ``|S|`` beyond twice its SD) B's amplitude
    and phase must match ``S``; elsewhere only the coherent bounds hold: ``max(0, 2 max |g a| - sum |g a|)
    <= a_B <= sum |g a|`` (beating ranges from the difference to the sum of the amplitudes; the power sum is
    the random-phase *expectation*, not a bound). Only B points where *every* member has an A point (a member
    not measured there is unknown, never taken as absent: nothing is invented), independent B points only
    (one B window apart). Returns the chi-squares, degrees of freedom and signed sum of the amplitude part,
    the phase part, and the number of points evaluated (``points``: all members present together)."""
    from .measurement import cosine_window_response

    out = {"chi_a": 0.0, "df_a": 0, "signed": 0.0, "chi_p": 0.0, "df_p": 0, "points": 0}
    if not len(pb) or hop_b <= 0 or bin_b <= 0:
        return out
    size = 4096
    centre = abs(cosine_window_response(_required_window(window_b), size, size * bin_b, 0.0))
    sfb, slb = _sd_points(pb[:, 6], lobe_b)
    member_sd = [_sd_points(m[:, 6], lobe_a) for m in members]
    keep = stride_points(pb[:, 1], max(1, int(round(1.0 / (bin_b * hop_b)))))
    for q in keep:
        tb, fbq = float(pb[q, 2]), float(pb[q, 3])
        terms, spread = [], []
        for m, part in enumerate(members):
            if not len(part):
                break
            near = int(np.argmin(np.abs(part[:, 2] - tb)))
            dt = tb - float(part[near, 2])
            if abs(dt) > hop_a / 2 + 1e-12:
                break
            g = complex(cosine_window_response(_required_window(window_b), size, size * bin_b,
                                               float(part[near, 3]) - fbq)) / centre
            a = 10 ** (float(part[near, 4]) / 20)
            term = g * a * np.exp(1j * (float(part[near, 5]) + 2 * np.pi * float(part[near, 3]) * dt))
            sd_f, sd_l = member_sd[m][0][near], member_sd[m][1][near]
            terms.append(term)
            spread.append(abs(term) * (2 * sd_l / DB + 2 * np.pi * sd_f * abs(dt)))
        if len(terms) < len(members):
            continue                                     # a member not measured here: unknown, not absent
        out["points"] += 1
        total = complex(sum(terms))
        magnitude = [abs(t) for t in terms]
        hi = float(sum(magnitude))
        lo = max(0.0, 2 * max(magnitude) - hi)
        sd_s = float(sum(spread))
        a_b = 10 ** (float(pb[q, 4]) / 20)
        sd_b = a_b * float(slb[q]) / DB
        scale = math.hypot(sd_b, sd_s)
        phase_ok = (abs(total) > 2 * sd_s and sd_s / max(abs(total), 1e-300) < PHASE_WRAP_SD
                    and slb[q] / DB < PHASE_WRAP_SD)
        if phase_ok:
            gap = a_b - abs(total)
            out["chi_p"] += (float(_wrap(pb[q, 5] - np.angle(total))) / math.hypot(slb[q] / DB, sd_s / abs(total))) ** 2
            out["df_p"] += 1
        else:
            gap = a_b - hi if a_b > hi else (a_b - lo if a_b < lo else 0.0)
        z = gap / scale if scale > 0 else (0.0 if gap == 0 else math.copysign(math.inf, gap))
        out["chi_a"] += z ** 2
        out["df_a"] += 1
        out["signed"] += z
    return out


def _group_check(kind: str, single: np.ndarray, members: np.ndarray, *, window_b: str | None, bin_b: float,
                 half_a: float, half_b: float, single_part: np.ndarray | None = None,
                 member_parts: list[np.ndarray] | None = None, window_a: str | None = None, hop_a: float = 0.0,
                 hop_b: float = 0.0, lobe_a: float = 0.0, lobe_b: float = 0.0) -> tuple[str, dict]:
    """Physical validation of one group hypothesis (D5, D8): (state, evidence ``chi`` / ``df`` / ``level``:
    2 = verified on the trajectories, 1 = on the component tables only).

    ``many_one`` (one component of the shorter window B covering several of the longer window A): B would
    have separated members farther apart than its two-component resolution (RESOLVABLE); members never
    measured at a common A frame and with separate spans are successive, not merged (SUCCESSIVE); B's amplitude and
    phase must be those of the *coherent* sum of the members (:func:`_coherent_test`: ENERGY_EXCESS /
    ENERGY_DEFICIT / PHASE_INCONSISTENT). Without common points, the tables: overlapping spans and B's level
    within the coherent bounds of the members' median amplitudes (the power sum is not a bound for coherent
    components).
    ``one_many`` (one component of A seen as several of B): the pieces must never be measured at the same B
    frame (else SIMULTANEOUS_PIECES: two simultaneous components inside one A lobe contradict A's finer
    resolution) and A's trajectory must be what their union predicts (:func:`_trajectory_test`:
    TRAJECTORY_INCONSISTENT)."""
    evidence = {"chi": math.nan, "df": 0, "level": 1}
    if kind == "one_many":
        if member_parts is not None and all(len(p) for p in member_parts):
            for p, q in combinations(member_parts, 2):
                if len(np.intersect1d(p[:, 1], q[:, 1])):
                    return "SIMULTANEOUS_PIECES", evidence
            if single_part is not None and len(single_part):
                union = np.concatenate(member_parts)
                union = union[np.argsort(union[:, 1], kind="stable")]
                chi, df = _trajectory_test(single_part, union, window_a_s=2 * half_a, hop_a=hop_a, hop_b=hop_b,
                                           window_a=window_a, lobe_a=lobe_a, lobe_b=lobe_b)
                verdict = _verdict(chi, df)
                if verdict is not None:
                    evidence = {"chi": chi / df, "df": df, "level": 2}
                    if not verdict:
                        return "TRAJECTORY_INCONSISTENT", evidence
            return "VALID", evidence
        order = members[np.argsort(members[:, CF["first_s"]])]
        for a, b in zip(order[:-1], order[1:]):
            # overlapping beyond the two half windows (the smearing of each span) = simultaneous
            if float(a[CF["last_s"]]) - float(b[CF["first_s"]]) > 2 * half_b:
                return "SIMULTANEOUS_PIECES", evidence
        return "VALID", evidence
    if window_b is not None and bin_b > 0:
        from .crossres import resolution_bins

        limit = resolution_bins(window_b) * bin_b + 2 * float(np.max(members[:, CF["frequency_se_hz"]]))
        if float(np.ptp(members[:, 0])) > limit:
            return "RESOLVABLE", evidence
    if single_part is not None and member_parts is not None and len(single_part) and bin_b > 0:
        # never measured at the same A frame and spans apart: successive, not merged
        if not len(_common_all(member_parts)[0]) and not _spans_overlap(members, half_a):
            return "SUCCESSIVE", evidence
        test = _coherent_test(single_part, member_parts, hop_a=hop_a, hop_b=hop_b, window_b=window_b, bin_b=bin_b,
                              lobe_a=lobe_a, lobe_b=lobe_b)
        df = test["df_a"] + test["df_p"]
        if df:
            evidence = {"chi": (test["chi_a"] + test["chi_p"]) / df, "df": df, "level": 2}
            if _verdict(test["chi_a"], test["df_a"]) is False:
                return ("ENERGY_EXCESS" if test["signed"] > 0 else "ENERGY_DEFICIT"), evidence
            if _verdict(test["chi_p"], test["df_p"]) is False:
                return "PHASE_INCONSISTENT", evidence
            return "VALID", evidence
    if not _spans_overlap(members, half_a):
        return "SUCCESSIVE", evidence
    amplitude = 10 ** (members[:, CF["level_db"]] / 20)
    gain = np.ones(len(members))
    if window_b is not None and bin_b > 0:
        from .measurement import cosine_window_response

        size = 4096
        gain = np.abs(cosine_window_response(window_b, size, size * bin_b, members[:, 0] - single[0]))
        gain /= abs(cosine_window_response(window_b, size, size * bin_b, 0.0))
    seen = gain * amplitude
    upper = 20 * math.log10(max(float(seen.sum()), 1e-300))
    lower_amp = max(0.0, 2 * float(seen.max()) - float(seen.sum()))
    sigma = 3 * math.hypot(float(single[CF["level_se_db"]]), float(np.max(members[:, CF["level_se_db"]])))
    level = float(single[CF["level_db"]])
    if level > upper + sigma:
        return "ENERGY_EXCESS", evidence
    if lower_amp > 0 and level < 20 * math.log10(lower_amp) - sigma:
        return "ENERGY_DEFICIT", evidence
    return "VALID", evidence


def _group_state(kind: str, single: np.ndarray, members: np.ndarray, *, window_b: str | None, bin_b: float,
                 half_a: float, half_b: float, **trajectories) -> str:
    """State of one group hypothesis (:func:`_group_check`)."""
    return _group_check(kind, single, members, window_b=window_b, bin_b=bin_b, half_a=half_a, half_b=half_b,
                        **trajectories)[0]


def _interpretations(hypotheses: list[dict], ids: list[int], budget: int) -> tuple[list[frozenset], bool]:
    """Every maximal set of compatible hypotheses of one cluster (no component used twice; maximal: no
    further valid hypothesis fits). Search steps limited by ``budget``; (interpretations, complete?)."""
    found: set = set()
    order = sorted(ids, key=lambda h: (-len(hypotheses[h]["nodes"]), h))
    stack = [(0, frozenset(), ())]                       # explicit stack: no recursion depth limit
    steps = 0
    while stack:
        steps += 1
        if steps > budget:
            return sorted(found, key=sorted), False
        position, used, chosen = stack.pop()
        if position == len(order):
            if all(hypotheses[h]["nodes"] & used for h in order if h not in chosen):
                found.add(frozenset(chosen))
            continue
        h = order[position]
        stack.append((position + 1, used, chosen))
        if not hypotheses[h]["nodes"] & used:
            stack.append((position + 1, used | hypotheses[h]["nodes"], chosen + (h,)))
    return sorted(found, key=sorted), True


def _match(ca: np.ndarray, cb: np.ndarray, lobe_a: float, lobe_b: float, half_a: float, half_b: float,
           *, dyn_a: list | None = None, dyn_b: list | None = None, window_b: str | None = None,
           bin_b: float = 0.0, parts_a: list | None = None, parts_b: list | None = None,
           window_a: str | None = None, hop_a: float = 0.0, hop_b: float = 0.0,
           hypothesis_budget: int | None = None, interpretation_budget: int | None = None) -> tuple[dict, dict, dict]:
    """Physical correspondence of the components of two resolutions (A = the longer window; D8). A candidate
    pair needs a frequency within the larger main lobe plus twice the combined standard error and
    overlapping time spans (each widened by its half window). Rank indices are never used.

    Every hypothesis is verified physically: one-to-one (each candidate pair: levels and, where measured,
    frequency slopes within three combined SEs, and A's trajectory -- frequency, level, phase -- as predicted
    from B's, :func:`_trajectory_test`), many-to-one (every subset of two or more A candidates of a B
    component, :func:`_group_check`: resolution, simultaneity, coherent energy and phase) and one-to-many
    (every subset of two or more B candidates of an A component: succession, the union's trajectory). The
    subsets are generated progressively by size within ``hypothesis_budget``. Each cluster of connected
    candidates then has as interpretations every maximal compatible set of valid hypotheses
    (:func:`_interpretations`, within ``interpretation_budget``): a correspondence is *certain* only when it
    belongs to every interpretation of a completely searched cluster; otherwise the alternatives are kept
    (``groups["alternatives"]``), never resolved by a choice.

    Returns (certain one-to-one matches a -> (b, reliability), groups: certain ``many_one`` / ``one_many``,
    ``state`` of every tested group hypothesis, ``hypotheses``, ``alternatives`` per component and
    ``evidence``; counts of the correspondence types)."""
    hypothesis_budget = HYPOTHESIS_BUDGET if hypothesis_budget is None else hypothesis_budget
    interpretation_budget = INTERPRETATION_BUDGET if interpretation_budget is None else interpretation_budget
    trajectories = parts_a is not None and parts_b is not None
    candidates = []
    for i, row in enumerate(ca):
        for j, other in enumerate(cb):
            tolerance = max(lobe_a, lobe_b) + 2 * math.hypot(row[CF["frequency_se_hz"]], other[CF["frequency_se_hz"]])
            overlap = (min(row[CF["last_s"]] + half_a, other[CF["last_s"]] + half_b)
                       - max(row[CF["first_s"]] - half_a, other[CF["first_s"]] - half_b))
            if abs(row[0] - other[0]) <= tolerance and overlap > 0:
                candidates.append((i, j, tolerance))
    hypotheses: list[dict] = []
    counts = {"matched": 0, "one_many": 0, "many_one": 0, "unmatched": 0, "inconsistent": 0, "ambiguous": 0,
              "interpretations": 0, "unexplained": 0, "hyp_pending": 0, "search_budget": 0}
    states: dict = {}
    # one-to-one hypotheses
    for i, j, tolerance in candidates:
        z = [abs(ca[i, 0] - cb[j, 0]) / tolerance]
        se_l = math.hypot(ca[i, CF["level_se_db"]], cb[j, CF["level_se_db"]])
        gap_l = abs(ca[i, CF["level_db"]] - cb[j, CF["level_db"]])
        z.append(gap_l / (3 * se_l) if se_l > 0 else (0.0 if gap_l == 0 else math.inf))
        if dyn_a is not None and dyn_b is not None:
            fa, sa = dyn_a[i].get("fs", math.nan), dyn_a[i].get("fs_se", math.nan)
            fb, sb = dyn_b[j].get("fs", math.nan), dyn_b[j].get("fs_se", math.nan)
            if all(math.isfinite(v) for v in (fa, sa, fb, sb)) and math.hypot(sa, sb) > 0:
                z.append(abs(fa - fb) / (3 * math.hypot(sa, sb)))
        consistent = max(z) <= 1.0
        evidence = {"chi": math.nan, "df": 0, "level": 1}
        if consistent and trajectories:
            chi, df = _trajectory_test(parts_a[i], parts_b[j], window_a_s=2 * half_a, hop_a=hop_a, hop_b=hop_b,
                                       window_a=window_a, lobe_a=lobe_a, lobe_b=lobe_b)
            verdict = _verdict(chi, df)
            if verdict is not None:
                evidence = {"chi": chi / df, "df": df, "level": 2}
                consistent = verdict
        counts["inconsistent"] += int(not consistent)
        if consistent:
            hypotheses.append({"kind": "one_one", "a": (i,), "b": (j,), "nodes": frozenset({("a", i), ("b", j)}),
                               "reliability": 1.0 - max(z), **evidence})
    # group hypotheses: every subset of >= 2 candidates of one component, by increasing size, within the budget
    near_b: dict = {}
    near_a: dict = {}
    for i, j, _ in candidates:
        near_b.setdefault(j, []).append(i)
        near_a.setdefault(i, []).append(j)
    tested = 0
    incomplete: set = set()                              # components with subsets left untested (budget)
    for kind, near, single_table, other_table in (("many_one", near_b, cb, ca), ("one_many", near_a, ca, cb)):
        for key in sorted(near):
            pool = sorted(near[key])
            for size in range(2, len(pool) + 1):
                for subset in combinations(pool, size):
                    if tested >= hypothesis_budget:
                        counts["hyp_pending"] += 1
                        incomplete.add(("b", key) if kind == "many_one" else ("a", key))
                        continue
                    tested += 1
                    extra = {}
                    if trajectories:
                        own, others = (parts_b, parts_a) if kind == "many_one" else (parts_a, parts_b)
                        extra = {"single_part": own[key], "member_parts": [others[m] for m in subset],
                                 "window_a": window_a, "hop_a": hop_a, "hop_b": hop_b, "lobe_a": lobe_a, "lobe_b": lobe_b}
                    state, evidence = _group_check(kind, single_table[key], other_table[list(subset)], window_b=window_b,
                                                   bin_b=bin_b, half_a=half_a, half_b=half_b, **extra)
                    states[(kind, key, subset)] = state
                    counts[f"group_{state.lower()}"] = counts.get(f"group_{state.lower()}", 0) + 1
                    if state != "VALID":
                        continue
                    if kind == "many_one":
                        a, b = subset, (key,)
                    else:
                        a, b = (key,), subset
                    hypotheses.append({"kind": kind, "a": a, "b": b, "reliability": math.nan, **evidence,
                                       "nodes": frozenset({("a", x) for x in a} | {("b", y) for y in b})})
    # clusters of connected candidates and their interpretations
    parent: dict = {}

    def root(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, j, _ in candidates:
        parent[root(("a", i))] = root(("b", j))
    clusters: dict = {}
    for h, item in enumerate(hypotheses):
        clusters.setdefault(root(next(iter(item["nodes"]))), []).append(h)
    certain: set = set()
    alternatives: dict = {}
    for ids in clusters.values():
        found, complete = _interpretations(hypotheses, ids, interpretation_budget)
        counts["interpretations"] += len(found)
        nodes = frozenset().union(*(hypotheses[h]["nodes"] for h in ids))
        # a cluster searched incompletely, or with a component whose subsets were not all tested, stays
        # ambiguous: nothing in it is certain
        undecided = not complete or bool(nodes & incomplete)
        counts["search_budget"] += int(not complete)
        if len(found) > 1 or undecided:
            counts["ambiguous"] += 1
        if found and not undecided:
            certain |= set.intersection(*(set(item) for item in found))
        for node in nodes:
            identities = set()
            for item in found:
                chosen = [h for h in item if node in hypotheses[h]["nodes"]]
                if chosen:
                    other = "b" if node[0] == "a" else "a"
                    identities.add(tuple(sorted(hypotheses[chosen[0]][other])))
                else:
                    identities.add(())
            if len(identities) > 1 or undecided:
                alternatives[node] = sorted(identities)
    for node in {("a", i) for i in range(len(ca))} | {("b", j) for j in range(len(cb))}:
        if node[0] == "a" and node[1] not in near_a or node[0] == "b" and node[1] not in near_b:
            counts["unmatched"] += 1
    explained = set().union(*(hypotheses[h]["nodes"] for h in certain)) if certain else set()
    for node in {("a", i) for i in near_a} | {("b", j) for j in near_b}:
        if node in incomplete and node not in explained:
            alternatives.setdefault(node, [])
        elif node not in explained and node not in alternatives:
            counts["unexplained"] += 1
    matches: dict = {}
    groups: dict = {"many_one": {}, "one_many": {}, "state": states, "hypotheses": hypotheses,
                    "alternatives": alternatives, "evidence": {}}
    for h in sorted(certain):
        item = hypotheses[h]
        if item["kind"] == "one_one":
            matches[item["a"][0]] = (item["b"][0], item["reliability"])
            groups["evidence"][("one_one", item["a"][0])] = item
            counts["matched"] += 1
        elif item["kind"] == "many_one":
            groups["many_one"][item["b"][0]] = list(item["a"])
            groups["evidence"][("many_one", item["b"][0])] = item
            counts["many_one"] += 1
        else:
            groups["one_many"][item["a"][0]] = list(item["b"])
            groups["evidence"][("one_many", item["a"][0])] = item
            counts["one_many"] += 1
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
    window = entry_window(entry)
    dynamics = [component_dynamics(part, lobe_hz=float(entry["lobe_hz"]), hop_s=hop_s, window_s=window_s, window=window)
                for part in parts]
    edges = ((float(entry["first_frame_s"]), float(entry["last_frame_s"]))
             if entry.get("first_frame_s") is not None and entry.get("last_frame_s") is not None else None)
    for i, d in enumerate(dynamics):
        for field, key in _TABLE_DYNAMICS:
            components[i, CF[field]] = d[key]
        d["ton_se"], d["toff_se"] = _edge_bounds(components[i], d, window_s, hop_s, edges)
        if edges is not None:
            d["ton_lim"] = float(components[i, CF["first_s"]] <= edges[0] + hop_s / 2)
            d["toff_lim"] = float(components[i, CF["last_s"]] >= edges[1] - hop_s / 2)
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


def segment_features(events: dict, *, group_budget: int | None = None, group_ledger: "GroupLedger | None" = None,
                     key: str | None = None, subintervals: dict | None = None) -> dict[str, tuple[int, float]]:
    """Named scalar features (state, value) of one segment-mode (see the module docstring). Only features
    with something to say are emitted; a feature not emitted is UNMEASURABLE (``ABSENT`` of a rank above
    the certain component count is implied, see :func:`implied_absent`). ``subintervals`` (S11): filled with
    ``res<label> -> table`` of the effective per-subinterval values (:func:`phonolab.harmonics.subinterval_table`),
    computed from the same trajectories and GLS dynamics (no second pass over the points)."""
    out: dict[str, tuple[int, float]] = {}
    mode = events["mode"]
    entries = events["resolutions"]
    refreshed = []
    for entry in entries:
        prefix = f"{mode}:res{entry['label']}"
        components, parts, dynamics = entry_dynamics(entry)
        refreshed.append((components, dynamics, parts))
        if subintervals is not None:
            from .harmonics import subinterval_table

            subintervals[f"res{entry['label']}"] = subinterval_table(
                components, parts, lobe_hz=float(entry["lobe_hz"]), window_s=float(entry.get("window_s") or 0.0),
                hop_s=float(entry.get("hop_s") or 0.0))
        clusters = np.asarray(entry["clusters"]).reshape(-1, len(CLUSTER_FIELDS))
        complete, lobe = bool(entry["complete"]), float(entry["lobe_hz"])
        frames = entry["frames"]
        window_s = float(entry.get("window_s") or 0.0)
        hop_s = float(entry.get("hop_s") or 0.0)
        window = entry_window(entry)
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
        group_cache: dict = {}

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
                # D8: relations of groups of k >= 3 certain components (any size; members in the selector's
                # frequency order) on the frames common to *all* of them, generated progressively and examined
                # within the budgets (what is left is counted as evidence, never silently dropped)
                certain = [(k, i) for k, (i, ok) in enumerate(order, 1) if ok]
                index_of = dict(certain)
                # D8: persistent registry with an inclusive cursor per segment, resolution and selector: the
                # examination continues where the previous run stopped (a smaller budget never drops what was
                # reached), stored results are reused, a group is committed before the cursor moves past it
                scope = f"{mode}:res{entry['label']}:{selector}"
                budget = GROUP_BUDGET if group_budget is None else group_budget
                # the generation budget grows with the evaluation budget (deeper levels are reached by a larger
                # budget, never abandoned for good) and never goes below the one already used
                generation = max(GROUP_GENERATION_BUDGET, GROUP_GENERATION_BUDGET * budget // max(GROUP_BUDGET, 1))
                if group_ledger is not None and key is not None:
                    budget = max(budget, group_ledger.cursor(key, scope))
                    generation = max(generation, group_ledger.cursor(key, scope + ":generate"))
                chosen_groups, info = group_candidates({k: parts[i][:, 1] for k, i in certain},
                                                       [k for k, _ in certain], evaluate=budget, generate=generation)
                for name_, value in info.items():
                    out[f"{prefix}:g{name_}_{selector}_count"] = (PRESENT, float(value))
                for ranks, _ in chosen_groups:
                    members = tuple(index_of[k] for k in ranks)
                    if members not in group_cache:
                        stored = (group_ledger.get(key, f"{mode}:res{entry['label']}", members)
                                  if group_ledger is not None and key is not None else None)
                        group_cache[members] = stored if stored is not None else group_relations(
                            [parts[i] for i in members], [components[i] for i in members],
                            [dynamics[i] for i in members], hop_s=hop_s, window_s=window_s, lobe_hz=lobe,
                            window=window, edges=edges)
                        if stored is None and group_ledger is not None and key is not None:
                            group_ledger.put(key, f"{mode}:res{entry['label']}", members, group_cache[members])
                    # every examined group is emitted (with or without the registry)
                    name = "~".join(map(str, ranks))
                    for suffix, value in group_cache[members].items():
                        if np.isfinite(value):
                            out[f"{prefix}:{selector}{name}:{suffix}"] = (PRESENT, float(value))
                if group_ledger is not None and key is not None:
                    group_ledger.set_cursor(key, scope, len(chosen_groups))
                    group_ledger.set_cursor(key, scope + ":generate", generation)
        # the set of components as a whole (exploratory, like crank: a hidden component would change it)
        if len(components) >= 2 and components[0, 0] > 0:
            out[f"{prefix}:fspan"] = (PRESENT, float(math.log(components[-1, 0] / components[0, 0])))
            # D9: |d log f| = |df| / f per end, the two ends added linearly (Minkowski: an upper bound of the
            # rms error whatever the sign of their correlation, which is not known)
            se = (components[-1, CF["frequency_se_hz"]] / components[-1, 0]
                  + components[0, CF["frequency_se_hz"]] / components[0, 0])
            if np.isfinite(se) and se >= 0:
                out[f"{prefix}:fspan_se"] = (PRESENT, float(se))
        if len(components):
            out[f"{prefix}:Lmed"] = (PRESENT, float(np.median(components[:, CF["level_db"]])))
            # D9: the median is 1-Lipschitz in the sup norm, |d median| <= max_i |e_i| <= sqrt(sum e_i^2): an
            # upper bound of its rms error from the level SEs alone, with any correlation between components
            level_se = components[:, CF["level_se_db"]]
            if np.all(np.isfinite(level_se)) and np.all(level_se >= 0):
                out[f"{prefix}:Lmed_se"] = (PRESENT, float(np.sqrt(np.sum(level_se ** 2))))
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
        (ca, dyn_a, parts_a), (cb, dyn_b, parts_b) = refreshed[a], refreshed[b]
        if not len(ca) or not len(cb) or not ea.get("window_s"):
            continue
        prefix = f"{mode}:x{ea['label']}~{eb['label']}"
        matches, groups, counts = _match(ca, cb, float(ea["lobe_hz"]), float(eb["lobe_hz"]), float(ea["window_s"]) / 2,
                                         float(eb["window_s"]) / 2, dyn_a=dyn_a, dyn_b=dyn_b, window_b=entry_window(eb),
                                         bin_b=1.0 / float(eb["window_s"]), parts_a=parts_a, parts_b=parts_b,
                                         window_a=entry_window(ea), hop_a=float(ea.get("hop_s") or 0.0),
                                         hop_b=float(eb.get("hop_s") or 0.0))
        for key, value in counts.items():
            out[f"{prefix}:{key}_count"] = (PRESENT, float(value))
        evidence = groups["evidence"]

        def emit(name: str, values: dict) -> None:
            for suffix, value in values.items():
                if value is not None and np.isfinite(value):
                    out[f"{prefix}:{name}:{suffix}"] = (PRESENT, float(value))

        def verification(item: dict, key: str) -> dict:
            if item.get("level") == 2:
                return {f"{key}chi": item["chi"], f"{key}df_count": float(item["df"])}
            return {}

        # certain one-to-one correspondences (in every interpretation of a completely searched cluster)
        for i, (j, reliability) in matches.items():
            fa, fb = ca[i, 0], cb[j, 0]
            positive = fa > 0 and fb > 0
            emit(f"crank{i + 1}", {
                "lf": math.log(fb / fa) if positive else math.nan,
                "lf_se": math.hypot(ca[i, CF["frequency_se_hz"]] / fa, cb[j, CF["frequency_se_hz"]] / fb) if positive else math.nan,
                "dL": cb[j, CF["level_db"]] - ca[i, CF["level_db"]],
                "dL_se": math.hypot(ca[i, CF["level_se_db"]], cb[j, CF["level_se_db"]]),
                "dfs": cb[j, CF["frequency_slope_hz_per_s"]] - ca[i, CF["frequency_slope_hz_per_s"]],
                "dfs_se": math.hypot(ca[i, CF["frequency_slope_se"]], cb[j, CF["frequency_slope_se"]]),
                "match_reliab": reliability, **verification(evidence[("one_one", i)], "t")})
        # one coarse component (B) covering several fine ones (A), certain and physically verified
        for j, members in groups["many_one"].items():
            level, centre = _power_mean(ca[members])
            emit(f"brank{j + 1}", {"gvalid": 1.0, "gn_count": float(len(members)),
                                   "glf": math.log(cb[j, 0] / centre) if centre > 0 and cb[j, 0] > 0 else math.nan,
                                   "gdL": float(cb[j, CF["level_db"]] - level),
                                   **verification(evidence[("many_one", j)], "g")})
        # one fine component (A) seen as several pieces at the shorter window (B)
        for i, members in groups["one_many"].items():
            _, centre = _power_mean(cb[members])
            emit(f"crank{i + 1}", {"svalid": 1.0, "sn_count": float(len(members)),
                                   "slf": math.log(centre / ca[i, 0]) if centre > 0 and ca[i, 0] > 0 else math.nan,
                                   **verification(evidence[("one_many", i)], "s")})
        # a component whose every group hypothesis was tested and refuted (and none is pending): 0
        for kind, side, flag in (("many_one", "b", "gvalid"), ("one_many", "a", "svalid")):
            tested = {key for (k, key, _) in groups["state"] if k == kind}
            for key in tested:
                own = groups["many_one"] if kind == "many_one" else groups["one_many"]
                if key in own or (side, key) in groups["alternatives"]:
                    continue
                if not any(groups["state"][(k, kk, subset)] == "VALID" for (k, kk, subset) in groups["state"]
                           if k == kind and kk == key):
                    emit(f"{'brank' if side == 'b' else 'crank'}{key + 1}", {flag: 0.0})
        # ambiguous components: every alternative identity kept (D8), never resolved by a choice
        for (side, key), identities in groups["alternatives"].items():
            if not identities:
                continue                                 # subsets left untested (budget): counted as hyp_pending
            own_table, other_table = (ca, cb) if side == "a" else (cb, ca)
            values = {"nalt_count": float(len(identities))}
            for r, identity in enumerate(identities, 1):
                values[f"alt{r}_n_count"] = float(len(identity))
                if not identity:
                    continue
                level, centre = _power_mean(other_table[list(identity)])
                f_own = float(own_table[key, 0])
                if centre > 0 and f_own > 0:
                    values[f"alt{r}_lf"] = math.log(centre / f_own) if side == "a" else math.log(f_own / centre)
                    values[f"alt{r}_lf_se"] = math.hypot(
                        own_table[key, CF["frequency_se_hz"]] / f_own,
                        float(np.max(other_table[list(identity), CF["frequency_se_hz"]])) / centre)
                values[f"alt{r}_dL"] = (level - own_table[key, CF["level_db"]] if side == "a"
                                        else own_table[key, CF["level_db"]] - level)
                values[f"alt{r}_dL_se"] = math.hypot(own_table[key, CF["level_se_db"]],
                                                     float(np.max(other_table[list(identity), CF["level_se_db"]])))
            emit(f"{'crank' if side == 'a' else 'brank'}{key + 1}", values)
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
    if shape is not None and info["kind"] in ("pair", "component", "group"):
        return shape
    if info["kind"] == "pair":
        return PAIR_FEATURES.get(prop, "?")
    if info["kind"] == "group":
        return COMPONENT_GROUP_FEATURES.get(_group_base(prop), "?")
    if info["kind"] == "cross":
        return CROSS_FEATURES.get(_alt_base(prop), "count" if prop.endswith("_count") else "?")
    if info["kind"] == "component":
        for suffix, unit in COMPONENT_FEATURES.values():
            if suffix == prop:
                return unit
        return CROSS_FEATURES.get(prop, "count" if prop.endswith("_count") else "?")
    if info["kind"] == "band":
        return "dB"
    return {"energy_db": "dB", "region_centroid_hz": "Hz", "region_centroid_hz_se": "Hz", "region_bandwidth_hz": "Hz",
            "first_transient_s": "s", "components": "count", "certain_count": "count",
            **GROUP_FEATURES}.get(prop, "count" if prop.endswith("_count") else "?")


def _group_base(prop: str) -> str:
    """Base of an indexed group property (``sr2_s`` -> ``sr_s``, ``Llag3`` -> ``Llag``)."""
    return re.sub(r"^(sr|Llag|flag)\d+", r"\1", prop or "")


def _alt_base(prop: str) -> str:
    """Base of an alternative-identity property (``alt2_lf`` -> ``alt_lf``)."""
    return re.sub(r"^alt\d+_", "alt_", prop or "")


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


class GroupLedger:
    """Persistent registry of the group relations of every segment (D8, requirement 33): one SQLite row per
    examined group (segment key, resolution, member components), and per segment, resolution and selector the
    inclusive cursor of :func:`group_candidates` (the number of groups of its budget-independent order
    already examined and stored). A later run starts at least at the cursor and continues the same order;
    nothing examined is recomputed or dropped. Keyed by :data:`FEATURES_REVISION` (the code that computed it) and,
    DSR-20 (L16), by the fingerprint of that code (:func:`features_producer`): groups examined by another
    implementation of the same revision are never reused (they are examined again; rows keyed by the revision only,
    written before L16, are not read).

    D11 (PAS 9): one group target per collection (:meth:`plan` / :meth:`begin` / :meth:`finish`): the same
    budget after an interrupted collection resumes at the pending target -- every segment of one event set is
    examined with the same target, never a mix of the interrupted larger budget and the requested one; a later
    smaller budget keeps the largest completed target (nothing reached is dropped)."""

    def __init__(self, path: str | Path):
        self.connection = sqlite3.connect(str(path))
        # DSR-20 (L16): the revision and the fingerprint of the deriving code
        self.producer = features_producer()
        self.revision = f"{FEATURES_REVISION}|{self.producer}"
        self.connection.execute("CREATE TABLE IF NOT EXISTS operations (revision TEXT, key TEXT, value TEXT, "
                                "PRIMARY KEY (revision, key))")
        self.connection.execute("CREATE TABLE IF NOT EXISTS groups (revision TEXT, key TEXT, scope TEXT, members TEXT, "
                                "item TEXT, PRIMARY KEY (revision, key, scope, members))")
        self.connection.execute("CREATE TABLE IF NOT EXISTS cursors (revision TEXT, key TEXT, scope TEXT, cursor INTEGER, "
                                "PRIMARY KEY (revision, key, scope))")

    def _op(self, key: str):
        row = self.connection.execute("SELECT value FROM operations WHERE revision = ? AND key = ?",
                                      (self.revision, key)).fetchone()
        return None if row is None else json.loads(row[0])

    def _set_op(self, **values) -> None:
        with self.connection:
            self.connection.executemany("INSERT OR REPLACE INTO operations VALUES (?, ?, ?)",
                                        [(self.revision, k, json.dumps(v)) for k, v in values.items()])

    def plan(self, budget: int | None) -> dict:
        """Group target of one collection (pure): RESUME_INTERRUPTED (a pending collection: its target),
        otherwise ``max(budget, largest completed target)`` (ALREADY_COMPLETED when equal to it)."""
        budget = GROUP_BUDGET if budget is None else int(budget)
        pending, completed = self._op("pending"), self._op("completed")
        if pending is not None:
            return {"mode": "RESUME_INTERRUPTED", "target": max(int(pending["target"]), budget), "budget": budget}
        best = int(completed["target"]) if completed is not None else 0
        target = max(budget, best)
        return {"mode": "ALREADY_COMPLETED" if completed is not None and target == best else "NEW_BUDGET",
                "target": target, "budget": budget}

    def begin(self, plan: dict) -> None:
        self._set_op(pending={"target": plan["target"], "budget": plan["budget"]})

    def finish(self, plan: dict) -> None:
        completed = self._op("completed")
        best = max(int(plan["target"]), int(completed["target"]) if completed is not None else 0)
        self._set_op(pending=None, completed={"target": best, "budget": plan["budget"]})

    def cursor(self, key: str, scope: str) -> int:
        row = self.connection.execute("SELECT cursor FROM cursors WHERE revision = ? AND key = ? AND scope = ?",
                                      (self.revision, key, scope)).fetchone()
        return int(row[0]) if row else 0

    def set_cursor(self, key: str, scope: str, value: int) -> None:
        """Never moves back (a smaller budget does not drop what was reached)."""
        value = max(int(value), self.cursor(key, scope))
        with self.connection:
            self.connection.execute("INSERT OR REPLACE INTO cursors VALUES (?, ?, ?, ?)",
                                    (self.revision, key, scope, value))

    def get(self, key: str, scope: str, members: tuple) -> dict | None:
        row = self.connection.execute("SELECT item FROM groups WHERE revision = ? AND key = ? AND scope = ? AND members = ?",
                                      (self.revision, key, scope, ",".join(map(str, members)))).fetchone()
        return None if row is None else {k: float(v) for k, v in json.loads(row[0]).items()}

    def put(self, key: str, scope: str, members: tuple, item: dict) -> None:
        clean = {k: float(v) for k, v in item.items() if math.isfinite(v)}
        with self.connection:
            self.connection.execute("INSERT OR REPLACE INTO groups VALUES (?, ?, ?, ?, ?)",
                                    (self.revision, key, scope, ",".join(map(str, members)), json.dumps(clean)))

    def close(self) -> None:
        self.connection.close()


#: D10 (requirement 16): entry points of the code that produces the stored events (the features derived from
#: them are recomputed at every collection and keyed by :data:`FEATURES_REVISION`, never stored here; DSR-20: their
#: own producer is :data:`FEATURE_PRODUCERS`, recorded in the event set)
EVENT_PRODUCERS = (("events", "measure_events"), ("events", "segment_events"))


#: DSR-20 (L16): entry points of the code that derives the event-set properties from the stored events
#: (:func:`segment_features`, with the group relations kept by :class:`GroupLedger`). Recorded apart from
#: :data:`EVENT_PRODUCERS`: a change of the derivation alone (same raw producer, same revisions) must not certify
#: the derived columns of an event set computed by the previous code
FEATURE_PRODUCERS = (("events", "segment_features"), ("events", "GroupLedger"))


def features_producer() -> str:
    """DSR-20 (L16): fingerprint (:func:`phonolab.provenance.producer_fingerprint`) of the code deriving the event-set
    properties: the definitions of this module and of :mod:`phonolab.trajectory` reached from
    :data:`FEATURE_PRODUCERS`, and the measurement modules entirely (as for :func:`events_producer`)."""
    from .provenance import producer_fingerprint

    return producer_fingerprint(FEATURE_PRODUCERS, ("events", "trajectory"), ("measurement", "tracking", "surfaces"))


def events_producer() -> str:
    """Fingerprint of the code producing the stored events (:func:`phonolab.provenance.producer_fingerprint`):
    the measurement modules entirely, and the definitions of this module and of :mod:`phonolab.trajectory`
    reached from :data:`EVENT_PRODUCERS`."""
    from .provenance import producer_fingerprint

    return producer_fingerprint(EVENT_PRODUCERS, ("events", "trajectory"), ("measurement", "tracking", "surfaces"))


class EventCache:
    """SQLite store of :func:`segment_events` keyed by acoustic identity (:func:`events_key`).

    D10: the fingerprint of the producing code (:func:`events_producer`) is stored per :data:`EVENTS_REVISION`;
    the same revision written by other code is refused (:func:`phonolab.provenance.check_producer`), so only
    demonstrably compatible entries are reused."""

    def __init__(self, path: str | Path):
        path = Path(path)
        if path.suffix != ".sqlite":
            path.mkdir(parents=True, exist_ok=True)
            path = path / "events.sqlite"
        self.path = path
        self.connection = sqlite3.connect(path)
        self.connection.execute("CREATE TABLE IF NOT EXISTS events (key TEXT PRIMARY KEY, mode TEXT, blob BLOB)")
        # DSR-09 (L15): every entry stores its revision (NULL for entries written before L15)
        from .provenance import tag_revisions

        tag_revisions(self.connection, "events")
        self.producer: dict | None = None

    def verify_producer(self) -> dict:
        """D10 guard of the current :data:`EVENTS_REVISION`; DSR-09 (L15): counted on the entries of that revision
        only (entries of other revisions have other keys), unattributed entries (before L15) apart."""
        from .provenance import check_producer, revision_counts

        own, unattributed = revision_counts(self.connection, "events", EVENTS_REVISION)
        self.producer = check_producer(self.connection, EVENTS_REVISION, events_producer(), own, unattributed)
        return self.producer

    def get(self, key: str) -> dict | None:
        row = self.connection.execute("SELECT blob FROM events WHERE key = ?", (key,)).fetchone()
        return None if row is None else _unpack(row[0])

    def put(self, key: str, events: dict) -> None:
        with self.connection:
            self.connection.execute("INSERT OR REPLACE INTO events (key, mode, blob, revision) VALUES (?, ?, ?, ?)",
                                    (key, events["mode"], _pack(events), EVENTS_REVISION))

    def count(self) -> int:
        return int(self.connection.execute("SELECT COUNT(*) FROM events").fetchone()[0])

    def close(self) -> None:
        self.connection.close()


__all__ = ["band_dominance", "ENERGY_REASONS", "interval_energy", "band_frame_energies", "EVENTS_REVISION", "FEATURES_REVISION", "FEATURE_PRODUCERS", "features_producer", "MIN_COMPONENT_POINTS", "KAPPA_F", "KAPPA_L", "BAND_EDGES", "COMPONENT_FIELDS",
           "TRAJECTORY_FIELDS", "CLUSTER_FIELDS", "COMPONENT_FEATURES", "PAIR_FEATURES", "CROSS_FEATURES", "SELECTORS",
           "COMPONENT_GROUP_FEATURES", "GROUP_FEATURES", "EVENT_PRODUCERS", "events_producer", "entry_window", "GROUP_EVENTS", "GROUP_STATES", "ORDERS", "entry_dynamics",
           "group_relations", "group_series", "group_candidates", "relation_trajectories", "GroupLedger",
           "aggregated_unit",
           "segment_events", "measure_events", "segment_features", "parse_feature", "pair_relations", "selections",
           "implied_absent", "feature_units", "events_key", "EventCache"]
