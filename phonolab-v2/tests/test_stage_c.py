"""Stage C: numerical error of every measured descriptor on signals whose truth is known analytically.

Each test runs one case of :mod:`phonolab.measure_audit` and asserts bounds on the *error* of the measured
quantities (not only that a result exists). The bounds are the measured CPU Float64 errors with a margin;
they are documented in docs/ETAPA-C.md and must not be relaxed.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from phonolab import measure_audit as audit
from phonolab.fourier import SpectralEngine
from phonolab.measurement import (BELOW_FLOOR, INTERFERENCE, LOBE_HALF_WIDTH, TRUNCATED, MeasureConfig, analyze,
                                  flag_names)
from phonolab.tracking import describe, latency_report, local_fit

CONFIG = MeasureConfig()
SIZES = (64, 128, 256, 512, 1024)


@pytest.fixture(scope="module")
def results():
    cache = {}

    def get(name):
        if name not in cache:
            cache[name] = audit.CASES[name](CONFIG)
        return cache[name]
    return get


def test_config_and_grid():
    specs = CONFIG.specs(16000)
    assert [spec.size for spec in specs] == list(SIZES)
    assert all(spec.hop == 16 for spec in specs)          # one synchronized 1 ms grid
    assert MeasureConfig().key() == CONFIG.key()           # deterministic key
    assert MeasureConfig(snr_db=20).key() != CONFIG.key()
    assert MeasureConfig.from_dict(CONFIG.to_dict()) == CONFIG
    with pytest.raises(ValueError):
        MeasureConfig(window="rectangular")                # no analytic derivative taper
    with pytest.raises(ValueError):
        MeasureConfig(alignment="future")


def test_original_complex_stft_is_kept():
    rng = np.random.default_rng(0)
    x = rng.standard_normal(4000)
    engine = SpectralEngine("cpu", precision="float64")
    analysis = analyze(x, 16000, CONFIG, engine)
    for resolution, spec in zip(analysis.resolutions, CONFIG.specs(16000)):
        reference = engine.stft(x, 16000, spec).coefficients[:, :, 0]
        assert np.array_equal(resolution.X, reference)
        assert resolution.X.dtype == np.complex128
    # one synchronized time grid: every resolution has a frame at every common anchor
    common = analysis.common_anchors
    assert len(common) == 4000 // 16 + 1
    for index, resolution in enumerate(analysis.resolutions):
        assert np.array_equal(analysis.aligned(index, resolution.anchors), common)


def test_reconstruction(results):
    errors = results("reconstruction")["max_abs_error"]
    assert set(errors) == set(SIZES)
    assert max(errors.values()) < 1e-14


def test_constant_frequencies(results):
    result = results("constant_frequencies")
    bounds = {64: 1.0, 128: 0.2, 256: 0.01, 512: 0.005, 1024: 0.001}   # Hz
    for size in SIZES:
        for name, row in result[size].items():
            if name == "tracks_with_clean_points" or not row["found"]:
                continue
            assert row["frequency_hz"]["max"] < bounds[size], (size, name)
            assert row["amplitude_relative"]["max"] < 5e-4, (size, name)
            assert row["phase_rad"]["max"] < 2e-4, (size, name)
            assert row["coverage"] > 0.9
    for size in SIZES[1:]:
        assert all(result[size][name]["found"] for name in ("440.0", "1234.5", "3001.7"))
    # at 4 ms the 440 / 1234.5 Hz pair is inside one Blackman-Harris main lobe: not measured, not invented
    assert not result[64]["440.0"]["found"] and not result[64]["1234.5"]["found"]
    assert result[64]["tracks_with_clean_points"] == 1


def test_no_invented_points_when_unresolvable():
    t = np.arange(8000) / 16000
    x = 0.3 * np.cos(2 * np.pi * 440 * t) + 0.1 * np.cos(2 * np.pi * 1234.5 * t)
    described = describe(analyze(x, 16000, CONFIG))
    for result in described["resolutions"]:
        for track in result["tracks"]:
            clean = track["arrays"]["flags"] == 0
            frequency = track["arrays"]["frequency"][clean]
            distance = np.minimum(np.abs(frequency - 440), np.abs(frequency - 1234.5))
            assert np.all(distance < 1.0), result["size"]   # every clean point lies on a true component


def test_linear_chirps(results):
    result = results("linear_chirps")
    slope_bounds = {64: 40.0, 128: 30.0, 256: 10.0, 512: 10.0, 1024: 5.0}   # Hz/s, true slopes 3000 / -2500
    for size in SIZES:
        for name in ("up", "down"):
            row = result[size][name]
            assert row["found"]
            # at 4 ms the other chirp passes 4.06 bins away (just outside the main lobe): 0.16 Hz = 0.0006 bin
            assert row["frequency_hz"]["max"] < (0.3 if size == 64 else 0.15), (size, name)
            assert row["slope_hz_per_s"]["max"] < slope_bounds[size], (size, name)
            # amplitude with the chirp-corrected window response W(nu, c)
            assert row["amplitude_relative"]["max"] < 3e-3, (size, name)


def test_nonlinear_trajectories(results):
    result = results("nonlinear_curvature")
    curvature_bounds = {256: 600.0, 512: 30.0, 1024: 5.0}    # Hz/s^2, true curvature 5000 Hz/s^2
    for size, bound in curvature_bounds.items():
        row = result[size]["quadratic"]
        assert row["curvature_hz_per_s2"]["max"] < bound, size
        assert row["slope_hz_per_s"]["max"] < 3.0, size
    for size in SIZES:
        assert result[size]["quadratic"]["inflections_found"] == 0, size   # constant curvature: none
    # sinusoidal trajectory: three inflections at k / 6 s, found at 16 ms with sub-millisecond error
    row = result[256]["sinusoidal"]
    assert row["inflections_expected"] == 3 and row["inflections_found"] == 3
    assert row["inflection_time_s"]["max"] < 1e-3
    assert row["curvature_hz_per_s2"]["rms"] < 0.05 * row["curvature_scale"]


def test_amplitude_functions(results):
    result = results("amplitude_functions")
    decay_truth = -5.0 * 20 / math.log(10)
    for size in SIZES:
        decay = result[size]["exponential_decay"]
        assert decay["amplitude_relative"]["max"] < 2e-3, size
        if size >= 128:
            assert decay["amplitude_slope_db_per_s"]["max"] < 0.05 * abs(decay_truth), size
        modulated = result[size]["sin_modulated"]
        if size <= 256:
            assert modulated["amplitude_relative"]["max"] < 2e-3, size
            # fit over +-1 window of a 4 Hz envelope whose log-slope peaks at 218 dB/s
            assert modulated["amplitude_slope_db_per_s"]["max"] < 0.03 * 218, size
        else:   # a 4 Hz envelope averaged over a 32/64 ms window: documented smoothing
            assert modulated["amplitude_relative"]["max"] < 0.05, size


def test_appearance_and_disappearance(results):
    result = results("appear_disappear")
    for size in SIZES:
        rows = result[size]
        assert rows["order_correct"], size
        for name in ("700.0", "1500.0", "2900.0"):
            row = rows[name]
            assert row["found"]
            for key in ("onset_error_s", "offset_error_s"):
                value = row[key]
                if size == 64 and not np.isfinite(value):
                    continue          # inside a neighbour's main lobe at 4 ms: unresolved, not invented
                assert abs(value) < 6e-4, (size, name, key, value)


def test_crossing_keeps_identity(results):
    result = results("crossing")
    for size in SIZES:
        assert result[size]["tracks_switching_identity"] == 0, size
    for size in (256, 512, 1024):
        assert result[size]["tracks"] == 2 and result[size]["tracks_through_crossing"] == 2, size
    for size in (128, 256, 512):
        assert result[size]["frequency_hz"]["max"] < 0.1, size
    assert result["unresolved_points"] > 0


def test_transients_and_noise(results):
    result = results("transients_and_noise")
    for size in SIZES:
        row = result["click_and_burst"][str(size)] if str(size) in result["click_and_burst"] else result["click_and_burst"][size]
        assert abs(row["click_time_error_s"]) < 1e-6, size
        assert abs(row["burst_onset_error_s"]) < 1.5e-3, size
        assert abs(row["burst_energy_slope_db_per_s"] / row["burst_energy_slope_truth_db_per_s"] - 1) < 0.1, size
        assert row["clean_tracks_10_points"] == 0, size      # transients are not turned into tracks
    for size in SIZES:
        assert result["noise_only"][size]["clean_tracks_10_points"] == 0, size
    rms_bounds = {64: 2.0, 128: 0.6, 256: 0.25, 512: 0.08, 1024: 0.03}   # Hz at 30 dB SNR
    for size in SIZES:
        row = result["sinusoid_snr_30db"][size]
        assert row["frequency_hz"]["rms"] < rms_bounds[size], size
        assert row["coverage"] > 0.9 and row["spurious_tracks_10_points"] == 0, size
    for snr in (20, 10):
        for size in SIZES:
            assert result[f"sinusoid_snr_{snr}db"][size]["spurious_tracks_10_points"] == 0


def test_near_zero_amplitude(results):
    result = results("near_zero_amplitude")
    for size in SIZES:
        assert result["-120dbfs"][size]["clean_points"] == 0     # under the -100 dBFS absolute floor
        assert result["-90dbfs"][size]["clean_points"] == 0      # floor + 15 dB SNR requirement
        for level in ("-80dbfs", "-60dbfs"):
            row = result[level][size]
            assert row["clean_points"] > 400
            assert row["frequency_hz"]["max"] < 1e-9 and row["amplitude_relative"]["max"] < 1e-12
        assert result["fade_to_zero"][size]["points_after_zero_beyond_window"] == 0


def test_phase_change(results):
    result = results("phase_change")
    for size in SIZES:
        row = result[size]
        assert row["detected"] and row["jump_inside_bracket"] and row["spurious_jumps"] == 0, size
        # the error is bounded by the numerical precision plus the analytic effect of the window weight the
        # two bracketing points have across the jump (C5: a phase jump of one component is not a mixture, so
        # the longer windows no longer remove the points next to it)
        assert abs(row["magnitude_error_rad"]) < 1e-9 + row["error_bound_rad"], size
        if size <= 128:
            assert row["error_bound_rad"] < 1e-3, size     # <= 8 ms: only the far taper reaches the jump


def test_same_structure_at_every_resolution(results):
    result = results("multiresolution")
    assert result["stationary_frequency_spread_hz"] < 1e-3
    assert result["stationary_amplitude_spread_relative"] < 1e-6
    assert result["chirp_slope_spread_hz_per_s"] < 1.0
    for row in result["per_resolution"].values():
        assert abs(row["stationary_frequency_hz"] - 1500.3) < 1e-3
        assert abs(row["chirp_slope_hz_per_s"] - 1200) < 1.0


def test_harmonic_complex(results):
    """24 harmonics of 140 Hz: tracked exactly where spacing > main lobe; never an invented off-harmonic
    clean point where the cross-resolution check has evidence (the longest window lies inside the record)."""
    result = results("harmonic_complex")
    for size in SIZES:
        row = result[size]
        assert row["clean_points_off_harmonics"] == 0, size
        if row["spacing_over_lobe"] > 1:
            assert row["harmonics_tracked_90pct"] == 24, size
            assert row["frequency_hz"]["max"] < 0.05, size
            assert row["amplitude_relative"]["max"] < 2e-3, size
        else:
            assert row["harmonics_tracked_90pct"] == 0, size


def test_distributed_regions(results):
    result = results("distributed_regions")
    assert not result[64]["found"]       # a 2 kHz band is narrower than 3 main lobes at 4 ms
    for size in SIZES[1:]:
        row = result[size]
        bound = (LOBE_HALF_WIDTH["blackman-harris"] + 2) * 16000 / size
        assert row["found"] and row["other_region_tracks"] <= 2
        assert abs(row["half_power_low_hz_error"]) < bound and abs(row["half_power_high_hz_error"]) < bound, size
        assert abs(row["onset_error_s"]) < 2e-3 and abs(row["offset_error_s"]) < 2e-3, size
        assert 2700 < row["centroid_hz"] < 3300


def test_streaming_equals_offline(results):
    """Offline causal vs streaming (full and bounded history): every descriptor, flag, relation,
    transient and region; non-vacuous (tracks with clean points at every resolution)."""
    result = results("streaming_equivalence")
    for size in SIZES:
        assert result["tracks_with_clean_points"][str(size)] > 0, size
        row = result["peaks"][str(size)]
        assert row["peaks"] > 0 and row["same_count_and_nan"] and row["max_abs_difference"] < 1e-9, size
    assert result["relations"] > 0 and result["transients"] > 0 and result["regions"] > 0
    for history in ("full", "bounded"):
        row = result[history]
        assert row["chunks"] > 5
        assert row["identical_structure"], row["mismatches"]
        assert row["max_abs_difference"] < 1e-9 and row["values_compared"] > 10000


def test_causal_prefix(results):
    """Same past, different future: identical results wherever available_s precedes the difference."""
    row = results("streaming_equivalence")["prefix"]
    assert row["identical_structure"], row["mismatches"]
    assert row["max_abs_difference"] < 1e-12
    assert row["points_compared"] > 100


def test_edge_frames_are_flagged(results):
    for size, row in results("edge_frames").items():
        assert row["edge_frames"] > 0 and row["edge_frames_flagged"] == row["edge_frames"], size


def test_flags_and_peaks():
    t = np.arange(8000) / 16000
    x = 0.3 * np.cos(2 * np.pi * 1000 * t) + 0.3 * np.cos(2 * np.pi * 1060 * t)   # one lobe at 4 and 8 ms
    analysis = analyze(x, 16000, CONFIG)
    described = describe(analysis)
    for result in described["resolutions"][:2]:
        for track in result["tracks"]:
            arrays = track["arrays"]
            inner = (arrays["frame_time"] > 0.05) & (arrays["frame_time"] < 0.45)
            assert np.all(arrays["flags"][inner] != 0), result["size"]   # a beating pair: never a clean point
    long = analysis.resolutions[-1].peaks()
    clean = long.take((long.flags == 0) & (long.frame_time > 0.05) & (long.frame_time < 0.45))
    assert len(clean) > 300
    assert np.all(np.minimum(np.abs(clean.frequency - 1000), np.abs(clean.frequency - 1060)) < 0.01)
    # a component within one lobe of 0 Hz overlaps its mirror image
    low = analyze(0.3 * np.cos(2 * np.pi * 300 * t), 16000, CONFIG).resolutions[0].peaks()   # 2f < 1000 Hz
    assert len(low) and np.all((low.flags & INTERFERENCE) != 0)
    assert flag_names(BELOW_FLOOR | TRUNCATED) == ["below_floor", "truncated"]


def test_local_fit_derivatives():
    t = np.linspace(0, 0.1, 101)
    y = 3 + 20 * t - 400 * t ** 2
    fit = local_fit(t, y, 5)
    assert np.allclose(fit["slope"], 20 - 800 * t, atol=1e-8)
    assert np.allclose(fit["curvature"], -800, atol=1e-6)
    causal = local_fit(t, y, 5, causal=True)
    assert np.allclose(causal["slope"][10:], (20 - 800 * t)[10:], atol=1e-8)
    assert np.isnan(local_fit(t[:3], y[:3], 5)["slope"]).all()


def test_relations_and_event_order():
    t = np.arange(9600) / 16000
    x = (0.3 * np.where(t >= 0.1, np.cos(2 * np.pi * 800 * t), 0)
         + 0.1 * np.where(t >= 0.2, np.cos(2 * np.pi * 2000 * t), 0))
    described = describe(analyze(x, 16000, CONFIG))
    result = described["resolutions"][3]
    events = [event for event in result["events"] if event["kind"] == "appears"]
    assert [round(event["time_s"], 3) for event in events][:2] == [0.1, 0.2]
    relation = next(item for item in result["relations"] if item["common_frames"] > 100)
    assert abs(abs(relation["frequency_distance_hz"]["mean"]) - 1200) < 0.01
    ratio = relation["amplitude_difference_db"]["mean"]
    assert abs(abs(ratio) - 20 * math.log10(3)) < 0.01
    assert relation["onset_order"] in ("a_first", "b_first")


def test_latency_report():
    rows = latency_report(CONFIG, 16000)
    assert {row["resolution_samples"] for row in rows} == set(SIZES)
    stft = [row for row in rows if row["quantity"] == "complex_stft" and row["resolution_samples"] == 1024][0]
    assert stft["past_samples"] + stft["future_samples"] == 1023
    assert stft["future_after_frame_samples"] == 0
    causal = latency_report(MeasureConfig(alignment="causal"), 16000)
    assert all(row["causal_feasible"] for row in causal)
    local = {"complex_stft", "peaks_and_flags", "local_measurement_final", "tracking_online", "distributed_region_frame"}
    assert all(row["future_after_frame_samples"] == 0 for row in causal if row["quantity"] in local)


def test_deterministic_regeneration():
    rng = np.random.default_rng(4)
    x = rng.standard_normal(6000) * 0.1 + 0.3 * np.cos(2 * np.pi * 700 * np.arange(6000) / 16000)
    first, second = describe(analyze(x, 16000, CONFIG)), describe(analyze(x, 16000, CONFIG))
    for a, b in zip(first["resolutions"], second["resolutions"]):
        assert len(a["tracks"]) == len(b["tracks"])
        for track_a, track_b in zip(a["tracks"], b["tracks"]):
            for key, value in track_a["arrays"].items():
                assert np.array_equal(value, track_b["arrays"][key], equal_nan=True)


def test_measure_dataset_resume_and_regeneration(tmp_path):
    from phonolab.dataset import load_dataset, make_synthetic_dataset
    from phonolab.measure_run import DATABASE, MeasureResumeError, load_measurement, measure_dataset

    root = make_synthetic_dataset(tmp_path / "data", speakers=3, repeats=1)
    results = tmp_path / "measure"
    first = measure_dataset(root, results, limit=3)
    assert first["measured_now"] == 3 and first["resumed_skipped"] == 0 and first["matrices_on_disk"] is False
    second = measure_dataset(root, results, limit=5)            # RESUME: only the two new records
    assert second["measured_now"] == 2 and second["resumed_skipped"] == 3 and second["stored_records"] == 5
    with pytest.raises(MeasureResumeError, match="config"):
        measure_dataset(root, results, config=MeasureConfig(snr_db=20), limit=5)
    # stored measurements regenerate exactly what the analysis produces
    record = load_dataset(root).records[1]
    audio = record.load()
    fresh = describe(analyze(np.asarray(audio.samples, dtype=np.float64), audio.sample_rate, CONFIG))
    stored = load_measurement(results, record.id)
    assert stored["unresolved_points"] == fresh["unresolved_points"]
    for a, b in zip(fresh["resolutions"], stored["resolutions"]):
        assert len(a["tracks"]) == len(b["tracks"]) and len(a["transients"]) == len(b["transients"])
        for track_a, track_b in zip(a["tracks"], b["tracks"]):
            for key in ("frame", "frame_time", "time", "frequency", "amplitude", "phase", "flags"):
                assert np.array_equal(track_a["arrays"][key], track_b["arrays"][key]), key
            for key in ("slope_hz_per_s", "curvature_hz_per_s2", "curvature_se"):
                assert np.array_equal(track_a["frequency"][key], track_b["frequency"][key], equal_nan=True)
            assert np.array_equal(track_a["phase_deviation"], track_b["phase_deviation"], equal_nan=True)
            assert track_a["phase_jumps"] == track_b["phase_jumps"]
    # a changed record is refused instead of silently mixing measurements of different audio
    import sqlite3
    with sqlite3.connect(results / DATABASE) as connection:
        connection.execute("UPDATE records SET pcm_hash = 'other' WHERE id = ?", (record.id,))
    with pytest.raises(MeasureResumeError, match="changed"):
        measure_dataset(root, results, limit=5)


def test_measure_cli(tmp_path):
    from phonolab.cli import main
    from phonolab.dataset import make_synthetic_dataset

    root = make_synthetic_dataset(tmp_path / "data", speakers=3, repeats=1)
    assert main(["measure", "--dataset", str(root), "--results", str(tmp_path / "m"), "--limit", "2",
                 "--config", '{"resolutions_s": [0.008, 0.032]}']) == 0
    assert (tmp_path / "m" / "measurements.sqlite").exists() and (tmp_path / "m" / "measure-report.json").exists()
    assert main(["measure-audit", "--output", str(tmp_path / "a"), "--case", "reconstruction",
                 "--case", "phase_change"]) == 0
    assert "trece" in (tmp_path / "a" / "measure-audit.md").read_text(encoding="utf-8")
