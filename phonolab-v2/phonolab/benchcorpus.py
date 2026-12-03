"""Hard synthetic multi-speaker corpus for optimizer and separation audits.

Classes are random smooth spectral envelopes drawn from a seed. They encode no
phonetic knowledge: the same generator produces 3 or 300 classes with arbitrary
Unicode names. Speakers apply an unknown frequency warp (vocal-tract-like
scaling), pitch, spectral tilt and loudness. Conditions add noise, whisper
(noise excitation instead of harmonics), echo and two-class overlaps that carry
both labels. The ground-truth relation per class is therefore known only up to
the nuisance transformations, which is what the joint law must learn to undo.

Every result obtained on this corpus is synthetic evidence. It never stands in
for natural speech.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

CONDITIONS = ("clean", "noise", "whisper", "echo", "overlap")


@dataclass(frozen=True)
class CorpusSpec:
    classes: int = 6
    speakers: int = 18
    takes: int = 2
    sample_rate: int = 8000
    duration: float = 0.12
    conditions: tuple[str, ...] = ("clean", "noise", "whisper", "echo")
    overlap_pairs: int = 2
    warp: tuple[float, float] = (0.82, 1.22)
    pitch: tuple[float, float] = (90.0, 240.0)
    snr_db: tuple[float, float] = (8.0, 20.0)
    seed: int = 0
    labels: tuple[str, ...] | None = None
    split_fractions: tuple[float, float, float] = (0.6, 0.2, 0.2)

    def __post_init__(self):
        if self.classes < 2 or self.speakers < 3 or self.takes < 1 or self.sample_rate < 2000:
            raise ValueError("corpus needs two classes, three speakers, one take and 2 kHz")
        if set(self.conditions) - set(CONDITIONS):
            raise ValueError(f"unknown conditions {sorted(set(self.conditions) - set(CONDITIONS))}")
        if self.labels is not None and len(self.labels) != self.classes:
            raise ValueError("labels must name every class")


@dataclass
class Utterance:
    pcm: np.ndarray
    labels: tuple[str, ...]
    speaker: str
    condition: str
    split: str
    record: str
    owner: str
    metadata: dict = field(default_factory=dict)


def _envelopes(rng, count, nyquist):
    """Random smooth log-spectral envelopes, separated by a minimum distance."""
    grid = np.linspace(0.0, nyquist, 512)
    chosen = []
    attempts = 0
    while len(chosen) < count:
        attempts += 1
        peaks = int(rng.integers(2, 5))
        centers = np.sort(rng.uniform(250.0, 0.85 * nyquist, peaks))
        widths = rng.uniform(80.0, 420.0, peaks)
        gains = rng.uniform(0.35, 1.0, peaks)
        envelope = 0.03 + sum(g * np.exp(-0.5 * ((grid - c) / w) ** 2) for c, g, w in zip(centers, gains, widths))
        log_env = np.log(envelope)
        log_env -= log_env.mean()
        if all(np.sqrt(np.mean((log_env - other[1]) ** 2)) > 0.55 for other in chosen) or attempts > 400:
            chosen.append(((centers, widths, gains), log_env))
    return [item[0] for item in chosen]


def _amplitude(params, frequency):
    centers, widths, gains = params
    frequency = np.asarray(frequency, dtype=np.float64)[..., None]
    return 0.03 + np.sum(gains * np.exp(-0.5 * ((frequency - centers) / widths) ** 2), axis=-1)


def _voice(rng, params, speaker, length, rate, whisper):
    time = np.arange(length) / rate
    nyquist = rate / 2
    warp, tilt = speaker["warp"], speaker["tilt"]
    if whisper:
        noise = rng.standard_normal(length)
        spectrum = np.fft.rfft(noise)
        frequency = np.fft.rfftfreq(length, 1 / rate)
        shaped = spectrum * _amplitude(params, frequency / warp) * (np.maximum(frequency, 50) / 1000) ** tilt
        signal = np.fft.irfft(shaped, n=length)
    else:
        f0 = speaker["pitch"] * (1 + rng.uniform(-0.04, 0.04))
        vibrato = 1 + 0.01 * np.sin(2 * np.pi * rng.uniform(3, 6) * time + rng.uniform(0, 2 * np.pi))
        phase_track = 2 * np.pi * np.cumsum(f0 * vibrato) / rate
        signal = np.zeros(length)
        harmonics = int(nyquist * 0.95 // f0)
        for h in range(1, harmonics + 1):
            frequency = h * f0
            amplitude = _amplitude(params, frequency / warp) * (frequency / 1000) ** tilt
            signal += amplitude * np.sin(h * phase_track + rng.uniform(0, 2 * np.pi))
    onset = np.minimum(1.0, time / 0.01)
    signal *= onset
    return signal / (np.sqrt(np.mean(signal ** 2)) + 1e-12)


def _apply_condition(rng, signal, condition, rate, spec):
    if condition == "noise":
        snr = rng.uniform(*spec.snr_db)
        signal = signal + rng.standard_normal(len(signal)) * 10 ** (-snr / 20)
    elif condition == "echo":
        delay = int(rate * rng.uniform(0.012, 0.035))
        decay = rng.uniform(0.3, 0.6)
        echoed = signal.copy()
        echoed[delay:] += decay * signal[:-delay]
        signal = echoed
    return signal


def generate(spec: CorpusSpec | None = None) -> list[Utterance]:
    """Return utterances with speaker-disjoint TRAIN/VAL/TEST splits."""
    spec = spec or CorpusSpec()
    rng = np.random.default_rng(spec.seed)
    labels = spec.labels or tuple(f"c{index:02d}" for index in range(spec.classes))
    envelopes = _envelopes(rng, spec.classes, spec.sample_rate / 2)
    order = rng.permutation(spec.speakers)
    train_count = max(1, round(spec.speakers * spec.split_fractions[0]))
    val_count = max(1, round(spec.speakers * spec.split_fractions[1]))
    splits = {}
    for rank, index in enumerate(order):
        splits[int(index)] = "train" if rank < train_count else "val" if rank < train_count + val_count else "test"
    length = int(round(spec.duration * spec.sample_rate))
    rows = []
    for number in range(spec.speakers):
        speaker = {"warp": rng.uniform(*spec.warp), "pitch": rng.uniform(*spec.pitch),
                   "tilt": rng.uniform(-1.1, -0.2), "gain": 10 ** rng.uniform(-1.3, -0.4)}
        name = f"spk{spec.seed}-{number:03d}"
        for class_index, label in enumerate(labels):
            for take in range(spec.takes):
                owner = f"{name}/{label}/{take}"
                for condition in spec.conditions:
                    if condition == "overlap":
                        continue
                    voice = _voice(rng, envelopes[class_index], speaker, length, spec.sample_rate, condition == "whisper")
                    pcm = speaker["gain"] * _apply_condition(rng, voice, condition, spec.sample_rate, spec)
                    rows.append(Utterance(pcm, (label,), name, condition, splits[number],
                                          f"{owner}/{condition}", owner, {"warp": speaker["warp"], "pitch": speaker["pitch"]}))
        if "overlap" in spec.conditions:
            for pair in range(spec.overlap_pairs):
                first, second = rng.choice(spec.classes, 2, replace=False)
                a = _voice(rng, envelopes[first], speaker, length, spec.sample_rate, False)
                other = dict(speaker, pitch=speaker["pitch"] * rng.uniform(1.15, 1.5))
                b = _voice(rng, envelopes[second], other, length, spec.sample_rate, False)
                pcm = speaker["gain"] * (a + b) / np.sqrt(2)
                pair_labels = tuple(sorted((labels[first], labels[second])))
                owner = f"{name}/overlap/{pair}"
                rows.append(Utterance(pcm, pair_labels, name, "overlap", splits[number], owner, owner,
                                      {"warp": speaker["warp"], "pitch": speaker["pitch"]}))
    for row in rows:
        peak = np.max(np.abs(row.pcm))
        if peak >= 1.0:
            row.pcm = row.pcm * (0.98 / peak)
    return rows


def write_dataset(root, spec: CorpusSpec | None = None, *, bits: int = 16, separator: str = "+") -> Path:
    """Write the corpus in the transcript.txt / transcript.csv / wav/N.wav layout."""
    from scipy.io import wavfile

    spec = spec or CorpusSpec()
    rows = generate(spec)
    root = Path(root)
    wav_root = root / "wav"
    if (root / "transcript.txt").exists():
        raise FileExistsError(f"refusing to overwrite {root}")
    wav_root.mkdir(parents=True, exist_ok=True)
    with (root / "transcript.txt").open("w", encoding="utf-8", newline="") as txt, \
         (root / "transcript.csv").open("w", encoding="utf-8", newline="") as details:
        primary = csv.writer(txt, delimiter="|", lineterminator="\n")
        extra = csv.writer(details, lineterminator="\n")
        primary.writerow(["file", "speaker", "phoneme", "emotion", "condition", "split"])
        extra.writerow(["file", "speaker", "recording", "source_client_id", "sample_rate", "bits", "audio_origin"])
        for index, row in enumerate(rows, start=1):
            name = f"{index}.wav"
            if bits == 16:
                data = np.rint(np.clip(row.pcm, -1, 1) * 32767).astype(np.int16)
            elif bits == 32:
                data = row.pcm.astype(np.float32)
            else:
                raise ValueError("bits must be 16 (PCM) or 32 (IEEE float)")
            wavfile.write(wav_root / name, spec.sample_rate, data)
            primary.writerow([name, row.speaker, separator.join(row.labels), "", row.condition, row.split])
            extra.writerow([name, row.speaker, row.owner, row.speaker, spec.sample_rate, bits, "synthetic"])
    return root
