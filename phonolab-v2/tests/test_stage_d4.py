"""Etapa D4: traiectorii complete, relații dinamice, succesiuni, corespondențe între rezoluții, faza.

Every case is a synthetic signal with known properties measured through the real chain (STFT -> peaks ->
tracks -> events -> features); no case gives the engine the answer."""

from __future__ import annotations

import math

import numpy as np
import pytest

from phonolab.events import (COMPONENT_FIELDS, _order3, entry_dynamics, measure_events, parse_feature,
                             segment_features, triplet_relations)
from phonolab.measurement import MeasureConfig
from phonolab.surfaces import PRESENT
from phonolab import trajectory as tj

SR = 16000


def _events(x, resolutions=(0.016,), mode="isolated"):
    return measure_events(x, SR, 0, len(x), mode, MeasureConfig(resolutions_s=resolutions))


def _tone(freq_path, amp_path, t, noise=1e-3, seed=0):
    """Tone with the given frequency / amplitude paths plus white noise (a realistic SNR: without any noise
    the per-point model claims an accuracy below the deterministic interference between components)."""
    phase = 2 * np.pi * np.cumsum(freq_path) / SR
    return amp_path * np.sin(phase) + (np.random.default_rng(seed).normal(0, noise, len(t)) if noise else 0.0)


# ----------------------------------------------------------------------------- overlap covariance, GLS

def test_noise_correlation_of_overlapping_frames_matches_the_measurement_chain():
    """Level / frequency errors of frames lag apart correlate as the window / window-derivative
    autocorrelation (white noise through the real chain)."""
    t = np.arange(int(0.4 * SR)) / SR
    level, freq = [], []
    for seed in range(40):
        x = 0.5 * np.sin(2 * np.pi * 1000 * t) + np.random.default_rng(seed).normal(0, 0.05, len(t))
        entry = _events(x)["resolutions"][0]
        tr = np.asarray(entry["trajectories"])
        best = max(np.unique(tr[:, 0]), key=lambda c: (tr[:, 0] == c).sum())
        p = tr[tr[:, 0] == best]
        level.append(p[:, 4] - np.mean(p[:, 4]))
        freq.append(p[:, 3] - np.mean(p[:, 3]))
    n = min(len(v) for v in level)
    L = np.array([v[:n] for v in level])
    F = np.array([v[:n] for v in freq])
    for lag_frames in (1, 4):
        lag = lag_frames * 0.001
        emp_l = np.mean([np.corrcoef(row[:-lag_frames], row[lag_frames:])[0, 1] for row in L])
        emp_f = np.mean([np.corrcoef(row[:-lag_frames], row[lag_frames:])[0, 1] for row in F])
        assert emp_l == pytest.approx(float(tj.noise_correlation(lag, 0.016)), abs=0.08)
        assert emp_f == pytest.approx(float(tj.noise_correlation(lag, 0.016, kind="frequency")), abs=0.08)
    # beyond one window the errors are uncorrelated
    assert float(tj.noise_correlation(0.017, 0.016)) == 0.0


@pytest.mark.parametrize("rate", [0.0, 300.0])
def test_gls_slope_standard_errors_are_calibrated_on_the_real_chain(rate):
    """SE / SD of the GLS frequency and level slopes over seeds (same component span): conservative but
    not grossly (the D3 inflation was 2-8 x too large for the frequency)."""
    t = np.arange(int(0.2 * SR)) / SR
    est = {"frequency": [], "level": []}
    for seed in range(30):
        x = (0.5 * np.sin(2 * np.pi * (440 * t + 0.5 * rate * t ** 2))
             + np.random.default_rng(seed).normal(0, 0.03, len(t)))
        entry = _events(x)["resolutions"][0]
        components, parts, dynamics = entry_dynamics(entry)
        best = int(np.argmax([len(p) for p in parts]))
        d = dynamics[best]
        est["frequency"].append((d["fs"], d["fs_se"]))
        est["level"].append((d["Ls"], d["Ls_se"]))
    for kind, values in est.items():
        a = np.array(values)
        assert np.all(np.isfinite(a))
        ratio = np.mean(a[:, 1]) / np.std(a[:, 0])
        # 30 seeds: the SD itself has a sampling error of ~13 %; spans vary between seeds (a different span is
        # a different estimand, which widens the SD)
        assert 0.7 <= ratio <= 4.5, (kind, ratio)
    assert np.mean(np.array(est["frequency"])[:, 0]) == pytest.approx(rate, abs=6.0)


def test_effective_information_never_counts_overlapping_windows_as_independent():
    hop, window = 0.001, 0.032
    frames = np.arange(0, 20)                       # 20 ms of 32 ms windows: one independent window
    times = frames * hop
    sd = np.full(len(frames), 0.1)
    base = tj._design(times, sd, frames, hop_s=hop, window_s=window, window="blackman-harris", kind="level")
    assert base is None or base["n_eff"] < 2
    d = tj.derivatives(times, 0.5 * times, sd, frames, hop_s=hop, window_s=window, window="blackman-harris",
                       kind="level")
    assert math.isnan(d["d1"])                     # a slope needs two independent observations
    frames = np.arange(0, 200)                      # 200 ms: about six independent windows
    d = tj.derivatives(frames * hop, 0.5 * frames * hop, np.full(200, 0.1), frames, hop_s=hop, window_s=window,
                       window="blackman-harris", kind="level")
    # points a quarter window apart correlate by only ~0.4 (Blackman-Harris): more than one observation per window
    assert 4 < d["n_eff"] < 20 and d["d1"] == pytest.approx(0.5, abs=1e-6)


def test_a_trajectory_no_low_polynomial_describes_has_no_local_derivative():
    """Adequacy test: a vibrato at high SNR is not a polynomial; its derivatives are either taken from a
    higher degree that passes the chi-square test or UNMEASURABLE, never a small SE on a rejected model."""
    hop, window = 0.001, 0.016
    frames = np.arange(0, 400)
    t = frames * hop
    f = 440 + 20 * np.sin(2 * np.pi * 5 * t)
    sd = np.full(len(t), 0.05)
    fits = tj.gls_fits(t, f, sd, frames, hop_s=hop, window_s=window, kind="frequency", degrees=(1, 2, 3, 4, 5))
    assert all(not fits[m]["adequate"] for m in (1, 2, 3, 4, 5) if m in fits)
    d = tj.derivatives(t, f, sd, frames, hop_s=hop, window_s=window, window="blackman-harris", kind="frequency")
    assert math.isnan(d["d1"])                     # the slope changes with every degree: no local slope
    for k in (2, 3):                               # reported only if stable across degrees, then not significant
        assert math.isnan(d[f"d{k}"]) or abs(d[f"d{k}"]) < 2 * d[f"d{k}_se"]


