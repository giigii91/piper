"""L12 (AC-04, DSR-28, DSR-31): reliability thresholds, repeated modes, budgets and progress.

* AC-04: every numeric field of :class:`MeasureConfig` is checked for finiteness and domain before the stricter-only
  rule (a comparison with NaN is false, so NaN used to pass that rule and switch a reliability flag off). An invalid
  configuration is refused at construction -- through the API, ``from_dict``, the JSON ``--config`` of the CLI --
  before any measurement and before anything is written. The valid limits stay admissible, and with the normal
  configuration the filter keeps the reliable points of a stable tone and removes the points whose two frequency
  estimates disagree.
* DSR-28: a repeated mode is refused explicitly (not deduplicated) before any collection: API ``collect_events`` /
  ``measure_context`` and the CLI ``stage-d`` / ``context``. An event set whose clusters hold more than one entry per
  row (written by the old code with a repeated mode) is refused on load and by ``analyze``. With valid requests each
  row's clusters are exactly those of its own segment and lie at the frequency of its own label.
* DSR-31: budgets are integers >= 0, exploration / family floor fractions in [0, 1], a schedule block >= 1. -1 is
  refused before any evaluation and write; 0 gives zero evaluations in that family and a later positive request
  advances; 1 consumes one. ``cancellation(budget=0)`` without a schedule block terminates (it repeated the same
  state forever before L12: traced here with a bounded number of steps).

Synthetic data only (the corpus of ``test_remediere_l04``).
"""

from __future__ import annotations

import inspect
import json
import math
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pytest

import phonolab.stage_d as sd
from phonolab.cli import main, parser as build_parser
from phonolab.context import ContextError, check_modes, load_context, measure_context
from phonolab.events import EventCache
from phonolab.measurement import (FIELD_DOMAINS, IF_INCONSISTENT, NONSTATIONARY, RELIABILITY_THRESHOLDS, MeasureConfig,
                                  analyze as measure)
from phonolab.textmap import parse_mapping
from test_remediere_l04 import FREQ, population_root

RES = {"resolutions_s": [0.016]}


# ----------------------------------------------------------------------------------------------- shared fixtures
@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    """46 TRAIN rows of 6 speakers, labels a/e/s/m/o at distinct frequencies (``FREQ`` x (1 + 0.01 speaker))."""
    root, _ = population_root(tmp_path_factory.mktemp("l12c"), excluded=0)
    return root


@pytest.fixture(scope="module")
def events_isolated(corpus, tmp_path_factory):
    cache = tmp_path_factory.mktemp("l12e") / "events.sqlite"
    events = sd.collect_events(load_context(corpus, splits=("train",)), cache, config=MeasureConfig(resolutions_s=(0.016,)),
                               modes=("isolated",))
    return events, cache


def _files(path):
    path = Path(path)
    return sorted(str(p.relative_to(path)) for p in path.rglob("*") if p.is_file()) if path.exists() else []


# ============================================================================================================ AC-04
RATE = 16000
_T = np.arange(int(0.5 * RATE)) / RATE
#: 1000 Hz: one stable component (reliable points). 3000 + 3020 Hz (amplitudes 0.3 / 0.15): two components in one
#: lobe, whose two frequency estimates disagree. From 0.25 s a 5000 Hz onset.
SIGNAL = (0.3 * np.sin(2 * np.pi * 1000 * _T) + 0.3 * np.sin(2 * np.pi * 3000 * _T)
          + 0.15 * np.sin(2 * np.pi * 3020 * _T + 1) + (_T >= 0.25) * 0.3 * np.sin(2 * np.pi * 5000 * _T))
BASE = dict(resolutions_s=(0.032,), hop_s=0.004)


