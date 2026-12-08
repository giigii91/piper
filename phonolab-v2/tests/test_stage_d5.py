"""Stage D5: structural limits removed (lrank pairs, non-consecutive triplets, unlimited chains), searchable
trajectory events, derivatives only inside continuously measurable pieces, chain states, missing standard
errors never treated as zero, the heteroscedastic SE check."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from phonolab import trajectory as tj
from phonolab.events import feature_units, measure_events, segment_features
from phonolab.measurement import MeasureConfig
from phonolab.surfaces import PRESENT

SR = 16000


def _features(x, resolutions=(0.016,), mode="isolated"):
    return segment_features(measure_events(x, SR, 0, len(x), mode, MeasureConfig(resolutions_s=resolutions)))


def _complex(freqs, amps, seconds=0.3, noise=1e-4, seed=0):
    t = np.arange(int(seconds * SR)) / SR
    x = sum(a * np.sin(2 * np.pi * f * t + 0.3 * k) for k, (f, a) in enumerate(zip(freqs, amps)))
    return x + np.random.default_rng(seed).normal(0, noise, len(t))


# ----------------------------------------------------------------------------- searchable trajectory events

def test_every_extremum_inflection_and_interval_is_listed_with_its_time():
    t = np.arange(0, 0.6, 0.01)
    v = 100 * np.sin(2 * np.pi * t / 0.4)                 # maxima at 0.1, 0.5; minimum at 0.3
    listing = tj.shape_event_list(t, v, np.full(len(t), 0.5), np.arange(len(t)))
    # every extremum, each located within its own time bound (plateau of indistinguishable windows)
    assert len(listing["max"]) == 2 and len(listing["min"]) == 1
    for event, truth in zip(listing["max"] + listing["min"], (0.1, 0.5, 0.3)):
        assert event["t_se"] >= 0.005 and abs(event["t"] - truth) <= event["t_se"]
    # inflections between the extrema (zero crossings of the sine: 0.2, 0.4)
    assert any(abs(e["t"] - 0.2) <= 0.02 for e in listing["inf"]) and any(abs(e["t"] - 0.4) <= 0.02 for e in listing["inf"])
    # the intervals alternate rising / falling and their local rates carry a standard error
    directions = [r["dir"] for r in listing["run"] if r["dir"] != 0]
    assert directions[:3] == [1.0, -1.0, 1.0]
    rising = next(r for r in listing["run"] if r["dir"] == 1.0)
    assert rising["rate"] > 0 and 0 < rising["rate_se"] < rising["rate"]
    features = tj.indexed_shape_features("f", listing, origin=0.0)
    assert {"fmax1_t", "fmax2_t", "fmin1_v", "finf1_t", "frun1_rate_se"} <= set(features)
    assert all(tj.SHAPE_INDEXED.match(name) for name in features)
    assert tj.shape_unit("fmax2_v") == "Hz" and tj.shape_unit("frun3_rate") == "Hz/s"
    assert tj.shape_unit("Lrun1_rate") == "dB/s" and tj.shape_unit("lr_max1_t") == "s"
    assert tj.shape_unit("frun1_dir") == "order" and tj.shape_unit("fs") is None


def test_no_event_is_claimed_within_the_noise():
    rng = np.random.default_rng(0)
    t = np.arange(0, 0.5, 0.01)
    listing = tj.shape_event_list(t, rng.normal(0, 1, len(t)), np.full(len(t), 1.0), np.arange(len(t)))
    # stationary within its own uncertainty: one stable interval, no extremum demonstrated
    assert listing["max"] == [] and listing["min"] == []
    assert all(r["dir"] == 0 for r in listing["run"])


def test_indexed_events_reach_the_segment_features_with_units():
    t = np.arange(int(0.4 * SR)) / SR
    freq = 800 + 60 * np.sin(2 * np.pi * 5 * t)                      # vibrato: two maxima in 0.4 s
    x = 0.3 * np.sin(2 * np.pi * np.cumsum(freq) / SR) + np.random.default_rng(1).normal(0, 1e-4, len(t))
    features = _features(x)
    names = [n for n in features if n.startswith("isolated:res16:crank1:fmax")]
    assert any(n.endswith("fmax2_t") for n in names)
    for name in names:
        assert feature_units(name) in ("s", "Hz")


# ----------------------------------------------------------------------------- non-uniform grid, gaps

def test_pieces_split_where_no_window_covers_the_interval():
    parts = tj.pieces(np.array([0, 1, 2, 3, 6, 7, 30, 31, 32]), 4)
    assert [p.tolist() for p in parts] == [[0, 1, 2, 3, 4, 5], [6, 7, 8]]
    assert tj.pieces(np.array([], dtype=int), 4) == []


def test_no_derivative_spans_an_unmeasured_interval():
    """A steady tone that is silent for 80 ms and comes back 12 dB weaker: a fit across the gap would show
    a level slope; inside the longest measured piece the level is stable within its own uncertainty."""
    t = np.arange(int(0.5 * SR)) / SR
    amp = np.where(t < 0.2, 0.3, np.where(t < 0.28, 0.0, 0.3 * 10 ** (-12 / 20)))
    x = amp * np.sin(2 * np.pi * 700 * t) + np.random.default_rng(2).normal(0, 1e-4, len(t))
    f = _features(x)
    key = "isolated:res16:crank1:"
    assert f[key + "pieces_count"] == (PRESENT, 2.0)
    ls, ls_se = f[key + "Ls"][1], f[key + "Ls_se"][1]
    assert abs(ls) <= 3 * ls_se + 1.0                       # not the -12 dB / 0.2 s = -60 dB/s of the gap
    # demonstrated bound of the rate and the time the slope refers to
    assert f[key + "Ls_ub"][1] >= abs(ls) and f[key + "Ls_ub"][1] < 20
    assert 0 <= f[key + "Ls_t"][1] <= 0.5


# ----------------------------------------------------------------------------- structural limits

def test_every_level_ordered_pair_and_every_triplet_is_generated():
    x = _complex([400, 900, 1500, 2100, 2800, 3500], [0.3, 0.25, 0.2, 0.15, 0.1, 0.08])
    f = _features(x)
    assert "isolated:res16:lrank5~6:lr" in f                       # D4 stopped at the 4 strongest
    assert "isolated:res16:crank1~2~4:sr" in f                       # non-consecutive triplet
    assert "isolated:res16:crank2~4~6:sr" in f


def test_chains_extend_beyond_any_rank_distance():
    from phonolab.grammar import extend_chains, generate

    stem = "isolated:res32:crank"
    names = [f"{stem}1~2:o_on_max", f"{stem}2~90:o_max"]
    chains = [r for r in generate(names) if r["op"] == "chain"]
    longer = extend_chains(chains, set(names) | {f"{stem}90~150:o_max_on"})
    assert any(r["name"].startswith("isolated:res32:crank1<2<90<150") for r in longer)


def test_chain_states_are_distinct_and_incomplete_chains_are_counted():
    from phonolab.grammar import evaluate, generate

    stem = "isolated:res32:crank"
    names = [f"{stem}1~2:o_on_max", f"{stem}2~3:o_max"]
    rel = next(r for r in generate(names) if r["op"] == "chain")
    a = np.array([1.0, -1.0, 0.0, 1.0, 1.0])
    b = np.array([1.0, -1.0, 0.0, 0.0, 1.0])
    present_b = np.array([True, True, True, True, False])
    cols = {rel["inputs"][0]: (a, np.ones(5, bool)), rel["inputs"][1]: (b, present_b)}
    values, present, extra = evaluate(rel, cols, np.ones(5), with_uncertainty=True)
    assert values[:4].tolist() == [1.0, -1.0, 0.0, 2.0] and not present[4]
    assert extra["reasons"]["CHAIN_INCOMPLETE"] == 1
    assert extra["reasons"]["CHAIN_MIXED"] == 1 and extra["reasons"]["CHAIN_SIMULTANEOUS"] == 1


# ----------------------------------------------------------------------------- missing SE, denominators

def _cols(values: dict, n=6):
    return {name: (np.asarray(v, dtype=float), np.ones(n, bool)) for name, v in values.items()}


def test_missing_standard_error_is_unknown_not_zero():
    from phonolab.grammar import evaluate, generate

    base = "isolated:res16:crank"
    names = [f"{base}1:f", f"{base}2:f"]
    rel = next(r for r in generate(names) if r["op"] == "logratio")
    cols = _cols({names[0]: [500, 510, 490, 505, 495, 500], names[1]: [1000, 1020, 990, 1010, 0.0, 1000]})
    values, present, extra = evaluate(rel, cols, np.ones(6), with_uncertainty=True)
    assert not extra["propagated"] and np.all(np.isnan(extra["se"]))
    # only the sign can be checked: the zero is refused, the rest is kept and the missing SE is counted
    assert present.tolist() == [True, True, True, True, False, True]
    assert extra["reasons"]["LOG_ARGUMENT_NOT_POSITIVE"] == 1
    assert extra["reasons"]["LOG_ARGUMENT_UNCERTAINTY_MISSING"] >= 5


def test_each_denominator_is_checked_against_its_own_uncertainty():
    """relrate has two denominators: the second one (larger in value) is within twice its SE of zero; D4
    checked only the smaller value against that value's SE and kept the row."""
    from phonolab.grammar import evaluate, generate

    base = "isolated:res16:crank"
    names = [f"{base}{k}:{p}" for k in (1, 2) for p in ("f", "fs")]
    rel = next(r for r in generate(names) if r["op"] == "relrate")
    n = 6
    cols = _cols({f"{base}1:f": [50] * n, f"{base}1:f_se": [1] * n, f"{base}1:fs": [10] * n, f"{base}1:fs_se": [1] * n,
                  f"{base}2:f": [80] * n, f"{base}2:f_se": [50] * n, f"{base}2:fs": [10] * n, f"{base}2:fs_se": [1] * n})
    values, present, extra = evaluate(rel, cols, np.ones(n), with_uncertainty=True)
    assert not present.any()
    assert extra["reasons"]["DENOMINATOR_NOT_DISTINGUISHABLE_FROM_ZERO"] == n
    cols[f"{base}2:f_se"] = (np.full(n, 5.0), np.ones(n, bool))
    values, present, extra = evaluate(rel, cols, np.ones(n), with_uncertainty=True)
    assert present.all() and np.allclose(extra["denominator_z"], 16.0)   # min(50/1, 80/5)