# ----------------------------------------------------------------------------- trajectories

def test_same_aggregates_different_evolution_are_distinguished():
    """Rise-then-fall vs fall-then-rise of the level: equal median frequency and level, opposite shape
    events (first direction, maximum vs minimum, their times)."""
    t = np.arange(int(0.3 * SR)) / SR
    bump = np.exp(-((t - 0.15) / 0.06) ** 2)
    up = _tone(np.full(len(t), 1000.0), 0.02 + 0.2 * bump, t)
    down = _tone(np.full(len(t), 1000.0), 0.22 - 0.2 * bump, t)
    fu, fd = segment_features(_events(up)), segment_features(_events(down))
    key = "isolated:res16:crank1"
    assert fu[f"{key}:f"][1] == pytest.approx(fd[f"{key}:f"][1], abs=1.0)
    assert fu[f"{key}:Ldir1"][1] == 1.0 and fd[f"{key}:Ldir1"][1] == -1.0
    assert fu[f"{key}:Lnmax"][1] == 1.0 and fd[f"{key}:Lnmin"][1] == 1.0
    assert fu[f"{key}:tLmax"][1] == pytest.approx(0.15, abs=0.02)
    assert fd[f"{key}:tLmin"][1] == pytest.approx(0.15, abs=0.02)


def test_frequency_glide_derivatives_and_located_extremes():
    t = np.arange(int(0.36 * SR)) / SR
    f = 800 + 200 * np.exp(-((t - 0.18) / 0.07) ** 2)           # rises to 1000 Hz at 180 ms and falls back
    features = segment_features(_events(_tone(f, np.full(len(t), 0.3), t)))
    key = "isolated:res16:crank1"
    assert features[f"{key}:fnmax"][1] == 1.0
    assert features[f"{key}:tfmax"][1] == pytest.approx(0.18, abs=0.02)
    assert features[f"{key}:fdir1"][1] == 1.0 and features[f"{key}:fdirN"][1] == -1.0
    assert features[f"{key}:fup"][1] > 0.04 and features[f"{key}:fdown"][1] > 0.04


def test_interruptions_of_a_component_are_measured():
    t = np.arange(int(0.3 * SR)) / SR
    amp = np.where((t > 0.12) & (t < 0.16), 0.0, 0.3)
    features = segment_features(_events(_tone(np.full(len(t), 1200.0), amp, t), resolutions=(0.008,)))
    gaps = {k: v for k, v in features.items() if k.endswith(":gapmax")}
    assert gaps and max(v[1] for v in gaps.values()) >= 0.0
    covers = [v[1] for k, v in features.items() if k.endswith(":cover")]
    assert covers and all(0 < c <= 1 for c in covers)


# ----------------------------------------------------------------------------- dynamic relations

def test_approach_and_separation_of_two_components():
    t = np.arange(int(0.3 * SR)) / SR
    x_close = _tone(np.full(len(t), 1000.0), np.full(len(t), 0.2), t) + _tone(2000 - 1500 * t, np.full(len(t), 0.2), t, seed=1)
    x_apart = _tone(np.full(len(t), 1000.0), np.full(len(t), 0.2), t) + _tone(1550 + 1500 * t, np.full(len(t), 0.2), t, seed=1)
    close, apart = segment_features(_events(x_close)), segment_features(_events(x_apart))
    assert close["isolated:res16:crank1~2:appr"] == (PRESENT, -1.0)
    assert apart["isolated:res16:crank1~2:appr"] == (PRESENT, 1.0)
    assert close["isolated:res16:crank1~2:df_s"][1] == pytest.approx(-1500, rel=0.1)
    assert close["isolated:res16:crank1~2:df_s_se"][1] > 0


def test_co_rising_components_and_ratio_of_frequency_slopes():
    t = np.arange(int(0.3 * SR)) / SR
    x = _tone(500 + 400 * t, np.full(len(t), 0.2), t) + _tone(1500 + 1200 * t, np.full(len(t), 0.2), t, seed=1)
    features = segment_features(_events(x))
    assert features["isolated:res16:crank1~2:rsr"][1] == pytest.approx(3.0, rel=0.1)
    assert features["isolated:res16:crank1~2:fcor"][1] > 0.5
    assert features["isolated:res16:crank1~2:fopp"][1] == 0.0


def test_relations_of_three_components_spacing_ratio():
    t = np.arange(int(0.3 * SR)) / SR
    x = sum(0.15 * np.sin(2 * np.pi * k * 300 * t) for k in (1, 2, 3))
    features = segment_features(_events(x, resolutions=(0.032,)))
    sr = features["isolated:res32:crank1~2~3:sr"][1]
    assert sr == pytest.approx(math.log(1.5) / math.log(2), abs=0.01)
    assert features["isolated:res32:crank1~2~3:sr_se"][1] > 0
    info = parse_feature("isolated:res32:crank1~2~3:sr")
    assert info["kind"] == "triplet" and info["triplet"] == (1, 2, 3)
    # the denominator must be distinguishable from zero
    assert math.isnan(triplet_relations({"lr": 1e-6, "lr_se": 1e-3}, {"lr": 0.4, "lr_se": 1e-3})["sr"])


def test_bartlett_effective_size_refuses_correlating_smooth_noise():
    rng = np.random.default_rng(1)
    n = 60
    x = np.cumsum(rng.standard_normal(n))      # random walks: strongly autocorrelated, independent
    y = np.cumsum(rng.standard_normal(n))
    r, n_b = tj.bartlett(x, y)
    assert n_b < n
    white = tj.bartlett(rng.standard_normal(n), rng.standard_normal(n))
    assert white[1] > 0.6 * n and math.isfinite(white[0])


# ----------------------------------------------------------------------------- event orders