def test_ac04_nan_reliability_threshold_refused_before_measurement(monkeypatch):
    calls = []
    import phonolab.measurement as measurement
    original = measurement.analyze
    monkeypatch.setattr(measurement, "analyze", lambda *a, **k: calls.append(1) or original(*a, **k))
    for name in RELIABILITY_THRESHOLDS:
        with pytest.raises(ValueError, match=f"{name}=nan must be finite"):
            MeasureConfig(**{**BASE, name: math.nan})
        with pytest.raises(ValueError, match=f"{name}=nan must be finite"):
            MeasureConfig.from_dict({**BASE, name: math.nan})
    # the JSON of --config (json.loads accepts NaN / Infinity)
    values = parse_mapping('{"if_tolerance_bins": NaN, "snr_db": Infinity, "nonstationary_fraction": -Infinity}')
    with pytest.raises(ValueError) as error:
        MeasureConfig.from_dict(values)
    for name in ("if_tolerance_bins", "snr_db", "nonstationary_fraction"):
        assert f"{name}=" in str(error.value)
    assert calls == []                                  # nothing was measured


def test_ac04_infinities_and_domains_refused():
    for name, (low, low_open, high, high_open, integer) in FIELD_DOMAINS.items():
        for value in (math.nan, math.inf, -math.inf):
            with pytest.raises(ValueError, match=f"{name}="):
                MeasureConfig(**{**BASE, name: value})
        with pytest.raises(ValueError, match=f"{name}="):
            MeasureConfig(**{**BASE, name: True})        # a bool is not a number of the domain
        with pytest.raises(ValueError, match=f"{name}="):
            MeasureConfig(**{**BASE, name: "1"})
        if low is not None:                              # just outside the lower bound
            outside = low if low_open else (low - 1 if integer else low - 1e-9)
            with pytest.raises(ValueError, match=f"{name}="):
                MeasureConfig(**{**BASE, name: outside})
        if high is not None:
            outside = high if high_open else high + 1e-9
            with pytest.raises(ValueError, match=f"{name}="):
                MeasureConfig(**{**BASE, name: outside})
        if integer:
            with pytest.raises(ValueError, match=f"{name}=.*integer"):
                MeasureConfig(**{**BASE, name: 4.0})
    for resolutions in ((math.nan,), (math.inf,), (0.032, -0.016), (0.0,), (), "0.032"):
        with pytest.raises(ValueError, match="resolutions_s"):
            MeasureConfig(resolutions_s=resolutions)


def test_ac04_valid_limits_accepted():
    # the lower limit of a threshold that may only grow (min_chirp_spread, snr_db) is its audited default
    limits = dict(if_tolerance_bins=0.0, nonstationary_fraction=0.0, min_chirp_spread=0.02, max_gap_frames=0,
                  max_occlusion_s=0.0, merge_lobes=0.0, fit_half_width=1, fit_windows=0.0, min_region_lobes=0.0)
    for name, value in limits.items():
        assert getattr(MeasureConfig(**{**BASE, name: value}), name) == value
    for value in (0.0, 1.0):
        assert MeasureConfig(region_floor_quantile=value).region_floor_quantile == value
    assert MeasureConfig(snr_db=15.0).snr_db == 15.0                       # the audited default is admissible
    with pytest.raises(ValueError, match="relaxes"):                       # the stricter-only rule is unchanged
        MeasureConfig(snr_db=14.9)
    numpy_values = MeasureConfig(snr_db=np.float64(20.0), max_gap_frames=np.int64(3), hop_s=np.float32(0.004))
    assert numpy_values.max_gap_frames == 3
    assert MeasureConfig(**BASE).key() == MeasureConfig.from_dict(MeasureConfig(**BASE).to_dict()).key()


def test_ac04_normal_configuration_keeps_reliable_points_removes_unreliable():
    config = MeasureConfig(**BASE)
    res = measure(SIGNAL, RATE, config).resolutions[0]
    p = res.peaks()
    kept = p.flags == 0
    stable = np.abs(p.frequency - 1000) < 40
    incompatible = np.abs(p.frequency - p.frequency_lag) > config.if_tolerance_bins * res.bin_hz
    assert stable.sum() > 0 and incompatible.sum() > 0
    # the reliable tone is kept by the filter (most of its points), every incompatible point is marked and removed
    assert (stable & kept).sum() >= 0.8 * stable.sum()
    assert np.all((p.flags[incompatible] & IF_INCONSISTENT) > 0)
    assert not np.any(kept & incompatible)
    assert np.all(np.abs(p.frequency[kept] - p.frequency_lag[kept]) <= config.if_tolerance_bins * res.bin_hz)
    assert ((p.flags & NONSTATIONARY) > 0).sum() > 0
    # the strictest admissible tolerance (0 bins) marks every point whose estimates differ at all
    strict = measure(SIGNAL, RATE, MeasureConfig(**{**BASE, "if_tolerance_bins": 0.0})).resolutions[0].peaks()
    assert np.all((strict.flags[incompatible] & IF_INCONSISTENT) > 0)
    assert (strict.flags == 0).sum() <= kept.sum()


