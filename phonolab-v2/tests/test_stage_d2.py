"""Etapa D2 (completarea arhitecturii): teste sintetice obligatorii pentru fiecare familie nouă.

Programul trebuie să descopere proprietatea fără să primească formula: invariant între componente de rang
înalt, frecvențe foarte îndepărtate, aceleași mediane cu traiectorii diferite, ordinea evenimentelor ca
singură proprietate distinctivă, formă spectrală, corespondență între rezoluții, fază relativă, două
proprietăți dependente de vorbitor care formează o relație independentă, combinație, clasă rară, valoare
extremă, acoperire mică, componente care se încrucișează, niciun invariant demonstrabil; plus calibrarea
incertitudinii, tiparea gramaticii și protocolul discovery / held-out."""

import math

import numpy as np
import pytest

from phonolab.cancellation import discover, evaluate, fit_lambda, search, split_units
from phonolab.events import (COMPONENT_FIELDS, KAPPA_F, KAPPA_L, _match, measure_events, pair_relations,
                             parse_feature, segment_features)
from phonolab.grammar import extend_chains, extreme_audit, fingerprint, generate, stability
from phonolab.measurement import LOBE_HALF_WIDTH, MeasureConfig, analyze as analyze_signal
from phonolab.stage_d import EventSet, analyze, decompose_features, presence_exclusivity
from phonolab.surfaces import ABSENT, PRESENT, UNMEASURABLE
from test_stage_d import _design, _eventset

F = "internal:res64"
SR = 16000
CF = {name: i for i, name in enumerate(COMPONENT_FIELDS)}


def _ranked_corpus(seed, *, shared, ranks=9, units=45, labels=8, reps=3):
    """crank1..ranks frequencies; only the ranks in ``shared`` share one unit scale (the others have
    independent unit factors), label patterns everywhere."""
    design, ui, li, _, rng = _design(units=units, labels=labels, reps=reps, seed=seed)
    n = len(ui)
    common = np.exp(rng.normal(0, 0.12, units))[ui]
    present = np.ones(n, bool)
    columns = {}
    for k in range(1, ranks + 1):
        scale = common if k in shared else np.exp(rng.normal(0, 0.12, units))[ui]
        pattern = rng.uniform(400 * k - 200, 400 * k, labels)[li]
        columns[f"{F}:crank{k}:f"] = (scale * pattern * np.exp(rng.normal(0, 0.01, n)), present)
    return columns, design


def _logratio_search(columns, design):
    relations = [r for r in generate(list(columns)) if r["op"] == "logratio"]
    discovery, held = split_units(design.unit)
    out = search(columns, design, relations, discovery=discovery, held_out=held, top=len(relations), bootstrap=60,
                 test_bootstrap=99)
    return {e["name"]: e["status"] for e in out["evaluated"]}, relations


def test_invariant_between_high_rank_components_is_found_without_a_rank_limit():
    columns, design = _ranked_corpus(1, shared=(7, 8))
    status, relations = _logratio_search(columns, design)
    assert any("f9" in r["name"] for r in relations)                          # no structural rank limit
    assert status.get(f"{F}:crank:log(f8/f7)") == "REDUCES_UNIT_EFFECT_HELD_OUT"
    confirmed = [name for name, s in status.items() if s == "REDUCES_UNIT_EFFECT_HELD_OUT"]
    assert confirmed == [f"{F}:crank:log(f8/f7)"], confirmed


def test_invariant_between_very_distant_frequencies():
    columns, design = _ranked_corpus(2, shared=(1, 9))
    status, _ = _logratio_search(columns, design)
    assert status.get(f"{F}:crank:log(f9/f1)") == "REDUCES_UNIT_EFFECT_HELD_OUT"
    assert np.median(columns[f"{F}:crank9:f"][0]) / np.median(columns[f"{F}:crank1:f"][0]) > 10


def _chirp(f_start, f_stop, seconds=0.3, level=0.1, noise=1e-4, seed=0):
    t = np.arange(int(seconds * SR)) / SR
    frequency = f_start + (f_stop - f_start) * t / seconds
    phase = 2 * np.pi * np.cumsum(frequency) / SR
    return level * np.cos(phase) + noise * np.random.default_rng(seed).standard_normal(len(t))


