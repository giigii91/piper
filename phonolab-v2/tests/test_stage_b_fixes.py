"""Stage B remediation: unique audio identity, corpus-builder metadata, negatives updates, independence states."""

import csv
import json
import shutil
from math import gcd

import numpy as np
import pytest
from scipy.io import wavfile
from scipy.signal import resample_poly

from phonolab.corpus_links import parse_textgrid
from phonolab.speakers import link_speakers

RATE_CLIP, RATE = 48000, 16000


def _pcm(signal):
    return np.rint(np.clip(signal, -1, 1) * 32767).astype(np.int16)


def _table(path, header, rows, delimiter="\t"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def _down(clip):
    divisor = gcd(RATE, RATE_CLIP)
    return resample_poly(clip / 32767.0, RATE // divisor, RATE_CLIP // divisor)


@pytest.fixture
def cv(tmp_path):
    """Five Common Voice clips (48 kHz) of three contributors."""
    rng = np.random.default_rng(11)
    clips_dir = tmp_path / "clips"
    clips_dir.mkdir()
    clients = {f"common_voice_ro_{index}": f"client{index // 2}" for index in range(5)}
    raw = {}
    for stem in clients:
        raw[stem] = _pcm(0.3 * rng.standard_normal(RATE_CLIP))
        wavfile.write(clips_dir / f"{stem}.wav", RATE_CLIP, raw[stem])
    _table(tmp_path / "validated.tsv", ["client_id", "path", "sentence", "locale"],
           [[client, f"{stem}.mp3", f"propozitia unu doi {stem[-1]}", "ro"] for stem, client in clients.items()])
    return {"dir": tmp_path, "clips": clips_dir, "raw": raw, "clients": clients, "tables": [tmp_path / "validated.tsv"]}


def _corpus(root, rows, details=None):
    (root / "wav").mkdir(parents=True, exist_ok=True)
    txt = []
    for name, speaker, label, audio in rows:
        wavfile.write(root / "wav" / name, RATE, _pcm(audio))
        txt.append([name, speaker, label, "", "", ""])
    _table(root / "transcript.txt", ["file", "speaker", "phoneme", "emotion", "condition", "split"], txt, "|")
    if details:
        _table(root / "transcript.csv", list(details[0]), [list(row.values()) for row in details], ",")


# ----------------------------------------------------------------------------------------- 1. unique audio identity

def test_clip_of_the_same_speaker_value_is_not_accepted_without_the_margin(tmp_path, cv):
    """Regression: the former source-group shortcut accepted the group's clip above the threshold alone."""
    shutil.copy(cv["clips"] / "common_voice_ro_4.wav", cv["clips"] / "common_voice_ro_0.wav")
    raw4 = _down(cv["raw"]["common_voice_ro_4"])
    raw0 = _down(cv["raw"]["common_voice_ro_0"])
    _corpus(tmp_path / "f", [("1.wav", "grupA", "a", raw0[100:2500]), ("2.wav", "grupA", "a", raw4[3000:5400])],
            [{"file": "1.wav", "path": "clips/common_voice_ro_0.mp3"}, {"file": "2.wav", "path": ""}])
    report = link_speakers(tmp_path / "f", cv["tables"], clips=cv["clips"], report=tmp_path / "r")
    conflicts = {item["file"]: item for item in report["conflicts"]}
    assert conflicts["2.wav"]["reason"] == "ambiguous_audio_match"  # clip 0 (client0) and clip 4 (client2) identical
    assert conflicts["2.wav"]["runner_up_correlation"] > 0.999
    assert report["segments"]["linked"] == 1


def test_similar_clips_within_the_margin_are_ambiguous_and_distinct_clips_link(tmp_path, cv):
    rng = np.random.default_rng(3)
    similar = cv["raw"]["common_voice_ro_4"] / 32767.0 * 0.98 + 0.06 * rng.standard_normal(RATE_CLIP)
    wavfile.write(cv["clips"] / "common_voice_ro_1.wav", RATE_CLIP, _pcm(similar))  # correlation ~0.98 with clip 4
    segment = _down(cv["raw"]["common_voice_ro_4"])[4000:6400]
    _corpus(tmp_path / "f", [("1.wav", "x", "a", segment), ("2.wav", "y", "a", _down(cv["raw"]["common_voice_ro_2"])[10:2410])])
    report = link_speakers(tmp_path / "f", cv["tables"], clips=cv["clips"], report=tmp_path / "r")
    conflicts = {item["file"]: item for item in report["conflicts"]}
    assert conflicts["1.wav"]["reason"] == "ambiguous_audio_match"
    assert 0.95 < conflicts["1.wav"]["runner_up_correlation"] < 0.99 <= conflicts["1.wav"]["correlation"]
    assert report["linked_by_evidence"] == {"audio_match": 1}  # 2.wav: clip 2 is unique


def test_short_segments_are_not_linked_by_audio_alone(tmp_path, cv):
    raw = _down(cv["raw"]["common_voice_ro_3"])
    _corpus(tmp_path / "f", [("1.wav", "x", "a", raw[500:700]), ("2.wav", "y", "a", raw[900:3300])])
    report = link_speakers(tmp_path / "f", cv["tables"], clips=cv["clips"], report=tmp_path / "r")
    assert report["unlinked_reasons"] == {"segment_too_short_for_audio_match": 1}
    assert report["segments"]["linked"] == 1
    # Without the length guard, a 12.5 ms segment is still subject to the margin over every candidate.
    rng = np.random.default_rng(5)
    near = cv["raw"]["common_voice_ro_3"] / 32767.0 + 0.02 * rng.standard_normal(RATE_CLIP)
    wavfile.write(cv["clips"] / "common_voice_ro_0.wav", RATE_CLIP, _pcm(near))
    loose = link_speakers(tmp_path / "f", cv["tables"], clips=cv["clips"], report=tmp_path / "r2", min_match_seconds=0.0)
    assert {item["reason"] for item in loose["conflicts"]} == {"ambiguous_audio_match"}


def test_contradictory_evidence_inside_one_speaker_group(tmp_path, cv):
    raw = {stem: _down(clip) for stem, clip in cv["raw"].items()}
    _corpus(tmp_path / "f", [
        ("1.wav", "grupA", "a", raw["common_voice_ro_0"][100:2500]),      # text: clip 0, audio: clip 0
        ("2.wav", "grupA", "a", raw["common_voice_ro_4"][100:2500]),      # audio only: clip 4 (another client)
        ("3.wav", "grupA", "a", raw["common_voice_ro_0"][5000:7400]),     # text says clip 2, audio says clip 0
    ], [{"file": "1.wav", "path": "common_voice_ro_0.mp3"}, {"file": "2.wav", "path": ""},
        {"file": "3.wav", "path": "common_voice_ro_2.mp3"}])
    report = link_speakers(tmp_path / "f", cv["tables"], clips=cv["clips"], report=tmp_path / "r", verify_audio="all")
    conflicts = {item["file"]: item["reason"] for item in report["conflicts"]}
    assert conflicts == {"3.wav": "audio_contradicts_textual_evidence"}
    assert report["linked_by_evidence"] == {"metadata": 1, "audio_match": 2}  # 1.wav: text + audio; 2.wav: audio
    assert report["notes"] == {"audio_match_outside_clips_of_same_speaker_value": 1}
    assert report["speaker_column_ids_with_several_clients"] == ["grupA"]  # reported, never merged
    rows = {row["file"]: row for row in csv.DictReader((tmp_path / "r" / "transcript.proposed.csv").open(encoding="utf-8"))}
    assert rows["2.wav"]["source_client_id"] == "client2" and not rows["3.wav"].get("source_client_id")
    assert float(rows["2.wav"]["speaker_link_runner_up"]) < 0.5


# ----------------------------------------------------------------------------------------- 4. corpus-builder metadata

def _textgrid_long(path, duration, phones, words, encoding="utf-8"):
    def tier(name, intervals):
        lines = ['        class = "IntervalTier" ', f'        name = "{name}" ', "        xmin = 0 ",
                 f"        xmax = {duration} ", f"        intervals: size = {len(intervals)} "]
        for position, (start, stop, text) in enumerate(intervals, 1):
            lines += [f"        intervals [{position}]:", f"            xmin = {start} ", f"            xmax = {stop} ",
                      f'            text = "{text}" ']
        return lines
    lines = ['File type = "ooTextFile"', 'Object class = "TextGrid"', "", "xmin = 0 ", f"xmax = {duration} ",
             "tiers? <exists> ", "size = 2 ", "item []: ", "    item [1]:", *tier("words", words), "    item [2]:",
             *tier("phones", phones)]
    path.write_bytes(("\n".join(lines) + "\n").encode(encoding) if encoding == "utf-8"
                     else "﻿".encode("utf-16-be") + ("\n".join(lines) + "\n").encode("utf-16-be"))


def _textgrid_short(path, duration, phones, words):
    lines = ['File type = "ooTextFile"', 'Object class = "TextGrid"', "", "0", str(duration), "<exists>", "2"]
    for name, intervals in (("words", words), ("phones", phones)):
        lines += ['"IntervalTier"', f'"{name}"', "0", str(duration), str(len(intervals))]
        for start, stop, text in intervals:
            lines += [str(start), str(stop), f'"{text}"']
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_textgrid_long_short_and_utf16_formats(tmp_path):
    phones = [(0, 0.1, ""), (0.1, 0.25, "t͡ʃ"), (0.25, 0.4, "a")]
    words = [(0, 0.1, ""), (0.1, 0.4, "cea")]
    _textgrid_long(tmp_path / "a.TextGrid", 0.4, phones, words)
    _textgrid_long(tmp_path / "b.TextGrid", 0.4, phones, words, encoding="utf-16")
    _textgrid_short(tmp_path / "c.TextGrid", 0.4, phones, words)
    for name in ("a", "b", "c"):
        grid = parse_textgrid(tmp_path / f"{name}.TextGrid")
        assert [tier.name for tier in grid.tiers] == ["words", "phones"]
        assert grid.tiers[1].intervals == [(0.0, 0.1, ""), (0.1, 0.25, "t͡ʃ"), (0.25, 0.4, "a")]


@pytest.fixture
def built(tmp_path, cv):
    """A corpus built by an external pipeline: speakerN names, original recordings, TextGrids, segments_info."""
    corpus = tmp_path / "proiect"
    work = corpus / "_work" / "corpus"
    work.mkdir(parents=True)
    plan = {"speaker1": "common_voice_ro_0", "speaker2": "common_voice_ro_2", "speaker3": "common_voice_ro_4"}
    recordings = {}
    for speaker, stem in plan.items():
        recordings[speaker] = _down(cv["raw"][stem])  # the pipeline converted each MP3 clip to 16 kHz WAV
        wavfile.write(work / f"{speaker}.wav", RATE, _pcm(recordings[speaker]))
    labels = ["a", "e", "i"]
    rows, info, grids = [], [], {speaker: [] for speaker in plan}
    number = 0
    for speaker in plan:
        cursor = 0.1
        for take in range(3):
            number += 1
            start, stop = cursor, cursor + 0.08 + 0.01 * take
            cursor = stop + 0.05
            first, last = round(start * RATE), round(stop * RATE)
            rows.append((f"{number}.wav", speaker, labels[take], recordings[speaker][first:last]))
            info.append([f"wav/{number}.wav", speaker, f"{start * 1000:.3f}", f"{stop * 1000:.3f}", labels[take]])
            grids[speaker].append((round(start, 6), round(stop, 6), labels[take]))
    for index, speaker in enumerate(plan):
        phones, cursor = [], 0.0
        for start, stop, label in grids[speaker]:
            phones += [(cursor, start, ""), (start, stop, label)]
            cursor = stop
        phones.append((cursor, 1.0, ""))
        words = [(0.0, 1.0, f"propozitia unu doi {plan[speaker][-1]}")]
        (_textgrid_long if index % 2 == 0 else _textgrid_short)(work / f"{speaker}.TextGrid", 1.0, phones, words)
    _table(corpus / "segments_info.csv", ["seg", "vorbitor", "t_ini_ms", "t_fin_ms", "fon"], info, ";")
    (corpus / "state.json").write_text(json.dumps({
        "version": 3, "language": "ro",
        "speakers": {speaker: {"source": f"cv-corpus/ro/clips/{stem}.mp3", "local": f"_work/corpus/{speaker}.wav"}
                     for speaker, stem in plan.items()},
        "stage": "segmented"}), encoding="utf-8")
    _corpus(corpus / "foneme", rows)
    return {"corpus": corpus, "root": corpus / "foneme", "plan": plan, "rows": rows}


def test_corpus_metadata_links_speakerN_segments_to_their_clips(tmp_path, cv, built):
    report = link_speakers(built["root"], cv["tables"], report=tmp_path / "r", corpus=built["corpus"])
    assert report["segments"] == {"total": 9, "linked": 9, "conflict": 0, "unlinked": 0}
    assert report["persons"]["client_ids"] == 3
    meta = report["corpus_metadata"]
    schema = meta["segments_info_schema"]
    assert schema["columns"] == {"file": "seg", "recording": "vorbitor", "label": "fon", "start": "t_ini_ms", "end": "t_fin_ms"}
    assert schema["delimiter"] == ";" and schema["time_unit"]["unit"] == "ms" and schema["time_unit"]["how"] == "verified_by_audio"
    assert meta["textgrid"]["phones"] == "phones" and meta["textgrid"]["words"] == "words"
    assert meta["recordings"]["by_evidence"] == {"state_json": 3}
    assert meta["segments"]["verified_by_audio"] == 9 and meta["segments"]["label_differs_from_textgrid"] == 0
    assert meta["segments"]["boundary_delta_seconds"]["start_q95"] < 1e-3
    rows = {row["file"]: row for row in csv.DictReader((tmp_path / "r" / "transcript.proposed.csv").open(encoding="utf-8"))}
    assert rows["1.wav"]["source_client_id"] == "client0" and rows["4.wav"]["source_client_id"] == "client1"
    assert rows["7.wav"]["source_client_id"] == "client2"
    links = list(csv.DictReader((tmp_path / "r" / "corpus-links.csv").open(encoding="utf-8")))
    assert len(links) == 9 and all(row["recording_verified_by_audio"] == "True" for row in links)


def test_speaker_values_are_not_clip_names_without_metadata(tmp_path, cv, built):
    """Without state.json and without clip audio, speakerN recordings stay without clip: nothing is invented."""
    (built["corpus"] / "state.json").unlink()
    report = link_speakers(built["root"], cv["tables"], report=tmp_path / "r", corpus=built["corpus"])
    assert report["segments"]["linked"] == 0 and report["corpus_metadata"]["segments"]["with_recording"] == 9
    assert report["corpus_metadata"]["segments"]["notes"] == {"recording_without_clip": 9}
    # With the original clips, each converted recording is found in exactly one clip (words narrow the candidates).
    found = link_speakers(built["root"], cv["tables"], clips=cv["clips"], report=tmp_path / "r2", corpus=built["corpus"])
    assert found["segments"]["linked"] == 9
    assert found["corpus_metadata"]["recordings"]["by_evidence"] == {"recording_audio": 3}


def test_corpus_metadata_contradictions_and_suspect_labels(tmp_path, cv, built):
    info = (built["corpus"] / "segments_info.csv").read_text(encoding="utf-8").splitlines()
    info[1] = info[1].replace("speaker1", "speaker2")                     # 1.wav: wrong recording stated
    (built["corpus"] / "segments_info.csv").write_text("\n".join(info) + "\n", encoding="utf-8")
    transcript = (built["root"] / "transcript.txt").read_text(encoding="utf-8").replace("2.wav|speaker1|e", "2.wav|speaker1|o")
    (built["root"] / "transcript.txt").write_text(transcript, encoding="utf-8")
    state = json.loads((built["corpus"] / "state.json").read_text(encoding="utf-8"))
    state["speakers"]["speaker3"]["also"] = "cv-corpus/ro/clips/common_voice_ro_3.mp3"   # speaker3 -> two clips
    (built["corpus"] / "state.json").write_text(json.dumps(state), encoding="utf-8")
    report = link_speakers(built["root"], cv["tables"], report=tmp_path / "r", corpus=built["corpus"])
    conflicts = {item["file"]: item["reason"] for item in report["conflicts"]}
    assert conflicts == {"1.wav": "evidence_names_different_clips"}   # stated speaker2, audio speaker1
    meta = report["corpus_metadata"]
    assert meta["segments"]["notes"]["segments_info_not_confirmed_by_audio"] == 1
    assert meta["segments"]["notes"]["label_differs_from_textgrid"] == 1 and meta["segments"]["label_differs_from_textgrid"] == 1
    assert "speaker3" in meta["global_notes"]["recording_maps_to_several_clips_in_state_json"]
    assert report["segments"]["total"] == 9  # nothing removed


# ----------------------------------------------------------------------------------------- 2. negatives --update

from phonolab.negatives import NegativeImportError, import_negatives  # noqa: E402


def _noise(path, seconds=0.5, rate=16000, seed=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, rate, _pcm(0.2 * np.random.default_rng(seed).standard_normal(int(seconds * rate))))


def _roles(output):
    rows = list(csv.DictReader((output / "transcript.csv").open(encoding="utf-8")))
    return {row["source_file"]: row["negative_role"] for row in rows}, rows


@pytest.fixture
def esc(tmp_path):
    source = tmp_path / "ESC-50"
    rows = [("1-100-A-0.wav", 1, "dog", "100"), ("4-100-B-0.wav", 4, "dog", "100"), ("2-200-A-1.wav", 2, "rain", "200")]
    for index, (name, *_rest) in enumerate(rows):
        _noise(source / "audio" / name, seed=index)
    _table(source / "meta" / "esc50.csv", ["filename", "fold", "target", "category", "esc10", "src_file", "take"],
           [[name, fold, 0, category, "False", src, "A"] for name, fold, category, src in rows], ",")
    return source


def test_update_keeps_groups_in_their_role_and_refuses_a_group_that_would_move(tmp_path, esc):
    out = tmp_path / "neg"
    import_negatives("esc50", esc, out, accept_license="CC BY-NC 3.0")
    roles, _ = _roles(out)
    assert roles["audio/1-100-A-0.wav"] == roles["audio/4-100-B-0.wav"] == "validation"  # folds 1 and 4
    same = import_negatives("esc50", esc, out, accept_license="CC BY-NC 3.0", update=True)
    assert same["added"]["files"] == {} and same["update_checks"]["existing_groups"] == 2
    # A new clip of the same Freesound source in fold 3 (discovery) joins the group's existing role.
    _noise(esc / "audio" / "3-100-C-0.wav", seed=9)
    meta = (esc / "meta" / "esc50.csv").read_text(encoding="utf-8") + "3-100-C-0.wav,3,0,dog,False,100,A\n"
    (esc / "meta" / "esc50.csv").write_text(meta, encoding="utf-8")
    import_negatives("esc50", esc, out, accept_license="CC BY-NC 3.0", update=True)
    assert _roles(out)[0]["audio/3-100-C-0.wav"] == "validation"
    # A new clip in fold 5 (final) would move the whole group to final, across existing files: refused.
    _noise(esc / "audio" / "5-100-D-0.wav", seed=10)
    (esc / "meta" / "esc50.csv").write_text(meta + "5-100-D-0.wav,5,0,dog,False,100,A\n", encoding="utf-8")
    before = (out / "transcript.csv").read_bytes()
    with pytest.raises(NegativeImportError, match="would change role"):
        import_negatives("esc50", esc, out, accept_license="CC BY-NC 3.0", update=True)
    assert (out / "transcript.csv").read_bytes() == before  # nothing written


@pytest.mark.parametrize("change, message", [
    ({"chunk_seconds": 0.5}, "chunk_seconds"), ({"chunk_seconds": 0.0}, "chunk_seconds"),
    ({"sample_rate": 8000}, "sample_rate"), ({"fractions": (0.5, 0.25, 0.25)}, "fractions"), ({"seed": 3}, "seed")])
def test_update_refuses_changed_import_parameters(tmp_path, change, message):
    source = tmp_path / "own"
    _noise(source / "fan" / "f1.wav", seconds=2.2, seed=1)
    base = {"license_text": "own", "chunk_seconds": 1.0}
    import_negatives("folder", source, tmp_path / "neg", **base)
    _noise(source / "fan" / "f2.wav", seconds=0.4, seed=2)
    with pytest.raises(NegativeImportError, match=message):
        import_negatives("folder", source, tmp_path / "neg", update=True, **{**base, **change})
    added = import_negatives("folder", source, tmp_path / "neg", update=True, **base)
    assert sum(added["added"]["files"].values()) == 1


def test_update_of_an_earlier_manifest_is_verified_from_the_rows(tmp_path):
    source = tmp_path / "own"
    _noise(source / "fan" / "f1.wav", seconds=2.2, seed=1)
    out = tmp_path / "neg"
    import_negatives("folder", source, out, license_text="own", chunk_seconds=1.0)
    manifest = json.loads((out / "negatives-import.json").read_text(encoding="utf-8"))
    legacy = {key: manifest[key] for key in ("format", "seed", "source", "fractions", "folds")}  # stage B format
    (out / "negatives-import.json").write_text(json.dumps(legacy), encoding="utf-8")
    with pytest.raises(NegativeImportError, match="existing chunk steps"):
        import_negatives("folder", source, out, license_text="own", chunk_seconds=2.0, update=True)
    with pytest.raises(NegativeImportError, match="existing files are chunks"):
        import_negatives("folder", source, out, license_text="own", update=True)
    ok = import_negatives("folder", source, out, license_text="own", chunk_seconds=1.0, update=True)
    assert ok["update_checks"]["inferred_from_rows"]["chunk_seconds"] == [1.0]


def test_update_refuses_edited_splits_dropped_files_and_declared_role_changes(tmp_path):
    source = tmp_path / "own"
    for name in ("a.wav", "b.wav"):
        _noise(source / name, seed=len(name))
    _table(source / "manifest.csv", ["file", "category", "group", "role"],
           [["a.wav", "fan", "g1", "discovery"], ["b.wav", "fan", "g2", "final"]], ",")
    out = tmp_path / "neg"
    import_negatives("folder", source, out, license_text="own")
    _noise(source / "c.wav", seed=7)
    _table(source / "manifest.csv", ["file", "category", "group", "role"],
           [["a.wav", "fan", "g1", "discovery"], ["b.wav", "fan", "g2", "final"], ["c.wav", "fan", "g1", "final"]], ",")
    with pytest.raises(NegativeImportError, match="would change role"):
        import_negatives("folder", source, out, license_text="own", update=True)
    _table(source / "manifest.csv", ["file", "category", "group", "role"],
           [["a.wav", "fan", "g1", "discovery"], ["c.wav", "fan", "g1", ""]], ",")
    with pytest.raises(NegativeImportError, match="no longer selected"):
        import_negatives("folder", source, out, license_text="own", update=True)
    _table(source / "manifest.csv", ["file", "category", "group", "role"],
           [["a.wav", "fan", "g1", "discovery"], ["b.wav", "fan", "g2", "final"], ["c.wav", "fan", "g1", ""]], ",")
    text = (out / "transcript.txt").read_text(encoding="utf-8")
    (out / "transcript.txt").write_text(text.replace("|test", "|train"), encoding="utf-8")
    with pytest.raises(NegativeImportError, match="split differs"):
        import_negatives("folder", source, out, license_text="own", update=True)
    (out / "transcript.txt").write_text(text, encoding="utf-8")
    report = import_negatives("folder", source, out, license_text="own", update=True)
    roles, _ = _roles(out)
    assert roles["c.wav"] == roles["a.wav"] == "discovery" and report["groups_spanning_roles"] == 0


# ----------------------------------------------------------------------------------------- 3. independence states

from phonolab.dataset_audit import audit_dataset  # noqa: E402


def _voice(seconds, f0, rate=16000, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * rate)) / rate
    phase = 2 * np.pi * np.cumsum(f0 * (1 + 0.1 * np.sin(2 * np.pi * 3 * t + seed))) / rate
    signal = sum(np.sin(k * phase) * (1 + 0.5 * np.sin(2 * np.pi * (1 + k % 4) * t + seed * k)) / k for k in range(1, 25))
    return 0.08 * signal + 0.005 * rng.standard_normal(len(t))


def _speech_corpus(root, items, rate=16000):
    """items: (file, audio, person or '', source or '', split)."""
    (root / "wav").mkdir(parents=True, exist_ok=True)
    txt, details = [], []
    for name, audio, person, source, split in items:
        wavfile.write(root / "wav" / name, rate, _pcm(audio))
        txt.append([name, person or f"id-{name}", "a", "", "", split])
        details.append([name, person, source])
    _table(root / "transcript.txt", ["file", "speaker", "phoneme", "emotion", "condition", "split"], txt, "|")
    _table(root / "transcript.csv", ["file", "source_client_id", "source_wav"], details, ",")
    return root


@pytest.fixture
def used(tmp_path):
    """A corpus already used for discovery: 6 recordings of 3 persons, 0.4 s cuts."""
    recordings = {f"rec{i}": _voice(1.2, 100 + 23 * i, seed=i) for i in range(6)}
    items = [(f"u{i}.wav", recordings[f"rec{i}"][1600:8000], f"person{i // 2}", f"clips/rec{i}.mp3",
              ["train", "val", "test"][i % 3]) for i in range(6)]
    root = _speech_corpus(tmp_path / "used", items)
    audit_dataset(root, tmp_path / "audit-used")
    return {"recordings": recordings, "audit": tmp_path / "audit-used"}


def _levels(report):
    return {key: value["state"] for key, value in report["previous_use"]["comparisons"][0]["levels"].items()}


def test_fully_identified_new_corpus_is_independent(tmp_path, used):
    fresh = [(f"n{i}.wav", _voice(0.5, 300 + 17 * i, seed=50 + i), f"new{i}", f"clips/new{i}.mp3", "") for i in range(4)]
    report = audit_dataset(_speech_corpus(tmp_path / "new", fresh), tmp_path / "a", previous=[used["audit"]])
    assert report["previous_use"]["state"] == "INDEPENDENT" and set(_levels(report).values()) == {"INDEPENDENT"}
    assert report["previous_use"]["records_compared"] == 4 and report["previous_use"]["scope"] == "all"


def test_unknown_persons_or_sources_make_independence_unverified(tmp_path, used):
    fresh = [(f"n{i}.wav", _voice(0.5, 300 + 17 * i, seed=50 + i), "", "", "") for i in range(4)]
    report = audit_dataset(_speech_corpus(tmp_path / "new", fresh), tmp_path / "a", previous=[used["audit"]])
    levels = _levels(report)
    assert levels == {"pcm": "INDEPENDENT", "content": "INDEPENDENT", "source_recordings": "UNVERIFIED", "persons": "UNVERIFIED"}
    assert report["previous_use"]["state"] == "UNVERIFIED" and report["previous_use"]["test_independent_of_previous"] is False


def test_converted_audio_and_overlapping_cuts_are_not_independent(tmp_path, used):
    rec = used["recordings"]
    divisor = gcd(48000, 16000)
    converted = 0.5 * resample_poly(rec["rec1"][1600:8000], 48000 // divisor, 16000 // divisor)  # 48 kHz, -6 dB
    items = [("c.wav", converted, "other1", "clips/x1.mp3", ""),
             ("o.wav", rec["rec4"][6400:12800], "other2", "clips/x2.mp3", ""),      # overlaps u4 by 0.1 s
             ("f.wav", _voice(0.5, 333, seed=77), "other3", "clips/x3.mp3", "")]
    root = tmp_path / "new"
    (root / "wav").mkdir(parents=True)
    wavfile.write(root / "wav" / "c.wav", 48000, _pcm(converted))
    _speech_corpus(root, items[1:])
    txt = (root / "transcript.txt").read_text(encoding="utf-8") + "c.wav|other1|a|||\n"
    (root / "transcript.txt").write_text(txt, encoding="utf-8")
    (root / "transcript.csv").write_text((root / "transcript.csv").read_text(encoding="utf-8") + "c.wav,other1,clips/x1.mp3\n",
                                         encoding="utf-8")
    report = audit_dataset(root, tmp_path / "a", previous=[used["audit"]])
    content = report["previous_use"]["comparisons"][0]["levels"]["content"]
    # N-5 (L08b): the conversion and the overlapping cut are found and localised, but an acoustic region alone is an
    # unconfirmed candidate: the corpus is not certified independent (UNVERIFIED), and not declared NOT_INDEPENDENT
    assert _levels(report)["pcm"] == "INDEPENDENT" and content["state"] == "UNVERIFIED"
    assert "unconfirmed_acoustic_candidates" in content["unverified_reasons"]
    found = {(hit["record"], hit["previous_record"]) for hit in content["examples"]}
    assert found == {("0/c.wav", "0/u1.wav"), ("0/o.wav", "0/u4.wav")}
    assert {hit["evidence"] for hit in content["examples"]} == {"unconfirmed_acoustic_candidate"}
    overlap = {hit["record"]: hit["overlap_seconds"] for hit in content["examples"]}
    assert 0.08 <= overlap["0/o.wav"] <= 0.11 and all(hit["ber"] < 0.1 for hit in content["examples"])
    assert report["previous_use"]["state"] == "UNVERIFIED" and report["previous_use"]["test_independent_of_previous"] is False


def test_same_source_recording_in_another_format_is_not_independent(tmp_path, used):
    items = [("s.wav", _voice(0.5, 410, seed=91), "other", "D:\\\\cv\\\\clips\\\\rec2.wav", "")]  # rec2 was clips/rec2.mp3
    report = audit_dataset(_speech_corpus(tmp_path / "new", items), tmp_path / "a", previous=[used["audit"]])
    levels = _levels(report)
    assert levels["source_recordings"] == "NOT_INDEPENDENT" and levels["content"] == "INDEPENDENT"


def test_short_records_and_earlier_fingerprint_files_are_unverified(tmp_path, used):
    items = [("s.wav", _voice(0.05, 410, seed=91), "other", "clips/z.mp3", "")]
    report = audit_dataset(_speech_corpus(tmp_path / "new", items), tmp_path / "a", previous=[used["audit"]])
    content = report["previous_use"]["comparisons"][0]["levels"]["content"]
    assert content["state"] == "UNVERIFIED" and content["records_too_short_now"] == 1
    legacy = json.loads((used["audit"] / "dataset-fingerprints.json").read_text(encoding="utf-8"))
    legacy = {key: legacy[key] for key in ("dataset_fingerprint", "pcm_hashes", "persons")}   # stage B format
    (tmp_path / "old").mkdir()
    (tmp_path / "old" / "dataset-fingerprints.json").write_text(json.dumps(legacy), encoding="utf-8")
    fresh = [("n.wav", _voice(0.5, 300, seed=50), "new", "clips/new.mp3", "")]
    old = audit_dataset(_speech_corpus(tmp_path / "new2", fresh), tmp_path / "b", previous=[tmp_path / "old"])
    assert _levels(old) == {"pcm": "INDEPENDENT", "content": "UNVERIFIED", "source_recordings": "UNVERIFIED",
                            "persons": "UNVERIFIED"}


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg unavailable")
def test_mp3_conversion_of_used_audio_is_found(tmp_path, used):
    import subprocess

    from phonolab.dataset import read_audio

    wavfile.write(tmp_path / "x.wav", 16000, _pcm(used["recordings"]["rec3"]))
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(tmp_path / "x.wav"), "-b:a", "64k", str(tmp_path / "x.mp3")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(tmp_path / "x.mp3"), "-ar", "22050", str(tmp_path / "y.wav")], check=True)
    decoded = read_audio(tmp_path / "y.wav")
    root = tmp_path / "new"
    (root / "wav").mkdir(parents=True)
    shutil.copy(tmp_path / "y.wav", root / "wav" / "m.wav")
    _table(root / "transcript.txt", ["file", "speaker", "phoneme", "emotion", "condition", "split"], [["m.wav", "q", "a", "", "", ""]], "|")
    assert decoded.sample_rate == 22050
    report = audit_dataset(root, tmp_path / "a", previous=[used["audit"]])
    content = report["previous_use"]["comparisons"][0]["levels"]["content"]
    # N-5 (L08b): found (a candidate with positions and BER), but not proof: UNVERIFIED, never INDEPENDENT
    assert content["state"] == "UNVERIFIED" and content["records_with_unconfirmed_candidates"] == 1
    assert [hit["previous_record"] for hit in content["examples"]] == ["0/u3.wav"]


def test_overlapping_cuts_in_different_splits_of_one_corpus_are_leakage(tmp_path):
    recording = _voice(1.0, 140, seed=3)
    items = [("a.wav", recording[0:4800], "p1", "clips/r.mp3", "train"),
             ("b.wav", 0.7 * recording[3200:8000], "p2", "clips/q.mp3", "test"),
             ("c.wav", _voice(0.3, 260, seed=4), "p3", "clips/s.mp3", "val")]
    report = audit_dataset(_speech_corpus(tmp_path / "c", items), tmp_path / "a")
    leak = report["leakage"]["content_overlaps_across_splits"]
    assert leak["pairs"] == 1 and {leak["examples"][0]["a"], leak["examples"][0]["b"]} == {"0/a.wav", "0/b.wav"}
