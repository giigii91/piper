"""Etapa D: efecte cunoscute (unitate, fonem, canal, durată, context, interacțiune), relații de anulare
cunoscute, date insuficiente, măsurători lipsă sistematic, profiluri incrementale, evenimente pe semnal."""

import json
import math

import numpy as np
import pytest

from phonolab.cancellation import discover, evaluate, fit_lambda, generate, search, split_units
from phonolab.decompose import Design, classify, decompose
from phonolab.profiles import ProfileStore, RobustProfile, recurrent_frequencies
from phonolab.stage_d import (EventSet, StageDError, analyze, design_for, is_evidence, write_report)
from phonolab.surfaces import ABSENT, PRESENT, UNMEASURABLE

F = "internal:res16"


def _design(units=36, labels=6, reps=3, seed=0, recordings=1, durations=None, single_label=False):
    rng = np.random.default_rng(seed)
    rows = [(u, l, r) for u in range(units) for l in range(labels) for r in range(reps)]
    if single_label:
        rows = [(u, u % labels, r) for u in range(units) for r in range(reps * 2)]
    ui = np.array([u for u, _, _ in rows])
    li = np.array([l for _, l, _ in rows])
    ri = np.array([r for _, _, r in rows]) % recordings
    n = len(rows)
    position = np.zeros(n)
    for u in range(units):
        idx = np.flatnonzero(ui == u)
        position[idx] = rng.permutation(len(idx)) * 0.1
    duration = rng.uniform(0.05, 0.15, n) if durations is None else durations(li, rng)
    order = np.argsort(position + ui * 1000)
    labels_arr = np.array([f"p{l}" for l in li])
    prev = np.empty(n, dtype=object)
    nxt = np.empty(n, dtype=object)
    for u in range(units):
        idx = order[ui[order] == u]
        prev[idx] = ["#"] + list(labels_arr[idx[:-1]])
        nxt[idx] = list(labels_arr[idx[1:]]) + ["#"]
    unit = np.array([f"s{u}" for u in ui])
    recording = np.array([f"s{u}r{r}" for u, r in zip(ui, ri)])
    design = Design(unit, labels_arr, duration, position, prev.astype(str), nxt.astype(str), np.array([""] * n),
                    recording, np.array([f"seg{i}" for i in range(n)]))
    return design, ui, li, ri, rng


def _true_share(component, total_var):
    return component / total_var


# --------------------------------------------------------------------------- decomposition: known effects

def test_speaker_only_phoneme_only_both_and_noise_recovered_with_bounded_error():
    design, ui, li, _, rng = _design(units=40, labels=8)
    n = len(ui)
    su, sl, se = 1.0, 1.0, 0.5
    ue = rng.normal(0, su, 40)[ui]
    le = rng.normal(0, sl, 8)[li]
    noise = rng.normal(0, se, n)
    cases = {"unit": (ue + noise, "UNIT"), "label": (le + noise, "LABEL"), "both": (ue + le + noise, "UNIT_AND_LABEL"),
             "noise": (noise, "BOUNDED_SMALL")}
    for name, (y, expected) in cases.items():
        r = decompose(y, np.ones(n, bool), design, bootstrap=60, within_test=True, test_bootstrap=199,
                      rng=np.random.default_rng(1))
        assert classify(r) == expected, (name, classify(r))
        # estimation error of the shares against the realised variance components
        var_u, var_l, var_e = np.var(ue) if "unit" in name or name == "both" else 0.0, \
            np.var(le) if name in ("label", "both") else 0.0, np.var(noise)
        total = var_u + var_l + var_e
        assert abs(r["blocks"]["unit"]["omega2"] - var_u / total) < 0.08, name
        assert abs(r["blocks"]["label"]["omega2"] - var_l / total) < 0.08, name


