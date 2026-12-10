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

FSD50K licences (L09, ST-24) are identified exactly from the Creative Commons URL of each clip: the family (the exact
path element: ``by-nc``, ``by-nc-nd`` and ``by-nc-sa`` are three different licences), the version and the
jurisdiction port, e.g. ``CC-BY-NC-3.0``. An accepted entry with a version (``CC-BY-NC-3.0``) takes that version
only; without a version (``CC-BY-NC``) it takes exactly that family in any version, and the versions are recorded
per clip. A missing (``missing_license``) or unrecognised (``unknown_license``) licence is never accepted and is
reported with the clip.

Publication (L09, ST-18). File names are injective (``NAMING_RULE``: two sources that normalise to the same name
get a suffix from the hash of their relative path). A generation (audio files, ``transcript.txt``,
``transcript.csv``, ``negatives-import.json`` with the SHA-256 of every file, ``negatives-report.json``) is written
under ``.negatives-staging``, committed by writing ``COMMIT.json`` atomically, then moved into place. An import
interrupted before the commit leaves the earlier generation untouched; after it, the next import completes the
moves. ``transcript.txt`` is derived from ``transcript.csv``. At ``--update`` the existing rows are verified in both
directions (row → file and hash, file → row): a missing or changed file is written again from its source, rows that
share one file are imported again under distinct names, and files no row describes are moved to
``.negatives-orphans`` (kept, not deleted). ``verify_negatives`` checks a published collection.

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


#: ST-24: the Creative Commons licence families, by the exact path element of their deed URL. Each one is a
#: different licence: CC-BY-NC is neither CC-BY-NC-ND nor CC-BY-NC-SA.
CC_FAMILIES = {("licenses", "by"): "CC-BY", ("licenses", "by-sa"): "CC-BY-SA", ("licenses", "by-nd"): "CC-BY-ND",
               ("licenses", "by-nc"): "CC-BY-NC", ("licenses", "by-nc-sa"): "CC-BY-NC-SA",
               ("licenses", "by-nc-nd"): "CC-BY-NC-ND", ("licenses", "sampling+"): "CC-Sampling+",
               ("licenses", "nc-sampling+"): "CC-NC-Sampling+", ("licenses", "sampling"): "CC-Sampling",
               ("publicdomain", "zero"): "CC0"}
_CC_URL = re.compile(r"^(?:https?://)?(?:www\.)?creativecommons\.org/(licenses|publicdomain)/([a-z+-]+)/(\d+\.\d+)"
                     r"(?:/([a-z]{2}(?:-[a-z]{2})?))?(?:/(?:legalcode(?:\.[a-z-]+)?|deed(?:\.[a-z-]+)?)?)?/?$")
LICENSE_RULE = ("Licența fiecărui clip este identificată exact din URL-ul Creative Commons: familia (elementul exact al "
                "căii: by-nc, by-nc-nd și by-nc-sa sunt licențe diferite), versiunea și, dacă există, jurisdicția "
                "(de exemplu CC-BY-NC-3.0, CC-BY-NC-ND-4.0, CC-BY-3.0-US). O licență acceptată cu versiune (CC-BY-NC-3.0) "
                "acceptă numai acea versiune; fără versiune (CC-BY-NC) acceptă exact acea familie, în orice versiune, și "
                "versiunile primite sunt raportate. O licență lipsă (missing_license) sau nerecunoscută (unknown_license) "
                "nu este acceptată niciodată și este raportată explicit.")


def _license_id(url: str) -> tuple[str | None, str | None]:
    """ST-24: ``(identifier, None)`` for a recognised Creative Commons deed, else ``(None, reason)``."""
    text = (url or "").strip()
    if not text:
        return None, "missing_license"
    found = _CC_URL.match(text.casefold())
    family = CC_FAMILIES.get(found.group(1, 2)) if found else None
    if family is None:
        return None, "unknown_license"
    version, port = found.group(3), found.group(4)
    return f"{family}-{version}" + (f"-{port.upper()}" if port else ""), None


def _license_token(value: str) -> str:
    return re.sub(r"\s+", "-", value.strip()).casefold()


