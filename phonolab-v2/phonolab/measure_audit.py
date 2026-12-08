"""Stage C numeric audit: every descriptor measured against signals whose truth is known analytically.

Each case returns the numerical error of the descriptors it exercises (maximum and RMS where relevant),
per resolution, so that the error, not just the existence of a result, is reported. The tests
(``tests/test_stage_c.py``) assert bounds on these numbers and ``bench/measure_benchmark.py`` writes them
to ``docs/rezultate-2.1/etapa-C``.
"""

from __future__ import annotations

import math
from time import perf_counter

import numpy as np

from .measurement import LOBE_HALF_WIDTH, TRUNCATED, MeasureConfig, Peaks, analyze, reconstruction_error
from .tracking import confirmed_mask, describe, latency_report

RATE = 16000


def _time(seconds: float, rate: int = RATE) -> np.ndarray:
    return np.arange(int(round(seconds * rate))) / rate


def _interior(times: np.ndarray, start: float, stop: float, margin: float) -> np.ndarray:
    return (times >= start + margin) & (times <= stop - margin)


def _clean(track: dict) -> dict:
    arrays = track["arrays"]
    keep = confirmed_mask(arrays)       # truth comparisons: confirmed individual components only
    return {key: value[keep] for key, value in arrays.items()}


def _stats(errors: np.ndarray) -> dict:
    errors = np.abs(np.asarray(errors, dtype=np.float64))
    errors = errors[np.isfinite(errors)]
    if not len(errors):
        return {"max": None, "rms": None, "count": 0}
    return {"max": float(errors.max()), "rms": float(np.sqrt(np.mean(errors ** 2))), "count": int(len(errors))}


def _best_track(tracks: list[dict], truth, start: float, stop: float, margin: float) -> dict | None:
    """The track with most clean points within one bin-free tolerance of the truth line."""
    best, score = None, 0
    for track in tracks:
        clean = _clean(track)
        inside = _interior(clean["time"], start, stop, margin)
        if not inside.any():
            continue
        close = np.abs(clean["frequency"][inside] - truth(clean["time"][inside])) < 20.0
        if close.sum() > score:
            best, score = track, int(close.sum())
    return best


def _margin(size: int, rate: int = RATE) -> float:
    return size / rate


# ----------------------------------------------------------------------------------------- cases

def case_constant(config: MeasureConfig) -> dict:
    t = _time(0.5)
    components = [(440.0, 0.3, 0.4), (1234.5, 0.1, -1.1), (3001.7, 0.03, 2.0)]
    x = sum(a * np.cos(2 * np.pi * f * t + p) for f, a, p in components)
    analysis = analyze(x, RATE, config)
    described = describe(analysis)
    out = {}
    for resolution, result in zip(analysis.resolutions, described["resolutions"]):
        size = resolution.spec.size
        margin = _margin(size)
        rows = {"tracks_with_clean_points": sum(1 for track in result["tracks"] if track["clean_points"] >= 10)}
        for frequency, amplitude, phase in components:
            track = _best_track(result["tracks"], lambda tt, f=frequency: f + 0 * tt, 0, 0.5, margin)
            if track is None:
                rows[f"{frequency}"] = {"found": False}
                continue
            clean = _clean(track)
            inside = _interior(clean["time"], 0, 0.5, margin)
            phase_truth = 2 * np.pi * frequency * clean["frame_time"][inside] + phase
            rows[f"{frequency}"] = {
                "found": True,
                "frequency_hz": _stats(clean["frequency"][inside] - frequency),
                "amplitude_relative": _stats(clean["amplitude"][inside] / amplitude - 1),
                "phase_rad": _stats(np.angle(np.exp(1j * (clean["phase"][inside] - phase_truth)))),
                "coverage": float(inside.sum() / max(1, np.sum(_interior(resolution.times, 0, 0.5, margin)))),
            }
        out[size] = rows
    return out


def case_chirps(config: MeasureConfig) -> dict:
    t = _time(0.6)
    lines = {"up": (400.0, 3000.0, 0.3), "down": (3500.0, -2500.0, 0.2)}
    x = sum(a * np.cos(2 * np.pi * (f0 * t + 0.5 * c * t ** 2)) for f0, c, a in lines.values())
    analysis = analyze(x, RATE, config)
    described = describe(analysis)
    out = {}
    for resolution, result in zip(analysis.resolutions, described["resolutions"]):
        margin = _margin(resolution.spec.size) + 0.01
        rows = {}
        for name, (f0, c, a) in lines.items():
            track = _best_track(result["tracks"], lambda tt, f0=f0, c=c: f0 + c * tt, 0, 0.6, margin)
            if track is None:
                rows[name] = {"found": False}
                continue
            arrays = track["arrays"]
            keep = confirmed_mask(arrays) & _interior(arrays["time"], 0, 0.6, margin)
            slope = track["frequency"]["slope_hz_per_s"][keep]
            rows[name] = {"found": True,
                          "frequency_hz": _stats(arrays["frequency"][keep] - (f0 + c * arrays["time"][keep])),
                          "slope_hz_per_s": _stats(slope - c),
                          "amplitude_relative": _stats(arrays["amplitude"][keep] / a - 1)}
        out[resolution.spec.size] = rows
    return out


