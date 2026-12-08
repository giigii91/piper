"""Etapa C5: dovezile între rezoluții (UNRESOLVED / AMBIGUOUS) pe semnale cu adevăr cunoscut.

Regula C4 marca un punct UNRESOLVED de îndată ce o rezoluție mai lungă arăta două vârfuri curate în lobul
lui: o glisare, un vibrato, o modulație de amplitudine sau un salt de fază -- o singură componentă -- își
pierdeau punctele. C5 (``phonolab.crossres``) cere o dovadă: reziduul de lob al rezoluției scurte
(analiză prin sinteză) sau linii staționare rezolvate de fereastra lungă care nu sunt ale punctului."""

from __future__ import annotations

import numpy as np
import pytest

from phonolab import crossres
from phonolab.causal import StreamAnalyzer, assemble, compare_descriptions, describe_causal
from phonolab.measurement import AMBIGUOUS, LOBE_HALF_WIDTH, UNRESOLVED, MeasureConfig, analyze, cosine_window_response
from phonolab.tracking import describe

RATE = 16000
DURATION = 0.6
CONFIG = MeasureConfig(resolutions_s=(0.016, 0.064, 0.24))


def _t():
    return np.arange(int(DURATION * RATE)) / RATE


def _tone(f, a=0.3, phase=0.0):
    return a * np.cos(2 * np.pi * f * _t() + phase)


def _chirp(f0, f1, a=0.3):
    t = _t()
    rate = (f1 - f0) / DURATION
    return a * np.cos(2 * np.pi * (f0 * t + 0.5 * rate * t ** 2))


def _gated(f, t0, t1, a=0.3, ramp=0.005):
    t = _t()
    return a * np.clip(np.minimum(t - t0, t1 - t) / ramp, 0, 1) * np.cos(2 * np.pi * f * t)


def single_components() -> dict:
    """One physical component each (several with variable frequency, amplitude or phase)."""
    t = _t()
    return {
        "stationary": _tone(1000),
        "glide 1333 Hz/s": _chirp(800, 1600),
        "glide 6667 Hz/s": _chirp(500, 4500),
        "vibrato 1200 +- 80 Hz at 6 Hz": 0.3 * np.cos(2 * np.pi * 1200 * t + 80 / 6 * np.sin(2 * np.pi * 6 * t)),
        "nonlinear glide": 0.3 * np.cos(2 * np.pi * (1500 * t + 1500 * t ** 2 - 1000 * t ** 3 / DURATION)),
        "AM 20 Hz depth 0.8": 0.3 * (1 + 0.8 * np.cos(2 * np.pi * 20 * t)) * np.cos(2 * np.pi * 1000 * t),
        "phase jump pi/2": 0.3 * np.cos(2 * np.pi * 1000 * t + np.where(t < 0.3, 0.0, np.pi / 2)),
        "successive 1000 -> 1060 Hz": _gated(1000, 0.0, 0.28) + _gated(1060, 0.32, DURATION),
    }


def mixtures() -> dict:
    """Two simultaneous stationary components (separation in Hz) and the shortest window that resolves them."""
    return {"30 Hz": (_tone(1000) + _tone(1030, 0.25), 0.24),
            "80 Hz": (_tone(1000) + _tone(1080, 0.25), 0.064),
            "150 Hz": (_tone(1000) + _tone(1150, 0.25), 0.064),
            "equal beat 60 Hz": (_tone(1000) + _tone(1060), 0.064)}


def _counts(description: dict, size: int, lo: float = 0.07, hi: float = DURATION - 0.07) -> dict:
    """Interior points of one resolution: clean / UNRESOLVED / AMBIGUOUS."""
    out = {"clean": 0, "unresolved": 0, "ambiguous": 0, "points": 0}
    for result in description["resolutions"]:
        if result["size"] != size:
            continue
        for track in result["tracks"]:
            arrays = track["arrays"]
            inside = (arrays["frame_time"] > lo) & (arrays["frame_time"] < hi)
            flags = arrays["flags"][inside]
            out["points"] += int(inside.sum())
            out["clean"] += int(np.sum(flags == 0))
            out["unresolved"] += int(np.sum((flags & UNRESOLVED) != 0))
            out["ambiguous"] += int(np.sum((flags & AMBIGUOUS) != 0))
    return out


# ------------------------------------------------------------------------------------------ the rule

