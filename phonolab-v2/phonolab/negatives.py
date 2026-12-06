"""Import real non-speech recordings as negative examples (background records of a Phonolab corpus).

Supported sources:

* ``esc50`` - ESC-50 (``meta/esc50.csv``, ``audio/``). Dataset licence CC BY-NC 3.0.
  Independence group: the Freesound source clip (``src_file``); roles from the official folds.
* ``fsd50k`` - FSD50K (``FSD50K.ground_truth/{dev,eval}.csv``, ``FSD50K.{dev,eval}_audio/``,
  ``FSD50K.metadata/{dev,eval}_clips_info_FSD50K.json``). Licence per clip (CC0, CC-BY, CC-BY-NC,
  CC Sampling+), verified clip by clip. Independence group: the Freesound uploader.
* ``musan`` - MUSAN ``noise/`` and ``music/`` (``speech/`` is never imported). Licence per directory
  (``LICENSE`` file, required). Music with vocals or without a vocals annotation is excluded by default.
* ``folder`` - own recordings: ``<source>/<category>/**/*.wav`` or ``<source>/manifest.csv``
  (``file, category[, group, license, attribution, role]``).

Nothing is imported without an explicit licence decision: ``accept_license`` must name the licence
(ESC-50: ``CC BY-NC 3.0``; FSD50K: the accepted per-clip licences; MUSAN: ``musan-per-directory``);
own recordings record the declared ``license`` text.

Speech, singing and human vocal sounds (laughter, crying, coughing, breathing ...) are excluded by
default: they can contain phoneme-like segments and would penalize correct phonetic invariants. Human
non-speech vocal sounds can be included as a separate, labelled group.

Roles: ``discovery`` (TRAIN), ``validation`` (VALIDATION) and ``final`` (TEST). A role comes from the
corpus' own partition when it has one (ESC-50 folds, FSD50K dev/train, dev/val, eval) and otherwise from
a deterministic hash of the independence group, so a group never spans roles and adding files never moves
existing ones. A group whose clips carry different official roles is moved entirely to the latest role.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import tempfile
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Mapping

import numpy as np
from scipy.io import wavfile

from .dataset import read_audio, resample_audio
from . import STRATEGY_STAGE, __version__

FORMATS = ("esc50", "fsd50k", "musan", "folder")
ROLES = ("discovery", "validation", "final")
ROLE_SPLIT = {"discovery": "train", "validation": "val", "final": "test"}
ESC50_LICENSE = "CC BY-NC 3.0"
MUSAN_ACCEPTANCE = "musan-per-directory"
FSD50K_LICENSES = ("CC0", "CC-BY", "CC-BY-NC", "CC-Sampling+")
#: ESC-50 categories produced by the human vocal tract (not speech, but possibly phoneme-like).
ESC50_HUMAN_VOCAL = ("crying_baby", "sneezing", "breathing", "coughing", "laughing", "snoring")
#: FSD50K labels marking speech, singing or voice (labels include their ontology ancestors).
FSD50K_SPEECH_LABELS = (
    "Human_voice", "Speech", "Male_speech_and_man_speaking", "Female_speech_and_woman_speaking",
    "Child_speech_and_kid_speaking", "Conversation", "Speech_synthesizer", "Singing", "Male_singing",
    "Female_singing", "Child_singing", "Choir", "Chatter", "Crowd", "Yell", "Shout", "Screaming",
    "Whispering", "Chant", "Rapping", "Humming",
)
#: FSD50K human vocal non-speech labels (excluded unless explicitly included as their own group).
FSD50K_HUMAN_VOCAL = ("Laughter", "Giggle", "Chuckle_and_chortle", "Belly_laugh", "Crying_and_sobbing",
                      "Baby_cry_and_infant_cry", "Cough", "Sneeze", "Breathing", "Gasp", "Sigh", "Snoring",
                      "Burping_and_eructation", "Hiccup")
DEFAULT_FRACTIONS = (0.6, 0.2, 0.2)


class NegativeImportError(ValueError):
    pass


@dataclass
class Item:
    source: Path
    category: str
    group: str
    license: str
    attribution: str
    role: str | None = None
    group_kind: str = "source_file"
    labels: str = ""
    human_vocal: bool = False


@dataclass
class _Plan:
    items: list[Item] = field(default_factory=list)
    excluded: Counter = field(default_factory=Counter)
    examples: dict = field(default_factory=lambda: defaultdict(list))

    def skip(self, reason: str, name: str) -> None:
        self.excluded[reason] += 1
        if len(self.examples[reason]) < 20:
            self.examples[reason].append(name)


def _token(value: str) -> str:
    text = unicodedata.normalize("NFC", value).strip().casefold()
    return re.sub(r"[^\w.+-]+", "_", text).strip("_") or "uncategorized"


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [{key.strip(): (value or "").strip() for key, value in row.items() if key} for row in csv.DictReader(handle)]


def _accepted(values: str | Iterable[str] | None) -> set[str]:
    if values is None:
        return set()
    if isinstance(values, str):
        values = values.split(",")
    return {value.strip().casefold() for value in values if value.strip()}


# ----------------------------------------------------------------------------------------- source readers

def _esc50(source: Path, accept, include_human, folds, plan: _Plan) -> None:
    if ESC50_LICENSE.casefold() not in accept:
        raise NegativeImportError(f"ESC-50 is licensed {ESC50_LICENSE}; pass --accept-license '{ESC50_LICENSE}' "
                                  "after reading the licence terms")
    meta = source / "meta" / "esc50.csv"
    if not meta.exists():
        raise NegativeImportError(f"ESC-50 metadata not found: {meta}")
    for row in _read_csv(meta):
        name, category = row.get("filename", ""), row.get("category", "")
        if not name or not category:
            plan.skip("incomplete_metadata", name)
            continue
        human = category in ESC50_HUMAN_VOCAL
        if human and not include_human:
            plan.skip("human_vocal_non_speech", name)
            continue
        fold = row.get("fold", "")
        role = folds.get(fold) if fold else None
        group = row.get("src_file") or Path(name).stem
        plan.items.append(Item(source / "audio" / name, ("human_vocal:" if human else "") + category, f"freesound:{group}",
                               ESC50_LICENSE, f"ESC-50 (K. J. Piczak, 2015); Freesound clip {group}",
                               role, "freesound_source_clip", category, human))


_LICENSE_URLS = (("publicdomain/zero", "CC0"), ("licenses/by-nc", "CC-BY-NC"), ("licenses/sampling+", "CC-Sampling+"),
                 ("licenses/by/", "CC-BY"))


def _license_name(url: str) -> str:
    lowered = url.casefold()
    for fragment, name in _LICENSE_URLS:
        if fragment in lowered:
            return name
    return url or "unknown"


def _fsd50k(source: Path, accept, include_human, exclude_labels, plan: _Plan) -> None:
    allowed = {name for name in FSD50K_LICENSES if name.casefold() in accept}
    if not allowed:
        raise NegativeImportError(f"FSD50K licences are per clip ({', '.join(FSD50K_LICENSES)}); pass "
                                  "--accept-license with the licences you accept, e.g. 'CC0,CC-BY'")
    excluded = set(exclude_labels if exclude_labels is not None else FSD50K_SPEECH_LABELS)
    for part, table in (("dev", "dev.csv"), ("eval", "eval.csv")):
        truth = source / "FSD50K.ground_truth" / table
        if not truth.exists():
            continue
        info_path = source / "FSD50K.metadata" / f"{part}_clips_info_FSD50K.json"
        if not info_path.exists():
            raise NegativeImportError(f"Per-clip licences are required and missing: {info_path}")
        info = json.loads(info_path.read_text(encoding="utf-8"))
        for row in _read_csv(truth):
            name = row.get("fname", "")
            labels = [label for label in row.get("labels", "").split(",") if label]
            if not name or not labels:
                plan.skip("incomplete_metadata", name)
                continue
            if excluded.intersection(labels):
                plan.skip("speech_or_voice_label", name)
                continue
            human = bool(set(FSD50K_HUMAN_VOCAL).intersection(labels))
            if human and not include_human:
                plan.skip("human_vocal_non_speech", name)
                continue
            details = info.get(name) or info.get(str(name)) or {}
            license_name = _license_name(details.get("license", ""))
            if license_name not in allowed:
                plan.skip(f"license_not_accepted:{license_name}", name)
                continue
            role = "final" if part == "eval" else {"train": "discovery", "val": "validation"}.get(row.get("split", ""))
            uploader = details.get("uploader", "")
            plan.items.append(Item(source / f"FSD50K.{part}_audio" / f"{name}.wav", ("human_vocal:" if human else "") + labels[0],
                                   f"uploader:{uploader}" if uploader else f"clip:{name}", license_name,
                                   f"FSD50K (Fonseca et al.); Freesound clip {name}" + (f" by {uploader}" if uploader else ""),
                                   role, "freesound_uploader" if uploader else "source_file", ",".join(labels), human))


def _musan_vocals(directory: Path) -> dict[str, bool]:
    vocals = {}
    path = directory / "ANNOTATIONS"
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            tokens = line.split()
            if len(tokens) >= 2:
                flags = [token for token in tokens[1:] if token in {"Y", "N"}]
                if flags:
                    vocals[Path(tokens[0]).stem] = flags[0] == "Y"
    return vocals


def _musan(source: Path, accept, include_unannotated_music, plan: _Plan) -> None:
    if MUSAN_ACCEPTANCE not in accept:
        raise NegativeImportError(f"MUSAN licences are per directory (LICENSE files); pass --accept-license "
                                  f"{MUSAN_ACCEPTANCE} after reading them")
    if (source / "speech").exists():
        plan.excluded["speech_directory_not_imported"] += 1
    for kind in ("noise", "music"):
        for directory in sorted(path for path in (source / kind).glob("*") if path.is_dir()):
            license_path = directory / "LICENSE"
            files = sorted(directory.rglob("*.wav"))
            if not license_path.exists():
                for path in files:
                    plan.skip("missing_license_file", str(path.relative_to(source)))
                continue
            license_text = next((line.strip() for line in license_path.read_text(encoding="utf-8", errors="replace").splitlines()
                                 if line.strip()), "see LICENSE")
            vocals = _musan_vocals(directory) if kind == "music" else {}
            for path in files:
                if kind == "music":
                    flag = vocals.get(path.stem)
                    if flag:
                        plan.skip("music_with_vocals", path.name)
                        continue
                    if flag is None and not include_unannotated_music:
                        plan.skip("music_without_vocals_annotation", path.name)
                        continue
                plan.items.append(Item(path, f"{kind}:{directory.name}", f"musan:{path.stem}",
                                       f"MUSAN {kind}/{directory.name}: {license_text}",
                                       f"MUSAN (Snyder, Chen, Povey, 2015), {kind}/{directory.name}/{path.name}"))


def _folder(source: Path, license_text, plan: _Plan) -> None:
    manifest = source / "manifest.csv"
    if manifest.exists():
        for row in _read_csv(manifest):
            name, category = row.get("file", ""), row.get("category", "")
            license_value = row.get("license") or license_text
            if not name or not category:
                plan.skip("incomplete_metadata", name)
                continue
            if not license_value:
                plan.skip("missing_license", name)
                continue
            role = row.get("role", "").casefold() or None
            if role and role not in ROLES:
                raise NegativeImportError(f"Unknown role {row['role']!r} in {manifest} (expected {ROLES})")
            plan.items.append(Item(source / name, category, row.get("group") or f"file:{Path(name).as_posix()}",
                                   license_value, row.get("attribution", "own recording"), role,
                                   "declared_group" if row.get("group") else "source_file"))
        return
    if not license_text:
        raise NegativeImportError("Own recordings need a declared licence: --license (or a license column in manifest.csv)")
    for path in sorted(source.rglob("*.wav")):
        relative = path.relative_to(source)
        if len(relative.parts) < 2:
            plan.skip("file_outside_category_directory", relative.as_posix())
            continue
        plan.items.append(Item(path, relative.parts[0], f"file:{relative.as_posix()}", license_text, "own recording"))


# ----------------------------------------------------------------------------------------- roles and writing

def _hash_role(kind: str, group: str, fractions, seed: int) -> str:
    value = int(hashlib.sha256(f"{kind}|{group}|{seed}".encode()).hexdigest()[:12], 16) / 16**12
    if value < fractions[0]:
        return "discovery"
    return "validation" if value < fractions[0] + fractions[1] else "final"


def _assign_roles(kind, items, fractions, seed, existing=None) -> int:
    """Roles per independence group. ``existing`` (group -> role of an earlier import) is binding."""
    existing = existing or {}
    by_group = defaultdict(set)
    for item in items:
        if item.role:
            by_group[item.group].add(item.role)
    # A group with several official roles goes to the latest one; that role must be the existing one.
    conflicts = {group: (existing[group], sorted(roles, key=ROLES.index)) for group, roles in by_group.items()
                 if group in existing and max(roles, key=ROLES.index) != existing[group]}
    if conflicts:
        examples = "; ".join(f"{group}: existent {old}, nou {new}" for group, (old, new) in list(conflicts.items())[:10])
        raise NegativeImportError(f"--update: {len(conflicts)} independence groups would change role, so a group would "
                                  f"span partitions ({examples}). Import into a new directory instead.")
    moved = 0
    for item in items:
        if item.group in existing:
            item.role = existing[item.group]
            continue
        declared = by_group.get(item.group)
        if declared:
            role = max(declared, key=ROLES.index)
            moved += item.role is not None and item.role != role
            item.role = role
        else:
            item.role = _hash_role(kind, item.group, fractions, seed)
    return moved


def _chunks(frames: int, rate: int, chunk_seconds: float):
    if chunk_seconds <= 0:
        yield 0, frames
        return
    size = max(1, round(chunk_seconds * rate))
    for start in range(0, frames, size):
        stop = min(frames, start + size)
        if stop - start >= max(1, size // 4) or start == 0:
            yield start, stop


def _write_audio(item: Item, target: Path, start: int, stop: int, frames: int, rate: int, sample_rate) -> tuple[int, float]:
    """Copy unchanged when possible; otherwise write the exact slice or the resampled view. Returns (rate, seconds)."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if sample_rate in (None, rate) and start == 0 and stop == frames:
        shutil.copy2(item.source, target)
        return rate, frames / rate
    audio = read_audio(item.source)
    if sample_rate in (None, rate):
        if audio.pcm is not None:
            data = np.asarray(audio.pcm[start:stop])
            data = data.astype(np.int16) if audio.bits == 16 else data.astype(np.int32) if audio.bits in (24, 32) else data
            if audio.bits == 24:
                data = (data << 8).astype(np.int32)
        else:
            data = np.asarray(audio.samples[start:stop], dtype=np.float32 if audio.bits == 32 else np.float64)
        wavfile.write(target, rate, data[:, 0] if data.shape[1] == 1 else data)
        return rate, (stop - start) / rate
    view = resample_audio(audio, int(sample_rate))
    ratio = int(sample_rate) / rate
    lower, upper = round(start * ratio), round(stop * ratio)
    data = np.asarray(view.samples[lower:upper], dtype=np.float32)
    wavfile.write(target, int(sample_rate), data[:, 0] if data.shape[1] == 1 else data)
    return int(sample_rate), (upper - lower) / int(sample_rate)