def _components(x, resolution=0.032, mode="isolated"):
    events = measure_events(x, SR, 0, len(x), mode, MeasureConfig(resolutions_s=(resolution,)))
    return events, events["resolutions"][0]["components"]


def test_same_median_different_trajectories_are_separated_by_shape_features():
    rising = [_components(_chirp(900 + d, 1100 + d, seed=d))[1][0] for d in (0, 15, 30)]
    falling = [_components(_chirp(1100 + d, 900 + d, seed=d))[1][0] for d in (0, 15, 30)]
    for up, down in zip(rising, falling):
        assert abs(up[CF["frequency_hz"]] - down[CF["frequency_hz"]]) < 5          # the medians agree
        assert up[CF["frequency_slope_hz_per_s"]] > 0 > down[CF["frequency_slope_hz_per_s"]]
        assert up[CF["frequency_start_hz"]] < up[CF["frequency_end_hz"]]
        assert down[CF["frequency_start_hz"]] > down[CF["frequency_end_hz"]]
        assert up[CF["frequency_rise_fraction"]] > 0.5 and down[CF["frequency_fall_fraction"]] > 0.5


def test_event_order_is_the_only_distinctive_property():
    design, ui, li, _, rng = _design(units=40, labels=2, reps=6, seed=3)
    n = len(ui)
    t1 = rng.uniform(0.02, 0.08, n)
    delta = np.where(li == 0, 0.012, -0.012)
    t2 = 0.02 + np.mod(t1 - 0.02 + delta, 0.06)                   # same uniform marginal in both labels
    order = np.where(np.abs(t2 - t1) <= 0.005, 0.0, np.sign(t2 - t1))
    present = np.ones(n, bool)
    columns = {f"{F}:crank1:tmax": (t1, present), f"{F}:crank2:tmax": (t2, present), f"{F}:crank1~2:o_max": (order, present)}
    results = decompose_features(columns, design, list(columns), unit_mode="source_recording", bootstrap=40,
                                 test_bootstrap=99, min_units=12, workers=1)
    share = {name: (r["blocks"].get("label") or {}).get("omega2") or 0.0 for name, r in results.items()}
    assert share[f"{F}:crank1:tmax"] < 0.06 and share[f"{F}:crank2:tmax"] < 0.06
    assert share[f"{F}:crank1~2:o_max"] > 0.2
    # the order is measured from the signal: two components whose level maxima are 120 ms apart
    t = np.arange(int(0.36 * SR)) / SR
    for first, second, expected in ((0.1, 0.22, 1.0), (0.22, 0.1, -1.0), (0.15, 0.152, 0.0)):
        x = (0.1 * np.exp(-((t - first) / 0.05) ** 2) * np.cos(2 * np.pi * 700 * t)
             + 0.1 * np.exp(-((t - second) / 0.05) ** 2) * np.cos(2 * np.pi * 1900 * t))
        features = segment_features(measure_events(x, SR, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.016,))))
        if expected:
            assert features["isolated:res16:crank1~2:o_max"] == (PRESENT, expected)
        else:
            # 2 ms apart, inside the time bounds of both maxima: no order is demonstrated; simultaneity only when
            # demonstrated (same frame), otherwise the order is not decidable and not emitted (D4 tri-state)
            assert features.get("isolated:res16:crank1~2:o_max") in (None, (PRESENT, 0.0))


