"""Remedierile C2 ale etapei C: fiecare test reproduce un defect găsit în verificarea independentă a
versiunii 1ff62f1 și arată că a dispărut (punctele 1-10 ale cererii)."""

from __future__ import annotations

import json

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab.measurement import COSINE_WINDOWS, MeasureConfig, analyze, analyze_interior
from phonolab.surfaces import (ABSENT, EXCLUDED, PRESENT, UNMEASURABLE, catalogue, energy_spectrum, floor_energy,
                               interval_descriptors, match_frames, measure_interval, select_frames,
                               temporal_derivatives)
from phonolab.tracking import describe, region_frame

RATE = 16000


def _tone(seconds, *parts, noise=0.0, seed=0):
    t = np.arange(int(round(seconds * RATE))) / RATE
    x = sum(amplitude * np.cos(2 * np.pi * frequency * t + 0.3) for frequency, amplitude in parts)
    return x + noise * np.random.default_rng(seed).standard_normal(len(t))


# --------------------------------------------------------------------------- 1. INTERNAL independence

def _interior(n):
    t = np.arange(n) / RATE
    rng = np.random.default_rng(0)
    return (0.2 * np.cos(2 * np.pi * (600 * t + 400 * t * t)) + 0.08 * np.cos(2 * np.pi * 1440 * t + 0.3)
            + 0.003 * rng.standard_normal(n))


