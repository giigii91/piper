"""Remedierile C3 ale etapei C: cele trei defecte găsite în verificarea independentă a versiunii 88ded3a.

1. Calibrarea statistică sub dependență temporală (permutarea în interiorul înregistrării nu păstrează
   autocorelația: 60-70% falsuri pozitive la AR(1) 0,9-0,95).
2. ``long_tracks`` număra punctele curate totale, nu o secvență consecutivă.
3. ``peak_persistence`` transforma lipsa dovezilor curate într-un 0 aparent valid.

Fiecare test reproduce defectul (condiția care pica pe 88ded3a) și verifică remedierea."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from phonolab import surfaces
from phonolab.context import ContextTable, context_dependence, neighbour_effect
from phonolab.measurement import UNRESOLVED, MeasureConfig, analyze
from phonolab.surfaces import ABSENT, PRESENT, UNMEASURABLE

RATE = 16000


# --------------------------------------------------------------------------- 1. statistics under dependence

def _ar1(n, rho, rng):
    x = np.empty(n)
    x[0] = rng.standard_normal()
    noise = rng.standard_normal(n)
    for i in range(1, n):
        x[i] = rho * x[i - 1] + np.sqrt(1 - rho ** 2) * noise[i]
    return x


def _user_design(rng, rho, effect=0.0, sources=20, per=40):
    """The design of the independent check: 20 recordings x 40 observations, A = the first 20, B = the last
    20 (labels ordered in time), constant 70 ms duration, stationary AR(1) noise."""
    y = np.concatenate([_ar1(per, rho, rng) for _ in range(sources)])
    groups = np.tile(np.array(["A"] * (per // 2) + ["B"] * (per // 2)), sources)
    y = y + effect * (groups == "B")
    sources_ = np.repeat([f"s{i}" for i in range(sources)], per)
    position = np.tile(np.arange(per) * 0.1, sources)
    return y, groups, sources_, position


def _rejections(generate, trials, rng, **kwargs):
    rejected = tested = 0
    for _ in range(trials):
        y, groups, sources, covariates, clusters = generate()
        result = neighbour_effect(y, groups, sources, covariates, clusters=clusters, bootstrap=199,
                                  effect_bootstrap=0, rng=rng, **kwargs)
        if result["status"] == "TESTED":
            tested += 1
            rejected += result["p_value"] <= 0.05
    return rejected, tested


@pytest.mark.parametrize("rho", [0.0, 0.9, 0.95])
def test_autocorrelated_null_with_time_ordered_labels_is_calibrated(rho):
    """Defect 1 as reported: 59/100 and 68/100 false positives at rho 0.9 / 0.95 with the within-recording
    permutation and the F test, while assumptions_ok was always true. The naive test still fails here (the
    design is hard); the wild cluster bootstrap keeps the nominal 5%."""
    rng = np.random.default_rng(20261206)
    naive = 0

    def generate():
        nonlocal naive
        y, groups, sources, _ = _user_design(rng, rho)
        from phonolab.context import _one_way_p
        naive += _one_way_p(y, groups) <= 0.05
        return y, groups, sources, {"duration": np.full(len(y), 0.07)}, None

    rejected, tested = _rejections(generate, 100, rng)
    assert tested == 100
    assert rejected <= 11                     # P(X >= 12 | n=100, p=0.05) < 0.005
    if rho >= 0.9:
        assert naive >= 40                    # the trap is real: ignoring the dependence rejects ~half


def test_position_covariate_keeps_the_null_calibrated_and_gives_power():
    rng = np.random.default_rng(1)
    rejected, tested = _rejections(lambda: (*_user_design(rng, 0.9)[:3], {"position": _user_design(rng, 0.9)[3]}, None), 100, rng)
    assert tested == 100 and rejected <= 11
    # power: a real 1-SD neighbour effect under strong autocorrelation, and 0.5 SD under weak
    hits = sum(neighbour_effect(*(lambda d: (d[0], d[1], d[2], {"position": d[3]}))(_user_design(rng, 0.9, 1.0)),
                                bootstrap=199, effect_bootstrap=0, rng=rng)["p_value"] <= 0.05 for _ in range(40))
    assert hits >= 36
    hits = sum(neighbour_effect(*_user_design(rng, 0.0, 0.5)[:3], bootstrap=199, effect_bootstrap=0, rng=rng)["p_value"] <= 0.05
               for _ in range(40))
    assert hits >= 32


def test_unbalanced_groups_ordered_in_time_are_calibrated():
    rng = np.random.default_rng(2)

    def generate():
        ys, groups, sources, positions = [], [], [], []
        for source in range(25):
            labels = np.sort(rng.choice(["a", "b", "c"], 40, p=[0.8, 0.15, 0.05]))[::1 if source % 2 else -1]
            ys.append(_ar1(40, 0.9, rng))
            groups.append(labels)
            sources.append(np.full(40, source))
            positions.append(np.arange(40) * 0.1)
        return (np.concatenate(ys), np.concatenate(groups), np.concatenate(sources),
                {"position": np.concatenate(positions)}, None)

    rejected, tested = _rejections(generate, 200, rng)
    assert tested >= 150 and rejected / tested <= 0.085


def test_session_dependence_needs_the_session_as_cluster():
    """Recordings of one session share a drift over time: they are not independent. Clustering by recording
    is then invalid (documented as UNVERIFIED on the corpus); clustering by session is calibrated."""
    rng = np.random.default_rng(3)

    def generate(by_session):
        ys, groups, sources, clusters = [], [], [], []
        for session in range(14):
            drift = _ar1(40, 0.95, rng)
            for member in range(4):
                ys.append(drift + 0.5 * rng.standard_normal(40) + rng.normal())
                groups.append(np.array(["A"] * 20 + ["B"] * 20))
                sources.append(np.full(40, session * 4 + member))
                clusters.append(np.full(40, session))
        return (np.concatenate(ys), np.concatenate(groups), np.concatenate(sources), {},
                np.concatenate(clusters) if by_session else None)

    wrong, tested_wrong = _rejections(lambda: generate(False), 100, rng)
    right, tested_right = _rejections(lambda: generate(True), 200, rng)
    assert wrong / tested_wrong >= 0.2                     # dependence between recordings breaks the test
    assert tested_right == 200 and right <= 17


def test_duration_confound_is_adjusted_and_flagged():
    rng = np.random.default_rng(4)

    def generate(adjust):
        ys, groups, sources, durations = [], [], [], []
        for source in range(25):
            labels = rng.choice(["A", "B"], 30)
            duration = np.where(labels == "B", 0.12, 0.07) + rng.uniform(-0.03, 0.03, 30)
            ys.append(20 * duration + rng.standard_normal(30))
            groups.append(labels)
            sources.append(np.full(30, source))
            durations.append(duration)
        return (np.concatenate(ys), np.concatenate(groups), np.concatenate(sources),
                {"duration": np.concatenate(durations)} if adjust else {}, None)

    adjusted, tested = _rejections(lambda: generate(True), 200, rng)
    assert tested == 200 and adjusted <= 17
    unadjusted, _ = _rejections(lambda: generate(False), 50, rng)
    assert unadjusted >= 40                                # the duration effect would be called a neighbour effect
    # neighbour identity fully determined by duration: the data cannot separate them
    y, groups, sources, covariates, _ = generate(True)
    covariates = {"duration": (groups == "B").astype(float) * 0.05 + 0.07}
    result = neighbour_effect(y, groups, sources, covariates, bootstrap=19, effect_bootstrap=0, rng=rng)
    assert result["status"] == "INSUFFICIENT" and "confounded" in result["reason"]


def test_heavy_tails_and_heteroscedastic_recordings_are_calibrated():
    rng = np.random.default_rng(5)

    def generate():
        ys, groups, sources = [], [], []
        for source in range(20):
            ys.append(rng.standard_t(3, 30) * rng.uniform(0.2, 3.0))
            groups.append(rng.choice(["A", "B", "C"], 30))
            sources.append(np.full(30, source))
        return np.concatenate(ys), np.concatenate(groups), np.concatenate(sources), {}, None

    rejected, tested = _rejections(generate, 200, rng)
    assert tested == 200 and rejected <= 17


@pytest.mark.parametrize("rho", [0.0, 0.8])
def test_effect_interval_covers_the_true_within_recording_share(rho):
    """The effect is re-estimated (bias-corrected with the robust covariance) inside every cluster
    bootstrap replicate; the interval covers the true share of within-recording variance."""
    rng = np.random.default_rng(6)
    n, delta = 30, 1.0
    lags = np.abs(np.subtract.outer(np.arange(n), np.arange(n)))
    within = 1 - (np.sum(rho ** lags) - n) / (n * (n - 1)) if rho else 1.0      # E[within-recording variance]
    truth = delta ** 2 / 4 / (delta ** 2 / 4 + within)
    covered, estimates = 0, []
    for _ in range(100):
        ys, groups, sources = [], [], []
        for source in range(30):
            labels = rng.choice(["A", "B"], n)
            noise = rng.standard_normal(n) if rho == 0 else _ar1(n, rho, rng)
            ys.append(rng.normal() + delta * (labels == "B") + noise)
            groups.append(labels)
            sources.append(np.full(n, source))
        result = neighbour_effect(np.concatenate(ys), np.concatenate(groups), np.concatenate(sources),
                                  bootstrap=0, effect_bootstrap=300, rng=rng)
        low, high = result["effect_ci95"]
        covered += low <= truth <= high
        estimates.append(result["effect"])
    assert covered >= 86
    assert abs(np.mean(estimates) - truth) < 0.02


def test_bias_correction_removes_the_null_effect_of_many_small_recordings():
    rng = np.random.default_rng(7)
    raw, corrected = [], []
    for _ in range(40):
        sources = np.repeat(np.arange(60), 2)
        groups = rng.choice(["p", "t", "k", "s", "n", "r"], 120)
        y = np.repeat(rng.normal(0, 1, 60), 2) + rng.standard_normal(120)
        result = neighbour_effect(y, groups, sources, bootstrap=0, effect_bootstrap=0, min_group_clusters=1, rng=rng)
        if result["status"] == "TESTED":
            raw.append(result["effect_uncorrected"])
            corrected.append(result["effect"])
    assert len(raw) >= 30
    assert np.median(raw) > 0.06 and np.median(corrected) < 0.01


def test_insufficient_when_independent_units_are_too_few_or_groups_unseen():
    rng = np.random.default_rng(8)
    y, groups, sources, _ = _user_design(rng, 0.0, sources=8)
    result = neighbour_effect(y, groups, sources, bootstrap=19, rng=rng)
    assert result["status"] == "INSUFFICIENT" and "independent units" in result["reason"]
    # groups that co-occur in only 2 recordings: elsewhere each recording has a single neighbour group, which
    # carries no within-recording information, so both groups are dropped
    y, groups, sources, _ = _user_design(rng, 0.0, sources=20)
    groups = np.where((groups == "B") & ~np.isin(sources, ["s0", "s1"]), "A", groups)
    result = neighbour_effect(y, groups, sources, bootstrap=19, rng=rng)
    assert result["status"] == "INSUFFICIENT" and result["dropped_groups"] == ["A", "B"]
    assert result["informative_clusters_per_group"] == {"A": 2, "B": 2}
    with pytest.raises(ValueError):
        neighbour_effect(y, groups, sources, clusters=np.arange(len(y)) % 3, bootstrap=0)


def _stat_table(rng, *, sources=24, per_source=30, within_effect=0.0, unit=None):
    meta, values = [], []
    groups = np.array(["p", "t", "k"])
    for source in range(sources):
        offset = rng.normal(0, 0.5)              # recording (speaker) level correlated with the neighbour mix
        mix = np.array([0.8, 0.1, 0.1]) if source % 3 == 0 else np.array([0.1, 0.1, 0.8]) if source % 3 == 1 else np.array([1 / 3] * 3)
        for index in range(per_source):
            neighbour = rng.choice(groups, p=mix)
            effect = within_effect * {"p": 0.0, "t": 0.5, "k": 1.0}[neighbour]
            values.append(offset + 2.0 * (mix[0] - mix[2]) + effect + 0.3 * rng.standard_normal())
            meta.append({"label": "a", "prev": str(neighbour), "next": "#", "split": "train",
                         "source_record_id": f"rec{source}", "speaker_unit": unit(source) if unit else f"rec{source}",
                         "speaker_unit_kind": "unverified", "duration_s": rng.uniform(0.05, 0.15),
                         "start": index * 4000, "stop": index * 4000 + 1600, "sample_rate": RATE})
    values = np.asarray(values)[:, None]
    return ContextTable(["internal:res16:value"], values, np.full(values.shape, PRESENT, dtype=np.int8), meta)


def test_pseudo_replication_and_a_real_effect_through_context_dependence():
    table = _stat_table(np.random.default_rng(1))
    result = context_dependence(table, side=("prev",), bootstrap=199, effect_bootstrap=100)
    test = result["tests"][0]
    assert test["naive_p_f"] < 1e-6 and test["verdict"] == "NOT_DETECTED"
    assert result["naive_one_way"]["passed_bh"] == 1 and result["by_mode"]["internal"]["dependent"] == 0
    assert result["covariates"] == ["duration", "position"]
    assert result["inference_status"] == "UNVERIFIED" and result["cluster_by"] == "speaker_unit"
    real = context_dependence(_stat_table(np.random.default_rng(2), within_effect=1.0), side=("prev",),
                              bootstrap=199, effect_bootstrap=200)["tests"][0]
    assert real["verdict"] == "DEPENDENT" and real["p_value"] <= 0.01
    assert real["effect_ci95"][0] > 0.3 and real["effect_ci95"][0] <= real["effect"] <= real["effect_ci95"][1]


def test_cluster_unit_is_the_coarsest_nesting_identity():
    # two recordings per speaker: the speaker is the independent unit (12 speakers)
    table = _stat_table(np.random.default_rng(3), unit=lambda source: f"spk{source // 2}")
    result = context_dependence(table, side=("prev",), bootstrap=99, effect_bootstrap=0)
    assert result["cluster_by"] == "speaker_unit" and result["clusters"] == 12
    assert result["tests"][0]["clusters"] == 12


# --------------------------------------------------------------------------- 2. long_tracks continuity

@pytest.fixture(scope="module")
def sine16():
    t = np.arange(RATE // 2) / RATE
    analysis = analyze(0.3 * np.cos(2 * np.pi * 1000 * t), RATE, MeasureConfig(resolutions_s=(0.016,)))
    resolution = analysis.resolutions[0]
    return resolution, resolution.peaks()


def _track(points, flags=None):
    points = np.asarray(points)
    flags = np.zeros(len(points), dtype=np.int64) if flags is None else np.asarray(flags)
    return {"arrays": {"frame": points, "flags": flags, "frequency": np.full(len(points), 1000.0),
                       "amplitude": np.full(len(points), 0.3)},
            "frequency": {"slope_hz_per_s": np.zeros(len(points))}}


def _surface(sine16, tracks, frames=np.arange(20, 40), checked=None, peaks=None):
    resolution, clean_peaks = sine16
    return surfaces.surface_descriptors(resolution, frames, tracks=tracks, peaks=clean_peaks if peaks is None else peaks,
                                        frame_count=len(resolution.anchors), checked=checked).as_dict()


def test_scattered_clean_points_are_not_a_long_track(sine16):
    """Defect 2 as reported: clean points at interval frames [2, 3, 7, 8, 12] of a 13-point track (the others
    UNRESOLVED) gave long_tracks PRESENT 1.0 (5 clean points in total). The longest run is 2."""
    resolution, _ = sine16
    hop_ms = resolution.spec.hop * 1000 / resolution.sample_rate
    points = np.arange(20, 33)
    flags = np.where(np.isin(points - 20, [2, 3, 7, 8, 12]), 0, UNRESOLVED)
    out = _surface(sine16, [_track(points, flags)])
    assert out["long_tracks"][0] == "UNMEASURABLE"       # flagged points could hide a run: not ABSENT either
    assert out["clean_track_points"] == ("PRESENT", 5.0)  # the non-consecutive information is kept
    assert out["max_consecutive_clean_points"] == ("PRESENT", 2.0)
    assert out["clean_track_duration_ms"] == ("PRESENT", 5 * hop_ms)
    assert out["max_continuous_duration_ms"] == ("PRESENT", 2 * hop_ms)
    assert out["track_interruptions"] == ("PRESENT", 2.0)
    assert out["interruption_duration_ms"] == ("PRESENT", 6 * hop_ms)
    assert out["track_coverage"][1] == pytest.approx(5 / 11)
    # the same points with the track itself having gaps there (no flagged point anywhere): truly no long run
    out = _surface(sine16, [_track(points[[2, 3, 7, 8, 12]])])
    assert out["long_tracks"][0] == "ABSENT"
    assert out["max_consecutive_clean_points"] == ("PRESENT", 2.0) and out["track_interruptions"] == ("PRESENT", 2.0)


def test_a_run_of_consecutive_clean_points_is_a_long_track(sine16):
    out = _surface(sine16, [_track(np.arange(22, 27))])
    assert out["long_tracks"] == ("PRESENT", 1.0)
    assert out["max_consecutive_clean_points"] == ("PRESENT", 5.0)
    assert out["track_interruptions"] == ("PRESENT", 0.0) and out["track_coverage"] == ("PRESENT", 1.0)
    # one UNRESOLVED point in the middle breaks the run
    out = _surface(sine16, [_track(np.arange(22, 27), [0, 0, UNRESOLVED, 0, 0])])
    assert out["long_tracks"][0] == "UNMEASURABLE" and out["max_consecutive_clean_points"] == ("PRESENT", 2.0)
    # a point without multiresolution (mixture) evidence breaks it too
    checked = np.ones(20, dtype=bool)
    checked[4] = False                                   # interval frame 24
    out = _surface(sine16, [_track(np.arange(22, 27))], checked=checked)
    assert out["long_tracks"][0] == "UNMEASURABLE" and out["max_consecutive_clean_points"] == ("PRESENT", 2.0)
    assert out["clean_track_points"] == ("PRESENT", 4.0)
    # a missing frame in the selection (not one hop apart) breaks a run, and with no stretch of 5 selected
    # frames a long track cannot be observed: UNMEASURABLE, not ABSENT
    frames = np.array([20, 21, 22, 23, 25, 26, 27, 28, 30, 31, 32, 33])
    out = _surface(sine16, [_track(frames)], frames=frames)
    assert out["max_consecutive_clean_points"] == ("PRESENT", 4.0) and out["long_tracks"][0] == "UNMEASURABLE"


def test_no_track_candidate_is_evidenced_absence(sine16):
    resolution, peaks = sine16
    none = dataclasses.replace(peaks, **{field.name: getattr(peaks, field.name)[:0] for field in dataclasses.fields(peaks)})
    out = _surface(sine16, [], peaks=none)
    for name in ("tracks", "clean_track_points", "max_consecutive_clean_points", "long_tracks", "track_energy_fraction"):
        assert out[name][0] == "ABSENT", name
    assert out["track_interruptions"][0] == "UNMEASURABLE" and out["track_coverage"][0] == "UNMEASURABLE"


# --------------------------------------------------------------------------- 3. persistence and states

@pytest.fixture(scope="module")
def sine_16_64():
    analysis = analyze(0.3 * np.cos(2 * np.pi * 1000 * np.arange(RATE) / RATE), RATE,
                       MeasureConfig(resolutions_s=(0.016, 0.064)))
    short, long = analysis.resolutions
    return (short, long, surfaces.select_frames(short, 0.2, 0.8, "context"),
            surfaces.select_frames(long, 0.2, 0.8, "context"), short.peaks(), long.peaks())


def _cross(case, peaks_short=None, peaks_long=None, **kwargs):
    short, long, frames_short, frames_long, ps, pl = case
    return surfaces.cross_resolution(short, long, frames_short, frames_long, peaks_short=ps if peaks_short is None else peaks_short,
                                     peaks_long=pl if peaks_long is None else peaks_long, **kwargs).as_dict()


def test_unresolved_long_peaks_make_persistence_unmeasurable_not_zero(sine_16_64):
    """Defect 3 as reported: a 1000 Hz sine at 16/64 ms gives persistence 1.0, but 0.0 (PRESENT) when every
    long peak is UNRESOLVED -- missing clean evidence turned into an apparently valid zero."""
    clean = _cross(sine_16_64)
    assert clean["peak_persistence"] == ("PRESENT", 1.0) and clean["peak_persistence_coverage"] == ("PRESENT", 1.0)
    assert clean["peak_persistence_excluded"] == ("PRESENT", 0.0) and clean["clean_peak_persistence"] == ("PRESENT", 1.0)
    pl = sine_16_64[5]
    flagged = _cross(sine_16_64, peaks_long=dataclasses.replace(pl, flags=np.asarray(pl.flags) | UNRESOLVED))
    assert flagged["peak_persistence"][0] == "UNMEASURABLE"
    assert flagged["peak_persistence_coverage"] == ("PRESENT", 0.0)
    assert flagged["peak_persistence_excluded"][1] > 0
    assert flagged["peak_persist_confirmed"] == ("PRESENT", 0.0) and flagged["peak_absence_confirmed"] == ("PRESENT", 0.0)
    assert flagged["clean_peak_persistence"] == ("PRESENT", 0.0)        # technical indicator only


def test_confirmed_absence_and_partial_coverage(sine_16_64):
    pl = sine_16_64[5]
    moved = _cross(sine_16_64, peaks_long=dataclasses.replace(pl, frequency=np.asarray(pl.frequency) + 2000.0))
    assert moved["peak_persistence"] == ("PRESENT", 0.0) and moved["peak_absence_confirmed"] == ("PRESENT", 1.0)
    assert moved["peak_persistence_coverage"] == ("PRESENT", 1.0)
    frames = np.unique(pl.frame)
    half = np.isin(pl.frame, frames[::2])
    partial = _cross(sine_16_64, peaks_long=dataclasses.replace(pl, flags=np.where(half, np.asarray(pl.flags) | UNRESOLVED, pl.flags)))
    coverage = partial["peak_persistence_coverage"][1]
    assert 0.2 < coverage < 0.8 and partial["peak_persistence"] == ("PRESENT", 1.0)
    assert partial["peak_persist_confirmed"][1] == pytest.approx(coverage)


def test_flagged_candidates_are_excluded_frames_not_zeros(sine16):
    resolution, peaks = sine16
    flagged = dataclasses.replace(peaks, flags=np.asarray(peaks.flags) | UNRESOLVED)
    out = _surface(sine16, [_track(np.arange(22, 27))], peaks=flagged)
    assert out["peaks_per_frame"][0] == "UNMEASURABLE" and out["peak_energy_fraction"][0] == "UNMEASURABLE"
    assert out["peak_frame_coverage"] == ("PRESENT", 0.0) and out["excluded_peak_fraction"] == ("PRESENT", 1.0)
    assert out["track_energy_fraction"][0] == "UNMEASURABLE" and out["track_frame_coverage"] == ("PRESENT", 0.0)
    clean = _surface(sine16, [_track(np.arange(20, 40))])
    assert clean["peaks_per_frame"][1] >= 1 and clean["peak_frame_coverage"] == ("PRESENT", 1.0)
    assert 0.5 < clean["peak_energy_fraction"][1] <= 1 and 0.5 < clean["track_energy_fraction"][1] <= 1
    # half the frames flagged: the fractions are measured on the rest, with the coverage reported
    frames = np.arange(20, 40)
    half = np.isin(peaks.frame, frames[::2])
    partial = _surface(sine16, [_track(np.arange(20, 40))],
                       peaks=dataclasses.replace(peaks, flags=np.where(half, np.asarray(peaks.flags) | UNRESOLVED, peaks.flags)))
    assert partial["peak_frame_coverage"] == ("PRESENT", 0.5)
    assert partial["peak_energy_fraction"][1] == pytest.approx(clean["peak_energy_fraction"][1], rel=0.05)


def test_track_count_change_needs_complete_evidence_on_both_sides(sine_16_64):
    short, long, frames_short, frames_long, ps, pl = sine_16_64
    tracks_short = [_track(frames_short)]
    tracks_long = [_track(frames_long)]
    both = _cross(sine_16_64, tracks_short=tracks_short, tracks_long=tracks_long)
    assert both["track_count_change"] == ("PRESENT", 0.0)
    flagged = dataclasses.replace(pl, flags=np.asarray(pl.flags) | UNRESOLVED)
    out = _cross(sine_16_64, peaks_long=flagged, tracks_short=tracks_short, tracks_long=tracks_long)
    assert out["track_count_change"][0] == "UNMEASURABLE"
    out = _cross(sine_16_64, tracks_short=tracks_short,
                 tracks_long=[_track(frames_long, np.where(np.arange(len(frames_long)) == 0, UNRESOLVED, 0))])
    assert out["track_count_change"][0] == "UNMEASURABLE"


def test_descriptor_catalogue_lists_the_new_descriptors():
    for name in ("clean_track_points", "max_consecutive_clean_points", "clean_track_duration_ms",
                 "max_continuous_duration_ms", "track_interruptions", "interruption_duration_ms", "track_coverage",
                 "peak_frame_coverage", "track_frame_coverage"):
        assert name in surfaces.SURFACE_DESCRIPTORS
    for name in ("peak_persistence_coverage", "peak_persistence_excluded", "peak_persist_confirmed",
                 "peak_absence_confirmed", "clean_peak_persistence"):
        assert name in surfaces.CROSS_DESCRIPTORS
    assert surfaces.SURFACES_REVISION == "C6"
    assert ABSENT != UNMEASURABLE


def test_discrete_descriptor_constant_in_bootstrap_replicates_is_not_a_zero_effect():
    """Found on the real corpus: a count descriptor varying in only a few recordings; cluster bootstrap
    replicates without them have no within-recording variation at all. The share is undefined there (the
    replicate is skipped), never a division by zero or an invented 0."""
    rng = np.random.default_rng(9)
    y, groups, sources = [], [], []
    for source in range(15):
        labels = np.array(["A", "B"] * 10)
        values = np.zeros(20)
        if source < 2:
            values = (labels == "B").astype(float) + (rng.random(20) < 0.3)
        y.append(values); groups.append(labels); sources.append(np.full(20, source))
    result = neighbour_effect(np.concatenate(y), np.concatenate(groups), np.concatenate(sources), bootstrap=99,
                              effect_bootstrap=200, min_group_clusters=1, min_clusters=12, rng=rng)
    assert result["status"] == "TESTED" and np.isfinite(result["effect"])
    assert result["effect_bootstrap_used"] < 200