def test_spectral_shape_without_peaks_is_seen_by_the_band_family():
    # partial in D (band levels); the full spectral-surface analysis is stage E
    rng = np.random.default_rng(5)
    noise = rng.standard_normal(int(0.3 * SR))
    spectrum = np.fft.rfft(noise)
    freqs = np.fft.rfftfreq(len(noise), 1 / SR)
    low = np.fft.irfft(spectrum * (freqs < 1500), len(noise)) * 0.1
    high = np.fft.irfft(spectrum * (freqs > 3000), len(noise)) * 0.1
    level = {}
    for name, x in (("low", low), ("high", high)):
        features = segment_features(measure_events(x, SR, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.064,))))
        for band in ("band10_db", "band17_db"):                  # 794-1000 Hz and 3175-4000 Hz
            state, value = features[f"isolated:res64:{band}"]
            level[(name, band)] = value if state == PRESENT else -math.inf
    assert level[("low", "band10_db")] > -math.inf and level[("high", "band17_db")] > -math.inf
    assert level[("low", "band10_db")] - level[("low", "band17_db")] > 20
    assert level[("high", "band17_db")] - level[("high", "band10_db")] > 20


def test_cross_resolution_correspondence_is_physical_not_by_rank():
    def row(f, se=0.5, first=0.0, last=0.2):
        r = np.zeros(len(COMPONENT_FIELDS))
        r[CF["frequency_hz"]], r[CF["frequency_se_hz"]], r[CF["first_s"]], r[CF["last_s"]] = f, se, first, last
        return r

    long = np.array([row(1000), row(1100), row(2500)])
    short = np.array([row(1050), row(2500)])
    matches, groups, counts = _match(long, short, 62.5, 250.0, 0.032, 0.008)
    assert {i: j for i, (j, _) in matches.items()} == {2: 1}    # the lone 2500 Hz component only
    assert counts["many_one"] == 1                              # 1050 Hz at 16 ms is two components at 64 ms
    assert groups["many_one"] == {0: [0, 1]}                    # kept as a group, never forced to one match
    # no correspondence without time overlap, whatever the rank
    late = np.array([row(2500, first=0.5, last=0.7)])
    assert _match(long[2:], late, 62.5, 250.0, 0.032, 0.008)[0] == {}
    # on a signal: a stationary component is matched across resolutions with |log ratio| ~ 0
    t = np.arange(int(0.3 * SR)) / SR
    x = 0.1 * np.cos(2 * np.pi * 2500 * t) + 1e-4 * np.random.default_rng(0).standard_normal(len(t))
    features = segment_features(measure_events(x, SR, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.016, 0.064))))
    assert features["isolated:x64~16:matched_count"] == (PRESENT, 1.0)
    assert abs(features["isolated:x64~16:crank1:lf"][1]) < 1e-3


def test_relative_phase_is_distinctive_and_time_shift_invariant():
    rng = np.random.default_rng(3)
    values = {}
    for psi in (0.0, np.pi / 2):
        for shift in (0, 37, 211):
            t = (np.arange(int(0.35 * SR)) + shift) / SR
            f0 = 180 * (1 + 0.03 * np.sin(2 * np.pi * 4 * t))
            phase = 2 * np.pi * np.cumsum(f0) / SR
            x = 0.1 * np.cos(phase) + 0.05 * np.cos(2 * phase + psi) + 1e-4 * rng.standard_normal(len(t))
            features = segment_features(measure_events(x, SR, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.032,))))
            values[(psi, shift)] = (features["isolated:res32:crank1~2:rph_c"][1], features["isolated:res32:crank1~2:rph_s"][1])
    for shift in (0, 37, 211):
        assert values[(0.0, shift)] == pytest.approx((1.0, 0.0), abs=0.02)
        assert values[(np.pi / 2, shift)] == pytest.approx((0.0, 1.0), abs=0.02)
    # two inharmonic components: no consistent relative phase, the feature is not emitted
    t = np.arange(int(0.35 * SR)) / SR
    x = 0.1 * np.cos(2 * np.pi * 180 * t) + 0.05 * np.cos(2 * np.pi * 437 * t)
    features = segment_features(measure_events(x, SR, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.032,))))
    assert "isolated:res32:crank1~2:rph_c" not in features


