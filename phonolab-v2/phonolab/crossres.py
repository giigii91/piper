"""Cross-resolution evidence of stage C (revision C7): what does a longer window demonstrate about a
point of a shorter resolution?

Local quality and multiresolution evidence are separate
-------------------------------------------------------
A track point carries two independent descriptions (C7):

* ``flags``: the quality of the *local* measurement at its own resolution (:mod:`phonolab.measurement`);
  a point with ``flags == 0`` is a valid local measurement and stays usable for research (fits, relations,
  stage D), whatever the longer windows show;
* ``cross_flags`` (``UNRESOLVED`` / ``AMBIGUOUS``) and ``cross`` (the status found with every longer
  resolution, :func:`unpack`): whether the point is *confirmed* as one individual physical component. A
  locally valid point with ``cross_flags != 0`` is a measurement of the content of its lobe, not a confirmed
  single component.

The lobe residual
-----------------
A locally valid peak of the shorter resolution ``S`` claims that the content of its main lobe, in its
frame, is *one* sinusoid with the measured frequency, chirp rate, amplitude and phase. Its *lobe residual*
is the part of the measured coefficients of the lobe that this sinusoid does not produce:

    E_n(k) = X_n(k) - S_n(k),   k inside the main lobe of a locally valid peak of frame n (0 elsewhere).

Overlap-adding the residuals of every frame gives ``r(t)`` (:class:`LobeResidual`): what the valid lobes of
``S`` contain beyond their single-sinusoid descriptions. Modulations that ``S`` follows from frame to frame
(glides, vibrato, slow amplitude modulation) are in the sinusoids, not in ``r``. The synthesis uses the
measured chirp rate, or ``c = 0`` where the chirp model did not predict the coefficients better than the
stationary model (or the window is too short to see it): the data selected that model for the frame; it is
never taken as evidence that the component is stationary.

Statuses of a point against the nearest frame of a longer resolution ``L``
-------------------------------------------------------------------------
``Q`` = the evidence peaks of that frame within ``S``'s lobe half width of the point; ``LongFrame.clean``
says which of them are valid local measurements of ``L`` (no INTERFERENCE / TRUNCATED / ... flag).

* ``UNAVAILABLE``: no frame of ``L`` at the same window centre (not checked); ``NONE``: ``|Q| = 0``;
  ``SINGLE``: ``|Q| = 1``.
* ``EXPLAINED``: the residual seen by ``L`` at every peak of ``Q`` is undetectable (:func:`tolerance`);
  ``ELSEWHERE``: the unexplained residual lies outside the point's window (reassigned time of the residual).
* Unexplained residual inside the point's window:

  - only at peaks that ``L`` did not measure validly -> ``AMBIGUOUS`` (an unreliable peak is never decisive);
  - another locally valid peak of ``S``'s frame inside the point's lobe -> ``MIXTURE``: *both* resolutions
    show two components inside the point's lobe and window, and the residual shows that the point's sinusoid
    does not describe it (``UNRESOLVED``);
  - at the point's own line only -> ``OWN_LINE``: the point's own component changes within the longer window
    (amplitude, phase, modulation beyond the linear model); a second component at the same line is not
    resolvable by ``L``: nothing is demonstrated against one component;
  - at distinct valid lines that another peak of ``S`` may account for -> ``AMBIGUOUS``;
  - at distinct valid lines attributable to the point -> ``ALTERNATIVES``: the same samples are several
    lines at the scale of ``L`` and one modulated component at the scale of ``S``. Symmetric lines do *not*
    demonstrate a modulation and asymmetric lines do *not* demonstrate several components (simultaneous
    amplitude and frequency modulation gives asymmetric side lines; a sum of lines is a modulated
    component): both interpretations are kept (``AMBIGUOUS``, detail ``interpretations``).

* Stationary lines: ``L`` resolves at least two lines inside the point's lobe that no other peak of ``S``
  represents, each a valid local measurement, resolved (no other maximum closer than the -6 dB width), the
  window's response to the measured sinusoids (:func:`line_fit`) and *stationary over the whole interval*:
  present within one bin in every frame of ``L`` whose centre lies in the half window before (no gap, the
  interval observed from its start), least-squares sweep over the window under one bin, and -- when a chirp
  rate was measured -- a chirp sweep under one bin. A missing chirp estimate is not evidence of
  stationarity: the interval test decides. Such lines -> ``ALTERNATIVES`` as well (a beating pair that ``S``
  follows as amplitude modulation is the same signal).
* ``CROSSING``: the longer tracker merged two of its tracks inside the point's lobe and the same track was
  ``MIXTURE`` / ``ALTERNATIVES`` within one longer window before -> ``AMBIGUOUS``.

``MIXTURE`` sets ``UNRESOLVED``; ``AMBIGUOUS``-type statuses (``ambiguous``, ``crossing``, ``alternatives``)
set ``AMBIGUOUS``; the others set nothing. Both go to ``cross_flags``, never to the local ``flags``.

The same code serves the offline analysis (:func:`phonolab.tracking.cross_resolution_evidence`) and the
causal engine (:mod:`phonolab.causal`), which feeds the frames in time order, keeps the longer frames of the
last half window for the interval test and waits until the residual of the longer window is complete.
Nothing imposes a periodicity, a fundamental frequency or formants.
"""

