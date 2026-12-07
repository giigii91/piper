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