def test_two_speaker_dependent_levels_form_a_speaker_independent_linear_relation():
    design, ui, li, _, rng = _design(units=45, labels=8, reps=3, seed=6)
    n = len(ui)
    intensity = rng.normal(0, 6, 45)[ui]
    l1 = intensity + rng.normal(0, 4, 8)[li] + rng.normal(0, 0.4, n)
    l2 = 0.5 * intensity + rng.normal(0, 4, 8)[li] + rng.normal(0, 0.4, n)
    present = np.ones(n, bool)
    columns = {f"{F}:crank1:L": (l1, present), f"{F}:crank2:L": (l2, present)}
    relations = generate(list(columns))
    lin = next(r for r in relations if r["op"] == "lin")
    discovery, _ = split_units(design.unit)
    assert abs(fit_lambda(columns, lin, design, np.isin(design.unit, list(discovery))) - 0.5) < 0.1
    scored = {s["name"]: s for s in discover(columns, design, relations, discovery=discovery)}
    assert scored[f"{F}:crank:L2-lambda L1"]["status"] == "CANDIDATE"
    assert scored[f"{F}:crank:L2-lambda L1"]["unit_share"] < 0.05 < scored[f"{F}:crank:L2-L1"]["unit_share"]


def test_only_a_combination_of_two_properties_is_distinctive():
    design, ui, li, _, rng = _design(units=40, labels=2, reps=8, seed=7)
    n = len(ui)
    a = rng.choice([-1.0, 1.0], n) * rng.uniform(0.5, 1.0, n)
    b = np.where(li == 0, np.sign(a), -np.sign(a)) * rng.uniform(0.5, 1.0, n)   # sign(a b) = label, b alone symmetric
    present = np.ones(n, bool)
    columns = {f"{F}:crank1~2:fco": (a, present), f"{F}:crank1~2:lr_s": (b, present)}
    relations = [r for r in generate(list(columns)) if r["op"] == "interaction"]
    assert relations
    scored = discover(columns, design, relations, discovery=set(design.unit))
    single = decompose_features(columns, design, list(columns), unit_mode="source_recording", bootstrap=0,
                                test_bootstrap=0, min_units=12, workers=1, within_test=False)
    assert max((r["blocks"]["label"]["omega2"] or 0.0) for r in single.values()) < 0.06
    assert scored[0]["label_share"] > 0.3


def _presence_set(seed=8, units=24):
    """crank3 exists only in the rare label (one segment per unit, two components elsewhere)."""
    rng = np.random.default_rng(seed)
    names = [f"{F}:crank1:f", f"{F}:crank2:f", f"{F}:crank3:f", f"{F}:certain_count"]
    rows, meta = [], []
    for u in range(units):
        for label, reps in (("common_a", 4), ("common_b", 4), ("rare", 1)):
            for r in range(reps):
                count = 3 if label == "rare" else 2
                row = {f"{F}:crank{k}:f": (PRESENT, 400.0 * k + rng.normal(0, 10)) for k in range(1, count + 1)}
                row[f"{F}:certain_count"] = (PRESENT, float(count))
                rows.append(row)
                meta.append({"segment_id": f"u{u}{label}{r}", "label": label, "split": "train", "speaker_unit": f"s{u}",
                             "speaker_unit_kind": "unverified", "source_record_id": f"s{u}", "start": r * 1600,
                             "sample_rate": 16000, "duration_s": 0.1, "prev": "#", "next": "#", "condition": ""})
    return EventSet.from_rows(rows, meta), names


def test_property_specific_to_a_single_rare_class_is_kept():
    eventset, names = _presence_set()
    values, states = eventset.column(f"{F}:crank3:f")
    labels = np.array([m["label"] for m in eventset.meta])
    assert (states[labels == "common_a"] == ABSENT).all() and (states[labels == "rare"] == PRESENT).all()
    from phonolab.stage_d import design_for

    design, keep, _ = design_for(eventset.meta, "source_recording")
    discovery, _ = split_units(design.unit)
    mask = np.isin(design.unit, list(discovery))
    out = presence_exclusivity(eventset, [f"{F}:crank3:f"], design, keep, mask)
    top = out["labels"]["rare"]["top"]
    assert top and top[0]["feature"] == f"{F}:crank3:f" and top[0]["rate"] == 1.0 and top[0]["best_other_rate"] == 0.0