# ----------------------------------------------------------------------------- SE check

def test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors():
    from phonolab.uncertainty import _verdict, _verdict_each

    rng = np.random.default_rng(4)
    for sd, se in ((1.0, 1.0), (3.0, 1.0), (0.1, 1.0)):
        v = rng.normal(0, 1, 12)
        v = (v - v.mean()) / v.std(ddof=1) * sd
        assert _verdict_each(v, np.full(12, se)) == _verdict(12, sd, se)
    # one poorer realisation compared with its own (larger) SE is consistent; with the pooled RMS it is not
    values = np.array([8.1, 2.9, -6.3, -1418.0, -5.7, -14.4, -6.7, 8.1])
    errors = np.array([11.7, 11.0, 11.3, 745.0, 11.1, 17.4, 10.8, 11.4])
    assert _verdict_each(values, errors) == "CONSISTENT"
    assert _verdict(8, float(np.std(values, ddof=1)), float(np.sqrt(np.mean(errors ** 2)))) == "UNDERESTIMATED"
    assert _verdict_each(np.array([1.0, 2.0]), np.zeros(2)) == "UNDERESTIMATED"
    assert _verdict_each(np.array([1.0, np.nan]), np.ones(2)) is None


# ----------------------------------------------------------------------------- group correspondence