def test_status_packing_and_precedence():
    statuses = [crossres.SINGLE, crossres.MIXTURE, crossres.MODULATION, crossres.UNCERTAIN]
    assert crossres.unpack(crossres.pack(statuses), 4) == statuses
    assert crossres.combined([crossres.EXPLAINED, crossres.UNCERTAIN, crossres.MIXTURE]) == crossres.MIXTURE
    assert crossres.combined([crossres.UNCERTAIN, crossres.CROSSING]) == crossres.CROSSING
    assert crossres.combined([crossres.SINGLE, crossres.MODULATION]) == crossres.MODULATION
    assert crossres.flag_of(crossres.MIXTURE) == UNRESOLVED
    assert crossres.flag_of(crossres.CROSSING) == crossres.flag_of(crossres.UNCERTAIN) == AMBIGUOUS
    for status in (crossres.NONE, crossres.SINGLE, crossres.EXPLAINED, crossres.ELSEWHERE, crossres.MODULATION):
        assert crossres.flag_of(status) == 0


@pytest.mark.parametrize("window", sorted(LOBE_HALF_WIDTH))
def test_two_component_resolution_is_the_minus_6_db_width(window):
    """The resolution criterion is a property of the window (no chosen constant): |W| = |W(0)| / 2 at
    half the width, inside the main lobe."""
    try:
        width = crossres.resolution_bins(window)
    except KeyError:
        pytest.skip(f"{window}: not a generalized-cosine window")
    size = 4096
    peak = abs(cosine_window_response(window, size, size, 0.0))
    assert abs(abs(cosine_window_response(window, size, size, width / 2)) / peak - 0.5) < 1e-9
    assert 0 < width / 2 < LOBE_HALF_WIDTH[window]
    if window == "hann":
        assert abs(width - 2.0) < 1e-9          # the known value


# ------------------------------------------------------------------- single components: no false claim

@pytest.mark.parametrize("name", list(single_components()))
def test_single_component_is_never_a_mixture(name):
    """One component -- stationary, glide, vibrato, AM, phase jump, successive tones -- keeps its 16 ms
    points with evidence from 64 and 240 ms (C4 removed hundreds of them)."""
    x = single_components()[name]
    description = describe(analyze(x, RATE, CONFIG))
    counts = _counts(description, 256)
    assert counts["points"] > 250, counts           # non-vacuous (AM dips lose points to their own criteria)
    assert counts["unresolved"] == 0 and counts["ambiguous"] == 0, (name, counts)


def test_vibrato_is_one_component_at_every_resolution():
    x = single_components()["vibrato 1200 +- 80 Hz at 6 Hz"]
    description = describe(analyze(x, RATE, MeasureConfig(resolutions_s=(0.016, 0.064, 0.128, 0.24))))
    for size in (256, 1024):
        counts = _counts(description, size)
        assert counts["unresolved"] == 0 and counts["ambiguous"] == 0, (size, counts)


# ---------------------------------------------------------------------------- real mixtures detected

@pytest.mark.parametrize("name", list(mixtures()))
def test_simultaneous_components_are_detected_where_a_longer_window_resolves_them(name):
    x, resolving = mixtures()[name]
    config = MeasureConfig(resolutions_s=(0.016, resolving))
    # points whose centre the resolving window covers entirely (its frames exist within half a hop)
    counts = _counts(describe(analyze(x, RATE, config)), 256, resolving / 2, DURATION - resolving / 2)
    flagged = counts["unresolved"] + counts["ambiguous"]
    assert flagged >= 0.9 * counts["points"], (name, counts)
    assert counts["unresolved"] >= 0.5 * counts["points"], (name, counts)


def test_physical_limit_a_window_that_does_not_resolve_says_nothing():
    """1000 + 1030 Hz: the 64 ms window's -6 dB width (41.7 Hz) exceeds 30 Hz, so 64 ms cannot show the
    mixture; the points stay clean (no evidence) rather than being invented as mixtures or singles: their
    status with 64 ms is SINGLE / EXPLAINED, with 240 ms (11.1 Hz) MIXTURE."""
    x = _tone(1000) + _tone(1030, 0.25)
    assert crossres.resolution_bins("blackman-harris") * RATE / 1024 > 30 > crossres.resolution_bins("blackman-harris") * RATE / 3840
    alone = _counts(describe(analyze(x, RATE, MeasureConfig(resolutions_s=(0.016, 0.064)))), 256)
    assert alone["unresolved"] == 0
    both = _counts(describe(analyze(x, RATE, CONFIG)), 256)
    assert both["unresolved"] >= 0.5 * both["points"]