def test_property_common_to_all_phonemes_is_a_unit_property_and_recurrent_frequency_shared():
    design, ui, li, _, rng = _design(units=30, labels=6)
    n = len(ui)
    common = 900 * np.exp(rng.normal(0, 0.08, 30))[ui] + rng.normal(0, 5, n)     # same in every phoneme of a unit
    r = decompose(common, np.ones(n, bool), design, bootstrap=60, within_test=True, test_bootstrap=199)
    assert classify(r) == "UNIT"
    # recurrent frequency: a component at the unit's frequency in every label + one label-specific component
    segments = []
    for i in np.flatnonzero(ui == 0):
        specific = 2000 + 300 * li[i]
        clusters = np.array([[common[i], 5, 0, -20], [specific, 5, 0, -25]])
        segments.append({"label": f"p{li[i]}", "id": f"seg{i}", "clusters": clusters, "lobe_hz": 60.0, "alive": True})
    found = recurrent_frequencies(segments, min_occurrence=0.5, min_segments=5)
    shared = [f for f in found if f["shared_fraction"] == 1.0]
    assert len(shared) == 1 and abs(shared[0]["median_hz"] - np.median(common[ui == 0])) < 60
    # the label-specific components are not shared by every label
    assert all(f["shared_fraction"] < 0.5 for f in found if f is not shared[0])


def test_channel_property_is_recording_in_confirmed_mode_and_confounded_in_source_mode():
    design, ui, li, ri, rng = _design(units=40, labels=5, reps=4, recordings=2)
    n = len(ui)
    channel = rng.normal(0, 1.0, (40, 2))[ui, ri]          # microphone / channel / session of each recording
    speaker = rng.normal(0, 1.0, 40)[ui]
    noise = rng.normal(0, 0.3, n)
    r = decompose(channel + noise, np.ones(n, bool), design, mode="confirmed_speaker", bootstrap=60, rng=np.random.default_rng(2))
    true_share = np.var(channel) / np.var(channel + noise)
    # the fixed-effect omega^2 only sees the within-speaker half of the channel variance; the variance
    # component estimates the whole recording level (estimation error bounded by the sampling of 80 channels)
    assert r["blocks"]["recording"]["omega2"] < r["blocks"]["recording"]["component_share"]
    assert abs(r["blocks"]["recording"]["component_share"] - true_share) < 0.25
    assert r["blocks"]["unit"]["component_share"] < 0.2
    r = decompose(speaker + noise, np.ones(n, bool), design, mode="confirmed_speaker", bootstrap=60, rng=np.random.default_rng(2))
    assert abs(r["blocks"]["unit"]["component_share"] - np.var(speaker) / np.var(speaker + noise)) < 0.1
    assert r["blocks"]["recording"]["component_share"] < 0.05
    # source_recording mode: the unit is the recording, the channel effect is a "unit" effect (confounded)
    source = Design(design.recording, design.label, design.duration, design.position, design.prev, design.next,
                    design.condition, design.recording, design.segment_id)
    r = decompose(channel + noise, np.ones(n, bool), source, mode="source_recording", bootstrap=60, within_test=True,
                  test_bootstrap=199, rng=np.random.default_rng(2))
    assert classify(r) == "UNIT" and "confounded" in r["unit_meaning"]
    meta = [{"source_record_id": rec, "speaker_unit": u, "speaker_unit_kind": "unverified", "label": l, "split": "train",
             "start": 0, "sample_rate": 16000, "duration_s": 0.1, "segment_id": s}
            for rec, u, l, s in zip(design.recording, design.unit, design.label, design.segment_id)]
    _, _, evidence = design_for(meta, "source_recording")
    assert evidence["evidence_level"] == "RECORDING_CONFOUNDED" and evidence["inference_status"] == "UNVERIFIED"
    d, keep, evidence = design_for(meta, "confirmed_speaker")
    assert d is None and evidence["status"] == "NO_CONFIRMED_IDENTITY" and evidence["evidence_level"] == "NONE"
    confirmed = [dict(m, source_client_id=m["speaker_unit"], speaker_unit_kind="contributor") for m in meta]
    d, keep, evidence = design_for(confirmed, "confirmed_speaker")
    assert keep.all() and evidence["evidence_level"] == "SPEAKER_ACROSS_RECORDINGS"