def case_curvature(config: MeasureConfig) -> dict:
    t = _time(0.6)
    # quadratic (constant curvature) and sinusoidal (known curvature and inflections)
    q0, q1, q2 = 700.0, 800.0, 2500.0       # f = q0 + q1 t + q2 t^2 -> f'' = 2 q2
    s0, s1, s2 = 2500.0, 250.0, 3.0         # f = s0 + s1 sin(2 pi s2 t)
    phase_q = 2 * np.pi * (q0 * t + q1 * t ** 2 / 2 + q2 * t ** 3 / 3)
    phase_s = 2 * np.pi * (s0 * t - s1 / (2 * np.pi * s2) * (np.cos(2 * np.pi * s2 * t) - 1))
    x = 0.3 * np.cos(phase_q) + 0.2 * np.cos(phase_s)
    analysis = analyze(x, RATE, config)
    described = describe(analysis)
    truths = {
        "quadratic": (lambda tt: q0 + q1 * tt + q2 * tt ** 2, lambda tt: q1 + 2 * q2 * tt, lambda tt: 2 * q2 + 0 * tt, []),
        "sinusoidal": (lambda tt: s0 + s1 * np.sin(2 * np.pi * s2 * tt),
                       lambda tt: s1 * 2 * np.pi * s2 * np.cos(2 * np.pi * s2 * tt),
                       lambda tt: -s1 * (2 * np.pi * s2) ** 2 * np.sin(2 * np.pi * s2 * tt),
                       [k / (2 * s2) for k in range(1, 4)]),
    }
    out = {}
    for resolution, result in zip(analysis.resolutions, described["resolutions"]):
        margin = _margin(resolution.spec.size) + 0.01
        rows = {}
        for name, (value, slope, curvature, inflections) in truths.items():
            track = _best_track(result["tracks"], value, 0, 0.6, margin)
            if track is None:
                rows[name] = {"found": False}
                continue
            arrays = track["arrays"]
            keep = confirmed_mask(arrays) & _interior(arrays["time"], 0, 0.6, margin)
            tt = arrays["time"][keep]
            found = [time for time in track["frequency_inflections"] if margin < time < 0.6 - margin]
            expected = [time for time in inflections if margin < time < 0.6 - margin]
            matched = [min(abs(time - truth) for time in found) for truth in expected] if found else []
            rows[name] = {"found": True,
                          "frequency_hz": _stats(arrays["frequency"][keep] - value(tt)),
                          "slope_hz_per_s": _stats(track["frequency"]["slope_hz_per_s"][keep] - slope(tt)),
                          "curvature_hz_per_s2": _stats(track["frequency"]["curvature_hz_per_s2"][keep] - curvature(tt)),
                          "curvature_scale": float(np.max(np.abs(curvature(tt)))) if len(tt) else None,
                          "inflections_expected": len(expected), "inflections_found": len(found),
                          "inflection_time_s": _stats(np.asarray(matched)) if matched else None}
        out[resolution.spec.size] = rows
    return out


def case_amplitude(config: MeasureConfig) -> dict:
    t = _time(0.6)
    modulated = 0.2 * (1 + 0.5 * np.sin(2 * np.pi * 4 * t))
    decay_rate = 5.0
    decaying = 0.3 * np.exp(-decay_rate * t)
    x = modulated * np.cos(2 * np.pi * 900 * t) + decaying * np.cos(2 * np.pi * 2600 * t)
    analysis = analyze(x, RATE, config)
    described = describe(analysis)
    out = {}
    for resolution, result in zip(analysis.resolutions, described["resolutions"]):
        margin = _margin(resolution.spec.size) + 0.01
        rows = {}
        for name, frequency, truth, slope_db in (
                ("sin_modulated", 900.0, lambda tt: 0.2 * (1 + 0.5 * np.sin(2 * np.pi * 4 * tt)),
                 lambda tt: 20 / math.log(10) * (0.5 * 2 * np.pi * 4 * np.cos(2 * np.pi * 4 * tt))
                 / (1 + 0.5 * np.sin(2 * np.pi * 4 * tt))),
                ("exponential_decay", 2600.0, lambda tt: 0.3 * np.exp(-decay_rate * tt),
                 lambda tt: -decay_rate * 20 / math.log(10) + 0 * tt)):
            track = _best_track(result["tracks"], lambda tt, f=frequency: f + 0 * tt, 0, 0.6, margin)
            if track is None:
                rows[name] = {"found": False}
                continue
            arrays = track["arrays"]
            keep = confirmed_mask(arrays) & _interior(arrays["time"], 0, 0.6, margin)
            tt = arrays["frame_time"][keep]
            rows[name] = {"found": True,
                          "amplitude_relative": _stats(arrays["amplitude"][keep] / truth(tt) - 1),
                          "amplitude_slope_db_per_s": _stats(track["amplitude"]["slope_db_per_s"][keep] - slope_db(arrays["time"][keep]))}
        out[resolution.spec.size] = rows
    return out


def case_onsets(config: MeasureConfig) -> dict:
    t = _time(0.6)
    spans = [(700.0, 0.10, 0.30, 0.3), (1500.0, 0.2037, 0.4512, 0.2), (2900.0, 0.25, 0.55, 0.1)]
    x = sum(np.where((t >= start) & (t < stop), a * np.cos(2 * np.pi * f * t), 0.0) for f, start, stop, a in spans)
    analysis = analyze(x, RATE, config)
    described = describe(analysis)
    out = {}
    for resolution, result in zip(analysis.resolutions, described["resolutions"]):
        rows, onsets = {}, []
        for frequency, start, stop, _ in spans:
            track = _best_track(result["tracks"], lambda tt, f=frequency: f + 0 * tt, start, stop, 0.0)
            if track is None:
                rows[f"{frequency}"] = {"found": False}
                continue
            onsets.append((track["onset_s"], frequency))
            rows[f"{frequency}"] = {"found": True, "onset_error_s": track["onset_s"] - start,
                                    "offset_error_s": track["offset_s"] - stop,
                                    "duration_error_s": track["duration_s"] - (stop - start)}
        order = [frequency for _, frequency in sorted(onsets)]
        rows["order_correct"] = order == [f for f, *_ in spans]
        out[resolution.spec.size] = rows
    return out


