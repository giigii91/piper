import unittest
from unittest.mock import patch

import numpy as np

from phonolab.features import FeatureExtractor, FeatureSpec, analysis_anchors, history_valid, required_history
from phonolab.fourier import SpectralEngine, WindowSpec


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.engine = SpectralEngine("cpu")
        self.extractor = FeatureExtractor(self.engine, fast_hop=3, slow_ms=2.0)

    def test_validity_counts_real_samples_per_required_window(self):
        sources = {
            "acc": FeatureSpec(4, property="acceleration", history=2, lag=1, bin=1),
            "grid": FeatureSpec(100, property="frequency", flow="slow", history=5),
        }
        anchors = np.asarray([0, 3, 10, 14, 15, 16, 20])
        result = self.extractor.validity(sources, anchors, 1000, sample_count=25)
        details = result.sources["acc"]
        np.testing.assert_array_equal(details.window_anchors[2], [-3, 0, 3, 6])
        np.testing.assert_array_equal(details.window_sample_counts[2], [0, 1, 4, 4])
        np.testing.assert_array_equal(details.window_padding_counts[2], [4, 3, 0, 0])
        np.testing.assert_array_equal(result.combined, [False, False, False, False, True, True, True])
        np.testing.assert_array_equal(history_valid(sources, anchors, 1000, fast_hop=3), result.combined)
        self.assertEqual(result.sources["grid"].window_anchors.shape, (len(anchors), 0))
        self.assertEqual(required_history(sources, 1000, fast_hop=3), 18)
        cropped = self.extractor.validity(sources, anchors, 1000, offset=4, sample_count=25)
        np.testing.assert_array_equal(cropped.sources["acc"].window_sample_counts[-1], [3, 4, 4, 4])
        self.assertFalse(cropped.combined[-1])

    def test_per_sample_grid_and_nominal_grid_need_no_transforms(self):
        samples = np.zeros(13)
        anchors = analysis_anchors(len(samples), 1000, hop=1)
        np.testing.assert_array_equal(anchors, np.arange(13))
        slow = analysis_anchors(len(samples), 1000, interval_ms=2.5)
        self.assertEqual(len(slow), 7)
        grid = {"grid": FeatureSpec(10, property="frequency", history=2)}
        outputs, support = self.extractor.inputs(samples, 1000, grid, anchors, return_validity=True)
        np.testing.assert_array_equal(outputs["grid"][0, 1], np.fft.rfftfreq(10, 1 / 1000))
        self.assertTrue(support.combined.all())
        self.assertEqual(self.engine.stats["fft_frames"], 0)

    def test_phase_vocoder_frequency_tracks_known_off_bin_tone_causally(self):
        rate, window, tone = 8000, 256, 992.0
        time = np.arange(1800) / rate
        signal = 1e-10 * np.cos(2 * np.pi * tone * time)
        sources = {"frequency": FeatureSpec(window, "hann", property="observed_frequency", bin=32),
                   "shift": FeatureSpec(window, "hann", property="frequency_shift", bin=32)}
        anchors = np.arange(600, 900, 3)
        detected = self.extractor.inputs(signal, rate, sources, anchors)
        # A finite Hann window leaves a small contribution from the real signal's negative-frequency image.
        np.testing.assert_allclose(detected["frequency"], tone, atol=1e-3, rtol=0)
        np.testing.assert_allclose(detected["shift"], 0, atol=1e-3, rtol=0)
        changed = signal.copy()
        changed[900:] = 400
        causal = self.extractor.inputs(changed, rate, sources, anchors)
        for name in sources:
            np.testing.assert_array_equal(causal[name], detected[name])

    def test_adaptive_activity_views_retain_original_coefficients(self):
        time = np.arange(320)
        samples = np.cos(2 * np.pi * 6 * time / 32) + 1e-9 * np.cos(2 * np.pi * 4 * time / 32)
        sources = {
            "raw": FeatureSpec(32, property="complex", bin=4),
            "score": FeatureSpec(32, property="activity_score", bin=4),
            "duration": FeatureSpec(32, property="duration", bin=4, history=3),
            "persistence": FeatureSpec(32, property="persistence", bin=4, history=3, activity_level=0.1),
            "soft": FeatureSpec(32, property="soft_persistence", bin=4, history=3, activity_level=0.1),
            "strong": FeatureSpec(32, property="soft_persistence", bin=6, history=3, activity_level=0.1),
        }
        anchors = np.arange(100, 150, 3)
        baseline = self.extractor.inputs(samples, 16000, sources, anchors)
        self.assertTrue(np.all(np.abs(baseline["raw"]) > 0))
        self.assertTrue(np.all(baseline["duration"] > 0))
        np.testing.assert_array_equal(baseline["persistence"], np.zeros(len(anchors)))
        self.assertTrue(np.all(baseline["soft"] < 1e-5))
        self.assertTrue(np.all(baseline["strong"] > 0.5))
        rescaled = self.extractor.inputs(-100 * samples, 16000, sources, anchors)
        for name in ("score", "persistence", "soft", "strong"):
            np.testing.assert_allclose(rescaled[name], baseline[name], atol=1e-12)
        np.testing.assert_allclose(rescaled["raw"], -100 * baseline["raw"], atol=1e-12)

    def test_activity_events_report_trailing_and_total_duration_separately(self):
        extractor = FeatureExtractor(self.engine, fast_hop=2)
        samples = np.zeros(13)
        samples[[2, 6, 8]] = [0.7, 0.1, 0.8]
        sources = {name: FeatureSpec(2, property=name, bin=0, history=4)
                   for name in ("duration", "continuous_duration", "last_appearance", "last_disappearance")}
        values = extractor.inputs(samples, 1000, sources, np.asarray([8]))
        self.assertAlmostEqual(values["duration"][0], 0.006)
        self.assertAlmostEqual(values["continuous_duration"][0], 0.004)
        self.assertAlmostEqual(values["last_appearance"][0], -0.002)
        self.assertAlmostEqual(values["last_disappearance"][0], -0.004)

    def test_resident_device_matches_cpu_without_host_fft_download(self):
        try:
            gpu = SpectralEngine("cuda")
        except RuntimeError as error:
            self.skipTest(str(error))
        samples = np.random.default_rng(16).standard_normal((300, 2))
        anchors = np.arange(80, 200, 3)
        specs = {
            "fft": FeatureSpec(29, "hann", property="complex", channel=1),
            "phase": FeatureSpec(29, "hann", property="observed_frequency", bin=3),
            "activity": FeatureSpec(32, property="soft_persistence", history=4, activity_level=0.4),
        }
        xp = gpu.backend.array_module(device_resident=True)
        with patch.object(gpu.backend, "rfft", side_effect=AssertionError("A host-result FFT was invoked")):
            observed = FeatureExtractor(gpu, fast_hop=3).inputs(samples, 16000, specs, anchors, device_resident=True)
            tensor = gpu.at(samples, 16000, WindowSpec(29, 1, "hann", "causal"), anchors, device_resident=True)
        expected = self.extractor.inputs(samples, 16000, specs, anchors)
        for name in specs:
            self.assertIsInstance(observed[name], xp.ndarray)
            np.testing.assert_allclose(xp.asnumpy(observed[name]), expected[name], atol=5e-10)
        self.assertIsInstance(tensor.property("amplitude"), xp.ndarray)
        self.assertEqual(gpu.stats["gpu_coefficient_download_bytes"], 0)
        self.assertGreater(gpu.stats["resident_fft_frames"], 0)
        self.assertGreater(gpu.stats["gpu_audio_upload_bytes"], 0)


if __name__ == "__main__":
    unittest.main()
