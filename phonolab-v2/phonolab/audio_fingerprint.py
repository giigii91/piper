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

Matching (L08: ST-06, ST-17, ST-26):

* only *comparable* codes take part: strong frames whose code is neither 0 nor 0xFFFFFFFF. Those two codes
  mean that every band difference moved the same way (an exactly stationary frame gives 0); they say nothing
  about the content and the index never held them. A record with fewer than ``min_frames`` comparable codes
  is *unverifiable* (empty fingerprint, no strong frame, only incomparable codes, too few), never independent;
  the counts per record come from differences of prefix sums, so empty records anywhere are counted exactly;
* candidates: comparable codes of the query, exact and at Hamming distance 1 (the 32 one-bit neighbours),
  vote for a ``(record, frame offset)`` alignment. A known limit: an overlap in which every compared frame
  differs in two bits or more gives no candidate and is not detected;
* at most ``max_candidates`` alignments (highest votes first) are verified per query. When more exist the
  search is reported *incomplete* (``complete = False``), never as the absence of an overlap;
* verification is local: windows of ``min_frames`` consecutive frames, all comparable in both records, are
  accepted when their BER is at most ``max_ber``; consecutive accepted windows form a region, whose edge
  frames are dropped while they alone exceed ``max_ber``. The region is reported with its frame and time
  positions in both records. A short shared fragment is no longer diluted by the rest of
  the alignment. Unrelated audio has a BER near 0.5;
* chance alarms and uninformative content: the best window of every region (lowest BER) is compared with
  every window of the other record at offsets at least ``CONTROL_STEP = FRAME / HOP + 1`` frames away from
  the alignment (frames that far apart share no sample). These windows are the null of the claim "this query
  window is at this offset of the other record": the reused copy is not there. A region is evidence of reuse
  only if its best window agrees strictly better than every null window; a null window as good or better
  (repetitive content such as a stationary tone, or two signals similar everywhere) makes it *inconclusive*,
  together with every region that shares query frames with it or that aligns the same query frames at an
  offset at least ``CONTROL_STEP`` frames away. An inconclusive record is reported unverified for that
  comparison. When the other record is too short for any null window, the region is kept with
  ``control_windows = 0`` (the earlier whole-alignment criterion, without the control). No further threshold
  is involved; the control does not bound the rate of chance agreements over many records (each pair is
  controlled on its own).