def test_relation_distinctive_only_through_an_extreme_value_is_flagged():
    design, ui, li, _, rng = _design(units=36, labels=6, reps=3, seed=9)
    n = len(ui)
    present = np.ones(n, bool)
    f1 = rng.uniform(400, 500, n)
    f2 = f1 + rng.uniform(200, 300, n)
    f3 = f2 + rng.uniform(300, 400, n)
    se = np.full(n, 1.0)
    f2[5] = f1[5] + 3.0                     # denominator f2 - f1 = 3 se: passes the zero test, near a singularity
    f2[6] = f1[6] + 1.0                     # 1 se: not distinguishable from zero -> UNMEASURABLE row
    columns = {f"{F}:crank1:f": (f1, present), f"{F}:crank2:f": (f2, present), f"{F}:crank3:f": (f3, present),
               f"{F}:crank1:f_se": (se, present), f"{F}:crank2:f_se": (se, present), f"{F}:crank3:f_se": (se, present)}
    relation = next(r for r in generate([f"{F}:crank{k}:f" for k in (1, 2, 3)]) if r["op"] == "distratio")
    values, ok, extra = evaluate(relation, columns, design.duration, with_uncertainty=True)
    assert not ok[6] and extra["reasons"]["DENOMINATOR_NOT_DISTINGUISHABLE_FROM_ZERO"] == 1
    audit = extreme_audit(values, ok, extra, np.ones(n, bool))
    assert 5 in audit["rows"] and audit["by_kind"].get("NEAR_SINGULARITY", 0) >= 1
    assert extra["condition"][5] > 10 * np.nanmedian(extra["condition"])


def test_apparent_stability_from_very_low_coverage_is_not_reported_as_stable():
    design, ui, li, _, rng = _design(units=36, labels=6, reps=3, seed=10)
    n = len(ui)
    values = 1000 + rng.normal(0, 1, n)
    present = li == 0                                    # only one label carries the property
    results = decompose_features({"x": (values, present)}, design, ["x"], unit_mode="source_recording", bootstrap=40,
                                 test_bootstrap=99, min_units=12, workers=1)
    assert results["x"]["class"] in ("LOW_COVERAGE", "INSUFFICIENT") and results["x"]["class"] != "BOUNDED_SMALL"
    assert results["x"]["labels_covered"] < 2


def test_crossing_components_lose_their_certain_rank_but_stay_measured():
    t = np.arange(int(0.4 * SR)) / SR
    x = (0.05 * np.cos(2 * np.pi * 1500 * t) + 0.05 * np.cos(2 * np.pi * (1000 + 1500 * t) * t)
         + 1e-4 * np.random.default_rng(0).standard_normal(len(t)))
    events = measure_events(x, SR, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.064,)))
    components = events["resolutions"][0]["components"]
    crossing = np.flatnonzero(components[:, CF["crossings"]] > 0)
    assert len(crossing) >= 2
    features = segment_features(events)
    for i in crossing:
        assert f"isolated:res64:crank{i + 1}:f" in features
        assert f"isolated:res64:rank{i + 1}:f" not in features      # the strict rank is not certain


def test_no_demonstrable_invariant_gives_no_confirmed_relation():
    design, ui, li, _, rng = _design(units=45, labels=8, reps=3, seed=11)
    n = len(ui)
    present = np.ones(n, bool)
    columns = {f"{F}:crank{k}:f": (np.exp(rng.normal(0, 0.12, 45))[ui] * rng.uniform(400 * k - 200, 400 * k, 8)[li]
                                   * np.exp(rng.normal(0, 0.01, n)), present) for k in range(1, 5)}
    discovery, held = split_units(design.unit)
    out = search(columns, design, generate(list(columns)), discovery=discovery, held_out=held, top=20, bootstrap=60,
                 test_bootstrap=99)
    assert out["summary"]["by_status_held_out"].get("REDUCES_UNIT_EFFECT_HELD_OUT", 0) == 0


# --------------------------------------------------------------------------- uncertainty, grammar, representation

