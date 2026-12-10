"""Read native WAV data and construct leakage-safe, portable data manifests."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import re
import struct
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from typing import Iterable, Mapping, Sequence

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

SPLITS = ("train", "val", "test")
_SPLIT_ALIASES = {"train": "train", "validation": "val", "valid": "val", "val": "val", "test": "test"}
_FIXTURE_LABELS = ("fixture-01", "fixture-02", "fixture-03")
_TRUE_VALUES = {"true", "yes", "1"}
_ORIGIN_KEYS = ("audio_origin", "provenance", "recording_origin", "origin")
_PROVIDER_KEYS = ("source_dataset", "source_corpus", "dataset_provider", "provider", "dataset")
#: What a record's ``speaker`` identifies, from the strongest to the weakest evidence:
#: ``client_id`` - a Common Voice contributor account (``source_client_id``/``client_id``);
#: ``declared_person`` - the corpus declares that its speaker column names persons;
#: ``source_recording`` - the identifier names a source recording, not a person;
#: ``unverified`` - nothing establishes what the identifier names.
SPEAKER_UNITS = ("client_id", "declared_person", "source_recording", "unverified")
#: ST-16 / DSR-30: the statistical identity of one record (``Record.speaker_identity_state``):
#: ``ACCOUNT`` - the record declares its own contributor account;
#: ``ACCOUNT_BY_ALIAS`` - only the alias, declared in the loaded tables with exactly one account;
#: ``AMBIGUOUS_ALIAS`` - only the alias, declared with several accounts: no identity;
#: ``DECLARED_PERSON`` - no account; the corpus declares that the alias names a person (not verified);
#: ``UNKNOWN`` - no account and no justified link.
SPEAKER_IDENTITY_STATES = ("ACCOUNT", "ACCOUNT_BY_ALIAS", "AMBIGUOUS_ALIAS", "DECLARED_PERSON", "UNKNOWN")
#: states whose identity is a contributor account (an account, not a verified person)
ACCOUNT_STATES = ("ACCOUNT", "ACCOUNT_BY_ALIAS")
SPEAKER_IDENTITY_RULE = (
    "per record, from the manifest: its own contributor account (source_client_id / client_id) -> ACCOUNT; "
    "otherwise its speaker alias, compared with every loaded record: declared with exactly one account (on records "
    "that declare both, or the alias is that account's id) -> ACCOUNT_BY_ALIAS, that account, with the linking "
    "records; declared with several accounts -> AMBIGUOUS_ALIAS, no identity; with none -> DECLARED_PERSON (the "
    "alias, when every record of the alias declares speaker_unit=person) or UNKNOWN, no identity. An account "
    "identifies a contributor account, not a verified person. The conservative union of aliases and accounts "
    "(Record.speaker, Record.group) protects the split and is never used as an identity")
_DECLARED_UNITS = {"person": "declared_person", "declared_person": "declared_person",
                   "source_recording": "source_recording", "recording": "source_recording",
                   "unverified": "unverified"}
_ORIGIN_ALIASES = {
    "natural": "natural", "human": "natural", "human_recorded": "natural", "recorded_human": "natural",
    "natural_speech": "natural", "tts": "tts", "text_to_speech": "tts", "generated_speech": "tts",
    "synthetic": "synthetic", "artificial": "synthetic", "simulation": "synthetic", "simulated": "synthetic",
    "augmentation": "synthetic", "unknown": "unknown", "unspecified": "unknown", "unverified": "unknown",
}


@dataclass(frozen=True)
class Audio:
    """Decoded audio with an explicit amplitude convention.

    ``scale="full_scale"`` (default): PCM is divided by 2**(bits-1), with the
    8-bit unsigned midpoint removed, so PCM8/16/24/32 and IEEE float share one
    nominal range [-1, 1). Division by a power of two is exact in Float64, so
    the integers in ``pcm`` remain exactly recoverable. ``scale="native"``
    keeps the historical integer units for journals created before 2.1.0.
    """

    samples: np.ndarray
    sample_rate: int
    encoding: str = "float"
    bits: int = 64
    pcm: np.ndarray | None = None
    original_samples: int | None = None
    source_rate: int | None = None
    valid_bits: int | None = None
    resampled: bool = False
    nyquist_loss_hz: tuple[float, float] | None = None
    scale: str = "full_scale"

    @property
    def channels(self) -> int:
        return self.samples.shape[1]

    @property
    def frames(self) -> int:
        return self.samples.shape[0]

    def normalized(self) -> np.ndarray:
        """Samples at nominal full scale, whichever convention was loaded."""
        if self.encoding == "pcm" and self.scale == "native":
            midpoint = float(2 ** (self.bits - 1))
            return (self.samples - midpoint) / midpoint if self.bits == 8 else self.samples / midpoint
        return self.samples


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    records: tuple[str, ...] = ()
    severity: str = "warning"


class DatasetError(ValueError):
    def __init__(self, message: str, issues: Iterable[Issue] = ()) -> None:
        super().__init__(message)
        self.issues = tuple(issues)


@dataclass(frozen=True)
class Record:
    id: str
    path: Path
    speaker: str
    phoneme: str
    emotion: str
    condition: str
    split: str
    source: str
    source_client_id: str
    file_hash: str
    pcm_hash: str
    sample_rate: int
    frames: int
    channels: int
    encoding: str
    bits: int
    metadata: Mapping[str, str] = field(repr=False)
    origin: str = "unknown"
    origin_evidence: str = "undeclared"
    background: bool = False
    raw_speaker: str = ""
    group: str = ""
    source_aliases: tuple[str, ...] = ()
    label_set: tuple[str, ...] = ()
    scale: str = "full_scale"
    speaker_unit: str = "unverified"
    #: ST-16 / DSR-30: the identity this record gives evidence for (an account or a declared person; "" for none),
    #: its state (:data:`SPEAKER_IDENTITY_STATES`) and the origin of the link (JSON). ``speaker`` stays the
    #: conservative group of linked aliases and accounts, used for the split only
    speaker_identity: str = ""
    speaker_identity_state: str = ""
    speaker_identity_link: str = ""

    @property
    def file(self) -> str:
        return self.id.split("/", 1)[1]

    @property
    def labels(self) -> tuple[str, ...]:
        if self.background:
            return ()
        return self.label_set or (self.phoneme,)

    @property
    def synthetic(self) -> bool:
        return self.origin in {"synthetic", "tts"}

    @property
    def language(self) -> str:
        return self.metadata.get("language") or self.metadata.get("locale", "")

    @property
    def provider(self) -> str:
        return _provider(self.metadata)

    @property
    def speakers(self) -> tuple[str, ...]:
        return (self.speaker,)

    @property
    def sources(self) -> tuple[str, ...]:
        return (self.source,)

    @property
    def origin_ids(self) -> tuple[str, ...]:
        return (self.id,)

    def load(self) -> Audio:
        return read_audio(self.path, self.scale)


@dataclass(frozen=True)
class WithheldRecord:
    """A manifest row of a partition the caller did not request (DSR-33): its metadata only -- its audio is
    never opened, hashed or decoded."""

    id: str
    file: str
    split: str
    speaker: str
    phoneme: str
    source_client_id: str = ""
    source_aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class Dataset:
    records: tuple[Record, ...]
    issues: tuple[Issue, ...]
    fingerprint: str
    roots: tuple[Path, ...]
    #: DSR-33: the partitions whose audio was read (``None``: every partition, the general stage B loader)
    partitions_read: tuple[str, ...] | None = None
    #: DSR-33: manifest rows of the partitions not read (metadata only)
    withheld: tuple[WithheldRecord, ...] = ()

    def by_split(self, split: str) -> tuple[Record, ...]:
        split = normalize_split(split)
        return tuple(record for record in self.records if record.split == split)

    @property
    def labels(self) -> tuple[str, ...]:
        return tuple(sorted({label for record in self.records for label in record.labels}))

    @property
    def speakers(self) -> tuple[str, ...]:
        return tuple(sorted({record.speaker for record in self.records}))

    @property
    def speaker_units(self) -> dict[str, int]:
        counts = Counter(record.speaker_unit for record in self.records)
        return {unit: counts[unit] for unit in SPEAKER_UNITS}

    @property
    def provenance_counts(self) -> dict[str, int]:
        counts = Counter(record.origin for record in self.records)
        return {key: counts[key] for key in ("natural", "tts", "synthetic", "unknown")}


def _nfc(value: str) -> str:
    return unicodedata.normalize("NFC", value.strip())


def _label_map(aliases: Mapping[str, str] | None) -> dict[str, str]:
    if aliases is not None and not isinstance(aliases, Mapping):
        raise DatasetError("Label aliases must be a mapping")
    direct = {}
    for label, alias in (aliases or {}).items():
        if not isinstance(label, str) or not isinstance(alias, str) or not _nfc(label) or not _nfc(alias):
            raise DatasetError("Label aliases must map nonempty Unicode strings to nonempty Unicode strings")
        name, target = _nfc(label), _nfc(alias)
        previous = direct.setdefault(name, target)
        if previous != target:
            raise DatasetError(f"Conflicting label aliases for {name!r} after NFC normalization")
    canonical = {}
    for label in direct:
        chain = {}
        current = label
        while current in direct and current != direct[current] and current not in canonical:
            if current in chain:
                raise DatasetError(f"A label-alias cycle includes {current!r}")
            chain[current] = None
            current = direct[current]
        resolved = canonical.get(current, current)
        canonical.update(dict.fromkeys(chain, resolved))
    return canonical


def _token(value: str) -> str:
    return re.sub(r"[\s-]+", "_", value.casefold())


def _provider(metadata: Mapping[str, str]) -> str:
    named = [metadata[key] for key in _PROVIDER_KEYS if metadata.get(key)]
    common_voice = next((name for name in (*named, *(metadata.get(key, "") for key in _ORIGIN_KEYS))
                         if _common_voice(name)), "")
    return common_voice or (named[0] if named else "")


def _common_voice(provider: str) -> bool:
    name = _token(provider)
    if "/" in name:
        owner, name = name.split("/", 1)
        if owner not in {"mozilla", "mozilla_foundation", "common_voice"}:
            return False
    return bool(re.fullmatch(r"(?:mozilla_)?common_?voice(?:_.*)?", name))


def _declaration(root: Path) -> dict[str, str]:
    path = root / "dataset.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, UnicodeError) as error:
        raise DatasetError(f"Invalid dataset declaration in {path}: {error}") from error
    if not isinstance(data, dict):
        raise DatasetError(f"Expected a JSON object in {path}")
    fields = (*_ORIGIN_KEYS, *_PROVIDER_KEYS, "language", "locale", "synthetic", "is_synthetic", "tts", "is_tts",
              "speaker_unit")
    return {name: _nfc(str(value)) for name, value in data.items() if name in fields and value is not None}


def _background(metadata: Mapping[str, str]) -> bool:
    conditions = {"background", "no_voice", "non_speech"}
    return any(metadata.get(key, "").casefold() in _TRUE_VALUES for key in ("background", "is_background")) or any(
        _token(metadata.get(key, "")) in conditions for key in ("role", "condition")
    )


def _declared_unit(metadata: Mapping[str, str], record_id: str, issues: list[Issue]) -> str:
    value = _token(metadata.get("speaker_unit", ""))
    if not value:
        return "unverified"
    if value not in _DECLARED_UNITS:
        issues.append(Issue("unknown_speaker_unit", f"Unknown speaker_unit {metadata['speaker_unit']!r}", (record_id,)))
        return "unverified"
    return _DECLARED_UNITS[value]


def _declared_origin(metadata: Mapping[str, str]) -> set[str]:
    declared = {_ORIGIN_ALIASES.get(_token(metadata[key]), "unknown") for key in _ORIGIN_KEYS
                if metadata.get(key) and not _common_voice(metadata[key])}
    if any(metadata.get(key, "").casefold() in _TRUE_VALUES for key in ("is_tts", "tts")):
        declared.add("tts")
    if any(metadata.get(key, "").casefold() in _TRUE_VALUES for key in ("is_synthetic", "synthetic")):
        declared.add("synthetic")
    if _token(metadata.get("quality", "")) in {"synthetic", "tts"}:
        declared.add(_token(metadata["quality"]))
    if "tts" in declared:
        declared.discard("synthetic")
    return declared


def _origin(
    metadata: Mapping[str, str], declaration: Mapping[str, str], row: Mapping[str, str],
    record_id: str, issues: list[Issue],
) -> tuple[str, str]:
    for values, evidence in ((row, "record_declaration"), (declaration, "dataset_declaration")):
        declared = _declared_origin(values)
        if len(declared) > 1:
            issues.append(Issue("conflicting_provenance", f"Conflicting audio provenance declarations {sorted(declared)}", (record_id,)))
            return "unknown", "conflict"
        if declared:
            return next(iter(declared)), evidence
    if _common_voice(_provider(metadata)):
        if metadata.get("source_client_id") and _source_key(metadata):
            return "natural", "declared_common_voice_with_source_and_client"
        return "unknown", "incomplete_common_voice_provenance"
    return "unknown", "undeclared"


def normalize_split(value: str) -> str:
    key = _nfc(value).casefold()
    if key and key not in _SPLIT_ALIASES:
        raise DatasetError(f"Unknown split {value!r}. Expected train, val or test.")
    return _SPLIT_ALIASES.get(key, "")


#: ST-20: the one rule for the partition a record declares, used by the loader (:func:`_read_manifest`) and by the
#: speaker report (:func:`split_declarations`, :mod:`phonolab.speakers`)
SPLIT_DECLARATION_RULE = (
    "the TXT and CSV values of a record, each normalized by normalize_split (train / val / test; validation and "
    "valid -> val; case and Unicode form ignored); one value given -> that one; both given and equal after "
    "normalization -> it; both given and different -> CONFLICT (the loader refuses the dataset); an unknown value -> "
    "INVALID (the loader refuses the dataset); none -> UNDECLARED")
SPLIT_STATES = ("DECLARED", "UNDECLARED", "CONFLICT", "INVALID")


def resolve_split(txt_value: str = "", csv_value: str = "") -> dict:
    """The partition declared by one record (:data:`SPLIT_DECLARATION_RULE`): ``split`` (canonical, ``""`` unless
    DECLARED), ``state``, ``source`` (``txt``, ``csv`` or ``txt+csv``), the raw values and ``error``."""
    out = {"split": "", "state": "UNDECLARED", "source": "", "txt": txt_value or "", "csv": csv_value or "",
           "error": ""}
    canonical = {}
    for side, value in (("txt", txt_value or ""), ("csv", csv_value or "")):
        if not value:
            continue
        try:
            canonical[side] = normalize_split(value)
        except DatasetError as error:
            out.update(state="INVALID", error=str(error))
            return out
    values = set(canonical.values())
    if len(values) > 1:
        out.update(state="CONFLICT", error=f"Conflicting split in TXT and CSV ({txt_value!r} / {csv_value!r})")
        return out
    split = values.pop() if values else ""
    if split:
        out.update(split=split, state="DECLARED", source="+".join(side for side in canonical if canonical[side]))
    return out


def split_declarations(root: str | Path) -> dict[str, dict]:
    """ST-20: the declared partition of every TXT record of a dataset root, read exactly as the loader reads it
    (:func:`_read_table`: NFC values, case-folded headers; :func:`_file_name` keys; CSV joined on the file name)
    and resolved by :func:`resolve_split`. A table the loader refuses (malformed, duplicate file, invalid file
    name) raises :class:`DatasetError` with the loader's message; a record's CONFLICT / INVALID is a state."""
    root = Path(root)
    transcript, details_path = root / "transcript.txt", root / "transcript.csv"
    details: dict[str, dict] = {}
    for row in _read_table(details_path, ",", ("file",)) if details_path.exists() else []:
        name = _file_name(row["file"])
        if name in details:
            raise DatasetError(f"Duplicate file {name!r} in {details_path}")
        details[name] = row
    out: dict[str, dict] = {}
    for row in _read_table(transcript, "|", ("file", "speaker", "phoneme")):
        name = _file_name(row["file"])
        if name in out:
            raise DatasetError(f"Duplicate file {name!r} in {transcript}")
        out[name] = resolve_split(row.get("split", ""), details.get(name, {}).get("split", ""))
    return out


def _wav_format(path: Path) -> tuple[int, int, int]:
    """Inspect fmt before scipy decoding so packed PCM24 can be unshifted."""
    with path.open("rb") as wav:
        header = wav.read(12)
        if len(header) != 12 or header[:4] not in {b"RIFF", b"RIFX", b"RF64"} or header[8:] != b"WAVE":
            raise ValueError(f"Invalid WAV header in {path}")
        endian = ">" if header[:4] == b"RIFX" else "<"
        while chunk := wav.read(8):
            if len(chunk) != 8:
                break
            name, size = struct.unpack(f"{endian}4sI", chunk)
            if name != b"fmt ":
                wav.seek(size + (size % 2), 1)
                continue
            fmt = wav.read(min(size, 40))
            if len(fmt) < 16:
                break
            tag, channels, _, _, align, valid_bits = struct.unpack_from(f"{endian}HHIIHH", fmt)
            if channels < 1 or align < channels or align % channels:
                raise ValueError(f"Invalid WAV channel alignment in {path}")
            bits = 8 * (align // channels)
            if tag == 0xFFFE:
                if len(fmt) < 40:
                    raise ValueError(f"Invalid extensible WAV header in {path}")
                extended_bits = struct.unpack_from(f"{endian}H", fmt, 18)[0]
                valid_bits = extended_bits or valid_bits
                tag = struct.unpack_from(f"{endian}I", fmt, 24)[0]
            return tag, bits, valid_bits
    raise ValueError(f"Missing WAV format chunk in {path}")


AUDIO_SCALES = ("full_scale", "native")


def pcm_full_scale(pcm: np.ndarray, bits: int) -> np.ndarray:
    """Exact Float64 full-scale view of integer PCM (8-bit WAV is unsigned)."""
    values = np.asarray(pcm).astype(np.float64)
    midpoint = float(2 ** (bits - 1))
    if bits == 8:
        values = values - midpoint
    return values / midpoint


def pcm_from_full_scale(values: np.ndarray, bits: int) -> np.ndarray:
    """Inverse of :func:`pcm_full_scale` followed by rounding to the integer grid."""
    midpoint = float(2 ** (bits - 1))
    integers = np.rint(np.asarray(values, dtype=np.float64) * midpoint)
    return integers + midpoint if bits == 8 else integers


def read_audio(path: str | Path, scale: str = "full_scale") -> Audio:
    if scale not in AUDIO_SCALES:
        raise ValueError(f"unknown audio scale {scale!r}")
    path = Path(path)
    tag, bits, valid_bits = _wav_format(path)
    if (tag == 1 and bits in (8, 16, 24, 32)) or (tag == 3 and bits in (32, 64)):
        rate, decoded = wavfile.read(path)
    else:
        raise ValueError(f"Unsupported WAV encoding {tag} with {bits} container bits in {path}")
    if decoded.ndim == 1:
        decoded = decoded[:, None]
    if decoded.ndim != 2 or not decoded.shape[0] or rate < 1:
        raise ValueError(f"WAV has no usable samples in {path}")

    pcm = None
    encoding = "float"
    if tag == 1:
        encoding = "pcm"
        shift = decoded.dtype.itemsize * 8 - bits
        pcm = np.right_shift(decoded, shift) if shift else decoded
        pcm.setflags(write=False)
    if pcm is not None and scale == "full_scale":
        samples = pcm_full_scale(pcm, bits)
    else:
        samples = (pcm if pcm is not None else decoded).astype(np.float64, copy=True)
    if not np.all(np.isfinite(samples)):
        raise ValueError(f"WAV samples contain NaN or infinity in {path}")
    samples.setflags(write=False)
    return Audio(samples, int(rate), encoding, bits, pcm, len(samples), int(rate), valid_bits, scale=scale)


def resample_audio(audio: Audio, target_sr: int | None) -> Audio:
    """Create a separate polyphase-resampled view with explicit Nyquist metadata."""
    if target_sr is None or target_sr == audio.sample_rate:
        return audio
    if target_sr <= 0:
        raise ValueError("The target sample rate must be positive")
    divisor = math.gcd(target_sr, audio.sample_rate)
    samples = resample_poly(audio.samples, target_sr // divisor, audio.sample_rate // divisor, axis=0)
    samples.setflags(write=False)
    source_rate = audio.source_rate or audio.sample_rate
    lowest_rate = min(target_sr, audio.sample_rate)
    if audio.nyquist_loss_hz is not None:
        lowest_rate = min(lowest_rate, int(audio.nyquist_loss_hz[0] * 2))
    loss = (lowest_rate / 2, source_rate / 2) if lowest_rate < source_rate else None
    return replace(
        audio, samples=samples, sample_rate=target_sr, pcm=None, source_rate=source_rate,
        original_samples=audio.original_samples if audio.original_samples is not None else audio.frames,
        resampled=True, nyquist_loss_hz=loss,
    )


#: block size (bytes) of :func:`file_sha256`
HASH_BLOCK_BYTES = 1 << 20


def file_sha256(path: str | Path, block_size: int = HASH_BLOCK_BYTES) -> str:
    """SHA-256 of the bytes of a file, read incrementally in blocks of ``block_size`` bytes (INT-05).

    ``hashlib.file_digest`` exists only from Python 3.11 and the package supports 3.10: this is the one place
    where a file digest is computed, identical to ``hashlib.sha256(data).hexdigest()`` on every version."""
    if block_size < 1:
        raise ValueError("block_size must be at least one byte")
    digest = hashlib.sha256()
    buffer = bytearray(block_size)
    view = memoryview(buffer)
    with Path(path).open("rb") as handle:
        while True:
            count = handle.readinto(view)
            if not count:
                break
            digest.update(view[:count])
    return digest.hexdigest()


def pcm_digest(audio: Audio, block_frames: int = 65536) -> str:
    """Hash the decoded full-scale waveform and its sampling geometry."""
    digest = hashlib.sha256(struct.pack("<QQQ", audio.sample_rate, audio.frames, audio.channels))
    full_scale = audio.normalized()
    for offset in range(0, audio.frames, block_frames):
        block = full_scale[offset:offset + block_frames]
        canonical = np.array(block, dtype="<f8", order="C", copy=True)
        canonical[canonical == 0] = 0.0
        digest.update(canonical)
    return digest.hexdigest()


def _read_table(path: Path, delimiter: str, required: Iterable[str]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, delimiter=delimiter, strict=True)
        try:
            header = [_nfc(name).casefold() for name in next(reader, [])]
            missing = set(required).difference(header)
            if not header or missing or not all(header) or len(set(header)) != len(header):
                missing_display = sorted(missing)
                raise DatasetError(f"Invalid header in {path}. Missing fields {missing_display}")
            result = []
            for values in reader:
                if not any(value.strip() for value in values):
                    continue
                if len(values) != len(header):
                    raise DatasetError(f"Wrong field count at {path}, line {reader.line_num}")
                result.append({name: _nfc(value) for name, value in zip(header, values)})
            return result
        except csv.Error as error:
            raise DatasetError(f"Malformed table at {path}, line {reader.line_num}: {error}") from error


def _file_name(value: str) -> str:
    path = PurePosixPath(value.replace("\\", "/"))
    if path.is_absolute() or not path.parts or ".." in path.parts or ":" in path.parts[0]:
        raise DatasetError(f"WAV filename must be relative to wav/: {value!r}")
    if path.suffix.casefold() != ".wav":
        raise DatasetError(f"Expected a WAV filename in the transcript: {value!r}")
    return path.as_posix()


def _source_key(metadata: Mapping[str, str]) -> tuple[str, ...]:
    source_path = metadata.get("source_wav", "").replace("\\", "/")
    basename = PurePosixPath(source_path).name
    identifiers = [value for value in (metadata.get("recording", ""), basename) if value]
    keys = [f"recording:{value}" for value in identifiers]
    if basename and len(PurePosixPath(source_path).parts) > 1:
        keys.append(f"recording-path:{source_path}")
    if metadata.get("source_row") and metadata.get("source_client_id"):
        provider = _provider(metadata) or "undeclared"
        identity = json.dumps((provider, metadata["source_client_id"], metadata["source_row"]), ensure_ascii=False)
        keys.append(f"source-row:{identity}")
    return tuple(dict.fromkeys(keys))


def _metadata_issue(record_id: str, metadata: Mapping[str, str], threshold: float) -> Issue | None:
    flags = {"uncertain", "low", "poor", "bad", "ambiguous", "unreliable", "failed", "rejected",
             "incert", "slab", "low_confidence"}
    evidence = []
    for name in ("quality", "boundary"):
        if metadata.get(name, "").casefold() in flags:
            evidence.append(f"{name}={metadata[name]}")
    if confidence := metadata.get("ctc_confidence", ""):
        try:
            number = float(confidence)
            if not math.isfinite(number) or not 0 <= number <= 1:
                evidence.append(f"ctc_confidence outside [0, 1]: {confidence}")
            elif number < threshold:
                evidence.append(f"ctc_confidence={confidence} < {threshold:g}")
        except ValueError:
            evidence.append(f"uninterpretable ctc_confidence={confidence!r}")
    if evidence:
        return Issue("uncertain_alignment", ", ".join(evidence), (record_id,))
    return None


class _Groups:
    """Disjoint sets linked by evidence that can appear in separate datasets."""

    def __init__(self, count: int) -> None:
        self.parent = list(range(count))
        self.first: dict[tuple[str, str], int] = {}

    def root(self, index: int) -> int:
        while self.parent[index] != index:
            self.parent[index] = self.parent[self.parent[index]]
            index = self.parent[index]
        return index

    def connect(self, index: int, kind: str, value: str) -> None:
        if not value:
            return
        previous = self.first.setdefault((kind, value), index)
        first, second = sorted((self.root(previous), self.root(index)))
        self.parent[second] = first

    def components(self) -> dict[int, list[int]]:
        groups: dict[int, list[int]] = defaultdict(list)
        for index in range(len(self.parent)):
            groups[self.root(index)].append(index)
        return dict(groups)


def split_labels(value: str, separator: str | None, aliases: Mapping[str, str]) -> tuple[str, ...]:
    """Explicit multi-label syntax: ``a+i`` means both labels, never a class "a+i".

    The separator is configurable (``None`` disables splitting). Each part is
    NFC-normalized and aliased separately. Order and duplicates are removed.
    """
    parts = [value] if not separator else value.split(separator)
    parts = [_nfc(part.strip()) for part in parts]
    if separator and len(parts) > 1 and any(not part for part in parts):
        raise DatasetError(f"Empty label inside the multi-label value {value!r}")
    return tuple(sorted({aliases.get(part, part) for part in parts if part}))


@dataclass(frozen=True)
class _ManifestRow:
    """One validated manifest row, before any access to its audio (DSR-33)."""

    record_id: str
    name: str
    wav_path: Path
    row: Mapping[str, str]
    metadata: dict
    row_metadata: dict
    background: bool

    @property
    def split(self) -> str:
        return normalize_split(self.metadata.get("split", ""))


def _read_root(root: Path, ordinal: int, aliases: Mapping[str, str], threshold: float, issues: list[Issue],
               separator: str | None = "+", scale: str = "full_scale") -> list[Record]:
    return _read_audio_rows(*_read_manifest(root, ordinal, aliases), ordinal, aliases, threshold, issues,
                            separator, scale)


def _read_manifest(root: Path, ordinal: int, aliases: Mapping[str, str]) -> tuple[list[_ManifestRow], list[str], dict]:
    """Phase 1 of a root (DSR-33): every row of the tables, validated, without opening any audio file. Returns
    the rows, the CSV rows without a TXT row (orphans) and the dataset declaration."""
    transcript = root / "transcript.txt"
    details_path = root / "transcript.csv"
    declaration = _declaration(root)
    detail_rows = _read_table(details_path, ",", ("file",)) if details_path.exists() else []
    details = {}
    for row in detail_rows:
        name = _file_name(row["file"])
        if name in details:
            raise DatasetError(f"Duplicate file {name!r} in {details_path}")
        details[name] = row

    rows = _read_table(transcript, "|", ("file", "speaker", "phoneme"))
    seen: set[str] = set()
    manifest: list[_ManifestRow] = []
    wav_directory = (root / "wav").resolve()
    for row in rows:
        name = _file_name(row["file"])
        record_id = f"{ordinal}/{name}"
        if name in seen:
            raise DatasetError(f"Duplicate file {name!r} in {transcript}")
        seen.add(name)
        if not row["speaker"]:
            raise DatasetError(f"Empty speaker in {transcript} for {name}")
        wav_path = (wav_directory / name).resolve()
        if not wav_path.is_relative_to(wav_directory):
            raise DatasetError(f"WAV path escapes its dataset: {wav_path}")
        row_metadata = {key: value for key, value in details.get(name, {}).items() if value}
        row_metadata.update({key: value for key, value in row.items() if value})
        metadata = {**declaration, **row_metadata}
        background = _background(row_metadata)
        if not row["phoneme"] and not background:
            raise DatasetError(f"Empty phoneme without explicit background annotation in {transcript} for {name}")
        if metadata.get("client_id") and not metadata.get("source_client_id"):
            metadata["source_client_id"] = metadata["client_id"]
        if _common_voice(_provider(metadata)) and metadata.get("path") and not metadata.get("source_wav"):
            metadata["source_wav"] = metadata["path"]
        for field_name in ("speaker", "phoneme"):
            given_in_csv = details.get(name, {}).get(field_name, "")
            if given_in_csv and row.get(field_name) and given_in_csv != row[field_name]:
                same_label = (field_name == "phoneme"
                              and aliases.get(given_in_csv, given_in_csv) == aliases.get(row[field_name], row[field_name]))
                if not same_label:
                    raise DatasetError(f"Conflicting {field_name} in TXT and CSV for {record_id}")
        # ST-20: the split by the rule shared with the speaker report (resolve_split); ``metadata["split"]`` (TXT
        # value, else CSV) normalizes to the same canonical value whenever the declaration is valid
        declared = resolve_split(row.get("split", ""), details.get(name, {}).get("split", ""))
        if declared["state"] == "CONFLICT":
            raise DatasetError(f"Conflicting split in TXT and CSV for {record_id}")
        if declared["state"] == "INVALID":
            raise DatasetError(declared["error"])
        manifest.append(_ManifestRow(record_id, name, wav_path, row, metadata, row_metadata, background))
    return manifest, sorted(details.keys() - seen), declaration


def _read_audio_rows(manifest: list[_ManifestRow], orphans: list[str], declaration: dict, ordinal: int,
                     aliases: Mapping[str, str], threshold: float, issues: list[Issue], separator: str | None = "+",
                     scale: str = "full_scale") -> list[Record]:
    """Phase 2 of a root: the audio of the given manifest rows (and only of those)."""
    records = []
    for entry in manifest:
        record_id, name, wav_path, row = entry.record_id, entry.name, entry.wav_path, entry.row
        metadata, row_metadata, background = entry.metadata, entry.row_metadata, entry.background
        if issue := _metadata_issue(record_id, metadata, threshold):
            issues.append(issue)
        try:
            file_hash = file_sha256(wav_path)
            audio = read_audio(wav_path, scale)
        except (OSError, ValueError) as error:
            raise DatasetError(f"Failed to read audio for {record_id}: {error}") from error
        for key, discovered in (("sample_rate", audio.sample_rate), ("bits", audio.valid_bits or audio.bits)):
            if metadata.get(key) and metadata[key] != str(discovered):
                issues.append(Issue("wav_metadata_mismatch", f"{key} declared as {metadata[key]}, WAV says {discovered}", (record_id,)))
        label_set = split_labels(row["phoneme"], separator, aliases) if row["phoneme"] else ()
        phoneme = aliases.get(row["phoneme"], row["phoneme"]) if len(label_set) <= 1 else row["phoneme"]
        sources = _source_key(metadata)
        pcm_hash = pcm_digest(audio)
        origin, origin_evidence = _origin(metadata, declaration, row_metadata, record_id, issues)
        records.append(Record(
            id=record_id, path=wav_path, speaker=row["speaker"], phoneme=phoneme,
            emotion=metadata.get("emotion", ""), condition=metadata.get("condition") or ("background" if background else ""),
            split=normalize_split(metadata.get("split", "")), source=sources[0] if sources else f"pcm:{pcm_hash}",
            source_client_id=metadata.get("source_client_id", ""), file_hash=file_hash, pcm_hash=pcm_hash,
            sample_rate=audio.sample_rate, frames=audio.frames, channels=audio.channels,
            encoding=audio.encoding, bits=audio.bits, metadata=metadata, raw_speaker=row["speaker"],
            source_aliases=sources, origin=origin, origin_evidence=origin_evidence, background=background,
            label_set=label_set, scale=scale,
            speaker_unit="client_id" if metadata.get("source_client_id") else _declared_unit(metadata, record_id, issues),
        ))
    unknown = [record.id for record in records if record.origin == "unknown"]
    if unknown:
        issues.append(Issue("unverified_provenance", f"{len(unknown)} records have unknown audio provenance in corpus {ordinal}", tuple(unknown[:20])))
    for name in orphans:
        issues.append(Issue("orphan_metadata", f"CSV metadata without a TXT row for {name}", (f"{ordinal}/{name}",)))
    return records


def _split_capacities(count: int, already: Counter) -> dict[str, int]:
    targets = {split: already[split] for split in SPLITS}
    fractions = dict(zip(SPLITS, (0.6, 0.2, 0.2)))
    for _ in range(count - sum(targets.values())):
        empty = [split for split in SPLITS if targets[split] == 0]
        eligible = empty if empty and count >= len(SPLITS) else SPLITS
        selected = max(eligible, key=lambda split: fractions[split] * count - targets[split])
        targets[selected] += 1
    return targets


def _speaker_identities(records: Sequence[Record]) -> list[tuple[str, str, dict, str]]:
    """ST-16 / DSR-30: ``(identity, state, link, speaker_unit)`` of every record by :data:`SPEAKER_IDENTITY_RULE`,
    from the records' own declarations (``raw_speaker``, ``source_client_id``, ``speaker_unit``) -- the same for
    any order of the records. ``speaker_unit`` of a record follows its identity: ``client_id`` for an account,
    ``unverified`` for an ambiguous alias, otherwise the weakest declaration of the records of its alias."""
    declared: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    account_records: dict[str, list[str]] = defaultdict(list)
    alias_units: dict[str, set[str]] = defaultdict(set)
    for record in records:
        alias_units[record.raw_speaker].add(record.speaker_unit)
        if record.source_client_id:
            declared[record.raw_speaker][record.source_client_id].append(record.id)
            account_records[record.source_client_id].append(record.id)
    out = []
    for record in records:
        alias, own = record.raw_speaker, record.source_client_id
        linked = {account: sorted(ids) for account, ids in declared.get(alias, {}).items()}
        basis = dict.fromkeys(linked, "same_alias_declared_with_account")
        if alias in account_records and alias not in linked:
            linked[alias], basis[alias] = sorted(account_records[alias]), "alias_is_the_account_id"
        if own:
            link = {"evidence": "own_account", "account": own, "alias": alias}
            others = sorted(set(linked) - {own})
            if others:
                link["alias_also_used_by_accounts"] = others
            out.append((own, "ACCOUNT", link, "client_id"))
        elif len(linked) == 1:
            (account, ids), = linked.items()
            out.append((account, "ACCOUNT_BY_ALIAS",
                        {"evidence": "univocal_alias", "alias": alias, "account": account, "basis": basis[account],
                         "linking_records": ids[:20], "linking_record_count": len(ids)}, "client_id"))
        elif linked:
            out.append(("", "AMBIGUOUS_ALIAS",
                        {"evidence": "ambiguous_alias", "alias": alias, "accounts": sorted(linked),
                         "linking_record_count": sum(len(ids) for ids in linked.values())}, "unverified"))
        else:
            unit = max(alias_units[alias], key=SPEAKER_UNITS.index)
            if unit == "declared_person":
                out.append((alias, "DECLARED_PERSON", {"evidence": "declared_person", "alias": alias,
                                                       "speaker_unit": unit}, unit))
            else:
                out.append(("", "UNKNOWN", {"evidence": "no_account_no_link", "alias": alias, "speaker_unit": unit},
                            unit))
    return out


def _assign_splits(records: list[Record], *, seed: int, strict: bool, issues: list[Issue]) -> list[Record]:
    speakers, sources, groups = (_Groups(len(records)) for _ in range(3))
    by_hash: dict[tuple[str, str], list[int]] = defaultdict(list)
    for index, record in enumerate(records):
        for value in (record.speaker, record.source_client_id):
            speakers.connect(index, "identity", value)
            groups.connect(index, "identity", value)
        for source in _source_key(record.metadata):
            sources.connect(index, "source", source)
            groups.connect(index, "source", source)
        for kind, value in (("file", record.file_hash), ("pcm", record.pcm_hash)):
            groups.connect(index, kind, value)
            by_hash[kind, value].append(index)

    file_or_pcm_duplicates: dict[tuple[int, ...], list[str]] = defaultdict(list)
    for (kind, _), indices in by_hash.items():
        if len(indices) > 1:
            file_or_pcm_duplicates[tuple(indices)].append(kind)
    for indices, kinds in file_or_pcm_duplicates.items():
        labels = sorted({records[index].labels for index in indices})
        code = "contradictory_duplicates" if len(labels) > 1 else "duplicate_audio"
        issues.append(Issue(code, f"Duplicate {' and '.join(kinds)} hash, labels {labels}", tuple(records[index].id for index in indices)))

    # ST-16 / DSR-30: the identity of every record, from its own declarations (before the union below)
    identities = _speaker_identities(records)
    for members in speakers.components().values():
        clients = sorted({records[index].source_client_id for index in members if records[index].source_client_id})
        if len(clients) > 1:
            issues.append(Issue("ambiguous_speaker_alias", f"A speaker alias links multiple source clients: {clients}", tuple(records[index].id for index in members)))
        # the conservative group of the linked aliases and accounts (split and leakage only, never an identity)
        canonical = clients[0] if clients else min(records[index].speaker for index in members)
        for index in members:
            identity, state, link, unit = identities[index]
            records[index] = replace(records[index], speaker=canonical, speaker_unit=unit, speaker_identity=identity,
                                     speaker_identity_state=state,
                                     speaker_identity_link=json.dumps(link, ensure_ascii=False, sort_keys=True))
    ambiguous = sorted(records[index].id for index, item in enumerate(identities) if item[1] == "AMBIGUOUS_ALIAS")
    if ambiguous:
        issues.append(Issue("ambiguous_alias_without_account",
                            f"{len(ambiguous)} records carry only an alias declared with several accounts: no speaker "
                            "identity (kept in the split group of the alias)", tuple(ambiguous[:20])))
    for members in sources.components().values():
        canonical = min(records[index].source for index in members)
        for index in members:
            records[index] = replace(records[index], source=canonical)

    components = groups.components()
    assigned: dict[int, str] = {}
    labels_by_group = {group: {label for index in indices for label in records[index].labels}
                       for group, indices in components.items()}
    for group, indices in components.items():
        given = {records[index].split for index in indices if records[index].split}
        if len(given) > 1:
            members = tuple(records[index].id for index in indices)
            new_split = max(given, key=SPLITS.index)
            message = f"Linked examples declare incompatible splits {sorted(given)}"
            if not strict:
                message += f". Assigned the entire group to {new_split}"
            issues.append(Issue("split_conflict", message, members, "error" if strict else "warning"))
        if given:
            assigned[group] = max(given, key=SPLITS.index)
    if strict and any(issue.code == "split_conflict" for issue in issues):
        raise DatasetError("Explicit split assignments would leak speaker, provenance or duplicate audio", issues)

    counts = Counter(assigned.values())
    targets = _split_capacities(len(components), counts)
    label_totals = Counter(label for labels in labels_by_group.values() for label in labels)
    split_labels = {split: Counter() for split in SPLITS}
    for group, split in assigned.items():
        split_labels[split].update(labels_by_group[group])
    pending = [group for group in components if group not in assigned]
    random.Random(seed).shuffle(pending)
    pending.sort(key=lambda group: (-len(labels_by_group[group]), -len(components[group])))
    for group in pending:
        labels = labels_by_group[group]

        def priority(split: str) -> tuple[float, float]:
            size = max(targets[split], 1)
            desired_fraction = size / len(components)
            stratification = sum(desired_fraction - split_labels[split][label] / label_totals[label] for label in sorted(labels))
            first_label_bonus = sum((1.0 / label_totals[label]) for label in sorted(labels)
                                    if split_labels[split][label] == 0 and label_totals[label] >= 3)
            return stratification + first_label_bonus, (targets[split] - counts[split]) / size

        selected = max((split for split in SPLITS if counts[split] < targets[split]), key=priority)
        assigned[group] = selected
        counts[selected] += 1
        split_labels[selected].update(labels)
    for group, indices in components.items():
        for index in indices:
            records[index] = replace(records[index], split=assigned[group], group=records[indices[0]].id)
    missing = [split for split in SPLITS if not counts[split]]
    if missing:
        issues.append(Issue("insufficient_independent_groups", f"Absent splits {missing}; {len(components)} independent provenance groups"))
    for split in SPLITS:
        absent_labels = sorted(set(label_totals) - set(split_labels[split]))
        if counts[split] and absent_labels:
            issues.append(Issue("missing_split_classes", f"Split {split} lacks phonemes {absent_labels}"))
    return records


def load_dataset(
    roots: str | Path | Sequence[str | Path], *, label_aliases: Mapping[str, str] | None = None,
    seed: int = 0, strict: bool = True, uncertainty_threshold: float = 0.5,
    label_separator: str | None = "+", input_scale: str = "full_scale", splits: Iterable[str] | None = None,
) -> Dataset:
    """Load tables and assign entire connected speaker/source/hash groups to a split.

    ``splits`` (DSR-33; stage D reads TRAIN only): read the audio of these partitions only. The partition of
    every record is then taken from the manifest before any audio file is opened: a record without a declared
    partition is refused (its partition would come from the audio of every partition), and the speaker,
    contributor and source links of the manifest may not join two partitions (the metadata part of the
    stage B check; the physical check on file and PCM hashes across partitions needs every partition's audio
    and stays with the general loader, ``splits=None``). The other rows are kept as metadata only
    (:attr:`Dataset.withheld`); their audio is never opened."""
    if isinstance(roots, (str, Path)):
        roots = (roots,)
    resolved = tuple(Path(root).resolve() for root in roots)
    if len(set(resolved)) != len(resolved):
        raise DatasetError("The same dataset root was supplied more than once")
    if not 0 <= uncertainty_threshold <= 1:
        raise DatasetError("The uncertainty threshold must be in [0, 1]")
    aliases = _label_map(label_aliases)
    issues: list[Issue] = []
    records = []
    withheld: list[WithheldRecord] = []
    wanted = None if splits is None else _requested_splits(splits)
    if wanted is None:
        for ordinal, root in enumerate(resolved):
            try:
                records.extend(_read_root(root, ordinal, aliases, uncertainty_threshold, issues,
                                          label_separator, input_scale))
            except OSError as error:
                raise DatasetError(f"Cannot read dataset at {root}: {error}") from error
    else:
        manifests = []
        for ordinal, root in enumerate(resolved):
            try:
                manifests.append(_read_manifest(root, ordinal, aliases))
            except OSError as error:
                raise DatasetError(f"Cannot read dataset at {root}: {error}") from error
        _check_declared_partitions([row for manifest, _, _ in manifests for row in manifest], wanted)
        for ordinal, ((manifest, orphans, declaration), root) in enumerate(zip(manifests, resolved)):
            kept = [row for row in manifest if row.split in wanted]
            withheld += [WithheldRecord(row.record_id, row.name, row.split, row.row["speaker"], row.row["phoneme"],
                                        row.metadata.get("source_client_id", ""), _source_key(row.metadata))
                         for row in manifest if row.split not in wanted]
            try:
                records.extend(_read_audio_rows(kept, orphans, declaration, ordinal, aliases, uncertainty_threshold,
                                                issues, label_separator, input_scale))
            except OSError as error:
                raise DatasetError(f"Cannot read dataset at {root}: {error}") from error
    if not records:
        raise DatasetError("The dataset contains no audio records"
                           + (f" in the partitions {sorted(wanted)}" if wanted is not None else ""))
    def file_order(record):
        dataset_index, _, filename = record.id.partition("/")
        stem = Path(filename).stem
        numeric = int(stem) if stem.isdecimal() else -1
        return int(dataset_index), numeric < 0, numeric, filename

    records.sort(key=file_order)
    records = _assign_splits(records, seed=seed, strict=strict, issues=issues)
    manifest = [
        (record.id, record.speaker, record.labels, record.condition, record.split,
         record.source, record.file_hash, record.pcm_hash, record.origin, record.origin_evidence, record.metadata)
        for record in records
    ]
    if wanted is not None:
        # a dataset read on some partitions only never carries the fingerprint of the whole dataset
        manifest = {"records": manifest, "partitions_read": sorted(wanted),
                    "withheld": sorted((item.id, item.split) for item in withheld)}
    encoded = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return Dataset(tuple(records), tuple(issues), hashlib.sha256(encoded).hexdigest(), resolved,
                   None if wanted is None else tuple(sorted(wanted)), tuple(withheld))


def _requested_splits(splits: Iterable[str]) -> frozenset[str]:
    if isinstance(splits, str):
        splits = (splits,)
    wanted = frozenset(normalize_split(split) for split in splits)
    if not wanted or "" in wanted:
        raise DatasetError("The partitions to read must be named (train, val or test)")
    return wanted


def _check_declared_partitions(rows: list[_ManifestRow], wanted: frozenset[str]) -> None:
    """DSR-33, before any audio access: every row declares its partition, and no speaker, contributor or source
    link of the manifest joins two partitions (the same links as :func:`_assign_splits`, without the file and
    PCM hashes, which need the audio)."""
    undeclared = [row.record_id for row in rows if not row.split]
    if undeclared:
        raise DatasetError(f"{len(undeclared)} records have no declared split (first: {undeclared[:5]}); reading "
                           f"only the partitions {sorted(wanted)} needs every partition declared in the manifest, "
                           "otherwise it would be assigned from the audio of every partition")
    groups = _Groups(len(rows))
    for index, row in enumerate(rows):
        for value in (row.row["speaker"], row.metadata.get("source_client_id", "")):
            groups.connect(index, "identity", value)
        for source in _source_key(row.metadata):
            groups.connect(index, "source", source)
    conflicts = []
    for indices in groups.components().values():
        declared = sorted({rows[index].split for index in indices})
        if len(declared) > 1:
            conflicts.append(Issue("split_conflict", f"Linked examples declare incompatible splits {declared}",
                                   tuple(rows[index].record_id for index in indices), "error"))
    if conflicts:
        raise DatasetError("Explicit split assignments would leak speaker or provenance across partitions "
                           "(checked on the manifest, before reading any audio)", conflicts)


def make_synthetic_dataset(
    root: str | Path, *, seed: int = 0, speakers: int = 9, sample_rate: int = 16000, repeats: int = 2,
    labels: Iterable[str] | None = None,
) -> Path:
    """Generate labeled tones with a known class-specific amplitude ratio and nuisance terms."""
    if speakers < 3 or sample_rate < 2000 or repeats < 1:
        raise ValueError("Synthetic data requires at least three speakers, 2000 Hz and one repeat")
    if isinstance(labels, str):
        raise ValueError("Synthetic labels must be a sequence of strings")
    labels = _FIXTURE_LABELS if labels is None else tuple(labels)
    if not labels or any(not isinstance(label, str) or not _nfc(label) for label in labels):
        raise ValueError("Synthetic labels must be nonempty Unicode strings")
    labels = tuple(_nfc(label) for label in labels)
    if len(set(labels)) != len(labels):
        raise ValueError("Synthetic labels must be unique after NFC normalization")
    root = Path(root)
    wav_root = root / "wav"
    if (root / "transcript.txt").exists() or (root / "transcript.csv").exists() or (wav_root.exists() and any(wav_root.iterdir())):
        raise FileExistsError(f"Synthetic data would overwrite existing files in {root}")
    wav_root.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    ratios = np.geomspace(0.16, 1.91, num=len(labels))
    low_hz, high_hz = sample_rate / 32, sample_rate * 3 / 32
    text_header = ["file", "speaker", "phoneme", "emotion", "condition", "split"]
    detail_header = ["file", "speaker", "phoneme", "recording", "source_client_id", "quality", "sample_rate", "bits",
                     "audio_origin", "fixture_ratio", "fixture_low_hz", "fixture_high_hz", "fixture_seed"]
    with (root / "transcript.txt").open("w", encoding="utf-8", newline="") as txt, \
         (root / "transcript.csv").open("w", encoding="utf-8", newline="") as csv_handle:
        primary = csv.writer(txt, delimiter="|", lineterminator="\n")
        details = csv.writer(csv_handle, lineterminator="\n")
        primary.writerow(text_header)
        details.writerow(detail_header)
        for speaker_index in range(speakers):
            speaker = f"synthetic-{seed}-{speaker_index:03d}"
            split = "val" if speaker_index % 5 == 1 else "test" if speaker_index % 5 == 2 else "train"
            gain = rng.uniform(0.08, 0.26)
            nuisance_hz = rng.uniform(sample_rate * 0.19, sample_rate * 0.35)
            for label_index, (label, ratio) in enumerate(zip(labels, ratios)):
                for take in range(repeats):
                    index = speaker_index * len(ratios) * repeats + label_index * repeats + take + 1
                    name = f"{index}.wav"
                    time = np.arange(round(sample_rate * rng.uniform(0.085, 0.15))) / sample_rate
                    phases = rng.uniform(0, 2 * np.pi, 3)
                    signal = gain * (
                        np.cos(2 * np.pi * low_hz * time + phases[0])
                        + ratio * np.cos(2 * np.pi * high_hz * time + phases[1])
                        + 0.12 * np.cos(2 * np.pi * nuisance_hz * time + phases[2])
                    )
                    signal += rng.normal(0.0, 0.0015, len(time))
                    pcm = np.rint(signal * 32767).astype(np.int16)
                    wavfile.write(wav_root / name, sample_rate, pcm)
                    primary.writerow([name, speaker, label, "", "synthetic-tones", split])
                    details.writerow([name, speaker, label, f"{speaker}-take-{take}", speaker, "synthetic", sample_rate, 16,
                                      "synthetic", ratio, low_hz, high_hz, seed])
    return root
