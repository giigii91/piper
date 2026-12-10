"""L09 (ST-18, ST-24): the import of negative corpora, on synthetic local sources only.

* ST-18: two distinct sources whose names normalise to the same name keep both identities and both contents; an
  import interrupted after any saved step, with or without a WAV missing at the resumption, recovers to the
  collection of a clean import (transcript.txt, transcript.csv and the audio files describe the same files), and
  one more resumption changes nothing.
* ST-24: CC BY-NC, CC BY-NC-ND and CC BY-NC-SA are distinct licences, each with its declared version; a rule that
  asks for exactly BY-NC distinguishes all three; a missing or unknown licence is reported explicitly.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

import phonolab.negatives as negatives
from phonolab.negatives import NegativeImportError, import_negatives

RATE = 16000


class Interrupted(BaseException):
    """A process killed in the middle of the import (not an error the importer could handle)."""


def _noise(path: Path, seed: int, seconds: float = 0.4) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    signal = np.random.default_rng(seed).standard_normal(int(seconds * RATE)) * 0.1
    wavfile.write(path, RATE, np.round(signal * 32767).astype(np.int16))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(path: Path, delimiter: str) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=delimiter))


#: Pairs of distinct source files whose names normalise to the same name (space / underscore, letter case).
COLLIDING = {"space_underscore": ("a b.wav", "a_b.wav"), "letter_case": ("A.wav", "a.wav")}


def _source(root: Path, names=("c.wav", "d.wav", "e.wav")) -> Path:
    for seed, name in enumerate(names, start=1):
        _noise(root / "noise" / name, seed=seed)
    return root


def _import(source: Path, output: Path, **options):
    return import_negatives("folder", source, output, license_text="own recording", **options)


def _snapshot(output: Path, source: Path) -> dict:
    """What the collection is: its rows, its files with their hashes, and whether they describe the same files."""
    txt, details = _rows(output / "transcript.txt", "|"), _rows(output / "transcript.csv", ",")
    wav = output / "wav"
    files = {path.relative_to(wav).as_posix(): _sha(path) for path in wav.rglob("*.wav")} if wav.exists() else {}
    names = [row["file"] for row in details]
    return {
        "txt": sorted(tuple(sorted(row.items())) for row in txt),
        "csv": sorted(tuple(sorted(row.items())) for row in details),
        "files": files,
        "same_collection": (len(set(names)) == len(names) == len(txt)
                            and set(names) == {row["file"] for row in txt} == set(files)),
        # each row's file holds exactly its own source (no resampling, whole files)
        "contents": sorted((row["source_file"], files.get(row["file"]) == _sha(source / row["source_file"]))
                           for row in details),
    }


# ----------------------------------------------------------------------------------------- ST-18: names


@pytest.mark.parametrize("pair", sorted(COLLIDING))
def test_two_sources_with_the_same_normalised_name_keep_both_identities(tmp_path, pair):
    source = _source(tmp_path / "src", names=(*COLLIDING[pair], "c.wav"))
    report = _import(source, tmp_path / "neg")
    state = _snapshot(tmp_path / "neg", source)
    details = _rows(tmp_path / "neg" / "transcript.csv", ",")
    assert len(details) == 3 and len({row["file"] for row in details}) == 3          # three identities in the manifest
    assert sorted(row["source_file"] for row in details) == sorted(f"noise/{name}" for name in (*COLLIDING[pair], "c.wav"))
    assert state["same_collection"]                                                      # and on disk, TXT = CSV = files
    assert state["contents"] == sorted((f"noise/{name}", True) for name in (*COLLIDING[pair], "c.wav"))
    assert report["total_files"] == 3


def test_names_without_collision_are_unchanged(tmp_path):
    """Control: without a collision the names are the ones an import has always produced."""
    source = _source(tmp_path / "src")
    _import(source, tmp_path / "neg")
    assert sorted(row["file"] for row in _rows(tmp_path / "neg" / "transcript.csv", ",")) == \
        ["folder/noise/noise_c.wav", "folder/noise/noise_d.wav", "folder/noise/noise_e.wav"]


def test_an_earlier_collision_is_repaired_by_an_update(tmp_path):
    """A corpus written before L09: two rows share one file, which holds only the second source."""
    source = _source(tmp_path / "src", names=("a b.wav", "a_b.wav", "c.wav"))
    clean = tmp_path / "clean"
    _import(source, clean)
    expected = _snapshot(clean, source)
    assert expected["same_collection"]
    legacy = tmp_path / "legacy"
    _import(source, legacy)
    details = _rows(legacy / "transcript.csv", ",")
    shared = "folder/noise/noise_a_b.wav"
    for row in details:
        if row["source_file"] in ("noise/a b.wav", "noise/a_b.wav"):
            path = legacy / "wav" / row["file"]
            if path.exists():
                path.unlink()
            row["file"] = shared
    shutil.copy2(source / "noise" / "a_b.wav", legacy / "wav" / shared)
    with (legacy / "transcript.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(details[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(details)
    txt = _rows(legacy / "transcript.txt", "|")
    by_source = {row["source_file"]: row["file"] for row in details}
    for row, detail in zip(sorted(txt, key=lambda item: item["file"]), sorted(_rows(clean / "transcript.csv", ","),
                                                                              key=lambda item: item["file"])):
        row["file"] = by_source[detail["source_file"]]
    with (legacy / "transcript.txt").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(txt[0]), delimiter="|", lineterminator="\n")
        writer.writeheader()
        writer.writerows(txt)
    manifest = json.loads((legacy / "negatives-import.json").read_text(encoding="utf-8"))
    manifest.pop("files", None)
    manifest["manifest_version"] = 2
    (legacy / "negatives-import.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert not _snapshot(legacy, source)["same_collection"]
    _import(source, legacy, update=True)
    repaired = _snapshot(legacy, source)
    assert repaired["same_collection"] and repaired == expected


# ----------------------------------------------------------------------------------------- ST-18: publication


def _interrupt(monkeypatch, target: str, at: int) -> None:
    """Interrupt the ``at``-th call of ``os.replace`` (each saved step), ``shutil.copy2`` (writing the audio) or
    ``shutil.rmtree`` (removing what remains of a publication)."""
    module, name = {"replace": (os, "replace"), "copy2": (shutil, "copy2"), "rmtree": (shutil, "rmtree")}[target]
    original, calls = getattr(module, name), {"n": 0}

    def wrapper(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == at:
            raise Interrupted(f"{target} #{at}")
        return original(*args, **kwargs)

    monkeypatch.setattr(module, name, wrapper)


def _count(monkeypatch, source, output, target) -> int:
    module, name = (os, "replace") if target == "replace" else (shutil, "copy2")
    original, calls = getattr(module, name), {"n": 0}

    def wrapper(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(module, name, wrapper)
    _import(source, output)
    monkeypatch.undo()
    return calls["n"]


@pytest.mark.parametrize("names", ["distinct", "colliding"])
@pytest.mark.parametrize("missing", [False, True], ids=["resume", "resume_with_a_wav_missing"])
def test_interrupted_publication_recovers_to_a_clean_import(tmp_path, monkeypatch, names, missing):
    source = _source(tmp_path / "src", names=("c.wav", "d.wav", "e.wav") if names == "distinct"
                     else ("a b.wav", "a_b.wav", "c.wav"))
    _import(source, tmp_path / "clean")
    clean = _snapshot(tmp_path / "clean", source)
    assert clean["same_collection"]
    points = [("replace", k) for k in range(1, _count(monkeypatch, source, tmp_path / "count", "replace") + 1)]
    points += [("copy2", 2), ("rmtree", 1)]
    assert len(points) >= 3
    outcomes = {}
    for target, at in points:
        output = tmp_path / f"neg-{target}-{at}"
        _interrupt(monkeypatch, target, at)
        with pytest.raises(Interrupted):
            _import(source, output)
        monkeypatch.undo()
        if missing:
            published = sorted((output / "wav").rglob("*.wav")) if (output / "wav").exists() else []
            if published:
                published[0].unlink()
        try:
            _import(source, output, update=True)
            first = _snapshot(output, source)
            _import(source, output, update=True)
            second = _snapshot(output, source)
            outcomes[(target, at)] = "same as clean" if first == clean and second == clean else "differs"
        except NegativeImportError as error:
            outcomes[(target, at)] = f"refused: {error}"[:120]
    assert outcomes == {point: "same as clean" for point in points}


def test_an_import_interrupted_by_the_earlier_code_is_recovered(tmp_path):
    """The state the earlier code left when interrupted between transcript.txt and transcript.csv: the transcript and
    the audio, no detailed rows, no manifest; plus a file of an older attempt that no row describes."""
    source = _source(tmp_path / "src")
    _import(source, tmp_path / "clean")
    clean = _snapshot(tmp_path / "clean", source)
    output = tmp_path / "neg"
    _import(source, output)
    (output / "transcript.csv").unlink()
    (output / "negatives-import.json").unlink()
    (output / "negatives-report.json").unlink()
    _noise(output / "wav" / "folder" / "noise" / "stale.wav", seed=50)
    _import(source, output, update=True)
    assert _snapshot(output, source) == clean
    assert [path.name for path in (output / ".negatives-orphans").rglob("*.wav")] == ["stale.wav"]  # kept, not deleted


def test_a_missing_wav_in_a_complete_corpus_is_written_again(tmp_path):
    source = _source(tmp_path / "src")
    output = tmp_path / "neg"
    _import(source, output)
    clean = _snapshot(output, source)
    (output / "wav" / "folder" / "noise" / "noise_d.wav").unlink()
    report = _import(source, output, update=True)
    assert _snapshot(output, source) == clean
    assert sum(report["added"]["files"].values()) == 0          # rewritten, not added: the collection is the same
    _import(source, output, update=True)
    assert _snapshot(output, source) == clean


def test_a_changed_wav_is_detected_by_its_hash_and_written_again(tmp_path):
    source = _source(tmp_path / "src")
    output = tmp_path / "neg"
    _import(source, output)
    clean = _snapshot(output, source)
    _noise(output / "wav" / "folder" / "noise" / "noise_d.wav", seed=99)  # same name, other content
    _import(source, output, update=True)
    assert _snapshot(output, source) == clean


def test_an_unrecoverable_missing_source_is_refused_not_dropped(tmp_path):
    source = _source(tmp_path / "src")
    output = tmp_path / "neg"
    _import(source, output)
    (output / "wav" / "folder" / "noise" / "noise_d.wav").unlink()
    (source / "noise" / "d.wav").unlink()
    with pytest.raises(NegativeImportError):
        _import(source, output, update=True)


# ----------------------------------------------------------------------------------------- ST-24: licences

CC = "http://creativecommons.org/licenses/"
CLIPS = {  # clip -> declared licence URL (None: the field is missing)
    "1": CC + "by-nc/3.0/", "2": CC + "by-nc/4.0/", "3": CC + "by-nc-nd/3.0/", "4": CC + "by-nc-sa/3.0/",
    "5": CC + "by-nc-nd/4.0/legalcode", "6": CC + "by-nc-sa/4.0/", "7": None, "8": "",
    "9": "http://example.org/licence/x", "10": CC + "by-nc-xx/3.0/", "11": CC + "by-nc/2.5/",
}


def _fsd50k(root: Path) -> Path:
    (root / "FSD50K.ground_truth").mkdir(parents=True)
    with (root / "FSD50K.ground_truth" / "dev.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["fname", "labels", "mids", "split"])
        for name in CLIPS:
            writer.writerow([name, "Wind", "", "train"])
    (root / "FSD50K.metadata").mkdir()
    info = {name: ({"uploader": f"u{name}"} if url is None else {"license": url, "uploader": f"u{name}"})
            for name, url in CLIPS.items()}
    (root / "FSD50K.metadata" / "dev_clips_info_FSD50K.json").write_text(json.dumps(info), encoding="utf-8")
    for seed, name in enumerate(CLIPS, start=1):
        _noise(root / "FSD50K.dev_audio" / f"{name}.wav", seed=seed, seconds=0.2)
    return root


def _licences(output: Path) -> dict:
    return {Path(row["source_file"]).stem: row["license"] for row in _rows(output / "transcript.csv", ",")}


def test_exactly_by_nc_excludes_nd_and_sa_and_records_the_version(tmp_path):
    report = import_negatives("fsd50k", _fsd50k(tmp_path / "fsd"), tmp_path / "neg", accept_license="CC-BY-NC")
    assert _licences(tmp_path / "neg") == {"1": "CC-BY-NC-3.0", "2": "CC-BY-NC-4.0", "11": "CC-BY-NC-2.5"}
    excluded = report["excluded"]
    for licence in ("CC-BY-NC-ND-3.0", "CC-BY-NC-SA-3.0", "CC-BY-NC-ND-4.0", "CC-BY-NC-SA-4.0"):
        assert excluded[f"license_not_accepted:{licence}"] == 1
    assert excluded["missing_license"] == 2 and sorted(report["excluded_examples"]["missing_license"]) == ["7", "8"]
    assert excluded["unknown_license"] == 2
    assert any(example.startswith("9:") for example in report["excluded_examples"]["unknown_license"])
    assert any(example.startswith("10:") for example in report["excluded_examples"]["unknown_license"])


@pytest.mark.parametrize("rule, imported", [
    ("CC-BY-NC-3.0", {"1": "CC-BY-NC-3.0"}),
    ("CC BY-NC 4.0", {"2": "CC-BY-NC-4.0"}),
    ("CC-BY-NC-ND", {"3": "CC-BY-NC-ND-3.0", "5": "CC-BY-NC-ND-4.0"}),
    ("CC-BY-NC-SA-4.0", {"6": "CC-BY-NC-SA-4.0"}),
])
def test_each_rule_takes_exactly_its_licence_and_version(tmp_path, rule, imported):
    import_negatives("fsd50k", _fsd50k(tmp_path / "fsd"), tmp_path / "neg", accept_license=rule)
    assert _licences(tmp_path / "neg") == imported


def test_licence_identifiers_are_exact():
    expected = {
        CC + "by-nc/3.0/": "CC-BY-NC-3.0", CC + "by-nc-nd/3.0/": "CC-BY-NC-ND-3.0", CC + "by-nc-sa/4.0/": "CC-BY-NC-SA-4.0",
        "https://creativecommons.org/licenses/by-nc/4.0/legalcode": "CC-BY-NC-4.0",
        "https://creativecommons.org/licenses/by/3.0/us/": "CC-BY-3.0-US",
        "http://creativecommons.org/publicdomain/zero/1.0/": "CC0-1.0",
        CC + "sampling+/1.0/": "CC-Sampling+-1.0",
    }
    for url, identifier in expected.items():
        assert negatives._license_id(url) == (identifier, None)
    assert negatives._license_id("") == (None, "missing_license")
    for url in (CC + "by-nc-xx/3.0/", CC + "by-nc/", "http://example.org/by-nc/3.0/", "CC-BY-NC"):
        assert negatives._license_id(url) == (None, "unknown_license")