def test_event_order_is_tri_state_with_censoring():
    w = 0.016
    assert _order3(0.10, w / 2, None, 0.20, w / 2, None, w) == 1.0
    assert _order3(0.20, w / 2, None, 0.10, w / 2, None, w) == -1.0
    assert _order3(0.10, w / 2, None, 0.10, w / 2, None, w) == 0.0          # same frame: simultaneous within a window
    assert math.isnan(_order3(0.10, w / 2, None, 0.11, w / 2, None, w))     # inside the bounds: not decidable
    assert math.isnan(_order3(0.0, w / 2, "early", 0.0, w / 2, "early", w))  # both onsets censored
    # an offset censored at the interval end cannot be shown to come before an onset
    assert math.isnan(_order3(0.10, w / 2, "late", 0.30, w / 2, None, w))


def test_onsets_censored_by_the_interval_are_not_ordered():
    t = np.arange(int(0.3 * SR)) / SR
    x = _tone(np.full(len(t), 700.0), np.full(len(t), 0.2), t) + _tone(np.full(len(t), 1900.0), np.full(len(t), 0.2), t, seed=1)
    features = segment_features(_events(x, mode="internal"))
    assert "internal:res16:crank1~2:o_on" not in features
    late = np.where(t > 0.12, 1.0, 0.0)
    x2 = _tone(np.full(len(t), 700.0), np.full(len(t), 0.2), t) + _tone(np.full(len(t), 1900.0), 0.2 * late, t, seed=1)
    features = segment_features(_events(x2, mode="internal"))
    assert features["internal:res16:crank1~2:o_on"] == (PRESENT, 1.0)
    assert features["internal:res16:crank1~2:ovl"][1] < 0.75


# ----------------------------------------------------------------------------- cross-resolution

def test_many_to_one_correspondence_is_kept_as_a_group():
    """Two components at the long window seen as one at the short window: a group with its energy and
    frequency centre, never a forced one-to-one match (component tables of two resolutions)."""
    from phonolab.events import CF, CLUSTER_FIELDS, TRAJECTORY_FIELDS

    def row(f, level, se=0.5):
        r = np.zeros(len(COMPONENT_FIELDS))
        r[CF["frequency_hz"]], r[CF["frequency_se_hz"]], r[CF["level_db"]], r[CF["level_se_db"]] = f, se, level, 0.5
        r[CF["first_s"]], r[CF["last_s"]] = 0.0, 0.2
        return r

    def entry(label, window, rows):
        return {"label": label, "frames": 100, "lobe_hz": 4 / window, "hop_s": 0.001, "window_s": window,
                "window": "blackman-harris", "components": np.array(rows), "complete": True,
                "trajectories": np.zeros((0, len(TRAJECTORY_FIELDS))), "clusters": np.zeros((0, len(CLUSTER_FIELDS))),
                "bands": np.zeros(0), "band_states": np.zeros(0, dtype=np.int8), "regions": np.zeros((0, 4)),
                "transients": np.zeros(0), "energy_db": -20.0}

    events = {"mode": "isolated", "duration_s": 0.2,
              "resolutions": [entry("64", 0.064, [row(1000, -20), row(1100, -20), row(2500, -26)]),
                              entry("8", 0.008, [row(1050, -17), row(2500, -26)])]}
    features = segment_features(events)
    assert features["isolated:x64~8:many_one_count"] == (PRESENT, 1.0)
    assert features["isolated:x64~8:matched_count"] == (PRESENT, 1.0)
    assert features["isolated:x64~8:brank1:gn_count"] == (PRESENT, 2.0)
    assert features["isolated:x64~8:brank1:gdL"][1] == pytest.approx(-17 - (-20 + 10 * math.log10(2)), abs=1e-9)
    assert features["isolated:x64~8:brank1:glf"][1] == pytest.approx(0.0, abs=1e-9)
    assert "isolated:x64~8:crank1:lf" not in features and "isolated:x64~8:crank3:lf" in features
    assert parse_feature("isolated:x64~8:brank1:gdL")["selector"] == "brank"
    # inconsistent energy: frequency and time agree but the level differs by far more than its uncertainty
    events["resolutions"][1]["components"] = np.array([row(1050, -17), row(2500, -46)])
    features = segment_features(events)
    assert features["isolated:x64~8:inconsistent_count"][1] >= 1
    assert "isolated:x64~8:crank3:lf" not in features


def test_one_to_one_correspondence_carries_uncertainty_and_reliability():
    t = np.arange(int(0.3 * SR)) / SR
    x = 0.1 * np.cos(2 * np.pi * 2500 * t) + 1e-4 * np.random.default_rng(0).standard_normal(len(t))
    features = segment_features(_events(x, resolutions=(0.016, 0.064)))
    assert features["isolated:x64~16:matched_count"] == (PRESENT, 1.0)
    assert features["isolated:x64~16:crank1:lf_se"][1] > 0
    assert 0 <= features["isolated:x64~16:crank1:match_reliab"][1] <= 1


# ----------------------------------------------------------------------------- phase, group delay

def test_group_delay_of_a_stationary_component_is_near_zero_and_stored():
    t = np.arange(int(0.3 * SR)) / SR
    x = 0.3 * np.sin(2 * np.pi * 1000 * t)
    events = _events(x)
    tr = np.asarray(events["resolutions"][0]["trajectories"])
    assert tr.shape[1] == 8                                   # group delay stored per point (revision D4)
    features = segment_features(events)
    assert abs(features["isolated:res16:crank1:gd"][1]) < 0.001
    assert features["isolated:res16:crank1:phv"][1] < 5


def test_phase_jump_is_located():
    t = np.arange(int(0.3 * SR)) / SR
    phase = 2 * np.pi * 1000 * t + np.where(t > 0.15, np.pi / 2, 0.0)
    # the frames around the discontinuity are not clean: the jump is measured across the interruption
    features = segment_features(_events(0.3 * np.sin(phase) + 1e-3 * np.random.default_rng(2).standard_normal(len(t))))
    assert features["isolated:res16:crank1:phj"][1] >= 1
    assert features["isolated:res16:crank1:tphj"][1] == pytest.approx(0.15, abs=0.02)


def test_component_table_slopes_are_the_gls_values():
    t = np.arange(int(0.3 * SR)) / SR
    entry = _events(_tone(800 + 500 * t, np.full(len(t), 0.3), t, noise=3e-3))["resolutions"][0]
    components, parts, dynamics = entry_dynamics(entry)
    assert components.shape[1] == len(COMPONENT_FIELDS)
    from phonolab.events import CF
    i = int(np.argmax([len(p) for p in parts]))
    assert components[i, CF["frequency_slope_hz_per_s"]] == dynamics[i]["fs"]
    assert components[i, CF["frequency_slope_hz_per_s"]] == pytest.approx(500, rel=0.05)


