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
* ``audio_match`` - optional: the segment waveform is found inside exactly one
  candidate clip by normalized cross-correlation (cosine similarity of the
  segment and the best-aligned clip window, after resampling the clip to the
  segment rate), above ``min_correlation`` and ahead of every other candidate
  by ``margin``.

Nothing is invented: a segment without evidence keeps its identifier and is
reported as unlinked. ``client_id`` names a Common Voice contributor account;
the tables cannot prove that one account is one person or that one person used
one account, and the report says so.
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

from .dataset import read_audio
from . import STRATEGY_STAGE, __version__

CLIP_COLUMNS = ("path", "source_wav", "recording", "clip", "source_clip", "source_path")
AUDIO_SUFFIXES = (".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a")
DECODERS = ("auto", "wav", "soundfile", "ffmpeg")
#: Columns copied from the Common Voice tables into ``transcript.csv`` (prefixed, never overwriting).
_PROFILE_COLUMNS = {"gender": "speaker_gender", "age": "speaker_age", "accents": "speaker_accents",
                    "accent": "speaker_accents", "variant": "speaker_variant", "locale": "cv_locale"}
_LINK_COLUMNS = ("source_client_id", "source_wav", "cv_table", "speaker_gender", "speaker_age", "speaker_accents",
                 "speaker_variant", "cv_locale", "speaker_link_evidence", "speaker_link_correlation",
                 "speaker_link_offset_seconds", "speaker_unit")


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

    def get(self, stem: str, rate: int) -> np.ndarray:
        key = (stem, rate)
        if key in self.cache:
            self.cache[key] = self.cache.pop(key)  # most recently used last
            return self.cache[key]
        samples, native = decode_clip(self.files[stem], self.decoder)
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


