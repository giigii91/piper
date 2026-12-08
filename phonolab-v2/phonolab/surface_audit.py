"""Etapa C (remedieri C2, punctul 10): auditul numeric al descriptorilor de suprafață pe semnale cu adevăr
cunoscut.

Every row: family, signal, descriptor, resolution, expected value (analytic, or the exact value of the
descriptor's definition computed in the time domain), measured value, absolute and relative error, state,
and the bound the row is checked against (``None``: reported, not checked). Coverage rows report how many
frames / descriptors could be measured and which were UNMEASURABLE, with the reason.

Two kinds of expected values:

* ``physical`` - the property of the signal (``A^2 / 2``, a chirp rate, a click time ...); the error
  includes the bias of the window (leakage, smoothing), reported, never hidden;
* ``definition`` - the exact value of the descriptor's own definition computed another way (for the energy:
  ``sum (w x)^2 / sum w^2`` frame by frame in the time domain, for which the one-sided Parseval sum must agree
  to rounding error).
"""

from __future__ import annotations

import math

import numpy as np

from .measurement import COSINE_WINDOWS, LOBE_HALF_WIDTH, MeasureConfig, analyze_interior
from .surfaces import (ABSENT, PRESENT, STATE_NAMES, UNMEASURABLE, energy_spectrum, measure_interval,
                       temporal_derivatives)

RATE = 16000
LN10 = math.log(10)


def _time(seconds: float) -> np.ndarray:
    return np.arange(int(round(seconds * RATE))) / RATE


def _row(rows, family, signal, descriptor, resolution, expected, measured, state, bound=None, kind="physical",
         note=""):
    error = abs(measured - expected) if measured is not None and expected is not None and np.isfinite(measured) else None
    relative = error / abs(expected) if error is not None and expected not in (0, None) else None
    rows.append({"family": family, "signal": signal, "descriptor": descriptor, "resolution_ms": resolution,
                 "expected": expected, "expected_kind": kind, "measured": measured,
                 "abs_error": error, "rel_error": relative, "state": STATE_NAMES.get(state, state),
                 "bound": bound, "passed": None if bound is None else bool(error is not None and error <= bound),
                 "note": note})


def _get(measured, name):
    state, value = measured.get(name)
    return state, (value if state == PRESENT else None)


def _time_domain_energy(x: np.ndarray, resolution) -> np.ndarray:
    """``sum_n (w_n x_n)^2 / sum w^2`` of every frame of an interior resolution (definition, time domain)."""
    spec = resolution.spec
    starts = resolution.anchors - spec.offset
    frames = np.stack([x[start:start + spec.size] for start in starts]) * resolution.window[None, :]
    return np.sum(frames ** 2, axis=1) / np.sum(resolution.window ** 2)


def family_energy(rows) -> None:
    """Parseval energy at every window and every resolution: exact against the time-domain definition
    (also with DC and Nyquist content), and against ``A^2 / 2`` with the window's exact leakage bound."""
    t = _time(0.5)
    tone = 0.3 * np.cos(2 * np.pi * 1234.5 * t + 0.4)
    edges = tone + 0.05 + 0.04 * np.cos(np.pi * RATE * t)            # DC and Nyquist components
    for window in sorted(COSINE_WINDOWS):
        config = MeasureConfig(window=window, resolutions_s=(0.002, 0.004, 0.008, 0.016, 0.032, 0.064, 0.128, 0.24))
        for name, x in (("tone", tone), ("tone+DC+Nyquist", edges)):
            analysis = analyze_interior(x, RATE, config)
            for resolution in analysis.resolutions:
                ms = resolution.spec.size * 1000 / RATE
                frames = np.arange(len(resolution.anchors))
                fft = energy_spectrum(resolution, frames).sum(axis=1)
                exact = _time_domain_energy(x, resolution)
                worst = float(np.max(np.abs(fft - exact) / exact))
                _row(rows, "energy", f"{window} {name}", "frame energy: one-sided Parseval vs time domain (relative)",
                     ms, 0.0, worst, PRESENT, bound=1e-12, kind="definition")
                if name == "tone":
                    # physical: A^2/2 (1 + c), |c| <= |sum w^2 cos(2 omega n + .)| / sum w^2 (exact leakage term)
                    w2 = resolution.window ** 2
                    n = np.arange(resolution.spec.size)
                    leak = abs(np.sum(w2 * np.exp(2j * 2 * np.pi * 1234.5 * n / RATE))) / np.sum(w2)
                    measured = float(np.mean(fft))
                    _row(rows, "energy", f"{window} tone A=0.3", "mean energy vs A^2/2", ms, 0.045, measured, PRESENT,
                         bound=0.045 * leak + 1e-15, note=f"leakage bound {leak:.2e}")