def _row(f, level, first=0.0, last=0.3, f_se=1.0, l_se=0.3):
    from phonolab.events import COMPONENT_FIELDS

    row = np.full(len(COMPONENT_FIELDS), np.nan)
    idx = {name: k for k, name in enumerate(COMPONENT_FIELDS)}
    row[idx["frequency_hz"]], row[idx["frequency_se_hz"]] = f, f_se
    row[idx["level_db"]], row[idx["level_se_db"]] = level, l_se
    row[idx["first_s"]], row[idx["last_s"]] = first, last
    return row


def test_group_correspondence_is_validated_physically():
    from phonolab.events import _group_state

    kw = dict(window_b="blackman-harris", bin_b=125.0, half_a=0.032, half_b=0.004)       # B = 8 ms, A = 64 ms
    # two simultaneous components 30 Hz apart, B's level = their power sum: a merge B cannot resolve
    a = np.array([_row(1000, -20), _row(1030, -20)])
    power_sum = 10 * np.log10(2 * 10 ** -2)
    assert _group_state("many_one", _row(1015, power_sum), a, **kw) == "VALID"
    # more energy than both parts together
    assert _group_state("many_one", _row(1015, power_sum + 6), a, **kw) == "ENERGY_EXCESS"
    # far less than even the attenuated sum
    assert _group_state("many_one", _row(1015, power_sum - 12), a, **kw) == "ENERGY_DEFICIT"
    # successive components (not simultaneous): not a merge
    succ = np.array([_row(1000, -20, 0.0, 0.1), _row(1030, -20, 0.2, 0.3)])
    assert _group_state("many_one", _row(1015, -20), succ, **kw) == "SUCCESSIVE"
    # 600 Hz apart: B (8 ms, -6 dB width ~ 333 Hz) would have separated them
    wide = np.array([_row(1000, -20), _row(1600, -20)])
    assert _group_state("many_one", _row(1300, power_sum), wide, **kw) == "RESOLVABLE"
    # one A component in pieces at B: successive pieces are valid, simultaneous ones are not
    pieces = np.array([_row(1000, -20, 0.0, 0.1), _row(1002, -20, 0.104, 0.2)])
    assert _group_state("one_many", _row(1001, -20), pieces, **kw) == "VALID"
    both = np.array([_row(1000, -20, 0.0, 0.2), _row(1040, -20, 0.05, 0.25)])
    assert _group_state("one_many", _row(1020, -20), both, **kw) == "SIMULTANEOUS_PIECES"


