import csv
import hashlib
import json
import shutil
import unicodedata
import wave
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab.augment import plan_augmentations
from phonolab.dataset import DatasetError, load_dataset, make_synthetic_dataset, read_audio, resample_audio


def _dataset(root: Path, rows, details=()):
    wav_directory = root / "wav"
    wav_directory.mkdir(parents=True)
    with (root / "transcript.txt").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="|")
        writer.writerow(("file", "speaker", "phoneme", "emotion", "condition", "split"))
        writer.writerows(rows)
    if details:
        with (root / "transcript.csv").open("w", encoding="utf-8", newline="") as handle:
            fields = list(dict.fromkeys(key for entry in details for key in entry))
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(details)
    for index, row in enumerate(rows):
        samples = np.arange(32, dtype=np.int16) * (index + 1)
        wavfile.write(wav_directory / row[0], 16000, samples + rows[0][1].encode()[0])
    return root


def _native_24(path: Path, pcm: np.ndarray):
    unsigned = pcm.astype(np.uint32).reshape(-1)
    packed = np.column_stack((unsigned, unsigned >> 8, unsigned >> 16)).astype(np.uint8)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(pcm.shape[1])
        handle.setsampwidth(3)
        handle.setframerate(48000)
        handle.writeframes(packed.tobytes())


def test_native_samples_and_explicit_downsampling(tmp_path):
    path = tmp_path / "pcm24.wav"
    native = np.array([[-8388608, 8388607], [47, -38], [0, -1]], dtype=np.int32)
    _native_24(path, native)
    audio = read_audio(path)
    assert audio.sample_rate == 48000
    assert audio.bits == audio.valid_bits == 24
    assert audio.channels == 2
    np.testing.assert_array_equal(audio.pcm, native)
    # Full scale is the default; division by 2**23 is exact, so PCM is recoverable.
    np.testing.assert_array_equal(audio.samples, native / 2**23)
    np.testing.assert_array_equal(audio.samples * 2**23, native.astype(np.float64))
    np.testing.assert_array_equal(audio.normalized(), native / 2**23)
    legacy = read_audio(path, "native")
    np.testing.assert_array_equal(legacy.samples, native.astype(np.float64))
    np.testing.assert_array_equal(legacy.normalized(), audio.samples)
    reduced = resample_audio(audio, 16000)
    assert reduced.resampled and reduced.pcm is None
    assert reduced.original_samples == 3
    assert reduced.nyquist_loss_hz == (8000, 24000)
    upsampled = resample_audio(reduced, 48000)
    assert upsampled.nyquist_loss_hz == (8000, 24000)
    assert read_audio(path).sample_rate == 48000


@pytest.mark.parametrize("dtype", [np.int16, np.int32, np.float32, np.float64])
def test_mono_container_formats(tmp_path, dtype):
    path = tmp_path / "audio.wav"
    if np.issubdtype(dtype, np.integer):
        limit = np.iinfo(dtype)
        original = np.array([limit.min, -1, 0, 1, limit.max], dtype=dtype)
    else:
        original = np.array([-1.25, -0.5, 0, 1.25], dtype=dtype)
    wavfile.write(path, 44100, original)
    audio = read_audio(path)
    assert audio.samples.shape == (len(original), 1)
    assert audio.sample_rate == 44100 and audio.bits == original.itemsize * 8
    if np.issubdtype(dtype, np.integer):
        full_scale = original.astype(np.float64) / 2 ** (original.itemsize * 8 - 1)
        np.testing.assert_array_equal(audio.samples.ravel(), full_scale)
        assert -1.0 <= audio.samples.min() and audio.samples.max() < 1.0
        np.testing.assert_array_equal(audio.pcm.ravel(), original)
        np.testing.assert_array_equal(read_audio(path, "native").samples.ravel(), original)
    else:
        np.testing.assert_array_equal(audio.samples.ravel(), original)
    if np.issubdtype(dtype, np.integer):
        pass
    else:
        assert audio.pcm is None and audio.encoding == "float"


def test_dataset_detects_byte_and_decoded_duplicates_and_label_conflicts(tmp_path):
    rows = [("one.wav", "A", "i", "", "", "train"), ("two.wav", "B", "e", "", "", "test")]
    root = _dataset(tmp_path / "data", rows)
    path = root / "wav" / "two.wav"
    shutil.copyfile(root / "wav" / "one.wav", path)
    with pytest.raises(DatasetError) as caught:
        load_dataset(root)
    assert {issue.code for issue in caught.value.issues} >= {"contradictory_duplicates", "split_conflict"}
    _, pcm = wavfile.read(path)
    wavfile.write(path, 16000, (pcm.astype(np.int32) << 16))
    dataset = load_dataset(root, strict=False)
    assert {record.split for record in dataset.records} == {"test"}
    assert dataset.records[0].file_hash != dataset.records[1].file_hash
    assert dataset.records[0].pcm_hash == dataset.records[1].pcm_hash
    conflict = next(issue for issue in dataset.issues if issue.code == "contradictory_duplicates")
    assert "pcm hash" in conflict.message


