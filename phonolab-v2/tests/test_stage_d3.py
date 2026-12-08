"""Etapa D3: teste sintetice de regresie pentru cerințele 21-34 (un test pe defect / familie)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from phonolab.cancellation import confirm, discover, generate, split_units
from phonolab.contrasts import D_MIN, analyze_contrasts, complementary_cover
from phonolab.decompose import Design, classify, decompose
from phonolab.grammar import evaluate
from phonolab.harmonics import harmonic_analysis, sieve
from phonolab.inference import lambda_audit, paired_unit_bootstrap, reduction_type
from phonolab.stage_d import Checkpoint, EventSet, cancellation
from phonolab.stage_d_audit import fixed_effect_design, fixed_effect_field, synthetic_design
from phonolab.surfaces import PRESENT

F = "internal:res64"


_fixed_design, _field = fixed_effect_design, fixed_effect_field


def _rejections(scenario, sims=30, bootstrap=60):
    count = 0
    for s in range(sims):
        rng = np.random.default_rng(5000 + s)
        d = _fixed_design(rng, unbalanced=scenario == "unbalanced")
        kw = {"ar": 0.6 if scenario == "ar" else 0.0, "skew": scenario == "skew"}
        if scenario == "real":
            x, r = _field(rng, d, 1.0, 1.0, 1.0), _field(rng, d, 0.2, 1.0, 1.0)
        elif scenario == "nearzero":
            x, r = _field(rng, d, 0.15, 1.0, 1.0), _field(rng, d, 0.15, 1.0, 1.0)
        else:
            x, r = _field(rng, d, 1.0, 1.0, 1.0, **kw), _field(rng, d, 1.0, 1.0, 1.0, **kw)
        out = paired_unit_bootstrap(r, [x], np.ones(len(x), bool), d, bootstrap=bootstrap, rng=rng, rank=False)
        count += out["status"] == "ESTIMATED" and out["raw"]["p_iut"] <= 0.05
    return count


@pytest.mark.parametrize("scenario", ["null", "ar", "skew", "unbalanced", "nearzero"])
def test_paired_bootstrap_keeps_its_level_under_the_null(scenario):
    # 30 simulations at alpha = 0.05: P(X >= 6 | p = 0.05) ~ 0.016 for a calibrated test (1000 null
    # simulations in the audit give 5.3%)
    assert _rejections(scenario) <= 5


def test_paired_bootstrap_detects_a_real_reduction():
    assert _rejections("real") >= 28


def test_min_statistic_is_tested_against_every_input_and_ambiguity_is_reported():
    rng = np.random.default_rng(3)
    d = _fixed_design(rng)
    x = _field(rng, d, 1.0, 1.0, 1.0)
    x2 = x + rng.normal(0, 0.05, len(x))                # nearly identical inputs: min is not smooth here
    r = _field(rng, d, 0.2, 1.0, 1.0)
    out = paired_unit_bootstrap(r, [x, x2], np.ones(len(x), bool), d, bootstrap=80, rng=rng)
    raw = out["raw"]
    assert raw["argmin_ambiguous"] is True
    assert len(raw["per_input"]) == 2 and raw["p_iut"] == max(i["p_value"] for i in raw["per_input"])
    assert raw["p_iut"] <= 0.05 and out["rank"]["p_iut"] <= 0.05
    assert out["valid_replicates"] + out["invalid_replicates"] == 80
    assert out["marginal_rule_diagnostic"]["status"] in ("SEPARATED", "OVERLAP")


def _reduction(r, x, d, rng):
    out = paired_unit_bootstrap(r, [x], np.ones(len(x), bool), d, bootstrap=80, rng=rng)
    raw, ranked = out["raw"], out["rank"]
    lo = (raw["relation_label_share_ci95"] or [0, 0])[0]
    return reduction_type(out, significant=raw["p_iut"] <= 0.05 and ranked["p_iut"] <= 0.05,
                          phi_significant=raw["phi_p_iut"] <= 0.05 and ranked["phi_p_iut"] <= 0.05,
                          label_retained=lo >= 0.06), out


def test_artificial_reductions_are_told_apart_from_a_true_removal():
    rng = np.random.default_rng(11)
    d = _fixed_design(rng, units=40)
    units, labels = np.unique(d.unit), np.unique(d.label)
    ue = dict(zip(units, rng.normal(0, 1.0, len(units))))
    le = dict(zip(labels, np.linspace(-1.5, 1.5, len(labels))))
    u = np.array([ue[x] for x in d.unit])
    lab = np.array([le[x] for x in d.label])
    e = rng.normal(0, 0.5, len(u))
    x = u + lab + e
    assert _reduction(lab + e, x, d, rng)[0] == "TRUE_UNIT_REMOVAL"                 # unit part removed
    kind, out = _reduction(x + rng.normal(0, 2.5, len(x)), x, d, rng)                # residual noise added
    assert kind == "ARTIFICIAL_RESIDUAL_INFLATION", kind
    assert out["raw"]["per_input"][0]["residual_increase"] > 0
    assert _reduction(0.05 * u + e, x, d, rng)[0] == "JOINT_REMOVAL"                 # unit and label removed
    assert _reduction(3 * x + 7, x, d, rng)[0] == "SCALE_ONLY"                       # same separation, new scale
    profile = out["variance"][0]
    for key in ("ss_total", "variance_total", "residual_share", "unit_adjusted", "unit_marginal", "label_adjusted",
                "label_marginal", "within_label_ss_fraction", "between_label_ss_fraction", "label_signal_to_residual",
                "interaction", "duration", "unit_within_class_eta2_median"):
        assert key in profile


def test_missing_interval_is_never_replaced_by_a_point_estimate():
    result = {"status": "ESTIMATED", "blocks": {"unit": {"omega2": 0.01, "identifiable": "IDENTIFIABLE"},
                                                 "label": {"omega2": 0.5}}}
    assert classify(result) == "INSUFFICIENT_EVIDENCE"
    result["blocks"]["unit"]["ci95"] = [0.0, 0.02]
    assert classify(result) == "INSUFFICIENT_EVIDENCE"            # label interval still missing
    result["blocks"]["label"]["ci95"] = [0.3, 0.6]
    assert classify(result) == "LABEL"


def test_a_failed_input_is_never_dropped_to_let_a_relation_pass():
    design, ui, li, _, rng = synthetic_design(units=45, labels=6, seed=4)
    n = len(ui)
    present = np.ones(n, bool)
    columns = {f"{F}:crank1:f": (np.full(n, 500.0), present),                     # constant: not estimable
               f"{F}:crank2:f": (1500 + 50 * rng.normal(size=45)[ui] + 200 * li + rng.normal(0, 5, n), present)}
    relations = [r for r in generate(list(columns)) if r["op"] == "diff"]
    discovery, held = split_units(design.unit)
    scored = discover(columns, design, relations, discovery=discovery)
    assert scored[0]["status"] == "INSUFFICIENT" and "inputs not estimable" in scored[0]["reason"]
    out = confirm(columns, design, [{**relations[0], "path": "CANCELLATION"}], held_out=held, bootstrap=40, test_bootstrap=99)
    entry = out["evaluated"][0]
    assert entry["status"] == "INSUFFICIENT_EVIDENCE" and "inputs not estimable" in entry["reason"]


def test_residual_inflation_is_not_a_discovery_candidate():
    design, ui, li, _, rng = synthetic_design(units=60, labels=6, reps=4, seed=8)
    n = len(ui)
    present = np.ones(n, bool)
    systematic = 40 * rng.normal(size=60)[ui] + 40 * (li - 2.5)     # unit + label, unit share of a ~ 1/2
    a = 1000 + systematic + rng.normal(0, 5, n)
    other_unit = 40 * rng.normal(size=60)[ui]
    # b - a = systematic + other_unit + noise: a smaller unit share than both inputs, obtained only by residual
    # noise -- the unit's fraction of the systematic variance (phi) is *larger* than in either input
    b = 3000 + 2 * systematic + other_unit + rng.normal(0, 90, n)
    columns = {f"{F}:crank1:f": (a, present), f"{F}:crank2:f": (b, present)}
    relation = next(r for r in generate(list(columns)) if r["op"] == "diff")
    discovery, held = split_units(design.unit)
    scored = discover(columns, design, [relation], discovery=discovery)[0]
    assert scored["gain"] > 0 and scored["label_share"] >= 0.06
    assert scored["status"] == "RESIDUAL_ONLY", scored["status"]
    # the same mixture twice (phi equal in the population): discovery point estimates may rank it, the
    # held-out paired test must not confirm it
    b = 3000 + 2 * systematic + rng.normal(0, 90, n)
    columns[f"{F}:crank2:f"] = (b, present)
    out = confirm(columns, design, [{**relation, "path": "CANCELLATION"}], held_out=held, bootstrap=60, test_bootstrap=99)
    entry = out["evaluated"][0]
    assert entry["status"] != "REDUCES_UNIT_EFFECT_HELD_OUT", entry["status"]
    assert entry["reduction_type"] != "TRUE_UNIT_REMOVAL"


def test_coverage_denominator_is_the_subset_population():
    design, ui, li, _, rng = synthetic_design(units=40, labels=4, seed=2)
    n = len(ui)
    half = np.isin(design.unit, [f"s{u}" for u in range(20)])
    y = rng.normal(size=40)[ui] + li + rng.normal(0, 0.3, n)
    result = decompose(y, half, design, population=half, min_units=12)
    assert all(abs(v - 1.0) < 1e-12 for v in result["label_coverage"].values())
    assert result["coverage_biased"] is False and result["rows_population"] == int(half.sum())
    old = decompose(y, half, design, min_units=12)          # every row as denominator: half of each label
    assert all(abs(v - 0.5) < 0.1 for v in old["label_coverage"].values())


def test_lambda_audit_shows_attenuation_and_recovers_the_coefficient():
    rng = np.random.default_rng(21)
    units, labels, reps = 60, 5, 2
    ui = np.repeat(np.arange(units), labels * reps)
    li = np.tile(np.repeat(np.arange(labels), reps), units)
    n = len(ui)
    design = Design(np.array([f"u{u}" for u in ui]), np.array([f"l{x}" for x in li]), rng.uniform(0.05, 0.2, n),
                    np.zeros(n), ["x"] * n, ["x"] * n, ["c"] * n, np.array([f"u{u}" for u in ui]), [str(i) for i in range(n)])
    speaker = rng.normal(0, 0.08, units)[ui]                # true lambda = 1 on the log scale
    a = 500 * np.exp(speaker + 0.3 * li + rng.normal(0, 0.25, n))
    b = 2500 * np.exp(speaker + 0.1 * li + rng.normal(0, 0.05, n))
    out = lambda_audit(a, b, np.ones(n, bool), design, reference=1000.0, bootstrap=200, rng=rng)
    p, ci = out["point"], out["ci95"]
    assert p["ols"] < 0.8 and p["reliability_a"] < 0.8            # attenuated by the noise of the unit effects
    assert ci["errors_in_variables"][0] < 1.0 < ci["errors_in_variables"][1]
    assert out["identifiable"] is True and out["log"] is True and out["reference"] == 1000.0


def test_reference_of_the_logarithm_changes_no_share():
    rng = np.random.default_rng(0)
    n = 300
    present = np.ones(n, bool)
    cols = {f"{F}:crank1:f": (rng.uniform(300, 600, n), present), f"{F}:crank2:f": (rng.uniform(1000, 2000, n), present)}
    rel = next(r for r in generate(list(cols)) if r["op"] == "power")
    v1, _ = evaluate(rel, cols, np.ones(n), 0.5)
    raw = np.log(cols[f"{F}:crank2:f"][0]) - 0.5 * np.log(cols[f"{F}:crank1:f"][0])
    assert np.allclose(v1 - raw, (0.5 - 1) * math.log(1000.0))   # a constant only


def test_dependent_inputs_use_the_worst_case_propagation():
    n = 50
    present = np.ones(n, bool)
    cols = {f"{F}:crank1:fa": (np.full(n, 500.0), present), f"{F}:crank1:fe": (np.full(n, 520.0), present),
            f"{F}:crank1:f_se": (np.full(n, 2.0), present), f"{F}:crank2:fe": (np.full(n, 900.0), present),
            f"{F}:crank2:f_se": (np.full(n, 2.0), present)}
    same = {"name": "x", "op": "diff", "inputs": [f"{F}:crank1:fa", f"{F}:crank1:fe"], "family": "t"}
    other = {"name": "y", "op": "diff", "inputs": [f"{F}:crank1:fa", f"{F}:crank2:fe"], "family": "t"}
    _, _, e1 = evaluate(same, cols, np.ones(n), with_uncertainty=True)
    _, _, e2 = evaluate(other, cols, np.ones(n), with_uncertainty=True)
    s = 2.0 * math.sqrt(3)
    assert e1["dependent_inputs"] and np.allclose(e1["se"], 2 * s) and np.allclose(e1["se_independent"], math.hypot(s, s))
    # D5: components of the same resolution share the STFT noise through leakage; with their frequencies
    # unknown the worst case (rho = 1) is used -- a missing separation is never taken as independence
    assert e2["dependent_inputs"] and e2["input_rho_max"] == 1.0 and np.allclose(e2["se"], 2 * s)
    cols[f"{F}:crank1:f"] = (np.full(n, 500.0), present)
    cols[f"{F}:crank2:f"] = (np.full(n, 900.0), present)
    _, _, e3 = evaluate(other, cols, np.ones(n), with_uncertainty=True)
    # 400 Hz apart in a 64 ms window: far outside the main lobe, the correlation is negligible
    assert e3["input_rho_max"] < 1e-3 and np.allclose(e3["se"], math.hypot(s, s), rtol=1e-3)


def _contrast_corpus(seed=0, units=30):
    rng = np.random.default_rng(seed)
    labels = ["A", "B", "C", "D"]
    rows = [(u, lab, r) for u in range(units) for lab in labels for r in range(3)]
    n = len(rows)
    unit = np.array([f"u{u}" for u, _, _ in rows])
    label = np.array([lab for _, lab, _ in rows])
    design = Design(unit, label, rng.uniform(0.05, 0.2, n), np.zeros(n), ["x"] * n, ["x"] * n, ["c"] * n, unit,
                    [str(i) for i in range(n)])
    shift = rng.normal(0, 3, units)[[u for u, _, _ in rows]]
    g1 = {"A": 0.0, "B": 0.0, "C": 2.0, "D": 2.0}                 # separates {A, B} from {C, D}
    g2 = {"A": 0.0, "B": 2.0, "C": 0.0, "D": 2.0}                 # separates A-B and C-D
    present = np.ones(n, bool)
    cols = {"p1": (shift + np.array([g1[x] for x in label]) + rng.normal(0, 0.5, n), present),
            "p2": (shift + np.array([g2[x] for x in label]) + rng.normal(0, 0.5, n), present)}
    return cols, design


def test_contrasts_find_hard_pairs_groups_and_complementary_properties():
    cols, design = _contrast_corpus()
    mask = np.ones(len(design), bool)
    only1 = analyze_contrasts({"p1": cols["p1"]}, ["p1"], design, mask)
    assert ("A", "B") in only1["never_separated"] and ("C", "D") in only1["never_separated"]
    assert sorted(map(sorted, only1["groups_not_separated"])) == [["A", "B"], ["C", "D"]]
    both = analyze_contrasts(cols, ["p1", "p2"], design, mask)
    cover = both["complementary"]
    assert cover["pairs_covered"] == 6 and cover["best_single_property"] == 4 and cover["complementary_gain"] == 2
    assert [s["feature"] for s in cover["steps"]] in (["p1", "p2"], ["p2", "p1"])
    assert both["never_separated"] == [] and both["d_min"] == pytest.approx(D_MIN)
    assert set(both["one_vs_rest"]) == set() or all(item["lower_abs"] >= D_MIN for v in both["one_vs_rest"].values() for item in v)


def test_recording_sensitive_properties_are_not_used_by_the_cover():
    cover = complementary_cover({"x:rph_c": {0, 1, 2}, "x:f": {0}}, 3, sensitive={"rph_c"})
    assert [s["feature"] for s in cover["steps"]] == ["x:f"]


def test_harmonic_structure_is_found_without_imposing_periodicity():
    rng = np.random.default_rng(5)
    design, ui, li, _, _ = synthetic_design(units=30, labels=2, reps=6, seed=5)
    n = len(ui)
    rows, meta = [], []
    for i in range(n):
        row = {}
        if li[i] == 0:                                       # harmonic: multiples of a varying g
            g = rng.uniform(100, 140)
            freqs = [g * k for k in (1, 2, 3, 4, 5)]
        else:                                                # noise-like: unrelated components
            freqs = list(np.sort(rng.uniform(150, 2000, 5)))
        for k, f in enumerate(sorted(freqs), 1):
            row[f"internal:res64:crank{k}:f"] = (PRESENT, float(f))
            row[f"internal:res64:crank{k}:f_se"] = (PRESENT, 0.5)
        rows.append(row)
        meta.append({"label": design.label[i], "segment_id": str(i)})
    es = EventSet.from_rows(rows, meta)
    out = harmonic_analysis(es, np.arange(n), design, np.ones(n, bool), modes=("internal",), resolutions=["res64"],
                            null_rounds=10)
    r = out["internal:res64"]
    assert r["per_label"]["p0"]["harmonic_fraction"] > 0.9 and r["per_label"]["p1"]["harmonic_fraction"] < 0.2
    assert "p1" in r["labels_without_harmonic_evidence"]
    assert any(abs(p["ratio"] - 2) < 0.05 and p["nearest_integer"] == 2 for p in r["ratio_peaks"])
    h, g, _ = sieve(np.array([120.0, 240.0, 360.0]), np.array([0.5, 0.5, 0.5]))
    assert h == 1.0 and abs(g - 120) < 1e-9


def test_phase_properties_moved_by_polarity_are_recording_sensitive():
    from phonolab.phase_audit import phase_sensitivity, recording_sensitive_properties

    result = phase_sensitivity(resolutions=(0.032,), signals=("vibrato", "steady"))
    props = result["properties"]
    assert "polarity" in props["rph_angle"]["sensitive_to"] and props["rph_angle"]["recording_sensitive"]
    assert not props["phc"]["recording_sensitive"]
    assert {"rph_c", "rph_s"} <= recording_sensitive_properties(result)


def test_checkpoint_resumes_only_identical_analyses(tmp_path):
    a = Checkpoint(tmp_path, {"x": 1})
    a.save("phase", {"v": 3})
    assert Checkpoint(tmp_path, {"x": 1}).load("phase") == {"v": 3}
    assert Checkpoint(tmp_path, {"x": 2}).load("phase") is None
    assert Checkpoint(None, {"x": 1}).load("phase") is None


def test_every_family_keeps_a_floor_of_the_budget():
    design, ui, li, _, rng = synthetic_design(units=40, labels=5, seed=9)
    n = len(ui)
    present = np.ones(n, bool)
    columns = {}
    for k in range(1, 6):
        columns[f"{F}:crank{k}:f"] = (300 * k + 30 * rng.normal(size=40)[ui] + 40 * li + rng.normal(0, 5, n), present)
        columns[f"{F}:crank{k}:L"] = (rng.normal(0, 5, 40)[ui] + 3 * li + rng.normal(0, 1, n), present)
    discovery, held = split_units(design.unit)
    out = cancellation(columns, design, list(columns), unit_mode="source_recording", top=4, bootstrap=30, test_bootstrap=99,
                       min_units=12, workers=1, discovery=discovery, held_out=held, budget=40, exploration=0.0)
    ledger = out["ledger"]
    floor = ledger["family_floor"]
    for family, generated in ledger["generated_by_family"].items():
        assert ledger["evaluated_by_family"].get(family, 0) >= min(generated, floor), family
    assert ledger["selection_multiplicity"]["evaluated_in_discovery"] >= 40


def test_relations_untestable_on_held_out_get_no_slot():
    """A relation whose discovery coverage predicts < min_units held-out units (or < min_units units with
    two labels for the within-unit label test) is flagged and not selected; judged on discovery only."""
    from phonolab.cancellation import select, testable_on_held_out

    def item(name, units, two, gain):
        return {"name": name, "status": "CANDIDATE", "path": "CANCELLATION", "units": units, "units_two_labels": two,
                "label_share": 0.3, "unit_share": 0.3 - gain, "rank_label_share": 0.3, "rank_unit_share": 0.3 - gain}

    scored = [item("wide", 64, 60, 0.1), item("narrow", 18, 18, 0.25), item("one_label", 64, 15, 0.2)]
    assert testable_on_held_out(scored[0], 33 / 64, 12)
    assert not testable_on_held_out(scored[1], 33 / 64, 12)
    chosen = select(scored, 3, held_fraction=33 / 64, min_units=12)
    assert [s["name"] for s in chosen] == ["wide"]
    assert scored[1]["held_out_untestable"] and scored[2]["held_out_untestable"]
    assert len(select(scored, 3)) == 3          # without the rule every candidate competes


def _harmonic_field(se, seed=11):
    rng = np.random.default_rng(seed)
    design, ui, li, _, _ = synthetic_design(units=30, labels=2, reps=8, seed=seed)
    n = len(ui)
    rows, meta = [], []
    for i in range(n):
        row = {}
        if li[i] == 0:
            g = rng.uniform(100, 160)
            freqs = [g * k for k in (1, 2, 3, 5, 7, 9)]
        else:
            freqs = list(rng.uniform(100, 2500, 6))
        for k, f in enumerate(sorted(freqs), 1):
            row[f"internal:res64:crank{k}:f"] = (PRESENT, float(f))
            row[f"internal:res64:crank{k}:f_se"] = (PRESENT, se)
        rows.append(row)
        meta.append({"label": design.label[i], "segment_id": str(i)})
    es = EventSet.from_rows(rows, meta)
    return harmonic_analysis(es, np.arange(n), design, np.ones(n, bool), modes=("internal",), resolutions=["res64"],
                             null_rounds=10)["internal:res64"]


def test_harmonic_sieve_null_does_not_saturate_with_wide_windows():
    """D3 defect: with g = f_low / 4 and the window 2 * hypot(se_k, m * se_g) growing with the order m, any
    frequency was 'explained', the null reached h = 1 and no segment could be judged. Windows wider than
    the informative limit are now undecided and each candidate is scored by the chance probability of its
    hits: unrelated components stay near the 5 % null level, harmonic ones are found."""
    r = _harmonic_field(1.5)                         # real median SE of a component frequency: 1-2.8 Hz
    assert r["per_label"]["p0"]["harmonic_fraction"] > 0.8
    assert r["per_label"]["p1"]["harmonic_fraction"] < 0.15
    assert r["labels_with_harmonic_evidence"] == ["p0"]
    assert r["aggregate_h_test"]["p_rounds"] < 0.1
    wide = _harmonic_field(3.0)                      # only orders 2, 3, 5 decidable: weaker, never saturated
    assert wide["per_label"]["p1"]["harmonic_fraction"] < 0.15
    assert wide["per_label"]["p0"]["harmonic_fraction"] > 3 * wide["per_label"]["p1"]["harmonic_fraction"]
    assert wide["labels_with_harmonic_evidence"] == ["p0"]
    # an undecidable segment is not counted as explained
    h, g, d = sieve(np.array([100.0, 1013.0, 2077.0]), np.array([30.0, 30.0, 30.0]))
    assert not np.isfinite(h) and d == 0


def test_native_path_lists_identical_features_once_with_their_held_out_class():
    from phonolab.contrasts import paths

    def res(cls, unit, label, rows=100):
        return {"class": cls, "rows": rows, "units": 20, "unit_total": unit, "unit_total_ci95": [0.0, 0.04],
                "labels_covered": 5, "coverage_biased": False, "blocks": {"label": {"omega2": label}}}

    results = {"internal:res64:crank7:f": res("LABEL", 0.02, 0.25), "isolated:res64:crank7:f": res("LABEL", 0.02, 0.25),
               "internal:res32:crank2:f": res("LABEL", 0.03, 0.2), "internal:res32:band3_db": res("UNIT", 0.3, 0.0)}
    held = {"internal:res64:crank7:f": {"class": "UNRESOLVED", "unit_total_ci95": [0.0, 0.2]}}
    out = paths(results, None, None, held_out=held)["NATIVE_STABILITY"]
    assert out["count"] == 2 and out["duplicates_removed"] == 1
    first = out["items"][0]
    assert first["identical_to"] == ["isolated:res64:crank7:f"] and first["held_out_class"] == "UNRESOLVED"
    assert out["held_out_classes"] == {"UNRESOLVED": 1, "NOT_RE_ESTIMATED": 1}


def _blas_probe(names):
    """Worker-side probe: the BLAS environment and the columns seen by a worker process."""
    import os as _os

    from phonolab import stage_d
    return [(name, (_os.environ.get("OPENBLAS_NUM_THREADS"), _os.environ.get("OMP_NUM_THREADS"),
                    float(np.nansum(stage_d._STATE["columns"][name][0])))) for name in names]


@pytest.mark.parametrize("start", ["fork", "spawn"])
def test_parallel_workers_use_one_blas_thread_and_give_identical_results(monkeypatch, start):
    """N workers x N-thread BLAS oversubscribed the CPU (1 670 s instead of ~30 s on TRAIN). Every worker now runs
    with one BLAS thread, under fork and under spawn (Windows), and the decomposition is unchanged."""
    import multiprocessing
    import os

    from phonolab import stage_d

    design = synthetic_design(units=14, labels=4, reps=3, seed=3)[0]
    rng = np.random.default_rng(4)
    n = len(design)
    columns = {f"x{i}": (rng.normal(size=n) + (i % 3) * (design.label == design.label[0]), np.ones(n, bool))
               for i in range(6)}
    if start == "spawn":                             # no fork available: the Windows path
        real = multiprocessing.get_context

        def no_fork(method=None):
            if method == "fork":
                raise ValueError("fork unavailable")
            return real(method)
        monkeypatch.setattr(multiprocessing, "get_context", no_fork)
    before = os.environ.get("OPENBLAS_NUM_THREADS")
    probe = dict(stage_d._parallel(_blas_probe, [["x0", "x1"], ["x2", "x3"], ["x4", "x5"]], columns, design, {}, 2))
    assert all(v[0] == "1" and v[1] == "1" for v in probe.values())
    assert all(abs(probe[k][2] - float(np.nansum(columns[k][0]))) < 1e-9 for k in columns)
    assert os.environ.get("OPENBLAS_NUM_THREADS") == before       # the parent environment is restored
    kwargs = dict(unit_mode="source_recording", bootstrap=20, test_bootstrap=49, min_units=5, seed=0)
    serial = stage_d.decompose_features(columns, design, sorted(columns), workers=1, **kwargs)
    parallel = stage_d.decompose_features(columns, design, sorted(columns), workers=2, **kwargs)
    for name in columns:
        assert serial[name]["class"] == parallel[name]["class"]
        assert serial[name]["unit_total"] == parallel[name]["unit_total"]
        assert serial[name]["unit_total_ci95"] == parallel[name]["unit_total_ci95"]


def test_stage_d_measures_memory_without_the_posix_resource_module(monkeypatch):
    """`resource` does not exist on Windows: stage D must import and report memory without it."""
    import sys

    from phonolab import stage_d
    monkeypatch.setitem(sys.modules, "resource", None)       # import resource -> ImportError
    usage = stage_d._usage()
    assert usage["children_max_rss_mb"] is None
    assert usage["max_rss_mb"] is None or usage["max_rss_mb"] > 1.0
    assert stage_d.limit_blas_threads(1) >= 0
