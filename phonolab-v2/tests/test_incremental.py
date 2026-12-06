"""Incremental (sliding) Fourier: exactness against the direct FFT, verification and policy."""

import numpy as np
import pytest
from scipy import fft

from phonolab import fourier, incremental
from phonolab.fourier import WINDOWS, SpectralEngine, WindowSpec, window_values
from phonolab.incremental import incremental_run, uniform_runs, window_kernel


def _rfft(frames):
    return fft.rfft(frames, axis=1)


def _direct(segment, size, hop, frames, taper):
    return _rfft(segment[(np.arange(frames) * hop)[:, None] + np.arange(size)] * taper[None, :, None])


EXPECTED_TAPS = {"rectangular": 1, "hann": 3, "hamming": 3, "blackman": 5, "blackman-harris": 7, "nuttall": 7, "flat-top": 9,
                 "bartlett": None}


@pytest.mark.parametrize("window", sorted(WINDOWS))
def test_spectral_kernels_are_exact_for_cosine_windows_and_absent_otherwise(window):
    for size in (64, 512, 1001):
        kernel = window_kernel(window_values(WindowSpec(size, 1, window)))
        taps = None if kernel is None else kernel.taps
        assert taps == EXPECTED_TAPS[window]
        if kernel is not None:
            assert kernel.symmetric
            values = window_values(WindowSpec(size, 1, window))
            n = np.arange(size)
            rebuilt = sum(weight * np.cos(2 * np.pi * (m * n % size) / size) for m, weight in zip(kernel.offsets, kernel.weights))
            np.testing.assert_allclose(rebuilt, values, rtol=0, atol=16 * np.finfo(float).eps)


@pytest.mark.parametrize("precision,tolerance", [("float64", 5e-14), ("float32", 5e-6)])
def test_incremental_run_matches_direct_fft_for_every_window_hop_and_length(precision, tolerance):
    rng = np.random.default_rng(11)
    complex_dtype = np.complex128 if precision == "float64" else np.complex64
    for size in (7, 8, 33, 128):
        for hop in (1, 2, 3, 6):
            if hop >= size:
                continue
            for frames in (1, 2, 3, 17, 65, 140):
                segment = rng.standard_normal(((frames - 1) * hop + size, 2)).astype(precision)
                for window in WINDOWS:
                    taper = window_values(WindowSpec(size, 1, window), "float64")
                    kernel = window_kernel(taper)
                    if kernel is None:
                        continue
                    taper = taper.astype(precision)
                    values, report = incremental_run(segment, size, hop, frames, 16, _rfft, complex_dtype, kernel, taper)
                    expected = _direct(segment, size, hop, frames, taper)
                    error = np.max(np.abs(values - expected)) / max(np.max(np.abs(expected)), 1e-30)
                    assert error < tolerance, (size, hop, frames, window, error)
                    assert report["fallbacks"] == 0
                    assert report["direct_frames"] + report["incremental_frames"] == frames
                    # Real input: DC and the even-size Nyquist bin are exactly real.
                    assert np.all(values[:, 0].imag == 0)
                    if size % 2 == 0:
                        assert np.all(values[:, -1].imag == 0)


def test_failed_checks_fall_back_to_direct_transforms():
    rng = np.random.default_rng(2)
    segment = rng.standard_normal((300 + 64, 1))
    taper = window_values(WindowSpec(64, 1, "rectangular"))
    values, report = incremental_run(segment, 64, 1, 301, 32, _rfft, np.complex128, window_kernel(taper), taper,
                                     tolerance_factor=0)
    assert report["fallbacks"] == report["checks"] > 0 and report["incremental_frames"] == 0
    # Rectangular window: every frame is now a direct FFT, bit for bit.
    np.testing.assert_array_equal(values, _direct(segment, 64, 1, 301, taper))


def test_corrupted_recurrence_is_detected_and_repaired(monkeypatch):
    """A wrong rotation table (simulated drift) fails the anchor check; the frames are recomputed directly."""
    original = incremental._tables.__wrapped__

    def corrupted(size, hop, steps, dtype):
        rotation, inverse, entering = original(size, hop, steps, dtype)
        rotation = rotation.copy()
        rotation[1:] *= np.exp(1e-9j)
        return rotation, inverse, entering

    monkeypatch.setattr(incremental, "_tables", corrupted)
    rng = np.random.default_rng(3)
    taper = window_values(WindowSpec(64, 1, "hann"))
    segment = rng.standard_normal((200 + 64, 1))
    values, report = incremental_run(segment, 64, 1, 201, 32, _rfft, np.complex128, window_kernel(taper), taper)
    assert report["fallbacks"] == report["checks"] > 0
    expected = _direct(segment, 64, 1, 201, taper)
    assert np.max(np.abs(values - expected)) / np.max(np.abs(expected)) < 1e-14


def test_uniform_runs_partition_sorted_positions():
    starts = np.array([0, 1, 2, 3, 10, 20, 30, 31, 33, 35, 37, 100])
    runs = uniform_runs(starts)
    assert runs == [(0, 4, 1), (4, 7, 10), (7, 11, 2), (11, 12, 0)]
    covered = np.concatenate([np.arange(first, stop) for first, stop, _ in runs])
    np.testing.assert_array_equal(covered, np.arange(len(starts)))
    assert uniform_runs(np.array([], dtype=np.int64)) == []