def test_cross_root_source_links_and_portable_manifest(tmp_path):
    detail = [{"file": "one.wav", "source_wav": "source/session.wav", "recording": "session", "ctc_confidence": "0.03"}]
    a = _dataset(tmp_path / "a", [("one.wav", "A", "i\u0302", "", "whisper", "train")], detail)
    b = _dataset(tmp_path / "b", [("one.wav", "B", "e", "", "", "test")], [{**detail[0], "source_wav": "original/session.wav"}])
    with pytest.raises(DatasetError, match="leak"):
        load_dataset([a, b])
    dataset = load_dataset([a, b], strict=False, label_aliases={"î": "ɨ"})
    assert dataset.records[0].phoneme == "ɨ"
    assert dataset.records[0].condition == "whisper"
    assert dataset.records[0].source == dataset.records[1].source
    assert "recording-path:source/session.wav" in dataset.records[0].source_aliases
    assert "recording-path:original/session.wav" in dataset.records[1].source_aliases
    assert "uncertain_alignment" in {issue.code for issue in dataset.issues}
    new_a = shutil.copytree(a, tmp_path / "copy-a")
    new_b = shutil.copytree(b, tmp_path / "copy-b")
    assert load_dataset([new_a, new_b], strict=False, label_aliases={"î": "ɨ"}).fingerprint == dataset.fingerprint


def test_missing_source_provenance_uses_audio_instead_of_local_filename(tmp_path):
    a = _dataset(tmp_path / "a", [("1.wav", "A", "i", "", "", "train")])
    b = _dataset(tmp_path / "b", [("1.wav", "B", "i", "", "", "test")])
    first = load_dataset(a).records[0]
    second = load_dataset(b).records[0]
    assert first.id == second.id
    assert first.source != second.source
    assert first.source.endswith(first.pcm_hash)


def test_client_identity_and_automatic_split_grouping(tmp_path):
    rows = [(f"{index}.wav", f"alias{index}", "a" if index % 2 else "o", "", "", "") for index in range(10)]
    details = [{"file": row[0], "source_client_id": f"client{index // 2}"} for index, row in enumerate(rows)]
    dataset_path = _dataset(tmp_path / "data", rows, details)
    dataset = load_dataset(dataset_path, seed=92)
    assert dataset.fingerprint == load_dataset(dataset_path, seed=92).fingerprint
    assert all(dataset.by_split(split) for split in ("train", "validation", "test"))
    for index in range(0, len(rows), 2):
        first, second = dataset.records[index:index + 2]
        assert first.speaker == second.speaker and first.split == second.split and first.group == second.group
    speakers_by_split = [set(record.speaker for record in dataset.by_split(split)) for split in ("train", "val", "test")]
    assert not speakers_by_split[0] & speakers_by_split[1]
    assert not speakers_by_split[0] & speakers_by_split[2]
    assert not speakers_by_split[1] & speakers_by_split[2]


def test_variants_keep_sources_and_realize_known_perturbations(tmp_path):
    dataset = load_dataset(make_synthetic_dataset(tmp_path / "synthetic", speakers=5, repeats=1))
    natural = dataset.records[0]
    original_hash = hashlib.sha256(natural.path.read_bytes()).digest()
    specs = [{"kind": "gain", "db": 6}, {"kind": "white_noise", "snr_db": 12},
             {"kind": "mixture", "relative_db": [-20, -10, -6, 6, 10, 20]}, "silence"]
    variants = plan_augmentations(dataset, specs, seed=42, splits=("train",))
    assert variants == plan_augmentations(dataset, specs, seed=42, splits=("train",))
    assert variants != plan_augmentations(dataset, specs, seed=43, splits=("train",))
    by_kind = {item.kind: item for item in reversed(variants) if item.base.id == natural.id}
    source = natural.load().samples
    np.testing.assert_allclose(by_kind["gain"].load().samples, source * 10**(6 / 20))
    noisy = by_kind["white_noise"].load().samples
    np.testing.assert_array_equal(noisy, by_kind["white_noise"].load().samples)
    measured_snr = 10 * np.log10(np.mean(source**2) / np.mean((noisy - source)**2))
    assert measured_snr == pytest.approx(12)
    mixes = [item for item in variants if item.kind == "mixture" and item.base.id == natural.id]
    assert {item.parameters["relative_db"] for item in mixes} == {-20, -10, -6, 6, 10, 20}
    for mix in mixes:
        assert len(mix.origin_ids) == len(mix.labels) == 2
        assert all(record.split == "train" for record in mix.audio_records)
        assert all(record.speaker in mix.speakers for record in mix.audio_records)
        assert np.isfinite(mix.load().samples).all()
    assert all(item.origin == "synthetic" and item.origin_evidence.startswith("deterministic_augmentation:")
               for item in variants)
    assert by_kind["silence"].labels == () and by_kind["silence"].background
    assert not np.any(by_kind["silence"].load().samples)
    assert hashlib.sha256(natural.path.read_bytes()).digest() == original_hash


