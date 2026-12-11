"""Recover the link segment -> original recording -> Common Voice clip from a corpus builder's own metadata.

A phonetic corpus prepared by an alignment pipeline usually keeps, next to ``foneme/``:

* ``state.json`` - the pipeline state (which clips were downloaded, how they were renamed, ...);
* ``segments_info.csv`` - one row per cut segment (segment file, source recording, times, label ...);
* ``_work/corpus`` - the original recordings the segments were cut from;
* ``*.TextGrid`` - the forced alignment of every recording (phone and word tiers).

Nothing about their schema is assumed. In particular a ``speaker`` value such as ``speaker1`` is never
taken to be a clip name: it becomes a clip only when the metadata *says* so (``state.json`` maps it to a
single clip) or when the audio proves it. Every link carries its evidence; disagreeing evidence is a
conflict in :func:`phonolab.speakers.link_speakers`, never a choice.

Evidence for ``segment -> recording``:

* ``segments_info`` - the row of the segment names a recording (column detected from the values, not
  from the names) and, when times are present, the audio at those times is checked;
* ``segment_audio`` - the segment waveform is found in exactly one original recording (threshold and
  margin over *all* candidate recordings);
* ``textgrid_interval`` - the only TextGrid interval of all recordings with the segment's label and
  duration (to one millisecond); weak, used only when unique.

Evidence for ``recording -> clip``:

* ``recording_name`` - the recording file stem is a Common Voice clip stem;
* ``state_json`` - ``state.json`` associates the recording (or the segment, or its ``speaker`` value when
  that value maps to exactly one clip) with a clip;
* ``recording_audio`` - the recording audio is found in exactly one Common Voice clip (``--clips``), the
  candidates being narrowed by the TextGrid words when available.

The TextGrid also gives, at the matched position, the aligner's label and boundaries: disagreements are
reported as suspect labels / segmentation differences and nothing is removed.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np

from .dataset import read_audio

AUDIO_SUFFIXES = (".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a")
_START_HINTS = ("start", "begin", "onset", "xmin", "t0", "from", "tstart", "inceput")
_END_HINTS = ("end", "stop", "xmax", "t1", "to", "tend", "sfarsit", "offset")
_MS_HINTS = ("ms", "msec", "milli")
_SAMPLE_HINTS = ("sample", "frame", "smp")


class CorpusLinkError(ValueError):
    pass


# ----------------------------------------------------------------------------------------- TextGrid

@dataclass
class Tier:
    name: str
    kind: str
    intervals: list[tuple[float, float, str]] = field(default_factory=list)


@dataclass
class TextGrid:
    xmin: float
    xmax: float
    tiers: list[Tier]


def _decode_text(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


#: L10 (ST-22): a quoted string is consumed whole before anything else, so a bracketed index (``item [1]:``,
#: ``intervals [3]:``) is recognised only outside the strings; ``"a[1]"`` or a tier named ``"phones[2]"`` stay intact.
_TOKEN = re.compile(r'"((?:[^"]|"")*)"|(\[\s*\d*\s*\])|(?<![\w.])([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)(?![\w.])'
                    r'|(<exists>|<absent>)')


def parse_textgrid(path: str | Path) -> TextGrid:
    """Praat TextGrid in the long or the short text format (UTF-8, UTF-16 or Latin-1)."""
    text = _decode_text(Path(path).read_bytes())
    tokens: list[str | float] = []
    for match in _TOKEN.finditer(text):
        if match.group(1) is not None:
            tokens.append(match.group(1).replace('""', '"'))
        elif match.group(2) is not None:
            continue                                  # a structural index outside the strings, not a value
        elif match.group(3) is not None:
            tokens.append(float(match.group(3)))
        elif match.group(4) == "<absent>":
            return TextGrid(0.0, 0.0, [])
    position = 0

    def take(kind):
        nonlocal position
        if position >= len(tokens) or not isinstance(tokens[position], kind):
            raise CorpusLinkError(f"{path}: malformed TextGrid near token {position}")
        position += 1
        return tokens[position - 1]

    if take(str) != "ooTextFile" or take(str) != "TextGrid":
        raise CorpusLinkError(f"{path}: not a Praat TextGrid")
    xmin, xmax, size = take(float), take(float), int(take(float))
    tiers = []
    for _ in range(size):
        kind, name = take(str), take(str)
        take(float), take(float)
        count = int(take(float))
        tier = Tier(name, kind)
        for _ in range(count):
            if kind == "IntervalTier":
                start, stop = take(float), take(float)
                tier.intervals.append((start, stop, take(str).strip()))
            else:
                moment = take(float)
                tier.intervals.append((moment, moment, take(str).strip()))
        tiers.append(tier)
    return TextGrid(xmin, xmax, tiers)


def _choose_tiers(grids: Mapping[str, TextGrid], phonemes: set[str]) -> dict:
    """Phone tier = the interval tier whose non-empty labels are most often transcript phonemes."""
    scores = defaultdict(lambda: [0, 0, 0.0])
    for grid in grids.values():
        for tier in grid.tiers:
            if tier.kind != "IntervalTier":
                continue
            labels = [(stop - start, label) for start, stop, label in tier.intervals if label]
            entry = scores[tier.name]
            entry[0] += sum(label in phonemes for _, label in labels)
            entry[1] += len(labels)
            entry[2] += sum(duration for duration, _ in labels)
    if not scores:
        return {"phones": None, "words": None, "scores": {}}
    fraction = {name: (hit / total if total else 0.0) for name, (hit, total, _) in scores.items()}
    phones = max(fraction, key=lambda name: (fraction[name], scores[name][1]))
    mean = {name: (seconds / total if total else 0.0) for name, (_, total, seconds) in scores.items()}
    others = [name for name in scores if name != phones]
    words = max(others, key=lambda name: ("word" in name.casefold(), mean[name])) if others else None
    return {"phones": phones if fraction[phones] > 0 else None, "words": words,
            "scores": {name: {"phoneme_fraction": round(fraction[name], 4), "labels": scores[name][1]} for name in scores}}


# ----------------------------------------------------------------------------------------- discovery

def _find(corpus: Path, name: str, explicit) -> Path | None:
    if explicit:
        return Path(explicit)
    for candidate in (corpus / name, corpus / "_work" / name):
        if candidate.is_file():
            return candidate
    found = sorted(path for path in corpus.rglob(name) if path.is_file())
    return found[0] if found else None


def _stem(value: str) -> str:
    from .speakers import clip_stem

    return clip_stem(value)


def _recordings(corpus: Path, explicit) -> dict[str, Path]:
    directory = Path(explicit) if explicit else corpus / "_work" / "corpus"
    found: dict[str, Path] = {}
    if directory.is_dir():
        for path in sorted(directory.rglob("*")):
            if path.is_file() and path.suffix.casefold() in AUDIO_SUFFIXES:
                stem = _stem(path.name)
                if stem not in found or path.suffix.casefold() == ".wav":
                    found[stem] = path
    return found


def _textgrids(corpus: Path, explicit) -> dict[str, Path]:
    roots = [Path(explicit)] if explicit else [corpus]
    found = {}
    for root in roots:
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix.casefold() == ".textgrid":
                found.setdefault(path.stem, path)
    return found


# ----------------------------------------------------------------------------------------- state.json

def _state_associations(state, files: set[str], speakers: set[str], recordings: set[str], clips: set[str]):
    """(kind, id) -> {clip stem: [json paths]} for every association written in ``state.json``.

    A dict associates a key with the references in its value, and sibling string values with each
    other. References are recognized by their values only: segment files, ``speaker`` values,
    recording stems and clip stems.
    """
    found = defaultdict(lambda: defaultdict(list))
    file_stems = {Path(name).stem: name for name in files}

    def kinds(value: str):
        out = []
        stem = _stem(value)
        if value in files or Path(value).name in files:
            out.append(("segment", value if value in files else Path(value).name))
        elif stem in file_stems and not stem.isdigit():
            out.append(("segment", file_stems[stem]))
        if value in speakers:
            out.append(("speaker_value", value))
        if stem in recordings:
            out.append(("recording", stem))
        if stem in clips:
            out.append(("clip", stem))
        return out

    def shallow_strings(value):
        if isinstance(value, str):
            return [value]
        if isinstance(value, dict):
            return [item for item in value.values() if isinstance(item, str)]
        if isinstance(value, list):
            return [item for item in value if isinstance(item, str)]
        return []

    def note(entities, refs, path):
        for entity in entities:
            if entity[0] == "clip":
                continue
            for ref in refs:
                if ref[0] == "clip" and ref != entity:
                    found[entity][ref[1]].append(path)
                elif ref[0] == "recording" and entity[0] != "recording":
                    found[entity][f"recording:{ref[1]}"].append(path)

    def walk(node, path):
        if isinstance(node, dict):
            siblings = [kind for value in node.values() for item in shallow_strings(value) if not isinstance(value, dict)
                        for kind in kinds(item)]
            note(siblings, siblings, path)
            for key, value in node.items():
                key_kinds = kinds(str(key))
                if key_kinds:
                    refs = [kind for item in shallow_strings(value) for kind in kinds(item)]
                    note(key_kinds, refs, f"{path}.{key}")
                    reverse = [kind for kind in refs if kind[0] != "clip"]
                    note(reverse, [kind for kind in key_kinds if kind[0] in {"clip", "recording"}], f"{path}.{key}")
                walk(value, f"{path}.{key}")
        elif isinstance(node, list):
            for position, value in enumerate(node):
                walk(value, f"{path}[{position}]")

    walk(state, "$")
    return found


# ----------------------------------------------------------------------------------------- segments_info.csv

def _read_table(path: Path) -> tuple[list[str], list[dict[str, str]], str]:
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    sample = raw[:65536]
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = ","
    reader = csv.DictReader(raw.splitlines(), delimiter=delimiter)
    header = [name.strip() for name in (reader.fieldnames or [])]
    rows = [{(key or "").strip(): (value or "").strip() for key, value in row.items() if key is not None} for row in reader]
    return header, rows, delimiter


def _detect_columns(header, rows, files, speakers, recordings, clips, phonemes, overrides, durations=None) -> dict:
    """Columns recognized from their values (fraction of matching values), overridable by name."""
    file_stems = {Path(name).stem: name for name in files}
    columns = {}

    def fraction(column, test):
        values = [row.get(column, "") for row in rows if row.get(column, "")]
        return (sum(bool(test(value)) for value in values) / len(values)) if values else 0.0

    def segment_of(value):
        if value in files:
            return value
        name = Path(value.replace("\\", "/")).name
        if name in files:
            return name
        return file_stems.get(Path(name).stem)

    tests = {
        "file": segment_of,
        "recording": lambda value: _stem(value) in recordings or _stem(value) in clips,
        "speaker": lambda value: value in speakers,
        "label": lambda value: value in phonemes,
    }
    used = set()
    for role, test in tests.items():
        if overrides.get(role):
            if overrides[role] not in header:
                raise CorpusLinkError(f"segments_info has no column {overrides[role]!r} (columns {header})")
            columns[role] = overrides[role]
            used.add(overrides[role])
            continue
        scored = sorted(((fraction(column, test), column) for column in header if column not in used), reverse=True)
        if scored and scored[0][0] >= 0.5:
            columns[role] = scored[0][1]
            used.add(scored[0][1])
    numeric = [column for column in header if column not in used and rows
               and fraction(column, lambda value: re.fullmatch(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", value)) > 0.9]
    for role, hints in (("start", _START_HINTS), ("end", _END_HINTS)):
        if overrides.get(role):
            columns[role] = overrides[role]
            continue
        named = [column for column in numeric if any(hint in column.casefold() for hint in hints)
                 and column not in columns.values()]
        if named:
            columns[role] = named[0]
    how = "names" if "start" in columns and "end" in columns else None
    if how is None and durations and "file" in columns:
        # From the values: the pair (a, b) with b > a whose difference is proportional to the segment duration.
        best = None
        free = [column for column in numeric if column not in columns.values()]
        for first in free:
            for second in free:
                if first == second:
                    continue
                ratios = []
                for row in rows:
                    segment = segment_of(row.get(columns["file"], ""))
                    try:
                        width = float(row[second]) - float(row[first])
                    except (KeyError, ValueError):
                        continue
                    if segment in durations and durations[segment] > 0:
                        ratios.append(width / durations[segment])
                if len(ratios) < 3 or np.mean(np.asarray(ratios) > 0) < 0.95:
                    continue
                median = float(np.median(ratios))
                spread = float(np.median(np.abs(np.asarray(ratios) - median))) / abs(median) if median else np.inf
                if spread < 0.05 and (best is None or spread < best[0]):
                    best = (spread, first, second, median)
        if best:
            columns["start"], columns["end"] = best[1], best[2]
            how = f"values (difference / segment duration = {best[3]:.4g})"
    return {"columns": columns, "segment_of": segment_of, "times_from": how}


# ----------------------------------------------------------------------------------------- main

def recover_corpus_links(corpus: str | Path, dataset_root: Path, txt_rows: Sequence[dict], index, *,
                         clips_dir: Path | None = None, decoder: str = "auto", min_correlation: float = 0.99,
                         margin: float = 0.05, max_candidates: int = 200, state: str | Path | None = None,
                         segments_info: str | Path | None = None, recordings: str | Path | None = None,
                         textgrids: str | Path | None = None, columns: Mapping[str, str] | None = None,
                         time_unit: str = "auto", tolerance_seconds: float = 0.05, search_audio: bool = True):
    """Return ``(report, links)``: ``links[file] = {"clips": {evidence: clip stem}, "notes": [...], ...}``."""
    from .speakers import _ClipCache, _mono, _words, best_alignment

    corpus = Path(corpus)
    if not corpus.is_dir():
        raise CorpusLinkError(f"Corpus directory not found: {corpus}")
    if time_unit not in {"auto", "s", "ms", "samples"}:
        raise CorpusLinkError("time_unit must be auto, s, ms or samples")
    files = {row["file"] for row in txt_rows}
    speakers = {row["speaker"] for row in txt_rows if row.get("speaker")}
    phonemes = {row["phoneme"] for row in txt_rows if row.get("phoneme")}
    by_file = {row["file"]: row for row in txt_rows}
    clips = set(index.clips)
    state_path = _find(corpus, "state.json", state)
    info_path = _find(corpus, "segments_info.csv", segments_info)
    recording_files = _recordings(corpus, recordings)
    grid_files = _textgrids(corpus, textgrids)
    report: dict = {"corpus": str(corpus), "state_json": str(state_path) if state_path else None,
                    "segments_info": str(info_path) if info_path else None,
                    "recordings_found": len(recording_files), "textgrids_found": len(grid_files)}
    notes: dict[str, list[str]] = defaultdict(list)
    links: dict[str, dict] = defaultdict(lambda: {"clips": {}, "notes": []})

    # TextGrids
    grids, grid_errors = {}, []
    for stem, path in grid_files.items():
        try:
            grids[stem] = parse_textgrid(path)
        except (CorpusLinkError, UnicodeDecodeError, ValueError) as error:
            grid_errors.append(f"{path.name}: {error}")
    tiers = _choose_tiers(grids, phonemes)
    report["textgrid"] = {"parsed": len(grids), "errors": grid_errors[:20], **tiers}

    def grid_tier(stem, name):
        grid = grids.get(stem)
        return next((tier for tier in grid.tiers if tier.name == name), None) if grid and name else None

    # state.json
    associations = {}
    if state_path:
        try:
            state_data = json.loads(state_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as error:
            raise CorpusLinkError(f"{state_path} is not readable JSON: {error}") from error
        associations = _state_associations(state_data, files, speakers, set(recording_files) | set(grids), clips)
        report["state_associations"] = Counter(entity[0] for entity in associations)

    # recording -> clip
    recording_ids = sorted(set(recording_files) | set(grids))
    recording_clip: dict[str, dict[str, str]] = defaultdict(dict)
    for stem in recording_ids:
        if stem in clips:
            recording_clip[stem]["recording_name"] = stem
        state_clips = {clip for clip in associations.get(("recording", stem), {}) if not clip.startswith("recording:")}
        if len(state_clips) == 1:
            recording_clip[stem]["state_json"] = state_clips.pop()
        elif len(state_clips) > 1:
            notes["recording_maps_to_several_clips_in_state_json"].append(stem)
    from .speakers import _clip_files

    clip_files = _clip_files(clips_dir, index.clips) if clips_dir else {}
    clip_cache = _ClipCache(clip_files, decoder)
    recording_cache = _ClipCache(recording_files, decoder)
    sentences = {stem: set(_words(clip.sentence)) for stem, clip in index.clips.items()}
    audio_rate = 16000
    if clip_files and search_audio:
        for stem in recording_ids:
            if stem not in recording_files:
                continue
            words_tier = grid_tier(stem, tiers.get("words"))
            words = set(_words(" ".join(label for _, _, label in words_tier.intervals))) if words_tier else set()
            candidates = [clip for clip in clip_files if not words or words <= sentences.get(clip, set())]
            if len(candidates) > max_candidates:
                notes["recording_audio_too_many_candidates"].append(stem)
                continue
            recording = recording_cache.get(stem, audio_rate)
            excerpt_length = min(len(recording), 4 * audio_rate)
            begin = (len(recording) - excerpt_length) // 2
            excerpt = recording[begin:begin + excerpt_length]
            scores = []
            for clip in candidates:
                audio = clip_cache.get(clip, audio_rate)
                if len(excerpt) <= len(audio):
                    score, _ = best_alignment(audio, excerpt)
                else:
                    middle = (len(audio) - min(len(audio), excerpt_length)) // 2
                    score, _ = best_alignment(recording, audio[middle:middle + min(len(audio), excerpt_length)])
                scores.append((score, clip))
            scores.sort(key=lambda item: (-item[0], item[1]))
            if scores and scores[0][0] >= min_correlation and (len(scores) == 1 or scores[1][0] <= scores[0][0] - margin):
                recording_clip[stem]["recording_audio"] = scores[0][1]
            elif scores and scores[0][0] >= min_correlation:
                notes["recording_audio_ambiguous"].append(stem)
    recording_conflicts = [stem for stem, evidence in recording_clip.items() if len(set(evidence.values())) > 1]
    report["recordings"] = {
        "total": len(recording_ids), "with_clip": sum(1 for evidence in recording_clip.values() if evidence),
        "by_evidence": dict(Counter(kind for evidence in recording_clip.values() for kind in evidence)),
        "conflicts": recording_conflicts[:50],
        "without_clip": [stem for stem in recording_ids if not recording_clip.get(stem)][:50]}

    # segment -> recording (segments_info, audio, TextGrid) -----------------------------------------
    segment_recording: dict[str, dict[str, str]] = defaultdict(dict)
    segment_times: dict[str, tuple[float, float]] = {}
    detail: dict[str, dict] = defaultdict(dict)
    if info_path:
        header, info_rows, delimiter = _read_table(info_path)
        durations = {}
        for name in files:
            try:
                audio = read_audio(dataset_root / "wav" / name)
                durations[name] = audio.frames / audio.sample_rate
            except (OSError, ValueError):
                pass
        detected = _detect_columns(header, info_rows, files, speakers, set(recording_ids), clips, phonemes,
                                   dict(columns or {}), durations)
        cols, segment_of = detected["columns"], detected["segment_of"]
        report["segments_info_schema"] = {"columns": cols, "delimiter": delimiter, "rows": len(info_rows), "header": header,
                                          "times_from": detected["times_from"]}
        if "file" not in cols:
            notes["segments_info_without_segment_column"].append(str(info_path))
        rows_by_segment = defaultdict(list)
        for row in info_rows:
            segment = segment_of(row.get(cols.get("file", ""), "")) if "file" in cols else None
            if segment:
                rows_by_segment[segment].append(row)
        source_rates, rate_unknown = {}, {}

        def rate_of(stem):
            return _rate_of(stem, recording_files, recording_cache, source_rates, rate_unknown)

        unit_scale = _time_unit(time_unit, cols, rows_by_segment, recording_files, recording_cache, dataset_root,
                                min_correlation, tolerance_seconds, audio_rate, rate_of)
        report["segments_info_schema"]["time_unit"] = unit_scale
        without_time = Counter()
        for segment, rows in rows_by_segment.items():
            if len(rows) > 1:
                notes["segments_info_several_rows_for_segment"].append(segment)
                continue
            row = rows[0]
            if "recording" in cols and row.get(cols["recording"]):
                reference = _stem(row[cols["recording"]])
                if reference in recording_ids:
                    segment_recording[segment]["segments_info"] = reference
                elif reference in clips:
                    links[segment]["clips"]["segments_info"] = reference
            if "label" in cols and row.get(cols["label"]) and row[cols["label"]] != by_file[segment].get("phoneme", ""):
                links[segment]["notes"].append("label_differs_from_segments_info")
            if "start" in cols and "end" in cols:
                # L10 (ST-19): seconds per unit for this row; samples at the rate of the row's own source recording
                scale, basis, reason = unit_scale.get("scale"), unit_scale.get("unit"), None
                if unit_scale.get("unit") == "samples":
                    stem = _stem(row.get(cols["recording"], "")) if "recording" in cols else ""
                    source_rate = rate_of(stem) if stem else None
                    if source_rate:
                        scale, basis = 1.0 / source_rate, f"samples@{source_rate}"
                    else:
                        reason = ("sample_rate_unknown:" + rate_unknown[stem] if stem
                                  else "sample_rate_unknown:no_recording_named")
                elif not scale:
                    reason = f"time_unit_{unit_scale.get('how')}"
                if reason is None:
                    try:
                        segment_times[segment] = (float(row[cols["start"]]) * scale, float(row[cols["end"]]) * scale)
                        detail[segment].update(declared_start_seconds=segment_times[segment][0],
                                               declared_end_seconds=segment_times[segment][1], time_basis=basis)
                    except ValueError:
                        reason = "time_not_numeric"
                if reason:
                    detail[segment]["time_unknown_reason"] = reason
                    without_time[reason] += 1
            if "speaker" in cols and row.get(cols["speaker"]) and row[cols["speaker"]] != by_file[segment].get("speaker"):
                links[segment]["notes"].append("speaker_value_differs_from_segments_info")
        if unit_scale.get("unit") == "samples" or source_rates or rate_unknown:
            unit_scale.update(source_rates=dict(sorted(source_rates.items())), rate_unknown=dict(sorted(rate_unknown.items())))
        unit_scale["segments_without_time"] = dict(without_time)

    # audio verification of the stated recording/time, and search among all recordings otherwise
    segment_audio = {}
    for segment in sorted(files):
        try:
            audio = read_audio(dataset_root / "wav" / segment)
        except (OSError, ValueError):
            links[segment]["notes"].append("segment_unreadable")
            continue
        samples = _mono(audio.samples)
        if audio.sample_rate != audio_rate:
            from .speakers import _resample

            samples = _resample(samples, audio.sample_rate, audio_rate)
        segment_audio[segment] = samples
        stated = segment_recording[segment].get("segments_info")
        if stated and stated in recording_files:
            recording = recording_cache.get(stated, audio_rate)
            if segment in segment_times:
                start, _ = segment_times[segment]
                low = max(0, int((start - tolerance_seconds) * audio_rate))
                high = min(len(recording), int((start + tolerance_seconds) * audio_rate) + len(samples))
                score, offset = best_alignment(recording[low:high], samples)
                offset += low
                basis = "declared_time"
            else:
                score, offset = best_alignment(recording, samples)
                basis = "whole_recording_search"
            detail[segment].update(recording_correlation=score, offset_seconds=offset / audio_rate if offset >= 0 else None,
                                   position_basis=basis)
            if score >= min_correlation:
                detail[segment]["recording_verified_by_audio"] = True
                continue
            links[segment]["notes"].append("segments_info_not_confirmed_by_audio")
        if not search_audio or not recording_files or len(samples) < 0.025 * audio_rate:
            continue
        if len(recording_files) > max_candidates:
            notes["segment_audio_too_many_recordings"].append(segment)
            continue
        scores = []
        for stem in recording_files:
            score, offset = best_alignment(recording_cache.get(stem, audio_rate), samples)
            scores.append((score, offset, stem))
        scores.sort(key=lambda item: (-item[0], item[2]))
        if scores and scores[0][0] >= min_correlation and (len(scores) == 1 or scores[1][0] <= scores[0][0] - margin):
            segment_recording[segment]["segment_audio"] = scores[0][2]
            detail[segment].update(recording_correlation=scores[0][0], offset_seconds=scores[0][1] / audio_rate,
                                   recording_verified_by_audio=True, position_basis="audio_search_all_recordings")
        elif scores and scores[0][0] >= min_correlation:
            links[segment]["notes"].append("segment_audio_ambiguous_among_recordings")

    # TextGrid: unique interval with the same label and duration (weak evidence, only when unique)
    phone_tier = tiers.get("phones")
    if phone_tier:
        catalogue = defaultdict(list)
        for stem in grids:
            tier = grid_tier(stem, phone_tier)
            for start, stop, label in tier.intervals if tier else []:
                if label:
                    catalogue[(label, round((stop - start) * 1000))].append((stem, start, stop))
        for segment, samples in segment_audio.items():
            if segment_recording.get(segment):
                continue
            key = (by_file[segment].get("phoneme", ""), round(len(samples) / audio_rate * 1000))
            if len(catalogue.get(key, [])) == 1:
                stem, start, _ = catalogue[key][0]
                segment_recording[segment]["textgrid_interval"] = stem
                if "offset_seconds" not in detail[segment]:
                    detail[segment].update(offset_seconds=start, position_basis="textgrid_interval")

    # state.json direct associations of the segment or of its speaker value
    speaker_clips = {}
    for value in speakers:
        found = {clip for clip in associations.get(("speaker_value", value), {}) if not clip.startswith("recording:")}
        recs = {clip.split(":", 1)[1] for clip in associations.get(("speaker_value", value), {}) if clip.startswith("recording:")}
        if len(found) == 1:
            speaker_clips[value] = found.pop()
        elif len(found) > 1:
            notes["speaker_value_maps_to_several_clips_in_state_json"].append(value)
        if len(recs) == 1:
            for segment, row in by_file.items():
                if row.get("speaker") == value:
                    segment_recording[segment].setdefault("state_json_speaker_value", next(iter(recs)))
    for segment, row in by_file.items():
        direct = {clip for clip in associations.get(("segment", segment), {}) if not clip.startswith("recording:")}
        if len(direct) == 1:
            links[segment]["clips"]["state_json"] = direct.pop()
        recs = {clip.split(":", 1)[1] for clip in associations.get(("segment", segment), {}) if clip.startswith("recording:")}
        if len(recs) == 1:
            segment_recording[segment]["state_json"] = next(iter(recs))
        if row.get("speaker") in speaker_clips:
            links[segment]["clips"]["state_json_speaker_value"] = speaker_clips[row["speaker"]]

    # chain segment -> recording -> clip, TextGrid label and boundaries at the matched position
    label_mismatch = 0
    boundary = []
    for segment in sorted(files):
        evidence = segment_recording.get(segment, {})
        recordings_named = set(evidence.values())
        if len(recordings_named) > 1:
            links[segment]["notes"].append("evidence_names_different_recordings")
        for segment_kind, recording in evidence.items():
            for recording_kind, clip in recording_clip.get(recording, {}).items():
                links[segment]["clips"][f"{segment_kind}+{recording_kind}"] = clip
        recording = next(iter(recordings_named)) if len(recordings_named) == 1 else None
        if recording:
            detail[segment]["recording"] = recording
            if not recording_clip.get(recording):
                links[segment]["notes"].append("recording_without_clip")
        offset = detail[segment].get("offset_seconds")
        tier = grid_tier(recording, phone_tier) if recording else None
        if tier and offset is not None and segment in segment_audio:
            end = offset + len(segment_audio[segment]) / audio_rate
            overlaps = [(min(end, stop) - max(offset, start), start, stop, label) for start, stop, label in tier.intervals]
            overlap, start, stop, label = max(overlaps, default=(0.0, 0.0, 0.0, ""))
            if overlap > 0:
                detail[segment].update(textgrid_label=label, boundary_start_delta=offset - start, boundary_end_delta=end - stop)
                boundary.append((abs(offset - start), abs(end - stop)))
                if label != by_file[segment].get("phoneme", ""):
                    label_mismatch += 1
                    links[segment]["notes"].append("label_differs_from_textgrid")
        links[segment].update(detail.get(segment, {}))
        links[segment]["segment_evidence"] = dict(evidence)
    starts = np.asarray([item[0] for item in boundary]) if boundary else np.zeros(0)
    ends = np.asarray([item[1] for item in boundary]) if boundary else np.zeros(0)
    report["segments"] = {
        "total": len(files),
        "with_recording": sum(1 for segment in files if len(set(segment_recording.get(segment, {}).values())) == 1),
        "with_clip": sum(1 for segment in files if links[segment]["clips"]),
        "recording_by_evidence": dict(Counter(kind for evidence in segment_recording.values() for kind in evidence)),
        "clip_by_evidence": dict(Counter(kind for segment in files for kind in links[segment]["clips"])),
        "verified_by_audio": sum(1 for segment in files if detail[segment].get("recording_verified_by_audio")),
        "label_differs_from_textgrid": label_mismatch,
        "boundary_delta_seconds": None if not boundary else {
            "start_median": float(np.median(starts)), "start_q95": float(np.quantile(starts, 0.95)),
            "end_median": float(np.median(ends)), "end_q95": float(np.quantile(ends, 0.95))},
        "notes": dict(Counter(note for segment in files for note in links[segment]["notes"])),
    }
    report["global_notes"] = {key: value[:50] for key, value in notes.items()}
    return report, dict(links)


#: Seconds per unit for the units that need no source rate; "samples" is read at the rate of each source recording.
_UNIT_SCALES = {"s": 1.0, "ms": 1e-3}
_UNITS = ("s", "ms", "samples")


def _rate_of(stem: str, recording_files, cache, rates: dict, unknown: dict) -> int | None:
    """L10 (ST-19): the sample rate of one source recording, read from its own audio, or None with the reason kept
    in ``unknown`` (no rate is assumed)."""
    if stem in rates:
        return rates[stem]
    if stem in unknown:
        return None
    if stem not in recording_files:
        unknown[stem] = "recording_not_found"
        return None
    try:
        rates[stem] = int(cache.native_rate(stem))
    except (OSError, ValueError) as error:
        unknown[stem] = f"recording_unreadable: {error}"
        return None
    if rates[stem] < 1:
        unknown[stem] = f"invalid_rate: {rates.pop(stem)}"
        return None
    return rates[stem]


def _time_unit(requested, cols, rows_by_segment, recording_files, cache, dataset_root, min_correlation, tolerance,
               rate, rate_of) -> dict:
    """Unit of the start/end columns: declared, verified by audio on a sample, or from the names.

    L10 (ST-19): ``samples`` has no global scale; each row is read at the rate of its own source recording
    (``per_source_rate``). In the automatic mode a unit explains a sampled row when the audio is found at the declared
    start (within ``tolerance``) and the declared duration matches the segment (within ``tolerance``). A tie between
    units is ``ambiguous`` and a majority unit that leaves rows explained only by another unit is ``conflicting``:
    neither gives times, and neither is resolved by the order of the candidates."""
    from .speakers import _mono, _resample, best_alignment

    if "start" not in cols or "end" not in cols:
        return {"scale": None, "unit": None, "how": "no_time_columns"}
    if requested != "auto":
        return {"scale": _UNIT_SCALES.get(requested), "how": "declared", "unit": requested,
                "per_source_rate": requested == "samples"}
    explained: dict[str, set] = {unit: set() for unit in _UNITS}
    sample = [(segment, rows[0]) for segment, rows in sorted(rows_by_segment.items())
              if len(rows) == 1 and _stem(rows[0].get(cols.get("recording", ""), "")) in recording_files][:40]
    for segment, row in sample:
        try:
            audio = read_audio(dataset_root / "wav" / segment)
            start, end = float(row[cols["start"]]), float(row[cols["end"]])
        except (OSError, ValueError, KeyError):
            continue
        duration = audio.frames / audio.sample_rate
        samples = _mono(audio.samples)
        if audio.sample_rate != rate:
            samples = _resample(samples, audio.sample_rate, rate)
        stem = _stem(row[cols["recording"]])
        recording = cache.get(stem, rate)
        source_rate = rate_of(stem)
        for unit in _UNITS:
            scale = _UNIT_SCALES.get(unit) or (1.0 / source_rate if source_rate else None)
            if scale is None or abs((end - start) * scale - duration) > tolerance:
                continue
            position = start * scale
            low = max(0, int((position - tolerance) * rate))
            high = min(len(recording), int((position + tolerance) * rate) + len(samples))
            if high - low >= len(samples) and best_alignment(recording[low:high], samples)[0] >= min_correlation:
                explained[unit].add(segment)
    votes = {unit: len(found) for unit, found in explained.items() if found}
    if votes:
        best = max(votes.values())
        tied = sorted(unit for unit, count in votes.items() if count == best)
        common = {"votes": votes, "sampled_rows": len(sample)}
        if len(tied) > 1:
            return {"scale": None, "unit": None, "how": "ambiguous", "tied_units": tied, **common}
        unit = tied[0]
        others = sorted(set().union(*explained.values()) - explained[unit])
        if others:
            return {"scale": None, "unit": None, "how": "conflicting", "majority_unit": unit,
                    "rows_not_explained_by_majority": others[:20], **common}
        return {"scale": _UNIT_SCALES.get(unit), "how": "verified_by_audio", "unit": unit, "verified_rows": best,
                "per_source_rate": unit == "samples", **common}
    name = (cols["start"] + cols["end"]).casefold()
    if any(hint in name for hint in _SAMPLE_HINTS):
        return {"scale": None, "how": "column_name", "unit": "samples", "per_source_rate": True}
    unit = "ms" if any(hint in name for hint in _MS_HINTS) else "s"
    return {"scale": _UNIT_SCALES[unit], "how": "column_name" if unit == "ms" else "assumed_seconds_unverified", "unit": unit}
