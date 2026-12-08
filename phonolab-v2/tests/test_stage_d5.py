"""Stage D5: structural limits removed (lrank pairs, non-consecutive triplets, unlimited chains), searchable
trajectory events, derivatives only inside continuously measurable pieces, chain states, missing standard
errors never treated as zero, the heteroscedastic SE check."""
from __future__ import annotations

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