def test_ac04_cli_refuses_invalid_config_before_writing(tmp_path, capsys):
    from phonolab.dataset import make_synthetic_dataset

    root = make_synthetic_dataset(tmp_path / "data", speakers=3, repeats=1)
    for text in ('{"if_tolerance_bins": NaN, "resolutions_s": [0.016]}', '{"snr_db": Infinity, "resolutions_s": [0.016]}',
                 '{"hop_s": NaN, "resolutions_s": [0.016]}', '{"max_gap_frames": -1, "resolutions_s": [0.016]}'):
        results = tmp_path / f"m{abs(hash(text))}"
        with pytest.raises(SystemExit) as stop:
            main(["measure", "--dataset", str(root), "--results", str(results), "--limit", "1", "--config", text])
        assert stop.value.code == 2
        assert "must be" in capsys.readouterr().err
        assert not (results / "measurements.sqlite").exists()
    # a valid configuration with the limits measures and records the configuration it used (RESUME key)
    results = tmp_path / "ok"
    assert main(["measure", "--dataset", str(root), "--results", str(results), "--limit", "1",
                 "--config", '{"if_tolerance_bins": 0, "resolutions_s": [0.016]}']) == 0
    with sqlite3.connect(results / "measurements.sqlite") as connection:
        stored = json.loads(dict(connection.execute("SELECT key, value FROM meta").fetchall())["config"])
    assert stored["if_tolerance_bins"] == 0 and all(math.isfinite(v) for v in stored.values() if isinstance(v, float))


# ============================================================================================================ DSR-28
def test_dsr28_check_modes_refuses_explicitly():
    assert check_modes(("isolated", "internal")) == ("isolated", "internal")      # requested order kept
    for modes, text in ((("isolated", "isolated"), "more than once"), (("internal", "context", "internal"), "more than once"),
                        ((), "at least one"), (("isolated", "other"), "Unknown mode"), ("isolated", "not the string")):
        with pytest.raises(ContextError, match=text):
            check_modes(modes)
    with pytest.raises(sd.StageDError, match="more than once"):
        check_modes(["isolated", "isolated"], error=sd.StageDError)


def test_dsr28_api_repeated_mode_refused_before_collection(corpus, tmp_path):
    with pytest.raises(sd.StageDError, match="more than once"):
        sd.collect_events(load_context(corpus, splits=("train",)), tmp_path / "e.sqlite", config=MeasureConfig(**RES),
                          modes=("isolated", "isolated"))
    with pytest.raises(ContextError, match="more than once"):
        measure_context(load_context(corpus, splits=("train",)), tmp_path / "c.sqlite", config=MeasureConfig(**RES),
                        splits=("train",), modes=("internal", "internal"))
    assert _files(tmp_path) == []                       # no event cache, group ledger or measurement cache


def test_dsr28_cli_repeated_mode_refused_before_collection(corpus, tmp_path, capsys):
    work = tmp_path / "w"
    work.mkdir()
    argv = ["stage-d", "--dataset", str(corpus), "--events", str(work / "events.npz"), "--event-cache",
            str(work / "cache.sqlite"), "--checkpoint", str(work / "ckpt"), "--output", str(tmp_path / "out"),
            "--config", json.dumps(RES), "--min-units", "2", "--bootstrap", "4", "--test-bootstrap", "4",
            "--no-cancellation", "--no-synthetic-audits", "--mode", "isolated", "--mode", "isolated"]
    with pytest.raises(SystemExit) as stop:
        main(argv)
    assert stop.value.code == 2 and "more than once" in capsys.readouterr().err
    with pytest.raises(SystemExit) as stop:
        main(["context", "--dataset", str(corpus), "--cache", str(work / "ctx.sqlite"), "--output",
              str(work / "ctx.npz"), "--config", json.dumps(RES), "--mode", "context", "--mode", "context"])
    assert stop.value.code == 2 and "more than once" in capsys.readouterr().err
    assert _files(work) == [] and not (tmp_path / "out").exists()


