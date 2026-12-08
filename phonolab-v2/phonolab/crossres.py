"""Cross-resolution evidence of stage C (revision C5): when does a longer window demonstrate that a
point of a shorter resolution is a mixture?

Why a new rule
--------------
Up to revision C4 a point was ``UNRESOLVED`` as soon as a longer resolution showed two clean peaks inside
the point's main lobe (counted over every longer frame within half a hop) or a merged peak of the longer
tracker. Several peaks of a long window are not two components: a glide (frequency modulation) spreads
over many reassigned peaks of a 128 / 240 ms window, amplitude modulation produces sidebands, a vibrato
produces Bessel lines, two successive components (one ends, the other starts) both fall inside the long
window, and two neighbouring frames repeat the same component (counted twice). The C4 rule flagged every
point of a vibrato or an AM tone and most points of a fast glide (``tests/test_stage_c5.py``).

The rule (lobe residual seen by the longer window)
--------------------------------------------------
A clean peak of the shorter resolution ``S`` claims that the content of its main lobe, in its frame, is
*one* sinusoid with the measured frequency, chirp rate, amplitude and phase. Its *lobe residual* is the
part of the measured complex coefficients of the lobe that this sinusoid does not produce:

    E_n(k) = X_n(k) - S_n(k),   k inside the main lobe of a clean peak of frame n (0 elsewhere),

``S_n`` the transform, with the same window, of the measured sinusoids of frame ``n``. Overlap-adding the
residuals of every frame (the inverse STFT, :class:`LobeResidual`) gives a signal ``r(t)``: what the clean
lobes of ``S`` contain beyond their single-sinusoid description. Content that ``S`` did not measure as a
clean peak (flagged peaks, bins outside every clean lobe) is *not* in ``r``: it is not part of any clean
measurement, so it can neither confirm nor contradict one. Modulations that ``S`` follows from frame to
frame (glides, vibrato, slow AM) are in the sinusoids, not in ``r``; a second component inside a clean lobe
is in ``r``.

For a point ``p`` (frequency ``f_p``, window centre ``c_p``) and a longer resolution ``L``, the longer
frame whose centre is nearest to ``c_p`` (within half of its hop; one frame only: the same component in two
neighbouring frames is never counted twice) is examined:

* ``Q``: clean peaks of that frame (:func:`phonolab.tracking.evidence_mask`) within ``S``'s main-lobe
  half width of ``f_p``. ``|Q| = 0``: ``NONE``; ``|Q| = 1``: ``SINGLE`` (no second component shown).
* ``|Q| >= 2``: ``R_q``, the transform of ``r`` with the longer window at the bin of each peak. A peak is
  *explained* when ``R_q`` is not detectable: at least ``snr_db`` under the observed coefficient ``X_q``,
  or under ``snr_db`` above the frame floor (the residual would not pass the peak criterion itself). All
  explained: ``EXPLAINED`` -- the longer window's peaks are the spectral picture of modulations, sidelobes
  or successive components that ``S`` measured.
* an unexplained peak: the reassigned time of its residual ``t_R`` (energy centroid of ``r`` seen at that
  bin). Outside ``p``'s window (``|t_R - c_p| > S / 2``): ``ELSEWHERE`` (unexplained content exists, but
  not while ``p`` is measured). Inside, and ``p``'s frame has another clean peak whose lobe also covers the
  frequency: ``AMBIGUOUS`` (the residual cannot be attributed to ``p``). Otherwise ``MIXTURE``: ``L`` shows,
  inside ``p``'s lobe and window, a component that ``p``'s sinusoid does not describe -> ``UNRESOLVED``.
* ``CROSSING``: the longer tracker merged two of its tracks inside ``p``'s lobe and the same track of ``S``
  was a demonstrated ``MIXTURE`` within one longer window before ``p`` -> ``AMBIGUOUS``.

``MIXTURE`` sets ``UNRESOLVED``; ``AMBIGUOUS`` and ``CROSSING`` set ``AMBIGUOUS`` (not clean: neither one
component nor a mixture is demonstrated); ``NONE``, ``SINGLE``, ``EXPLAINED``, ``ELSEWHERE`` leave the
point's own flags unchanged. The status found with every longer resolution is kept, packed in ``cross``
(:func:`unpack`): the local measurement, its local reliability and each resolution's evidence stay
separate (local flags: ``flags & ~CROSS_FLAGS``).

The same code serves the offline analysis (:func:`phonolab.tracking.cross_resolution_evidence`) and the
causal engine (:mod:`phonolab.causal`), which feeds the frames in time order and waits until the residual
of the longer window is complete. Nothing imposes a periodicity, a fundamental frequency or formants.
"""