def test_only_valid_groups_give_group_relations():
    from phonolab.events import _match

    ca = np.array([_row(1000, -20, 0.0, 0.1), _row(1030, -20, 0.2, 0.3)])     # successive, A = 64 ms
    cb = np.array([_row(1015, -20)])
    matches, groups, counts = _match(ca, cb, 62.5, 500.0, 0.032, 0.004, window_b="blackman-harris", bin_b=125.0)
    assert groups["many_one"] == {0: [0, 1]} and groups["state"][("many_one", 0)] == "SUCCESSIVE"
    assert counts["group_successive"] == 1 and "group_valid" not in counts


# ----------------------------------------------------------------------------- aggregated provenance

def _table(tmp_path, *, provenance=True, revision=None):
    from phonolab.context import CONTEXT_REVISION, ContextTable, measurement_key
    from phonolab.measurement import MEASUREMENT_REVISION
    from phonolab.surfaces import SURFACES_REVISION

    config = MeasureConfig()
    identity = {"pcm_sha256": "a" * 64, "sample_rate": 16000, "length": 48000, "channels": 1, "channel_used": 0}
    meta = [{"segment_id": f"s{k}", "source": "rec", "source_pcm_sha256": "a" * 64, "segment_pcm_sha256": f"h{k}",
             "start": 1000 * k, "stop": 1000 * k + 800, "sample_rate": 16000, "split": "train",
             "measurement_keys": {"isolated": measurement_key(config, identity, "isolated", 1000 * k, 1000 * k + 800)}}
            for k in range(3)]
    prov = {"measurement": revision or MEASUREMENT_REVISION, "surfaces": SURFACES_REVISION,
            "context": CONTEXT_REVISION, "config": config.to_dict(), "modes": ["isolated"],
            "sources": {"rec": identity}} if provenance else {}
    table = ContextTable(["isolated:res16:centroid_hz"], np.ones((3, 1)), np.ones((3, 1), dtype=np.int8), meta,
                         provenance=prov)
    path = tmp_path / "ctx.npz"
    table.save(path)
    return ContextTable.load(path), meta