def _ownership(eventset, cache):
    """(rows whose clusters differ from their own segment's stored events, rows with a clean cluster at the frequency
    of their own label, cluster entries per key) -- per (mode, resolution)."""
    store = EventCache(cache)
    report = {}
    try:
        for (mode, res), per_row in sorted(eventset.clusters.items()):
            wrong = at_label = 0
            for r, meta in enumerate(eventset.meta):
                own = next(e for e in store.get(meta["event_keys"][mode])["resolutions"] if str(e["label"]) == str(res))
                expected = np.asarray(own["clusters"]).reshape(-1, 4)
                got = np.asarray(per_row[r]["clusters"]).reshape(-1, 4)
                wrong += not (got.shape == expected.shape and np.array_equal(got, expected, equal_nan=True))
                speaker = int(meta["source"].replace("rec", "").replace(".wav", ""))
                hz = FREQ[meta["label"]] * (1 + 0.01 * speaker)
                at_label += bool(len(got) and np.any((np.abs(got[:, 0] - hz) < 0.05 * hz) & (got[:, 1] > 0)))
            report[(mode, res)] = (wrong, at_label, len(per_row))
    finally:
        store.close()
    return report


def test_dsr28_each_cluster_stays_with_its_segment_and_label(corpus, tmp_path):
    """Two distinct modes in one request: every (mode, resolution) holds one entry per row, equal to that row's own
    stored events, with a clean cluster at the row's label frequency (two segments with distinct labels differ)."""
    cache = tmp_path / "events.sqlite"
    events = sd.collect_events(load_context(corpus, splits=("train",)), cache, config=MeasureConfig(**RES),
                               modes=("internal", "isolated"))
    rows = len(events.meta)
    labels = {m["label"] for m in events.meta}
    assert rows == 46 and len(labels) >= 2 and events.stats["modes"] == ["internal", "isolated"]
    report = _ownership(events, cache)
    assert {key[0] for key in report} == {"internal", "isolated"}
    for key, (wrong, at_label, entries) in report.items():
        assert (wrong, at_label, entries) == (0, rows, rows), key
    # the same after the event table round trip (the file the CLI reuses)
    events.save(tmp_path / "events.npz")
    assert _ownership(sd.EventSet.load(tmp_path / "events.npz"), cache) == report


def test_dsr28_cli_single_mode_final_event_table(corpus, tmp_path):
    work = tmp_path / "w"
    work.mkdir()
    assert main(["stage-d", "--dataset", str(corpus), "--events", str(work / "events.npz"), "--event-cache",
                 str(work / "cache.sqlite"), "--checkpoint", str(work / "ckpt"), "--output", str(tmp_path / "out"),
                 "--config", json.dumps(RES), "--min-units", "2", "--bootstrap", "4", "--test-bootstrap", "4",
                 "--no-cancellation", "--no-profiles", "--no-synthetic-audits", "--mode", "isolated"]) == 0
    events = sd.EventSet.load(work / "events.npz")
    report = _ownership(events, work / "cache.sqlite")
    assert report and all(value == (0, 46, 46) for value in report.values())