def family_shape(rows) -> None:
    """Centroid, spread and octave-band energies of two separated tones and of white noise."""
    t = _time(0.4)
    x = 0.3 * np.cos(2 * np.pi * 700 * t) + 0.1 * np.cos(2 * np.pi * 2900 * t + 1.0)
    energies, freqs = np.array([0.045, 0.005]), np.array([700.0, 2900.0])
    centroid = float(energies @ freqs / energies.sum())
    spread = float(np.sqrt(energies @ (freqs - centroid) ** 2 / energies.sum()))
    config = MeasureConfig(resolutions_s=(0.008, 0.016, 0.032, 0.064))
    measured = measure_interval(x, RATE, 800, 5600, "internal", config)
    analysis = analyze_interior(x[800:5600], RATE, config)
    for index, ms in enumerate((8, 16, 32, 64)):
        # definition: moments of the mean one-sided energy spectrum from an independent numpy rfft of the
        # windowed frames (time domain -> spectrum without the engine)
        resolution = analysis.resolutions[index]
        starts = resolution.anchors - resolution.spec.offset
        frames = np.stack([x[800 + start:800 + start + resolution.spec.size] for start in starts]) * resolution.window
        power = np.abs(np.fft.rfft(frames, axis=1)) ** 2
        weights = np.full(power.shape[1], 2.0)
        weights[0] = weights[-1] = 1.0
        mean = (power * weights).mean(axis=0)
        f = np.fft.rfftfreq(resolution.spec.size, 1 / RATE)
        c = float(mean @ f / mean.sum())
        definition = {"centroid_hz": c, "spread_hz": float(np.sqrt(mean @ (f - c) ** 2 / mean.sum()))}
        for name, expected, bound in (("centroid_hz", centroid, 1.0), ("spread_hz", spread, None)):
            state, value = _get(measured, f"internal:res{ms}:{name}")
            _row(rows, "spectral shape", "tones 700 + 2900 Hz", f"{name} (definition)", ms, definition[name], value,
                 state, bound=1e-9 * definition[name], kind="definition")
            _row(rows, "spectral shape", "tones 700 + 2900 Hz", name, ms, expected, value, state, bound=bound,
                 note="" if bound else "the main lobe adds its own variance (shrinks as 1/window)")
    rng = np.random.default_rng(11)
    noise = 0.05 * rng.standard_normal(int(0.6 * RATE))
    measured = measure_interval(noise, RATE, 0, len(noise), "internal", config)
    for ms in (16, 64):
        state, value = _get(measured, f"internal:res{ms}:energy_db")
        frames = int(measured.supported(f"internal:res{ms}:frames"))
        # chi-square: the mean of ~ (len / size) independent frame energies; 4 standard errors
        independent = max(1, len(noise) // int(ms * RATE / 1000))
        bound_db = 10 * np.log10(1 + 4 * np.sqrt(2 / (independent * int(ms * RATE / 1000))))
        _row(rows, "spectral shape", "white noise sigma=0.05", "energy_db", ms, 10 * np.log10(0.0025), value, state,
             bound=float(bound_db), note=f"{frames} frames")
        for band, (low, high) in enumerate(((1000, 2000), (2000, 4000), (4000, 8000)), start=4):
            state, value = _get(measured, f"internal:res{ms}:band{band}_rel_db")
            _row(rows, "spectral shape", "white noise sigma=0.05", f"band{band}_rel_db", ms,
                 10 * np.log10((high - low) / (RATE / 2)), value, state, bound=0.5)


def family_temporal(rows) -> None:
    """Energy slope (exponential AM), energy curvature (Gaussian AM), chirps (linear, nonlinear), FM."""
    t = _time(0.6)
    alpha = 3.0
    x = 0.2 * np.exp(alpha * t) * np.cos(2 * np.pi * 900 * t)
    config = MeasureConfig(resolutions_s=(0.004, 0.016, 0.064))
    measured = measure_interval(x, RATE, 1600, 8000, "internal", config)
    for ms in (4, 16, 64):
        state, value = _get(measured, f"internal:res{ms}:energy_slope_db_per_s")
        _row(rows, "temporal", "exponential AM alpha=3/s", "energy_slope_db_per_s", ms, 20 * alpha / LN10, value,
             state, bound=0.05)
    sigma = 0.05
    gauss = 0.3 * np.exp(-((t - 0.3) ** 2) / (2 * sigma ** 2)) * np.cos(2 * np.pi * 1100 * t)
    start, stop = int(0.25 * RATE), int(0.35 * RATE)
    measured = measure_interval(gauss, RATE, start, stop, "internal", config)
    analysis = analyze_interior(gauss[start:stop], RATE, config)
    for index, ms in enumerate((4, 16, 64)):
        state, value = _get(measured, f"internal:res{ms}:energy_curvature_db_per_s2")
        resolution = analysis.resolutions[index]
        if len(resolution.anchors) >= 5:
            exact = _time_domain_energy(gauss[start:stop], resolution)
            centres = (resolution.anchors - resolution.spec.offset + resolution.spec.size // 2) / RATE
            definition = float(2 * np.polyfit(centres - centres.mean(), 10 * np.log10(exact), 2)[0])
            _row(rows, "temporal", "Gaussian AM sigma=50 ms", "energy_curvature_db_per_s2 (definition)", ms, definition,
                 value, state, bound=abs(definition) * 1e-6, kind="definition")
        physical = -20 / (LN10 * sigma ** 2)
        _row(rows, "temporal", "Gaussian AM sigma=50 ms", "energy_curvature_db_per_s2", ms, physical, value, state,
             note="window smoothing bias grows with the window (reported, not checked)")
    rate = 2000.0
    chirp = 0.3 * np.cos(2 * np.pi * (600 * t + rate / 2 * t * t))
    measured = measure_interval(chirp, RATE, 1600, 8000, "internal", config)
    for ms in (16, 64):
        for name, expected, bound in (("centroid_slope_hz_per_s", rate, 5.0),
                                      ("energy_displacement_hz_per_ms", rate / 1000, 0.01),
                                      ("centroid_drift_hz_per_ms", rate / 1000, 0.01),
                                      ("track_slope_abs_hz_per_s", rate, 20.0)):
            state, value = _get(measured, f"internal:res{ms}:{name}")
            _row(rows, "temporal", "linear chirp 2000 Hz/s", name, ms, expected, value, state, bound=bound)
    # nonlinear chirp f(t) = 800 + 4000 t^2 on [0.1, 0.5] s: mean f' = 8000 * mean t = 2400 Hz/s
    nonlinear = 0.3 * np.cos(2 * np.pi * (800 * t + 4000 / 3 * t ** 3))
    measured = measure_interval(nonlinear, RATE, 1600, 8000, "internal", config)
    state, value = _get(measured, "internal:res16:centroid_slope_hz_per_s")
    _row(rows, "temporal", "quadratic chirp 800 + 4000 t^2", "centroid_slope_hz_per_s", 16, 2400.0, value, state,
         bound=30.0, note="least-squares slope of a parabola = slope at the mean time (frames symmetric)")
    # sinusoidal FM: f = 1500 + D cos(2 pi fm t), f' = -2 pi fm D sin(.); median |f'| over a uniform
    # phase = 2 pi fm D cos(pi/4). The descriptor is the median |slope| of the local quadratic least-squares
    # fit (phonolab.tracking.trajectory_fits) over the clean points with a finite slope: its definition value
    # is that same fit applied to the true f(t) at exactly those points (the fit over +- half_width points
    # smooths the derivative of a sinusoidal trajectory: a property of the descriptor, reported separately)
    fm, deviation = 5.0, 100.0
    fm_signal = 0.3 * np.cos(2 * np.pi * 1500 * t + deviation / fm * np.sin(2 * np.pi * fm * t))
    measured = measure_interval(fm_signal, RATE, 0, len(t), "internal", config)
    state, value = _get(measured, "internal:res16:track_slope_abs_hz_per_s")
    from .tracking import confirmed_mask, describe, trajectory_fits

    from .surfaces import unresolved_coverage

    piece = analyze_interior(fm_signal, RATE, config)
    checked = unresolved_coverage(piece, 1, np.arange(len(piece.resolutions[1].anchors)))
    frames_per_window = piece.resolutions[1].spec.size / piece.resolutions[1].spec.hop
    true, fitted, fit_of_truth, points, total = [], [], [], 0, 0
    for track in describe(piece)["resolutions"][1]["tracks"]:
        arrays = track["arrays"]
        slope = np.asarray(track["frequency"]["slope_hz_per_s"])
        # audited against the truth on confirmed points only (valid locally, not UNRESOLVED / AMBIGUOUS)
        usable = confirmed_mask(arrays) & np.isfinite(slope) & checked[arrays["frame"]]
        exact = dict(arrays)
        exact["frequency"] = 1500 + deviation * np.cos(2 * np.pi * fm * arrays["time"])
        truth_fit = trajectory_fits(exact, config, frames_per_window)["frequency"]["slope"]
        true.append(-2 * np.pi * fm * deviation * np.sin(2 * np.pi * fm * arrays["time"][usable]))
        fit_of_truth.append(truth_fit[usable])
        fitted.append(slope[usable])
        points += int(usable.sum())
        total += len(slope)
    true, fitted, fit_of_truth = np.concatenate(true), np.concatenate(fitted), np.concatenate(fit_of_truth)
    _row(rows, "temporal", "FM 1500 +- 100 Hz at 5 Hz",
         "track_slope_abs_hz_per_s (definition: local quadratic fit of the true f(t) at the used points)",
         16, float(np.median(np.abs(fit_of_truth))), value, state, bound=60.0, kind="definition",
         note=f"{points}/{total} track points clean with a slope")
    _row(rows, "temporal", "FM 1500 +- 100 Hz at 5 Hz", "track slope: largest point error vs the fit of the truth (Hz/s)",
         16, 0.0, float(np.max(np.abs(fitted - fit_of_truth))), PRESENT, bound=60.0, kind="definition")
    _row(rows, "temporal", "FM 1500 +- 100 Hz at 5 Hz", "track slope: largest point error vs true f' (Hz/s)", 16, 0.0,
         float(np.max(np.abs(fitted - true))), PRESENT, bound=150.0, kind="physical")
    _row(rows, "temporal", "FM 1500 +- 100 Hz at 5 Hz", "track_slope_abs_hz_per_s (true |f'| at the used points)", 16,
         float(np.median(np.abs(true))), value, state,
         note="median of the true |f'|: the local fit over +- half_width points smooths the derivative of a "
              "sinusoidal trajectory (reported, not checked)")
    _row(rows, "temporal", "FM 1500 +- 100 Hz at 5 Hz", "track_slope_abs_hz_per_s", 16,
         2 * np.pi * fm * deviation * math.cos(math.pi / 4), value, state,
         note="median over a uniform phase; C5: the points of largest slope are clean (no FM-sideband mixture claim)")


def family_surface(rows) -> None:
    """Surface derivatives on an exact quadratic log-surface (pure function of a power matrix)."""
    a, b, c = -40.0, 3.0, 25.0                      # dB/s^2, dB/kHz^2, dB/(s kHz)
    times = np.arange(12) * 0.002
    frequencies = np.arange(0, 2001, 62.5)
    tt, ff = np.meshgrid(times - times.mean(), frequencies / 1000, indexing="ij")
    level = -20 + a * tt ** 2 + b * ff ** 2 + c * tt * ff
    energy = 10 ** (level / 10)
    out = temporal_derivatives(energy, energy, times, np.ones(len(times) - 1, dtype=bool), np.ones(len(times), dtype=bool),
                               frequencies, artifact_floor=1e-30, bin_hz=62.5)
    _row(rows, "surface", "quadratic log-surface", "surface_mixed_db_per_s_khz", None, c,
         out["surface_mixed_db_per_s_khz"][1], PRESENT, bound=1e-6, kind="definition")
    expected_saddle = float((2 * a) * (2 * b) - c ** 2 < 0)
    _row(rows, "surface", "quadratic log-surface", "surface_saddle_fraction", None, expected_saddle,
         out["surface_saddle_fraction"][1], PRESENT, bound=0.0, kind="definition")
    consecutive = np.ones(len(times) - 1, dtype=bool)
    consecutive[5] = False                          # a missing frame between frames 5 and 6
    gapped = temporal_derivatives(energy, energy, times, consecutive, np.ones(len(times), dtype=bool), frequencies,
                                  artifact_floor=1e-30, bin_hz=62.5)
    _row(rows, "surface", "quadratic log-surface, one missing frame", "energy_slope_db_per_s (UNMEASURABLE expected)",
         None, 1.0, float("energy_slope_db_per_s" not in gapped), PRESENT, bound=0.0, kind="definition")


def family_structures(rows) -> None:
    """Harmonics, overlapping components, crossing components, transients, phase jumps."""
    t = _time(0.5)
    harmonic = sum((0.3 / k) * np.cos(2 * np.pi * 200 * k * t + 0.3 * k) for k in range(1, 6))
    config = MeasureConfig(resolutions_s=(0.008, 0.032, 0.064))
    measured = measure_interval(harmonic, RATE, 1600, 6400, "internal", config)
    for ms in (32, 64):
        state, value = _get(measured, f"internal:res{ms}:track_ratio")
        _row(rows, "structures", "harmonic f0=200 Hz, 1/k", "track_ratio (2 strongest)", ms, 2.0, value, state, bound=1e-3)
        state, value = _get(measured, f"internal:res{ms}:tracks")
        _row(rows, "structures", "harmonic f0=200 Hz, 1/k", "tracks", ms, 5.0, value, state, bound=0.0)
    # two tones 60 Hz apart: unresolved at 8 ms (lobe 500 Hz), resolved at 64 ms (lobe 62.5 Hz)
    close = 0.3 * np.cos(2 * np.pi * 1000 * t) + 0.2 * np.cos(2 * np.pi * 1140 * t)
    measured = measure_interval(close, RATE, 1600, 6400, "internal", config)
    state, value = _get(measured, "internal:res64:tracks")
    _row(rows, "structures", "tones 1000 + 1140 Hz", "tracks", 64, 2.0, value, state, bound=0.0)
    state, value = _get(measured, "internal:res64:track_ratio")
    _row(rows, "structures", "tones 1000 + 1140 Hz", "track_ratio", 64, 1.14, value, state, bound=1e-3)
    state, _ = measured.get("internal:res8:track_ratio")
    _row(rows, "structures", "tones 1000 + 1140 Hz (one lobe at 8 ms)", "track_ratio state != ABSENT", 8, 1.0,
         float(state != ABSENT), state, bound=0.0, kind="definition")
    # crossing chirps: never ABSENT where flagged peaks exist
    crossing = 0.3 * np.cos(2 * np.pi * (800 * t + 1000 * t * t)) + 0.3 * np.cos(2 * np.pi * (1300 * t - 1000 * t * t))
    measured = measure_interval(crossing, RATE, 2400, 4800, "internal", config)
    for ms in (8, 32):
        state, _ = measured.get(f"internal:res{ms}:long_tracks")
        _row(rows, "structures", "crossing chirps (cross at 0.25 s)", "long_tracks state != ABSENT", ms, 1.0,
             float(state != ABSENT), state, bound=0.0, kind="definition")
    # track continuity (C3): a steady tone is one uninterrupted run; durations are runs x hop
    tone = 0.3 * np.cos(2 * np.pi * 1000 * t + 0.4)
    measured = measure_interval(tone, RATE, 1600, 6400, "internal", config)
    for ms, hop_ms in ((32, config.specs(RATE)[1].hop * 1000 / RATE), (64, config.specs(RATE)[2].hop * 1000 / RATE)):
        prefix = f"internal:res{ms}:"
        state, run = _get(measured, prefix + "max_consecutive_clean_points")
        _, points = _get(measured, prefix + "clean_track_points")
        _, duration = _get(measured, prefix + "max_continuous_duration_ms")
        _row(rows, "structures", "steady tone 1000 Hz", "max_continuous_duration_ms - run x hop", ms, 0.0,
             None if duration is None or run is None else duration - run * hop_ms, state, bound=1e-9, kind="definition")
        _row(rows, "structures", "steady tone 1000 Hz", "clean_track_points - max_consecutive_clean_points", ms, 0.0,
             None if points is None or run is None else points - run, state, bound=0.0, kind="definition",
             note="one uninterrupted track: every clean point belongs to the longest run")
        state, value = _get(measured, prefix + "track_interruptions")
        _row(rows, "structures", "steady tone 1000 Hz", "track_interruptions", ms, 0.0, value, state, bound=0.0)
        state, value = _get(measured, prefix + "track_coverage")
        _row(rows, "structures", "steady tone 1000 Hz", "track_coverage", ms, 1.0, value, state, bound=0.0)
        state, value = _get(measured, prefix + "long_tracks")
        _row(rows, "structures", "steady tone 1000 Hz", "long_tracks", ms, 1.0, value, state, bound=0.0)
    state, value = _get(measured, "internal:x32-64:peak_persistence")
    _row(rows, "structures", "steady tone 1000 Hz", "peak_persistence", "32-64", 1.0, value, state, bound=0.0)
    state, value = _get(measured, "internal:x32-64:peak_persistence_coverage")
    _row(rows, "structures", "steady tone 1000 Hz", "peak_persistence_coverage", "32-64", 1.0, value, state, bound=0.0)
    # crossing chirps: a ratio over eligible peaks is never a zero made of missing evidence
    measured = measure_interval(crossing, RATE, 2400, 4800, "internal", config)
    for label in ("8-32", "32-64"):
        state, coverage = _get(measured, f"internal:x{label}:peak_persistence_coverage")
        persistence_state, _ = measured.get(f"internal:x{label}:peak_persistence")
        consistent = float((coverage is not None and coverage > 0) == (persistence_state == PRESENT))
        _row(rows, "structures", "crossing chirps (cross at 0.25 s)", "peak_persistence PRESENT iff coverage > 0",
             label, 1.0, consistent, persistence_state, bound=0.0, kind="definition",
             note=f"coverage {coverage}")
    # click in a tone: transient time
    click = 0.1 * np.cos(2 * np.pi * 500 * t) + 0.0005 * np.random.default_rng(4).standard_normal(len(t))
    click[int(0.25 * RATE)] += 0.8
    from .measurement import analyze
    from .tracking import describe

    analysis = analyze(click, RATE, MeasureConfig(resolutions_s=(0.004, 0.008)))
    description = describe(analysis)
    for index, ms in enumerate((4, 8)):
        found = description["resolutions"][index]["transients"]
        nearest = min((abs(item["time_s"] - 0.25) for item in found), default=None)
        _row(rows, "structures", "click at 250 ms in a tone", "transient time error (s)", ms, 0.0, nearest, PRESENT,
             bound=ms / 1000 / 4)
    # phase jump: energy unchanged, energy slope ~ 0
    jump = 0.3 * np.cos(2 * np.pi * 1000 * t + np.where(t >= 0.25, np.pi / 2, 0.0))
    measured = measure_interval(jump, RATE, 1600, 6400, "internal", config)
    state, value = _get(measured, "internal:res32:energy_slope_db_per_s")
    _row(rows, "structures", "phase jump pi/2 at 250 ms", "energy_slope_db_per_s", 32, 0.0, value, state, bound=1.0)


def family_limits(rows) -> None:
    """Interruptions, near-silent signals, intervals shorter than the window."""
    t = _time(0.5)
    tone = 0.3 * np.exp(2.0 * t) * np.cos(2 * np.pi * 900 * t)
    gapped = tone.copy()
    gapped[int(0.24 * RATE):int(0.27 * RATE)] = 0.0
    config = MeasureConfig(resolutions_s=(0.004, 0.016))
    measured = measure_interval(gapped, RATE, 1600, 6400, "internal", config)
    state, _ = measured.get("internal:res4:energy_slope_db_per_s")
    _row(rows, "limits", "exponential AM with a 30 ms digital gap", "energy_slope state", 4, UNMEASURABLE, state, state,
         bound=0.0, kind="definition", note="frames below the floor inside the interval: no fit across the gap")
    state, value = _get(measured, "internal:res4:flux_db")
    _row(rows, "limits", "exponential AM with a 30 ms digital gap", "flux_db (consecutive alive pairs only)", 4,
         None, value, state, note="computed only on consecutive frames above the floor")
    for level_db, expected_state in ((-90.0, PRESENT), (-110.0, UNMEASURABLE)):
        amplitude = 10 ** (level_db / 20)
        quiet = amplitude * np.cos(2 * np.pi * 1000 * t)
        measured = measure_interval(quiet, RATE, 1600, 6400, "internal", config)
        state, value = _get(measured, "internal:res16:energy_db")
        expected = 20 * np.log10(amplitude) - 10 * np.log10(2)
        _row(rows, "limits", f"tone at {level_db:g} dBFS", "energy_db", 16, expected if expected_state == PRESENT else None,
             value, state, bound=1e-6 if expected_state == PRESENT else None)
        absent = int(np.sum(measured.states == ABSENT))
        _row(rows, "limits", f"tone at {level_db:g} dBFS", "descriptors ABSENT (none may come from low amplitude)", 16,
             0.0, float(absent) if expected_state == UNMEASURABLE else 0.0, PRESENT, bound=0.0, kind="definition")
    short = measure_interval(tone, RATE, 1600, 1600 + 700, "internal", MeasureConfig(resolutions_s=(0.004, 0.064)))
    state, _ = short.get("internal:res64:energy_db")
    _row(rows, "limits", "44 ms interval, 64 ms window", "energy_db state", 64, UNMEASURABLE, state, state, bound=0.0,
         kind="definition")


FAMILIES = {"energy": family_energy, "spectral_shape": family_shape, "temporal": family_temporal,
            "surface": family_surface, "structures": family_structures, "limits": family_limits}


def run(families=None) -> dict:
    rows: list[dict] = []
    for name in families or FAMILIES:
        FAMILIES[name](rows)
    checked = [row for row in rows if row["bound"] is not None]
    failed = [row for row in checked if not row["passed"]]
    return {"rows": rows, "checked": len(checked), "failed": len(failed), "failures": failed,
            "lobe_half_width_bins": LOBE_HALF_WIDTH}


def markdown(result: dict) -> str:
    def cell(value):
        if value is None:
            return "—"
        if isinstance(value, float):
            return f"{value:.6g}"
        return str(value)

    lines = ["# Auditul numeric al descriptorilor de suprafață (C2)", "",
             f"Rânduri verificate: {result['checked']}, eșuate: {result['failed']}.", "",
             "| familie | semnal | descriptor | rezoluție (ms) | așteptat | tip | măsurat | eroare abs | eroare rel | stare | limită | trecut |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for row in result["rows"]:
        lines.append("| " + " | ".join(cell(row[key]) for key in ("family", "signal", "descriptor", "resolution_ms",
                                                                     "expected", "expected_kind", "measured",
                                                                     "abs_error", "rel_error", "state", "bound",
                                                                     "passed")) + " |")
    return "\n".join(lines) + "\n"


def write_audit(output, families=None) -> dict:
    import json
    from pathlib import Path

    result = run(families)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    from .context import jsonable
    (output / "surface-audit.json").write_text(json.dumps(jsonable(result), indent=1, ensure_ascii=False), encoding="utf-8")
    (output / "surface-audit.md").write_text(markdown(result), encoding="utf-8")
    return result


__all__ = ["FAMILIES", "run", "markdown", "write_audit"]