def test_synthetic_fixture_contains_expected_ratio_and_all_classes(tmp_path):
    labels = ("a", "e", "i", "o", "u", "â", "ă")
    dataset = load_dataset(make_synthetic_dataset(tmp_path / "synthetic", speakers=3, repeats=1, labels=labels))
    assert set(dataset.labels) == set(labels)
    for split in ("train", "val", "test"):
        assert len(dataset.by_split(split)) == 7
        assert all(record.synthetic for record in dataset.by_split(split))
    for record in dataset.records:
        frames = record.load().samples[:512, 0]
        spectrum = np.fft.rfft(frames)
        measured = abs(spectrum[48]) / abs(spectrum[16])
        assert measured == pytest.approx(float(record.metadata["fixture_ratio"]), abs=0.035)


def test_duration_and_pitch_perturbations_are_independent(tmp_path):
    dataset = load_dataset(make_synthetic_dataset(tmp_path / "synthetic", speakers=3, repeats=1))
    natural = dataset.records[0]
    variants = plan_augmentations(dataset, [{"kind": "duration", "factor": 1.5}, {"kind": "pitch", "semitones": 12}], splits=("train",))
    durations = {item.kind: item.load() for item in variants if item.base.id == natural.id}
    assert durations["duration"].frames == round(natural.frames * 1.5)
    assert durations["pitch"].frames == natural.frames
    for kind, expected in (("duration", 500), ("pitch", 1000)):
        waveform = durations[kind].samples[:, 0]
        detected = np.argmax(abs(np.fft.rfft(waveform))) * natural.sample_rate / len(waveform)
        assert detected == pytest.approx(expected, abs=20)


def test_provenance_requires_declaration_or_original_common_voice_metadata(tmp_path):
    rows = [(f"{index}.wav", f"speaker{index}", "ə", "", "", "train") for index in range(7)]
    details = [
        {"file": "0.wav", "audio_origin": "natural"},
        {"file": "1.wav", "provenance": "text-to-speech", "synthetic": "yes"},
        {"file": "2.wav", "synthetic": "true"},
        {"file": "3.wav", "synthetic": "false"},
        {"file": "4.wav", "provenance": "Common Voice", "client_id": "voice4", "path": "clips/cv_4.mp3"},
        {"file": "5.wav", "dataset_provider": "Common Voice", "client_id": "voice5"},
        {"file": "6.wav", "audio_origin": "natural", "is_tts": "true"},
    ]
    root = _dataset(tmp_path / "data", rows, details)
    dataset = load_dataset(root)
    assert [record.origin for record in dataset.records] == ["natural", "tts", "synthetic", "unknown", "natural", "unknown", "unknown"]
    assert dataset.provenance_counts == {"natural": 2, "tts": 1, "synthetic": 1, "unknown": 3}
    assert dataset.records[4].source_client_id == "voice4"
    assert dataset.records[4].source == "recording:cv_4.mp3"
    assert dataset.records[4].origin_evidence == "declared_common_voice_with_source_and_client"
    assert dataset.records[5].origin_evidence == "incomplete_common_voice_provenance"
    assert {issue.code for issue in dataset.issues} >= {"unverified_provenance", "conflicting_provenance"}


def test_declared_provenance_and_explicit_background_do_not_infer_phoneme_meanings(tmp_path):
    rows = [
        ("ordinary.wav", "s1", "silence", "", "noise", "train"),
        ("metadata.wav", "s2", "noise control", "", "", "train"),
        ("empty.wav", "s3", "", "", "background", "train"),
        ("ipa.wav", "s4", "t͡ʃ", "", "", "train"),
    ]
    details = [{"file": "metadata.wav", "role": "background"}, {"file": "ipa.wav", "audio_origin": "tts"}]
    root = _dataset(tmp_path / "data", rows, details)
    (root / "dataset.json").write_text(json.dumps({"provenance": "natural", "language": "el"}), encoding="utf-8")
    dataset = load_dataset(root)
    assert dataset.labels == ("silence", "t͡ʃ")
    by_filename = {record.path.name: record for record in dataset.records}
    assert {name: record.background for name, record in by_filename.items()} == {
        "ordinary.wav": False, "metadata.wav": True, "empty.wav": True, "ipa.wav": False,
    }
    assert {name: record.origin for name, record in by_filename.items()} == {
        "ordinary.wav": "natural", "metadata.wav": "natural", "empty.wav": "natural", "ipa.wav": "tts",
    }
    assert by_filename["ordinary.wav"].origin_evidence == "dataset_declaration"
    assert all(record.language == "el" for record in dataset.records)
    variants = plan_augmentations(dataset, {"kind": "mix_phonemes", "relative_db": 6})
    assert len(variants) == 2
    assert all(variant.labels == ("silence", "t͡ʃ") for variant in variants)