def test_harmonic_complex_off_harmonic_points_are_never_clean():
    t = _t()
    x = sum((0.3 / k) * np.cos(2 * np.pi * k * 140 * t + 0.1 * k) for k in range(1, 25))
    description = describe(analyze(x, RATE, MeasureConfig()))
    for result in description["resolutions"][:-1]:
        for track in result["tracks"]:
            arrays = track["arrays"]
            off = np.abs(arrays["frequency"] / 140 - np.round(arrays["frequency"] / 140)) * 140 > 1
            inside = (arrays["frame_time"] > 0.07) & (arrays["frame_time"] < 0.53)
            assert not np.any((arrays["flags"] == 0) & off & inside), result["size"]


# ------------------------------------------------------------------------------- evidence counting

def _evidence(x, config):
    from phonolab.tracking import cross_resolution_evidence, make_tracker

    analysis = analyze(x, RATE, config)
    peaks = [resolution.peaks() for resolution in analysis.resolutions]
    trackers = []
    for resolution, found in zip(analysis.resolutions, peaks):
        tracker = make_tracker(resolution.bin_hz, resolution.spec.hop / RATE, resolution.config, resolution.spec.window)
        tracker.run(found, len(resolution.times))
        trackers.append(tracker)
    return analysis, trackers, cross_resolution_evidence(analysis, peaks, trackers)


def test_each_point_counts_one_frame_per_longer_resolution():
    """Nearby frames of one longer resolution are the same component, not repeated evidence: each point
    gets exactly one status per longer resolution (the nearest frame), whatever the hops."""
    x = _tone(1000) + _tone(1080, 0.25)
    for config in (MeasureConfig(resolutions_s=(0.016, 0.017, 0.064)), MeasureConfig(resolutions_s=(0.016, 0.064), hop_s=0.002)):
        analysis, trackers, evidence = _evidence(x, config)
        for index, entry in enumerate(evidence["by_resolution"]):
            longer = len(analysis.resolutions) - 1 - index
            points = sum(len(track.frames) for track in trackers[index].tracks)
            assert sum(entry["points_by_status"].values()) == points        # one decisive status per point
            for track in trackers[index].tracks:
                assert len(track.cross) == len(track.frames)
                for word in track.cross:
                    assert int(word) >> (crossres.BITS * longer) == 0        # one status per longer resolution
        assert evidence["unresolved"] > 0


def test_a_nearly_identical_resolution_adds_no_mixture_claim():
    """16 ms checked by 17 ms: the same component in an almost identical window is no evidence of a
    second component."""
    for name, x in single_components().items():
        counts = _counts(describe(analyze(x, RATE, MeasureConfig(resolutions_s=(0.016, 0.017)))), 256)
        assert counts["unresolved"] == 0, (name, counts)


# --------------------------------------------------------------------------- independence of evidence

def test_local_measurements_do_not_depend_on_other_resolutions():
    """The evidence of the longer resolutions only adds flags: every local measurement (frequency,
    amplitude, phase, SNR, reassigned time) of the 16 ms resolution is identical with or without them."""
    x = _tone(1000) + _tone(1080, 0.25) + _chirp(1500, 2500, 0.2)
    _, alone, _ = _evidence(x, MeasureConfig(resolutions_s=(0.016,)))
    _, checked, evidence = _evidence(x, CONFIG)
    assert evidence["unresolved"] > 0
    a_tracks, b_tracks = alone[0].tracks, checked[0].tracks
    assert [track.id for track in a_tracks] == [track.id for track in b_tracks]
    for a, b in zip(a_tracks, b_tracks):
        arrays_a, arrays_b = a.arrays(), b.arrays()
        for key in ("frame", "frame_time", "time", "frequency", "amplitude", "phase", "snr_db"):
            assert np.array_equal(arrays_a[key], arrays_b[key], equal_nan=True), key
        assert np.all((arrays_b["flags"] & ~crossres.CROSS_FLAGS) == arrays_a["flags"])


# ------------------------------------------------------------------------- offline = causal = stream