def _accepted_license(identifier: str, accept: set[str]) -> str | None:
    """The accepted entry that covers ``identifier`` (exact identifier, or exactly its family), or None."""
    token = identifier.casefold()
    if token in accept:
        return token
    family = next(name for name in sorted(CC_FAMILIES.values(), key=len, reverse=True)
                  if token.startswith(name.casefold() + "-"))
    return family.casefold() if family.casefold() in accept else None


def _fsd50k(source: Path, accept, include_human, exclude_labels, plan: _Plan) -> None:
    accept = {_license_token(value) for value in accept}
    families = {name.casefold() for name in CC_FAMILIES.values()}
    allowed = {token for token in accept
               if token in families or any(token.startswith(name + "-") for name in families)}
    if not allowed:
        raise NegativeImportError(f"FSD50K licences are per clip ({', '.join(FSD50K_LICENSES)}, with their versions); "
                                  "pass --accept-license with the licences you accept, e.g. 'CC0,CC-BY' (any version "
                                  "of exactly that licence) or 'CC-BY-NC-3.0' (that version only)")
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
            license_name, problem = _license_id(details.get("license", ""))
            if problem:
                plan.skip(problem, name if problem == "missing_license" else f"{name}: {details.get('license')}")
                continue
            if _accepted_license(license_name, allowed) is None:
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


def _atomic_text(path: Path, text: str) -> None:
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False, prefix=f".{path.name}.") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(handle.name, path)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


TXT_HEADER = ["file", "speaker", "phoneme", "emotion", "condition", "split"]
CSV_HEADER = ["file", "background", "negative_role", "noise_category", "noise_group", "noise_labels", "human_vocal",
              "source_corpus", "source_file", "source_group", "group_kind", "recording", "license", "attribution",
              "audio_origin", "chunk_start_seconds", "chunk_seconds", "resampled_from"]

# ----------------------------------------------------------------------------------------- ST-18: one collection

#: A generation is written completely under STAGING, then COMMIT (the list of its moves) is written atomically, then
#: the files are moved into place. Before COMMIT an interruption leaves the earlier generation untouched (the next
#: import discards the staging directory); after COMMIT the next import completes the moves first.
STAGING, COMMIT, ORPHANS = ".negatives-staging", "COMMIT.json", ".negatives-orphans"
METADATA_FILES = ("transcript.csv", "transcript.txt", "negatives-import.json", "negatives-report.json")
MANIFEST_VERSION = 3
NAMING_RULE = ("Numele unui fișier importat este <format>/<categorie>/<nume normalizat>[_<eșantion de început>].wav. "
               "Dacă două surse distincte dau același nume normalizat (de exemplu 'a b.wav' și 'a_b.wav'), fiecare "
               "primește sufixul -<primele 12 cifre hex din SHA-256 al căii sursă relative>; numele deja publicate nu se "
               "schimbă. Manifestul (negatives-import.json, files) păstrează SHA-256 al fiecărui fișier publicat.")


def _checkpoint(step: str) -> None:
    """A publication step was saved (tests replace this function to interrupt the import after any step)."""


def _key(row) -> tuple[str, str]:
    return row.get("source_file", ""), row.get("chunk_start_seconds", "")


def _base(kind: str, category: str, relative: str) -> str:
    return f"{kind}/{_token(category.split(':')[-1])}/{_token(Path(relative).with_suffix('').as_posix())}"


def _txt_row(row) -> dict:
    """The transcript row of a detailed row: transcript.txt is derived from transcript.csv, never edited apart."""
    return {"file": row["file"], "speaker": f"{row['source_corpus']}:{row['source_group']}", "phoneme": "", "emotion": "",
            "condition": _token(row["noise_category"]), "split": ROLE_SPLIT.get(row["negative_role"], "")}


def _recover(output: Path) -> dict | None:
    """Finish or discard a publication interrupted by an earlier import."""
    staging = output / STAGING
    if not staging.exists():
        return None
    commit = staging / COMMIT
    if not commit.exists():
        shutil.rmtree(staging)
        return {"interrupted_publication": "discarded_uncommitted_generation"}
    plan = json.loads(commit.read_text(encoding="utf-8"))
    _publish(output, staging, plan)
    return {"interrupted_publication": "completed_committed_generation", "generation": plan["generation"]}


