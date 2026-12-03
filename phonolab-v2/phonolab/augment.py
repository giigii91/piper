"""Deterministic acoustic perturbations derived from split-safe provenance."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import warnings
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

import numpy as np
from scipy import signal

from .dataset import Audio, Dataset, Record, SPLITS, normalize_split, pcm_digest, read_audio, resample_audio

_AUGMENTATION_VERSION = 2
_MIXTURES = {"mixture", "mix_phonemes", "mix_speakers"}
_NEGATIVES = {"silence", "noise_only", "tone", "no_voice"}
_MIXTURE_LEVELS = [-20.0, -10.0, -6.0, 6.0, 10.0, 20.0]
_DEFAULTS: dict[str, dict[str, Any]] = {
    "gain": {"db": [-10.0, 6.0]},
    "white_noise": {"snr_db": 15.0},
    "pink_noise": {"snr_db": 15.0},
    "ambient_noise": {"path": None, "snr_db": 15.0},
    "echo": {"delay_ms": 45.0, "decay": 0.4},
    "reverb": {"rt60_ms": 120.0, "wet": 0.25},
    "microphone": {"cutoff_fraction": 0.65, "taps": 33, "coefficients": None},
    "distortion": {"drive": 5.0},
    "clipping": {"level": 0.15},
    "polarity": {},
    "duration": {"factor": [0.8, 1.25]},
    "pitch": {"semitones": [-3.0, 3.0]},
    "mixture": {"relative_db": _MIXTURE_LEVELS},
    "mix_phonemes": {"relative_db": _MIXTURE_LEVELS},
    "mix_speakers": {"relative_db": _MIXTURE_LEVELS},
    "silence": {},
    "noise_only": {"level": 0.05},
    "tone": {"frequency_hz": None, "level": 0.1},
    "no_voice": {"level": 0.05, "low_fraction": 0.06, "high_fraction": 0.36},
}
_ALIASES = {"intensity": "gain", "overlap": "mixture", "clip": "clipping", "reverberation": "reverb"}


@dataclass(frozen=True)
class Augmentation:
    id: str
    base: Record
    kind: str
    seed: int
    parameters: Mapping[str, Any]
    recipe_hash: str
    other: Record | None = None

    @property
    def audio_records(self) -> tuple[Record, ...]:
        return (self.base,) if self.other is None else (self.base, self.other)

    @property
    def labels(self) -> tuple[str, ...]:
        if self.kind in _NEGATIVES:
            return ()
        return tuple(sorted({label for record in self.audio_records for label in record.labels}))

    @property
    def phoneme(self) -> str:
        return "+".join(self.labels)

    @property
    def speaker(self) -> str:
        return self.base.speaker

    @property
    def speakers(self) -> tuple[str, ...]:
        return tuple(sorted({record.speaker for record in self.audio_records}))

    @property
    def source(self) -> str:
        return self.base.source

    @property
    def sources(self) -> tuple[str, ...]:
        return tuple(sorted({source for record in self.audio_records for source in record.sources}))

    @property
    def source_aliases(self) -> tuple[str, ...]:
        return tuple(sorted({alias for record in self.audio_records for alias in record.source_aliases}))

    @property
    def origin_ids(self) -> tuple[str, ...]:
        return tuple(record.id for record in self.audio_records)

    @property
    def group(self) -> str:
        return self.base.group

    @property
    def condition(self) -> str:
        settings = self.parameters
        if self.kind in _MIXTURES:
            return f"aug:{self.kind}:{float(settings['relative_db']):+g}dB"
        if self.kind == "gain":
            return f"aug:gain:{float(settings['db']):+g}dB"
        return f"aug:{self.kind}"

    @property
    def emotion(self) -> str:
        return self.base.emotion

    @property
    def split(self) -> str:
        return self.base.split

    @property
    def synthetic(self) -> bool:
        return True

    @property
    def origin(self) -> str:
        return "synthetic"

    @property
    def origin_evidence(self) -> str:
        return f"deterministic_augmentation:{self.kind}"

    @property
    def background(self) -> bool:
        return not self.labels

    @property
    def provider(self) -> str:
        return self.base.provider

    @property
    def language(self) -> str:
        return self.base.language

    @property
    def sample_rate(self) -> int:
        return self.base.sample_rate

    @property
    def file_hash(self) -> str:
        return self.recipe_hash

    @property
    def pcm_hash(self) -> str:
        """Derived cache identity from waveform inputs, algorithm and recipe."""
        return self.recipe_hash

    @property
    def source_client_id(self) -> str:
        return self.base.source_client_id

    @property
    def metadata(self) -> dict[str, Any]:
        return {"augmentation": self.kind, "parameters": dict(self.parameters), "seed": self.seed,
                "origins": self.origin_ids, "audio_origins": tuple(record.origin for record in self.audio_records),
                "background": self.background, "recipe_hash": self.recipe_hash}

    def load(self) -> Audio:
        return _render(self)


def _expansions(spec: str | Mapping[str, Any]) -> Iterable[tuple[str, dict[str, Any]]]:
    supplied = {"kind": spec} if isinstance(spec, str) else dict(spec)
    name = str(supplied.pop("kind", "")).strip().casefold()
    name = _ALIASES.get(name, name)
    if name not in _DEFAULTS:
        raise ValueError(f"Unknown augmentation {name!r}. Available kinds: {', '.join(_DEFAULTS)}")
    if unknown := set(supplied).difference(_DEFAULTS[name]):
        raise ValueError(f"Unknown {name} parameters: {sorted(unknown)}")
    merged = {**_DEFAULTS[name], **supplied}
    options = [value if isinstance(value, (tuple, list)) and key != "coefficients" else [value]
               for key, value in merged.items()]
    if any(not choice for choice in options):
        raise ValueError(f"Augmentation {name} has an empty parameter list")
    for values in itertools.product(*options):
        parameters = dict(zip(merged, values))
        for key in parameters.keys() - {"path", "coefficients"}:
            if key == "frequency_hz" and parameters[key] is None:
                continue
            parameters[key] = float(parameters[key])
            if not math.isfinite(parameters[key]):
                raise ValueError(f"Augmentation {name} requires finite {key}")
        _validate_recipe(name, parameters)
        yield name, parameters


def _validate_recipe(kind: str, values: Mapping[str, Any]) -> None:
    for key in {"delay_ms", "rt60_ms", "drive", "level", "factor", "frequency_hz"} & values.keys():
        if values[key] is not None and values[key] <= 0:
            raise ValueError(f"Augmentation {kind} requires {key} > 0")
    for key in {"wet", "decay"} & values.keys():
        if not 0 <= values[key] <= 1:
            raise ValueError(f"Augmentation {kind} requires {key} in [0, 1]")
    if kind == "microphone":
        if values["coefficients"] is not None:
            taps = np.asarray(values["coefficients"], dtype=np.float64)
            if taps.ndim != 1 or not taps.size or not np.all(np.isfinite(taps)):
                raise ValueError("Microphone coefficients must be a nonempty finite vector")
        elif not (values["taps"].is_integer() and values["taps"] >= 3 and 0 < values["cutoff_fraction"] < 1):
            raise ValueError("Microphone FIR requires integer taps >= 3 and cutoff_fraction in (0, 1)")
    if kind == "ambient_noise" and not values["path"]:
        raise ValueError("ambient_noise requires the path to a WAV noise recording")
    if kind == "no_voice" and not 0 < values["low_fraction"] < values["high_fraction"] < 1:
        raise ValueError("no_voice requires 0 < low_fraction < high_fraction < 1 of Nyquist")


def _json_digest(value: Any) -> str:
    serialized = json.dumps(value, sort_keys=True, ensure_ascii=False,
                            separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


class _Partners:
    """Select a compatible index by inclusion-exclusion over sorted positions."""

    _PRIORITIES = {"mixture": (7, 3, 5, 1), "mix_phonemes": (3,), "mix_speakers": (5,)}

    def __init__(self, records: tuple[Record, ...]) -> None:
        self.records = records
        self.positions: dict[tuple[Any, ...], list[int]] = defaultdict(list)
        for index, record in enumerate(records):
            for channel in (0, record.channels):
                for mask in range(8):
                    key = (channel, mask, *self._key(record, mask))
                    self.positions[key].append(index)

    @staticmethod
    def _key(record: Record, mask: int) -> tuple[Any, ...]:
        fields = (record.pcm_hash, record.labels, record.speaker)
        return tuple(value for offset, value in enumerate(fields) if mask & (1 << offset))

    def select(self, record: Record, kind: str, selection_key: str) -> Record | None:
        channels = (0,) if record.channels == 1 else (1, record.channels)
        for excluded in self._PRIORITIES[kind]:
            # A mask denotes properties the partner must differ on. Counting
            # matching intersections gives the exact size of the complement.
            terms = [
                ((-1) ** mask.bit_count(), self.positions.get((channel, mask, *self._key(record, mask)), ()))
                for channel in channels for mask in range(8) if mask & excluded == mask
            ]
            total = sum(sign * len(positions) for sign, positions in terms)
            if not total:
                continue
            rank = int(selection_key[:16], 16) % total
            lower, upper = 0, len(self.records) - 1
            while lower < upper:
                midpoint = (lower + upper) // 2
                count = sum(sign * bisect_left(positions, midpoint + 1) for sign, positions in terms)
                if count <= rank:
                    lower = midpoint + 1
                else:
                    upper = midpoint
            return self.records[lower]
        return None


def plan_augmentations(
    dataset: Dataset, specs: str | Mapping[str, Any] | Iterable[str | Mapping[str, Any]], *,
    seed: int = 0, splits: Iterable[str] = SPLITS,
) -> tuple[Augmentation, ...]:
    """Plan reproducible variants. Waveforms are materialized only when requested."""
    if isinstance(specs, (str, Mapping)):
        specs = (specs,)
    pools = {split: tuple(sorted(dataset.by_split(split), key=lambda record: record.id))
             for split in dict.fromkeys(map(normalize_split, splits))}
    ambient_hashes: dict[Path, str] = {}
    partners: dict[tuple[str, bool], _Partners] = {}
    result: dict[str, Augmentation] = {}
    missing: dict[str, int] = {}
    for spec in specs:
        for kind, params in _expansions(spec):
            identity = dict(params)
            if kind == "ambient_noise":
                path = Path(params["path"]).resolve()
                if path not in ambient_hashes:
                    with path.open("rb") as handle:
                        file_hash = hashlib.file_digest(handle, "sha256").hexdigest()
                    pcm_hash = pcm_digest(read_audio(path))
                    if any(record.file_hash == file_hash or record.pcm_hash == pcm_hash for record in dataset.records):
                        raise ValueError("An ambient recording duplicates a dataset example. Use a split-safe mixture for speech.")
                    ambient_hashes[path] = file_hash
                params["path"] = str(path)
                identity["path"] = ambient_hashes[path]
            for split, pool in pools.items():
                labels_required = kind in {"mix_phonemes", "mix_speakers"}
                partner_key = split, labels_required
                if labels_required:
                    pool = tuple(record for record in pool if record.labels)
                if kind in _MIXTURES and partner_key not in partners:
                    partners[partner_key] = _Partners(pool)
                for record in pool:
                    selection = _json_digest((_AUGMENTATION_VERSION, seed, kind, identity, record.id, record.pcm_hash))
                    other = partners[partner_key].select(record, kind, selection) if kind in _MIXTURES else None
                    if other is None and kind in _MIXTURES:
                        missing[kind] = missing.get(kind, 0) + 1
                        continue
                    digest = _json_digest((selection, other.id, other.pcm_hash)) if other else selection
                    variant_id = f"{record.id}#aug-{digest[:24]}"
                    result.setdefault(variant_id, Augmentation(variant_id, record, kind, int(digest[:16], 16), params, digest, other))
    for kind, count in sorted(missing.items()):
        warnings.warn(f"{kind} skipped {count} variants without a compatible partner in the same split", RuntimeWarning, stacklevel=2)
    return tuple(result.values())


def generate_augmentations(
    dataset: Dataset, specs: str | Mapping[str, Any] | Iterable[str | Mapping[str, Any]], *,
    seed: int = 0, splits: Iterable[str] = SPLITS,
) -> Iterable[tuple[Augmentation, Audio]]:
    for variant in plan_augmentations(dataset, specs, seed=seed, splits=splits):
        yield variant, variant.load()


def read_example(example: Record | Augmentation) -> Audio:
    return example.load()


def _rms(samples: np.ndarray) -> float:
    peak = float(np.max(np.abs(samples)))
    return peak * float(np.sqrt(np.mean(np.square(samples / peak)))) if peak else 0.0


def _db(db: float) -> float:
    return 10 ** (db / 20)


def _channels(first: np.ndarray, second: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    count = max(first.shape[1], second.shape[1])
    if first.shape[1] not in (1, count) or second.shape[1] not in (1, count):
        raise ValueError("Audio channel counts must agree unless one input is mono")
    return np.broadcast_to(first, (len(first), count)), np.broadcast_to(second, (len(second), count))


def _noise(kind: str, settings: Mapping[str, Any], samples: np.ndarray, sr: int, rng: np.random.Generator) -> np.ndarray:
    if kind == "ambient_noise":
        background = resample_audio(read_audio(settings["path"]), sr).normalized()
        samples, background = _channels(samples, background)
        offset = int(rng.integers(len(background)))
        indices = (np.arange(len(samples)) + offset) % len(background)
        noise = background[indices]
    else:
        noise = rng.standard_normal(samples.shape)
        if kind == "pink_noise" and len(noise) > 1:
            spectrum = np.fft.rfft(noise, axis=0)
            spectrum[0] = 0
            spectrum[1:] /= np.sqrt(np.arange(1, len(spectrum)))[:, None]
            noise = np.fft.irfft(spectrum, n=len(samples), axis=0)
    noise_rms = _rms(noise)
    if not noise_rms:
        raise ValueError(f"{kind} produced a zero-energy noise signal")
    reference_rms = _rms(samples)
    if not reference_rms:
        return noise * (_db(-settings["snr_db"]) / noise_rms)
    return samples + noise * (reference_rms * _db(-settings["snr_db"]) / noise_rms)


def _stretch(samples: np.ndarray, sr: int, factor: float) -> np.ndarray:
    """Change duration using the phase advances of a windowed complex spectrum."""
    length = max(1, round(len(samples) * factor))
    if length == len(samples):
        return samples.copy()
    if len(samples) < 8:
        return signal.resample(samples, length, axis=0)
    n = min(len(samples), max(8, 2 ** round(math.log2(0.032 * sr))))
    n -= n % 2
    hop = max(1, n // 4)
    _, _, frames = signal.stft(samples.T, fs=sr, nperseg=n, noverlap=n - hop, axis=-1)
    steps = np.arange(0, frames.shape[-1], 1 / factor)
    indices = steps.astype(np.int64)
    fraction = steps - indices
    padded = np.pad(frames, ((0, 0), (0, 0), (0, 1)))
    current, following = padded[..., indices], padded[..., indices + 1]
    magnitude = (1 - fraction) * np.abs(current) + fraction * np.abs(following)
    expected = (2 * np.pi * hop / n) * np.arange(frames.shape[-2])[:, None]
    delta = np.angle(following) - np.angle(current) - expected
    advances = expected + (delta + np.pi) % (2 * np.pi) - np.pi
    phase = np.angle(frames[..., :1]) + np.pad(np.cumsum(advances[..., :-1], axis=-1), ((0, 0), (0, 0), (1, 0)))
    _, reconstructed = signal.istft(magnitude * np.exp(1j * phase), fs=sr, nperseg=n, noverlap=n - hop,
                                    time_axis=-1, freq_axis=-2)
    if reconstructed.shape[-1] < length:
        reconstructed = np.pad(reconstructed, ((0, 0), (0, length - reconstructed.shape[-1])))
    return reconstructed[..., :length].T


def _mix(variant: Augmentation, samples: np.ndarray, sr: int) -> np.ndarray:
    if variant.other is None or variant.other.split != variant.base.split:
        raise ValueError("Mixtures require two inputs in the same split")
    secondary = resample_audio(variant.other.load(), sr).normalized()
    first, second = _channels(samples, secondary)
    length = max(len(first), len(second))
    first = np.pad(first, ((0, length - len(first)), (0, 0)))
    second = np.pad(second, ((0, length - len(second)), (0, 0)))
    first_rms, second_rms = _rms(first), _rms(second)
    scaling = _db(variant.parameters["relative_db"])
    if first_rms and second_rms:
        scaling *= first_rms / second_rms
    return first + scaling * second


def _render(variant: Augmentation) -> Audio:
    base = variant.base.load()
    samples = base.normalized()
    sr = base.sample_rate
    rng = np.random.default_rng(variant.seed)
    kind = variant.kind
    settings = variant.parameters
    if kind == "gain":
        output = samples * _db(settings["db"])
    elif kind in {"white_noise", "pink_noise", "ambient_noise"}:
        output = _noise(kind, settings, samples, sr, rng)
    elif kind == "echo":
        delay = max(1, round(sr * settings["delay_ms"] / 1000))
        output = np.pad(samples, ((0, delay), (0, 0)))
        output[delay:] += samples * settings["decay"]
    elif kind == "reverb":
        length = max(2, round(sr * settings["rt60_ms"] / 1000))
        response = rng.standard_normal(length) * np.exp(np.linspace(0.0, math.log(0.001), length))
        response[0] = 0.0
        response *= settings["wet"] / np.linalg.norm(response)
        response[0] = 1.0
        output = signal.fftconvolve(samples, response[:, None], axes=0)
    elif kind == "microphone":
        taps = settings["coefficients"]
        if taps is None:
            taps = signal.firwin(int(settings["taps"]), settings["cutoff_fraction"])
        output = signal.lfilter(taps, [1.0], samples, axis=0)
    elif kind == "distortion":
        output = np.tanh(settings["drive"] * samples) / np.tanh(settings["drive"])
    elif kind == "clipping":
        output = np.clip(samples, -settings["level"], settings["level"])
    elif kind == "polarity":
        output = -samples
    elif kind == "duration":
        output = _stretch(samples, sr, settings["factor"])
    elif kind == "pitch":
        factor = 2 ** (settings["semitones"] / 12)
        output = signal.resample(_stretch(samples, sr, factor), len(samples), axis=0)
    elif kind in _MIXTURES:
        output = _mix(variant, samples, sr)
    elif kind == "silence":
        output = np.zeros_like(samples)
    elif kind == "noise_only":
        output = rng.standard_normal(samples.shape) * settings["level"]
    elif kind == "tone":
        frequency = settings["frequency_hz"] or min(1000.0, sr / 8)
        if frequency >= sr / 2:
            raise ValueError(f"Tone frequency {frequency:g} Hz must be below Nyquist at {sr} Hz")
        phase = rng.uniform(0, 2 * np.pi)
        tone = settings["level"] * np.sin(2 * np.pi * frequency * np.arange(len(samples)) / sr + phase)
        output = np.broadcast_to(tone[:, None], samples.shape)
    elif kind == "no_voice":
        bounds = [settings["low_fraction"], settings["high_fraction"]]
        response = signal.butter(4, bounds, btype="bandpass", output="sos")
        output = signal.sosfilt(response, rng.standard_normal(samples.shape), axis=0)
        rms = _rms(output)
        if rms:
            output *= settings["level"] / rms
    else:
        raise ValueError(f"Unknown augmentation {kind!r}")
    if base.encoding == "pcm" and base.scale == "native":
        midpoint = float(2 ** (base.bits - 1))
        output = output * midpoint
        if base.bits == 8:
            output += midpoint
    if not np.all(np.isfinite(output)):
        raise ValueError(f"Augmentation {kind} produced non-finite samples")
    output = np.array(output, dtype=np.float64, copy=True)
    output.setflags(write=False)
    return Audio(output, sr, base.encoding, base.bits,
                 original_samples=base.frames, source_rate=sr, valid_bits=base.valid_bits, scale=base.scale)