# ----------------------------------------------------------------------------- checkpoint, ledger, RESUME

def _ledger_columns(seed=9, components=6):
    from test_stage_d3 import synthetic_design

    design, ui, li, _, rng = synthetic_design(units=40, labels=5, seed=seed)
    n = len(ui)
    present = np.ones(n, bool)
    F = "internal:res16"
    columns = {}
    for k in range(1, components + 1):
        columns[f"{F}:crank{k}:f"] = (300 * k + 30 * rng.normal(size=40)[ui] + 40 * li + rng.normal(0, 5, n), present)
        columns[f"{F}:crank{k}:L"] = (rng.normal(0, 5, 40)[ui] + 3 * li + rng.normal(0, 1, n), present)
    return columns, design


def test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests(tmp_path):
    from phonolab.stage_d import Checkpoint, StageDError

    (tmp_path / "cache").mkdir()
    (tmp_path / "cache" / "events.sqlite").write_bytes(b"")
    with pytest.raises(StageDError):
        Checkpoint(tmp_path / "cache", {"x": 1})
    store = Checkpoint(tmp_path / "ck", {"x": 1})
    store.save("point", {"v": 1})
    assert Checkpoint(tmp_path / "ck", {"x": 1}).load("point") == {"v": 1}
    manifest = tmp_path / "ck" / f"{store.key}-manifest.json"
    import json

    data = json.loads(manifest.read_text())
    data["material"] = {"x": 2}
    manifest.write_text(json.dumps(data))
    with pytest.raises(StageDError):
        Checkpoint(tmp_path / "ck", {"x": 1})


def test_a_phase_computed_by_another_algorithm_revision_is_not_reused(tmp_path, monkeypatch):
    from phonolab import stage_d

    store = stage_d.Checkpoint(tmp_path, {"x": 1})
    store.save("cancellation-b10", {"v": 1})
    store.save("point", {"v": 2})
    real = stage_d.code_fingerprint
    monkeypatch.setattr(stage_d, "code_fingerprint",
                        lambda modules: real(modules) if "cancellation" not in modules else "changed")
    again = stage_d.Checkpoint(tmp_path, {"x": 1})
    assert again.load("point") == {"v": 2}               # its modules did not change
    assert again.load("cancellation-b10") is None        # the search code changed: recomputed


def test_digests_cover_labels_metadata_and_aggregated_values():
    from phonolab.stage_d import context_digest, eventset_digest
    from test_stage_d import _eventset

    eventset = _eventset(units=14)
    base = eventset_digest(eventset)
    for field, value in (("label", "zz"), ("speaker_unit", "other"), ("duration_s", 9.0), ("position", "final")):
        meta = [dict(m) for m in eventset.meta]
        meta[0][field] = value
        changed = type(eventset)(eventset.names, eventset.rows, eventset.cols, eventset.values, eventset.states, meta,
                                 eventset.clusters, eventset.stats)
        assert eventset_digest(changed) != base, field
    revised = type(eventset)(eventset.names, eventset.rows, eventset.cols, eventset.values, eventset.states, eventset.meta,
                             eventset.clusters, {**eventset.stats, "features_revision": "other"})
    assert eventset_digest(revised) != base

    class Table:
        names = ["a", "b"]
        values = np.zeros((3, 2))
        states = np.ones((3, 2), dtype=np.int8)
        meta = [{"segment_id": "s1"}, {"segment_id": "s2"}, {"segment_id": "s3"}]

    first = context_digest(Table)
    Table.values = np.ones((3, 2))
    assert context_digest(Table) != first


def test_relation_ledger_continues_a_larger_budget_without_repeating(tmp_path):
    from phonolab.cancellation import split_units
    from phonolab.stage_d import RelationLedger, cancellation

    columns, design = _ledger_columns()
    discovery, held = split_units(design.unit)
    kw = dict(unit_mode="source_recording", top=4, bootstrap=20, test_bootstrap=49, min_units=12, workers=1,
              discovery=discovery, held_out=held, exploration=0.1, schedule_block=40)
    ledger = RelationLedger(tmp_path / "rel.sqlite", "code")
    first = cancellation(columns, design, list(columns), budget=40, ledger=ledger, **kw)
    assert first["summary"]["resumed_from_ledger"] == 0 and ledger.count() >= 40
    count_after_first = ledger.count()
    second = cancellation(columns, design, list(columns), budget=80, ledger=ledger, **kw)
    summary = second["summary"]
    assert summary["resumed_from_ledger"] >= 40               # nothing evaluated twice
    assert ledger.count() > count_after_first
    names_first = {s["name"] for s in first["discovery"]}
    assert names_first <= {s["name"] for s in second["discovery"]}
    # identical budget: everything comes from the ledger and the results are identical
    third = cancellation(columns, design, list(columns), budget=80, ledger=ledger, **kw)
    assert third["summary"]["resumed_from_ledger"] == len(third["discovery"])
    assert [s["name"] for s in third["discovery"]] == [s["name"] for s in second["discovery"]]
    ledger.close()


def test_an_interrupted_search_resumes_from_inside(tmp_path, monkeypatch):
    from phonolab import stage_d
    from phonolab.cancellation import split_units

    columns, design = _ledger_columns(seed=4, components=12)
    discovery, held = split_units(design.unit)
    kw = dict(unit_mode="source_recording", top=4, bootstrap=20, test_bootstrap=49, min_units=12, workers=1,
              discovery=discovery, held_out=held, exploration=0.1, budget=600, schedule_block=600)
    reference = stage_d.cancellation(columns, design, list(columns), **kw)
    ledger = stage_d.RelationLedger(tmp_path / "rel.sqlite", "code")
    real, calls = stage_d._discover_chunk, {"n": 0}

    def failing(chunk):
        calls["n"] += 1
        if calls["n"] > 9:                                    # after the first committed part (8 chunks of 32)
            raise RuntimeError("interrupted")
        return real(chunk)

    monkeypatch.setattr(stage_d, "_discover_chunk", failing)
    with pytest.raises(RuntimeError):
        stage_d.cancellation(columns, design, list(columns), ledger=ledger, **kw)
    committed = ledger.count()
    assert 0 < committed < len(reference["discovery"])
    monkeypatch.setattr(stage_d, "_discover_chunk", real)
    resumed = stage_d.cancellation(columns, design, list(columns), ledger=ledger, **kw)
    assert resumed["summary"]["resumed_from_ledger"] == committed
    assert [s["name"] for s in resumed["discovery"]] == [s["name"] for s in reference["discovery"]]
    assert [s["status"] for s in resumed["discovery"]] == [s["status"] for s in reference["discovery"]]
    ledger.close()