def test_speaker_by_phoneme_interaction_is_estimated_from_replicated_cells():
    design, ui, li, _, rng = _design(units=30, labels=6, reps=3)
    n = len(ui)
    inter = rng.normal(0, 1.0, (30, 6))[ui, li]
    y = rng.normal(0, 1, 30)[ui] + rng.normal(0, 1, 6)[li] + inter + rng.normal(0, 0.3, n)
    r = decompose(y, np.ones(n, bool), design, bootstrap=40, rng=np.random.default_rng(3))
    assert r["blocks"]["interaction"]["identifiable"] == "IDENTIFIABLE"
    assert r["blocks"]["interaction"]["omega2"] > 0.2
    y = rng.normal(0, 1, 30)[ui] + rng.normal(0, 1, 6)[li] + rng.normal(0, 0.3, n)
    r = decompose(y, np.ones(n, bool), design)
    assert r["blocks"]["interaction"]["omega2"] < 0.03


def test_effects_not_separable_with_insufficient_data_are_reported_not_guessed():
    design, ui, li, _, rng = _design(units=8, labels=4)
    r = decompose(rng.normal(size=len(ui)), np.ones(len(ui), bool), design, min_units=12)
    assert r["status"] == "INSUFFICIENT" and classify(r) == "INSUFFICIENT"
    # every unit has a single phoneme: unit and phoneme are confounded
    design, ui, li, _, rng = _design(units=24, labels=4, single_label=True)
    y = rng.normal(0, 1, 4)[li] + rng.normal(0, 0.3, len(ui))
    r = decompose(y, np.ones(len(ui), bool), design)
    assert r["blocks"]["label"]["identifiable"] == "NON_IDENTIFIABLE"
    assert classify(r) not in ("LABEL", "UNIT", "UNIT_AND_LABEL")
    # constant condition: never identifiable
    assert r["blocks"]["condition"]["identifiable"] == "NON_IDENTIFIABLE"


def test_systematically_missing_measurements_are_reported_as_coverage_bias():
    design, ui, li, _, rng = _design(units=30, labels=6)
    y = rng.normal(0, 1, 6)[li] + rng.normal(0, 0.3, len(ui))
    present = li != 0                      # label p0 is never measurable
    present &= ~((li == 1) & (rng.random(len(ui)) < 0.8))
    r = decompose(y, present, design)
    assert r["coverage_biased"] and r["missing_labels"] == ["p0"]
    assert r["label_coverage"]["p0"] == 0.0 and r["label_coverage"]["p1"] < 0.5


def test_apparently_distinctive_property_driven_by_duration_or_context():
    design, ui, li, _, rng = _design(units=30, labels=6, durations=lambda li, rng: (0.04 + 0.03 * li) * rng.uniform(0.6, 1.4, len(li)))
    y = 50 * design.duration + rng.normal(0, 0.1, len(ui))
    r = decompose(y, np.ones(len(ui), bool), design, bootstrap=40, within_test=True, test_bootstrap=199)
    assert r["label_marginal"] > 0.3
    assert classify(r) == "DURATION_OR_CONTEXT"
    # a property set by the following phoneme, not by the phoneme itself
    effect = {f"p{k}": v for k, v in enumerate(rng.normal(0, 1.5, 6))} | {"#": 0.0}
    y = np.array([effect[x] for x in design.next]) + rng.normal(0, 0.3, len(ui))
    r = decompose(y, np.ones(len(ui), bool), design)
    assert r["blocks"]["next"]["omega2"] > 0.5 and r["blocks"]["label"]["omega2"] < 0.06


# --------------------------------------------------------------------------- cancellation: known relations

def _speaker_corpus(seed=1, units=45, labels=8, reps=3, power=1.0):
    design, ui, li, _, rng = _design(units=units, labels=labels, reps=reps, seed=seed)
    n = len(ui)
    scale = np.exp(rng.normal(0, 0.12, units))[ui]
    g1, g2 = rng.uniform(300, 800, labels)[li], rng.uniform(1000, 2400, labels)[li]
    f1 = scale * g1 * np.exp(rng.normal(0, 0.01, n))
    f2 = scale ** power * g2 * np.exp(rng.normal(0, 0.01, n))
    intensity = rng.normal(0, 6, units)[ui] + rng.normal(0, 3, n)
    l1 = intensity + rng.normal(0, 4, labels)[li] + rng.normal(0, 0.5, n)
    l2 = intensity + rng.normal(0, 4, labels)[li] + rng.normal(0, 0.5, n)
    rate = np.exp(rng.normal(0, 0.2, units))[ui] * np.exp(rng.normal(0, 0.05, n))
    duration = rate * rng.uniform(0.06, 0.14, labels)[li]
    t1, t2 = duration * rng.uniform(0.1, 0.4, labels)[li], duration * rng.uniform(0.5, 0.9, labels)[li]
    design.duration = duration
    present = np.ones(n, bool)
    columns = {f"{F}:rank1:f": (f1, present), f"{F}:rank2:f": (f2, present), f"{F}:rank1:L": (l1, present),
               f"{F}:rank2:L": (l2, present), f"{F}:rank1:tmax": (t1, present), f"{F}:rank2:tmax": (t2, present)}
    return columns, design