from __future__ import annotations

import bisect

import numpy as np

from functools import lru_cache

from .measurement import AMBIGUOUS, LOBE_HALF_WIDTH, UNRESOLVED, cosine_window_response

(NONE, SINGLE, EXPLAINED, ELSEWHERE, UNCERTAIN, CROSSING, MIXTURE, ALTERNATIVES, OWN_LINE,
 UNAVAILABLE) = range(10)
STATUS_NAMES = ("none", "single", "explained", "elsewhere", "ambiguous", "crossing", "mixture", "alternatives",
                "own_line", "unavailable")
BITS = 4
#: the physical interpretations an ``ALTERNATIVES`` point keeps (the signal does not decide between them)
INTERPRETATIONS = ("one_modulated_component", "several_components")
#: decisive order of the statuses of one point over its longer resolutions
_PRIORITY = (MIXTURE, CROSSING, UNCERTAIN, ALTERNATIVES)


#: AC-18 (L13): statuses per stored 64-bit word. 15 x 4 bits = 60 bits: every status at every one of these
#: positions fits a non-negative ``int64``. Up to 15 longer resolutions (16 in all) the stored column holds one
#: word per point, exactly as before L13; beyond, one row of :func:`words_needed` words per point.
WORD_POSITIONS = 15
_WORD_BITS = BITS * WORD_POSITIONS
_WORD_MASK = (1 << _WORD_BITS) - 1
_STATUS_MASK = (1 << BITS) - 1


def pack(statuses) -> int:
    """Statuses found with the longer resolutions (nearest first) in one (unbounded Python) integer. A status
    outside ``[0, 2**BITS)`` would overwrite its neighbour: it is refused (AC-18)."""
    word = 0
    for position, status in enumerate(statuses):
        value = int(status)
        if value != status or not 0 <= value <= _STATUS_MASK:
            raise ValueError(f"cross-resolution status {status!r} at position {position} is not in [0, {_STATUS_MASK}]")
        word |= value << (BITS * position)
    return word


def unpack(word: int, count: int) -> list[int]:
    return [(int(word) >> (BITS * position)) & _STATUS_MASK for position in range(count)]