def case_crossing(config: MeasureConfig) -> dict:
    t = _time(0.6)
    up = lambda tt: 500 + 2000 * tt  # noqa: E731
    down = lambda tt: 1700 - 2000 * tt  # noqa: E731
    x = 0.5 * np.cos(2 * np.pi * (500 * t + 1000 * t ** 2)) + 0.35 * np.cos(2 * np.pi * (1700 * t - 1000 * t ** 2))
    analysis = analyze(x, RATE, config)
    described = describe(analysis)
    out = {}
    for resolution, result in zip(analysis.resolutions, described["resolutions"]):
        switched, spans, errors = 0, [], []
        for track in result["tracks"]:
            clean = _clean(track)
            if len(clean["time"]) < 5:
                continue
            distance_up = np.abs(clean["frequency"] - up(clean["time"]))
            distance_down = np.abs(clean["frequency"] - down(clean["time"]))
            own = distance_up if np.median(distance_up) < np.median(distance_down) else distance_down
            other = distance_down if own is distance_up else distance_up
            switched += int(np.any(other < own))   # a point closer to the other line: identity changed
            errors.append(own)
            spans.append((float(clean["time"].min()), float(clean["time"].max())))
        crossing = 0.3
        continuous = sum(1 for start, stop in spans if start < crossing - 0.05 and stop > crossing + 0.05)
        out[resolution.spec.size] = {"tracks": len(spans), "tracks_switching_identity": switched,
                                     "tracks_through_crossing": continuous,
                                     "frequency_hz": _stats(np.concatenate(errors)) if errors else None}
    out["unresolved_points"] = described["unresolved_points"]
    return out


def case_noise_and_transients(config: MeasureConfig) -> dict:
    rng = np.random.default_rng(12)
    t = _time(0.6)
    out = {}
    # click (one sample) and an exponentially decaying noise burst
    click_sample = int(0.3123 * RATE)
    x = np.zeros(len(t))
    x[click_sample] = 0.8
    burst_start = 0.15
    burst = (t >= burst_start) * np.exp(-(t - burst_start) * 40) * 0.2 * rng.standard_normal(len(t))
    analysis = analyze(x + burst + 1e-5 * rng.standard_normal(len(t)), RATE, config)
    described = describe(analysis)
    rows = {}
    for result in described["resolutions"]:
        events = result["transients"]
        click = [event for event in events if abs(event["time_s"] - click_sample / RATE) < 0.01]
        onset = [event for event in events if abs(event["time_s"] - burst_start) < 0.01]
        rows[result["size"]] = {"transients": len(events),
                                "click_time_error_s": click[0]["time_s"] - click_sample / RATE if click else None,
                                "burst_onset_error_s": onset[0]["time_s"] - burst_start if onset else None,
                                "burst_energy_slope_db_per_s": onset[0]["energy_slope_db_per_s"] if onset else None,
                                "burst_energy_slope_truth_db_per_s": -40 * 20 / math.log(10),
                                "clean_tracks_10_points": sum(1 for track in result["tracks"] if track["clean_points"] >= 10)}
    out["click_and_burst"] = rows
    # a sinusoid in white noise at several SNRs: frequency error and spurious tracks
    for snr in (30, 20, 10):
        sigma = 0.3 / math.sqrt(2) / 10 ** (snr / 20)
        x = 0.3 * np.cos(2 * np.pi * 1100 * t) + sigma * rng.standard_normal(len(t))
        analysis = analyze(x, RATE, config)
        described = describe(analysis)
        rows = {}
        for resolution, result in zip(analysis.resolutions, described["resolutions"]):
            margin = _margin(resolution.spec.size)
            track = _best_track(result["tracks"], lambda tt: 1100 + 0 * tt, 0, 0.6, margin)
            clean = _clean(track) if track else None
            inside = _interior(clean["time"], 0, 0.6, margin) if clean else None
            others = sum(1 for item in result["tracks"] if item is not track and item["clean_points"] >= 10)
            rows[resolution.spec.size] = {
                "frequency_hz": _stats(clean["frequency"][inside] - 1100) if clean else None,
                "coverage": float(inside.sum() / max(1, np.sum(_interior(resolution.times, 0, 0.6, margin)))) if clean else 0.0,
                "spurious_tracks_10_points": others}
        out[f"sinusoid_snr_{snr}db"] = rows
    # noise only: no component should be reported as a long clean track
    analysis = analyze(0.05 * rng.standard_normal(len(t)), RATE, config)
    described = describe(analysis)
    out["noise_only"] = {result["size"]: {"clean_tracks_10_points": sum(1 for track in result["tracks"]
                                                                        if track["clean_points"] >= 10),
                                          "clean_tracks_30_points": sum(1 for track in result["tracks"]
                                                                        if track["clean_points"] >= 30)}
                         for result in described["resolutions"]}
    return out


def case_near_zero(config: MeasureConfig) -> dict:
    t = _time(0.5)
    out = {}
    for dbfs in (-120, -90, -80, -60):
        amplitude = 10 ** (dbfs / 20)
        analysis = analyze(amplitude * np.cos(2 * np.pi * 1000 * t), RATE, config)
        described = describe(analysis)
        rows = {}
        for resolution, result in zip(analysis.resolutions, described["resolutions"]):
            points = sum(track["clean_points"] for track in result["tracks"])
            track = _best_track(result["tracks"], lambda tt: 1000 + 0 * tt, 0, 0.5, _margin(resolution.spec.size))
            clean = _clean(track) if track else None
            rows[resolution.spec.size] = {"clean_points": points,
                                          "frequency_hz": _stats(clean["frequency"] - 1000) if clean else None,
                                          "amplitude_relative": _stats(clean["amplitude"] / amplitude - 1) if clean else None}
        out[f"{dbfs}dbfs"] = rows
    # fade to exact zero: no point may be reported after the amplitude falls under the floor
    fade = np.clip((0.4 - t) / 0.3, 0, 1) * 0.3
    analysis = analyze(fade * np.cos(2 * np.pi * 1300 * t), RATE, config)
    described = describe(analysis)
    rows = {}
    for resolution, result in zip(analysis.resolutions, described["resolutions"]):
        last = max((float(np.max(track["arrays"]["frame_time"])) for track in result["tracks"]), default=None)
        rows[resolution.spec.size] = {"last_point_s": last,
                                      "signal_zero_from_s": 0.4,
                                      "points_after_zero_beyond_window": int(sum(
                                          np.sum(track["arrays"]["frame_time"] > 0.4 + resolution.spec.size / RATE / 2)
                                          for track in result["tracks"]))}
    out["fade_to_zero"] = rows
    return out


