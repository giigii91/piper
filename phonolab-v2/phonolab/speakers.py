"""Recover real speaker identities (Common Voice ``client_id``) for phonetic segments.

A phonetic corpus cut from Common Voice clips often keeps, as ``speaker``, the
identifier of the source clip. Several clips can come from the same person, so
those identifiers are *source recordings*, not persons. This module links every
segment to its source clip and, through the original Common Voice tables
(``validated.tsv``, ``invalidated.tsv``, ``other.tsv``, ``train.tsv`` ...), to
the contributor account (``client_id``) that recorded it.

Evidence, in the order it is collected for a segment (all of it, never the
first match only; disagreeing evidence is a conflict, not a choice):

* ``metadata:<column>`` - ``path``, ``source_wav``, ``recording``, ``clip``,
  ``source_clip`` or ``source_path`` of ``transcript.csv`` names a clip;
* ``speaker_column`` - the ``speaker`` value itself is the stem of a clip;
* ``file_name_prefix`` - the segment file stem starts with a clip stem followed
  by a separator (``common_voice_ro_123_0004.wav``);
* ``corpus:<kind>`` - optional (``corpus=``): the corpus builder's own metadata
  (``state.json``, ``segments_info.csv``, ``_work/corpus`` recordings, TextGrid
  files) links the segment to an original recording and that recording to a
  clip; see :mod:`phonolab.corpus_links`;
* ``audio_match`` - optional: the segment waveform is found inside exactly one
  candidate clip by normalized cross-correlation (cosine similarity of the
  segment and the best-aligned clip window, after resampling the clip to the
  segment rate), above ``min_correlation`` and ahead of every other candidate
  by ``margin``. Every candidate is scored for every segment: the clip already
  linked to another segment of the same ``speaker`` value is never accepted
  without the margin test, because a ``speaker`` value is not evidence of a
  clip (it can name a person, a session or a numbered group such as ``speaker1``).

Nothing is invented: a segment without evidence keeps its identifier and is
reported as unlinked. ``client_id`` names a Common Voice contributor account;
the tables cannot prove that one account is one person or that one person used
one account, and the report says so.

Declared partitions (ST-20, L06): the report reads the partition of every
record exactly as the loader does (:func:`phonolab.dataset.split_declarations`:
TXT and CSV, canonical values through ``normalize_split``, the loader's
TXT / CSV conflict rule, :data:`phonolab.dataset.SPLIT_DECLARATION_RULE`). A
record the loader would refuse (conflicting or invalid partition, unreadable
tables) gets no partition and is listed in ``split_declarations.problems`` with
the loader's message; ``speakers-persons.csv`` gives the totals per person and
partition.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import os
import re
import shutil
import statistics
import subprocess
import tempfile
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from math import gcd
from pathlib import Path, PurePosixPath
from typing import Iterable, Mapping, Sequence

import numpy as np
from scipy.signal import fftconvolve, resample_poly

from .dataset import (SPLIT_DECLARATION_RULE, SPLIT_STATES, SPLITS, DatasetError, _file_name, _nfc as _loader_nfc,
                      read_audio, split_declarations)
from . import STRATEGY_STAGE, __version__

CLIP_COLUMNS = ("path", "source_wav", "recording", "clip", "source_clip", "source_path")
AUDIO_SUFFIXES = (".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a")
DECODERS = ("auto", "wav", "soundfile", "ffmpeg")
#: Columns copied from the Common Voice tables into ``transcript.csv`` (prefixed, never overwriting).
_PROFILE_COLUMNS = {"gender": "speaker_gender", "age": "speaker_age", "accents": "speaker_accents",
                    "accent": "speaker_accents", "variant": "speaker_variant", "locale": "cv_locale"}
_LINK_COLUMNS = ("source_client_id", "source_wav", "cv_table", "speaker_gender", "speaker_age", "speaker_accents",
                 "speaker_variant", "cv_locale", "speaker_link_evidence", "speaker_link_correlation",
                 "speaker_link_offset_seconds", "speaker_link_runner_up", "speaker_link_notes", "speaker_unit")


class SpeakerLinkError(ValueError):
    pass


def _nfc(value: str) -> str:
    return unicodedata.normalize("NFC", value.strip())


def clip_stem(value: str) -> str:
    """Stem of a clip reference, independent of directory, extension and path separators."""
    name = PurePosixPath(_nfc(value).replace("\\", "/")).name
    stem = name
    while True:
        suffix = PurePosixPath(stem).suffix
        if suffix.casefold() not in AUDIO_SUFFIXES:
            return stem
        stem = stem[: -len(suffix)]


def _words(text: str) -> tuple[str, ...]:
    normalized = unicodedata.normalize("NFC", text).casefold()
    cleaned = "".join(" " if unicodedata.category(char)[0] in "PSZC" else char for char in normalized)
    return tuple(cleaned.split())


@dataclass(frozen=True)
class Clip:
    stem: str
    path: str
    client_id: str
    sentence: str
    profile: Mapping[str, str]
    tables: tuple[str, ...]


@dataclass
class CommonVoiceIndex:
    clips: dict[str, Clip] = field(default_factory=dict)
    tables: list[dict] = field(default_factory=list)
    conflicts: list[dict] = field(default_factory=list)

    def by_client(self) -> dict[str, list[str]]:
        grouped = defaultdict(list)
        for clip in self.clips.values():
            grouped[clip.client_id].append(clip.stem)
        return dict(grouped)


def read_common_voice(paths: Sequence[str | Path]) -> CommonVoiceIndex:
    """Index Common Voice TSV tables by clip stem. Contradictory client ids are conflicts, not choices."""
    if not paths:
        raise SpeakerLinkError("At least one Common Voice TSV table is required")
    index = CommonVoiceIndex()
    contradicted: set[str] = set()
    for path in map(Path, paths):
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)
            header = next(reader, None)
            if header is None:
                raise SpeakerLinkError(f"Empty Common Voice table {path}")
            header = [name.strip() for name in header]
            if "client_id" not in header or "path" not in header:
                raise SpeakerLinkError(f"{path} has no client_id and path columns (header {header})")
            rows = clients = 0
            seen_clients = set()
            for values in reader:
                if not values or not any(values):
                    continue
                if len(values) != len(header):
                    raise SpeakerLinkError(f"{path}: row {rows + 2} has {len(values)} fields, header has {len(header)}")
                row = dict(zip(header, (_nfc(value) for value in values)))
                rows += 1
                client, clip_path = row["client_id"], row["path"]
                if not client or not clip_path:
                    continue
                seen_clients.add(client)
                stem = clip_stem(clip_path)
                profile = {target: row[source] for source, target in _PROFILE_COLUMNS.items() if row.get(source)}
                previous = index.clips.get(stem)
                if previous is None:
                    index.clips[stem] = Clip(stem, clip_path, client, row.get("sentence", ""), profile, (path.name,))
                elif previous.client_id != client:
                    index.conflicts.append({"clip": stem, "client_ids": sorted({previous.client_id, client}),
                                            "tables": [*previous.tables, path.name]})
                    contradicted.add(stem)
                elif path.name not in previous.tables:
                    merged = {**profile, **previous.profile}
                    index.clips[stem] = Clip(stem, previous.path, client, previous.sentence or row.get("sentence", ""),
                                             merged, (*previous.tables, path.name))
            clients = len(seen_clients)
        index.tables.append({"table": str(path), "rows": rows, "client_ids": clients})
    for stem in contradicted:
        index.clips.pop(stem, None)
    return index


def _read_rows(path: Path, delimiter: str) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        header = list(reader.fieldnames or [])
        return header, [{key: (value or "") for key, value in row.items() if key is not None} for row in reader]


def _prefix_stem(file_stem: str, clips: Mapping[str, Clip]) -> str | None:
    candidate = file_stem
    while candidate:
        if candidate in clips:
            return candidate
        cut = max(candidate.rfind(separator) for separator in "_-.")
        if cut <= 0:
            return None
        candidate = candidate[:cut]
    return None


# ----------------------------------------------------------------------------------------- audio matching

def _mono(samples: np.ndarray) -> np.ndarray:
    samples = np.asarray(samples, dtype=np.float64)
    return samples if samples.ndim == 1 else samples.mean(axis=1)


def _resample(samples: np.ndarray, source: int, target: int) -> np.ndarray:
    if source == target:
        return samples
    divisor = gcd(source, target)
    return resample_poly(samples, target // divisor, source // divisor)


def available_decoders() -> dict[str, bool]:
    has_soundfile = importlib.util.find_spec("soundfile") is not None
    return {"wav": True, "soundfile": has_soundfile, "ffmpeg": shutil.which("ffmpeg") is not None}


def decode_clip(path: Path, decoder: str = "auto") -> tuple[np.ndarray, int]:
    """Mono Float64 samples at the clip's native rate."""
    if decoder not in DECODERS:
        raise SpeakerLinkError(f"Unknown decoder {decoder!r}")
    available = available_decoders()
    if path.suffix.casefold() == ".wav" and decoder in {"auto", "wav"}:
        audio = read_audio(path)
        return _mono(audio.samples), audio.sample_rate
    if decoder in {"auto", "soundfile"} and available["soundfile"]:
        import soundfile

        data, rate = soundfile.read(str(path), dtype="float64", always_2d=True)
        return _mono(data), int(rate)
    if decoder in {"auto", "ffmpeg"} and available["ffmpeg"]:
        # No -ar: the clip is decoded at its native rate and resampled by the same polyphase filter as WAV clips.
        probe = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-f", "f64le", "-ac", "1", "-"],
                               capture_output=True, check=False)
        message = probe.stderr.decode(errors="replace")
        match = re.search(r"Audio:.*?(\d+) Hz", message)
        if probe.returncode or not match:
            raise SpeakerLinkError(f"ffmpeg cannot decode {path}: {message.strip()[-300:]}")
        return np.frombuffer(probe.stdout, dtype="<f8").astype(np.float64), int(match.group(1))
    raise SpeakerLinkError(f"No decoder available for {path.suffix} (decoders: {available})")