@pytest.mark.parametrize("alignment", ["causal", "centered", "left"])
def test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers(alignment):
    rng = np.random.default_rng(5)
    samples = (rng.standard_normal((3000, 2)) * 3000).astype(np.int16)
    for window in WINDOWS:
        for hop in (1, 3):
            spec = WindowSpec(96, hop, window, alignment=alignment)
            batched = SpectralEngine("cpu", cache_bytes=0).stft(samples, 16000, spec).coefficients
            engine = SpectralEngine("cpu", cache_bytes=0, algorithm="sliding", incremental_check_interval=24)
            sliding = engine.stft(samples, 16000, spec).coefficients
            scale = np.max(np.abs(batched))
            assert np.max(np.abs(sliding - batched)) / scale < 1e-13
            if EXPECTED_TAPS[window] is None:
                assert engine.stats["incremental_frames"] == 0
                np.testing.assert_array_equal(sliding, batched)
            else:
                assert engine.stats["incremental_frames"] > 0.9 * len(batched)
                assert engine.stats["incremental_fallbacks"] == 0
    # Irregular anchors: runs with different spacings and isolated frames.
    anchors = np.concatenate([np.arange(0, 400, 1), np.arange(500, 1500, 7), [1600, 1603, 2900]])
    spec = WindowSpec(128, 1, "hann", alignment=alignment)
    batched = SpectralEngine("cpu", cache_bytes=0).at(samples, 16000, spec, anchors).coefficients
    engine = SpectralEngine("cpu", cache_bytes=0, algorithm="sliding")
    sliding = engine.at(samples, 16000, spec, anchors).coefficients
    assert np.max(np.abs(sliding - batched)) / np.max(np.abs(batched)) < 1e-13
    assert engine.stats["incremental_runs"] >= 2 and engine.stats["fft_frames"] == len(anchors)


def test_auto_policy_measures_once_and_never_uses_a_slower_path(monkeypatch):
    rng = np.random.default_rng(6)
    samples = rng.standard_normal(4000)
    spec = WindowSpec(256, 1, "hann", alignment="causal")
    batched = SpectralEngine("cpu", cache_bytes=0).stft(samples, 16000, spec).coefficients
    # An impossible requirement: auto must keep the direct FFT, bit for bit.
    monkeypatch.setattr(fourier, "AUTO_MIN_SPEEDUP", float("inf"))
    monkeypatch.setattr(fourier, "_DECISIONS", {})
    never = SpectralEngine("cpu", cache_bytes=0, algorithm="auto")
    np.testing.assert_array_equal(never.stft(samples, 16000, spec).coefficients, batched)
    (decision,) = never.incremental_decisions.values()
    assert decision["incremental"] is False and decision["measured_speedup"] > 0
    assert never.stats["incremental_frames"] == 0
    # Any measured speed is enough: auto transforms incrementally, within rounding.
    monkeypatch.setattr(fourier, "AUTO_MIN_SPEEDUP", 0.0)
    monkeypatch.setattr(fourier, "_DECISIONS", {})
    always = SpectralEngine("cpu", cache_bytes=0, algorithm="auto")
    values = always.stft(samples, 16000, spec).coefficients
    assert always.stats["incremental_frames"] > 0
    assert np.max(np.abs(values - batched)) / np.max(np.abs(batched)) < 1e-13
    # The measurement is reused by later engines in the process.
    again = SpectralEngine("cpu", cache_bytes=0, algorithm="auto")
    again.stft(samples, 16000, spec)
    assert len(fourier._DECISIONS) == 1


def test_short_runs_and_cuda_requests_keep_the_direct_fft():
    rng = np.random.default_rng(7)
    samples = rng.standard_normal(2000)
    spec = WindowSpec(64, 1, "hann", alignment="causal")
    anchors = np.array([10, 11, 50, 51, 200])  # runs of two frames: nothing to gain
    engine = SpectralEngine("cpu", cache_bytes=0, algorithm="sliding")
    values = engine.at(samples, 16000, spec, anchors).coefficients
    expected = SpectralEngine("cpu", cache_bytes=0).at(samples, 16000, spec, anchors).coefficients
    np.testing.assert_array_equal(values, expected)
    assert engine.stats["incremental_frames"] == 0
    with pytest.raises(ValueError):
        SpectralEngine("cpu", algorithm="recursive")


def test_doctor_reports_incremental_fourier_on_the_cpu():
    from phonolab import doctor

    result = doctor._incremental_fourier(seconds_of_audio=1, size=128, hops=(2,))
    assert result["passed"]
    taps = {row["window"]: row["spectral_kernel_taps"] for row in result["rows"]}
    assert taps == EXPECTED_TAPS
    assert all(row["incremental_frames"] > 0 for row in result["rows"] if row["spectral_kernel_taps"])


def test_spectrum_command_accepts_the_incremental_algorithm(tmp_path):
    from scipy.io import wavfile

    from phonolab import cli

    rng = np.random.default_rng(8)
    wav = tmp_path / "x.wav"
    wavfile.write(wav, 8000, (rng.standard_normal(3000) * 3000).astype(np.int16))
    outputs = {}
    for algorithm in ("batched", "sliding"):
        target = tmp_path / f"{algorithm}.npz"
        assert cli.main(["spectrum", "--wav", str(wav), "--output", str(target), "--size", "128", "--hop", "1",
                         "--device", "cpu", "--fft-algorithm", algorithm]) == 0
        outputs[algorithm] = np.load(target)["stft"]
    scale = np.max(np.abs(outputs["batched"]))
    assert np.max(np.abs(outputs["sliding"] - outputs["batched"])) / scale < 1e-13
