import unittest
from unittest.mock import patch

import numpy as np

from phonolab.fourier import (
    WINDOWS,
    SpectralEngine,
    WindowSpec,
    forward_fft,
    inverse_stft_blocks,
    reconstruction_report,
    window_sizes,
)
from phonolab.hardware import FFTBackend, benchmark, retry_batches


class FourierTests(unittest.TestCase):
    def setUp(self):
        self.engine = SpectralEngine("cpu", max_memory=8 * 1024**2)
        self.samples = np.random.default_rng(42).standard_normal((967, 2))

    def test_fft_inverse_and_complete_conjugate_spectrum(self):
        for length in (1, 16, 17, 119):
            with self.subTest(length=length):
                samples = self.samples[:length]
                record = forward_fft(samples, 48000)
                np.testing.assert_allclose(record.full_spectrum(), np.fft.fft(samples, axis=0), atol=1e-12)
                np.testing.assert_allclose(record.ifft(), samples, atol=1e-12)

    def test_stft_all_windows_preserve_native_multichannel_audio(self):
        for window in WINDOWS:
            with self.subTest(window=window):
                tile = self.engine.stft(self.samples, 48000, WindowSpec(99, 32, window))
                self.assertEqual(tile.coefficients.shape[1:], (50, 2))
                self.assertEqual(tile.starts[0], -49)
                self.assertEqual(tile.metadata["overlap"], 67)
                self.assertAlmostEqual(tile.frequencies[1], 48000 / 99)
                np.testing.assert_allclose(tile.istft(), self.samples, atol=3e-13)
                full = tile.full_spectrum()
                np.testing.assert_allclose(full[:, 1:50], full[:, 50:][:, ::-1].conj(), atol=1e-15)

    def test_inverse_reports_noninvertible_window_grid(self):
        tile = self.engine.stft(self.samples, 48000, WindowSpec(32, 32, "hann"))
        with self.assertRaisesRegex(ValueError, "NOLA"):
            tile.istft()

    def test_pcm_recovery_and_precision_are_experimentally_checked(self):
        samples = np.random.default_rng(88).integers(-2**23, 2**23, (997, 2), dtype=np.int32)
        report = reconstruction_report(samples, 48000, pcm=samples)
        for transform in ("fft_ifft", "stft_istft"):
            fp64 = report["float64"][transform]
            fp32 = report["float32"][transform]
            self.assertTrue(fp64["integer_pcm_recovered_exactly_after_rounding"])
            self.assertFalse(fp32["integer_pcm_recovered_exactly_after_rounding"])
            self.assertLess(fp64["rmse"], fp32["rmse"])
            self.assertGreater(fp64["snr_db"], fp32["snr_db"])

    def test_dual_reuses_raw_complex_rows_and_respects_hop(self):
        fast, slow = self.engine.dual(self.samples, 16000, 64)
        self.assertEqual(fast.axes.spec.hop, 1)
        self.assertEqual(slow.axes.spec.hop, 480)
        np.testing.assert_array_equal(slow.coefficients[:3], fast.coefficients[[0, 480, 960]])
        self.assertEqual(self.engine.stats["rows_reused"], 3)
        self.assertEqual(self.engine.stats["fft_frames"], len(fast.anchors) + 1)
        repeated = self.engine.rows(self.samples, 16000, fast.axes.spec, [0, 480])
        np.testing.assert_array_equal(repeated.coefficients, fast.coefficients[[0, 480]])
        self.assertGreaterEqual(self.engine.stats["cache_hits"], 1)
        self.assertFalse(repeated.coefficients.flags.writeable)

    def test_cache_invalidates_for_audio_window_and_origin(self):
        spec = WindowSpec(32, 1, alignment="causal")
        first = self.engine.at(self.samples, 16000, spec, [30, 60])
        changed = self.samples.copy()
        changed[12, 0] += 5
        second = self.engine.at(changed, 16000, spec, [30, 60])
        self.assertFalse(np.array_equal(first.coefficients[0], second.coefficients[0]))
        shifted = self.engine.at(self.samples, 16000, spec, [30, 60], origin=3)
        self.assertFalse(np.array_equal(first.coefficients, shifted.coefficients))
        tapered = self.engine.at(self.samples, 16000, WindowSpec(32, 1, "hamming", "causal"), [30, 60])
        self.assertFalse(np.array_equal(first.coefficients, tapered.coefficients))

    def test_causal_frame_never_reads_future_samples(self):
        spec = WindowSpec(31, 4, "hamming", "causal")
        anchors = [80, 84, 88, 92, 96]
        baseline = self.engine.at(self.samples, 16000, spec, anchors)
        suffix_changed = self.samples.copy()
        suffix_changed[97:] *= -40
        changed = self.engine.at(suffix_changed, 16000, spec, anchors)
        retained = self.engine.at(self.samples[50:97], 16000, spec, anchors, origin=50)
        np.testing.assert_array_equal(baseline.coefficients, changed.coefficients)
        np.testing.assert_array_equal(baseline.coefficients, retained.coefficients)
        np.testing.assert_array_equal(baseline.axes.available_at, anchors)

    def test_observed_frequency_and_raw_phase_are_retained(self):
        rate, size, frequency = 16000, 128, 1875
        samples = np.cos(2 * np.pi * frequency * np.arange(512) / rate) * 1e-9
        tile = self.engine.stft(samples, rate, WindowSpec(size, 1, alignment="left"))
        self.assertEqual(tile.axes.spec.size, 128)
        np.testing.assert_allclose(tile.property("complex"), tile.property("real") + 1j * tile.property("imag"), atol=0)
        self.assertTrue(np.all(tile.property("amplitude")[2:, 15, 0] > 0))
        np.testing.assert_allclose(tile.property("observed_frequency")[2:100, 15, 0], frequency, atol=1e-8)
        shape = tile.coefficients.shape
        for name in ("energy", "onset", "offset", "duration", "persistence", "amplitude_acceleration", "phase_delta"):
            self.assertEqual(tile.property(name).shape, shape)

    def test_rectangular_incremental_and_direct_match(self):
        for precision, tolerance in (("float32", 4e-5), ("float64", 8e-13)):
            for size in (32, 79):
                with self.subTest(precision=precision, size=size):
                    direct = SpectralEngine("cpu", precision)
                    sliding = SpectralEngine("cpu", precision, algorithm="sliding", incremental_check_interval=31)
                    spec = WindowSpec(size, 1, alignment="causal")
                    expected = direct.stft(self.samples, 16000, spec).coefficients
                    actual = sliding.stft(self.samples, 16000, spec).coefficients
                    np.testing.assert_allclose(actual, expected, atol=tolerance, rtol=tolerance)
                    self.assertGreater(sliding.stats["incremental_checks"], 0)
                    self.assertGreater(sliding.stats["incremental_frames"], 0)

    def test_memory_limit_partitions_full_spectrum_into_reusable_tiles(self):
        limited = SpectralEngine("cpu", max_memory=512 * 1024, batch_rows=9)
        spec = WindowSpec(256, 1)
        with self.assertRaises(MemoryError):
            limited.stft(self.samples, 48000, spec)
        actual = np.concatenate([tile.coefficients for tile in limited.iter_blocks(self.samples, 48000, spec)])
        expected = SpectralEngine("cpu", max_memory=32 * 1024**2).stft(self.samples, 48000, spec)
        np.testing.assert_array_equal(actual, expected.coefficients)
        self.assertLessEqual(limited.stats["cache_bytes"], limited.cache_limit)
        recovered = inverse_stft_blocks(limited.iter_blocks(self.samples, 48000, spec))
        np.testing.assert_allclose(recovered, self.samples, atol=1e-13)

    def test_partitioned_dual_matches_full_grids_without_recomputing_overlap(self):
        reference = self.engine.dual(self.samples, 16000, 64, fast_hop=3, slow_ms=1.5)
        limited = SpectralEngine("cpu", max_memory=262144, batch_rows=7, cache_bytes=0)
        actual = list(limited.iter_dual_blocks(self.samples, 16000, 64, fast_hop=3, slow_ms=1.5))
        for axis in (0, 1):
            np.testing.assert_array_equal(np.concatenate([pair[axis].coefficients for pair in actual]),
                                          reference[axis].coefficients)
        anchor_union = np.union1d(reference[0].anchors, reference[1].anchors)
        self.assertEqual(limited.stats["fft_frames"], len(anchor_union))

    def test_physical_frequency_lookup_changes_bin_across_resolutions(self):
        first = self.engine.axes(self.samples, 16000, WindowSpec(64, 8))
        second = self.engine.axes(self.samples, 16000, WindowSpec(128, 8))
        self.assertEqual(first.bin_for_frequency(1000, tolerance_hz=1), 4)
        self.assertEqual(second.bin_for_frequency(1000, tolerance_hz=1), 8)
        with self.assertRaisesRegex(ValueError, "tolerance"):
            first.bin_for_frequency(980, tolerance_hz=1)

    def test_oom_retry_preserves_every_row_once(self):
        committed = []

        def compute(start, stop):
            if stop - start > 5:
                raise MemoryError("simulated allocation failure")
            return list(range(start, stop))

        retries = retry_batches(23, 32, compute, lambda start, stop, rows: committed.extend(rows))
        self.assertEqual(committed, list(range(23)))
        self.assertGreater(retries, 0)
        real_fft = self.engine.backend.rfft
        with patch.object(self.engine.backend, "rfft", side_effect=lambda rows: real_fft(rows) if len(rows) <= 5 else compute(0, len(rows))):
            tile = self.engine.stft(self.samples, 16000, WindowSpec(32, 15))
        expected = SpectralEngine("cpu").stft(self.samples, 16000, WindowSpec(32, 15))
        np.testing.assert_array_equal(tile.coefficients, expected.coefficients)
        self.assertGreater(self.engine.stats["oom_retries"], 0)

    def test_window_search_visits_every_length_and_resumes(self):
        for strategy in ("exhaustive", "progressive", "adaptive"):
            priority = {49: 0.1, 27: 0.5, 28: 0.5}
            full = list(window_sizes(8, 63, strategy, priorities=priority))
            self.assertEqual(sorted(full), list(range(8, 64)))
            self.assertEqual(full[9:], list(window_sizes(8, 63, strategy, cursor=9, priorities=priority)))
        self.assertEqual(full[:3], [27, 28, 49])

    def test_cpu_automatic_benchmark_reports_measured_batch_rate(self):
        result = benchmark("cpu", size=64, max_memory=1024**2, repeats=1)
        self.assertEqual(result["device"], "cpu")
        self.assertTrue(result["measurements"])
        best = max(result["measurements"], key=lambda row: row["frames_per_second"])
        self.assertEqual(result["recommended_batch_rows"], best["frames"])

    def test_cuda_matches_cpu_when_hardware_is_available(self):
        try:
            FFTBackend("cuda")
        except RuntimeError as error:
            self.skipTest(str(error))
        for precision, tolerance in (("float32", 1e-4), ("float64", 1e-11)):
            spec = WindowSpec(233, 17, "hamming")
            actual = SpectralEngine("cuda", precision).stft(self.samples, 16000, spec)
            expected = SpectralEngine("cpu", precision).stft(self.samples, 16000, spec)
            np.testing.assert_allclose(actual.coefficients, expected.coefficients, atol=tolerance, rtol=tolerance)


if __name__ == "__main__":
    unittest.main()