def _mixture_and_components():
    t = _t()
    x = _tone(1000) + _tone(1080, 0.25)
    x[: len(t) // 2] += 0.3 * np.cos(2 * np.pi * 1200 * t[: len(t) // 2] + 80 / 6 * np.sin(2 * np.pi * 6 * t[: len(t) // 2]))
    return x


def test_causal_engine_applies_the_offline_rule():
    """The causal engine (frames in order, residual final only when no later frame overlaps it) gives every
    point the same status as the offline evaluation of the same causal analysis."""
    config = MeasureConfig(alignment="causal", resolutions_s=(0.008, 0.016, 0.064))
    analysis, trackers, offline = _evidence(_mixture_and_components(), config)
    causal = describe_causal(analysis)
    assert offline["unresolved"] > 0
    for index, result in enumerate(causal["resolutions"]):
        mine = {track.id: track for track in trackers[index].tracks}
        for track in result["tracks"]:
            other = mine[track["id"]]
            assert np.array_equal(np.asarray(other.cross, dtype=np.int64), track["arrays"]["cross"].astype(np.int64))


def test_stream_equals_offline_causal_with_flags_and_statuses():
    config = MeasureConfig(alignment="causal", resolutions_s=(0.008, 0.016, 0.064))
    x = _mixture_and_components()
    offline = describe(analyze(x, RATE, config))
    for history in ("full", "bounded"):
        stream = StreamAnalyzer(RATE, config, history=history)
        rng = np.random.default_rng(3)
        position, records = 0, []
        while position < len(x):
            size = int(rng.integers(1, 700))
            stream.push(x[position:position + size])
            position += size
            records += stream.drain()
        stream.finish()
        records += stream.drain()
        described = stream.describe() if history == "full" else assemble(records, stream.causal)
        comparison = compare_descriptions(offline, described)
        # every value, flag, cross-resolution status and availability time
        assert comparison["identical_structure"] and comparison["max_abs_difference"] < 1e-9, history
        flags = np.concatenate([track["arrays"]["flags"] for result in described["resolutions"] for track in result["tracks"]])
        assert np.any(flags & UNRESOLVED)
        if history == "bounded":
            # bounded memory: the lobe residual keeps a few longest windows, not the stream
            assert max(state["residual_samples"] for state in stream.causal.retained()) <= 8 * 1024


def test_available_sample_covers_the_residual():
    """A point is final only once its longer frames and the lobe residual under them are final: its
    ``available_s`` is never earlier than the last sample of the longest window checking it."""
    config = MeasureConfig(alignment="causal", resolutions_s=(0.008, 0.064))
    description = describe(analyze(_mixture_and_components(), RATE, config))
    short = description["resolutions"][0]
    longest = 1024
    for track in short["tracks"]:
        arrays = track["arrays"]
        checked = arrays["cross"] != 0
        # the longer causal frame ending at the point's frame ends at the point's newest sample: available
        # no earlier than the newest sample of the short frame plus the residual of the frames overlapping it
        assert np.all(arrays["available_s"][checked] >= arrays["frame_time"][checked] - 1e-12)
        assert np.all(arrays["available_s"] - arrays["frame_time"] <= (longest + 128) / RATE + 1e-9)


def test_latency_report_separates_local_measurement_from_confirmation():
    """The local measurement of a point is final with its own frame; the multiresolution confirmation
    (longer frames and the lobe residual under them) later. The declared confirmation latency covers, and
    is reached by, the measured ``available_s`` (within one hop of the grid)."""
    from phonolab.tracking import latency_report

    config = MeasureConfig(alignment="causal", resolutions_s=(0.008, 0.016, 0.064))
    rows = {(row["resolution_samples"], row["quantity"]): row for row in latency_report(config, RATE)}
    description = describe(analyze(_mixture_and_components(), RATE, config))
    for spec, result in zip(config.specs(RATE), description["resolutions"][:-1]):
        local = rows[(spec.size, "local_measurement_final")]
        confirm = rows[(spec.size, "multiresolution_confirmation")]
        assert local["future_after_frame_samples"] == 0 and confirm["future_samples"] > local["future_samples"]
        delays = np.concatenate([(track["arrays"]["available_s"] - track["arrays"]["frame_time"]) * RATE
                                 + (spec.size - 1 - spec.size // 2) for track in result["tracks"]])
        assert delays.max() <= confirm["future_samples"] + 1e-6
        assert delays.max() >= confirm["future_samples"] - spec.hop
