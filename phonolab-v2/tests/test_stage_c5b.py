"""Etapa C5-B: limitele estimatorului vs limitele fizice pe semnale sintetice cu adevăr cunoscut, pe toate
rezoluțiile 0.5-240 ms (singure și în multirezoluție), cu ferestrele hann și blackman-harris, și
reconstrucția exactă a STFT pe fiecare rezoluție."""

from __future__ import annotations

import numpy as np
import pytest

from phonolab.measurement import LOBE_HALF_WIDTH, MeasureConfig, analyze, reconstruction_error
from phonolab.tracking import describe

RATE = 16000
SIZES = (0.0005, 0.001, 0.002, 0.004, 0.008, 0.016, 0.032, 0.064, 0.128, 0.24)
T = np.arange(int(0.6 * RATE)) / RATE
TONE = 0.3 * np.cos(2 * np.pi * 1000.3 * T + 0.4)
CHIRP = 0.3 * np.cos(2 * np.pi * (2000 * T + 0.5 * 5000 * T ** 2))


def _points(x, window, sizes, size_s):
    analysis = analyze(x, RATE, MeasureConfig(resolutions_s=sizes, window=window))
    res = [r for r in analysis.resolutions if abs(r.spec.size / RATE - size_s) < 0.5 / RATE + 1e-12][0]
    for result in describe(analysis)["resolutions"]:
        if result["size"] != res.spec.size:
            continue
        parts = [track["arrays"] for track in result["tracks"]]
        if not parts:
            return res, np.zeros(0), np.zeros(0), np.zeros(0, np.int64)
        times = np.concatenate([a["time"] for a in parts])
        freqs = np.concatenate([a["frequency"] for a in parts])
        flags = np.concatenate([a["flags"] for a in parts]).astype(np.int64)
        inside = (times > 0.13) & (times < 0.47)
        return res, times[inside], freqs[inside], flags[inside]


@pytest.mark.parametrize("window", ["hann", "blackman-harris"])
def test_half_millisecond_window_measures_nothing(window):
    """8 samples: the main lobe covers the whole band -- no frequency is measurable, nothing is claimed."""
    _, _, freqs, _ = _points(TONE, window, (0.0005,), 0.0005)
    assert len(freqs) == 0


def test_tone_outside_the_measurable_band_of_a_short_window_is_not_claimed():
    """hann 1 ms (16 samples): lobe half width 2 bins = 2000 Hz; a 1000 Hz tone is below the band."""
    _, _, freqs, _ = _points(TONE, "hann", (0.001,), 0.001)
    assert len(freqs) == 0
    _, _, freqs, flags = _points(0.3 * np.cos(2 * np.pi * 4000.3 * T), "hann", (0.001,), 0.001)
    assert len(freqs) > 0 and np.all(flags == 0) and np.median(np.abs(freqs - 4000.3)) < 0.1


@pytest.mark.parametrize("size", [0.002, 0.004, 0.016, 0.064, 0.128, 0.24])
@pytest.mark.parametrize("window", ["hann", "blackman-harris"])
def test_known_tone_is_measured_at_every_usable_resolution_alone_and_in_multiresolution(window, size):
    lobe = LOBE_HALF_WIDTH[window] * RATE / round(size * RATE)
    if 1000.3 < lobe:
        pytest.skip("below the measurable band of this window (tested above)")
    for sizes in ((size,), SIZES):
        res, _, freqs, flags = _points(TONE, window, sizes, size)
        frames = int(np.sum((res.times > 0.13) & (res.times < 0.47)))
        clean = flags == 0
        assert np.sum(clean) >= 0.95 * frames
        assert np.median(np.abs(freqs[clean] - 1000.3)) < 0.01


@pytest.mark.parametrize("size", [0.004, 0.016, 0.064, 0.24])
def test_chirp_instantaneous_frequency_is_measured_at_the_reassigned_time(size):
    _, times, freqs, flags = _points(CHIRP, "blackman-harris", (size,), size)
    clean = flags == 0
    truth = 2000 + 5000 * times[clean]
    assert np.sum(clean) > 0 and np.median(np.abs(freqs[clean] - truth)) < 0.05


def test_unresolvable_pair_is_flagged_only_with_cross_resolution_evidence():
    """1000 + 1080 Hz: a 4 ms window alone cannot know there are two tones (estimator limit: its points look
    clean); inside the multiresolution the 64-240 ms windows resolve them and the short points are flagged."""
    x = 0.3 * np.cos(2 * np.pi * 1000 * T) + 0.25 * np.cos(2 * np.pi * 1080 * T)
    _, _, _, alone = _points(x, "blackman-harris", (0.004,), 0.004)
    _, _, _, multi = _points(x, "blackman-harris", SIZES, 0.004)
    assert len(alone) > 0 and np.all(alone == 0)
    assert len(multi) > 0 and np.all((multi & (32 | 128)) != 0)
    _, _, freqs, flags = _points(x, "blackman-harris", SIZES, 0.064)
    clean = freqs[flags == 0]
    assert np.sum(np.abs(clean - 1000) < 1) > 100 and np.sum(np.abs(clean - 1080) < 1) > 100


@pytest.mark.parametrize("window", ["hann", "blackman-harris"])
def test_stft_reconstruction_is_exact_at_every_resolution(window):
    noise = np.random.default_rng(5).standard_normal(RATE // 2) * 0.3
    errors = reconstruction_error(analyze(noise, RATE, MeasureConfig(resolutions_s=SIZES, window=window)), noise)
    assert len(errors) == len(SIZES)
    assert max(errors.values()) < 1e-12