from __future__ import annotations

import bisect

import numpy as np

from functools import lru_cache

from .measurement import AMBIGUOUS, LOBE_HALF_WIDTH, UNRESOLVED, cosine_window_response

NONE, SINGLE, EXPLAINED, ELSEWHERE, UNCERTAIN, CROSSING, MIXTURE, MODULATION = range(8)
STATUS_NAMES = ("none", "single", "explained", "elsewhere", "ambiguous", "crossing", "mixture", "modulation")
BITS = 3
CROSS_FLAGS = UNRESOLVED | AMBIGUOUS


def pack(statuses) -> int:
    """Statuses found with the longer resolutions (nearest first) in one integer."""
    word = 0
    for position, status in enumerate(statuses):
        word |= int(status) << (BITS * position)
    return word


def unpack(word: int, count: int) -> list[int]:
    return [(int(word) >> (BITS * position)) & ((1 << BITS) - 1) for position in range(count)]


def combined(statuses) -> int:
    """The decisive status (``MIXTURE`` > ``CROSSING`` > ``AMBIGUOUS`` > the others)."""
    statuses = list(statuses)
    for status in (MIXTURE, CROSSING, UNCERTAIN):
        if status in statuses:
            return status
    return max(statuses, default=NONE)


def flag_of(status: int) -> int:
    if status == MIXTURE:
        return UNRESOLVED
    if status in (CROSSING, UNCERTAIN):
        return AMBIGUOUS
    return 0


def tolerance(observed: np.ndarray, floor: float, snr_db: float) -> np.ndarray:
    """Largest undetectable residual: ``snr_db`` under the observed coefficient, or under ``snr_db`` above
    the floor (a residual must itself pass the peak criterion to count as content)."""
    margin = 10 ** (snr_db / 20)
    return np.maximum(np.abs(observed) / margin, np.sqrt(max(float(floor), 0.0)) * margin)


def sinusoid_frame(size: int, offset_to_centre: int, rate: int, frequency, chirp, amplitude, phase) -> np.ndarray:
    """Samples of the measured sinusoids over one frame (``tau`` = 0 at the window centre)."""
    if not len(frequency):
        return np.zeros(size)
    tau = (np.arange(size) - offset_to_centre) / rate
    argument = (np.asarray(phase)[:, None] + 2 * np.pi * np.asarray(frequency)[:, None] * tau[None, :]
                + np.pi * np.asarray(chirp)[:, None] * tau[None, :] ** 2)
    return np.asarray(amplitude) @ np.cos(argument)