def test_known_cancellation_relations_are_recovered_on_held_out_units():
    columns, design = _speaker_corpus()
    relations = generate(list(columns))
    discovery, held = split_units(design.unit)
    out = search(columns, design, relations, discovery=discovery, held_out=held, top=10, bootstrap=100, test_bootstrap=199)
    status = {e["name"]: e["status"] for e in out["evaluated"]}
    for name in (f"{F}:rank:log(f2/f1)", f"{F}:rank:(f2-f1)/(f2+f1)", f"{F}:rank:L2-L1", f"{F}:rank:(tmax2-tmax1)/duration"):
        assert status.get(name) == "REDUCES_UNIT_EFFECT_HELD_OUT", (name, status.get(name))
    # the raw time difference scales with the speaking rate: it does not cancel the unit effect
    scored = {s["name"]: s for s in out["discovery"]}
    assert scored[f"{F}:rank:tmax2-tmax1"]["status"] == "NO_REDUCTION"
    # the held-out estimate of the unit share of a cancelling relation is near zero, the phonetic share kept
    entry = next(e for e in out["evaluated"] if e["name"] == f"{F}:rank:log(f2/f1)")
    assert entry["paired"]["raw"]["relation_unit_share_ci95"][1] < 0.02 and entry["paired"]["raw"]["relation_label_share"] > 0.8


def test_power_relation_exponent_is_estimated_on_discovery_units():
    columns, design = _speaker_corpus(power=0.5)
    relation = next(r for r in generate(list(columns)) if r["op"] == "power")
    discovery, _ = split_units(design.unit)
    lam = fit_lambda(columns, relation, design, np.isin(design.unit, list(discovery)))
    assert abs(lam - 0.5) < 0.08
    scored = {s["name"]: s for s in discover(columns, design, generate(list(columns)), discovery=discovery)}
    assert scored[f"{F}:rank:log f2-lambda log f1"]["unit_share"] < scored[f"{F}:rank:log(f2/f1)"]["unit_share"]


def test_constant_formula_is_never_a_result():
    design, ui, li, _, rng = _design(units=36, labels=6)
    n = len(ui)
    f1 = np.exp(rng.normal(0, 0.12, 36))[ui] * rng.uniform(300, 800, 6)[li]
    present = np.ones(n, bool)
    exact = {f"{F}:rank1:f": (f1, present), f"{F}:rank2:f": (2 * f1, present)}
    scored = {s["name"]: s for s in discover(exact, design, generate(list(exact)), discovery=set(design.unit))}
    assert scored[f"{F}:rank:log(f2/f1)"]["status"] == "CONSTANT"
    # a ratio that removes the unit *and* the phonetic differences (only noise left) is a collapse
    noisy = {f"{F}:rank1:f": (f1, present), f"{F}:rank2:f": (2 * f1 * np.exp(rng.normal(0, 0.01, n)), present)}
    scored = {s["name"]: s for s in discover(noisy, design, generate(list(noisy)), discovery=set(design.unit))}
    assert scored[f"{F}:rank:log(f2/f1)"]["status"] == "COLLAPSE"
    assert scored[f"{F}:rank:log(f2/f1)"]["unit_share"] < 0.06