def case_phase(config: MeasureConfig) -> dict:
    t = _time(0.5)
    jump_time, jump = 0.2503, np.pi / 2
    x = 0.3 * np.cos(2 * np.pi * 1000 * t + np.where(t >= jump_time, jump, 0.0))
    analysis = analyze(x, RATE, config)
    described = describe(analysis)
    out = {}
    for resolution, result in zip(analysis.resolutions, described["resolutions"]):
        jumps = [item for track in result["tracks"] for item in track["phase_jumps"]]
        main = [item for item in jumps if abs(item["time_s"] - jump_time) < resolution.spec.size / RATE + 0.005]
        spurious = len(jumps) - len(main)
        if main:
            detected = max(main, key=lambda item: abs(item["radians"]))
            # analytic bound on the error: a bracketing point whose window holds a fraction m of its weight
            # on the other side of the jump has its phase moved by at most asin(m |exp(iJ) - 1|)
            window = np.asarray(resolution.window, dtype=np.float64)
            masses = []
            for point_s, after in ((detected["after_s"], True), (detected["before_s"], False)):
                start = int(round(point_s * RATE)) - resolution.spec.offset
                times = (start + np.arange(len(window))) / RATE
                side = times >= jump_time if after else times < jump_time
                masses.append(float(np.sum(window[side]) / np.sum(window)))
            bound = float(sum(np.arcsin(min(1.0, m * 2 * abs(np.sin(jump / 2)))) for m in masses))
            out[resolution.spec.size] = {"detected": True, "magnitude_error_rad": detected["radians"] - jump,
                                         "window_mass_across_jump": masses, "error_bound_rad": bound,
                                         "bracket_s": [detected["after_s"], detected["before_s"]],
                                         "jump_inside_bracket": detected["after_s"] <= jump_time <= detected["before_s"],
                                         "spurious_jumps": spurious}
        else:
            out[resolution.spec.size] = {"detected": False, "spurious_jumps": spurious}
    return out


def case_multiresolution(config: MeasureConfig) -> dict:
    """The same stationary component and chirp measured at every resolution."""
    t = _time(0.5)
    x = 0.3 * np.cos(2 * np.pi * 1500.3 * t) + 0.2 * np.cos(2 * np.pi * (3000 * t + 0.5 * 1200 * t ** 2))
    analysis = analyze(x, RATE, config)
    described = describe(analysis)
    common = analysis.common_anchors
    estimates = {}
    for resolution, result in zip(analysis.resolutions, described["resolutions"]):
        track = _best_track(result["tracks"], lambda tt: 1500.3 + 0 * tt, 0, 0.5, 0.07)
        chirp = _best_track(result["tracks"], lambda tt: 3000 + 1200 * tt, 0, 0.5, 0.07)
        estimates[resolution.spec.size] = {
            "stationary_frequency_hz": float(np.median(_clean(track)["frequency"])) if track else None,
            "stationary_amplitude": float(np.median(_clean(track)["amplitude"])) if track else None,
            "chirp_slope_hz_per_s": float(np.nanmedian(chirp["frequency"]["slope_hz_per_s"])) if chirp else None}
    values = [item["stationary_frequency_hz"] for item in estimates.values() if item["stationary_frequency_hz"]]
    slopes = [item["chirp_slope_hz_per_s"] for item in estimates.values() if item["chirp_slope_hz_per_s"]]
    amplitudes = [item["stationary_amplitude"] for item in estimates.values() if item["stationary_amplitude"]]
    return {"per_resolution": estimates, "common_anchors": int(len(common)),
            "synchronized_grid_hop_s": analysis.base_hop / RATE,
            "stationary_frequency_spread_hz": float(np.ptp(values)) if values else None,
            "stationary_amplitude_spread_relative": float(np.ptp(amplitudes) / 0.3) if amplitudes else None,
            "chirp_slope_spread_hz_per_s": float(np.ptp(slopes)) if slopes else None}


def case_regions(config: MeasureConfig) -> dict:
    from scipy.signal import butter, sosfiltfilt

    rng = np.random.default_rng(3)
    t = _time(0.6)
    from scipy.signal import sosfreqz

    sos = butter(8, [2000, 4000], btype="bandpass", fs=RATE, output="sos")
    band = sosfiltfilt(sos, rng.standard_normal(len(t)))
    # true half-power edges of the forward-backward filter (|H|^4 = 1/2)
    grid, response = sosfreqz(sos, worN=64001, fs=RATE)
    passing = grid[np.abs(response) ** 4 >= 0.5]
    true_low, true_high = float(passing.min()), float(passing.max())
    band = 0.1 * band / np.std(band) * ((t >= 0.2) & (t < 0.45))
    analysis = analyze(band + 1e-5 * rng.standard_normal(len(t)), RATE, config)
    described = describe(analysis)
    out = {}
    for result in described["resolutions"]:
        tracks = sorted(result["regions"], key=lambda item: -item["frames"])
        if not tracks:
            out[result["size"]] = {"found": False}
            continue
        main = tracks[0]
        out[result["size"]] = {"found": True,
                               "half_power_low_hz_error": main["half_power_low_hz"] - true_low,
                               "half_power_high_hz_error": main["half_power_high_hz"] - true_high,
                               "detection_low_hz": main["low_hz"], "detection_high_hz": main["high_hz"],
                               "onset_error_s": main["onset_s"] - 0.2, "offset_error_s": main["offset_s"] - 0.45,
                               "centroid_hz": main["centroid_hz"], "flatness": main["flatness"],
                               "other_region_tracks": len(tracks) - 1}
    return out