def line_fit(window: np.ndarray, spectrum: np.ndarray, rate: int, frequency, chirp, amplitude, phase, bins,
             floor: float, snr_db: float, lobe_bins: int) -> np.ndarray:
    """Per peak of one frame: does the window's response to the frame's measured sinusoids (all peaks
    jointly: frequency at the centre, chirp, amplitude, phase) explain the coefficients of the peak's main
    lobe, the residual energy staying under the tolerance energy (:func:`tolerance`, the same ``snr_db``)?
    A maximum that is the interference pattern of several lines the window does not separate has a lobe the
    response of one sinusoid does not reproduce (analysis by synthesis at that resolution)."""
    bins = np.asarray(bins, dtype=np.int64)
    if not len(bins):
        return np.zeros(0, dtype=bool)
    size = len(window)
    spectrum = np.asarray(spectrum, dtype=np.complex128)
    model = np.fft.rfft(np.asarray(window, dtype=np.float64)
                        * sinusoid_frame(size, size // 2, rate, frequency, chirp, amplitude, phase))
    out = np.zeros(len(bins), dtype=bool)
    for position, column in enumerate(bins):
        lobe = slice(max(0, int(column) - lobe_bins), int(column) + lobe_bins + 1)
        error = float(np.sum(np.abs(spectrum[lobe] - model[lobe]) ** 2))
        allowed = float(np.sum(tolerance(spectrum[lobe], floor, snr_db) ** 2))
        out[position] = error <= allowed
    return out


class LobeResidual:
    """Overlap-added lobe residual ``r(t)`` of one resolution (see the module documentation).

    Frames arrive in time order (``add_frame``); a sample is final once no later frame overlaps it
    (``final_to``). ``trim`` forgets samples before a sample (bounded memory)."""

    def __init__(self, spec, sample_rate: int, window: np.ndarray):
        self.spec, self.rate = spec, sample_rate
        self.size, self.hop = spec.size, spec.hop
        self.window = np.asarray(window, dtype=np.float64)
        self.squared = self.window ** 2
        self.centre = spec.size // 2               # sample of the frame that is the window centre
        self.bin_hz = sample_rate / spec.size
        self.lobe_hz = LOBE_HALF_WIDTH[spec.window] * self.bin_hz
        self.lobe_bins = int(LOBE_HALF_WIDTH[spec.window])
        self.numerator = np.zeros(0)
        self.content = np.zeros(0)                 # overlap-added clean-lobe coefficients (what the peaks claim)
        self.denominator = np.zeros(0)
        self.base = None                           # absolute sample of numerator[0]
        self.final_to = None                       # samples before it are final
        self.frame_centres: list[int] = []
        self.frame_peaks: list[np.ndarray] = []    # frequencies of each frame's clean peaks

    def _reserve(self, stop: int) -> None:
        need = stop - self.base
        if need > len(self.numerator):
            capacity = max(need, 2 * len(self.numerator), 4 * self.size)
            for name in ("numerator", "content", "denominator"):
                grown = np.zeros(capacity)
                old = getattr(self, name)
                grown[:len(old)] = old
                setattr(self, name, grown)

    def add_frame(self, start: int, spectrum: np.ndarray, frequency, chirp, amplitude, phase, bins,
                  measured=None) -> None:
        """One frame (first sample ``start``): its complex coefficients and its clean peaks (frequency at
        the window centre, chirp rate or 0, amplitude, phase at the centre, bin; ``measured``: the peaks'
        reassigned frequencies, as the track points carry them)."""
        start = int(start)
        if self.base is None:
            self.base = start
            self.final_to = start
        if start < self.final_to:
            raise ValueError("LobeResidual frames must arrive in time order")
        self._reserve(start + self.size)
        bins = np.asarray(bins, dtype=np.int64)
        lo = start - self.base
        self.denominator[lo:lo + self.size] += self.squared
        if len(bins):
            mask = np.zeros(len(spectrum), dtype=bool)
            for column in bins:
                mask[max(0, column - self.lobe_bins):column + self.lobe_bins + 1] = True
            model = np.fft.rfft(self.window * sinusoid_frame(self.size, self.centre, self.rate, frequency, chirp,
                                                             amplitude, phase))
            lobes = np.where(mask, np.asarray(spectrum, dtype=np.complex128), 0.0)
            self.numerator[lo:lo + self.size] += self.window * np.fft.irfft(lobes - np.where(mask, model, 0.0), n=self.size)
            self.content[lo:lo + self.size] += self.window * np.fft.irfft(lobes, n=self.size)
        self.frame_centres.append(start + self.centre)
        self.frame_peaks.append(np.asarray(frequency if measured is None else measured, dtype=np.float64))
        self.final_to = start

    def segment(self, start: int, size: int, which: str = "numerator") -> np.ndarray:
        """``r`` (``which="numerator"``) or the clean-lobe content (``"content"``) over
        ``[start, start + size)`` (0 where no frame overlaps)."""
        out = np.zeros(size)
        if self.base is None:
            return out
        first, last = max(start, self.base), min(start + size, self.base + len(self.numerator))
        if last > first:
            num = getattr(self, which)[first - self.base:last - self.base]
            den = self.denominator[first - self.base:last - self.base]
            with np.errstate(invalid="ignore", divide="ignore"):
                out[first - start:last - start] = np.where(den > 0, num / np.where(den > 0, den, 1.0), 0.0)
        return out

    def peaks_near(self, centre: int, tolerance_samples: int) -> np.ndarray:
        """Clean peak frequencies of the frame whose centre is nearest ``centre``."""
        if not self.frame_centres:
            return np.zeros(0)
        k = bisect.bisect_left(self.frame_centres, centre)
        best = min((j for j in (k - 1, k) if 0 <= j < len(self.frame_centres)),
                   key=lambda j: (abs(self.frame_centres[j] - centre), j))
        if abs(self.frame_centres[best] - centre) > tolerance_samples:
            return np.zeros(0)
        return self.frame_peaks[best]

    def trim(self, before: int) -> None:
        if self.base is None:
            return
        drop = min(before, self.final_to) - self.base
        if drop > 0:
            self.numerator = self.numerator[drop:]
            self.content = self.content[drop:]
            self.denominator = self.denominator[drop:]
            self.base += drop
        cut = bisect.bisect_left(self.frame_centres, before - self.size)
        if cut:
            del self.frame_centres[:cut], self.frame_peaks[:cut]


@lru_cache(maxsize=None)
def resolution_bins(window: str) -> float:
    """Two-component resolution of a window, in bins: the full width of its main lobe at -6 dB
    (half amplitude). Two equal stationary components closer than this sum to a single maximum (no dip
    between them); a maximum with a neighbour closer than this is the interference pattern of lines the
    window does not separate, not a resolved line (Harris 1978, "6.0-dB bandwidth")."""
    size = 4096
    low, high = 0.0, LOBE_HALF_WIDTH[window]
    peak = abs(cosine_window_response(window, size, size, 0.0))
    for _ in range(60):                                     # bisection on |W(nu)| = |W(0)| / 2 in the main lobe
        middle = (low + high) / 2
        if abs(cosine_window_response(window, size, size, middle)) > peak / 2:
            low = middle
        else:
            high = middle
    return 2 * (low + high) / 2


class LongFrame:
    """What one frame of a longer resolution contributes as evidence: its clean peaks with their
    complex coefficients, its floor and the merged peaks of its tracker."""

    __slots__ = ("centre", "start", "frequency", "bins", "value", "floor", "merged", "lobe_hz", "bin_hz", "size",
                 "chirp", "time", "persistent", "clean", "resolve_hz", "_single")

    def __init__(self, centre, start, frequency, bins, value, floor, merged, lobe_hz, bin_hz, size, chirp, time,
                 earlier=None, clean=None, resolve_hz=None, single=None):
        self.centre, self.start = int(centre), int(start)
        frequency = np.asarray(frequency, dtype=np.float64)
        self.clean = np.ones(len(frequency), dtype=bool) if clean is None else np.asarray(clean, dtype=bool)
        # a peak is a persistent line when the frame half a window earlier (past only: the same rule offline
        # and causal) has a clean peak within one bin of it
        earlier = np.zeros(0) if earlier is None else np.asarray(earlier, dtype=np.float64)
        self.persistent = (np.asarray([bool(np.any(np.abs(earlier - value) <= bin_hz)) for value in frequency], dtype=bool)
                           if len(earlier) else np.zeros(len(frequency), dtype=bool))
        self.size = int(size)
        self.chirp = np.asarray(chirp, dtype=np.float64)      # measured chirp rate (Hz/s; NaN: none measured)
        self.time = np.asarray(time, dtype=np.float64)        # reassigned time (samples)
        self.lobe_hz = float(lobe_hz)                         # main-lobe half width of the longer window
        # two-component resolution of the longer window (-6 dB main-lobe width; default: the lobe half width)
        self.resolve_hz = float(lobe_hz if resolve_hz is None else resolve_hz)
        # the lobe of each peak is the response of the measured sinusoids (:func:`line_fit`; default: yes).
        # ``single`` may be a function computing it: evaluated once, when a decision first needs it
        self._single = np.ones(len(frequency), dtype=bool) if single is None else single
        self.bin_hz = float(bin_hz)
        self.frequency = np.asarray(frequency, dtype=np.float64)
        self.bins = np.asarray(bins, dtype=np.int64)
        self.value = np.asarray(value, dtype=np.complex128)
        self.floor = float(floor)
        self.merged = np.asarray(merged, dtype=np.float64)


    @property
    def single(self) -> np.ndarray:
        if callable(self._single):
            self._single = np.asarray(self._single(), dtype=bool)
        return self._single


def residual_spectra(residual: LobeResidual, frame: LongFrame, window: np.ndarray) -> tuple[np.ndarray, ...]:
    """Transforms, with the longer window over the longer frame, of ``r``, of ``n * w * r`` (for the
    reassigned time of the residual) and of the clean-lobe content."""
    segment = residual.segment(frame.start, len(window)) * window
    content = residual.segment(frame.start, len(window), "content") * window
    return np.fft.rfft(segment), np.fft.rfft(np.arange(len(window)) * segment), np.fft.rfft(content)


def stationary_lines(frame: LongFrame, near: np.ndarray, frequency: float, centre: int, support: float,
                     others: np.ndarray, rate: int, lobe_hz: float) -> tuple[int | None, dict]:
    """Second path: lines the longer window resolves as *stationary* inside the point's lobe: present, within
    one bin, in the longer frame half a window earlier (a glide's ripple peaks move with the glide), no
    measured chirp sweeping more than one bin over the window, energy centred within the point's window,
    resolved: no other maximum of the longer frame closer than the window's two-component resolution
    (:func:`resolution_bins`), and a line: its lobe is the window's response to the measured sinusoids
    (:func:`line_fit`).

    * a line within the longer main lobe of another peak of the shorter frame is *represented* there;
    * ``MODULATION`` when the lines are placed symmetrically (within one longer bin) around one of them,
      mirrors falling outside the point's lobe excepted: a carrier with side lines (amplitude modulation,
      periodic frequency modulation) is one modulated component;
    * ``MIXTURE`` when at least two lines remain that are not represented, or one besides the point's own
      line, and the pattern is not symmetric: the longer window shows stationary components that the
      point's window superposes (e.g. a beating pair that the shorter window follows as amplitude
      modulation, or a second weaker component next to the point's line);
    * ``None`` otherwise (fewer than two stationary lines, or a maximum inside the point's lobe that is not
      a stationary line: this path says nothing)."""
    duration = frame.size / rate
    chirp = frame.chirp[near]
    steady = frame.persistent[near] & ((~np.isfinite(chirp)) | (np.abs(chirp) * duration <= frame.bin_hz))
    steady &= np.abs(frame.time[near] - centre) <= support
    # resolved: maxima closer than the -6 dB width are the interference pattern of lines the longer window
    # does not separate (e.g. the 6 Hz Bessel lines of a vibrato at 240 ms), not stationary lines
    for position, row in enumerate(near):
        gap = np.abs(np.delete(frame.frequency, row) - frame.frequency[row])
        if len(gap) and gap.min() < frame.resolve_hz:
            steady[position] = False
    steady &= frame.single[near]
    lines = frame.frequency[near][steady]
    if len(lines) < 2:
        return None, {}
    if not np.all(steady):
        # the longer frame shows, inside the point's lobe, maxima that are not stationary lines (moving,
        # unresolved or interference maxima): stationary lines do not explain that content, this path
        # says nothing (the lobe residual decides)
        return None, {"lines": lines.tolist(), "not_lines": int(np.sum(~steady))}
    own = np.flatnonzero(np.abs(lines - frequency) <= frame.lobe_hz)
    own = int(own[np.argmin(np.abs(lines[own] - frequency))]) if len(own) else None
    represented = np.asarray([len(others) > 0 and bool(np.any(np.abs(others - line) <= frame.lobe_hz)) for line in lines])
    free = [k for k in range(len(lines)) if k != own and not represented[k]]
    detail = {"lines": lines.tolist(), "own_line": own, "unrepresented": len(free)}
    if not free or (own is None and len(free) < 2):
        return None, detail
    index = np.arange(len(lines))
    for middle in range(len(lines)):
        mirrors = 2 * lines[middle] - lines
        ok, pairs = True, 0
        for k in range(len(lines)):
            if k == middle:
                continue
            if np.any((np.abs(lines - mirrors[k]) <= frame.bin_hz) & (index != k) & (index != middle)):
                pairs += 1
                continue
            if abs(mirrors[k] - frequency) > lobe_hz:      # the mirror lies outside the point's lobe
                continue
            ok = False
            break
        if ok and pairs:                                    # at least one verified mirror pair
            detail["symmetric_about"] = float(lines[middle])
            return MODULATION, detail
    return MIXTURE, detail


def classify(residual: LobeResidual, frame: LongFrame, frequency: float, centre: int, snr_db: float,
             window: np.ndarray, spectra: dict | None = None, key=None, short_hop: int = 1,
             if_tolerance_bins: float = 0.05) -> tuple[int, dict]:
    """Status of one point (``frequency`` Hz, window centre ``centre`` samples) of the resolution of
    ``residual`` against one longer frame. ``spectra``/``key``: memo of :func:`residual_spectra`.
    ``if_tolerance_bins``: the frequency-consistency tolerance of a measurement (bins of the shorter
    resolution) -- how close the point must be to the centre of a modulation pattern to measure it."""
    on_centre = if_tolerance_bins * residual.bin_hz
    near = np.flatnonzero(np.abs(frame.frequency - frequency) <= residual.lobe_hz)
    if len(near) == 0:
        return NONE, {}
    if len(near) == 1:
        return SINGLE, {}
    if spectra is not None and key in spectra:
        transformed, weighted, content = spectra[key]
    else:
        transformed, weighted, content = residual_spectra(residual, frame, window)
        if spectra is not None:
            spectra[key] = (transformed, weighted, content)
    others = residual.peaks_near(centre, max(1, short_hop // 2))
    if len(others):                      # the peak of the point itself is the one nearest its frequency
        others = np.delete(others, int(np.argmin(np.abs(others - frequency))))
    lines, line_detail = stationary_lines(frame, near, frequency, centre, residual.size / 2, others, residual.rate,
                                          residual.lobe_hz)
    status, detail = _residual_status(residual, frame, near, transformed, weighted, content, frequency, centre,
                                      snr_db, others, on_centre)
    detail.update(line_detail)
    if lines == MIXTURE and status != MIXTURE:
        detail["path"] = "stationary_lines"
        return MIXTURE, detail
    if status == MIXTURE:
        detail["path"] = "lobe_residual"
        return MIXTURE, detail
    if status == UNCERTAIN:
        return UNCERTAIN, detail
    if lines == MODULATION:
        # a modulated component: the point measures it when its frequency is the centre of the pattern.
        # Off centre, the point lies between resolved lines: if its window's sinusoid explains the lobe
        # (it follows the envelope) the data do not decide between one modulated component and a
        # superposition of the resolved lines (e.g. neighbouring harmonics) -> ambiguous; otherwise mixture
        if abs(detail["symmetric_about"] - frequency) <= on_centre:
            return (MODULATION if status in (EXPLAINED, ELSEWHERE, MODULATION) else status), detail
        detail["path"] = "stationary_lines_off_centre"
        return (UNCERTAIN if status == EXPLAINED else MIXTURE), detail
    return status, detail


def _residual_status(residual: LobeResidual, frame: LongFrame, near, transformed, weighted, content, frequency,
                     centre, snr_db, others, on_centre) -> tuple[int, dict]:
    columns = frame.bins[near]
    values = transformed[columns]
    # the residual is compared with what the clean lobes claim at the same bin (the same frames enter both)
    unexplained = np.abs(values) > tolerance(content[columns], frame.floor, snr_db)
    detail = {"peaks": int(len(near)), "unexplained": int(unexplained.sum())}
    if not unexplained.any():
        return EXPLAINED, detail
    rows = np.flatnonzero(unexplained)
    with np.errstate(invalid="ignore", divide="ignore"):
        when = frame.start + (weighted[columns[rows]] / values[rows]).real
    inside = np.abs(when - centre) <= residual.size / 2
    detail["residual_time"] = when.tolist()
    if not inside.any():
        return ELSEWHERE, detail
    offsets = frame.frequency[near] - frequency
    # the point's own component at the longer resolution: the peak nearest its frequency, within the
    # longer main lobe; every other peak is a distinct line of the longer window
    nearest = int(np.argmin(np.abs(offsets)))
    carrier = nearest if abs(offsets[nearest]) <= frame.lobe_hz else None
    distinct = np.asarray([row for row in rows[inside] if row != carrier], dtype=np.int64)
    if not len(distinct):
        # the residual lies at the point's own line. With another peak of the shorter resolution inside the
        # point's main lobe, both resolutions show two components there (MIXTURE); with one whose lobe only
        # overlaps, the residual may be that neighbour's leakage (AMBIGUOUS); otherwise the point's own
        # component changes within the window (amplitude, phase): not a second component.
        gap = np.abs(others - frequency) if len(others) else np.zeros(0)
        if np.any(gap <= residual.lobe_hz):
            detail["neighbour_inside_lobe"] = True
            return MIXTURE, detail
        if np.any(gap <= 2 * residual.lobe_hz):
            detail["neighbour_lobe_overlap"] = True
            return UNCERTAIN, detail
        return MODULATION, detail
    if carrier is not None and abs(offsets[carrier]) <= on_centre:
        # lines placed symmetrically (within one bin of the longer window) around the carrier line, the
        # point measuring the carrier: the spectrum of a modulation faster than this window follows -- the
        # same signal as a carrier with two side components; mirror lines must be peaks other than the carrier
        lines = frame.frequency[near] - frame.frequency[near][carrier]
        mirrored = [np.any((np.abs(lines + lines[row]) <= frame.bin_hz) & (np.arange(len(lines)) != carrier)
                           & (np.arange(len(lines)) != row)) for row in distinct]
        if all(mirrored):
            detail["symmetric"] = True
            return MODULATION, detail
    attributable = [not np.any(np.abs(others - frame.frequency[near][row]) <= residual.lobe_hz) for row in distinct]
    detail["distinct"] = distinct.tolist()
    return (MIXTURE if any(attributable) else UNCERTAIN), detail


def crossing(frame: LongFrame, frequency: float, lobe_hz: float) -> bool:
    """The longer tracker merged two of its tracks inside the point's main lobe."""
    return bool(len(frame.merged) and np.any(np.abs(frame.merged - frequency) <= lobe_hz))