def _publish(output: Path, staging: Path, plan: dict) -> None:
    """The moves of a committed generation; every move can be repeated (an interrupted publication resumes)."""
    for name in plan["quarantine"]:  # never a name written by this generation
        path = output / "wav" / name
        if path.exists():
            target = output / ORPHANS / plan["generation"] / name
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(path, target)
            _checkpoint("quarantined")
    for name in plan["audio"]:
        staged = staging / "wav" / name
        if staged.exists():
            target = output / "wav" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(staged, target)
            _checkpoint("published_audio")
    for name in METADATA_FILES:
        staged = staging / name
        if staged.exists():
            os.replace(staged, output / name)
            _checkpoint(f"published:{name}")
    shutil.rmtree(staging)
    _checkpoint("staging_removed")


def _read_rows(path: Path, delimiter: str) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=delimiter))


def _inspect(output: Path, previous, old_txt, old_csv) -> tuple[list, dict, dict]:
    """ST-18: the existing rows that still describe their audio, compared in both directions.

    Returns the rows kept, the SHA-256 of their files and what was found. A row is not kept when its file is missing,
    differs from the recorded hash, or carries a name shared with another source (the earlier name collision: the
    file holds only one of them); its source is imported again. A transcript row without a detailed row is dropped
    (transcript.txt is rebuilt from transcript.csv)."""
    recorded = (previous or {}).get("files") or {}
    keys_by_name = defaultdict(set)
    for row in old_csv:
        keys_by_name[row["file"]].add(_key(row))
    kept, digests, seen = [], {}, set()
    dropped = defaultdict(list)
    for row in old_csv:
        name, key = row["file"], _key(row)
        if len(keys_by_name[name]) > 1:
            dropped["name_shared_by_several_sources"].append(name)
            continue
        if key in seen:
            dropped["duplicate_row"].append(name)
            continue
        path = output / "wav" / name
        if not path.is_file():
            dropped["missing_audio"].append(name)
            continue
        digest = _sha256(path)
        if name in recorded and recorded[name] != digest:
            dropped["audio_hash_mismatch"].append(name)
            continue
        kept.append(row)
        seen.add(key)
        digests[name] = digest
    csv_names = {row["file"] for row in old_csv}
    txt_names = [row["file"] for row in old_txt]
    kept_names = {row["file"] for row in kept}
    on_disk = sorted(path.relative_to(output / "wav").as_posix() for path in (output / "wav").rglob("*.wav")) \
        if (output / "wav").exists() else []
    found = {
        "rows_dropped": {reason: len(names) for reason, names in dropped.items()},
        "rows_dropped_examples": {reason: sorted(set(names))[:20] for reason, names in dropped.items()},
        "transcript_rows_without_detail": sorted(set(txt_names) - csv_names)[:20],
        "detail_rows_without_transcript": sorted(csv_names - set(txt_names))[:20],
        "duplicate_transcript_rows": sum(count - 1 for count in Counter(txt_names).values() if count > 1),
        "files_without_a_kept_row": [name for name in on_disk if name not in kept_names][:20],
        "hashes_without_reference": sorted(name for name in kept_names if name not in recorded)[:20],
        "hashes_without_reference_count": sum(1 for name in kept_names if name not in recorded),
        "hashes_verified": sum(1 for name in kept_names if name in recorded),
    }
    return kept, digests, found


def _names(kind: str, planned, kept) -> dict:
    """Injective file names for the planned keys ``(relative, start text, start sample)`` (see NAMING_RULE)."""
    sources = defaultdict(set)
    for relative, category in {(entry[0], entry[3]) for entry in planned}:
        sources[_base(kind, category, relative)].add(relative)
    for row in kept:
        sources[_base(kind, row["noise_category"], row["source_file"])].add(row["source_file"])
    taken = {row["file"] for row in kept}
    names = {}
    for relative, start_text, suffix, category in planned:
        base = _base(kind, category, relative)
        if len(sources[base]) > 1:
            base += "-" + hashlib.sha256(unicodedata.normalize("NFC", relative).encode()).hexdigest()[:12]
        name = f"{base}{suffix}.wav"
        if name in taken:
            raise NegativeImportError(f"File name {name} would be given to two different sources; import into a new "
                                      "directory")
        taken.add(name)
        names[(relative, start_text)] = name
    return names