def test_aggregated_table_is_reused_only_with_verified_provenance(tmp_path):
    from phonolab.context import verify_provenance

    table, meta = _table(tmp_path)
    segments = {m["segment_id"]: dict(m) for m in meta}
    assert verify_provenance(table, segments)["status"] == "VERIFIED"
    # same segment_id, other audio interval: not the same measurement
    segments["s1"]["start"] = 999
    result = verify_provenance(table, segments)
    assert result["status"] == "SEGMENT_MISMATCH" and result["segment_mismatch"] == 1
    # a stored key that the stored configuration / PCM / interval does not reproduce
    table.meta[2]["measurement_keys"]["isolated"] = "0" * 64
    assert verify_provenance(table)["status"] == "KEY_MISMATCH"
    # written by an older stage C revision, or before provenance existed
    old, _ = _table(tmp_path, revision="C4")
    assert verify_provenance(old)["status"] == "REVISION_CHANGED"
    bare, _ = _table(tmp_path, provenance=False)
    assert verify_provenance(bare)["status"] == "PROVENANCE_MISSING"


# ----------------------------------------------------------------------------- correlated inputs

def test_inputs_on_shared_samples_carry_their_correlation():
    from phonolab.grammar import evaluate, generate, input_correlation

    n = 4
    base = "isolated:res16:crank"
    cols = {f"{base}1:f": (np.array([1000.0, 1000, 1000, 1000]), np.ones(n, bool)),
            f"{base}2:f": (np.array([1010.0, 1100, 1500, 3000]), np.ones(n, bool)),
            f"{base}1:f_se": (np.ones(n), np.ones(n, bool)), f"{base}2:f_se": (np.ones(n), np.ones(n, bool))}
    rho = input_correlation(f"{base}1:f", f"{base}2:f", cols, n)
    # coincident lines correlate fully; beyond the main lobe (62.5 Hz half width at 16 ms) almost nothing
    assert rho[0] > 0.9 and rho[2] < 1e-3 and rho[3] < 1e-3 and rho[0] > rho[1] > rho[2]
    # the same component at another resolution: the overlap of the two windows
    cols["isolated:res64:crank1:f"] = (np.full(n, 1000.0), np.ones(n, bool))
    cross = input_correlation(f"{base}1:f", "isolated:res64:crank1:f", cols, n)
    assert np.all((cross > 0.1) & (cross < 0.9))
    # an unmeasured frequency gives the worst case
    assert input_correlation(f"{base}1:f", f"{base}3:f", cols, n).tolist() == [1.0] * n
    rel = next(r for r in generate([f"{base}1:f", f"{base}2:f"]) if r["op"] == "diff")
    _, _, extra = evaluate(rel, cols, np.ones(n), with_uncertainty=True)
    assert extra["se"][0] > np.sqrt(2) * 1.3 and abs(extra["se"][3] - np.sqrt(2)) < 1e-3


def test_grammar_inventory_lists_what_no_relation_uses():
    from phonolab.grammar import inventory

    base = "isolated:res16:crank"
    names = [f"{base}1:f", f"{base}2:f", f"{base}1:f_se", f"{base}2:f_se", f"{base}1:phv", f"{base}1:fmax1_t",
             "isolated:res64:crank1:f"]
    inv = inventory(names)
    assert inv["by_operator"]["logratio"] >= 1 and inv["by_family"]["frequency"]["propagated"] >= 1
    # the 16 vs 64 ms frequency of the same rank is a relation; the phase variability and the located
    # maximum time enter none (listed by family, the index collapsed)
    assert inv["properties_in_no_relation"].get("component:phv") == 1
    assert inv["properties_in_no_relation"].get("component:fmax<k>_t") == 1
    assert "component:f_se" not in inv["properties_in_no_relation"]