def test_held_out_units_never_influence_discovery():
    columns, design = _speaker_corpus(seed=4, units=36)
    discovery, held = split_units(design.unit)
    assert discovery and held and not discovery & held and discovery | held == set(design.unit)
    assert split_units(sorted(design.unit, reverse=True)) == (discovery, held)
    first = discover(columns, design, generate(list(columns)), discovery=discovery)
    in_held = np.isin(design.unit, list(held))
    shaken = {k: (np.where(in_held, v * 3.0 + 7.0, v), p) for k, (v, p) in columns.items()}
    second = discover(shaken, design, generate(list(columns)), discovery=discovery)
    for a, b in zip(first, second):
        assert a["status"] == b["status"] and a.get("unit_share") == pytest.approx(b.get("unit_share"), abs=1e-12)


def test_relations_respect_units_and_missing_states():
    names = [f"{F}:rank{k}:{p}" for k in (1, 2, 3) for p in ("f", "L", "tmax", "fs")] + [f"{F}:band{j}_db" for j in range(5)]
    relations = generate(names)
    for r in relations:
        props = {n.rsplit(":", 1)[-1] for n in r["inputs"]}
        assert not ({"f", "fs"} & props and {"L", "tmax"} & props), r["name"]       # Hz never mixed with dB or s
    families = {r["family"] for r in relations}
    assert {"frequency", "frequency distances", "amplitude", "temporal", "frequency slope", "band energy ratio"} <= families
    values = np.array([100.0, 200.0, 300.0])
    columns = {f"{F}:rank1:f": (values, np.array([True, True, False])), f"{F}:rank2:f": (values * 2, np.array([True, False, True]))}
    relation = next(r for r in generate(list(columns)) if r["op"] == "logratio")
    v, p = evaluate(relation, columns, np.ones(3))
    assert p.tolist() == [True, False, False] and math.isnan(v[1])


# --------------------------------------------------------------------------- profiles

def test_profiles_incremental_equal_batch_and_three_states():
    rng = np.random.default_rng(0)
    rows = [(f"s{u}", f"p{l}", f"seg{u}_{l}_{r}", rng.normal(), rng.integers(0, 3)) for u in range(4) for l in range(3) for r in range(5)]
    state_of = {0: PRESENT, 1: ABSENT, 2: UNMEASURABLE}
    batch = ProfileStore()
    a, b = ProfileStore(), ProfileStore()
    for i, (u, l, s, v, k) in enumerate(rows):
        features = {"x": (state_of[k], v if state_of[k] == PRESENT else math.nan)}
        batch.add(u, l, s, features)
        (a if i % 2 else b).add(u, l, s, features)
    merged = a.merge(b)
    for unit in batch.units():
        x, y = batch.unit_profile(unit, "x").summary(), merged.unit_profile(unit, "x").summary()
        assert json.dumps(x, sort_keys=True, default=str) == json.dumps(y, sort_keys=True, default=str)
    with pytest.raises(ValueError):
        batch.add(*rows[0][:3], {"x": (PRESENT, 1.0)})
    p = RobustProfile()
    for state in (PRESENT, ABSENT, UNMEASURABLE, UNMEASURABLE):
        p.update(state, 1.0 if state == PRESENT else math.nan, "id")
    s = p.summary()
    # unmeasurable observations are not absences: occurrence counts PRESENT / (PRESENT + ABSENT) only
    assert s["occurrence"] == 0.5 and s["coverage"] == 0.5 and s["unmeasurable"] == 2
    q = RobustProfile()
    for v in np.concatenate([rng.normal(0, 0.3, 200), rng.normal(6, 0.3, 200)]):
        q.update(PRESENT, v, "id")
    summary = q.summary(bootstrap=200)
    assert summary["modes"] == 2 and summary["median_ci95"][0] <= summary["median"] <= summary["median_ci95"][1]
    assert set(summary["quantiles"]) >= {"0.05", "0.5", "0.95"} and "robust_interval" in summary


def test_shared_and_specific_properties_within_one_unit():
    store = ProfileStore()
    rng = np.random.default_rng(1)
    for l in range(5):
        for r in range(4):
            store.add("s0", f"p{l}", f"seg{l}_{r}", {"shared": (PRESENT, 1000 + rng.normal(0, 10)),
                                                     "specific": (PRESENT, 500 * l + rng.normal(0, 10))})
    shared = store.shared_and_specific("s0", "shared")
    specific = store.shared_and_specific("s0", "specific")
    assert shared["separation"] < 1.5 and specific["separation"] > 10
    assert store.coverage_matrix()["s0"] == {f"p{l}": 4 for l in range(5)}