@pytest.fixture(scope="module")
def phase_audit():
    from phonolab.phase_audit import phase_sensitivity

    return phase_sensitivity(resolutions=(0.032, 0.064), signals=("steady", "reset"))


def test_phase_audit_covers_every_phase_property_and_transform(phase_audit):
    from phonolab.phase_audit import DIFFERENCE_PROPERTIES, PHASE_PROPERTIES, TRANSFORMS

    props = phase_audit["properties"]
    # D5: the differences between two components are audited too (compensating relations)
    assert set(props) == set(PHASE_PROPERTIES) | {f"{p}|diff" for p in DIFFERENCE_PROPERTIES}
    for name in ("gd|diff", "phc|diff", "phv|diff"):
        assert props[name]["features"] > 0 and set(props[name]["by_transform"]) == set(TRANSFORMS), name
    for name in ("phc", "rph_angle", "rph_R", "phv", "phj", "apc", "gd", "gd_sd"):
        assert props[name]["features"] > 0, name
        assert set(props[name]["by_transform"]) == set(TRANSFORMS), name
        assert props[name]["resolution_dependent"] is not None, name


def test_phase_audit_gain_never_moves_a_phase_property(phase_audit):
    for name, item in phase_audit["properties"].items():
        assert not {"gain0.5", "gain2"} & set(item["sensitive_to"]), name


def test_relative_phase_depends_on_polarity_not_on_the_time_origin(phase_audit):
    from phonolab.phase_audit import recording_sensitive_properties

    props = phase_audit["properties"]
    assert "polarity" in props["rph_angle"]["sensitive_to"] and props["rph_angle"]["recording_sensitive"]
    assert not {"shift37", "shift211"} & set(props["rph_angle"]["sensitive_to"])
    for name in ("phc", "gd", "gd_on", "gd_off"):
        assert not props[name]["recording_sensitive"], name
    assert {"rph_c", "rph_s"} <= recording_sensitive_properties(phase_audit)


def test_phase_audit_tolerance_includes_the_measurement_spread():
    from phonolab.phase_audit import _change, _tolerance

    assert _change("angle", 3.1, -3.1) < 0.1                        # wrapped
    assert _change("ratio", 1.0, 4.0) > _tolerance("ratio", 0.032)  # a factor of 4 is a change
    assert _tolerance("time", 0.032) == pytest.approx(0.002)


def _harmonic_series_field(seed=21):
    """Three labels, every unit says each one: p0 harmonic throughout (series tilt -6 dB/octave, rising
    intonation of 300 cents/s); p1 periodicity APPEARS after the first third (three unrelated components then a
    harmonic series); p2 aperiodic, always with a component near 3 kHz (recurrent aperiodic band)."""
    from phonolab.harmonics import harmonic_analysis
    from phonolab.stage_d import EventSet
    from phonolab.stage_d_audit import synthetic_design

    rng = np.random.default_rng(seed)
    design, ui, li, _, _ = synthetic_design(units=30, labels=3, reps=6, seed=seed)
    n = len(ui)
    rows, meta = [], []
    cents = 300 / 1200 * math.log(2)
    for i in range(n):
        comps = []                                        # (f, L, ton, toff, fs)
        if li[i] == 0:
            g = rng.uniform(100, 160)
            for m in (1, 2, 3, 4, 6):
                comps.append((g * m, 60 - 6 * math.log2(m) + rng.normal(0, 0.3), 0.0, 0.3, g * m * cents))
        elif li[i] == 1:
            for f in rng.uniform(150, 2000, 3):
                comps.append((f, 50.0, 0.0, 0.09, math.nan))
            g = rng.uniform(100, 160)
            for m in (1, 2, 3, 4, 5):
                comps.append((g * m, 55 - 3 * math.log2(m), 0.12, 0.3, math.nan))
        else:
            comps = [(rng.uniform(2900, 3050), 45.0, 0.0, 0.3, math.nan)]
            comps += [(f, 45.0, 0.0, 0.3, math.nan) for f in rng.uniform(150, 2000, 2)]
        row = {}
        for k, (f, L, a, b, fs) in enumerate(sorted(comps), 1):
            p = f"internal:res64:crank{k}:"
            row.update({p + "f": (PRESENT, float(f)), p + "f_se": (PRESENT, 0.5), p + "L": (PRESENT, float(L)),
                        p + "L_se": (PRESENT, 0.5), p + "ton": (PRESENT, a), p + "toff": (PRESENT, b)})
            if math.isfinite(fs):
                row[p + "fs"], row[p + "fs_se"] = (PRESENT, float(fs)), (PRESENT, 0.05 * abs(fs))
        rows.append(row)
        meta.append({"label": design.label[i], "segment_id": str(i)})
    es = EventSet.from_rows(rows, meta)
    return harmonic_analysis(es, np.arange(n), design, np.ones(n, bool), modes=("internal",), resolutions=["res64"],
                             null_rounds=10)["internal:res64"]


def test_harmonic_series_amplitudes_and_intonation_are_measured():
    r = _harmonic_series_field()
    series = r["series_amplitudes"]["p0"]
    assert series["segments_fitted"] > 0.9 * series["harmonic_segments"]
    assert abs(series["tilt_db_per_octave_median"] + 6) < 0.5 and series["share_falling"] > 0.9
    assert series["missing_fundamental_share"] < 0.1
    assert series["relative_level_db_by_order"][2]["median"] == pytest.approx(-6, abs=0.6)
    ton = r["intonation"]["p0"]
    assert ton["share_rising"] > 0.9 and abs(ton["cents_per_s_median"] - 300) < 1
    assert r["intonation"]["p1"]["slope_unmeasurable_share"] == 1.0     # no slope given: unmeasurable, not flat