def case_harmonics(config: MeasureConfig) -> dict:
    """24 harmonics of 140 Hz (1/k amplitudes): resolved only where the spacing exceeds the main lobe."""
    t = _time(0.6)
    f0, count = 140.0, 24
    x = sum((0.3 / k) * np.cos(2 * np.pi * k * f0 * t + 0.1 * k) for k in range(1, count + 1))
    analysis = analyze(x, RATE, config)
    described = describe(analysis)
    # The cross-resolution check (UNRESOLVED) needs the longer windows to lie inside the record; closer to
    # the edges than the longest window it has no evidence, so off-harmonic points there are counted apart.
    verifiable = _margin(max(resolution.spec.size for resolution in analysis.resolutions))
    out = {}
    for resolution, result in zip(analysis.resolutions, described["resolutions"]):
        margin = max(_margin(resolution.spec.size), verifiable)
        lobe_hz = LOBE_HALF_WIDTH[resolution.spec.window] * resolution.bin_hz
        frames = np.sum(_interior(resolution.times, 0, 0.6, margin))
        covered, errors, amplitude_errors, wrong, edge_wrong = 0, [], [], 0, 0
        for track in result["tracks"]:
            clean = _clean(track)
            inside = _interior(clean["time"], 0, 0.6, margin)
            near_edge = _interior(clean["time"], 0, 0.6, _margin(resolution.spec.size)) & ~inside
            edge_wrong += int(np.sum(np.abs(clean["frequency"][near_edge] / f0
                                            - np.rint(clean["frequency"][near_edge] / f0)) * f0 > 1.0))
            k = np.rint(clean["frequency"][inside] / f0)
            error = clean["frequency"][inside] - k * f0
            wrong += int(np.sum(np.abs(error) > 1.0))      # a clean point that is not on a harmonic
            errors.append(error)
            amplitude_errors.append(clean["amplitude"][inside] / (0.3 / np.maximum(k, 1)) - 1)
            if inside.sum() >= 0.9 * frames:
                covered += 1
        out[resolution.spec.size] = {"spacing_over_lobe": f0 / lobe_hz, "harmonics_tracked_90pct": covered,
                                     "clean_points_off_harmonics": wrong,
                                     "edge_points_off_harmonics_unverifiable": edge_wrong,
                                     "verifiable_margin_s": margin,
                                     "frequency_hz": _stats(np.concatenate(errors)) if errors else None,
                                     "amplitude_relative": _stats(np.concatenate(amplitude_errors)) if errors else None}
    return out