def words_needed(positions: int) -> int:
    """Stored 64-bit words per point for ``positions`` longer resolutions (AC-18)."""
    return max(1, -(-int(positions) // WORD_POSITIONS))


def to_words(packed, positions: int) -> np.ndarray:
    """AC-18 (L13): exact ``int64`` storage of the packed statuses of ``positions`` longer resolutions -- shape
    ``(points,)`` up to :data:`WORD_POSITIONS` positions (the representation before L13), else
    ``(points, words_needed(positions))`` with word ``j`` holding positions ``[15 j, 15 j + 15)``. Every stored
    word lies in ``[0, 2**60)``: no conversion can overflow, wrap or round it. A word with a status beyond
    ``positions``, or negative, is refused."""
    values = from_words(packed) if isinstance(packed, np.ndarray) else [int(value) for value in packed]
    positions = int(positions)
    if positions < 0:
        raise ValueError("positions must be >= 0")
    for value in values:
        if value < 0 or value >> (BITS * positions):
            raise ValueError(f"packed statuses {value} do not fit {positions} positions of {BITS} bits")
    chunks = words_needed(positions)
    if chunks == 1:
        return np.asarray(values, dtype=np.int64)
    return np.asarray([[(value >> (_WORD_BITS * j)) & _WORD_MASK for j in range(chunks)] for value in values],
                      dtype=np.int64).reshape(len(values), chunks)


def from_words(stored) -> list[int]:
    """Packed statuses (Python integers, :func:`unpack`) of a stored column of :func:`to_words` -- one word per
    point (also every column written before L13) or one row of words per point. Floating-point storage (which
    rounds the low statuses) is refused."""
    array = np.asarray(stored)
    if array.size == 0:
        return []
    if array.dtype.kind == "O":
        values = [int(value) for value in array.reshape(-1)] if array.ndim == 1 else None
        if values is None:
            raise ValueError("an object column of packed statuses must be one-dimensional")
        if any(value < 0 for value in values):
            raise ValueError("negative packed statuses")
        return values
    if array.dtype.kind not in "iu":
        raise ValueError(f"packed statuses stored as {array.dtype} lose bits: integer storage is required")
    if (array < 0).any():
        raise ValueError("negative packed statuses (a wrapped 64-bit word)")
    if array.ndim == 1:
        return [int(value) for value in array]
    if array.ndim != 2 or (array > _WORD_MASK).any():
        raise ValueError("stored words of packed statuses must be (points,) or (points, words) of 60-bit words")
    return [sum(int(word) << (_WORD_BITS * j) for j, word in enumerate(row)) for row in array]


def combined(statuses) -> int:
    """The decisive status (``MIXTURE`` > ``CROSSING`` > ``AMBIGUOUS`` > ``ALTERNATIVES`` > the others);
    ``UNAVAILABLE`` only when no longer resolution could check the point."""
    statuses = list(statuses)
    for status in _PRIORITY:
        if status in statuses:
            return status
    checked = [status for status in statuses if status != UNAVAILABLE]
    if checked:
        return max(checked)
    return UNAVAILABLE if statuses else NONE


def flag_of(status: int) -> int:
    """The multiresolution flag (``cross_flags``) of a decisive status."""
    if status == MIXTURE:
        return UNRESOLVED
    if status in (CROSSING, UNCERTAIN, ALTERNATIVES):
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
    """What one frame of a longer resolution contributes as evidence: its evidence peaks with their complex
    coefficients and local validity (``clean``), its floor, the merged peaks of its tracker and access to the
    frames of the half window before it (``history``, for the interval stationarity test)."""

    __slots__ = ("centre", "start", "frequency", "bins", "value", "floor", "merged", "lobe_hz", "bin_hz", "size",
                 "hop", "chirp", "time", "clean", "resolve_hz", "_single", "_history", "_stationary")

    def __init__(self, centre, start, frequency, bins, value, floor, merged, lobe_hz, bin_hz, size, chirp, time,
                 hop=1, history=None, clean=None, resolve_hz=None, single=None):
        self.centre, self.start = int(centre), int(start)
        frequency = np.asarray(frequency, dtype=np.float64)
        #: valid local measurements of the longer resolution (flags == 0); the other evidence peaks show
        #: content but are never decisive evidence of a mixture
        self.clean = np.ones(len(frequency), dtype=bool) if clean is None else np.asarray(clean, dtype=bool)
        self.size, self.hop = int(size), max(1, int(hop))
        self.chirp = np.asarray(chirp, dtype=np.float64)      # measured chirp rate (Hz/s; NaN: none measured)
        self.time = np.asarray(time, dtype=np.float64)        # reassigned time (samples)
        self.lobe_hz = float(lobe_hz)                         # main-lobe half width of the longer window
        # two-component resolution of the longer window (-6 dB main-lobe width; default: the lobe half width)
        self.resolve_hz = float(lobe_hz if resolve_hz is None else resolve_hz)
        # the lobe of each peak is the response of the measured sinusoids (:func:`line_fit`; default: yes).
        # ``single`` may be a function computing it: evaluated once, when a decision first needs it
        self._single = np.ones(len(frequency), dtype=bool) if single is None else single
        # ``history()``: the frames of this resolution whose centres lie in [centre - size // 2, centre),
        # oldest first (past only: the same rule offline and causal); None: no history (not stationary)
        self._history = history
        self._stationary: dict[int, bool] = {}
        self.bin_hz = float(bin_hz)
        self.frequency = frequency
        self.bins = np.asarray(bins, dtype=np.int64)
        self.value = np.asarray(value, dtype=np.complex128)
        self.floor = float(floor)
        self.merged = np.asarray(merged, dtype=np.float64)

    @property
    def single(self) -> np.ndarray:
        if callable(self._single):
            self._single = np.asarray(self._single(), dtype=bool)
        return self._single

    def stationary(self, rows) -> np.ndarray:
        """Interval stationarity of the peaks ``rows`` (evaluated once per peak, when a decision needs it)."""
        out = np.zeros(len(rows), dtype=bool)
        for position, row in enumerate(np.asarray(rows, dtype=np.int64).tolist()):
            if row not in self._stationary:
                self._stationary[row] = self._interval_stationary(row)
            out[position] = self._stationary[row]
        return out

    def _interval_stationary(self, row: int) -> bool:
        """A stationary line over the whole interval: a valid measurement here; when a chirp rate was
        measured, its sweep over the window is under one bin; and in *every* frame whose centre lies in the
        half window before (the interval observed from its start, no frame missing) a valid peak within one
        bin of this frequency, the least-squares frequency slope over all those frames sweeping less than
        one bin over the window. A missing chirp estimate counts for nothing: only the frames decide."""
        if not self.clean[row]:
            return False
        frequency = float(self.frequency[row])
        chirp = float(self.chirp[row]) if row < len(self.chirp) else float("nan")
        rate = self.bin_hz * self.size
        if np.isfinite(chirp) and abs(chirp) * self.size / rate > self.bin_hz:
            return False
        frames = self._history() if callable(self._history) else None
        if not frames:
            return False
        first = self.centre - self.size // 2
        times, values = [float(self.centre)], [frequency]
        previous = self.centre
        for frame in reversed(frames):                     # newest first: a gap ends the interval early
            if frame.centre < first:
                break
            if previous - frame.centre > self.hop:         # a missing frame: the interval is not observed
                return False
            valid = frame.frequency[frame.clean]
            if not len(valid):
                return False
            nearest = float(valid[np.argmin(np.abs(valid - frequency))])
            if abs(nearest - frequency) > self.bin_hz:
                return False
            times.append(float(frame.centre))
            values.append(nearest)
            previous = frame.centre
        if previous - first > self.hop:                    # the interval is not observed from its start
            return False
        t = np.asarray(times) - np.mean(times)
        v = np.asarray(values)
        spread = float(np.sum(t * t))
        slope = float(np.sum(t * (v - v.mean())) / spread) if spread > 0 else 0.0     # Hz per sample
        return abs(slope) * self.size <= self.bin_hz


def residual_spectra(residual: LobeResidual, frame: LongFrame, window: np.ndarray) -> tuple[np.ndarray, ...]:
    """Transforms, with the longer window over the longer frame, of ``r``, of ``n * w * r`` (for the
    reassigned time of the residual) and of the clean-lobe content."""
    segment = residual.segment(frame.start, len(window)) * window
    content = residual.segment(frame.start, len(window), "content") * window
    return np.fft.rfft(segment), np.fft.rfft(np.arange(len(window)) * segment), np.fft.rfft(content)


def stationary_lines(frame: LongFrame, near: np.ndarray, frequency: float, others: np.ndarray,
                     lobe_hz: float) -> tuple[bool, dict]:
    """Does the longer window resolve, inside the point's lobe, at least two stationary lines that no other
    peak of the shorter frame represents? Lines: valid local measurements of the longer resolution,
    resolved (no other maximum of the longer frame closer than the window's two-component resolution,
    :func:`resolution_bins`), stationary over the whole interval (:meth:`LongFrame.stationary`) and a line
    (its lobe is the window's response to the measured sinusoids, :func:`line_fit`). Any maximum inside the
    lobe that is not such a line: this path says nothing (the lobe residual decides). The symmetry of the
    lines is reported (``pattern``) but decides nothing (see the module documentation)."""
    steady = frame.clean[near].copy()
    # resolved: maxima closer than the -6 dB width are the interference pattern of lines the longer window
    # does not separate (e.g. the 6 Hz Bessel lines of a vibrato at 240 ms), not stationary lines
    for position, row in enumerate(near):
        gap = np.abs(np.delete(frame.frequency, row) - frame.frequency[row])
        if len(gap) and gap.min() < frame.resolve_hz:
            steady[position] = False
    if np.count_nonzero(steady) < 2 or not np.all(steady):
        return False, ({"not_lines": int(np.sum(~steady))} if np.count_nonzero(steady) >= 2 else {})
    steady &= frame.stationary(near)
    if np.count_nonzero(steady) < 2 or not np.all(steady):
        return False, {"not_stationary": int(np.sum(~steady))}
    steady &= frame.single[near]
    lines = frame.frequency[near][steady]
    if len(lines) < 2 or not np.all(steady):
        return False, {"lines": lines.tolist(), "not_lines": int(np.sum(~steady))}
    own = np.flatnonzero(np.abs(lines - frequency) <= frame.lobe_hz)
    own = int(own[np.argmin(np.abs(lines[own] - frequency))]) if len(own) else None
    represented = np.asarray([len(others) > 0 and bool(np.any(np.abs(others - line) <= frame.lobe_hz)) for line in lines])
    free = [k for k in range(len(lines)) if k != own and not represented[k]]
    detail = {"lines": lines.tolist(), "own_line": own, "unrepresented": len(free)}
    if not free or (own is None and len(free) < 2):
        return False, detail
    detail["pattern"] = "symmetric" if _symmetric(lines, frequency, frame.bin_hz, lobe_hz) else "asymmetric"
    return True, detail


def _symmetric(lines: np.ndarray, frequency: float, bin_hz: float, lobe_hz: float) -> bool:
    """Lines placed symmetrically (within one bin) around one of them (mirrors outside the point's lobe
    excepted). Descriptive only: symmetry does not demonstrate a modulation."""
    index = np.arange(len(lines))
    for middle in range(len(lines)):
        mirrors = 2 * lines[middle] - lines
        ok, pairs = True, 0
        for k in range(len(lines)):
            if k == middle:
                continue
            if np.any((np.abs(lines - mirrors[k]) <= bin_hz) & (index != k) & (index != middle)):
                pairs += 1
                continue
            if abs(mirrors[k] - frequency) > lobe_hz:
                continue
            ok = False
            break
        if ok and pairs:
            return True
    return False


def classify(residual: LobeResidual, frame: LongFrame, frequency: float, centre: int, snr_db: float,
             window: np.ndarray, spectra: dict | None = None, key=None, short_hop: int = 1) -> tuple[int, dict]:
    """Status of one point (``frequency`` Hz, window centre ``centre`` samples) of the resolution of
    ``residual`` against one longer frame (see the module documentation). ``spectra``/``key``: memo of
    :func:`residual_spectra`."""
    near = np.flatnonzero(np.abs(frame.frequency - frequency) <= residual.lobe_hz)
    if len(near) == 0:
        return NONE, {}
    if len(near) == 1:
        return SINGLE, {"valid": bool(frame.clean[near[0]])}
    if spectra is not None and key in spectra:
        transformed, weighted, content = spectra[key]
    else:
        transformed, weighted, content = residual_spectra(residual, frame, window)
        if spectra is not None:
            spectra[key] = (transformed, weighted, content)
    # identity: the point's own peak is the peak of its frame at its frequency; the others are the other
    # locally valid components the shorter resolution measured in the same frame
    others = residual.peaks_near(centre, max(1, short_hop // 2))
    if len(others):
        others = np.delete(others, int(np.argmin(np.abs(others - frequency))))
    status, detail = _residual_status(residual, frame, near, transformed, weighted, content, frequency, centre,
                                      snr_db, others)
    if status in (MIXTURE, UNCERTAIN):
        return status, detail
    lines, line_detail = stationary_lines(frame, near, frequency, others, residual.lobe_hz)
    detail.update(line_detail)
    if lines:
        # several stationary lines at the longer scale, one (modulated) component at this scale: the same
        # samples; the data do not decide
        detail["path"] = "stationary_lines"
        detail["interpretations"] = list(INTERPRETATIONS)
        return ALTERNATIVES, detail
    return status, detail


def _residual_status(residual: LobeResidual, frame: LongFrame, near, transformed, weighted, content, frequency,
                     centre, snr_db, others) -> tuple[int, dict]:
    columns = frame.bins[near]
    values = transformed[columns]
    # spectral residual: compared with what the valid lobes claim at the same bin (the same frames enter both)
    unexplained = np.abs(values) > tolerance(content[columns], frame.floor, snr_db)
    detail = {"peaks": int(len(near)), "unexplained": int(unexplained.sum())}
    if not unexplained.any():
        return EXPLAINED, detail
    rows = np.flatnonzero(unexplained)
    # temporal localization: reassigned time (energy centroid) of the residual seen at each bin
    with np.errstate(invalid="ignore", divide="ignore"):
        when = frame.start + (weighted[columns[rows]] / values[rows]).real
    inside = np.abs(when - centre) <= residual.size / 2
    detail["residual_time"] = when.tolist()
    if not inside.any():
        return ELSEWHERE, detail
    rows = rows[inside]
    reliable = frame.clean[near][rows]
    detail["unreliable_peaks"] = int(np.sum(~reliable))
    if not reliable.any():
        # only peaks the longer resolution did not measure validly: content is shown, nothing is demonstrated
        detail["path"] = "unreliable_long_peaks"
        return UNCERTAIN, detail
    rows = rows[reliable]
    gap = np.abs(others - frequency) if len(others) else np.zeros(0)
    if np.any(gap <= residual.lobe_hz):
        # both resolutions show two components inside the point's lobe and window, and the point's sinusoid
        # does not describe the lobe: a mixture
        detail["neighbour_inside_lobe"] = True
        detail["path"] = "lobe_residual"
        return MIXTURE, detail
    offsets = frame.frequency[near] - frequency
    # the point's own component at the longer resolution: the peak nearest its frequency, within the
    # longer main lobe; every other peak is a distinct line of the longer window
    nearest = int(np.argmin(np.abs(offsets)))
    carrier = nearest if abs(offsets[nearest]) <= frame.lobe_hz else None
    distinct = np.asarray([row for row in rows if row != carrier], dtype=np.int64)
    if not len(distinct):
        if np.any(gap <= 2 * residual.lobe_hz):
            # the residual at the point's line may be the leakage of a neighbour whose lobe overlaps
            detail["neighbour_lobe_overlap"] = True
            return UNCERTAIN, detail
        return OWN_LINE, detail
    attributable = [not np.any(np.abs(others - frame.frequency[near][row]) <= residual.lobe_hz) for row in distinct]
    detail["distinct"] = distinct.tolist()
    if not any(attributable):
        return UNCERTAIN, detail
    lines = frame.frequency[near]
    detail["pattern"] = "symmetric" if _symmetric(lines[np.concatenate(([carrier] if carrier is not None else [], distinct)).astype(np.int64)],
                                                  frequency, frame.bin_hz, residual.lobe_hz) else "asymmetric"
    detail["interpretations"] = list(INTERPRETATIONS)
    detail["path"] = "lobe_residual"
    return ALTERNATIVES, detail


def crossing(frame: LongFrame, frequency: float, lobe_hz: float) -> bool:
    """The longer tracker merged two of its tracks inside the point's main lobe."""
    return bool(len(frame.merged) and np.any(np.abs(frame.merged - frequency) <= lobe_hz))