def test_appearance_of_periodicity_and_recurrent_aperiodic_band():
    r = _harmonic_series_field()
    sub = r["periodicity_subintervals"]
    assert sub["p1"]["share_appearance"] > 0.8 and sub["p1"]["change_binomial_p_segments_as_independent"] < 1e-6
    # D5: the units are the clusters (segments of one speaker are not independent)
    clustered = sub["p1"]["change_unit_clustered"]
    assert clustered["units"] >= 5 and clustered["p_one_sided"] < 0.01
    assert sub["p0"]["share_always_harmonic"] > 0.8 and sub["p0"]["share_disappearance"] < 0.1
    ap = r["aperiodic_recurrence"]
    assert "p2" in ap["labels_with_recurrent_aperiodic"]
    best = [t for t in ap["top"] if t["label"] == "p2"][0]
    assert 2800 <= best["band_hz"][0] <= 3050 and best["positive"] >= 25
    assert "p0" not in ap["labels_with_recurrent_aperiodic"]
    assert "p2" in r["labels_without_harmonic_evidence"]
    assert r["undecidable"]["p2"]["fewer_than_3_components"] == 0.0


def test_co_evolution_uses_the_instantaneous_ratio():
    from phonolab.harmonics import co_evolution

    n = 200
    rng = np.random.default_rng(3)
    near = {"lr": np.full(n, math.log(2.0)), "lr_s": rng.normal(0, 0.1, n), "lr_s_se": np.full(n, 0.1),
            "rsr": rng.normal(1, 0.02, n), "rsr_se": np.full(n, 0.02), "fcof": np.full(n, 0.9), "fopp": np.zeros(n)}
    far = {"lr": np.full(n, math.log(1.41)), "lr_s": rng.normal(2, 0.1, n), "lr_s_se": np.full(n, 0.1),
           "rsr": rng.normal(0.3, 0.02, n), "rsr_se": np.full(n, 0.02), "fcof": np.full(n, 0.4), "fopp": np.full(n, 0.3)}
    out = co_evolution({"a:lr": near, "b:lr": far})
    assert out["near_integer"]["lr_s_stationary_share"] > 0.9 and out["far_from_integer"]["lr_s_stationary_share"] < 0.05
    assert out["near_integer"]["rsr_one_share"] > 0.9 and out["far_from_integer"]["rsr_one_share"] == 0.0
    assert out["near_integer"]["fcof_median"] == 0.9 and out["near_integer"]["fco_n"] == 0
    legacy = co_evolution({"x": (np.full(5, math.log(3.0)), np.full(5, 0.8))})
    assert legacy["near_integer"]["fco_median"] == 0.8


def test_uncertainty_inventory_classifies_every_family():
    from phonolab.uncertainty import inventory, status_of

    names = ["isolated:res32:crank1:f", "isolated:res32:crank1:f_se", "isolated:res32:crank1:tmax",
             "isolated:res32:crank1~2:o_on", "isolated:res32:crank1:fnmax", "isolated:res32:crank1~2:fcor",
             "isolated:res32:crank1~2:lr", "isolated:res32:crank1~2:lr_se", "isolated:res32:crank1:fs"]
    pool = set(names)
    assert status_of("isolated:res32:crank1:f", pool) == "PROPAGATED"
    assert status_of("isolated:res32:crank1:f_se", pool) == "IS_UNCERTAINTY"
    assert status_of("isolated:res32:crank1:tmax", pool) == "SE_NAMED_MISSING"      # tmax_se not in the set
    assert status_of("isolated:res32:crank1~2:o_on", pool) == "BOUNDED"
    assert status_of("isolated:res32:crank1:fnmax", pool) == "DISCRETE"
    assert status_of("isolated:res32:crank1~2:fcor", pool) == "UNDETERMINED"
    inv = inventory(names, aggregated_names=["internal:res16:centroid_hz"])
    assert "pair:fcor" in inv["families_without_propagated_se"]
    assert "aggregated:centroid_hz" in inv["undetermined_families"]
    assert inv["families"]["pair:lr"] == {"PROPAGATED": 1}


def test_verdict_of_a_predicted_standard_error():
    from phonolab.uncertainty import _verdict

    assert _verdict(12, 1.0, 1.0) == "CONSISTENT"
    assert _verdict(12, 3.0, 1.0) == "UNDERESTIMATED"
    assert _verdict(12, 0.1, 1.0) == "OVERESTIMATED"
    assert _verdict(12, 0.0, 0.0) == "CONSISTENT" and _verdict(12, 0.1, 0.0) == "UNDERESTIMATED"   # no epsilon


def test_propagated_standard_errors_are_never_anti_conservative_under_noise():
    """The whole chain on independent noise realisations: no feature and no grammar relation whose spread
    exceeds its predicted SE (chi-square at 0.001). Before D4 the peak time (plateau), the pair means of a
    vibrato (frame selection) and an interfered partial's offset (dropout) were up to 12 x too precise."""
    from phonolab.uncertainty import perturbation_sensitivity

    r = perturbation_sensitivity(signals=("vibrato", "steady"), resolutions=(0.016, 0.032), realizations=10,
                                 relations=300, seed=1)
    assert r["features"]["compared"] > 300 and r["relations"]["compared"] > 100
    assert r["features"].get("underestimated", 0) == 0, r["features"]
    assert r["relations"].get("underestimated", 0) == 0, r["relations"]


def test_peak_time_and_undemonstrated_offset_carry_their_plateau_and_edge_bounds():
    t = np.arange(int(0.3 * SR)) / SR
    x = _tone(np.full(len(t), 700.0), np.where(t < 0.18, 0.3, 0.0), t)       # flat, ends abruptly at 180 ms
    ev = _events(x, resolutions=(0.016,))
    entry = ev["resolutions"][0]
    comps, _, dyn = entry_dynamics(entry)
    i = int(np.argmin(np.abs(comps[:, COMPONENT_FIELDS.index("frequency_hz")] - 700)))
    d = dyn[i]
    assert d["tmax_se"] > 0.05                                   # flat top: located only to its plateau
    # the level does not fall before the end (abrupt stop): the offset is not demonstrated
    assert d["toff_se"] >= 0.1
    # the tone starts with the interval: its first clean point comes later (zero-padded first frames) and the
    # bound reaches back to the interval start, never beyond what the edge allows
    first = comps[i, COMPONENT_FIELDS.index("first_s")]
    assert first - entry["first_frame_s"] <= d["ton_se"] <= first - entry["first_frame_s"] + entry["window_s"] / 2 + 1e-12