def test_per_point_uncertainty_calibration_is_conservative():
    config = MeasureConfig(resolutions_s=(0.032,))
    f_err, l_err, snr = [], [], []
    for seed in range(8):
        rng = np.random.default_rng(seed)
        t = np.arange(int(0.4 * SR)) / SR
        f0, amplitude = 1000 + rng.uniform(-30, 30), 0.1
        sigma = amplitude / np.sqrt(2) / 10
        x = amplitude * np.cos(2 * np.pi * f0 * t + rng.uniform(0, 6)) + sigma * rng.standard_normal(len(t))
        resolution = analyze_signal(x, SR, config).resolutions[0]
        peaks = resolution.peaks()
        keep = (peaks.flags == 0) & (np.abs(peaks.frequency - f0) < 50)
        frames = np.unique(peaks.frame[keep])[::resolution.spec.size // resolution.spec.hop]
        keep &= np.isin(peaks.frame, frames)
        f_err += list(peaks.frequency[keep] - f0)
        l_err += list(20 * np.log10(peaks.amplitude[keep] / amplitude))
        snr += list(peaks.snr_db[keep])
    root = np.sqrt(2 * 10 ** (np.median(snr) / 10))
    lobe = LOBE_HALF_WIDTH[config.window] * SR / resolution.spec.size
    predicted_f, predicted_l = KAPPA_F * lobe / root, KAPPA_L * 8.686 / root
    assert np.std(f_err) <= predicted_f <= 2 * np.std(f_err)
    assert np.std(l_err) <= predicted_l <= 2 * np.std(l_err)


def test_grammar_respects_units_scales_and_has_no_fixed_span():
    names = ([f"{F}:crank{k}:{p}" for k in (1, 2, 3) for p in ("f", "L", "tmax", "fs", "fa", "fe")]
             + [f"{F}:band{j}_db" for j in range(20)] + [f"{F}:energy_db"])
    relations = generate(names)
    for r in relations:
        units = {parse_feature(n)["property"] for n in r["inputs"]}
        if r["op"] in ("logratio", "reldiff", "power", "ratio"):
            assert not ({"L", "energy_db"} & units) and not any(u.startswith("band") for u in units), r["name"]
    assert any(r["name"] == f"{F}:band19-band0" for r in relations)            # far bands: no band span
    assert any(r["family"] == "trajectory" for r in relations)
    assert any(r["family"] == "component vs global" for r in relations)
    # event chains of 3 and then 4 events
    pairs = [f"{F}:crank{a}~{b}:o_max" for a in range(1, 5) for b in range(a + 1, 5)]
    chains = [r for r in generate(pairs) if r["op"] == "chain"]
    assert chains and all(r["events"] == 3 for r in chains)
    longer = extend_chains(chains, set(pairs))
    assert longer and all(r["events"] == 4 for r in longer)
    columns = {name: (np.array([1.0, 1.0, -1.0, 0.0]), np.ones(4, bool)) for name in pairs}
    v, p = evaluate(longer[0], columns, np.ones(4))
    assert v.tolist() == [1.0, 1.0, -1.0, 0.0]


def test_affinely_equivalent_expressions_have_one_fingerprint():
    rng = np.random.default_rng(0)
    x = rng.normal(size=50)
    rows = np.ones(50, bool)
    assert fingerprint(x, rows) == fingerprint(-3 * x + 7, rows)
    assert fingerprint(x, rows) != fingerprint(np.exp(x), rows)


def test_reliability_marks_relations_drowned_in_measurement_noise():
    rng = np.random.default_rng(1)
    n = 200
    present = np.ones(n, bool)
    f1 = 500 + rng.normal(0, 1.0, n)                 # true variation 1 Hz, measurement error 5 Hz
    columns = {f"{F}:crank1:f": (f1, present), f"{F}:crank2:f": (f1 + 300 + rng.normal(0, 1.0, n), present),
               f"{F}:crank1:f_se": (np.full(n, 5.0), present), f"{F}:crank2:f_se": (np.full(n, 5.0), present)}
    relation = next(r for r in generate([f"{F}:crank1:f", f"{F}:crank2:f"]) if r["op"] == "diff")
    values, ok, extra = evaluate(relation, columns, np.ones(n), with_uncertainty=True)
    result = stability(values, ok, extra, present)
    assert result["status"] == "UNMEASURABLE" and result["reliability"] < 0


def test_every_component_is_measured_without_a_rank_cap():
    t = np.arange(int(0.3 * SR)) / SR
    x = sum(0.004 * (1 + k) * np.cos(2 * np.pi * (250 * k + 37) * t) for k in range(1, 13))   # distinct levels
    features = segment_features(measure_events(x, SR, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.064,))))
    assert "isolated:res64:crank12:f" in features and "isolated:res64:lrank12:L" in features
    assert "isolated:res64:crank1~12:lr" in features
    assert features["isolated:res64:crank12:f"][1] == pytest.approx(250 * 12 + 37, abs=1)


