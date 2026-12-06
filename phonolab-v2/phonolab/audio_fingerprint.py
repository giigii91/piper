"""Content fingerprints that survive format conversions, for independence checks between corpora.

An exact PCM hash only finds byte-identical audio. The same recording converted (resampled, requantized,
gain-changed, MP3-encoded) or cut into overlapping segments has a different hash. This module computes a
sub-band energy-difference fingerprint in the spirit of Haitsma and Kalker (2002):

* the signal is resampled to 8 kHz; frames of 32 ms with a 2 ms hop and a Hann window;
* 33 logarithmically spaced bands between 250 and 3500 Hz give energies ``E[n, m]``;
* bit ``m`` of frame ``n`` is ``(E[n,m] - E[n,m+1]) - (E[n-1,m] - E[n-1,m+1]) > 0`` (32 bits per frame).

The bits depend on energy *differences*, so they are invariant to gain and robust to resampling,
quantization and perceptual coding. Low-energy frames (more than 50 dB under the record's loudest frame)
are marked weak and not used.

Matching: exact 32-bit codes of strong frames vote for a ``(record, frame offset)`` alignment; every voted
alignment is verified by the bit error rate (BER) over all overlapping strong frames. A match needs an
overlap of at least ``min_overlap_seconds`` of audio and a BER of at most ``max_ber``. Unrelated audio has
a BER near 0.5. A record whose strong frames span less than ``min_overlap_seconds`` cannot be compared
and is reported as *unverifiable*, never as independent.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import gcd

import numpy as np
from scipy.signal import resample_poly

RATE = 8000
FRAME = 256
HOP = 16
BANDS = 33
LOW_HZ, HIGH_HZ = 250.0, 3500.0
WEAK_DB = 50.0
PARAMETERS = {"rate": RATE, "frame": FRAME, "hop": HOP, "bands": BANDS, "low_hz": LOW_HZ, "high_hz": HIGH_HZ,
              "weak_db": WEAK_DB, "method": "subband-energy-difference-32bit"}
_EDGES = np.geomspace(LOW_HZ, HIGH_HZ, BANDS + 1)
_FREQS = np.fft.rfftfreq(FRAME, 1.0 / RATE)
_BAND_MATRIX = np.stack([((_FREQS >= low) & (_FREQS < high)).astype(np.float64)
                         for low, high in zip(_EDGES[:-1], _EDGES[1:])], axis=1)
_WINDOW = np.hanning(FRAME)
_WEIGHTS = (1 << np.arange(32, dtype=np.uint64)).astype(np.uint64)


def fingerprint(samples: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """``(codes uint32[n], strong bool[n])`` for a mono or multichannel float signal."""
    samples = np.asarray(samples, dtype=np.float64)
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    if rate != RATE:
        divisor = gcd(int(rate), RATE)
        samples = resample_poly(samples, RATE // divisor, int(rate) // divisor)
    if len(samples) < FRAME + HOP:
        return np.zeros(0, np.uint32), np.zeros(0, bool)
    count = 1 + (len(samples) - FRAME) // HOP
    frames = np.lib.stride_tricks.sliding_window_view(samples, FRAME)[::HOP][:count]
    power = np.abs(np.fft.rfft(frames * _WINDOW, axis=1)) ** 2
    energy = power @ _BAND_MATRIX
    difference = energy[:, :-1] - energy[:, 1:]
    bits = (difference[1:] - difference[:-1]) > 0
    codes = (bits.astype(np.uint64) @ _WEIGHTS).astype(np.uint32)
    total = energy.sum(axis=1)
    reference = float(total.max()) if total.size else 0.0
    loud = total > max(reference * 10 ** (-WEAK_DB / 10), 1e-20)
    strong = loud[1:] & loud[:-1]
    return codes, strong


def frames_for(seconds: float) -> int:
    """Number of consecutive codes whose frames cover ``seconds`` of audio."""
    return max(1, int(np.ceil((seconds * RATE - FRAME) / HOP)))


def _popcount(values: np.ndarray) -> np.ndarray:
    values = values.astype(np.uint32)
    values = values - ((values >> 1) & 0x55555555)
    values = (values & 0x33333333) + ((values >> 2) & 0x33333333)
    values = (values + (values >> 4)) & 0x0F0F0F0F
    return ((values * 0x01010101) & 0xFFFFFFFF) >> 24


@dataclass
class FingerprintSet:
    """Concatenated fingerprints of many records (``offsets[i]:offsets[i+1]`` belongs to record ``i``)."""

    codes: np.ndarray
    strong: np.ndarray
    offsets: np.ndarray

    @classmethod
    def build(cls, items: list[tuple[np.ndarray, np.ndarray]]) -> "FingerprintSet":
        lengths = np.asarray([len(codes) for codes, _ in items], dtype=np.int64)
        offsets = np.concatenate(([0], np.cumsum(lengths))).astype(np.int64)
        codes = np.concatenate([codes for codes, _ in items]) if items else np.zeros(0, np.uint32)
        strong = np.concatenate([mask for _, mask in items]) if items else np.zeros(0, bool)
        return cls(codes.astype(np.uint32), strong.astype(bool), offsets)

    def record(self, index: int) -> tuple[np.ndarray, np.ndarray]:
        lower, upper = self.offsets[index], self.offsets[index + 1]
        return self.codes[lower:upper], self.strong[lower:upper]

    def __len__(self) -> int:
        return len(self.offsets) - 1

    def save(self, path) -> None:
        np.savez_compressed(path, codes=self.codes, strong=self.strong, offsets=self.offsets)

    @classmethod
    def load(cls, path) -> "FingerprintSet":
        with np.load(path) as data:
            return cls(data["codes"], data["strong"], data["offsets"])

    def verifiable(self, min_frames: int) -> np.ndarray:
        """Records with at least ``min_frames`` strong codes (a necessary condition for any match)."""
        counts = np.add.reduceat(self.strong.astype(np.int64), self.offsets[:-1]) if len(self.codes) else None
        result = np.zeros(len(self), bool)
        if counts is not None:
            lengths = np.diff(self.offsets)
            result = (lengths > 0) & (np.where(lengths > 0, counts, 0) >= min_frames)
        return result


class FingerprintIndex:
    """Sorted strong codes of a :class:`FingerprintSet` for exact-code lookups."""

    def __init__(self, fingerprints: FingerprintSet):
        self.set = fingerprints
        positions = np.flatnonzero(fingerprints.strong & (fingerprints.codes != 0) & (fingerprints.codes != 0xFFFFFFFF))
        order = np.argsort(fingerprints.codes[positions], kind="stable")
        self.positions = positions[order]
        self.sorted_codes = fingerprints.codes[self.positions]
        self.record_of = np.searchsorted(fingerprints.offsets, self.positions, side="right") - 1

    def matches(self, codes: np.ndarray, strong: np.ndarray, *, min_frames: int, max_ber: float,
                exclude=None, max_candidates: int = 50) -> list[dict]:
        """Verified overlaps of one query fingerprint with indexed records (``exclude(record) -> bool``)."""
        if len(codes) == 0 or not len(self.sorted_codes):
            return []
        usable = np.flatnonzero(strong & (codes != 0) & (codes != 0xFFFFFFFF))
        left = np.searchsorted(self.sorted_codes, codes[usable], side="left")
        right = np.searchsorted(self.sorted_codes, codes[usable], side="right")
        hits = right - left
        if not hits.sum():
            return []
        query_frames = np.repeat(usable, hits)
        starts = np.repeat(left, hits)
        within = np.arange(hits.sum()) - np.repeat(np.cumsum(hits) - hits, hits)
        positions = self.positions[starts + within]
        records = self.record_of[starts + within]
        local = positions - self.set.offsets[records]
        shift = local - query_frames  # indexed frame = query frame + shift
        votes: dict[tuple[int, int], int] = {}
        for record, delta in zip(records.tolist(), shift.tolist()):
            if exclude is not None and exclude(record):
                continue
            votes[(record, delta)] = votes.get((record, delta), 0) + 1
        found = {}
        for (record, delta), _ in sorted(votes.items(), key=lambda item: -item[1])[:max_candidates]:
            for candidate in (delta - 1, delta, delta + 1):
                result = self._verify(codes, strong, record, candidate, min_frames)
                if result and result["ber"] <= max_ber:
                    best = found.get(record)
                    if best is None or result["ber"] < best["ber"]:
                        found[record] = result
        return sorted(found.values(), key=lambda item: item["ber"])

    def _verify(self, codes, strong, record, delta, min_frames):
        other_codes, other_strong = self.set.record(record)
        lower = max(0, -delta)
        upper = min(len(codes), len(other_codes) - delta)
        if upper - lower < min_frames:
            return None
        mask = strong[lower:upper] & other_strong[lower + delta:upper + delta]
        frames = int(mask.sum())
        if frames < min_frames:
            return None
        errors = _popcount(codes[lower:upper][mask] ^ other_codes[lower + delta:upper + delta][mask])
        return {"record": record, "shift_frames": delta, "overlap_frames": frames,
                "overlap_seconds": (frames * HOP + FRAME) / RATE, "ber": float(errors.sum()) / (32.0 * frames)}