def test_mixed_event_chains_require_the_same_middle_event():
    from phonolab.grammar import evaluate, extend_chains, generate

    stem = "isolated:res32:crank"
    names = [f"{stem}1~2:o_on_max", f"{stem}2~3:o_max", f"{stem}2~3:o_on", f"{stem}3~4:o_max_on"]
    chains = [r for r in generate(names) if r["op"] == "chain"]
    got = {r["name"] for r in chains}
    assert "isolated:res32:crank1<2<3:o_on_max+o_max" in got              # on(1) < max(2) < max(3)
    assert not any("o_on_max+o_on" in n for n in got)                        # max(2) is not on(2)
    longer = {r["name"] for r in extend_chains(chains, set(names))}
    assert "isolated:res32:crank1<2<3<4:o_on_max+o_max+o_max_on" in longer   # ... < max(3) < on(4)
    rel = next(r for r in chains if r["name"].endswith("o_on_max+o_max"))
    cols = {rel["inputs"][0]: (np.array([1.0, 1.0, -1.0, 1.0]), np.ones(4, bool)),
            rel["inputs"][1]: (np.array([1.0, -1.0, -1.0, 0.0]), np.ones(4, bool))}
    values, _ = evaluate(rel, cols, np.ones(4))
    # D5: distinct states -- strict succession (+1 / -1), mixed directions or simultaneity (2); all links
    # simultaneous is 0 (tests/test_stage_d5.py)
    assert values.tolist() == [1.0, 2.0, -1.0, 2.0]


def test_analytic_limits_scale_with_the_window_and_bound_the_time_frequency_product():
    from phonolab.resolution_study import analytic_limits, minimum_span

    for k in (1, 2):
        ratios = [minimum_span(k, W, 0.001, "blackman-harris", "frequency") / W for W in (0.016, 0.032, 0.064, 0.128)]
        assert max(ratios) - min(ratios) < 0.1, ratios           # T_min = c_k W
    assert minimum_span(2, 0.032, 0.001) > minimum_span(1, 0.032, 0.001) > minimum_span(0, 0.032, 0.001)
    a = analytic_limits(windows_s=(0.016, 0.064), window_types=("hann", "blackman-harris"), hops=("1ms", "W/4"))
    c = a["constants"]
    # a wider main lobe (Blackman-Harris 4 bins vs Hann 2) needs a larger T x Delta f for the same quantity
    assert c["blackman-harris"]["frequency:slope"]["impossible_below_T_df"] > c["hann"]["frequency:slope"]["impossible_below_T_df"]
    assert {r["hop"] for r in a["table"]} == {"1ms", "W/4"}


def test_no_slope_is_measured_below_its_physical_limit():
    from phonolab.resolution_study import empirical_coverage

    e = empirical_coverage(durations_s=(0.02, 0.08), windows_s=(0.004, 0.016, 0.064), window_types=("blackman-harris",),
                           run_windows_s=(0.004, 0.016, 0.064))
    assert e["measured"] >= 2
    assert e["measured_when_predicted_impossible"] == 0
    assert e["correct_among_measured"] == e["measured"]
    assert e["run_configuration"]["compared"] > 0


def test_coverage_by_duration_reports_the_physically_unmeasurable_share():
    from phonolab.resolution_study import coverage_by_duration, minimum_span
    from phonolab.stage_d import EventSet

    rows, meta = [], []
    limit = minimum_span(1, 0.032, 0.001, "blackman-harris", "frequency")
    for i in range(40):
        span = 0.005 if i % 2 else 0.2
        row = {"internal:res32:crank1:ton": (PRESENT, 0.0), "internal:res32:crank1:toff": (PRESENT, span),
               "internal:res32:crank1:f": (PRESENT, 500.0)}
        if span >= limit:
            row["internal:res32:crank1:fs"] = (PRESENT, 10.0)
        rows.append(row)
        meta.append({"label": "a", "segment_id": str(i)})
    es = EventSet.from_rows(rows, meta)
    out = coverage_by_duration(es, np.arange(40), np.ones(40, bool))["internal:res32"]
    assert out["physically_unmeasurable_slope_share"] == 0.5 and out["slope_measured_below_limit"] == 0
    assert out["slope_measured_share"] == 0.5
    # edges on the 1 ms frame grid whose float difference falls a hair below the limit (frames 13 and 37:
    # 0.037 - 0.013 = 0.02399...) span exactly the limit: measurable, never reported below it
    edge = [{"internal:res32:crank1:ton": (PRESENT, 13 * 0.001), "internal:res32:crank1:toff": (PRESENT, 37 * 0.001),
             "internal:res32:crank1:f": (PRESENT, 500.0), "internal:res32:crank1:fs": (PRESENT, 10.0)}] * 4
    assert 37 * 0.001 - 13 * 0.001 < limit == 0.024
    es = EventSet.from_rows(edge, [{"label": "a", "segment_id": str(i)} for i in range(4)])
    out = coverage_by_duration(es, np.arange(4), np.ones(4, bool))["internal:res32"]
    assert out["slope_measured_below_limit"] == 0 and out["physically_unmeasurable_slope_share"] == 0.0


def test_exclusivity_overlap_rival_class_measurability_and_rare_labels():
    from phonolab.contrasts import exclusivity
    from phonolab.stage_d_audit import synthetic_design

    design, ui, li, _, rng = synthetic_design(units=24, labels=4, reps=4, seed=31)
    # a rare fifth label said by 3 units only (kept and flagged)
    rare = np.isin(ui, [0, 1, 2]) & (li == 3) & (np.arange(len(ui)) % 2 == 0)
    design.label[rare] = "p9"
    n = len(ui)
    speaker = rng.normal(0, 20, 24)[ui]                       # large unit level: must not separate labels
    p1 = speaker + np.where(design.label == "p0", 6.0, 0.0) + rng.normal(0, 0.3, n)           # p0 exclusive
    p2 = speaker + np.select([design.label == "p0", design.label == "p1"], [3.0, 3.0], 0.0) + rng.normal(0, 0.3, n)
    present3 = design.label != "p2"                                                         # unmeasurable for p2
    cols = {"x:p1": (p1, np.ones(n, bool)), "x:p2": (p2, np.ones(n, bool)),
            "x:p3": (speaker + rng.normal(0, 1, n), present3)}
    out = exclusivity(cols, list(cols), design, np.ones(n, bool), bootstrap=100)
    a = out["per_label"]["p0"]
    assert a["best"][0]["feature"] == "x:p1" and a["best"][0]["potential"] > 0.95 and a["best"][0]["ovl"] < 0.1
    assert a["best"][0]["auc_ci_excludes_half"]
    p2_item = next(i for i in a["best"] if i["feature"] == "x:p2")
    assert p2_item["rival"] == "p1" and p2_item["rival_ovl"] > 0.5          # p0 and p1 overlap on p2
    gaps = out["per_label"]["p2"]["unmeasurable_here_measurable_elsewhere"]
    assert gaps[0]["feature"] == "x:p3" and gaps[0]["measurable"] == 0.0 and gaps[0]["measurable_other"] == 1.0
    assert "p9" in out["rare_labels"] and out["per_label"]["p9"]["rare"] and out["per_label"]["p9"]["properties"] > 0
    # the unit level alone never separates: p3 carries only the speaker
    p3 = [i for lab in ("p0", "p1", "p3") for i in out["per_label"][lab]["best"] if i["feature"] == "x:p3"]
    assert all(i["potential"] < 0.3 for i in p3)