# --------------------------------------------------------------------------- evidence indicators and the orchestrator

def test_evidence_indicators_are_not_candidate_properties():
    for name in ("context:x4-16:track_count_change", "internal:res4:alive_fraction", "context:res8:track_coverage",
                 "isolated:res16:components", "context:res32:unresolved_check_coverage", "internal:res8:peak_persistence_excluded"):
        assert is_evidence(name), name
    for name in ("context:res32:crank1:f", "internal:res16:band4_db", "context:res8:spectral_slope_db_per_octave"):
        assert not is_evidence(name), name


def _eventset(units=30, labels=5, reps=3, seed=0, split="train"):
    columns, design = _speaker_corpus(seed=seed, units=units, labels=labels, reps=reps)
    names = list(columns) + [f"{F}:components"]
    values = np.column_stack([columns[n][0] for n in names[:-1]] + [np.full(len(design), 3.0)])
    states = np.full(values.shape, PRESENT, dtype=np.int8)
    states[::7, 0] = UNMEASURABLE
    meta = [{"segment_id": s, "label": l, "split": split, "speaker_unit": u, "speaker_unit_kind": "unverified",
             "source_record_id": u, "start": int(p * 16000), "sample_rate": 16000, "duration_s": float(d), "prev": pv,
             "next": nx, "condition": ""}
            for s, l, u, p, d, pv, nx in zip(design.segment_id, design.label, design.unit, design.position, design.duration,
                                             design.prev, design.next)]
    clusters = {("internal", "16"): [{"clusters": np.array([[v, 3, 0, -20.0]]), "lobe_hz": 60.0, "alive": True}
                                     for v in columns[f"{F}:rank1:f"][0]]}
    return EventSet.from_dense(names, values, states, meta, clusters, {})


def test_orchestrator_refuses_validation_and_test(tmp_path):
    for split in ("val", "test"):
        with pytest.raises(StageDError):
            analyze(_eventset(units=12, split=split), bootstrap=0, test_bootstrap=19, cancel=False, profiles=False, synthetic_audits=False)


def test_orchestrator_end_to_end_on_synthetic_events(tmp_path):
    eventset = _eventset(units=48)  # discovery = about 2/3 of the units (the split comes first)
    path = tmp_path / "events.npz"
    eventset.save(path)
    loaded = EventSet.load(path)
    assert loaded.names == eventset.names and np.allclose(loaded.values, eventset.values) and np.array_equal(loaded.cols, eventset.cols)
    assert np.allclose(loaded.clusters[("internal", "16")][3]["clusters"], eventset.clusters[("internal", "16")][3]["clusters"])
    report = analyze(loaded, bootstrap=40, test_bootstrap=99, top=6, min_units=12)
    assert report["status"] == "DONE" and report["evidence"]["evidence_level"] == "RECORDING_CONFOUNDED"
    assert f"{F}:components" in report["evidence_only"] and f"{F}:components" not in report["events"]["features"]
    features = report["events"]["features"]
    assert features[f"{F}:rank1:f"]["class"] in ("UNIT_AND_LABEL", "LABEL", "UNIT")
    assert features[f"{F}:rank1:f"]["present_fraction"] < 1.0
    assert report["cancellation"]["summary"]["by_status_held_out"].get("REDUCES_UNIT_EFFECT_HELD_OUT", 0) >= 1
    assert set(report["coverage"]["segments_per_label"]) == {f"p{l}" for l in range(5)}
    assert all(phase in report["phases"] for phase in ("coverage", "decompose_events_point", "decompose_events_discovery",
                                                "decompose_events_held_out", "cancellation"))
    assert report["protocol"]["selection_uses"] == "discovery units only"
    assert report["ledger"]["eligible_discovery"] + report["ledger"]["insufficient_discovery"] == report["ledger"]["candidate_features"]
    paths = write_report(report, tmp_path / "out")
    assert {"summary.json", "features_events.csv", "coverage_unit_label.csv", "coverage_feature_label.csv",
            "cancellation_discovery.csv", "cancellation_held_out.json"} <= set(paths)
    summary = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))
    assert summary["evidence"]["inference_status"] == "UNVERIFIED"
    confirmed = analyze(loaded, unit_mode="confirmed_speaker", cancel=False, profiles=False, synthetic_audits=False)
    assert confirmed["status"] == "NO_CONFIRMED_IDENTITY"