def test_dsr28_doubled_event_table_refused(events_isolated, tmp_path):
    """The table the old code wrote for ``--mode isolated --mode isolated``: two cluster entries per row."""
    events, _ = events_isolated
    doubled = {key: list(rows) + list(rows) for key, rows in events.clusters.items()}
    bad = sd.EventSet(events.names, events.rows, events.cols, events.values, events.states, events.meta, doubled,
                      {**events.stats, "modes": ["isolated", "isolated"]}, events.subintervals)
    with pytest.raises(sd.StageDError, match="DSR-28"):
        sd.analyze(bad, bootstrap=4, test_bootstrap=4, min_units=2, synthetic_audits=False, cancel=False, profiles=False)
    bad.stats = dict(events.stats)                         # recorded modes valid, clusters still doubled
    bad.save(tmp_path / "doubled.npz")
    with pytest.raises(sd.StageDError, match="92 entries for 46 rows"):
        sd.EventSet.load(tmp_path / "doubled.npz")
    events.save(tmp_path / "good.npz")
    assert len(sd.EventSet.load(tmp_path / "good.npz").meta) == 46


# ============================================================================================================ DSR-31
ZERO = dict(bootstrap=4, test_bootstrap=4, min_units=2, synthetic_audits=False, cancel=True, profiles=False,
            bootstrap_budget=0, relation_budget=0, chain_budget=0, lazy_budget=0, rare_budget=0, rare_chain_budget=0,
            rare_property_budget=0)
BUDGETS = ("bootstrap_budget", "relation_budget", "relation_advance", "chain_budget", "lazy_budget",
           "held_out_features", "rare_budget", "rare_chain_budget", "rare_property_budget")


class NoProgress(Exception):
    pass


def _bounded_schedule(call, steps=200):
    """Run ``call`` while tracing the ``while remaining:`` loop of :func:`relation_schedule`: (target-independent)
    state = (remaining relations, ordered relations, block, frontier content). Raises :class:`NoProgress` with the
    states after ``steps`` iterations (bounded: the old code never left the loop for a block of 0)."""
    code = sd.relation_schedule.__code__
    lines = inspect.getsource(sd.relation_schedule).splitlines()
    loop = code.co_firstlineno + next(i for i, line in enumerate(lines) if line.strip() == "while remaining:")
    states = []

    def tracer(frame, event, arg):
        if frame.f_code is not code:
            return None

        def local(frame, event, arg):
            if event == "line" and frame.f_lineno == loop:
                loc = frame.f_locals
                states.append((len(loc["remaining"]), len(loc["order"]), loc["block"],
                               hash(tuple(r["name"] for r in loc["remaining"]))))
                if len(states) >= steps:
                    raise NoProgress(states)
            return local
        return local

    sys.settrace(tracer)
    try:
        return call(), states
    finally:
        sys.settrace(None)


def test_dsr31_count_and_fraction_checks():
    for value in (0, 1, np.int64(3)):
        assert sd.check_count("b", value) == int(value)
    for value in (-1, True, 1.5, math.nan, "2", None):
        with pytest.raises(sd.StageDError, match="b="):
            sd.check_count("b", value)
    with pytest.raises(sd.StageDError, match=">= 1"):
        sd.check_count("block", 0, minimum=1)
    for value in (0, 0.0, 0.5, 1):
        assert sd.check_fraction("f", value) == float(value)
    for value in (math.nan, math.inf, -0.1, 1.5, True, "0.1"):
        with pytest.raises(sd.StageDError, match="f="):
            sd.check_fraction("f", value)


def test_dsr31_negative_budget_refused_before_evaluations_and_writes(events_isolated, tmp_path, monkeypatch):
    events, _ = events_isolated
    calls = []
    for name in ("cancellation", "decompose_events", "Checkpoint", "RelationLedger"):
        if hasattr(sd, name):
            original = getattr(sd, name)
            monkeypatch.setattr(sd, name, lambda *a, _o=original, _n=name, **k: calls.append(_n) or _o(*a, **k))
    for name in BUDGETS:
        checkpoint = tmp_path / name
        with pytest.raises(sd.StageDError, match=f"{name}=-1 must be >= 0"):
            sd.analyze(events, checkpoint=checkpoint, **{**ZERO, name: -1})
        assert not checkpoint.exists()
    for value in (math.nan, 1.5, -0.1, math.inf):
        with pytest.raises(sd.StageDError, match="exploration="):
            sd.analyze(events, checkpoint=tmp_path / "x", **{**ZERO, "relation_budget": 5, "exploration": value})
    assert not (tmp_path / "x").exists() and calls == []


