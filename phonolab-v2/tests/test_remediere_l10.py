"""L10 (ST-19, ST-22): corpus-builder metadata, on synthetic corpora only.

* ST-19: times declared in samples are read at the rate of their own source recording (1 600 samples at 16 kHz and
  4 410 samples at 44.1 kHz are both 0.1 s), in one collection with both rates; the interval is in the exported
  ``corpus-links.csv`` and the declared position decides which of two identical occurrences is verified. A source
  whose rate cannot be determined keeps its reason. In the automatic mode, a tie between incompatible time units is
  ambiguous, never resolved by the order of the candidates. Seconds and milliseconds keep their results.
* ST-22: a TextGrid where ``[1]`` is a structural index and also part of a quoted label (``a[1]``), with ``a`` and
  ``a[1]`` on different intervals: the parser skips the index and keeps both labels, distinct, up to the export.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab.corpus_links import parse_textgrid
from phonolab.speakers import link_speakers

R16, R44 = 16000, 44100


def _pcm(signal):
    return np.rint(np.clip(signal, -1, 1) * 32767).astype(np.int16)


def _wav(path: Path, rate: int, signal) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, rate, _pcm(signal))


def _table(path: Path, header, rows, delimiter=",") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def _cv(tmp: Path) -> list[Path]:
    """A Common Voice table with no clip of these recordings: the clip links are not what L10 checks."""
    _table(tmp / "cv" / "validated.tsv", ["client_id", "path", "sentence", "locale"],
           [["client0", "common_voice_ro_0.mp3", "unu", "ro"]], "\t")
    return [tmp / "cv" / "validated.tsv"]


def _segments(root: Path, items) -> None:
    """``items``: (file, speaker, phoneme, rate, samples); the dataset keeps every segment at its own rate."""
    for name, _, _, rate, samples in items:
        _wav(root / "wav" / name, rate, samples)
    _table(root / "transcript.txt", ["file", "speaker", "phoneme", "emotion", "condition", "split"],
           [[name, speaker, phoneme, "", "", ""] for name, speaker, phoneme, _, _ in items], "|")


def _links(out: Path) -> dict[str, dict]:
    return {row["file"]: row for row in csv.DictReader((out / "corpus-links.csv").open(encoding="utf-8"))}


def _run(tmp: Path, corpus: Path, name: str, **options):
    out = tmp / name
    report = link_speakers(corpus / "foneme", _cv(tmp), report=out, corpus=corpus, corpus_options=options)
    return report["corpus_metadata"], _links(out)


# ------------------------------------------------------------------------------------------- ST-19

def _two_rates(tmp: Path, header=("seg", "rec", "inceput", "sfarsit"), unit="samples") -> Path:
    """Two source recordings, at 16 kHz and at 44.1 kHz. In each, the same 0.1 s fragment occurs at 1 s and at 2 s
    (silence around both), and segments_info declares the second occurrence. A third row names a recording that does
    not exist, so its rate cannot be determined."""
    rng = np.random.default_rng(19)
    corpus = tmp / "proiect"
    fragments = {}
    for stem, rate in (("rec16", R16), ("rec44", R44)):
        signal = np.zeros(3 * rate)
        signal[: rate // 2] = 0.2 * rng.standard_normal(rate // 2)
        fragment = 0.3 * rng.standard_normal(rate // 10)          # 1 600 or 4 410 samples = 0.1 s
        signal[rate:rate + len(fragment)] = fragment
        signal[2 * rate:2 * rate + len(fragment)] = fragment
        _wav(corpus / "_work" / "corpus" / f"{stem}.wav", rate, signal)
        fragments[stem] = (rate, fragment)
    values = {"samples": [(32000, 33600), (88200, 92610), (8000, 9600)],
              "s": [(2.0, 2.1), (2.0, 2.1), (0.5, 0.6)],
              "ms": [(2000, 2100), (2000, 2100), (500, 600)]}[unit]
    _table(corpus / "segments_info.csv", list(header),
           [["wav/1.wav", "rec16", *values[0]], ["wav/2.wav", "rec44", *values[1]], ["wav/3.wav", "rec_lipsa", *values[2]]])
    _segments(corpus / "foneme", [("1.wav", "s1", "a", R16, fragments["rec16"][1]),
                                  ("2.wav", "s2", "a", R44, fragments["rec44"][1]),
                                  ("3.wav", "s3", "a", R16, 0.3 * rng.standard_normal(R16 // 10))])
    return corpus


def _interval(row):
    return float(row["declared_start_seconds"]), float(row["declared_end_seconds"])


def test_declared_samples_use_the_rate_of_each_source(tmp_path):
    meta, links = _run(tmp_path, _two_rates(tmp_path), "r", time_unit="samples")
    unit = meta["segments_info_schema"]["time_unit"]
    assert unit["unit"] == "samples" and unit["how"] == "declared" and unit["per_source_rate"] is True
    assert unit["source_rates"] == {"rec16": R16, "rec44": R44}
    # 1 600 samples at 16 kHz and 4 410 samples at 44.1 kHz: both 0.1 s, both from 2.0 s, in the exported file
    assert _interval(links["1.wav"]) == pytest.approx((2.0, 2.1), abs=1e-9)
    assert _interval(links["2.wav"]) == pytest.approx((2.0, 2.1), abs=1e-9)
    assert links["1.wav"]["time_basis"] == "samples@16000" and links["2.wav"]["time_basis"] == "samples@44100"
    # the declared position decides between the two identical occurrences (1 s and 2 s)
    for name in ("1.wav", "2.wav"):
        assert links[name]["position_basis"] == "declared_time" and links[name]["recording_verified_by_audio"] == "True"
        assert float(links[name]["offset_seconds"]) == pytest.approx(2.0, abs=1e-4)


def test_a_source_without_a_determinable_rate_keeps_its_reason(tmp_path):
    meta, links = _run(tmp_path, _two_rates(tmp_path), "r", time_unit="samples")
    unit = meta["segments_info_schema"]["time_unit"]
    assert unit["rate_unknown"] == {"rec_lipsa": "recording_not_found"}
    assert unit["segments_without_time"] == {"sample_rate_unknown:recording_not_found": 1}
    row = links["3.wav"]
    assert row["time_unknown_reason"] == "sample_rate_unknown:recording_not_found"
    assert row["declared_start_seconds"] == "" and row["declared_end_seconds"] == "" and row["time_basis"] == ""


def test_automatic_mode_recognises_samples_by_audio_at_each_rate(tmp_path):
    corpus = _two_rates(tmp_path, header=("seg", "rec", "start_sample", "end_sample"))
    meta, links = _run(tmp_path, corpus, "r")
    unit = meta["segments_info_schema"]["time_unit"]
    assert (unit["unit"], unit["how"], unit["verified_rows"]) == ("samples", "verified_by_audio", 2)
    assert unit["votes"] == {"samples": 2}
    assert _interval(links["1.wav"]) == pytest.approx((2.0, 2.1), abs=1e-9)
    assert _interval(links["2.wav"]) == pytest.approx((2.0, 2.1), abs=1e-9)
    assert float(links["2.wav"]["offset_seconds"]) == pytest.approx(2.0, abs=1e-4)


def _zero_start(tmp: Path, rows) -> Path:
    """One 16 kHz recording; each row is (start, end, first sample, samples) of a segment cut from it."""
    rng = np.random.default_rng(22)
    corpus = tmp / "zero"
    signal = 0.3 * rng.standard_normal(R16)
    _wav(corpus / "_work" / "corpus" / "rec16.wav", R16, signal)
    _table(corpus / "segments_info.csv", ["seg", "rec", "inceput", "sfarsit"],
           [[f"wav/{index}.wav", "rec16", start, end] for index, (start, end, _, _) in enumerate(rows, 1)])
    _segments(corpus / "foneme", [(f"{index}.wav", f"s{index}", "a", R16, signal[first:first + length])
                                  for index, (_, _, first, length) in enumerate(rows, 1)])
    return corpus


def test_automatic_mode_keeps_a_tie_between_incompatible_units_ambiguous(tmp_path):
    # start 0, end 20: 20 ms or 20 samples (1.25 ms) both fit a 20 ms segment within the 0.05 s tolerance
    meta, links = _run(tmp_path, _zero_start(tmp_path, [(0, 20, 0, 320)]), "r")
    unit = meta["segments_info_schema"]["time_unit"]
    assert unit["how"] == "ambiguous" and unit["unit"] is None and unit["scale"] is None
    assert unit["tied_units"] == ["ms", "samples"] and unit["votes"] == {"ms": 1, "samples": 1}
    assert links["1.wav"]["time_unknown_reason"] == "time_unit_ambiguous" and links["1.wav"]["declared_start_seconds"] == ""
    assert links["1.wav"]["position_basis"] == "whole_recording_search"


def test_automatic_mode_reports_rows_that_contradict_the_majority_unit(tmp_path):
    rows = [(100, 200, 1600, 1600), (300, 400, 4800, 1600),     # ms only (0.1 s segments)
            (0, 2000, 0, 2000)]                                  # samples only: 2 000 samples = 0.125 s, 2 s in ms
    meta, _ = _run(tmp_path, _zero_start(tmp_path, rows), "r")
    unit = meta["segments_info_schema"]["time_unit"]
    assert unit["how"] == "conflicting" and unit["unit"] is None
    assert unit["votes"] == {"ms": 2, "samples": 1} and unit["rows_not_explained_by_majority"] == ["3.wav"]


@pytest.mark.parametrize("unit,mode", [("s", "s"), ("ms", "ms"), ("s", "auto"), ("ms", "auto")])
def test_seconds_and_milliseconds_keep_their_results(tmp_path, unit, mode):
    meta, links = _run(tmp_path, _two_rates(tmp_path, unit=unit), "r", time_unit=mode)
    found = meta["segments_info_schema"]["time_unit"]
    assert found["unit"] == unit and found["scale"] == {"s": 1.0, "ms": 1e-3}[unit]
    assert found["how"] == ("declared" if mode != "auto" else "verified_by_audio")
    for name in ("1.wav", "2.wav"):
        assert _interval(links[name]) == pytest.approx((2.0, 2.1), abs=1e-9) and links[name]["time_basis"] == unit
        assert float(links[name]["offset_seconds"]) == pytest.approx(2.0, abs=1e-4)
        assert links[name]["recording_verified_by_audio"] == "True"
    assert _interval(links["3.wav"]) == pytest.approx((0.5, 0.6), abs=1e-9)   # s / ms need no source rate


# ------------------------------------------------------------------------------------------- ST-22

def _grid_long(path: Path, duration, tiers) -> None:
    lines = ['File type = "ooTextFile"', 'Object class = "TextGrid"', "", "xmin = 0 ", f"xmax = {duration} ",
             "tiers? <exists> ", f"size = {len(tiers)} ", "item []: "]
    for number, (name, intervals) in enumerate(tiers, 1):
        lines += [f"    item [{number}]:", '        class = "IntervalTier" ', f'        name = "{name}" ',
                  "        xmin = 0 ", f"        xmax = {duration} ", f"        intervals: size = {len(intervals)} "]
        for position, (start, stop, text) in enumerate(intervals, 1):
            lines += [f"        intervals [{position}]:", f"            xmin = {start} ", f"            xmax = {stop} ",
                      f'            text = "{text}" ']
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _grid_short(path: Path, duration, tiers) -> None:
    lines = ['File type = "ooTextFile"', 'Object class = "TextGrid"', "", "0", str(duration), "<exists>", str(len(tiers))]
    for name, intervals in tiers:
        lines += ['"IntervalTier"', f'"{name}"', "0", str(duration), str(len(intervals))]
        for start, stop, text in intervals:
            lines += [str(start), str(stop), f'"{text}"']
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


PHONES = [(0, 0.1, ""), (0.1, 0.2, "a"), (0.2, 0.3, ""), (0.3, 0.4, "a[1]"), (0.4, 0.5, "[]"), (0.5, 0.6, "e [ 2 ]")]
TIERS = [("words[1]", [(0, 0.6, "cuvant")]), ("phones[2]", PHONES)]


@pytest.mark.parametrize("writer", [_grid_long, _grid_short])
def test_textgrid_keeps_bracketed_labels_and_tier_names(tmp_path, writer):
    writer(tmp_path / "g.TextGrid", 0.6, TIERS)
    grid = parse_textgrid(tmp_path / "g.TextGrid")
    assert [tier.name for tier in grid.tiers] == ["words[1]", "phones[2]"]
    assert grid.tiers[1].intervals == [(0.0, 0.1, ""), (0.1, 0.2, "a"), (0.2, 0.3, ""), (0.3, 0.4, "a[1]"),
                                       (0.4, 0.5, "[]"), (0.5, 0.6, "e [ 2 ]")]
    assert len({label for _, _, label in grid.tiers[1].intervals if label}) == 4      # a and a[1] stay distinct


def _bracket_corpus(tmp: Path, with_audio: bool) -> Path:
    """One 16 kHz recording with a TextGrid (a at 0.1-0.2 s, a[1] at 0.3-0.4 s, both 0.1 s); two segments cut there,
    labelled a and a[1] in the transcript."""
    rng = np.random.default_rng(23)
    corpus = tmp / ("grid_audio" if with_audio else "grid_only")
    signal = 0.3 * rng.standard_normal(int(0.6 * R16))
    if with_audio:
        _wav(corpus / "_work" / "corpus" / "rec.wav", R16, signal)
        _table(corpus / "segments_info.csv", ["seg", "rec", "inceput", "sfarsit"],
               [["wav/1.wav", "rec", 0.1, 0.2], ["wav/2.wav", "rec", 0.3, 0.4]])
    _grid_long(corpus / "_work" / "corpus" / "rec.TextGrid", 0.6, TIERS)
    _segments(corpus / "foneme", [("1.wav", "s1", "a", R16, signal[1600:3200]),
                                  ("2.wav", "s2", "a[1]", R16, signal[4800:6400])])
    return corpus


def test_bracketed_label_survives_to_the_exported_links(tmp_path):
    meta, links = _run(tmp_path, _bracket_corpus(tmp_path, with_audio=True), "r", time_unit="s")
    assert meta["textgrid"]["phones"] == "phones[2]" and meta["textgrid"]["words"] == "words[1]"
    assert links["1.wav"]["textgrid_label"] == "a" and links["2.wav"]["textgrid_label"] == "a[1]"
    assert meta["segments"]["label_differs_from_textgrid"] == 0
    assert "label_differs_from_textgrid" not in links["2.wav"]["notes"]
    saved = json.loads((tmp_path / "r" / "speakers-report.json").read_text(encoding="utf-8"))
    assert saved["corpus_metadata"]["textgrid"]["phones"] == "phones[2]"


def test_textgrid_interval_evidence_does_not_merge_a_and_a1(tmp_path):
    # no recording audio: the only evidence is the unique TextGrid interval with the same label and duration
    meta, links = _run(tmp_path, _bracket_corpus(tmp_path, with_audio=False), "r")
    assert meta["segments"]["recording_by_evidence"] == {"textgrid_interval": 2}
    for name, start, label in (("1.wav", 0.1, "a"), ("2.wav", 0.3, "a[1]")):
        assert links[name]["segment_evidence"] == "textgrid_interval=rec"
        assert float(links[name]["offset_seconds"]) == pytest.approx(start)
        assert links[name]["position_basis"] == "textgrid_interval" and links[name]["textgrid_label"] == label