A region spans ``start = first * HOP`` to ``end = (last + 1) * HOP + FRAME`` samples at 8 kHz (code ``n``
compares frames ``n`` and ``n + 1``). Codes that straddle the edge of a shared fragment are partly shared, so
region edges are known to about one frame (32 ms) plus one hop.
"""

from __future__ import annotations

from collections import defaultdict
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


#: Codes that carry no information about the content (see the module docstring); never compared.
INCOMPARABLE_CODES = (0, 0xFFFFFFFF)
_BITS = (1 << np.arange(32, dtype=np.uint64)).astype(np.uint32)
#: Smallest offset of a null window from the alignment: frames ``CONTROL_STEP`` hops apart share no sample.
CONTROL_STEP = FRAME // HOP + 1


def comparable(codes: np.ndarray, strong: np.ndarray) -> np.ndarray:
    """Strong frames with an informative code (not 0 nor 0xFFFFFFFF)."""
    codes = np.asarray(codes)
    return np.asarray(strong, bool) & (codes != INCOMPARABLE_CODES[0]) & (codes != INCOMPARABLE_CODES[1])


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

    def _per_record(self, mask: np.ndarray) -> np.ndarray:
        """ST-06: per-record sums from differences of prefix sums (exact with empty records anywhere)."""
        prefix = np.concatenate(([0], np.cumsum(np.asarray(mask, np.int64))))
        offsets = np.asarray(self.offsets, np.int64)
        return prefix[offsets[1:]] - prefix[offsets[:-1]]

    def comparable_counts(self) -> np.ndarray:
        """Comparable strong codes per record."""
        return self._per_record(comparable(self.codes, self.strong))

    def verifiable(self, min_frames: int) -> np.ndarray:
        """Records with at least ``min_frames`` comparable strong codes (a necessary condition for any match)."""
        return self.comparable_counts() >= min_frames

    def unverifiable_reasons(self, min_frames: int) -> list:
        """Per record: ``None`` when verifiable, otherwise why it cannot be compared."""
        lengths = np.diff(np.asarray(self.offsets, np.int64))
        strong = self._per_record(self.strong)
        usable = self.comparable_counts()
        reasons = []
        for length, loud, count in zip(lengths.tolist(), strong.tolist(), usable.tolist()):
            reasons.append(None if count >= min_frames else "empty_fingerprint" if length == 0 else
                           "no_strong_frames" if loud == 0 else "only_incomparable_codes" if count == 0 else
                           "too_few_comparable_frames")
        return reasons


class FingerprintIndex:
    """Sorted comparable codes of a :class:`FingerprintSet` for exact and one-bit-neighbour lookups."""

    def __init__(self, fingerprints: FingerprintSet):
        self.set = fingerprints
        positions = np.flatnonzero(comparable(fingerprints.codes, fingerprints.strong))
        order = np.argsort(fingerprints.codes[positions], kind="stable")
        self.positions = positions[order]
        self.sorted_codes = fingerprints.codes[self.positions]
        self.record_of = np.searchsorted(fingerprints.offsets, self.positions, side="right") - 1

    def matches(self, codes: np.ndarray, strong: np.ndarray, *, min_frames: int, max_ber: float,
                exclude=None, max_candidates: int = 50) -> list[dict]:
        """Verified overlaps of one query fingerprint (see :meth:`search` for completeness and controls)."""
        return self.search(codes, strong, min_frames=min_frames, max_ber=max_ber, exclude=exclude,
                           max_candidates=max_candidates)["matches"]

    def search(self, codes: np.ndarray, strong: np.ndarray, *, min_frames: int, max_ber: float,
               exclude=None, max_candidates: int = 50) -> dict:
        """Local overlaps of one query fingerprint with the indexed records (``exclude(record) -> bool``).

        Returns ``matches`` (one per record: its accepted region with the lowest BER, then the longest), ``inconclusive``
        (records whose regions were all matched as well by a null window of the pair), ``candidates`` / ``verified`` / ``complete`` (the search
        budget) and the number of windows of the control."""
        if max_candidates < 1 or min_frames < 1:
            raise ValueError("max_candidates and min_frames must be positive")
        codes = np.asarray(codes, np.uint32)
        strong = np.asarray(strong, bool)
        result = {"matches": [], "inconclusive": [], "candidates": 0, "verified": 0, "complete": True,
                  "query_comparable_frames": int(comparable(codes, strong).sum())}
        usable = np.flatnonzero(comparable(codes, strong))
        if not len(usable) or not len(self.sorted_codes):
            return result
        variants = np.concatenate((codes[usable][:, None], codes[usable][:, None] ^ _BITS[None, :]), axis=1)
        query_frames = np.repeat(usable, variants.shape[1])
        variants = variants.ravel()
        left = np.searchsorted(self.sorted_codes, variants, side="left")
        right = np.searchsorted(self.sorted_codes, variants, side="right")
        hits = right - left
        if not hits.sum():
            return result
        frames = np.repeat(query_frames, hits)
        within = np.arange(hits.sum()) - np.repeat(np.cumsum(hits) - hits, hits)
        slots = np.repeat(left, hits) + within
        records = self.record_of[slots]
        shifts = (self.positions[slots] - self.set.offsets[records]) - frames  # indexed frame = query frame + shift
        if exclude is not None:
            unique = np.unique(records)
            banned = {int(record) for record in unique.tolist() if exclude(int(record))}
            if banned:
                keep = ~np.isin(records, np.fromiter(banned, np.int64))
                records, shifts = records[keep], shifts[keep]
        if not len(records):
            return result
        pairs, votes = np.unique(np.stack((records, shifts), axis=1), axis=0, return_counts=True)
        order = np.lexsort((pairs[:, 1], pairs[:, 0], -votes))  # most votes first, then record and shift
        result["candidates"] = int(len(pairs))
        chosen = pairs[order[:max_candidates]]
        result["verified"] = int(len(chosen))
        result["complete"] = len(pairs) <= max_candidates
        offsets = defaultdict(set)
        for record, delta in chosen.tolist():
            offsets[record].update((delta - 1, delta, delta + 1))
        control_windows = control_alarms = 0
        for record in sorted(offsets):
            other_codes, other_strong = self.set.record(record)
            found = []
            for delta in sorted(offsets[record]):
                regions, _ = _regions(codes, strong, other_codes, other_strong, delta, min_frames, max_ber)
                for region in regions:
                    region.update(record=record, shift_frames=delta,
                                  **_control(codes, other_codes, other_strong, delta, region, min_frames))
                    control_windows += region["control_windows"]
                    control_alarms += region["control_alarms"]
                    found.append(region)
            # the same query frames aligned at offsets that share no sample also identify nothing
            bad = [region for region in found if region["control_alarms"]]
            for one in found:
                for other in found:
                    if abs(one["shift_frames"] - other["shift_frames"]) >= CONTROL_STEP and _overlaps(one, other):
                        bad.append(one)
            good = [region for region in found if not any(_overlaps(region, item) for item in bad)]
            if good:
                result["matches"].append(min(good, key=lambda item: (item["ber"], -item["overlap_frames"])))
            elif found:
                result["inconclusive"].append(record)
        result["matches"].sort(key=lambda item: (item["ber"], item["record"]))
        result["control_windows"], result["control_alarms"] = control_windows, control_alarms
        return result


def _overlaps(one: dict, other: dict) -> bool:
    return one["query_frames"][0] <= other["query_frames"][1] and other["query_frames"][0] <= one["query_frames"][1]


def _window_errors(piece, codes, usable) -> np.ndarray:
    """Bit errors of ``piece`` against every window of ``codes``; -1 where a window is not fully comparable."""
    width = len(piece)
    if len(codes) < width:
        return np.zeros(0, np.int64)
    windows = np.lib.stride_tricks.sliding_window_view(codes, width)
    errors = _popcount(windows ^ piece[None, :]).astype(np.int64).sum(axis=1)
    full = np.lib.stride_tricks.sliding_window_view(usable, width).all(axis=1)
    return np.where(full, errors, -1)


def _control(codes, other_codes, other_strong, delta, region, min_frames) -> dict:
    """Null of one region: its best query window against the other record at offsets at least ``CONTROL_STEP``
    frames from the alignment (see the module docstring)."""
    first, last = region["query_frames"]
    aligned = _popcount(codes[first:last + 1] ^ other_codes[first + delta:last + delta + 1]).astype(np.int64)
    sums = np.concatenate(([0], np.cumsum(aligned)))
    start = first + int(np.argmin(sums[min_frames:] - sums[:-min_frames]))
    piece = codes[start:start + min_frames]
    best = int(_popcount(piece ^ other_codes[start + delta:start + delta + min_frames]).sum())
    errors = _window_errors(piece, other_codes, comparable(other_codes, other_strong))
    far = np.abs(np.arange(len(errors)) - (start + delta)) >= CONTROL_STEP
    null = errors[far & (errors >= 0)]
    return {"best_window_ber": best / (32.0 * min_frames), "control_windows": int(len(null)),
            "control_alarms": int((null <= best).sum()),
            "control_min_ber": float(null.min()) / (32.0 * min_frames) if len(null) else None}


def _regions(codes, strong, other_codes, other_strong, delta, min_frames, max_ber):
    """Accepted regions of one alignment and ``(windows tested, windows accepted)``.

    A window is ``min_frames`` consecutive query frames, all comparable in both records, with a BER of at most
    ``max_ber``; consecutive accepted windows form one region."""
    lower = max(0, -delta)
    upper = min(len(codes), len(other_codes) - delta)
    if upper - lower < min_frames:
        return [], (0, 0)
    joint = comparable(codes[lower:upper], strong[lower:upper]) & comparable(other_codes[lower + delta:upper + delta],
                                                                             other_strong[lower + delta:upper + delta])
    errors = np.where(joint, _popcount(codes[lower:upper] ^ other_codes[lower + delta:upper + delta]), 0).astype(np.int64)
    error_sum = np.concatenate(([0], np.cumsum(errors)))
    joint_sum = np.concatenate(([0], np.cumsum(joint.astype(np.int64))))
    width = min_frames
    full = (joint_sum[width:] - joint_sum[:-width]) == width
    window_errors = error_sum[width:] - error_sum[:-width]
    accepted = full & (window_errors <= max_ber * 32.0 * width)
    tested, passed = int(full.sum()), int(accepted.sum())
    regions = []
    if passed:
        starts = np.flatnonzero(accepted)
        breaks = np.flatnonzero(np.diff(starts) > 1)
        for first, last in zip(np.concatenate(([0], breaks + 1)), np.concatenate((breaks, [len(starts) - 1]))):
            begin, end = int(starts[first]), int(starts[last]) + width - 1  # frame range in the overlap
            # edge frames that alone exceed the threshold are unrelated frames admitted by a window: trimmed
            while errors[begin] > max_ber * 32.0:
                begin += 1
            while errors[end] > max_ber * 32.0:
                end -= 1
            frames = end - begin + 1
            if frames < width:  # what remains is shorter than the minimum overlap: no region
                continue
            ber = float(error_sum[end + 1] - error_sum[begin]) / (32.0 * frames)
            query = (lower + begin, lower + end)
            regions.append({"overlap_frames": frames, "overlap_seconds": (frames * HOP + FRAME) / RATE, "ber": ber,
                            "query_frames": query, "other_frames": (query[0] + delta, query[1] + delta),
                            "query_seconds": _span(query), "other_seconds": _span((query[0] + delta, query[1] + delta))})
    return regions, (tested, passed)


def _span(frames: tuple[int, int]) -> tuple[float, float]:
    """Audio covered by codes ``frames[0]..frames[1]`` (code n compares frames n and n + 1)."""
    return frames[0] * HOP / RATE, ((frames[1] + 1) * HOP + FRAME) / RATE