def test_dsr31_negative_refused_in_ledger_cancellation_and_collection(corpus, tmp_path):
    ledger = sd.RelationLedger(tmp_path / "relations.sqlite", "code")
    before = {key: ledger.state(key) for key in ("cursor", "pending", "last")}
    for budget, advance in ((-1, 0), (0, -1), (True, 0), (1.5, 0)):
        with pytest.raises(sd.StageDError):
            ledger.plan(budget, advance)
    assert {key: ledger.state(key) for key in ("cursor", "pending", "last")} == before
    assert ledger.plan(0)["target"] == 0                             # 0: a valid request at the cursor
    # the public cancellation API: refused before the design, the grammar or the ledger is touched
    for change in ({"budget": -1}, {"chain_budget": -1}, {"lazy_budget": -1}, {"advance": -1}, {"chain_advance": -1},
                   {"schedule_block": 0}, {"exploration": math.nan}, {"family_floor": 1.5}):
        with pytest.raises(sd.StageDError):
            sd.cancellation({}, None, [], unit_mode="source_recording", top=1, bootstrap=1, test_bootstrap=1,
                            min_units=1, workers=1, **change)
    cache = tmp_path / "events.sqlite"
    with pytest.raises(sd.StageDError, match="group_budget=-1"):
        sd.collect_events(load_context(corpus, splits=("train",)), cache, config=MeasureConfig(**RES),
                          modes=("isolated",), group_budget=-1)
    assert not cache.exists() and not cache.with_suffix(".groups.sqlite").exists()


def _evaluated(rep):
    return dict(rep["cancellation"]["ledger"]["evaluated_by_family"])


def test_dsr31_zero_budget_ends_with_zero_evaluations_and_continuation_advances(events_isolated, tmp_path):
    events, _ = events_isolated
    checkpoint = tmp_path / "ckpt"
    zero = sd.analyze(events, checkpoint=checkpoint, **ZERO)
    assert zero["ledger"]["bootstrapped"] == 0
    assert sum(_evaluated(zero).values()) == 0
    assert zero["search_operations"] == {"relations": "AT_CURSOR", "chains": "AT_CURSOR", "lazy": "AT_CURSOR"}
    # a continuation with a positive relation budget advances on the same checkpoint (and only the relations)
    more = sd.analyze(events, checkpoint=checkpoint, **{**ZERO, "relation_budget": 5})
    assert sum(_evaluated(more).values()) == 5 and more["search_operations"]["relations"] == "NEW_BUDGET"
    eager = set(_evaluated(more))
    # per family: relations 0 while the chains (event succession) and then the lazy families get a positive budget
    chains = sd.analyze(events, checkpoint=tmp_path / "c", **{**ZERO, "chain_budget": 3})
    assert _evaluated(chains) == {"event succession": 3}
    lazy = sd.analyze(events, checkpoint=tmp_path / "l", **{**ZERO, "lazy_budget": 4})
    assert sum(_evaluated(lazy).values()) == 4 and "event succession" not in _evaluated(lazy)
    assert not eager & set(_evaluated(lazy)) and not eager & set(_evaluated(chains))


def test_dsr31_budget_one(events_isolated):
    events, _ = events_isolated
    rep = sd.analyze(events, **{**ZERO, "bootstrap_budget": 1, "relation_budget": 1})
    assert rep["ledger"]["bootstrapped"] == 1 and rep["ledger"]["estimated"] > 1
    assert sum(_evaluated(rep).values()) == 1


