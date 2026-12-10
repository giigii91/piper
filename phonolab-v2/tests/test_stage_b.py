"""Stage B: real speaker identities (Common Voice client_id), negative corpora, dataset audit."""

import csv
import json
import shutil
import subprocess
from math import gcd

import numpy as np
import pytest
from scipy.io import wavfile
from scipy.signal import resample_poly

from phonolab.cli import main
from phonolab.dataset import DatasetError, load_dataset, make_synthetic_dataset, read_audio
from phonolab.dataset_audit import audit_dataset, zero_error_bound
from phonolab.negatives import NegativeImportError, import_negatives
from phonolab.speakers import SpeakerLinkError, best_alignment, clip_stem, decode_clip, link_speakers, read_common_voice

RATE_CLIP, RATE = 48000, 16000


def _pcm(signal):
    return np.rint(np.clip(signal, -1, 1) * 32767).astype(np.int16)


def _write_table(path, header, rows, delimiter="\t"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def _segment(clip, start, length):
    divisor = gcd(RATE, RATE_CLIP)
    resampled = resample_poly(clip / 32767.0, RATE // divisor, RATE_CLIP // divisor)
    return _pcm(resampled[start:start + length])


@pytest.fixture
def common_voice(tmp_path):
    """Six clips of three contributors and a phonetic corpus cut from them."""
    rng = np.random.default_rng(7)
    clips_dir = tmp_path / "clips"
    clips_dir.mkdir()
    clients = {f"common_voice_ro_{index}": f"client{index // 2}" for index in range(6)}
    clips = {}
    for stem in clients:
        clip = _pcm(0.3 * rng.standard_normal(RATE_CLIP))
        wavfile.write(clips_dir / f"{stem}.wav", RATE_CLIP, clip)
        clips[stem] = clip
    _write_table(tmp_path / "validated.tsv",
                 ["client_id", "path", "sentence_id", "sentence", "up_votes", "down_votes", "age", "gender", "accents", "locale"],
                 [[clients[stem], f"{stem}.mp3", "s", f"propozitia {stem[-1]}", "2", "0", "twenties",
                   "female_feminine" if clients[stem] != "client1" else "male_masculine", "", "ro"] for stem in list(clients)[:4]])
    _write_table(tmp_path / "other.tsv", ["client_id", "path", "sentence", "up_votes", "down_votes", "age", "gender", "accent", "locale"],
                 [[clients[stem], f"{stem}.mp3", f"propozitia {stem[-1]}", "1", "0", "", "", "", "ro"] for stem in list(clients)[4:]])
    root = tmp_path / "foneme"
    (root / "wav").mkdir(parents=True)
    rows, details = [], []
    plan = [  # file, speaker column, source clip, csv path column, split
        ("1.wav", "common_voice_ro_0", "common_voice_ro_0", "", "train"),
        ("2.wav", "common_voice_ro_1", "common_voice_ro_1", "", "test"),       # same person as clip 0: leakage
        ("common_voice_ro_2_0001.wav", "rec2", "common_voice_ro_2", "", "train"),
        ("4.wav", "rec3", "common_voice_ro_3", "clips/common_voice_ro_3.mp3", "val"),
        ("5.wav", "rec4", "common_voice_ro_4", "", "train"),                   # audio match only
        ("6.wav", "rec5", "common_voice_ro_5", "", "train"),                   # audio match only
    ]
    for index, (name, speaker, stem, path, split) in enumerate(plan):
        wavfile.write(root / "wav" / name, RATE, _segment(clips[stem], 1000 + 300 * index, 2400))
        rows.append([name, speaker, "a" if index % 2 else "e", "", "", split])
        details.append({"file": name, "path": path})
    _write_table(root / "transcript.txt", ["file", "speaker", "phoneme", "emotion", "condition", "split"], rows, "|")
    _write_table(root / "transcript.csv", ["file", "path"], [[entry["file"], entry["path"]] for entry in details], ",")
    return {"root": root, "tables": [tmp_path / "validated.tsv", tmp_path / "other.tsv"], "clips": clips_dir,
            "clients": clients, "raw": clips}


def test_common_voice_tables_index_clip_stems_and_report_contradictions(tmp_path, common_voice):
    index = read_common_voice(common_voice["tables"])
    assert len(index.clips) == 6 and index.clips["common_voice_ro_5"].client_id == "client2"
    assert index.clips["common_voice_ro_2"].profile["speaker_gender"] == "male_masculine"
    assert clip_stem("clips\\common_voice_ro_3.mp3") == "common_voice_ro_3" and clip_stem("x.wav.mp3") == "x"
    _write_table(tmp_path / "bad.tsv", ["client_id", "path"], [["someone_else", "common_voice_ro_0.mp3"]])
    contradicted = read_common_voice([*common_voice["tables"], tmp_path / "bad.tsv"])
    assert "common_voice_ro_0" not in contradicted.clips and contradicted.conflicts[0]["clip"] == "common_voice_ro_0"
    with pytest.raises(SpeakerLinkError):
        _write_table(tmp_path / "nohead.tsv", ["path"], [["a.mp3"]])
        read_common_voice([tmp_path / "nohead.tsv"])


def test_textual_evidence_links_segments_without_inventing_identities(tmp_path, common_voice):
    report = link_speakers(common_voice["root"], common_voice["tables"], report=tmp_path / "r")
    assert report["segments"] == {"total": 6, "linked": 4, "conflict": 0, "unlinked": 2}
    assert report["linked_by_evidence"] == {"speaker_column": 2, "file_name_prefix": 1, "metadata": 1}
    assert report["unlinked_reasons"] == {"no_evidence": 2}
    assert report["persons"]["client_ids"] == 2
    assert report["declared_split_leakage"]["persons_in_several_splits"] == 2
    proposed = list(csv.DictReader((tmp_path / "r" / "transcript.proposed.csv").open(encoding="utf-8")))
    by_file = {row["file"]: row for row in proposed}
    assert by_file["1.wav"]["source_client_id"] == "client0" and by_file["5.wav"].get("source_client_id", "") == ""
    assert not (common_voice["root"] / "transcript.csv.before-speakers").exists()


def test_audio_matching_links_the_remaining_segments_uniquely(tmp_path, common_voice):
    report = link_speakers(common_voice["root"], common_voice["tables"], clips=common_voice["clips"], report=tmp_path / "r")
    assert report["segments"]["linked"] == 6 and report["linked_by_evidence"]["audio_match"] == 2
    assert report["persons"]["client_ids"] == 3 and report["persons"]["clips_per_person"]["max"] == 2
    rows = {row["file"]: row for row in csv.DictReader((tmp_path / "r" / "transcript.proposed.csv").open(encoding="utf-8"))}
    assert float(rows["5.wav"]["speaker_link_correlation"]) > 0.999
    assert abs(float(rows["5.wav"]["speaker_link_offset_seconds"]) - (1000 + 1200) / RATE) < 1e-9


def test_identical_candidate_clips_are_an_ambiguous_match_not_a_choice(tmp_path, common_voice):
    shutil.copy(common_voice["clips"] / "common_voice_ro_4.wav", common_voice["clips"] / "common_voice_ro_0.wav")
    report = link_speakers(common_voice["root"], common_voice["tables"], clips=common_voice["clips"], report=tmp_path / "r")
    reasons = {item["file"]: item["reason"] for item in report["conflicts"]}
    assert reasons["5.wav"].startswith("ambiguous_audio_match")


def test_conflicting_evidence_and_existing_client_ids_are_conflicts(tmp_path, common_voice):
    root = common_voice["root"]
    _write_table(root / "transcript.csv", ["file", "path", "source_client_id"],
                 [["1.wav", "common_voice_ro_2.mp3", ""], ["2.wav", "", "not_client0"]], ",")
    report = link_speakers(root, common_voice["tables"], report=tmp_path / "r")
    reasons = {item["file"]: item["reason"] for item in report["conflicts"]}
    assert reasons == {"1.wav": "evidence_names_different_clips", "2.wav": "existing_client_id_differs"}


def test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons(tmp_path, common_voice):
    root = common_voice["root"]
    original = (root / "transcript.csv").read_bytes()
    link_speakers(root, common_voice["tables"], clips=common_voice["clips"], report=tmp_path / "r", apply=True)
    assert any(path.read_bytes() == original for path in root.glob("transcript.csv.before-speakers-*"))
    with pytest.raises(DatasetError, match="leak"):
        load_dataset(root)  # declared splits put client0 (and client1) in two partitions
    link_speakers(root, common_voice["tables"], clips=common_voice["clips"], report=tmp_path / "r2", apply=True, resplit=True)
    dataset = load_dataset(root)
    assert dataset.speaker_units["client_id"] == 6 and len(dataset.speakers) == 3
    splits = {}
    for record in dataset.records:
        splits.setdefault(record.speaker, set()).add(record.split)
    assert all(len(found) == 1 for found in splits.values())
    assert list(root.glob("transcript.txt.before-resplit-*"))


def test_unlinked_segments_can_be_declared_source_recordings(tmp_path, common_voice):
    root = common_voice["root"]
    link_speakers(root, common_voice["tables"], unlinked_unit="source_recording", report=tmp_path / "r", apply=True,
                  resplit=True)
    dataset = load_dataset(root)
    units = {record.file: record.speaker_unit for record in dataset.records}
    assert units["5.wav"] == "source_recording" and units["1.wav"] == "client_id"
    with pytest.raises(SpeakerLinkError):
        link_speakers(root, common_voice["tables"], report=tmp_path / "x", resplit=True)


def test_best_alignment_finds_the_offset_and_rejects_unrelated_audio():
    rng = np.random.default_rng(1)
    clip = rng.standard_normal(5000)
    score, offset = best_alignment(clip, 0.5 * clip[1234:1834])
    assert score > 0.999999 and offset == 1234
    assert best_alignment(clip, rng.standard_normal(600))[0] < 0.3


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg unavailable")
def test_compressed_clips_are_decoded_at_their_native_rate_and_matched(tmp_path, common_voice):
    source = common_voice["clips"] / "common_voice_ro_4.wav"
    mp3 = tmp_path / "mp3"
    mp3.mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(source), "-b:a", "128k", str(mp3 / "common_voice_ro_4.mp3")], check=True)
    samples, rate = decode_clip(mp3 / "common_voice_ro_4.mp3", "ffmpeg")
    assert rate == RATE_CLIP and abs(len(samples) - RATE_CLIP) < 3000
    # A segment cut from the decoded MP3 (as a segmentation pipeline would) is matched in the MP3 itself.
    divisor = gcd(RATE, RATE_CLIP)
    segment = _pcm(resample_poly(samples, RATE // divisor, RATE_CLIP // divisor)[2000:4400])
    wavfile.write(common_voice["root"] / "wav" / "5.wav", RATE, segment)
    report = link_speakers(common_voice["root"], common_voice["tables"], clips=mp3, decoder="ffmpeg", report=tmp_path / "r")
    assert report["linked_by_evidence"].get("audio_match") == 1


# ----------------------------------------------------------------------------------------- negatives

def _wav(path, seconds=0.5, rate=44100, seed=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, rate, _pcm(0.2 * np.random.default_rng(seed).standard_normal(int(seconds * rate))))


@pytest.fixture
def esc50(tmp_path):
    source = tmp_path / "ESC-50"
    rows = [("1-100-A-0.wav", 1, 0, "dog", "100"), ("1-100-B-0.wav", 1, 0, "dog", "100"),
            ("4-200-A-1.wav", 4, 1, "keyboard_typing", "200"), ("2-300-A-2.wav", 2, 2, "laughing", "300"),
            ("5-400-A-3.wav", 5, 3, "rain", "400"), ("4-100-C-0.wav", 4, 0, "dog", "100")]
    for index, (name, *_rest) in enumerate(rows):
        _wav(source / "audio" / name, seed=index)
    _write_table(source / "meta" / "esc50.csv", ["filename", "fold", "target", "category", "esc10", "src_file", "take"],
                 [[name, fold, target, category, "False", src, "A"] for name, fold, target, category, src in rows], ",")
    return source


def test_esc50_requires_the_licence_and_keeps_groups_inside_one_role(tmp_path, esc50):
    with pytest.raises(NegativeImportError, match="CC BY-NC 3.0"):
        import_negatives("esc50", esc50, tmp_path / "neg")
    report = import_negatives("esc50", esc50, tmp_path / "neg", accept_license="CC BY-NC 3.0")
    assert report["excluded"] == {"human_vocal_non_speech": 1}
    assert report["groups_spanning_roles"] == 0 and report["groups_moved_to_a_later_role"] == 2
    roles = {row["file"]: row["negative_role"] for row in csv.DictReader((tmp_path / "neg" / "transcript.csv").open(encoding="utf-8"))}
    assert set(roles.values()) == {"validation", "final"}  # the dog group spans folds 1 and 4 -> validation
    assert all(role == "validation" for name, role in roles.items() if "/dog/" in name)
    dataset = load_dataset(tmp_path / "neg")
    assert all(record.background and not record.labels for record in dataset.records)
    assert {record.split for record in dataset.records if "rain" in record.file} == {"test"}
    assert {record.metadata["license"] for record in dataset.records} == {"CC BY-NC 3.0"}


def test_human_vocal_sounds_are_an_explicit_separate_group(tmp_path, esc50):
    report = import_negatives("esc50", esc50, tmp_path / "neg", accept_license="CC BY-NC 3.0", include_human_vocal=True)
    assert report["excluded"] == {}
    rows = list(csv.DictReader((tmp_path / "neg" / "transcript.csv").open(encoding="utf-8")))
    laughing = [row for row in rows if row["noise_category"].endswith("laughing")]
    assert laughing[0]["human_vocal"] == "true" and laughing[0]["noise_group"] == "human_vocal"


def test_fsd50k_excludes_speech_labels_and_unaccepted_clip_licences(tmp_path):
    source = tmp_path / "FSD50K"
    dev = [("1", "Typing,Computer_keyboard", "train"), ("2", "Male_speech_and_man_speaking,Speech,Human_voice", "train"),
           ("3", "Wind", "val"), ("5", "Rain", "train"), ("6", "Laughter,Human_voice", "train")]
    evaluation = [("4", "Rain")]
    (source / "FSD50K.ground_truth").mkdir(parents=True)
    _write_table(source / "FSD50K.ground_truth" / "dev.csv", ["fname", "labels", "mids", "split"],
                 [[name, labels, "", split] for name, labels, split in dev], ",")
    _write_table(source / "FSD50K.ground_truth" / "eval.csv", ["fname", "labels", "mids"], [[n, l, ""] for n, l in evaluation], ",")
    cc0, by, nc = ("http://creativecommons.org/publicdomain/zero/1.0/", "http://creativecommons.org/licenses/by/3.0/",
                   "http://creativecommons.org/licenses/by-nc/3.0/")
    (source / "FSD50K.metadata").mkdir()
    (source / "FSD50K.metadata" / "dev_clips_info_FSD50K.json").write_text(json.dumps(
        {"1": {"license": by, "uploader": "u2"}, "2": {"license": cc0, "uploader": "u3"}, "3": {"license": nc, "uploader": "u4"},
         "5": {"license": cc0, "uploader": "u1"}, "6": {"license": cc0, "uploader": "u5"}}), encoding="utf-8")
    (source / "FSD50K.metadata" / "eval_clips_info_FSD50K.json").write_text(json.dumps({"4": {"license": cc0, "uploader": "u1"}}),
                                                                           encoding="utf-8")
    for name, *_ in dev:
        _wav(source / "FSD50K.dev_audio" / f"{name}.wav", seed=int(name))
    _wav(source / "FSD50K.eval_audio" / "4.wav", seed=4)
    with pytest.raises(NegativeImportError):
        import_negatives("fsd50k", source, tmp_path / "neg")
    report = import_negatives("fsd50k", source, tmp_path / "neg", accept_license="CC0,CC-BY")
    # ST-24 (L09): the exact licence and its version are recorded; "CC-BY" accepts exactly CC-BY, any version
    assert report["excluded"] == {"speech_or_voice_label": 2, "license_not_accepted:CC-BY-NC-3.0": 1}
    rows = {row["source_file"]: row for row in csv.DictReader((tmp_path / "neg" / "transcript.csv").open(encoding="utf-8"))}
    assert rows["FSD50K.dev_audio/1.wav"]["negative_role"] == "discovery"
    # Uploader u1 has a dev/train clip and an eval clip: the whole group goes to the final role.
    assert rows["FSD50K.dev_audio/5.wav"]["negative_role"] == rows["FSD50K.eval_audio/4.wav"]["negative_role"] == "final"
    assert rows["FSD50K.dev_audio/1.wav"]["license"] == "CC-BY-3.0"


def test_musan_imports_noise_and_vocal_free_music_only(tmp_path):
    source = tmp_path / "musan"
    for path in ("noise/free-sound/n1.wav", "noise/free-sound/n2.wav", "music/fma/m1.wav", "music/fma/m2.wav",
                 "music/fma/m3.wav", "speech/librivox/s1.wav", "noise/sound-bible/x.wav"):
        _wav(source / path, rate=16000)
    (source / "noise/free-sound/LICENSE").write_text("Various Creative Commons licenses\n", encoding="utf-8")
    (source / "music/fma/LICENSE").write_text("CC-BY\n", encoding="utf-8")
    (source / "music/fma/ANNOTATIONS").write_text("m1 rock Y artist\nm2 classical N composer\n", encoding="utf-8")
    with pytest.raises(NegativeImportError):
        import_negatives("musan", source, tmp_path / "neg", accept_license="CC0")
    report = import_negatives("musan", source, tmp_path / "neg", accept_license="musan-per-directory")
    assert report["total_files"] == 3
    assert report["excluded"] == {"speech_directory_not_imported": 1, "music_with_vocals": 1,
                                  "music_without_vocals_annotation": 1, "missing_license_file": 1}


def test_own_recordings_chunking_resampling_and_incremental_update(tmp_path):
    source = tmp_path / "own"
    _wav(source / "keyboard" / "k1.wav", seconds=2.5, rate=16000, seed=1)
    _wav(source / "fan" / "f1.wav", seconds=0.3, rate=16000, seed=2)
    with pytest.raises(NegativeImportError, match="licence"):
        import_negatives("folder", source, tmp_path / "neg")
    report = import_negatives("folder", source, tmp_path / "neg", license_text="own recording", chunk_seconds=1.0)
    assert report["total_files"] == 4  # 1 s + 1 s + 0.5 s chunks, plus the short fan file
    original = read_audio(source / "keyboard" / "k1.wav").pcm[:, 0]
    rows = [row for row in csv.DictReader((tmp_path / "neg" / "transcript.csv").open(encoding="utf-8")) if "k1" in row["file"]]
    pieces = [read_audio(tmp_path / "neg" / "wav" / row["file"]).pcm[:, 0] for row in sorted(rows, key=lambda r: float(r["chunk_start_seconds"]))]
    assert np.array_equal(np.concatenate(pieces), original)  # exact slices, nothing lost or altered
    assert len({row["negative_role"] for row in rows}) == 1
    _wav(source / "fan" / "f2.wav", seconds=0.3, rate=16000, seed=3)
    with pytest.raises(NegativeImportError, match="--update"):
        import_negatives("folder", source, tmp_path / "neg", license_text="own recording", chunk_seconds=1.0)
    again = import_negatives("folder", source, tmp_path / "neg", license_text="own recording", chunk_seconds=1.0, update=True)
    assert sum(again["added"]["files"].values()) == 1 and again["total_files"] == 5
    resampled = import_negatives("folder", source, tmp_path / "neg16", license_text="own", sample_rate=8000)
    assert resampled["total_files"] == 3 and read_audio(next((tmp_path / "neg16" / "wav").rglob("*.wav"))).sample_rate == 8000


# ----------------------------------------------------------------------------------------- dataset audit

def test_dataset_audit_reports_units_negatives_bounds_and_previous_use(tmp_path, esc50):
    speech = make_synthetic_dataset(tmp_path / "speech", speakers=10, repeats=2)
    import_negatives("esc50", esc50, tmp_path / "neg", accept_license="CC BY-NC 3.0")
    report = audit_dataset([speech, tmp_path / "neg"], tmp_path / "audit", expected_negatives=("keyboard", "rain", "wind"))
    assert report["identity"]["analysis_level"] == "persons"
    assert report["leakage"]["persons_in_several_splits"] == 0 and report["negatives"]["groups_spanning_splits"] == 0
    assert report["negatives"]["missing_for_discovery"] == ["keyboard", "rain", "wind"]
    assert report["negatives"]["expected_categories"]["keyboard"]["val"] is True
    label = report["dataset"]["labels"][0]
    bound = report["independence"]["train"]["labels"][label]["persons"]
    assert bound["zero_error_bound_95"] == pytest.approx(zero_error_bound(bound["units"]))
    assert zero_error_bound(100) == pytest.approx(1 - 0.05 ** 0.01) and zero_error_bound(0) is None
    rows = list(csv.DictReader((tmp_path / "audit" / "dataset-quality.csv").open(encoding="utf-8")))
    assert len(rows) == report["dataset"]["records"]
    again = audit_dataset([speech], tmp_path / "audit2", previous=[tmp_path / "audit"])
    assert again["previous_use"]["test_independent_of_previous"] is False
    other = make_synthetic_dataset(tmp_path / "other", speakers=10, repeats=1, seed=5)
    fresh = audit_dataset([other], tmp_path / "audit3", previous=[tmp_path / "audit"])
    assert fresh["previous_use"]["test_independent_of_previous"] is True


def test_dataset_audit_without_persons_reports_source_recordings_and_keeps_outliers(tmp_path):
    root = tmp_path / "corpus"
    (root / "wav").mkdir(parents=True)
    rows = []
    for index in range(12):
        seconds = 1.5 if index == 0 else 0.1
        wavfile.write(root / "wav" / f"{index}.wav", RATE, _pcm(0.1 * np.random.default_rng(index).standard_normal(int(seconds * RATE))))
        rows.append([f"{index}.wav", f"rec{index % 6}", "a", "", "", ""])
    _write_table(root / "transcript.txt", ["file", "speaker", "phoneme", "emotion", "condition", "split"], rows, "|")
    report = audit_dataset(root, tmp_path / "audit")
    assert report["identity"]["analysis_level"] == "source_recordings_or_unverified"
    assert "NU între persoane" in report["identity"]["statement"]
    assert report["durations"]["a"]["outlier_count"] == 1 and report["quality"]["flags"]["duration_outlier"] == 1
    assert report["dataset"]["records"] == 12  # nothing removed


def test_declared_split_conflicts_are_reported_by_the_audit(tmp_path):
    root = tmp_path / "corpus"
    (root / "wav").mkdir(parents=True)
    rows, details = [], []
    for index in range(4):
        wavfile.write(root / "wav" / f"{index}.wav", RATE, _pcm(0.1 * np.random.default_rng(index).standard_normal(1600)))
        rows.append([f"{index}.wav", f"rec{index}", "a", "", "", "train" if index < 3 else "test"])
        details.append([f"{index}.wav", "personA" if index in (0, 3) else f"person{index}"])
    _write_table(root / "transcript.txt", ["file", "speaker", "phoneme", "emotion", "condition", "split"], rows, "|")
    _write_table(root / "transcript.csv", ["file", "source_client_id"], details, ",")
    with pytest.raises(DatasetError):
        load_dataset(root)
    report = audit_dataset(root, tmp_path / "audit")
    assert report["leakage"]["split_conflicts_reported_by_loader"] == 1


def test_speaker_unit_declarations_and_weakest_alias(tmp_path):
    root = tmp_path / "corpus"
    (root / "wav").mkdir(parents=True)
    rows = []
    for index in range(4):
        wavfile.write(root / "wav" / f"{index}.wav", RATE, _pcm(0.1 * np.random.default_rng(index).standard_normal(800)))
        rows.append([f"{index}.wav", f"p{index // 2}", "a", "", "", ""])
    _write_table(root / "transcript.txt", ["file", "speaker", "phoneme", "emotion", "condition", "split"], rows, "|")
    (root / "dataset.json").write_text(json.dumps({"speaker_unit": "person"}), encoding="utf-8")
    assert load_dataset(root).speaker_units["declared_person"] == 4
    _write_table(root / "transcript.csv", ["file", "speaker_unit"], [["1.wav", "source_recording"]], ",")
    units = {record.file: record.speaker_unit for record in load_dataset(root).records}
    assert units["0.wav"] == units["1.wav"] == "source_recording" and units["2.wav"] == "declared_person"


def test_cli_stage_b_commands(tmp_path, esc50, common_voice, capsys):
    assert main(["negatives", "--format", "esc50", "--source", str(esc50), "--output", str(tmp_path / "neg"),
                 "--accept-license", "CC BY-NC 3.0"]) == 0
    assert main(["speakers", "--dataset", str(common_voice["root"]), "--common-voice", str(common_voice["tables"][0]),
                 "--common-voice", str(common_voice["tables"][1]), "--clips", str(common_voice["clips"]),
                 "--report", str(tmp_path / "speakers"), "--apply", "--resplit"]) == 0
    assert main(["dataset-audit", "--dataset", str(common_voice["root"]), "--dataset", str(tmp_path / "neg"),
                 "--output", str(tmp_path / "audit")]) == 0
    output = capsys.readouterr().out
    assert '"analysis_level": "persons"' in output
    assert (tmp_path / "speakers" / "speakers-report.md").exists() and (tmp_path / "audit" / "dataset-audit.md").exists()


def test_research_journal_records_what_speaker_means(tmp_path):
    from phonolab.research import speaker_analysis

    speech = make_synthetic_dataset(tmp_path / "speech", speakers=6, repeats=1)
    assert speaker_analysis(load_dataset(speech).records)["analysis_level"] == "persons"
    root = tmp_path / "corpus"
    (root / "wav").mkdir(parents=True)
    rows = []
    for index in range(3):
        wavfile.write(root / "wav" / f"{index}.wav", RATE, _pcm(0.1 * np.random.default_rng(index).standard_normal(800)))
        rows.append([f"{index}.wav", f"rec{index}", "a", "", "", ""])
    _write_table(root / "transcript.txt", ["file", "speaker", "phoneme", "emotion", "condition", "split"], rows, "|")
    analysis = speaker_analysis(load_dataset(root).records)
    assert analysis == {"speaker_units": {"unverified": 3}, "analysis_level": "source_recordings_or_unverified",
                        "independent_persons": False}