def best_alignment(clip: np.ndarray, segment: np.ndarray) -> tuple[float, int]:
    """Largest cosine similarity between ``segment`` and an equally long window of ``clip``, and its offset."""
    length = len(segment)
    norm = float(np.linalg.norm(segment))
    if length < 16 or len(clip) < length or norm == 0.0:
        return -1.0, -1
    numerator = fftconvolve(clip, segment[::-1], mode="valid")
    energy = np.concatenate(([0.0], np.cumsum(clip * clip)))
    window = np.sqrt(np.maximum(energy[length:] - energy[:-length], 0.0))
    floor = 1e-12 * max(float(window.max(initial=0.0)), 1e-300)
    similarity = np.where(window > floor, numerator / (np.maximum(window, floor) * norm), -1.0)
    offset = int(np.argmax(similarity))
    return float(similarity[offset]), offset


class _ClipCache:
    """Decoded and resampled clips, least recently used evicted beyond a memory budget (bytes)."""

    def __init__(self, files: Mapping[str, Path], decoder: str, budget: int = 1 << 30):
        self.files, self.decoder, self.budget, self.used = files, decoder, budget, 0
        self.cache: dict[tuple[str, int], np.ndarray] = {}
        self.rates: dict[str, int] = {}

    def native_rate(self, stem: str) -> int:
        """L10 (ST-19): the sample rate of the file itself, as decoded (WAV header or the decoder's report)."""
        if stem not in self.rates:
            self.rates[stem] = int(decode_clip(self.files[stem], self.decoder)[1])
        return self.rates[stem]

    def get(self, stem: str, rate: int) -> np.ndarray:
        key = (stem, rate)
        if key in self.cache:
            self.cache[key] = self.cache.pop(key)  # most recently used last
            return self.cache[key]
        samples, native = decode_clip(self.files[stem], self.decoder)
        self.rates[stem] = int(native)
        value = _resample(samples, native, rate)
        while self.cache and self.used + value.nbytes > self.budget:
            self.used -= self.cache.pop(next(iter(self.cache))).nbytes
        self.cache[key] = value
        self.used += value.nbytes
        return value