# --------------------------------------------------------------------------- signal level

def test_signal_level_events_recover_speaker_scaled_components():
    from phonolab.events import measure_events, segment_features
    from phonolab.measurement import MeasureConfig

    sr = 16000
    config = MeasureConfig(resolutions_s=(0.032,))
    t = np.arange(int(0.25 * sr)) / sr
    ratios = []
    for scale in (0.9, 1.0, 1.15):
        for base in (500.0, 700.0):
            f1, f2 = scale * base, scale * base * 2.7
            x = 0.3 * np.sin(2 * np.pi * f1 * t) + 0.2 * np.sin(2 * np.pi * f2 * t)
            features = segment_features(measure_events(x, sr, 0, len(x), "internal", config))
            a, b = features["internal:res32:crank1:f"], features["internal:res32:crank2:f"]
            assert a[0] == PRESENT and b[0] == PRESENT
            assert abs(a[1] - f1) < 10 and abs(b[1] - f2) < 20
            ratios.append(b[1] / a[1])
    # the ratio of the two speaker-scaled components is the same for every "speaker"
    assert np.ptp(ratios) < 0.03


def test_stage_d_audit_command_passes(tmp_path):
    from phonolab.cli import main

    out = tmp_path / "audit.json"
    assert main(["stage-d-audit", "--output", str(out), "--seeds", "1", "--bootstrap", "40", "--test-bootstrap", "99",
                 "--calibration-sims", "20"]) == 0
    result = json.loads(out.read_text(encoding="utf-8"))
    # D1 + D2 per seed + calibration grid + structural + D3 (6 calibration scenarios, 4 reductions, lambda, cover, phase)
    assert result["failed"] == 0 and result["checked"] >= 16 + 4 + 9 + 4 + 6 + 4 + 3
    assert len(result["paired_bootstrap_calibration"]) == 6
    assert {"speaker_only:unit", "phoneme_only:label", "channel:recording_component", "power_relation:lambda"} <= set(result["estimation_errors"])


def test_outlier_driven_relation_is_not_a_candidate():
    """A ratio of differences whose label share comes from one extreme value (denominator near zero) in a
    rare label: least squares attribute it to that label; the rank-normal scores do not."""
    from phonolab.cancellation import rank_normal

    design, ui, li, _, rng = _design(units=36, labels=6, seed=7)
    rare = np.flatnonzero(li == 0)
    keep = np.ones(len(ui), bool)
    keep[rare[2:]] = False                            # label p0 kept in two segments only
    design = design.subset(np.flatnonzero(keep))
    n = len(design)
    scale = np.exp(rng.normal(0, 0.12, 36))[np.asarray([int(u[1:]) for u in design.unit])]
    f1 = scale * rng.uniform(300, 800, n)
    f2 = f1 + scale * rng.uniform(100, 200, n)
    f3 = f2 + scale * rng.uniform(100, 200, n)
    hit = np.flatnonzero(design.label == "p0")[0]
    f2[hit] = f1[hit] + 1e-3
    present = np.ones(n, bool)
    columns = {f"{F}:rank1:f": (f1, present), f"{F}:rank2:f": (f2, present), f"{F}:rank3:f": (f3, present)}
    scored = {s["name"]: s for s in discover(columns, design, generate(list(columns)), discovery=set(design.unit))}
    item = scored[f"{F}:rank:(f3-f2)/(f2-f1)"]
    assert item["label_share"] > 0.3 and item["rank_label_share"] < 0.06
    assert item["status"] == "OUTLIER_DRIVEN"
    z = rank_normal(np.array([3.0, 1.0, 2.0, np.nan]), np.array([True, True, True, False]))
    assert z[1] < z[2] < z[0] and math.isnan(z[3]) and abs(z[:3].sum()) < 1e-12