def case_reconstruction(config: MeasureConfig) -> dict:
    rng = np.random.default_rng(5)
    x = rng.standard_normal(RATE // 2) * 0.3
    analysis = analyze(x, RATE, config)
    return {"max_abs_error": reconstruction_error(analysis, x)}


def _causal_signal(seconds: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = _time(seconds)
    x = (0.4 * np.cos(2 * np.pi * (600 * t + 0.5 * 1500 * t ** 2)) + 0.2 * np.where(t > 0.2, np.cos(2 * np.pi * 2100 * t), 0)
         + 0.15 * np.cos(2 * np.pi * 3300 * t) * np.exp(-3 * t) + 0.003 * rng.standard_normal(len(t)))
    x[int(0.35 * RATE)] += 0.5
    return x


def _stream(x: np.ndarray, config: MeasureConfig, history: str, seed: int):
    from .causal import StreamAnalyzer, assemble

    rng = np.random.default_rng(seed)
    stream = StreamAnalyzer(RATE, config, history=history)
    position, chunks, records, peak_retained = 0, 0, [], 0
    while position < len(x):
        size = int(rng.integers(1, 700))
        stream.push(x[position:position + size])
        position += size
        chunks += 1
        if history == "bounded":
            records += stream.drain()
            peak_retained = max(peak_retained, sum(row["track_points"] + row["final_columns"] + row["rows"]
                                                   for row in stream.retained()["resolutions"]))
    stream.finish()
    if history == "bounded":
        records += stream.drain()
        return stream, assemble(records, stream.causal), chunks, peak_retained
    return stream, stream.describe(), chunks, peak_retained


def case_streaming(config: MeasureConfig) -> dict:
    """Offline causal analysis versus streaming (random chunks, full and bounded history): peaks, tracks,
    reliability flags, every causal descriptor, relations, transients and regions; and the prefix test
    (two signals with the same past give identical results wherever ``available_s`` precedes the first
    difference)."""
    from dataclasses import replace

    from .causal import available_before, compare_descriptions

    causal = replace(config, alignment="causal")
    x = _causal_signal(0.5, 1)
    analysis = analyze(x, RATE, causal)
    offline = describe(analysis)
    out = {"tracks_with_clean_points": {str(result["size"]): sum(1 for track in result["tracks"] if track["clean_points"])
                                        for result in offline["resolutions"]},
           "relations": sum(len(result["relations"]) for result in offline["resolutions"]),
           "transients": sum(len(result["transients"]) for result in offline["resolutions"]),
           "regions": sum(len(result["regions"]) for result in offline["resolutions"]),
           "unresolved_points": offline["unresolved_points"]}
    for history in ("full", "bounded"):
        stream, described, chunks, retained = _stream(x, causal, history, 1)
        comparison = compare_descriptions(offline, described)
        out[history] = {"chunks": chunks, "max_abs_difference": comparison["max_abs_difference"],
                        "values_compared": comparison["values"], "identical_structure": comparison["identical_structure"],
                        "mismatches": comparison["mismatches"][:10], "peak_retained_rows_and_points": retained}
        if history == "full":
            peaks = {}
            for index, resolution in enumerate(analysis.resolutions):
                a, b = resolution.peaks(), stream.all_peaks(index)
                same = len(a) == len(b)
                difference = 0.0
                if same:
                    for name in Peaks.FIELDS:
                        u, v = np.asarray(getattr(a, name), np.float64), np.asarray(getattr(b, name), np.float64)
                        same &= bool(np.array_equal(np.isnan(u), np.isnan(v)))
                        both = np.isfinite(u) & np.isfinite(v)
                        if both.any():
                            difference = max(difference, float(np.max(np.abs(u[both] - v[both]))))
                peaks[str(resolution.spec.size)] = {"peaks": len(a), "same_count_and_nan": same, "max_abs_difference": difference}
            out["peaks"] = peaks
    # prefix: same past, different future
    cut = int(0.3 * RATE)
    y = x.copy()
    y[cut:] = _causal_signal(0.5, 7)[cut:] * 0.7
    a = available_before(offline, cut / RATE)
    b = available_before(describe(analyze(y, RATE, causal)), cut / RATE)
    comparison = compare_descriptions(a, b)
    out["prefix"] = {"cut_s": cut / RATE, "max_abs_difference": comparison["max_abs_difference"],
                     "identical_structure": comparison["identical_structure"], "mismatches": comparison["mismatches"][:10],
                     "points_compared": int(sum(len(track["arrays"]["frame"]) for result in a["resolutions"]
                                                for track in result["tracks"].values())),
                     "items_compared": comparison["values"]}
    return out


def case_truncation(config: MeasureConfig) -> dict:
    t = _time(0.3)
    analysis = analyze(0.3 * np.cos(2 * np.pi * 1000 * t), RATE, config)
    out = {}
    for resolution in analysis.resolutions:
        flags = resolution.flags
        edge = (resolution.starts < 1) | (resolution.starts + resolution.spec.size > resolution.length)
        out[resolution.spec.size] = {"edge_frames": int(edge.sum()),
                                     "edge_frames_flagged": int(np.all((flags[edge] & TRUNCATED) != 0, axis=1).sum())}
    return out


def case_surfaces(config: MeasureConfig) -> dict:
    """Closed-form window transform, Parseval energy across resolutions, physical-time alignment of causal
    resolutions, chirp gradients and the explicit states of the surface descriptors."""
    from .fourier import WindowSpec, window_values
    from .measurement import COSINE_WINDOWS, window_response
    from .surfaces import ABSENT, PRESENT, UNMEASURABLE, frame_centres, measure_interval

    rng = np.random.default_rng(5)
    closed = 0.0
    for name in COSINE_WINDOWS:
        for size in (8, 64, 1024, 3840):
            values = window_values(WindowSpec(size, 1, name))
            offsets = rng.uniform(-12, 12, 2000) * RATE / size
            closed = max(closed, float(np.max(np.abs(window_response(values, RATE, offsets)
                                                     - window_response(values, RATE, offsets, cosine=name))) / values.sum()))
    t = _time(0.6)
    tones = 0.3 * np.cos(2 * np.pi * 440 * t) + 0.2 * np.cos(2 * np.pi * 1320 * t)
    expected = 10 * np.log10(0.3 ** 2 / 2 + 0.2 ** 2 / 2)
    surface_config = MeasureConfig(resolutions_s=(0.008, 0.016, 0.032, 0.064), window=config.window)

    def measured(x, start_s, end_s, mode, cfg):
        item = measure_interval(x, RATE, int(round(start_s * RATE)), int(round(end_s * RATE)), mode, cfg)
        return item.names, item.values, item.states

    names, values, states = measured(tones, 0.2, 0.4, "internal", surface_config)
    energy = [abs(values[names.index(f"internal:res{ms}:energy_db")] - expected) for ms in (8, 16, 32, 64)]
    chirp = 0.3 * np.cos(2 * np.pi * (500 * t + 1000 * t * t))
    names_c, values_c, _ = measured(chirp, 0.1, 0.5, "internal", MeasureConfig(resolutions_s=(0.016,), window=config.window))
    click = 1e-4 * rng.standard_normal(len(t))
    click[int(0.3 * RATE)] += 1.0
    causal = analyze(click, RATE, MeasureConfig(alignment="causal", resolutions_s=(0.004, 0.016, 0.064)))
    centres = [frame_centres(r)[int(np.argmax(r.power.sum(axis=1)))] for r in causal.resolutions]
    short = measured(tones, 0.1, 0.12, "internal", surface_config)
    names_s, _, states_s = measured(np.concatenate([tones[:4000], np.zeros(4000)]), 0.3, 0.45, "internal", surface_config)
    names_n, _, states_n = measured(0.1 * rng.standard_normal(8000), 0.05, 0.45, "internal", surface_config)
    return {"closed_form_window_max_relative_error": closed,
            "energy_error_db": max(energy),
            "chirp_centroid_slope_error_hz_per_s": abs(values_c[names_c.index("internal:res16:centroid_slope_hz_per_s")] - 2000),
            "chirp_displacement_error_hz_per_ms": abs(values_c[names_c.index("internal:res16:energy_displacement_hz_per_ms")] - 2.0),
            "causal_centre_spread_s": float(max(centres) - min(centres)),
            "causal_hop_s": causal.resolutions[0].spec.hop / RATE,
            "short_interval_64ms_unmeasurable": bool(all(state == UNMEASURABLE for name, state in zip(short[0], short[2])
                                                         if name.startswith("internal:res64:"))),
            "silence_centroid_unmeasurable": bool(states_s[names_s.index("internal:res16:centroid_hz")] == UNMEASURABLE),
            "noise_long_tracks_absent": bool(states_n[names_n.index("internal:res16:long_tracks")] == ABSENT),
            "noise_energy_present": bool(states_n[names_n.index("internal:res16:energy_db")] == PRESENT)}


CASES = {
    "constant_frequencies": case_constant, "linear_chirps": case_chirps, "nonlinear_curvature": case_curvature,
    "amplitude_functions": case_amplitude, "appear_disappear": case_onsets, "crossing": case_crossing,
    "transients_and_noise": case_noise_and_transients, "near_zero_amplitude": case_near_zero,
    "phase_change": case_phase, "multiresolution": case_multiresolution, "harmonic_complex": case_harmonics, "distributed_regions": case_regions,
    "reconstruction": case_reconstruction, "streaming_equivalence": case_streaming, "edge_frames": case_truncation,
    "surfaces": case_surfaces,
}


def run_audit(config: MeasureConfig | None = None, cases=None) -> dict:
    config = config or MeasureConfig()
    results, timings = {}, {}
    for name in cases or CASES:
        started = perf_counter()
        results[name] = CASES[name](config)
        timings[name] = perf_counter() - started
    t = _time(1.0)
    x = 0.3 * np.cos(2 * np.pi * 1000 * t) + 0.01 * np.random.default_rng(0).standard_normal(len(t))
    started = perf_counter()
    analysis = analyze(x, RATE, config)
    analysis_seconds = perf_counter() - started
    started = perf_counter()
    describe(analysis)
    describe_seconds = perf_counter() - started
    return {"config": config.to_dict(), "key": config.key(), "results": results, "case_seconds": timings,
            "per_second_of_audio": {"analysis_s": analysis_seconds, "describe_s": describe_seconds,
                                    "per_resolution_s": {str(size): value for size, value in analysis.timings.items()}},
            "latency": latency_report(config, RATE, {size: value for size, value in analysis.timings.items()})}


# ----------------------------------------------------------------------------------------- report

def _max(row, key):
    value = row.get(key) if isinstance(row, dict) else None
    if isinstance(value, dict):
        return value.get("max")
    return value


def checks(results: dict) -> list[dict]:
    """The documented error bounds (the same as tests/test_stage_c.py) evaluated on an audit result."""
    out = []

    def check(name, value, bound, relation="<"):
        passed = value is not None and np.isfinite(value) and (value < bound if relation == "<" else value == bound)
        out.append({"check": name, "value": None if value is None else float(value), "bound": bound,
                    "relation": relation, "passed": bool(passed)})

    sizes = (64, 128, 256, 512, 1024)
    if "reconstruction" in results:
        check("reconstruction max |x - istft(X)|", max(results["reconstruction"]["max_abs_error"].values()), 1e-14)
    if "constant_frequencies" in results:
        bounds = {64: 1.0, 128: 0.2, 256: 0.01, 512: 0.005, 1024: 0.001}
        for size in sizes:
            rows = [row for name, row in results["constant_frequencies"][size].items()
                    if name != "tracks_with_clean_points" and row["found"]]
            check(f"constant {size}: frequency max error (Hz)", max(_max(row, "frequency_hz") for row in rows), bounds[size])
            check(f"constant {size}: amplitude max relative error", max(_max(row, "amplitude_relative") for row in rows), 5e-4)
            check(f"constant {size}: phase max error (rad)", max(_max(row, "phase_rad") for row in rows), 2e-4)
    if "linear_chirps" in results:
        slope = {64: 40.0, 128: 30.0, 256: 10.0, 512: 10.0, 1024: 5.0}
        for size in sizes:
            rows = list(results["linear_chirps"][size].values())
            check(f"chirp {size}: frequency max error (Hz)", max(_max(row, "frequency_hz") for row in rows),
                  0.3 if size == 64 else 0.15)
            check(f"chirp {size}: slope max error (Hz/s)", max(_max(row, "slope_hz_per_s") for row in rows), slope[size])
            check(f"chirp {size}: amplitude max relative error", max(_max(row, "amplitude_relative") for row in rows), 3e-3)
    if "nonlinear_curvature" in results:
        for size, bound in ((256, 600.0), (512, 30.0), (1024, 5.0)):
            check(f"quadratic {size}: curvature max error (Hz/s2, truth 5000)",
                  _max(results["nonlinear_curvature"][size]["quadratic"], "curvature_hz_per_s2"), bound)
        row = results["nonlinear_curvature"][256]["sinusoidal"]
        check("sinusoidal 256: inflections found (3 expected)", row["inflections_found"], 3, "==")
        check("sinusoidal 256: inflection time max error (s)", _max(row, "inflection_time_s"), 1e-3)
    if "amplitude_functions" in results:
        for size in sizes:
            row = results["amplitude_functions"][size]["exponential_decay"]
            check(f"exponential decay {size}: amplitude max relative error", _max(row, "amplitude_relative"), 2e-3)
            if size >= 128:
                check(f"exponential decay {size}: slope max error (dB/s, truth -43.4)",
                      _max(row, "amplitude_slope_db_per_s"), 0.05 * 43.43)
    if "appear_disappear" in results:
        for size in sizes:
            rows = results["appear_disappear"][size]
            values = [abs(rows[name][key]) for name in rows if name != "order_correct"
                      for key in ("onset_error_s", "offset_error_s") if np.isfinite(rows[name][key])]
            check(f"onset/offset {size}: max error (s)", max(values) if values else None, 6e-4)
            check(f"onset {size}: order correct", float(rows["order_correct"]), 1.0, "==")
    if "crossing" in results:
        for size in sizes:
            check(f"crossing {size}: tracks switching identity", results["crossing"][size]["tracks_switching_identity"], 0, "==")
    if "transients_and_noise" in results:
        for size in sizes:
            row = results["transients_and_noise"]["click_and_burst"][size]
            check(f"click {size}: time error (s)", abs(row["click_time_error_s"]) if row["click_time_error_s"] is not None else None, 1e-6)
            check(f"noise only {size}: clean tracks >= 10 points", results["transients_and_noise"]["noise_only"][size]["clean_tracks_10_points"], 0, "==")
    if "near_zero_amplitude" in results:
        for size in sizes:
            check(f"-120 dBFS {size}: clean points", results["near_zero_amplitude"]["-120dbfs"][size]["clean_points"], 0, "==")
            check(f"fade to zero {size}: points after zero", results["near_zero_amplitude"]["fade_to_zero"][size]["points_after_zero_beyond_window"], 0, "==")
    if "phase_change" in results:
        for size in sizes:
            row = results["phase_change"][size]
            # bound: numerical (1e-9) plus the analytic effect of the window weight across the jump of the
            # two bracketing points (0 when neither window reaches the jump)
            check(f"phase jump {size}: magnitude error (rad)", abs(row["magnitude_error_rad"]) if row["detected"] else None,
                  1e-9 + row["error_bound_rad"] if row.get("detected") else 1e-9)
    if "multiresolution" in results:
        row = results["multiresolution"]
        check("same stationary component at 5 resolutions: frequency spread (Hz)", row["stationary_frequency_spread_hz"], 1e-3)
        check("same chirp at 5 resolutions: slope spread (Hz/s)", row["chirp_slope_spread_hz_per_s"], 1.0)
    if "harmonic_complex" in results:
        for size in sizes:
            row = results["harmonic_complex"][size]
            check(f"harmonics {size}: clean points off harmonics (verifiable interior)", row["clean_points_off_harmonics"], 0, "==")
            if row["spacing_over_lobe"] > 1:
                check(f"harmonics {size}: harmonics tracked >= 90% (resolved case)", row["harmonics_tracked_90pct"], 24, "==")
                check(f"harmonics {size}: frequency max error (Hz)", row["frequency_hz"]["max"], 0.05)
                check(f"harmonics {size}: amplitude max relative error", row["amplitude_relative"]["max"], 2e-3)
    if "streaming_equivalence" in results:
        row = results["streaming_equivalence"]
        for size in sizes:
            check(f"causal {size}: tracks with clean points (non-vacuous)", float(row["tracks_with_clean_points"][str(size)] > 0), 1.0, "==")
            check(f"streaming {size}: peaks identical (count, NaN pattern)", float(row["peaks"][str(size)]["same_count_and_nan"]), 1.0, "==")
        for history in ("full", "bounded"):
            check(f"streaming ({history} history): every descriptor, flag, relation |offline - streaming|",
                  row[history]["max_abs_difference"] if row[history]["identical_structure"] else None, 1e-9)
        check("prefix: identical results before the first difference", row["prefix"]["max_abs_difference"]
              if row["prefix"]["identical_structure"] else None, 1e-12)
        check("prefix: points compared (non-vacuous)", float(row["prefix"]["points_compared"] > 100), 1.0, "==")
    if "surfaces" in results:
        row = results["surfaces"]
        check("closed-form cosine window transform vs direct sum (relative)", row["closed_form_window_max_relative_error"], 1e-12)
        check("Parseval energy of two tones at 4 resolutions: max error (dB)", row["energy_error_db"], 1e-3)
        check("chirp 2000 Hz/s: centroid slope error (Hz/s)", row["chirp_centroid_slope_error_hz_per_s"], 1.0)
        check("chirp 2 Hz/ms: energy displacement (W1) error (Hz/ms)", row["chirp_displacement_error_hz_per_ms"], 0.01)
        check("causal click: window-centre spread across resolutions <= one hop (s)",
              row["causal_centre_spread_s"], row["causal_hop_s"] + 1e-9)
        for key in ("short_interval_64ms_unmeasurable", "silence_centroid_unmeasurable", "noise_long_tracks_absent",
                    "noise_energy_present"):
            check(f"state: {key}", float(row[key]), 1.0, "==")
    return out


def _cell(value) -> str:
    if value is None:
        return "—"
    if isinstance(value, (bool, np.bool_)):
        return "da" if value else "nu"
    if isinstance(value, (float, np.floating)):
        return f"{value:.3g}" if np.isfinite(value) else "nemăsurabil"
    return str(value)


def markdown(result: dict) -> str:
    lines = ["# Auditul numeric al etapei C", "",
             f"Configurație `{result['key']}`; CPU Float64; erori = |măsurat − adevăr analitic|.", "",
             "| verificare | valoare | limită | rezultat |", "|---|---|---|---|"]
    for item in result["checks"]:
        relation = "<" if item["relation"] == "<" else "="
        lines.append(f"| {item['check']} | {_cell(item['value'])} | {relation} {item['bound']} | "
                     f"{'trece' if item['passed'] else 'EȘUEAZĂ'} |")
    timing = result["per_second_of_audio"]
    lines += ["", "## Timp per secundă de audio (CPU)", "",
              f"- analiza (5 rezoluții, STFT complex + transformatele însoțitoare): {timing['analysis_s']:.3f} s",
              f"- descriptori, urmărire, relații, tranzienți, regiuni: {timing['describe_s']:.3f} s", ""]
    return "\n".join(lines) + "\n"


def _jsonable(value):
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (np.floating, float)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def write_audit(output, config: MeasureConfig | None = None, cases=None) -> dict:
    from pathlib import Path
    import json

    result = run_audit(config, cases)
    result["checks"] = checks(result["results"])
    result["all_checks_passed"] = all(item["passed"] for item in result["checks"])
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "measure-audit.json").write_text(json.dumps(_jsonable(result), indent=1, ensure_ascii=False), encoding="utf-8")
    (output / "measure-audit.md").write_text(markdown(result), encoding="utf-8")
    return result