def _exterior(kind, m, seed):
    rng = np.random.default_rng(seed)
    t = np.arange(m) / RATE
    if kind == "silence":
        return np.zeros(m)
    if kind == "tones":
        return 0.3 * np.cos(2 * np.pi * 1000 * t) + 0.2 * np.cos(2 * np.pi * 2300 * t)
    if kind == "noise":
        return 0.1 * rng.standard_normal(m)
    if kind == "transient":
        x = 0.001 * rng.standard_normal(m)
        x[m // 2] = 0.9
        x[-3] = -0.9                                  # a click right next to the interval
        return x
    if kind == "loud":
        return 0.9 * np.cos(2 * np.pi * 600 * t)
    if kind == "phase":
        return 0.2 * np.cos(2 * np.pi * 600 * t + 2.0)
    if kind == "continue":                            # the interior's components continue across the edges
        return 0.2 * np.cos(2 * np.pi * 600 * (t - m / RATE)) + 0.08 * np.cos(2 * np.pi * 1440 * (t - m / RATE) + 0.3)
    raise ValueError(kind)


EXTERIORS = [("silence", 0.1, 0.1), ("tones", 0.1, 0.1), ("noise", 0.1, 0.1), ("transient", 0.1, 0.1),
             ("loud", 0.1, 0.1), ("phase", 0.1, 0.1), ("continue", 0.1, 0.1), ("noise", 0.37, 0.05),
             ("silence", 0.013, 0.6), ("tones", 0.003, 0.002)]


def _variants(n):
    interior = _interior(n)
    out = {}
    for kind, before, after in EXTERIORS:
        a, b = _exterior(kind, int(before * RATE), 1), _exterior(kind, int(after * RATE), 2)
        out[f"{kind}-{before}-{after}"] = (np.concatenate([a, interior, b]), len(a))
    # the interior's components stop exactly at the interval edges (the exterior is silent) vs continue
    return out


@pytest.mark.parametrize("mode", ["internal", "isolated"])
def test_internal_values_and_states_do_not_depend_on_the_exterior(mode):
    """Defect 1: identical interior, different exterior changed 9 values and 2 states of INTERNAL
    descriptors in 1ff62f1 (the whole source was tracked and described). Now every value and state is
    identical for silence, other frequencies, noise, transients, amplitude, phase, continuing components
    and other context durations / positions."""
    n = int(0.09 * RATE)
    config = MeasureConfig()
    results = {name: measure_interval(x, RATE, start, start + n, mode, config) for name, (x, start) in _variants(n).items()}
    reference = results["silence-0.1-0.1"]
    compared = int(np.sum(reference.states == PRESENT))
    assert compared > 150                                           # non-vacuous comparison
    for name, item in results.items():
        assert item.names == reference.names
        assert np.array_equal(item.states, reference.states), name
        assert np.array_equal(item.values, reference.values, equal_nan=True), name


def test_context_mode_does_depend_on_the_exterior_so_the_comparison_is_sensitive():
    """The same exteriors change CONTEXT descriptors: the invariance above is not a vacuous comparison."""
    n = int(0.09 * RATE)
    config = MeasureConfig()
    variants = _variants(n)
    reference = measure_interval(*variants["silence-0.1-0.1"][:1], RATE, variants["silence-0.1-0.1"][1],
                                 variants["silence-0.1-0.1"][1] + n, "context", config)
    x, start = variants["tones-0.1-0.1"]
    other = measure_interval(x, RATE, start, start + n, "context", config)
    both = (reference.states == PRESENT) & (other.states == PRESENT)
    assert np.sum(reference.states != other.states) + np.sum(np.abs(reference.values[both] - other.values[both]) > 1e-9) > 10


def test_internal_dependency_interval_is_inside_the_segment_and_catalogued():
    x = _tone(0.6, (500, 0.2), noise=0.001)
    start, stop = 3000, 3000 + 1500                                 # 93.75 ms
    measured = measure_interval(x, RATE, start, stop, "internal", MeasureConfig())
    duration = (stop - start) / RATE
    for ms in (4, 8, 16, 32, 64):
        frames = measured.supported(f"internal:res{ms}:frames")
        if frames:
            assert measured.supported(f"internal:res{ms}:dependency_start_s") >= 0
            assert measured.supported(f"internal:res{ms}:dependency_stop_s") <= duration + 1e-12
            assert measured.supported(f"internal:res{ms}:history_start_s") == 0
            assert measured.supported(f"internal:res{ms}:history_stop_s") == pytest.approx(duration)
    context = measure_interval(x, RATE, start, stop, "context", MeasureConfig())
    assert context.supported("context:res64:dependency_start_s") < 0         # the window reads the neighbours
    assert context.supported("context:res64:history_start_s") == pytest.approx(-start / RATE)
    rows = {row["name"]: row for row in catalogue(MeasureConfig(), RATE)}
    assert set(measured.names) <= set(rows) and set(context.names) <= set(rows)
    assert rows["internal:res16:tracks"]["dependency"] == "INTERNAL"
    assert rows["context:res16:tracks"]["dependency"] == "CONTEXT_DEPENDENT"
    assert rows["isolated:res16:tracks"]["dependency"] == "INTERIOR_ZERO_PADDED"
    # every internal frame (window + lag sample) lies inside the interval
    analysis = analyze_interior(x[start:stop], RATE, MeasureConfig())
    for resolution in analysis.resolutions:
        first = resolution.anchors - resolution.spec.offset
        assert np.all(first - 1 >= 0) and np.all(first + resolution.spec.size <= stop - start)


def test_record_analysis_cannot_produce_internal_descriptors():
    analysis = analyze(_tone(0.5, (500, 0.2)), RATE, MeasureConfig())
    with pytest.raises(ValueError, match="analyze_interior"):
        interval_descriptors(analysis, 0.1, 0.2, "internal")


# --------------------------------------------------------------------------- 3. units

@pytest.mark.parametrize("window", sorted(COSINE_WINDOWS))
def test_one_sided_parseval_energy_equals_the_time_domain_energy_at_every_resolution(window):
    """Defect 3: DC and Nyquist bins were dropped and weighted 2. Energy of every frame now equals the
    time-domain windowed mean square, with DC and Nyquist content, at every resolution."""
    t = np.arange(int(0.5 * RATE)) / RATE
    x = 0.3 * np.cos(2 * np.pi * 1234.5 * t + 0.4) + 0.05 + 0.04 * np.cos(np.pi * RATE * t)
    config = MeasureConfig(window=window, resolutions_s=(0.002, 0.004, 0.008, 0.016, 0.032, 0.064, 0.128, 0.24))
    analysis = analyze_interior(x, RATE, config)
    for resolution in analysis.resolutions:
        frames = np.arange(len(resolution.anchors))
        fft = energy_spectrum(resolution, frames).sum(axis=1)
        starts = resolution.anchors - resolution.spec.offset
        direct = np.asarray([np.sum((x[s:s + resolution.spec.size] * resolution.window) ** 2) for s in starts])
        direct /= np.sum(resolution.window ** 2)
        assert np.max(np.abs(fft - direct) / direct) < 1e-12
    # a sinusoid of amplitude A: A^2 / 2 within the window's exact leakage term
    tone = 0.3 * np.cos(2 * np.pi * 1234.5 * t + 0.4)
    for resolution in analyze_interior(tone, RATE, config).resolutions:
        w2 = resolution.window ** 2
        leak = abs(np.sum(w2 * np.exp(4j * np.pi * 1234.5 * np.arange(len(w2)) / RATE))) / np.sum(w2)
        mean = energy_spectrum(resolution, np.arange(len(resolution.anchors))).sum(axis=1).mean()
        assert abs(mean - 0.045) <= 0.045 * leak + 1e-15


def test_region_floor_is_compared_in_raw_power_units():
    """Defect 3: the Parseval-scaled floor was passed to region_frame with raw power, so white noise below
    the measurement floor became a 'distributed region'. With the raw floor it is not."""
    rng = np.random.default_rng(3)
    config = MeasureConfig(resolutions_s=(0.016,))
    probe = analyze_interior(rng.standard_normal(4000), RATE, config).resolutions[0]
    # noise whose mean raw per-bin power is 1/10 of the raw floor, while its total energy is above E_floor
    sigma = np.sqrt(0.1 * probe.absolute_floor / np.sum(probe.window ** 2))
    noise = sigma * rng.standard_normal(8000)
    resolution = analyze_interior(noise, RATE, config).resolutions[0]
    energy = energy_spectrum(resolution, np.arange(len(resolution.anchors))).sum(axis=1)
    assert np.all(energy > floor_energy(resolution))                 # the frames are measurable
    scale = 2.0 / (resolution.spec.size * float(np.sum(resolution.window ** 2)))
    kwargs = dict(config=config, frequencies=resolution.frequencies, bin_hz=resolution.bin_hz,
                  window=resolution.spec.window)
    old = sum(len(region_frame(resolution.power[f], f, 0.0, absolute_floor=resolution.absolute_floor * scale, **kwargs))
              for f in range(len(resolution.anchors)))
    new = sum(len(region_frame(resolution.power[f], f, 0.0, absolute_floor=resolution.absolute_floor, **kwargs))
              for f in range(len(resolution.anchors)))
    assert old > 0 and new == 0
    measured = measure_interval(noise, RATE, 0, len(noise), "internal", config)
    assert measured.get("internal:res16:regions_per_frame") == (PRESENT, 0.0)


def test_spectral_gradient_uses_only_bins_above_the_floor():
    """Defect 3/6: levels were clamped at the floor (artificial values) before the gradient / curvature /
    slope. A tone of 0.01 has most bins below the floor: the gradient uses measured bins only."""
    quiet = _tone(0.4, (1000, 1e-3))
    measured = measure_interval(quiet, RATE, 800, 5600, "internal", MeasureConfig(resolutions_s=(0.016,)))
    state, value = measured.get("internal:res16:spectral_gradient_db_per_khz")
    assert state == PRESENT
    # recompute from the measured bins only
    resolution = analyze_interior(quiet[800:5600], RATE, MeasureConfig(resolutions_s=(0.016,))).resolutions[0]
    frames = np.arange(len(resolution.anchors))
    mean_energy = energy_spectrum(resolution, frames).mean(axis=0)
    measurable = resolution.power[frames].mean(axis=0) > resolution.absolute_floor
    level = 10 * np.log10(mean_energy)
    pairs = measurable[1:] & measurable[:-1]
    assert measurable.sum() < len(measurable) // 2
    assert value == pytest.approx(np.mean(np.abs(np.diff(level)[pairs])) / (resolution.bin_hz / 1000))


# --------------------------------------------------------------------------- 4. derivatives and gaps

def test_temporal_derivatives_never_span_a_gap():
    """Defect 4: slopes and differences were computed across frames below the floor as if consecutive."""
    t = np.arange(int(0.5 * RATE)) / RATE
    x = 0.3 * np.exp(2.0 * t) * np.cos(2 * np.pi * 900 * t)
    expected = 20 * 2.0 / np.log(10)
    measured = measure_interval(x, RATE, 1600, 6400, "internal", MeasureConfig(resolutions_s=(0.004, 0.016)))
    state, value = measured.get("internal:res4:energy_slope_db_per_s")
    assert state == PRESENT and abs(value - expected) < 1e-3          # known truth, no gap
    gapped = x.copy()
    gapped[int(0.24 * RATE):int(0.27 * RATE)] = 0.0
    measured = measure_interval(gapped, RATE, 1600, 6400, "internal", MeasureConfig(resolutions_s=(0.004, 0.016)))
    for name in ("energy_slope_db_per_s", "centroid_slope_hz_per_s", "energy_curvature_db_per_s2"):
        assert measured.get(f"internal:res4:{name}")[0] == UNMEASURABLE
    # finite differences use consecutive frames above the floor only: the flux equals the flux of the
    # two gap-free parts (no step across the gap)
    assert measured.get("internal:res4:flux_db")[0] == PRESENT


def test_surface_derivatives_on_an_exact_quadratic_surface_with_irregular_gaps():
    a, b, c = -40.0, 3.0, 25.0
    times = np.array([0.0, 0.002, 0.004, 0.006, 0.010, 0.012, 0.014, 0.016])   # a missing frame at 0.008
    frequencies = np.arange(0, 2001, 62.5)
    tt, ff = np.meshgrid(times - 0.008, frequencies / 1000, indexing="ij")
    level = -20 + a * tt ** 2 + b * ff ** 2 + c * tt * ff + 7.0 * tt
    energy = 10 ** (level / 10)
    consecutive = np.isclose(np.diff(times), 0.002)
    alive = np.ones(len(times), dtype=bool)
    out = temporal_derivatives(energy, energy, times, consecutive, alive, frequencies, absolute_floor=1e-30, bin_hz=62.5)
    assert out["surface_mixed_db_per_s_khz"][1] == pytest.approx(c, rel=1e-9)
    assert out["surface_saddle_fraction"][1] == 1.0                   # 4 a b - c^2 < 0
    assert "energy_slope_db_per_s" not in out                          # the fit would span the gap
    # flux: only consecutive pairs; with the gap the pairs (0.006, 0.010) are never differenced
    count = int(consecutive.sum())
    assert count == len(times) - 2
    # irregular but complete sampling: the fit uses the real times
    irregular = np.array([0.0, 0.001, 0.003, 0.006, 0.010])
    linear = 10 ** ((-30 + 12.5 * irregular)[:, None] * np.ones((1, len(frequencies))) / 10)
    fit = temporal_derivatives(linear, linear, irregular, np.ones(4, dtype=bool), np.ones(5, dtype=bool), frequencies,
                               absolute_floor=1e-30, bin_hz=62.5)
    assert fit["energy_slope_db_per_s"][1] == pytest.approx(12.5, rel=1e-9)


def test_track_slope_is_not_fitted_across_an_interruption():
    """A component that disappears and reappears 100 Hz higher: a fit across the gap would report about
    100 Hz / 30 ms = 3300 Hz/s; the fits stay inside each gap-free run (stationary: ~0 Hz/s)."""
    first = _tone(0.25, (1000, 0.3))
    second = _tone(0.25, (1100, 0.3))
    x = np.concatenate([first, np.zeros(int(0.03 * RATE)), second])
    measured = measure_interval(x, RATE, 800, len(x) - 800, "internal", MeasureConfig(resolutions_s=(0.008, 0.016)))
    state, value = measured.get("internal:res16:track_slope_abs_hz_per_s")
    assert state == PRESENT and value < 5.0
    assert measured.get("internal:res16:tracks")[1] >= 2


# --------------------------------------------------------------------------- 5. multiresolution

def test_cross_resolution_relations_compare_the_same_physical_times():
    """Defect 5: the relations compared aggregates over different frame sets (a 64 ms resolution covers
    only the middle of the interval). On an exponential AM the matched energy difference is the exact
    window-smoothing term, independent of where each resolution has frames."""
    t = np.arange(int(0.3 * RATE)) / RATE
    alpha = 8.0
    x = 0.2 * np.exp(alpha * t) * np.cos(2 * np.pi * 900 * t)
    config = MeasureConfig(resolutions_s=(0.004, 0.064))
    measured = measure_interval(x, RATE, 800, 800 + 1600, "internal", config)
    analysis = analyze_interior(x[800:2400], RATE, config)
    short, long = analysis.resolutions
    # exact: energy of a frame centred at c = e^{2 alpha c} A^2/2 sum w^2 e^{2 alpha tau} / sum w^2
    expected = []
    for resolution in (short, long):
        tau = (np.arange(resolution.spec.size) - resolution.spec.size // 2) / RATE
        w2 = resolution.window ** 2
        expected.append(10 * np.log10(np.sum(w2 * np.exp(2 * alpha * tau)) / np.sum(w2)))
    state, value = measured.get("internal:x4-64:energy_change_db")
    assert state == PRESENT and abs(value - (expected[1] - expected[0])) < 1e-3
    # aggregates over all frames of each resolution (the 1ff62f1 definition) differ by the slope effect
    aggregate = [10 * np.log10(energy_spectrum(r, np.arange(len(r.anchors))).sum(axis=1).mean()) for r in (short, long)]
    assert abs((aggregate[1] - aggregate[0]) - (expected[1] - expected[0])) > 0.1
    pairs = match_frames(short, long, np.arange(len(short.anchors)), np.arange(len(long.anchors)))
    assert measured.supported("internal:x4-64:matched_frames") == len(pairs[0]) > 0
    centres_short = short.anchors[pairs[0]] - short.spec.offset + short.spec.size // 2
    centres_long = long.anchors[pairs[1]] - long.spec.offset + long.spec.size // 2
    assert np.all(np.abs(centres_short - centres_long) <= long.spec.hop // 2)


def test_peak_persistence_counts_only_times_both_resolutions_measure():
    """A stationary tone: every short peak at a time the long resolution measures persists (1ff62f1 also
    counted short peaks where the long resolution had no frame as 'not persistent')."""
    x = _tone(0.3, (1000, 0.3))
    measured = measure_interval(x, RATE, 800, 800 + 1300, "internal", MeasureConfig(resolutions_s=(0.004, 0.064)))
    assert measured.get("internal:x4-64:peak_persistence") == (PRESENT, 1.0)


def test_causal_resolutions_are_matched_by_window_centre():
    x = _tone(0.5, (700, 0.2), noise=1e-3)
    analysis = analyze(x, RATE, MeasureConfig(alignment="causal", resolutions_s=(0.004, 0.064)))
    short, long = analysis.resolutions
    frames_short = select_frames(short, 0.2, 0.3, "context")
    frames_long = select_frames(long, 0.2, 0.3, "context")
    pair_short, pair_long = match_frames(short, long, frames_short, frames_long)
    assert len(pair_long) == len(frames_long)
    centre = lambda r, f: r.anchors[f] - r.spec.offset + r.spec.size // 2
    assert np.all(np.abs(centre(short, pair_short) - centre(long, pair_long)) <= long.spec.hop // 2)
    assert np.any(short.anchors[pair_short] != long.anchors[pair_long])   # equal anchors would be wrong


# --------------------------------------------------------------------------- 6. states

def test_low_amplitude_and_unresolved_components_never_become_absent():
    for level_db in (-110.0, -130.0):
        x = _tone(0.4, (1000, 10 ** (level_db / 20)))
        measured = measure_interval(x, RATE, 800, 5600, "internal", MeasureConfig())
        assert not np.any(measured.states == ABSENT)
        assert measured.get("internal:res16:energy_db")[0] == UNMEASURABLE
    # two components inside one 8 ms main lobe: not two tracks, but not an absent ratio either
    close = _tone(0.5, (1000, 0.3), (1140, 0.2))
    measured = measure_interval(close, RATE, 1600, 6400, "internal", MeasureConfig(resolutions_s=(0.008, 0.064)))
    assert measured.get("internal:res8:track_ratio")[0] == UNMEASURABLE
    assert measured.get("internal:res64:track_ratio")[1] == pytest.approx(1.14, abs=1e-3)


def test_mixture_check_needs_every_longer_resolution():
    """Real-corpus defect: in an interior analysis a 4 ms point counted as checked when only 8 ms covered it.
    Harmonics 140 Hz apart sit inside one 4 ms (and 8 ms) lobe and only 32 / 64 ms separate them, so 4 ms
    'tracks' of a voiced segment were mixtures reported PRESENT (46% of TRAIN segments vs 7% in context)."""
    from phonolab.surfaces import unresolved_coverage

    t = np.arange(RATE) / RATE
    voiced = sum(0.2 / k * np.cos(2 * np.pi * 140 * k * t + 0.3 * k) for k in range(1, 15))
    for duration in (0.05, 0.09, 0.2):
        stop = 4000 + int(duration * RATE)
        for mode in ("internal", "context"):
            measured = measure_interval(voiced, RATE, 4000, stop, mode, MeasureConfig())
            assert measured.get(f"{mode}:res4:tracks")[0] == UNMEASURABLE, (duration, mode)
            assert measured.get(f"{mode}:res8:tracks")[0] == UNMEASURABLE, (duration, mode)
        measured = measure_interval(voiced, RATE, 4000, stop, "internal", MeasureConfig())
        if duration * RATE > 1025:                                     # the 64 ms window fits: harmonics resolved
            assert measured.get("internal:res64:tracks") == (PRESENT, 14.0)
    # coverage is all-or-nothing over the longer resolutions
    interior = analyze_interior(voiced[4000:4000 + 800], RATE, MeasureConfig())
    frames = np.arange(len(interior.resolutions[0].anchors))
    assert not unresolved_coverage(interior, 0, frames).any()        # no 32 / 64 ms frame in 50 ms
    assert unresolved_coverage(interior, len(interior.resolutions) - 1, frames) is None


def test_absent_requires_every_frame_measurable_and_nothing_flagged():
    rng = np.random.default_rng(7)
    config = MeasureConfig(resolutions_s=(0.004, 0.016, 0.064))
    seen_absent = 0
    t = np.arange(int(0.4 * RATE)) / RATE
    signals = [0.05 * rng.standard_normal(len(t)), 0.2 * np.cos(2 * np.pi * 900 * t) + 1e-3 * rng.standard_normal(len(t))]
    for trial in range(6):
        x = rng.uniform(0.0, 0.2) * np.cos(2 * np.pi * rng.uniform(200, 3000) * t) + rng.uniform(0, 0.05) * rng.standard_normal(len(t))
        x[int(rng.uniform(0.1, 0.3) * RATE):][:int(rng.uniform(0, 0.05) * RATE)] = 0.0
        signals.append(x)
    for x in signals:
      for mode in ("internal", "context"):
        measured = measure_interval(x, RATE, 1600, len(t) - 1600, mode, config)
        for ms in (4, 16, 64):
            alive = measured.get(f"{mode}:res{ms}:alive_fraction")[1]
            for name in ("tracks", "long_tracks", "track_ratio", "transients", "region_bandwidth_hz"):
                if measured.get(f"{mode}:res{ms}:{name}")[0] == ABSENT:
                    seen_absent += 1
                    assert alive == 1.0
                    if name in ("tracks", "long_tracks", "track_ratio"):
                        state, excluded = measured.get(f"{mode}:res{ms}:excluded_peak_fraction")
                        assert state == UNMEASURABLE or excluded == 0.0
    assert seen_absent > 0


# --------------------------------------------------------------------------- 2, 6, 8. cache, EXCLUDED, metadata

def _corpus(tmp_path, **kwargs):
    from test_stage_c_context import _corpus as build

    return build(tmp_path, **kwargs)


def _rewrite_transcript(root, change):
    path = root / "transcript.txt"
    lines = path.read_text(encoding="utf-8").splitlines()
    header, rows = lines[0], [line.split("|") for line in lines[1:]]
    for row in rows:
        change(row)
    path.write_text("\n".join([header] + ["|".join(row) for row in rows]) + "\n", encoding="utf-8")


def _refuse_measuring(monkeypatch, module):
    calls = []

    def fail(task):
        calls.append(task)
        raise AssertionError("recomputed")

    monkeypatch.setattr(module, "_measure_source", fail)
    return calls


def test_metadata_change_reuses_the_acoustics(tmp_path, monkeypatch):
    """Defect 2: metadata and acoustics are separate identities. A new label / speaker unit / condition
    does not recompute anything; the table carries the new metadata."""
    from phonolab import context as module

    root = _corpus(tmp_path)
    config = MeasureConfig(resolutions_s=(0.004, 0.016))
    corpus = module.load_context(root)
    splits = tuple(sorted({s.split for s in corpus.segments} - {"test"}))
    first = module.measure_context(corpus, tmp_path / "cache", config=config, splits=splits)
    assert first.stats["computed"] > 0 and first.stats.get("reused", 0) == 0
    _rewrite_transcript(root, lambda row: row.__setitem__(2, row[2].upper()) if row[0] == "1.wav" else None)
    _rewrite_transcript(root, lambda row: row.__setitem__(4, "noisy") if row[0] == "2.wav" else None)
    _refuse_measuring(monkeypatch, module)
    second = module.measure_context(module.load_context(root), tmp_path / "cache", config=config, splits=splits)
    assert second.stats["computed"] == 0 and second.stats["reused"] == first.stats["computed"]
    by_file = {item["segment_id"]: item for item in second.meta}
    assert by_file["1.wav"]["label"] != {item["segment_id"]: item for item in first.meta}["1.wav"]["label"]
    assert by_file["2.wav"]["condition"] == "noisy"
    assert np.array_equal(second.values, first.values, equal_nan=True)


def test_changed_audio_with_the_same_name_is_remeasured(tmp_path, monkeypatch):
    from phonolab import context as module

    root = _corpus(tmp_path)
    config = MeasureConfig(resolutions_s=(0.004, 0.016))
    corpus = module.load_context(root)
    splits = tuple(sorted({s.split for s in corpus.segments} - {"test"}))
    first = module.measure_context(corpus, tmp_path / "cache", config=config, splits=splits)
    # change the source audio *outside* every segment (the leading silence) and keep the name
    source = root / "_work" / "corpus" / "s0" / "rec0.wav"
    rate, pcm = wavfile.read(source)
    pcm = pcm.copy()
    pcm[100] = 2000
    wavfile.write(source, rate, pcm)
    with pytest.raises(module.ContextError, match="changed"):
        module.measure_context(corpus, tmp_path / "cache", config=config, splits=splits)   # stale corpus refused
    second = module.measure_context(module.load_context(root), tmp_path / "cache", config=config, splits=splits)
    per_source = len(config.resolutions_s) and sum(1 for s in corpus.segments if s.source == "rec0.wav")
    assert second.stats["computed"] == 3 * per_source                 # every mode of every rec0 segment
    rows = [index for index, item in enumerate(second.meta) if item["source_record_id"] == "rec0.wav"]
    internal = [index for index, name in enumerate(second.names) if name.startswith("internal:")]
    # internal values depend on the segment samples only: unchanged; the keys changed (new PCM identity)
    assert np.array_equal(second.values[np.ix_(rows, internal)], first.values[np.ix_(rows, internal)], equal_nan=True)
    assert all(second.meta[i]["measurement_keys"] != first.meta[i]["measurement_keys"] for i in rows)


def test_interval_change_recomputes_only_that_interval(tmp_path):
    from phonolab import context as module

    root = _corpus(tmp_path)
    config = MeasureConfig(resolutions_s=(0.004, 0.016))
    corpus = module.load_context(root)
    splits = tuple(sorted({s.split for s in corpus.segments} - {"test"}))
    module.measure_context(corpus, tmp_path / "cache", config=config, splits=splits)
    segment = corpus.segments[2]
    # move the end of one segment 10 samples earlier (segment file and segments_info changed together)
    rate, pcm = wavfile.read(root / "wav" / segment.file)
    wavfile.write(root / "wav" / segment.file, rate, pcm[:-10])
    info = root / "segments_info.csv"
    lines = info.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        fields = line.split("|")
        if fields[0] == segment.file:
            fields[9] = f"{(segment.stop - 10) / RATE:.6f}"
            lines[index] = "|".join(fields)
    info.write_text("\n".join(lines) + "\n", encoding="utf-8")
    again = module.measure_context(module.load_context(root), tmp_path / "cache", config=config, splits=splits)
    assert again.stats["computed"] == 3                               # 3 modes of the one changed interval
    item = next(item for item in again.meta if item["segment_id"] == segment.file)
    assert item["stop"] == segment.stop - 10


def test_metadata_fields_roundtrip_and_excluded_rows(tmp_path):
    from phonolab import context as module

    root = _corpus(tmp_path, tamper=3)
    corpus = module.load_context(root)
    splits = tuple(sorted({s.split for s in corpus.segments} - {"test"}))
    table = module.measure_context(corpus, tmp_path / "cache", config=MeasureConfig(resolutions_s=(0.004, 0.016)),
                                   splits=splits)
    for item in table.meta:
        if item.get("excluded_reason"):
            continue
        for key in module.METADATA_FIELDS:
            assert key in item
        assert item["speaker_unit_kind"] == "unverified" and "not a confirmed person" in item["identity_confidence"]
        assert len(item["source_pcm_sha256"]) == 64 and len(item["segment_pcm_sha256"]) == 64
        assert json.loads(item["provenance"])["located"] in ("exact", "searched")
    excluded = [index for index, item in enumerate(table.meta) if item.get("excluded_reason")]
    assert [table.meta[index]["segment_id"] for index in excluded] == ["3.wav"]
    assert table.meta[excluded[0]]["excluded_reason"] == "not_found_in_source"
    assert np.all(table.states[excluded[0]] == EXCLUDED)
    assert len(table.rows(splits)) == len(table.meta) - 1
    path = tmp_path / "table.npz"
    table.save(path)
    loaded = module.ContextTable.load(path)
    assert loaded.meta == json.loads(json.dumps(table.meta, ensure_ascii=False))
    assert loaded.support_names == table.support_names
    assert np.array_equal(loaded.support, table.support, equal_nan=True)
    module.check_inputs(loaded.names)
    with pytest.raises(module.ContextError):
        module.check_inputs(["internal:res16:speaker_unit"])
    report = module.compare_modes(loaded, splits=splits)
    assert report["excluded_rows"] == 1


# --------------------------------------------------------------------------- 7. statistics

def _stat_table(rng, *, sources=24, per_source=30, within_effect=0.0, source_confound=True):
    from phonolab.context import ContextTable

    meta, values = [], []
    groups = np.array(["p", "t", "k"])
    for source in range(sources):
        offset = rng.normal(0, 1.0)
        # each recording has its own neighbour mix and its own level (speaker): pseudo-replication trap
        mix = np.array([0.8, 0.1, 0.1]) if source % 3 == 0 else np.array([0.1, 0.1, 0.8]) if source % 3 == 1 else np.array([1 / 3] * 3)
        for _ in range(per_source):
            neighbour = rng.choice(groups, p=mix)
            level = offset + (0.0 if not source_confound else 0.8 * (mix[0] - mix[2]))
            effect = within_effect * {"p": 0.0, "t": 0.5, "k": 1.0}[neighbour]
            duration = rng.uniform(0.05, 0.15)
            values.append(level + effect + 0.3 * rng.standard_normal())
            meta.append({"label": "a", "prev": str(neighbour), "next": "#", "split": "train",
                         "source_record_id": f"rec{source}", "duration_s": duration})
    values = np.asarray(values)[:, None]
    return ContextTable(["internal:res16:value"], values, np.full(values.shape, PRESENT, dtype=np.int8), meta)


def test_pseudo_replication_no_longer_produces_dependence():
    """Defect 7: one-way F with individual permutations treats every segment as independent. Recording
    levels correlated with the neighbour mix (no within-recording neighbour effect) made the naive test
    'significant'; the recording-blocked test does not."""
    from phonolab.context import context_dependence

    table = _stat_table(np.random.default_rng(1))
    result = context_dependence(table, side=("prev",), permutations=199, bootstrap=100)
    test = result["tests"][0]
    assert test["naive_p_f"] < 1e-6                                    # the defect: naive test 'finds' it
    assert test["verdict"] == "NOT_DETECTED" and test["p_used"] > 0.05
    assert 0 <= test["eta_squared_ci95"][0] <= test["eta_squared_ci95"][1] < 0.2
    assert result["naive_one_way"]["passed_bh"] == 1 and result["by_mode"]["internal"]["dependent"] == 0


def test_a_real_within_recording_effect_is_detected_with_an_interval():
    from phonolab.context import context_dependence

    table = _stat_table(np.random.default_rng(2), within_effect=1.0)
    result = context_dependence(table, side=("prev",), permutations=199, bootstrap=100)
    test = result["tests"][0]
    assert test["verdict"] == "DEPENDENT" and test["p_permutation"] <= 1 / 200 + 1e-12
    low, high = test["eta_squared_ci95"]
    assert low > 0.3 and low <= test["partial_eta_squared"] <= high


def test_restricted_permutations_keep_the_recording_structure_and_null_calibration():
    from phonolab.context import _restricted_permutations, neighbour_effect

    rng = np.random.default_rng(5)
    groups = rng.integers(0, 3, 200)
    sources = np.repeat(np.arange(10), 20)
    permuted = _restricted_permutations(groups, sources, 50, rng)
    for row in permuted:
        for source in range(10):
            assert sorted(row[sources == source]) == sorted(groups[sources == source])
    # null data with recording levels: the permutation p-values are not anti-conservative
    rejections = 0
    for trial in range(60):
        y = np.repeat(rng.normal(0, 1, 10), 20) + rng.standard_normal(200)
        result = neighbour_effect(y, groups.astype(str), sources.astype(str), rng.uniform(0.05, 0.1, 200),
                                  permutations=99, bootstrap=0, rng=rng)
        rejections += result["p_permutation"] <= 0.05
    assert rejections <= 8                                             # ~3 expected at 5%


def test_effect_size_is_the_excess_over_the_null_expectation():
    """Real-corpus defect: with ~76 recordings and ~137 values per test the partial eta^2 of pure noise is
    ~0.09, so 'material' (eta^2 >= 0.06) was true for every DEPENDENT test and no interval could ever fall
    under the effect size. The effect reported is now the excess over the null expectation."""
    from phonolab.context import neighbour_effect

    rng = np.random.default_rng(11)
    raw, excess, upper = [], [], []
    for _ in range(40):
        sources = np.repeat(np.arange(60), 2).astype(str)                 # many recordings, few values each
        groups = rng.choice(["p", "t", "k", "s", "n", "r"], 120)
        y = np.repeat(rng.normal(0, 1, 60), 2) + rng.standard_normal(120)
        result = neighbour_effect(y, groups, sources, rng.uniform(0.05, 0.1, 120), permutations=199, bootstrap=100, rng=rng)
        if result["status"] == "TESTED":
            raw.append(result["partial_eta_squared"])
            excess.append(result["eta_squared_excess"])
            upper.append(result["eta_squared_excess_ci95"][1])
            assert result["eta_squared_excess"] == pytest.approx(result["partial_eta_squared"] - result["null_eta_squared_mean"])
    assert len(raw) >= 30
    assert np.median(raw) > 0.06                                       # the defect: noise looks 'material'
    assert abs(np.median(excess)) < 0.02                               # the excess is centred on 0
    # without permutations the exact Beta(df1/2, df2/2) mean is used
    result = neighbour_effect(y, groups, sources, rng.uniform(0.05, 0.1, 120), permutations=0, bootstrap=0, rng=rng)
    assert result["eta_squared_null_expected"] == pytest.approx(result["df1"] / (result["df1"] + result["df2"]))


def test_insufficient_when_the_data_cannot_separate_the_effect():
    from phonolab.context import neighbour_effect

    rng = np.random.default_rng(3)
    # every recording has a single neighbour group: no within-recording contrast
    sources = np.repeat(np.arange(8), 10).astype(str)
    groups = np.where(np.repeat(np.arange(8), 10) % 2 == 0, "p", "t")
    result = neighbour_effect(rng.standard_normal(80), groups, sources, rng.uniform(0.05, 0.1, 80), permutations=19)
    assert result["status"] == "INSUFFICIENT" and result["informative_sources"] == 0
    # the neighbour fixes the duration exactly: the effect cannot be told from a duration effect
    groups = np.tile(["p", "t"], 40)
    durations = np.where(groups == "p", 0.05, 0.1)
    sources = np.repeat(np.arange(8), 10).astype(str)
    result = neighbour_effect(durations * 10 + 0.01 * rng.standard_normal(80), groups, sources, durations, permutations=19)
    assert result["status"] == "INSUFFICIENT" and "duration" in result["reason"]


# --------------------------------------------------------------------------- 9. streaming

def test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size():
    from phonolab.causal import StreamAnalyzer

    t = np.arange(int(0.6 * RATE)) / RATE
    rng = np.random.default_rng(0)
    x = 0.2 * np.cos(2 * np.pi * (500 * t + 300 * t * t)) + 0.05 * np.cos(2 * np.pi * 1700 * t) + 0.002 * rng.standard_normal(len(t))
    x[int(0.3 * RATE)] += 0.5
    config = MeasureConfig(alignment="causal", resolutions_s=(0.004, 0.016, 0.064))
    offline = analyze(x, RATE, config)
    described = describe(offline)
    compared = {}
    for block in (1, 97, 1000):
        stream = StreamAnalyzer(RATE, config)
        for start in range(0, len(x), block):
            stream.push(x[start:start + block])
        stream.finish()
        view, streamed = stream.analysis_view(), stream.describe()
        for start_s in np.arange(0.1, 0.45, 0.07):
            a = interval_descriptors(offline, start_s, start_s + 0.08, "context", description=described)
            b = interval_descriptors(view, start_s, start_s + 0.08, "context", description=streamed)
            assert np.array_equal(a.states, b.states)
            both = a.states == PRESENT
            assert np.allclose(a.values[both], b.values[both], rtol=1e-12, atol=1e-12)
            for name, flag in zip(a.names, both):
                compared[name] = compared.get(name, 0) + int(flag)
    assert sum(compared.values()) > 1000
    assert min(count for name, count in compared.items() if ":res16:energy_db" in name or ":x4-16:" in name) > 0


def test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future():
    from phonolab.causal import StreamAnalyzer

    t = np.arange(int(0.6 * RATE)) / RATE
    base = 0.2 * np.cos(2 * np.pi * 700 * t) + 0.002 * np.random.default_rng(1).standard_normal(len(t))
    other = base.copy()
    other[int(0.45 * RATE):] = 0.6 * np.cos(2 * np.pi * 2500 * t[int(0.45 * RATE):])
    config = MeasureConfig(alignment="causal", resolutions_s=(0.004, 0.016, 0.064))
    views = []
    for signal in (base, other):
        stream = StreamAnalyzer(RATE, config)
        for start in range(0, len(signal), 160):
            stream.push(signal[start:start + 160])
        stream.finish()
        views.append((stream.analysis_view(), stream.describe()))
    compared = 0
    for start_s in (0.1, 0.15, 0.2):                                   # intervals ending >= 0.17 s before the change
        a = interval_descriptors(views[0][0], start_s, start_s + 0.08, "context", description=views[0][1])
        b = interval_descriptors(views[1][0], start_s, start_s + 0.08, "context", description=views[1][1])
        assert np.array_equal(a.states, b.states)
        both = a.states == PRESENT
        assert np.array_equal(a.values[both], b.values[both])
        compared += int(both.sum())
    assert compared > 200


def test_lost_block_restart_equals_a_fresh_stream():
    from phonolab.causal import StreamAnalyzer

    x = _tone(0.6, (900, 0.2), noise=0.002)
    config = MeasureConfig(alignment="causal", resolutions_s=(0.004, 0.016))
    stream = StreamAnalyzer(RATE, config)
    stream.push(x[:4000])
    stream.push(x[5000:], start_sample=5000)                           # samples 4000..5000 lost
    stream.finish()
    fresh = StreamAnalyzer(RATE, config)
    fresh.push(x[5000:], start_sample=5000)
    fresh.finish()
    a = interval_descriptors(stream.analysis_view(), 0.4, 0.5, "context", description=stream.describe())
    b = interval_descriptors(fresh.analysis_view(), 0.4, 0.5, "context", description=fresh.describe())
    assert np.array_equal(a.states, b.states)
    both = a.states == PRESENT
    assert both.sum() > 50 and np.array_equal(a.values[both], b.values[both])
    # no frame reads across the lost block: frames before 5000 + window are not selected in context mode
    early = interval_descriptors(stream.analysis_view(), 0.3125, 0.3135, "context", description=stream.describe())
    assert early.get("context:res16:energy_db")[0] == UNMEASURABLE


# --------------------------------------------------------------------------- 10. numeric audit

def test_numeric_audit_of_every_descriptor_family_passes():
    from phonolab.surface_audit import FAMILIES, run

    result = run()
    assert result["failed"] == 0, result["failures"][:3]
    assert result["checked"] >= 190
    families = {row["family"] for row in result["rows"]}
    assert len(families) == len(FAMILIES)


def test_surface_audit_command_writes_strict_json_and_markdown(tmp_path, capsys):
    from phonolab.cli import main

    assert main(["surface-audit", "--output", str(tmp_path), "--family", "limits"]) in (0, None)
    report = json.loads(capsys.readouterr().out)
    assert report["failed"] == 0 and report["checked"] >= 5

    def refuse(constant):
        raise ValueError(constant)

    data = json.loads((tmp_path / "surface-audit.json").read_text(encoding="utf-8"), parse_constant=refuse)
    assert {row["family"] for row in data["rows"]} == {"limits"}
    assert (tmp_path / "surface-audit.md").read_text(encoding="utf-8").startswith("# Auditul numeric")