def _atomic_rows(path: Path, header, rows, delimiter):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent, delete=False,
                                     prefix=f".{path.name}.") as handle:
        writer = csv.DictWriter(handle, fieldnames=header, delimiter=delimiter, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(handle.name, path)


TXT_HEADER = ["file", "speaker", "phoneme", "emotion", "condition", "split"]
CSV_HEADER = ["file", "background", "negative_role", "noise_category", "noise_group", "noise_labels", "human_vocal",
              "source_corpus", "source_file", "source_group", "group_kind", "recording", "license", "attribution",
              "audio_origin", "chunk_start_seconds", "chunk_seconds", "resampled_from"]


def import_negatives(kind: str, source: str | Path, output: str | Path, *, accept_license=None,
                     include_human_vocal: bool = False, include_unannotated_music: bool = False,
                     exclude_labels: Iterable[str] | None = None, fractions=DEFAULT_FRACTIONS,
                     folds: Mapping[str, str] | None = None, sample_rate: int | None = None,
                     chunk_seconds: float = 0.0, license_text: str | None = None, seed: int = 0,
                     update: bool = False) -> dict:
    """Import one negative corpus into ``output`` (a Phonolab corpus of background records) and report."""
    if kind not in FORMATS:
        raise NegativeImportError(f"Unknown negative corpus format {kind!r}; expected one of {FORMATS}")
    fractions = tuple(float(value) for value in fractions)
    if len(fractions) != 3 or min(fractions) < 0 or abs(sum(fractions) - 1) > 1e-9 or fractions[0] == 0:
        raise NegativeImportError("Role fractions must be three nonnegative numbers summing to 1, discovery > 0")
    if chunk_seconds < 0 or (sample_rate is not None and sample_rate < 1000):
        raise NegativeImportError("chunk_seconds must be >= 0 and sample_rate >= 1000 Hz")
    source, output = Path(source), Path(output)
    if not source.is_dir():
        raise NegativeImportError(f"Source directory not found: {source}")
    accept = _accepted(accept_license)
    folds = dict(folds or {"1": "discovery", "2": "discovery", "3": "discovery", "4": "validation", "5": "final"})
    if any(role not in ROLES for role in folds.values()):
        raise NegativeImportError(f"Fold roles must be among {ROLES}")
    plan = _Plan()
    if kind == "esc50":
        _esc50(source, accept, include_human_vocal, folds, plan)
    elif kind == "fsd50k":
        _fsd50k(source, accept, include_human_vocal, exclude_labels, plan)
    elif kind == "musan":
        _musan(source, accept, include_unannotated_music, plan)
    else:
        _folder(source, license_text, plan)
    parameters = {"format": kind, "seed": seed, "fractions": list(fractions), "folds": folds,
                  "sample_rate": sample_rate, "chunk_seconds": float(chunk_seconds)}
    selection = {"accept_license": sorted(accept), "include_human_vocal": include_human_vocal,
                 "include_unannotated_music": include_unannotated_music,
                 "exclude_labels": sorted(exclude_labels) if exclude_labels is not None else None,
                 "license_text": license_text}

    transcript, details_path, manifest_path = output / "transcript.txt", output / "transcript.csv", output / "negatives-import.json"
    old_txt, old_csv, previous, update_checks = [], [], None, None
    existing_roles: dict[str, str] = {}
    if transcript.exists():
        if not update:
            raise NegativeImportError(f"{output} already holds a corpus; use --update to add files to the same import")
        previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
        if not previous:
            raise NegativeImportError(f"--update needs {manifest_path} of the earlier import")
        with transcript.open(encoding="utf-8", newline="") as handle:
            old_txt = list(csv.DictReader(handle, delimiter="|"))
        with details_path.open(encoding="utf-8", newline="") as handle:
            old_csv = list(csv.DictReader(handle))
        existing_roles, update_checks = _check_update(previous, parameters, old_txt, old_csv, output, plan, source)
    moved = _assign_roles(kind, plan.items, fractions, seed, existing_roles)
    output.mkdir(parents=True, exist_ok=True)
    known = {(row.get("source_file", ""), row.get("chunk_start_seconds", "")) for row in old_csv}
    txt_rows, csv_rows = list(old_txt), list(old_csv)
    seconds, files = Counter(), Counter()
    for item in plan.items:
        if not item.source.exists():
            plan.skip("missing_audio", str(item.source))
            continue
        try:
            probe = read_audio(item.source)
        except (OSError, ValueError) as error:
            plan.skip("unreadable_audio", f"{item.source.name}: {error}")
            continue
        rate, frames = probe.sample_rate, probe.frames
        relative = item.source.relative_to(source).as_posix()
        for start, stop in _chunks(frames, rate, chunk_seconds):
            start_text = f"{start / rate:.6f}" if chunk_seconds else ""
            if (relative, start_text) in known:
                continue
            suffix = f"_{start:010d}" if chunk_seconds else ""
            name = f"{kind}/{_token(item.category.split(':')[-1])}/{_token(Path(relative).with_suffix('').as_posix())}{suffix}.wav"
            written_rate, duration = _write_audio(item, output / "wav" / name, start, stop, frames, rate, sample_rate)
            txt_rows.append({"file": name, "speaker": f"{kind}:{item.group}", "phoneme": "", "emotion": "",
                             "condition": _token(item.category), "split": ROLE_SPLIT[item.role]})
            csv_rows.append({"file": name, "background": "true", "negative_role": item.role,
                             "noise_category": item.category, "noise_group": _token(item.category.split(":")[0]) if item.human_vocal else "",
                             "noise_labels": item.labels, "human_vocal": "true" if item.human_vocal else "",
                             "source_corpus": kind, "source_file": relative, "source_group": item.group,
                             "group_kind": item.group_kind, "recording": f"{kind}:{item.group}",
                             "license": item.license, "attribution": item.attribution, "audio_origin": "natural",
                             "chunk_start_seconds": start_text, "chunk_seconds": f"{duration:.6f}" if chunk_seconds else "",
                             "resampled_from": str(rate) if written_rate != rate else ""})
            seconds[item.role] += duration
            files[item.role] += 1
    spanning = defaultdict(set)
    for row in csv_rows:
        spanning[row["source_group"]].add(row["negative_role"])
    crossing = [group for group, roles in spanning.items() if len(roles) > 1]
    if crossing:  # defensive: the checks above make this unreachable; never write a crossing corpus
        raise NegativeImportError(f"Independence groups spanning roles: {crossing[:10]}")
    _atomic_rows(transcript, TXT_HEADER, txt_rows, "|")
    _atomic_rows(details_path, CSV_HEADER, csv_rows, ",")
    report = _report(kind, source, output, plan, csv_rows, moved, files, seconds, fractions, folds, seed,
                     sample_rate, chunk_seconds, previous)
    report["update_checks"] = update_checks
    history = list((previous or {}).get("history", []))
    history.append({"source": str(source), "selection": selection, "added_files": sum(files.values())})
    manifest_path.write_text(json.dumps({**parameters, "source": str(source), "selection": selection,
                                         "manifest_version": 2, "history": history}, indent=1), encoding="utf-8")
    (output / "negatives-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


#: Parameters that decide file content, chunk boundaries or roles: never changed by --update.
FIXED_PARAMETERS = ("format", "seed", "fractions", "folds", "sample_rate", "chunk_seconds")


def _check_update(previous, parameters, old_txt, old_csv, output, plan, source):
    """Refuse an update that would change the meaning of existing files or move a group across partitions."""
    problems, inferred = [], {}
    for key in FIXED_PARAMETERS:
        if key not in previous:
            continue  # manifest of 2.6.2 stage B (no sample_rate / chunk_seconds): verified from the rows below
        old, new = previous[key], parameters[key]
        if key == "fractions":
            old, new = [round(float(value), 12) for value in old], [round(float(value), 12) for value in new]
        if key == "folds" and previous.get("format") != "esc50":
            continue
        if old != new:
            problems.append(f"{key}: {old} -> {new}")
    # The rows themselves must agree with the requested parameters (also for manifests without them).
    chunked = [row for row in old_csv if row.get("chunk_start_seconds")]
    if chunked and parameters["chunk_seconds"] <= 0:
        problems.append("chunk_seconds: existing files are chunks, requested 0")
    if old_csv and not chunked and parameters["chunk_seconds"] > 0:
        problems.append(f"chunk_seconds: existing files are whole, requested {parameters['chunk_seconds']}")
    if chunked and parameters["chunk_seconds"] > 0:
        by_source = defaultdict(list)
        for row in chunked:
            by_source[row["source_file"]].append(float(row["chunk_start_seconds"]))
        steps = {round(b - a, 3) for starts in by_source.values() for a, b in zip(sorted(starts), sorted(starts)[1:])}
        inferred["chunk_seconds"] = sorted(steps)
        if steps and steps != {round(parameters["chunk_seconds"], 3)}:
            problems.append(f"chunk_seconds: existing chunk steps {sorted(steps)} s, requested {parameters['chunk_seconds']}")
    rates = set()
    for row in old_csv[:200]:
        path = output / "wav" / row["file"]
        if path.exists():
            rates.add(read_audio(path).sample_rate)
    resampled = any(row.get("resampled_from") for row in old_csv)
    inferred["sample_rates"] = sorted(rates)
    if parameters["sample_rate"] is not None and rates and rates != {int(parameters["sample_rate"])}:
        problems.append(f"sample_rate: existing files at {sorted(rates)} Hz, requested {parameters['sample_rate']}")
    if parameters["sample_rate"] is None and resampled:
        problems.append("sample_rate: existing files were resampled, requested the native rate")
    if previous.get("format") not in (None, parameters["format"]):
        problems.append(f"format: {previous.get('format')} -> {parameters['format']}")
    # Existing rows: one role per group, transcript split equal to the role, files present.
    roles = defaultdict(set)
    for row in old_csv:
        roles[row.get("source_group", "")].add(row.get("negative_role", ""))
    spanning = sorted(group for group, found in roles.items() if len(found) > 1)
    if spanning:
        problems.append(f"existing groups already span roles: {spanning[:10]}")
    splits = {row["file"]: row.get("split", "") for row in old_txt}
    wrong_split = [row["file"] for row in old_csv if splits.get(row["file"]) != ROLE_SPLIT.get(row.get("negative_role"))]
    if wrong_split:
        problems.append(f"transcript.txt split differs from negative_role for {len(wrong_split)} files ({wrong_split[:5]})")
    missing = [row["file"] for row in old_csv if not (output / "wav" / row["file"]).exists()]
    # The new selection must still contain every existing file, in the same group and category.
    planned = {}
    for item in plan.items:
        try:
            planned[item.source.relative_to(source).as_posix()] = item
        except ValueError:
            continue
    changed_group = [row["source_file"] for row in old_csv
                     if row["source_file"] in planned and planned[row["source_file"]].group != row["source_group"]]
    if changed_group:
        problems.append(f"independence group changed for {len(changed_group)} existing files ({changed_group[:5]})")
    dropped = sorted({row["source_file"] for row in old_csv} - set(planned))
    if dropped:
        problems.append(f"{len(dropped)} existing files are no longer selected by the new options or source "
                        f"({dropped[:5]}); an update only adds files")
    if problems:
        raise NegativeImportError("--update refused, import into a new directory instead: " + "; ".join(problems))
    existing = {group: next(iter(found)) for group, found in roles.items()}
    return existing, {"parameters_compared": [key for key in FIXED_PARAMETERS if key in previous],
                      "inferred_from_rows": inferred, "existing_groups": len(existing),
                      "existing_files_missing_on_disk": missing[:20], "existing_files": len(old_csv)}


def _report(kind, source, output, plan, csv_rows, moved, files, seconds, fractions, folds, seed, sample_rate,
            chunk_seconds, previous):
    by_role = defaultdict(lambda: {"files": 0, "groups": set(), "categories": Counter(), "licenses": Counter()})
    for row in csv_rows:
        info = by_role[row["negative_role"]]
        info["files"] += 1
        info["groups"].add(row["source_group"])
        info["categories"][row["noise_category"]] += 1
        info["licenses"][row["license"]] += 1
    groups_roles = defaultdict(set)
    for row in csv_rows:
        groups_roles[row["source_group"]].add(row["negative_role"])
    return {
        "phonolab": {"version": __version__, "stage": STRATEGY_STAGE},
        "format": kind, "source": str(source), "output": str(output), "seed": seed, "update": previous is not None,
        "role_fractions": dict(zip(ROLES, fractions)), "folds": folds if kind == "esc50" else None,
        "sample_rate": sample_rate, "chunk_seconds": chunk_seconds,
        "added": {"files": dict(files), "seconds": {role: round(value, 3) for role, value in seconds.items()}},
        "total_files": len(csv_rows),
        "roles": {role: {"files": info["files"], "groups": len(info["groups"]),
                         "categories": dict(info["categories"]), "licenses": dict(info["licenses"])}
                  for role, info in sorted(by_role.items(), key=lambda pair: ROLES.index(pair[0]))},
        "groups_moved_to_a_later_role": moved,
        "groups_spanning_roles": sum(len(roles) > 1 for roles in groups_roles.values()),
        "excluded": dict(plan.excluded), "excluded_examples": {key: value for key, value in plan.examples.items()},
    }