def verify_negatives(output: str | Path, *, hashes: bool = True) -> dict:
    """ST-18: whether transcript.txt, transcript.csv, the manifest and the files in ``wav/`` describe one collection."""
    output = Path(output)
    problems = []
    if (output / STAGING).exists():
        problems.append("publication_pending")
    txt, details = _read_rows(output / "transcript.txt", "|"), _read_rows(output / "transcript.csv", ",")
    manifest_path = output / "negatives-import.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    names = [row["file"] for row in details]
    if len(set(names)) != len(names):
        problems.append("duplicate_file_names")
    if len({_key(row) for row in details}) != len(details):
        problems.append("duplicate_sources")
    if sorted(map(tuple, (row.items() for row in txt))) != sorted(map(tuple, (_txt_row(row).items() for row in details))):
        problems.append("transcript_differs_from_details")
    files = manifest.get("files")
    if files is None:
        problems.append("manifest_without_file_hashes")
    elif set(files) != set(names):
        problems.append("manifest_files_differ_from_rows")
    on_disk = {path.relative_to(output / "wav").as_posix() for path in (output / "wav").rglob("*.wav")} \
        if (output / "wav").exists() else set()
    if set(names) - on_disk:
        problems.append("missing_audio")
    if on_disk - set(names):
        problems.append("audio_not_in_manifest")
    if hashes and files:
        if any(_sha256(output / "wav" / name) != digest for name, digest in files.items() if name in on_disk):
            problems.append("audio_hash_mismatch")
    return {"consistent": not problems, "problems": problems, "rows": len(details), "files": len(on_disk)}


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

    recovery = _recover(output) if output.exists() else None
    transcript, details_path, manifest_path = output / "transcript.txt", output / "transcript.csv", output / "negatives-import.json"
    old_txt, old_csv, previous, update_checks = [], [], None, None
    existing_roles: dict[str, str] = {}
    if transcript.exists() or details_path.exists():
        if not update:
            raise NegativeImportError(f"{output} already holds a corpus; use --update to add files to the same import")
        previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
        if not previous:
            if not details_path.exists():  # an import of 2.6.2 interrupted before its first CSV and manifest
                recovery = {**(recovery or {}), "incomplete_publication_without_manifest": "imported again"}
            else:
                raise NegativeImportError(f"--update needs {manifest_path} of the earlier import")
        else:
            old_txt, old_csv = _read_rows(transcript, "|"), _read_rows(details_path, ",")
            existing_roles, update_checks = _check_update(previous, parameters, old_txt, old_csv, output, plan, source)
    kept, digests, inspection = _inspect(output, previous, old_txt, old_csv)
    if update_checks is not None:
        update_checks["collection"] = inspection
    moved = _assign_roles(kind, plan.items, fractions, seed, existing_roles)
    output.mkdir(parents=True, exist_ok=True)

    # every existing source must be written again when its row was dropped (missing or ambiguous audio)
    known = {_key(row): row for row in kept}
    lost = {_key(row) for row in old_csv} - set(known)
    by_source = {}
    for item in plan.items:
        try:
            by_source.setdefault(item.source.relative_to(source).as_posix(), item)
        except ValueError:
            continue
    exact = {key: by_source[key[0]].license for key in known if key[0] in by_source}
    relabelled = sum(1 for key, row in known.items() if key in exact and row["license"] != exact[key])
    pending = []  # (item, relative, start_text, suffix, start, stop, frames, rate)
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
            if (relative, start_text) not in known:
                pending.append((item, relative, start_text, f"_{start:010d}" if chunk_seconds else "", start, stop, frames, rate))
    names = _names(kind, [(relative, start_text, suffix, item.category) for item, relative, start_text, suffix, *_ in pending],
                   kept)
    not_written = lost - {(relative, start_text) for _, relative, start_text, *_ in pending}
    if not_written:
        raise NegativeImportError(f"{len(not_written)} existing files cannot be written again from the source "
                                  f"({sorted(not_written)[:5]}); import into a new directory instead")

    staging = output / STAGING
    (staging / "wav").mkdir(parents=True)
    csv_rows = [dict(row, license=exact.get(key, row["license"])) for key, row in known.items()]
    seconds, files = Counter(), Counter()
    for item, relative, start_text, suffix, start, stop, frames, rate in pending:
        name = names[(relative, start_text)]
        written_rate, duration = _write_audio(item, staging / "wav" / name, start, stop, frames, rate, sample_rate)
        digests[name] = _sha256(staging / "wav" / name)
        _checkpoint("staged_audio")
        csv_rows.append({"file": name, "background": "true", "negative_role": item.role,
                         "noise_category": item.category, "noise_group": _token(item.category.split(":")[0]) if item.human_vocal else "",
                         "noise_labels": item.labels, "human_vocal": "true" if item.human_vocal else "",
                         "source_corpus": kind, "source_file": relative, "source_group": item.group,
                         "group_kind": item.group_kind, "recording": f"{kind}:{item.group}",
                         "license": item.license, "attribution": item.attribution, "audio_origin": "natural",
                         "chunk_start_seconds": start_text, "chunk_seconds": f"{duration:.6f}" if chunk_seconds else "",
                         "resampled_from": str(rate) if written_rate != rate else ""})
        if (relative, start_text) not in lost:
            seconds[item.role] += duration
            files[item.role] += 1
    csv_rows.sort(key=lambda row: row["file"])
    spanning = defaultdict(set)
    for row in csv_rows:
        spanning[row["source_group"]].add(row["negative_role"])
    crossing = [group for group, roles in spanning.items() if len(roles) > 1]
    if crossing:  # defensive: the checks above make this unreachable; never write a crossing corpus
        shutil.rmtree(staging)
        raise NegativeImportError(f"Independence groups spanning roles: {crossing[:10]}")
    names_now = {row["file"] for row in csv_rows}
    _atomic_rows(staging / "transcript.txt", TXT_HEADER, [_txt_row(row) for row in csv_rows], "|")
    _atomic_rows(staging / "transcript.csv", CSV_HEADER, csv_rows, ",")
    report = _report(kind, source, output, plan, csv_rows, moved, files, seconds, fractions, folds, seed,
                     sample_rate, chunk_seconds, previous)
    report["update_checks"] = update_checks
    report["recovery"] = recovery
    report["rewritten_from_source"] = {"files": len(lost), "examples": sorted(name for key, name in names.items() if key in lost)[:20]}
    report["licenses_made_exact"] = relabelled
    report["naming_rule"], report["license_rule"] = NAMING_RULE, LICENSE_RULE
    history = list((previous or {}).get("history", []))
    history.append({"source": str(source), "selection": selection, "added_files": sum(files.values()),
                    "rewritten_files": len(lost)})
    generation = hashlib.sha256(json.dumps([sorted(digests[name] for name in names_now), len(history)]).encode()).hexdigest()[:16]
    _atomic_text(staging / "negatives-import.json", json.dumps(
        {**parameters, "source": str(source), "selection": selection, "manifest_version": MANIFEST_VERSION,
         "history": history, "files": {name: digests[name] for name in sorted(names_now)}}, indent=1))
    _atomic_text(staging / "negatives-report.json", json.dumps(report, ensure_ascii=False, indent=1))
    _checkpoint("staged_metadata")
    on_disk = {path.relative_to(output / "wav").as_posix() for path in (output / "wav").rglob("*.wav")} \
        if (output / "wav").exists() else set()
    commit = {"generation": generation, "audio": sorted(name for name in names_now if (staging / "wav" / name).exists()),
              "quarantine": sorted(on_disk - names_now)}
    _atomic_text(staging / COMMIT, json.dumps(commit, indent=1))
    _checkpoint("committed")
    _publish(output, staging, commit)
    report["verification"] = verify_negatives(output, hashes=False)
    report["quarantined_files"] = commit["quarantine"][:20]
    if not report["verification"]["consistent"]:
        raise RuntimeError(f"negatives: published collection is inconsistent: {report['verification']}")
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
    # A transcript row that contradicts its detailed row is an edit, refused; a missing transcript row is rebuilt.
    splits = {row["file"]: row.get("split", "") for row in old_txt}
    wrong_split = [row["file"] for row in old_csv
                   if row["file"] in splits and splits[row["file"]] != ROLE_SPLIT.get(row.get("negative_role"))]
    if wrong_split:
        problems.append(f"transcript.txt split differs from negative_role for {len(wrong_split)} files ({wrong_split[:5]})")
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
                      "existing_files": len(old_csv)}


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