def _clip_files(directory: Path | None, clips: Mapping[str, Clip]) -> dict[str, Path]:
    if directory is None:
        return {}
    found: dict[str, Path] = {}
    for path in sorted(directory.rglob("*")):
        if path.is_file() and path.suffix.casefold() in AUDIO_SUFFIXES:
            stem = clip_stem(path.name)
            if stem in clips:
                # Prefer an uncompressed WAV conversion of the same clip when both exist.
                if stem not in found or (path.suffix.casefold() == ".wav" and found[stem].suffix.casefold() != ".wav"):
                    found[stem] = path
    return found


# ----------------------------------------------------------------------------------------- linking

@dataclass
class _Link:
    file: str
    speaker: str
    stems: dict[str, str] = field(default_factory=dict)  # evidence -> stem
    status: str = "unlinked"
    reason: str = "no_evidence"
    stem: str = ""
    correlation: float | None = None
    offset_seconds: float | None = None
    existing_client: str = ""
    runner_up: float | None = None
    notes: list[str] = field(default_factory=list)


def link_speakers(dataset: str | Path, tables: Sequence[str | Path], *, clips: str | Path | None = None,
                  decoder: str = "auto", min_correlation: float = 0.99, margin: float = 0.05,
                  max_candidates: int = 200, unlinked_unit: str = "unverified", report: str | Path,
                  apply: bool = False, resplit: bool = False, verify_audio: str = "unlinked",
                  min_match_seconds: float = 0.025, corpus: str | Path | None = None,
                  corpus_options: Mapping | None = None) -> dict:
    """Link the segments of one dataset root to Common Voice contributor accounts and write the report.

    ``verify_audio="all"`` also checks textually linked segments against the clip audio: a unique match
    elsewhere is a conflict, an unconfirmed link is kept and flagged. Segments shorter than
    ``min_match_seconds`` are never linked by audio alone (a short waveform can resemble many windows).
    """
    if not 0.0 < min_correlation <= 1.0 or not 0.0 <= margin < 1.0 or max_candidates < 1:
        raise SpeakerLinkError("min_correlation must be in (0, 1], margin in [0, 1) and max_candidates positive")
    if verify_audio not in {"unlinked", "all"} or min_match_seconds < 0:
        raise SpeakerLinkError("verify_audio must be unlinked or all, min_match_seconds >= 0")
    if unlinked_unit not in {"unverified", "source_recording"}:
        raise SpeakerLinkError("unlinked_unit must be unverified or source_recording")
    if resplit and not apply:
        raise SpeakerLinkError("--resplit rewrites the splits and therefore requires --apply")
    root = Path(dataset)
    transcript = root / "transcript.txt"
    details_path = root / "transcript.csv"
    txt_header, txt_rows = _read_rows(transcript, "|")
    if not {"file", "speaker", "phoneme"} <= set(txt_header):
        raise SpeakerLinkError(f"{transcript} needs file, speaker and phoneme columns")
    csv_header, csv_rows = _read_rows(details_path, ",") if details_path.exists() else (["file"], [])
    details = {row["file"]: row for row in csv_rows if row.get("file")}
    index = read_common_voice(tables)
    files = _clip_files(Path(clips) if clips else None, index.clips)
    cache = _ClipCache(files, decoder)
    sentences = {stem: set(_words(clip.sentence)) for stem, clip in index.clips.items()} if files else {}

    links: list[_Link] = []
    for row in txt_rows:
        name = row["file"]
        metadata = {**details.get(name, {}), **{key: value for key, value in row.items() if value}}
        link = _Link(name, row["speaker"], existing_client=metadata.get("source_client_id") or metadata.get("client_id", ""))
        for column in CLIP_COLUMNS:
            if metadata.get(column) and clip_stem(metadata[column]) in index.clips:
                link.stems[f"metadata:{column}"] = clip_stem(metadata[column])
        if row["speaker"] and clip_stem(row["speaker"]) in index.clips:
            link.stems["speaker_column"] = clip_stem(row["speaker"])
        prefix = _prefix_stem(clip_stem(name), index.clips)
        if prefix:
            link.stems["file_name_prefix"] = prefix
        links.append(link)

    corpus_report, recovered = None, {}
    if corpus is not None:
        from .corpus_links import recover_corpus_links

        corpus_report, recovered = recover_corpus_links(
            corpus, root, txt_rows, index, clips_dir=Path(clips) if clips else None, decoder=decoder,
            min_correlation=min_correlation, margin=margin, max_candidates=max_candidates, **dict(corpus_options or {}))
        for link in links:
            for kind, stem in recovered.get(link.file, {}).get("clips", {}).items():
                link.stems[f"corpus:{kind}"] = stem
            link.notes.extend(recovered.get(link.file, {}).get("notes", []))

    for link in links:
        distinct = set(link.stems.values())
        if len(distinct) > 1:
            link.status, link.reason = "conflict", "evidence_names_different_clips"
        elif distinct:
            link.status, link.reason, link.stem = "linked", "", distinct.pop()

    # Optional audio matching: segments without textual evidence (and, on request, the linked ones).
    textual_group = defaultdict(set)
    for link in links:
        if link.status == "linked":
            textual_group[link.speaker].add(link.stem)
    if files:
        for link in links:
            if link.status == "unlinked" or (verify_audio == "all" and link.status == "linked"):
                _match(root, link, index, files, cache, sentences, details,
                       min_correlation=min_correlation, margin=margin, max_candidates=max_candidates,
                       min_match_seconds=min_match_seconds)
        for link in links:
            group = textual_group.get(link.speaker, set())
            if "audio_match" in link.stems and group and link.stems["audio_match"] not in group:
                link.notes.append("audio_match_outside_clips_of_same_speaker_value")
    elif clips:
        for link in links:
            if link.status == "unlinked":
                link.reason = "no_clip_audio_found"

    for link in links:
        if link.status == "linked":
            client = index.clips[link.stem].client_id
            if link.existing_client and link.existing_client != client:
                link.status, link.reason = "conflict", "existing_client_id_differs"

    # ST-20: the partition of every record by the loader's own reading and rule (TXT and CSV, canonical values,
    # conflicts); a table the loader refuses is reported, never replaced by the raw TXT column
    try:
        declarations, unreadable = split_declarations(root), ""
    except DatasetError as error:
        declarations, unreadable = {}, str(error)
    result = _report(root, txt_rows, links, index, files, decoder, min_correlation, margin, unlinked_unit,
                     apply=apply, resplit=resplit, declarations=declarations, unreadable=unreadable)
    result["audio_match"].update(verify_audio=verify_audio, min_match_seconds=min_match_seconds)
    result["corpus_metadata"] = corpus_report
    proposed = _proposed_details(csv_header, csv_rows, txt_rows, links, index, unlinked_unit, resplit)
    out = Path(report)
    out.mkdir(parents=True, exist_ok=True)
    _write_csv(out / "transcript.proposed.csv", *proposed)
    if corpus is not None:
        fields = ["file", "recording", "segment_evidence", "clip_evidence", "recording_correlation", "offset_seconds",
                  "position_basis", "declared_start_seconds", "declared_end_seconds", "time_basis", "time_unknown_reason",
                  "recording_verified_by_audio", "textgrid_label", "boundary_start_delta", "boundary_end_delta", "notes"]
        rows = [{"file": name, "recording": item.get("recording", ""),
                 "segment_evidence": ";".join(f"{key}={value}" for key, value in item.get("segment_evidence", {}).items()),
                 "clip_evidence": ";".join(f"{key}={value}" for key, value in item.get("clips", {}).items()),
                 **{key: (f"{item[key]:.6f}" if isinstance(item.get(key), float) else item.get(key, ""))
                    for key in fields[4:-1]}, "notes": ";".join(item.get("notes", []))}
                for name, item in sorted(recovered.items())]
        _write_csv(out / "corpus-links.csv", fields, rows)
    if apply:
        result["applied"] = _apply(root, proposed, txt_header, txt_rows, resplit)
    _write_csv(out / "speakers-persons.csv", list(PERSON_FIELDS),
               [{**{key: item[key] for key in PERSON_FIELDS if key in item},
                 **{f"segments_{state}": item["segments_by_split"][state] for state in PERSON_SPLIT_COLUMNS},
                 "splits": ";".join(item["splits"]), "several_splits": str(item["several_splits"]).lower()}
                for item in result["persons_detail"]])
    (out / "speakers-report.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "speakers-report.md").write_text(_markdown(result), encoding="utf-8")
    return result


def _match(root, link, index, files, cache, sentences, details, *, min_correlation, margin, max_candidates,
           min_match_seconds):
    """Score the segment against every candidate clip; link only a unique match (threshold and margin)."""
    textual = link.status == "linked"
    try:
        audio = read_audio(root / "wav" / link.file)
    except (OSError, ValueError) as error:
        if not textual:
            link.reason = f"segment_unreadable: {error}"
        return
    segment, rate = _mono(audio.samples), audio.sample_rate
    if len(segment) < max(16, round(min_match_seconds * rate)):
        if textual:
            link.notes.append("textual_link_not_checked_by_audio_segment_too_short")
        else:
            link.reason = "segment_too_short_for_audio_match"
        return
    text = details.get(link.file, {})
    words = set(_words(text.get("word") or text.get("sentence") or text.get("text") or ""))
    candidates = [stem for stem in files if not words or words <= sentences.get(stem, set())]
    if textual and link.stem in files and link.stem not in candidates:
        candidates.append(link.stem)
    if len(candidates) > max_candidates:
        if textual:
            link.notes.append("textual_link_not_checked_by_audio_too_many_candidates")
        else:
            link.reason = f"too_many_candidates ({len(candidates)} > {max_candidates})"
        return
    scores = []
    for stem in candidates:
        try:
            score, offset = best_alignment(cache.get(stem, rate), segment)
        except SpeakerLinkError as error:
            if not textual:
                link.reason = f"decoder_unavailable: {error}"
            return
        scores.append((score, offset, stem))
    scores.sort(key=lambda item: (-item[0], item[2]))
    best = scores[0] if scores else None
    runner = scores[1][0] if len(scores) > 1 else None
    unique = best is not None and best[0] >= min_correlation and (runner is None or runner <= best[0] - margin)
    if textual:
        if unique and best[2] != link.stem:
            link.status, link.reason = "conflict", "audio_contradicts_textual_evidence"
            link.stems["audio_match"] = best[2]
            link.correlation, link.runner_up = best[0], runner
        elif unique:
            link.stems["audio_match"] = best[2]
            link.correlation, link.offset_seconds, link.runner_up = best[0], best[1] / rate, runner
        else:
            link.notes.append("textual_link_not_confirmed_by_audio")
        return
    if best is None or best[0] < min_correlation:
        link.reason = "below_correlation_threshold" if scores else "no_candidates"
        link.correlation = best[0] if best else None
        return
    if not unique:
        close = [stem for score, _, stem in scores if score > best[0] - margin]
        same_client = len({index.clips[stem].client_id for stem in close}) == 1
        link.status, link.reason = "conflict", "ambiguous_audio_match" + ("_same_client" if same_client else "")
        link.correlation, link.runner_up = best[0], runner
        return
    score, offset, stem = best
    link.status, link.reason, link.stem = "linked", "", stem
    link.stems["audio_match"] = stem
    link.correlation, link.offset_seconds, link.runner_up = score, offset / rate, runner


def _stats(values: Iterable[int]) -> dict | None:
    values = sorted(values)
    if not values:
        return None
    return {"min": values[0], "median": statistics.median(values), "max": values[-1], "count": len(values)}


#: ST-20: per-person partition columns of ``speakers-persons.csv`` (canonical partitions, then the records whose
#: partition is not determined: undeclared, conflicting TXT / CSV, invalid value, tables the loader refuses)
PERSON_SPLIT_COLUMNS = (*SPLITS, "undeclared", "conflict", "invalid", "unreadable")
PERSON_FIELDS = ("client_id", "segments", "clips", "speaker_column_ids",
                 *(f"segments_{state}" for state in PERSON_SPLIT_COLUMNS), "splits", "several_splits")
_STATE_COLUMN = {"UNDECLARED": "undeclared", "CONFLICT": "conflict", "INVALID": "invalid"}


def _declared(name: str, declarations: dict, unreadable: str) -> dict:
    """The loader's declaration of the TXT record ``name`` (:func:`phonolab.dataset.split_declarations`)."""
    if unreadable:
        return {"split": "", "state": "UNREADABLE", "source": "", "txt": "", "csv": "", "error": unreadable}
    try:
        key = _file_name(_loader_nfc(name))
    except DatasetError as error:
        return {"split": "", "state": "UNREADABLE", "source": "", "txt": "", "csv": "", "error": str(error)}
    return declarations.get(key) or {"split": "", "state": "UNREADABLE", "source": "", "txt": "", "csv": "",
                                     "error": f"{name!r} not found by the loader's reading"}


def _split_report(links, declarations: dict, unreadable: str) -> dict:
    """ST-20: the declared partitions of every segment (linked or not) by the loader's rule, with every record
    the loader would refuse listed explicitly (TXT and CSV values, the loader's message)."""
    by_link = [(link, _declared(link.file, declarations, unreadable)) for link in links]
    problems = [{"file": link.file, "state": d["state"], "txt": d["txt"], "csv": d["csv"], "error": d["error"]}
                for link, d in by_link if d["state"] in ("CONFLICT", "INVALID", "UNREADABLE")]
    states = Counter(d["state"] for _, d in by_link)
    return {"rule": SPLIT_DECLARATION_RULE, "status": "UNREADABLE" if unreadable else "READ",
            "by_state": {state: int(states.get(state, 0)) for state in (*SPLIT_STATES, "UNREADABLE")},
            "by_source": dict(sorted(Counter(d["source"] for _, d in by_link if d["state"] == "DECLARED").items())),
            "by_split": {split: sum(1 for _, d in by_link if d["split"] == split) for split in SPLITS},
            "problems": problems[:500], "problems_total": len(problems),
            "loader_refuses": bool(problems),
            "loader_message": unreadable or (problems[0]["error"] if problems else "")}


def _report(root, txt_rows, links, index, files, decoder, min_correlation, margin, unlinked_unit, *, apply, resplit,
            declarations=None, unreadable=""):
    rows = {row["file"]: row for row in txt_rows}
    declarations = declarations or {}
    linked = [link for link in links if link.status == "linked"]
    evidence = Counter(kind.split(":")[0] if kind.startswith("metadata") else kind
                       for link in linked for kind in link.stems)
    persons = defaultdict(lambda: {"segments": 0, "clips": set(), "speaker_ids": set(), "labels": set(), "splits": set(),
                                   "by_split": Counter()})
    for link in linked:
        clip = index.clips[link.stem]
        person = persons[clip.client_id]
        person["segments"] += 1
        person["clips"].add(link.stem)
        person["speaker_ids"].add(link.speaker)
        person["labels"].add(rows[link.file].get("phoneme", ""))
        # ST-20: the canonical partition by the loader's rule (TXT and CSV), never the raw TXT column
        declared = _declared(link.file, declarations, unreadable)
        if declared["state"] == "DECLARED":
            person["splits"].add(declared["split"])
            person["by_split"][declared["split"]] += 1
        else:
            person["by_split"][_STATE_COLUMN.get(declared["state"], "unreadable")] += 1
    speaker_ids = defaultdict(set)
    for link in linked:
        speaker_ids[link.speaker].add(index.clips[link.stem].client_id)
    leakage = {client: sorted(info["splits"]) for client, info in persons.items() if len(info["splits"]) > 1}
    undetermined = sorted(client for client, info in persons.items()
                          if any(info["by_split"][key] for key in ("conflict", "invalid", "unreadable")))
    persons_detail = [{"client_id": client, "segments": info["segments"], "clips": len(info["clips"]),
                       "speaker_column_ids": len(info["speaker_ids"]),
                       "segments_by_split": {key: int(info["by_split"][key]) for key in PERSON_SPLIT_COLUMNS},
                       "splits": sorted(info["splits"], key=SPLITS.index), "several_splits": client in leakage}
                      for client, info in sorted(persons.items())]
    demographics = {}
    for key in ("speaker_gender", "speaker_age"):
        values = Counter()
        for info in persons.values():
            profiles = {index.clips[stem].profile.get(key, "") for stem in info["clips"]}
            values[profiles.pop() or "necunoscut" if len(profiles) == 1 else "inconsistent"] += 1
        demographics[key] = values
    unlinked_reasons = Counter(link.reason.split(":")[0].split(" (")[0] for link in links if link.status == "unlinked")
    conflicts = [{"file": link.file, "reason": link.reason, "evidence": link.stems, "correlation": link.correlation,
                  "runner_up_correlation": link.runner_up} for link in links if link.status == "conflict"]
    notes = Counter(note for link in links for note in link.notes)
    return {
        "phonolab": {"version": __version__, "stage": STRATEGY_STAGE},
        "dataset": str(root),
        "common_voice_tables": index.tables,
        "common_voice_clips_indexed": len(index.clips),
        "common_voice_table_conflicts": index.conflicts[:200],
        "clip_audio_found": len(files),
        "decoder": decoder, "decoders_available": available_decoders(),
        "audio_match": {"min_correlation": min_correlation, "margin": margin},
        "segments": {"total": len(links), "linked": len(linked),
                     "conflict": len(conflicts), "unlinked": sum(link.status == "unlinked" for link in links)},
        "linked_by_evidence": dict(evidence),
        "unlinked_reasons": dict(unlinked_reasons),
        "notes": dict(notes),
        "notes_examples": {note: [link.file for link in links if note in link.notes][:20] for note in notes},
        "conflicts": conflicts[:500],
        "speaker_column_ids": len({link.speaker for link in links}),
        "speaker_column_ids_linked": len(speaker_ids),
        "speaker_column_ids_with_several_clients": sorted(key for key, values in speaker_ids.items() if len(values) > 1),
        "persons": {"client_ids": len(persons),
                    "segments_per_person": _stats(info["segments"] for info in persons.values()),
                    "clips_per_person": _stats(len(info["clips"]) for info in persons.values()),
                    "speaker_column_ids_per_person": _stats(len(info["speaker_ids"]) for info in persons.values()),
                    "labels_per_person": _stats(len(info["labels"]) for info in persons.values())},
        "declared_split_leakage": {"persons_in_several_splits": len(leakage), "examples": dict(list(leakage.items())[:50]),
                                   "persons_with_undetermined_split": len(undetermined),
                                   "undetermined_examples": undetermined[:50],
                                   "rule": "canonical partitions of split_declarations (loader rule, TXT and CSV)"},
        "split_declarations": _split_report(links, declarations, unreadable),
        "persons_detail": persons_detail,
        "demographics_per_person": {key: dict(value) for key, value in demographics.items()},
        "unit_after_linking": {"client_id": len(linked),
                               unlinked_unit: sum(link.status != "linked" for link in links)},
        "apply": apply, "resplit": resplit,
        "limitations": [
            "client_id identifică un cont de contribuitor Common Voice, nu o persoană verificată biometric; "
            "o persoană poate avea mai multe conturi, iar un cont poate fi folosit de mai multe persoane.",
            "Segmentele nelegate nu primesc identitate inventată; analiza lor rămâne per înregistrare-sursă sau neverificată.",
        ],
    }


def _proposed_details(csv_header, csv_rows, txt_rows, links, index, unlinked_unit, resplit):
    by_file = {row["file"]: dict(row) for row in csv_rows if row.get("file")}
    order = [row["file"] for row in csv_rows if row.get("file")]
    for row in txt_rows:
        if row["file"] not in by_file:
            by_file[row["file"]] = {"file": row["file"]}
            order.append(row["file"])
    for link in links:
        row = by_file[link.file]
        if link.status == "linked":
            clip = index.clips[link.stem]
            additions = {"source_client_id": clip.client_id, "source_wav": clip.path,
                         "cv_table": ";".join(clip.tables), **clip.profile,
                         "speaker_link_evidence": ";".join(sorted(link.stems)),
                         "speaker_link_correlation": "" if link.correlation is None else f"{link.correlation:.6f}",
                         "speaker_link_offset_seconds": "" if link.offset_seconds is None else f"{link.offset_seconds:.6f}",
                         "speaker_link_runner_up": "" if link.runner_up is None else f"{link.runner_up:.6f}",
                         "speaker_link_notes": ";".join(link.notes)}
            for key, value in additions.items():
                if value and not row.get(key):
                    row[key] = value
            if row.get("speaker_unit") in {"source_recording", "unverified"}:
                row.pop("speaker_unit")
        elif not row.get("speaker_unit") and unlinked_unit != "unverified":
            row["speaker_unit"] = unlinked_unit
        if resplit and "split" in row:
            row["split"] = ""
    header = list(dict.fromkeys([*csv_header, *_LINK_COLUMNS]))
    used = [key for key in header if key == "file" or any(by_file[name].get(key) for name in order) or key in csv_header]
    return used, [by_file[name] for name in order]


def _write_csv(path: Path, header: list[str], rows: list[dict]) -> None:
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent, delete=False,
                                     prefix=f".{path.name}.") as handle:
        writer = csv.DictWriter(handle, fieldnames=header, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(handle.name, path)


def _backup(path: Path, tag: str) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    target = path.with_name(f"{path.name}.before-{tag}-{digest}")
    if not target.exists():
        shutil.copy2(path, target)
    return str(target)


def _apply(root, proposed, txt_header, txt_rows, resplit):
    details = root / "transcript.csv"
    applied = {"transcript_csv_backup": _backup(details, "speakers")}
    _write_csv(details, *proposed)
    applied["transcript_csv"] = str(details)
    if resplit and "split" in txt_header:
        transcript = root / "transcript.txt"
        applied["transcript_txt_backup"] = _backup(transcript, "resplit")
        rows = [{**row, "split": ""} for row in txt_rows]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=root, delete=False,
                                         prefix=".transcript.txt.") as handle:
            writer = csv.DictWriter(handle, fieldnames=txt_header, delimiter="|", lineterminator="\n",
                                    extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(handle.name, transcript)
        applied["transcript_txt"] = str(transcript)
    return applied


def _markdown(result: dict) -> str:
    segments = result["segments"]
    persons = result["persons"]
    lines = [
        "# Identitatea vorbitorilor (Common Voice)", "",
        f"- Tabele Common Voice: {len(result['common_voice_tables'])}, clipuri indexate: {result['common_voice_clips_indexed']}, "
        f"conflicte în tabele: {len(result['common_voice_table_conflicts'])}.",
        f"- Segmente: {segments['total']}; legate: {segments['linked']}; conflicte: {segments['conflict']}; "
        f"nelegate: {segments['unlinked']}.",
        f"- Dovezi pentru segmentele legate: {result['linked_by_evidence']}.",
        f"- Motivele segmentelor nelegate: {result['unlinked_reasons']}.",
        f"- Observații (legături neconfirmate audio, potriviri în afara grupului `speaker`): {result['notes']}.",
        f"- Identificatori din coloana `speaker`: {result['speaker_column_ids']} "
        f"(legați: {result['speaker_column_ids_linked']}).",
        f"- **Persoane (conturi `client_id`): {persons['client_ids']}.** Segmente pe persoană: {persons['segments_per_person']}; "
        f"clipuri pe persoană: {persons['clips_per_person']}; identificatori `speaker` pe persoană: "
        f"{persons['speaker_column_ids_per_person']}; foneme pe persoană: {persons['labels_per_person']}.",
        f"- Persoane prezente în mai multe partiții declarate (scurgere): "
        f"{result['declared_split_leakage']['persons_in_several_splits']}; persoane cu partiție nedeterminată "
        f"(conflict TXT/CSV, valoare invalidă, tabel refuzat): "
        f"{result['declared_split_leakage']['persons_with_undetermined_split']}.",
        f"- Partiții declarate (regula încărcătorului, TXT și CSV): {result['split_declarations']['by_split']}; "
        f"stări: {result['split_declarations']['by_state']}; surse: {result['split_declarations']['by_source']}.",
        *([f"- **Încărcătorul refuză acest dataset:** {result['split_declarations']['loader_message']} "
           f"({result['split_declarations']['problems_total']} înregistrări: "
           + "; ".join(f"{p['file']} {p['state']} TXT={p['txt']!r} CSV={p['csv']!r}"
                       for p in result['split_declarations']['problems'][:20]) + ")."]
          if result["split_declarations"]["loader_refuses"] else []),
        f"- Sex / vârstă (pe persoană, din metadatele Common Voice): {result['demographics_per_person']}.",
        f"- Aplicat: {result['apply']}; repartizare nouă: {result['resplit']}.",
        *(_corpus_markdown(result["corpus_metadata"]) if result.get("corpus_metadata") else []),
        "", "## Limitări", "", *[f"- {item}" for item in result["limitations"]], "",
    ]
    return "\n".join(lines)


def _corpus_markdown(meta: dict) -> list[str]:
    segments, recordings = meta.get("segments", {}), meta.get("recordings", {})
    return ["", "## Metadatele corpusului construit", "",
            f"- state.json: {meta.get('state_json')}; segments_info.csv: {meta.get('segments_info')}; "
            f"înregistrări originale: {meta.get('recordings_found')}; TextGrid: {meta.get('textgrids_found')}.",
            f"- Coloane recunoscute în segments_info (după valori): {meta.get('segments_info_schema', {}).get('columns')}; "
            f"unitatea de timp: {meta.get('segments_info_schema', {}).get('time_unit')}.",
            f"- Straturi TextGrid: foneme `{meta.get('textgrid', {}).get('phones')}`, cuvinte `{meta.get('textgrid', {}).get('words')}`.",
            f"- Înregistrări cu clip: {recordings.get('with_clip')} din {recordings.get('total')}; dovezi: "
            f"{recordings.get('by_evidence')}; conflicte: {len(recordings.get('conflicts', []))}.",
            f"- Segmente cu înregistrare: {segments.get('with_recording')} din {segments.get('total')} "
            f"(verificate audio: {segments.get('verified_by_audio')}); dovezi: {segments.get('recording_by_evidence')}.",
            f"- Etichete diferite de TextGrid (suspecte, păstrate): {segments.get('label_differs_from_textgrid')}; "
            f"diferențe de margini: {segments.get('boundary_delta_seconds')}.",
            f"- Observații: {segments.get('notes')}; {meta.get('global_notes')}."]