def test_dsr31_public_cancellation_budget_zero_terminates(events_isolated, monkeypatch):
    """The inputs of a real ``analyze`` call, then the public API with ``budget=0`` and no schedule block: the
    schedule terminates (bounded trace: the old code repeated the same state at every step) with zero evaluated."""
    events, _ = events_isolated
    captured = {}
    original = sd.cancellation
    monkeypatch.setattr(sd, "cancellation", lambda *a, **k: captured.update(args=a, kwargs=k) or original(*a, **k))
    sd.analyze(events, **ZERO)
    monkeypatch.setattr(sd, "cancellation", original)
    kwargs = {**captured["kwargs"], "budget": 0, "schedule_block": None, "ledger": None, "advance": 0}
    result, states = _bounded_schedule(lambda: original(*captured["args"], **kwargs))
    assert len(states) < 200 and len(set(states)) == len(states)          # every step changes the state
    assert [s[0] for s in states] == sorted((s[0] for s in states), reverse=True) and states[-1][0] == 0
    assert sum(result["ledger"]["evaluated_by_family"].values()) == 0
    summary = result["summary"]
    assert summary["schedule_block"] == sd.ANALYSIS_DEFAULTS["relation_budget"]
    assert summary["schedule_block_source"].startswith("default_relation_budget")
    resume = result["ledger"]["resume"]
    assert (resume["target"], resume["cursor"], resume["schedule_block"]) == (0, 0, summary["schedule_block"])


def test_dsr31_relation_schedule_block_and_shares():
    relations = [{"name": f"r{i}", "family": "abc"[i % 3], "priority": -i} for i in range(20)]
    for change in ({"block": 0}, {"block": -1}, {"block": 2.0}, {"family_floor": math.nan}, {"exploration": 1.5}):
        kwargs = {"block": 5, "family_floor": 0.3, "exploration": 0.1, "seed": 0, **change}
        with pytest.raises(sd.StageDError):
            _bounded_schedule(lambda: sd.relation_schedule([dict(r) for r in relations], **kwargs), steps=50)
    for block in (1, 3, 20, 100):
        for exploration in (0.0, 1.0):
            (order, _), states = _bounded_schedule(lambda: sd.relation_schedule(
                [dict(r) for r in relations], block=block, family_floor=0.3, exploration=exploration, seed=0))
            assert sorted(r["name"] for r in order) == sorted(r["name"] for r in relations)
            assert len(set(states)) == len(states)


def test_dsr31_cli_parser_budgets_and_fractions():
    parser = build_parser()
    base = ["stage-d", "--events", "e.npz", "--output", "o"]
    flags = ("--bootstrap-budget", "--relation-budget", "--chain-budget", "--lazy-budget", "--continue-search",
             "--held-out-features", "--group-budget", "--rare-budget", "--rare-chain-budget", "--rare-property-budget")
    for flag in flags:
        with pytest.raises(SystemExit):
            parser.parse_args(base + [flag, "-1"])
        for value in ("0", "1"):
            assert getattr(parser.parse_args(base + [flag, value]), flag[2:].replace("-", "_")) == int(value)
    for value in ("nan", "inf", "-0.1", "1.5"):
        with pytest.raises(SystemExit):
            parser.parse_args(base + ["--exploration", value])
    for value in ("0", "1", "0.25"):
        assert parser.parse_args(base + ["--exploration", value]).exploration == float(value)


def test_dsr31_cli_zero_then_positive_continuation(events_isolated, tmp_path, capsys):
    """CLI: relation budget 0 then 3 on the same checkpoint (zero evaluated, then the target advances to 3)."""
    events, _ = events_isolated
    events.save(tmp_path / "events.npz")
    common = ["stage-d", "--events", str(tmp_path / "events.npz"), "--checkpoint", str(tmp_path / "ckpt"),
              "--min-units", "2", "--bootstrap", "4", "--test-bootstrap", "4", "--no-profiles",
              "--no-synthetic-audits", "--config", json.dumps(RES), "--mode", "isolated", "--bootstrap-budget", "0",
              "--chain-budget", "0", "--lazy-budget", "0", "--rare-budget", "0", "--rare-chain-budget", "0", "--rare-property-budget", "0"]
    seen = []
    for budget in ("0", "3"):
        out = tmp_path / f"out{budget}"
        assert main(common + ["--output", str(out), "--relation-budget", budget]) == 0
        capsys.readouterr()
        summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
        targets = summary["cancellation_history"]["search_identity"]["identity"]["targets"]
        seen.append((summary["search_operations"]["relations"], targets["relations"],
                     sum(summary["cancellation_ledger"]["evaluated_by_family"].values())))
    assert seen == [("AT_CURSOR", 0, 0), ("NEW_BUDGET", 3, 3)]