def test_undeclared_empty_phoneme_and_cyclic_aliases_are_rejected(tmp_path):
    root = _dataset(tmp_path / "unlabeled", [("1.wav", "A", "", "", "", "train")])
    with pytest.raises(DatasetError, match="Empty phoneme"):
        load_dataset(root)
    with pytest.raises(DatasetError, match="label-alias cycle"):
        load_dataset(root, label_aliases={"ɹ": "r", "r": "ɹ"})


_IPA_FIXTURE = (
    "a", "i", "o", "y", "ə", "ɨ", "æ", "ɐ", "ɯ", "ɲ", "t͡ʃ", "d͡ʒ", "ɹ", "ɖ", "ç", "ʎ", "ʙ", "kʼ", "ǃ", "ˈv",
    "n̥", "ə̆", "ŋ̊", "qʰ", "ɬ", "ħ", "ʕ", "ʟ", "ɸ", "ʃ", "ʒ", "ɣ", "ʰ", "ø", "n\u0303", "a\u0303", "ɦ", "ʈ͡ʂ", "ʔ", "˥",
)


@pytest.mark.parametrize("count", [40, 100, 200])
def test_dynamic_inventory_preserves_ipa_and_scales_through_two_hundred_classes(tmp_path, count):
    labels = (*_IPA_FIXTURE, *(f"class-{index:03d}·{_IPA_FIXTURE[index % 40]}" for index in range(40, count)))
    root = make_synthetic_dataset(tmp_path / f"fixture-{count}", speakers=3, repeats=1, sample_rate=2000, labels=labels)
    dataset = load_dataset(root)
    expected = {unicodedata.normalize("NFC", label) for label in labels}
    assert set(dataset.labels) == expected and len(dataset.labels) == count
    assert dataset.provenance_counts == {"natural": 0, "tts": 0, "synthetic": count * 3, "unknown": 0}
    for split in ("train", "validation", "test"):
        assert {record.phoneme for record in dataset.by_split(split)} == expected


def test_adding_a_disjoint_root_expands_labels_without_changing_original_examples(tmp_path):
    first = make_synthetic_dataset(tmp_path / "first", seed=1, speakers=3, repeats=1, labels=("ɨ", "u", "ə"))
    second = make_synthetic_dataset(tmp_path / "second", seed=2, speakers=3, repeats=1, labels=("ã", "t͡s", "ãɲ"))
    given = load_dataset(first)
    extended = load_dataset([first, second])
    assert extended.records[:len(given.records)] == given.records
    assert set(extended.labels) == {*given.labels, "ã", "t͡s", "ãɲ"}
    assert extended.fingerprint != given.fingerprint
    assert set(extended.speakers) >= set(given.speakers)


def test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate(tmp_path):
    root = make_synthetic_dataset(tmp_path / "backgrounds", sample_rate=2000, speakers=3, repeats=1)
    dataset = load_dataset(root)
    variants = plan_augmentations(dataset, ("silence", "noise_only", "tone", "no_voice"), splits=("train",))
    first = dataset.by_split("train")[0].id
    distinct = {item.kind: item for item in variants if item.base.id == first}
    assert set(distinct) == {"silence", "noise_only", "tone", "no_voice"}
    for kind, variant in distinct.items():
        assert variant.labels == () and variant.condition == f"aug:{kind}" and variant.background
        assert variant.origin == "synthetic"
    output = {kind: item.load().normalized()[:, 0] for kind, item in distinct.items()}
    assert not np.any(output["silence"])
    assert np.isfinite(output["tone"]).all()
    energies = {kind: np.abs(np.fft.rfft(output[kind])) ** 2 for kind in ("noise_only", "no_voice")}
    band = (np.fft.rfftfreq(len(output["no_voice"])) * 2 >= 0.06) & (np.fft.rfftfreq(len(output["no_voice"])) * 2 <= 0.36)
    fractions = {kind: values[band].sum() / values.sum() for kind, values in energies.items()}
    assert fractions["no_voice"] > fractions["noise_only"] + 0.35