def test_pair_relations_use_common_frames_only():
    hop, window = 0.001, 0.016
    frames_a, frames_b = np.arange(0, 60), np.arange(30, 90)
    a = np.column_stack([np.zeros(60), frames_a, frames_a * hop, np.full(60, 500.0), np.full(60, -20.0), np.zeros(60), np.full(60, 40.0)])
    b = np.column_stack([np.ones(60), frames_b, frames_b * hop, 1000.0 + 0 * frames_b, np.full(60, -26.0), np.zeros(60), np.full(60, 40.0)])
    ca, cb = np.zeros(len(COMPONENT_FIELDS)), np.zeros(len(COMPONENT_FIELDS))
    out = pair_relations(a, b, ca, cb, hop_s=hop, window_s=window, lobe_hz=250.0)
    assert out["lr"] == pytest.approx(math.log(2)) and out["dL"] == pytest.approx(-6.0)
    assert out["lr_s"] == pytest.approx(0.0, abs=1e-9)


def test_selection_never_looks_at_held_out_values():
    eventset = _eventset(units=48)
    report = analyze(eventset, bootstrap=30, test_bootstrap=49, top=4, min_units=12, profiles=False, synthetic_audits=False)
    held = set(split_units([m["speaker_unit"] for m in eventset.meta])[1])
    shaken_values = eventset.values.copy()
    in_held = np.isin(np.array([eventset.meta[r]["speaker_unit"] for r in eventset.rows]), list(held))
    shaken_values[in_held] = shaken_values[in_held] * 3.0 + 11.0
    shaken = EventSet(eventset.names, eventset.rows, eventset.cols, shaken_values, eventset.states, eventset.meta,
                      eventset.clusters, eventset.stats)
    again = analyze(shaken, bootstrap=30, test_bootstrap=49, top=4, min_units=12, profiles=False, synthetic_audits=False)
    assert report["ledger"]["eligible_by_family"] == again["ledger"]["eligible_by_family"]
    for name, r in report["events"]["features"].items():
        assert r["class"] == again["events"]["features"][name]["class"]
        assert r.get("unit_total") == pytest.approx(again["events"]["features"][name].get("unit_total"), abs=1e-12)
    first = {s["name"]: s["status"] for s in report["cancellation"]["discovery"]}
    second = {s["name"]: s["status"] for s in again["cancellation"]["discovery"]}
    assert first == second
    assert report["cancellation"]["summary"]["held_out_independence"].startswith("COMPROMISED")


def test_implied_absent_needs_complete_certain_evidence():
    rows = [{f"{F}:crank1:f": (PRESENT, 500.0), f"{F}:certain_count": (PRESENT, 1.0)},
            {f"{F}:crank1:f": (PRESENT, 520.0)},                                  # evidence not certain
            {f"{F}:crank1:f": (PRESENT, 510.0), f"{F}:crank2:f": (PRESENT, 900.0), f"{F}:certain_count": (PRESENT, 2.0)}]
    meta = [{"label": "a"}, {"label": "a"}, {"label": "b"}]
    eventset = EventSet.from_rows(rows, meta)
    _, states = eventset.column(f"{F}:crank2:f")
    assert states.tolist() == [ABSENT, UNMEASURABLE, PRESENT]