def test_statistical_and_acoustic_reliability_are_reported_apart():
    from phonolab.cancellation import reliability_split

    confirmed = {"status": "NATIVELY_STABLE_HELD_OUT", "confirmation_p": 1e-4, "confirmation_bh": True,
                 "held_out": {"within_unit_label_ci95": [0.3, 0.5]}}
    both = reliability_split({**confirmed, "held_out_stability": {"status": "MEASURABLE", "reliability": 0.9}})
    assert both["evidence"] == "STATISTICAL_AND_ACOUSTIC"
    assert both["statistical_reliability"]["status"] == "CONFIRMED"
    assert both["acoustic_reliability"]["status"] == "RELIABLE"
    undetermined = reliability_split({**confirmed, "held_out_stability": {"status": "UNCERTAINTY_UNDETERMINED"}})
    assert undetermined["evidence"] == "STATISTICAL_ONLY_ACOUSTIC_UNDETERMINED"
    noisy = reliability_split({**confirmed, "held_out_stability": {"status": "UNMEASURABLE", "reliability": -0.2}})
    assert noisy["evidence"] == "STATISTICAL_ONLY_ACOUSTICALLY_UNRELIABLE"
    assert reliability_split({"status": "NOT_CONFIRMED"})["evidence"] == "NOT_CONFIRMED"


def test_rare_label_gets_an_exploratory_within_unit_path():
    from phonolab.contrasts import rare_label_evidence

    rng = np.random.default_rng(5)
    units = np.repeat(np.arange(4), 20)
    g = np.tile(np.r_[np.zeros(5, int), np.ones(15, int)], 4)     # label 0 present in every one of 4 units
    z = rng.normal(0, 1, len(g)) + 1.5 * (g == 0)
    boot = list(rng.normal(0.85, 0.05, 200))
    out = rare_label_evidence(z, g, units, 0, 0.85, boot)
    assert out["status"] == "EXPLORATORY_RARE" and out["units_compared"] == 4
    assert out["within_unit_higher_share"] == 1.0
    assert abs(out["sign_test_p"] - 0.125) < 1e-12                  # 4 of 4: exact, never "significant"
    assert out["units_needed_for_auc_interval_to_exclude_half"] >= 1
    assert rare_label_evidence(z, g, units, 0, 0.5, boot)["units_needed_for_auc_interval_to_exclude_half"] is None


def test_periodicity_state_is_compared_across_resolutions():
    from phonolab.harmonics import periodicity_coevolution

    states = {"res16": {0: [(0.0, 0.1, False), (0.1, 0.3, True)], 1: [(0.0, 0.3, True)]},
              "res64": {0: [(0.0, 0.3, True)], 1: [(0.0, 0.3, True)], 2: [(0.0, 0.3, False)]}}
    out = periodicity_coevolution(states)["res16~res64"]
    assert out["compared_parts"] == 3 and abs(out["agreement"] - 2 / 3) < 1e-12
    assert abs(out["harmonic_only_at_res64"] - 1 / 3) < 1e-12 and out["harmonic_only_at_res16"] == 0


# ----------------------------------------------------------------------------- checkpoint and ledger

