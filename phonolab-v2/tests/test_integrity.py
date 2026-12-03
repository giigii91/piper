"""Spectral integrity across PCM encodings and multi-label dataset parsing."""

import json
import subprocess
import sys

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab.benchcorpus import CorpusSpec, write_dataset
from phonolab.dataset import load_dataset, pcm_from_full_scale, pcm_full_scale, read_audio
from phonolab.fourier import reconstruction_report


@pytest.mark.parametrize("dtype, bits", [(np.uint8, 8), (np.int16, 16), (np.int32, 32)])
def test_integer_pcm_scaling_is_exactly_invertible(dtype, bits):
    info = np.iinfo(dtype)
    pcm = np.random.default_rng(bits).integers(info.min, info.max, 4096, endpoint=True).astype(dtype)
    pcm[:2] = info.min, info.max
    values = pcm_full_scale(pcm, bits)
    assert values.min() >= -1.0 and values.max() < 1.0
    np.testing.assert_array_equal(pcm_from_full_scale(values, bits), pcm.astype(np.float64))


@pytest.mark.parametrize("dtype, bits", [(np.int16, 16), (np.int32, 32), (np.float32, 32)])
def test_wav_fft_and_stft_reconstruct_the_original_samples(tmp_path, dtype, bits):
    rng = np.random.default_rng(7)
    if np.issubdtype(dtype, np.integer):
        info = np.iinfo(dtype)
        data = rng.integers(info.min // 2, info.max // 2, (3000, 2)).astype(dtype)
    else:
        data = (rng.standard_normal((3000, 2)) * 0.2).astype(dtype)
    path = tmp_path / "x.wav"
    wavfile.write(path, 16000, data)
    audio = read_audio(path)
    assert audio.scale == "full_scale" and np.max(np.abs(audio.samples)) <= 1.0
    integer = audio.pcm is not None
    report = reconstruction_report(audio.samples, 16000, pcm=audio.pcm if integer else None, size=256, hop=1,
                                   window="hann", pcm_bits=bits if integer else None)
    exact = report["float64"]
    assert exact["fft_ifft"]["max_absolute_error"] < 1e-14
    assert exact["stft_istft"]["max_absolute_error"] < 1e-12
    if integer:
        assert exact["fft_ifft"]["integer_pcm_recovered_exactly_after_rounding"]
        assert exact["stft_istft"]["integer_pcm_recovered_exactly_after_rounding"]
    # Float32 is a documented, measured loss; never presented as exact.
    assert report["float32"]["fft_ifft"]["max_absolute_error"] < 1e-5


def test_verify_command_reports_exact_integer_recovery_in_full_scale(tmp_path):
    data = np.random.default_rng(3).integers(-32768, 32767, 4000).astype(np.int16)
    wavfile.write(tmp_path / "a.wav", 16000, data)
    output = tmp_path / "verify.json"
    subprocess.run([sys.executable, "-m", "phonolab", "verify", "--wav", str(tmp_path / "a.wav"), "--size", "256",
                    "--device", "cpu", "--output", str(output)], check=True, capture_output=True)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["input_scale"] == "full_scale"
    assert report["float64"]["fft_ifft"]["integer_pcm_recovered_exactly_after_rounding"] is True


def test_overlapping_phonemes_are_two_labels_not_a_combined_class(tmp_path):
    spec = CorpusSpec(classes=3, speakers=3, takes=1, conditions=("clean", "overlap"), overlap_pairs=2,
                      labels=("ɑ", "ʃ", "ŋ"), duration=0.05)
    root = write_dataset(tmp_path / "corpus", spec)
    dataset = load_dataset(root)
    assert set(dataset.labels) == {"ɑ", "ʃ", "ŋ"}
    overlaps = [record for record in dataset.records if record.condition == "overlap"]
    assert overlaps and all(len(record.labels) == 2 for record in overlaps)
    assert not any("+" in label for label in dataset.labels)
    # Disabling the separator turns each combination into one opaque class (explicit, opt-in).
    opaque = load_dataset(root, label_separator=None)
    assert any("+" in label for label in opaque.labels)


def test_new_class_extends_the_vocabulary_without_code_changes(tmp_path):
    base = load_dataset(write_dataset(tmp_path / "a", CorpusSpec(classes=2, speakers=3, takes=1, duration=0.05,
                                                                   conditions=("clean",), labels=("x", "y"))))
    extended = load_dataset(write_dataset(tmp_path / "b", CorpusSpec(classes=3, speakers=3, takes=1, duration=0.05,
                                                                       conditions=("clean",),
                                                                       labels=("x", "y", "日"))))
    assert set(base.labels) == {"x", "y"} and set(extended.labels) == {"x", "y", "日"}