def _confirmed_eventset(speakers=36, labels=5, reps=3, seed=41):
    """Known identities: each confirmed speaker has two recordings. Frequencies carry a speaker scale (the
    ratio f2 / f1 cancels it); a level carries a channel gain per recording and a label effect."""
    from phonolab.stage_d import EventSet

    rng = np.random.default_rng(seed)
    rows = [(u, r, lab, k) for u in range(speakers) for r in range(2) for lab in range(labels) for k in range(reps)]
    n = len(rows)
    su = np.array([u for u, _, _, _ in rows])
    sr = np.array([r for _, r, _, _ in rows])
    sl = np.array([lab for _, _, lab, _ in rows])
    scale = np.exp(rng.normal(0, 0.12, speakers))[su]
    g1, g2 = rng.uniform(300, 800, labels)[sl], rng.uniform(1000, 2400, labels)[sl]
    f1 = scale * g1 * np.exp(rng.normal(0, 0.01, n))
    f2 = scale * g2 * np.exp(rng.normal(0, 0.01, n))
    channel = rng.normal(0, 4, (speakers, 2))[su, sr]
    level = channel + rng.normal(0, 3, labels)[sl] + rng.normal(0, 0.5, n)
    names = ["internal:res16:crank1:f", "internal:res16:crank2:f", "internal:res16:crank1:L"]
    values = np.column_stack([f1, f2, level])
    states = np.full(values.shape, PRESENT, dtype=np.int8)
    position = np.zeros(n)
    for u in range(speakers):
        for r in range(2):
            idx = np.flatnonzero((su == u) & (sr == r))
            position[idx] = rng.permutation(len(idx)) * 0.2
    meta = [{"segment_id": f"seg{i}", "label": f"p{sl[i]}", "split": "train", "speaker_unit": f"spk{su[i]}",
             "speaker_unit_kind": "confirmed", "source_client_id": f"spk{su[i]}", "source_record_id": f"spk{su[i]}r{sr[i]}",
             "start": int(position[i] * 16000), "sample_rate": 16000, "duration_s": 0.1, "prev": "#", "next": "#",
             "condition": ""} for i in range(n)]
    return EventSet.from_dense(names, values, states, meta, {}, {})


def test_confirmed_speaker_full_flow_on_known_identities(tmp_path):
    """Requirement 12: the whole stage-D flow with confirmed identities -- speaker and recording (channel)
    blocks separated, the speaker scale cancelled by a relation that holds on held-out speakers."""
    from phonolab.stage_d import analyze, write_report

    es = _confirmed_eventset()
    report = analyze(es, unit_mode="confirmed_speaker", bootstrap=40, test_bootstrap=99, top=6, min_units=12,
                     profiles=False, synthetic_audits=False)
    assert report["status"] == "DONE"
    assert report["evidence"]["evidence_level"] == "SPEAKER_ACROSS_RECORDINGS"
    assert report["evidence"]["speakers_by_recording_count"] == {2: 36}
    features = report["events"]["features"]
    f1 = features["internal:res16:crank1:f"]
    level = features["internal:res16:crank1:L"]
    assert f1["blocks"]["unit"]["component_share"] > 0.1                  # the speaker scale
    assert level["blocks"]["recording"]["component_share"] > 0.3          # the channel of each recording
    assert level["blocks"]["unit"]["component_share"] < level["blocks"]["recording"]["component_share"]
    held = report["cancellation"]["summary"]["by_status_held_out"]
    assert held.get("REDUCES_UNIT_EFFECT_HELD_OUT", 0) >= 1
    names = [s["name"] for s in report["cancellation"]["evaluated"] if s["status"] == "REDUCES_UNIT_EFFECT_HELD_OUT"]
    assert "internal:res16:crank:log(f2/f1)" in names, names
    assert report["synthetic_audits"] == "SKIPPED"
    write_report(report, tmp_path / "out")


def test_aggregated_descriptors_enter_the_grammar_within_and_across_resolutions_without_a_zero_se():
    """Requirements 6 / 10: the stage C surface descriptors are relation inputs (same resolution, adjacent
    resolutions, component vs centroid); they have no standard error, so their relations are never
    propagated (UNCERTAINTY_UNDETERMINED), never given a zero SE."""
    from phonolab.grammar import evaluate, generate

    names = [f"aggregated:internal:res{r}:{p}" for r in (16, 32) for p in ("centroid_hz", "spread_hz", "energy_slope_db_per_s")]
    names += ["internal:res32:crank1:f", "internal:res32:crank1:f_se"]
    relations = {r["name"]: r for r in generate(names)}
    families = {r["family"] for r in relations.values()}
    assert {"aggregated within resolution", "aggregated across resolutions", "component vs global"} <= families
    across = relations["aggregated:internal:res16~res32:energy_slope_db_per_s"]
    assert across["inputs"] == ["aggregated:internal:res16:energy_slope_db_per_s",
                                "aggregated:internal:res32:energy_slope_db_per_s"]
    assert "aggregated:internal:res32:spread_hz-centroid_hz" in relations
    rng = np.random.default_rng(3)
    columns = {n: (rng.uniform(100, 2000, 30), np.ones(30, bool)) for n in names}
    values, present, extra = evaluate(across, columns, np.full(30, 0.1), with_uncertainty=True)
    assert present.all() and np.allclose(values, columns[across["inputs"][1]][0] - columns[across["inputs"][0]][0])
    assert not extra["propagated"]