def link_speakers(dataset: str | Path, tables: Sequence[str | Path], *, clips: str | Path | None = None,
                  decoder: str = "auto", min_correlation: float = 0.99, margin: float = 0.05,
                  max_candidates: int = 200, unlinked_unit: str = "unverified", report: str | Path,
                  apply: bool = False, resplit: bool = False) -> dict:
    """Link the segments of one dataset root to Common Voice contributor accounts and write the report."""
    if not 0.0 < min_correlation <= 1.0 or not 0.0 <= margin < 1.0 or max_candidates < 1:
        raise SpeakerLinkError("min_correlation must be in (0, 1], margin in [0, 1) and max_candidates positive")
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
        distinct = set(link.stems.values())
        if len(distinct) > 1:
            link.status, link.reason = "conflict", "evidence_names_different_clips"
        elif distinct:
            link.status, link.reason, link.stem = "linked", "", distinct.pop()
        links.append(link)

    # Optional audio matching for segments without textual evidence.
    group_clip: dict[str, str] = {link.speaker: link.stem for link in links if link.status == "linked"}
    if files:
        for link in links:
            if link.status != "unlinked":
                continue
            _match(root, link, index, files, cache, sentences, details, group_clip,
                   min_correlation=min_correlation, margin=margin, max_candidates=max_candidates)
    elif clips:
        for link in links:
            if link.status == "unlinked":
                link.reason = "no_clip_audio_found"

    for link in links:
        if link.status == "linked":
            client = index.clips[link.stem].client_id
            if link.existing_client and link.existing_client != client:
                link.status, link.reason = "conflict", "existing_client_id_differs"

    result = _report(root, txt_rows, links, index, files, decoder, min_correlation, margin, unlinked_unit,
                     apply=apply, resplit=resplit)
    proposed = _proposed_details(csv_header, csv_rows, txt_rows, links, index, unlinked_unit, resplit)
    out = Path(report)
    out.mkdir(parents=True, exist_ok=True)
    _write_csv(out / "transcript.proposed.csv", *proposed)
    if apply:
        result["applied"] = _apply(root, proposed, txt_header, txt_rows, resplit)
    (out / "speakers-report.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "speakers-report.md").write_text(_markdown(result), encoding="utf-8")
    return result


def _match(root, link, index, files, cache, sentences, details, group_clip, *, min_correlation, margin, max_candidates):
    try:
        audio = read_audio(root / "wav" / link.file)
    except (OSError, ValueError) as error:
        link.reason = f"segment_unreadable: {error}"
        return
    segment, rate = _mono(audio.samples), audio.sample_rate
    group = group_clip.get(link.speaker)
    if group and group in files:
        try:
            score, offset = best_alignment(cache.get(group, rate), segment)
        except SpeakerLinkError as error:
            link.reason = f"decoder_unavailable: {error}"
            return
        if score >= min_correlation:
            link.status, link.reason, link.stem = "linked", "", group
            link.stems["audio_match_source_group"] = group
            link.correlation, link.offset_seconds = score, offset / rate
            return
    text = details.get(link.file, {})
    words = set(_words(text.get("word") or text.get("sentence") or text.get("text") or ""))
    candidates = [stem for stem in files if not words or words <= sentences.get(stem, set())]
    if len(candidates) > max_candidates:
        link.reason = f"too_many_candidates ({len(candidates)} > {max_candidates})"
        return
    scores = []
    for stem in candidates:
        try:
            score, offset = best_alignment(cache.get(stem, rate), segment)
        except SpeakerLinkError as error:
            link.reason = f"decoder_unavailable: {error}"
            return
        scores.append((score, offset, stem))
    scores.sort(reverse=True)
    if not scores or scores[0][0] < min_correlation:
        link.reason = "below_correlation_threshold" if scores else "no_candidates"
        link.correlation = scores[0][0] if scores else None
        return
    if len(scores) > 1 and scores[1][0] > scores[0][0] - margin:
        same_client = index.clips[scores[0][2]].client_id == index.clips[scores[1][2]].client_id
        link.status, link.reason = "conflict", "ambiguous_audio_match" + ("_same_client" if same_client else "")
        link.correlation = scores[0][0]
        return
    score, offset, stem = scores[0]
    link.status, link.reason, link.stem = "linked", "", stem
    link.stems["audio_match"] = stem
    link.correlation, link.offset_seconds = score, offset / rate
    group_clip.setdefault(link.speaker, stem)


def _stats(values: Iterable[int]) -> dict | None:
    values = sorted(values)
    if not values:
        return None
    return {"min": values[0], "median": statistics.median(values), "max": values[-1], "count": len(values)}


def _report(root, txt_rows, links, index, files, decoder, min_correlation, margin, unlinked_unit, *, apply, resplit):
    rows = {row["file"]: row for row in txt_rows}
    linked = [link for link in links if link.status == "linked"]
    evidence = Counter(kind.split(":")[0] if kind.startswith("metadata") else kind
                       for link in linked for kind in link.stems)
    persons = defaultdict(lambda: {"segments": 0, "clips": set(), "speaker_ids": set(), "labels": set(), "splits": set()})
    for link in linked:
        clip = index.clips[link.stem]
        person = persons[clip.client_id]
        person["segments"] += 1
        person["clips"].add(link.stem)
        person["speaker_ids"].add(link.speaker)
        person["labels"].add(rows[link.file].get("phoneme", ""))
        if rows[link.file].get("split"):
            person["splits"].add(rows[link.file]["split"].casefold())
    speaker_ids = defaultdict(set)
    for link in linked:
        speaker_ids[link.speaker].add(index.clips[link.stem].client_id)
    leakage = {client: sorted(info["splits"]) for client, info in persons.items() if len(info["splits"]) > 1}
    demographics = {}
    for key in ("speaker_gender", "speaker_age"):
        values = Counter()
        for info in persons.values():
            profiles = {index.clips[stem].profile.get(key, "") for stem in info["clips"]}
            values[profiles.pop() or "necunoscut" if len(profiles) == 1 else "inconsistent"] += 1
        demographics[key] = values
    unlinked_reasons = Counter(link.reason.split(":")[0].split(" (")[0] for link in links if link.status == "unlinked")
    conflicts = [{"file": link.file, "reason": link.reason, "evidence": link.stems, "correlation": link.correlation}
                 for link in links if link.status == "conflict"]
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
        "conflicts": conflicts[:500],
        "speaker_column_ids": len({link.speaker for link in links}),
        "speaker_column_ids_linked": len(speaker_ids),
        "speaker_column_ids_with_several_clients": sorted(key for key, values in speaker_ids.items() if len(values) > 1),
        "persons": {"client_ids": len(persons),
                    "segments_per_person": _stats(info["segments"] for info in persons.values()),
                    "clips_per_person": _stats(len(info["clips"]) for info in persons.values()),
                    "speaker_column_ids_per_person": _stats(len(info["speaker_ids"]) for info in persons.values()),
                    "labels_per_person": _stats(len(info["labels"]) for info in persons.values())},
        "declared_split_leakage": {"persons_in_several_splits": len(leakage), "examples": dict(list(leakage.items())[:50])},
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
                         "speaker_link_offset_seconds": "" if link.offset_seconds is None else f"{link.offset_seconds:.6f}"}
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
        f"- Identificatori din coloana `speaker`: {result['speaker_column_ids']} "
        f"(legați: {result['speaker_column_ids_linked']}).",
        f"- **Persoane (conturi `client_id`): {persons['client_ids']}.** Segmente pe persoană: {persons['segments_per_person']}; "
        f"clipuri pe persoană: {persons['clips_per_person']}; identificatori `speaker` pe persoană: "
        f"{persons['speaker_column_ids_per_person']}; foneme pe persoană: {persons['labels_per_person']}.",
        f"- Persoane prezente în mai multe partiții declarate (scurgere): "
        f"{result['declared_split_leakage']['persons_in_several_splits']}.",
        f"- Sex / vârstă (pe persoană, din metadatele Common Voice): {result['demographics_per_person']}.",
        f"- Aplicat: {result['apply']}; repartizare nouă: {result['resplit']}.",
        "", "## Limitări", "", *[f"- {item}" for item in result["limitations"]], "",
    ]
    return "\n".join(lines)