def test_phase_fingerprint_covers_transitively_imported_modules(tmp_path, monkeypatch):
    import shutil

    from phonolab import stage_d

    closure = stage_d.module_closure(stage_d.PHASE_MODULES["cancellation"])
    # grammar imports trajectory; events imports measurement / tracking: none of them is listed directly
    for module in ("trajectory", "measurement", "tracking", "phase_audit"):
        assert module in closure, module
    copy = tmp_path / "phonolab"
    shutil.copytree(Path(stage_d.__file__).parent, copy, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(stage_d, "__file__", str(copy / "stage_d.py"))
    before = {phase: stage_d.code_fingerprint(m) for phase, m in stage_d.PHASE_MODULES.items()}
    with open(copy / "trajectory.py", "a", encoding="utf-8") as handle:
        handle.write("\n# changed\n")
    after = {phase: stage_d.code_fingerprint(m) for phase, m in stage_d.PHASE_MODULES.items()}
    assert after["cancellation"] != before["cancellation"]          # transitive dependency changed
    assert after["coverage_rates"] != before["coverage_rates"]      # coverage -> events -> trajectory
    unchanged = [p for p in before if after[p] == before[p]]
    assert all("trajectory" not in stage_d.module_closure(stage_d.PHASE_MODULES[p]) for p in unchanged)


def test_context_digest_covers_the_provenance():
    from phonolab.stage_d import context_digest

    class Table:
        names = ["a"]
        values = np.zeros((2, 1))
        states = np.ones((2, 1), dtype=np.int8)
        meta = [{"segment_id": "s1"}, {"segment_id": "s2"}]
        provenance = {"measurement_revision": "C5"}

    first = context_digest(Table)
    Table.provenance = {"measurement_revision": "C4"}
    assert context_digest(Table) != first


def test_ledger_cursor_persists_and_continues_without_abandoning_families(tmp_path):
    from test_stage_d4 import _ledger_columns

    from phonolab.cancellation import split_units
    from phonolab.stage_d import RelationLedger, cancellation

    columns, design = _ledger_columns()
    discovery, held = split_units(design.unit)
    kw = dict(unit_mode="source_recording", top=4, bootstrap=20, test_bootstrap=49, min_units=12, workers=1,
              discovery=discovery, held_out=held, exploration=0.1, schedule_block=40)
    ledger = RelationLedger(tmp_path / "rel.sqlite", "code")
    first = cancellation(columns, design, list(columns), budget=40, ledger=ledger, **kw)
    assert ledger.state("cursor") == first["ledger"]["resume"]["cursor"] >= 40
    assert ledger.state("pending_target") == 0
    # a smaller budget never drops what was reached
    smaller = cancellation(columns, design, list(columns), budget=10, ledger=ledger, **kw)
    assert {s["name"] for s in first["discovery"]} <= {s["name"] for s in smaller["discovery"]}
    assert smaller["summary"]["resumed_from_ledger"] == len(smaller["discovery"])
    # continue the schedule: the next 40 relations, nothing evaluated twice
    count = ledger.count()
    more = cancellation(columns, design, list(columns), budget=10, advance=40, ledger=ledger, **kw)
    resume = more["ledger"]["resume"]
    assert resume["target"] == first["ledger"]["resume"]["cursor"] + 40 and resume["schedule_unchanged"] is True
    assert ledger.count() >= count + 40 and ledger.state("searches") == 3
    # every family not yet complete has a finite position and a number of continuations
    for family, position in resume["next_position_by_family"].items():
        assert position >= resume["cursor"] - 1 and resume["continuations_to_reach_family"][family] >= 1
    generated = more["ledger"]["generated_by_family"]
    assert set(resume["next_position_by_family"]) | set(resume["families_completely_evaluated"]) == set(generated)
    # an interrupted search's target is honoured by the next one
    ledger.set_state(pending_target=resume["cursor"] + 30)
    assert ledger.target(10) == resume["cursor"] + 30
    ledger.close()


def test_intervals_exist_only_where_a_step_decides_them():
    t = np.arange(0, 0.40, 0.04)
    v = np.array([0.0, 10, 20, 30, 31, 30, 20, 10, 0, -10])          # rise, crest (one small step), fall
    sd = np.full(len(t), 1.0)
    runs = tj.shape_event_list(t, v, sd, np.arange(len(t)))["run"]
    # the crest's small step is a turning point, not a stable interval; its boundary is located over it
    assert [r["dir"] for r in runs] == [1.0, -1.0]
    assert runs[1]["t"] > 0.12 and runs[1]["t_se"] >= 0.02
    # an edge step never creates an interval alone
    v2 = np.array([0.0, 10, 10.2, 10.1, 10.3, 10.2, 10.1, 10.2, 10.0, 10.1])
    runs2 = tj.shape_event_list(t, v2, sd, np.arange(len(t)))["run"]
    assert [r["dir"] for r in runs2] == [0.0]
    # three or more small steps with no total change: a stable interval
    v3 = np.array([0.0, 10, 20, 30, 30.2, 30.1, 30.3, 40, 50, 60])
    runs3 = tj.shape_event_list(t, v3, sd, np.arange(len(t)))["run"]
    assert [r["dir"] for r in runs3] == [1.0, 0.0, 1.0]
