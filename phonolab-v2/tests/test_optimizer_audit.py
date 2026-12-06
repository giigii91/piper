"""Regression tests of the 2.6.2 optimizer audit (adaptive budget, LR decay, zero decisions, reports)."""

import csv
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from phonolab.ast import Node, Spec, leaf
from phonolab.end_to_end import JointConfig, fit_joint
from phonolab.optimize import fit_model, resolve_decision

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
from optimizer_benchmark import make, run  # noqa: E402

from test_end_to_end import _prepared, fit, formula, specimens  # noqa: E402,F401


@pytest.fixture(scope="module", autouse=True)
def one_torch_thread():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(previous)


def _state(member, lr):
    return {"best": member.snapshot(), "restarts": 0, "lr_scale": 1.0, "patience": 3, "evaluations": [{"step": 4}],
            "optimizer_kind": "adam", "learning_rate": lr, "trace": [], "best_step": 0, "nan_recoveries": 0,
            "stopped": False}


def test_restart_decay_is_applied_once():
    from phonolab.end_to_end import _optimizer, _restart, _update

    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 6)
    engine, members, micro, *_ = _prepared(data, steps=4, rank=1, gradient_check=False, learning_rate=0.02,
                                           restart_noise=0.0)
    member = members[0][1]
    state = _state(member, 0.02)
    optimizers = [_optimizer(torch, "adam", member, engine.config, 1.0, 0.02)]
    _restart(engine, member, state, 0, optimizers)
    _restart(engine, member, state, 0, optimizers)
    assert state["lr_scale"] == pytest.approx(0.25)
    batch = engine.train_rows[:8]
    _update(engine, member, optimizers[0], batch, micro, "adam", 1.0 * state["lr_scale"], state, record=False)
    for group in optimizers[0].param_groups:
        # Undecayed base, decay applied once: 0.02 * 0.5**2 (2.6.1 gave 0.02 * 0.5**4).
        assert group["base_lr"] == pytest.approx(0.02)
        assert group["lr"] == pytest.approx(0.02 * 0.25)
    assert state["trace"][-1]["step_size"] == pytest.approx(0.005)


def test_nonfinite_rollback_halves_the_rate_once():
    from phonolab.end_to_end import _optimizer, _update

    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 6)
    engine, members, micro, *_ = _prepared(data, steps=4, rank=1, gradient_check=False, learning_rate=0.02)
    member = members[0][1]
    state = _state(member, 0.02)
    optimizer = _optimizer(torch, "adam", member, engine.config, 1.0, 0.02)
    engine.batch_objective = lambda *args: (float("nan"), {}, None, None)
    _update(engine, member, optimizer, engine.train_rows[:8], micro, "adam", state["lr_scale"], state, record=False)
    assert state["nan_recoveries"] == 1 and state["lr_scale"] == pytest.approx(0.5)
    assert all(group["base_lr"] == pytest.approx(0.02) for group in optimizer.param_groups)


def test_complex_outputs_get_a_quadratic_decision_by_default():
    assert JointConfig().decision == "auto"
    assert resolve_decision("auto", 482, True) == "quadratic"
    assert resolve_decision("auto", 482) == "linear"
    assert resolve_decision("auto", 8) == "quadratic"
    assert resolve_decision("linear", 482, True) == "linear"
    rng = np.random.default_rng(0)
    complex_rows = rng.normal(size=(40, 3)) + 1j * rng.normal(size=(40, 3))
    model = fit_model(complex_rows, ["a", "b"] * 20, max_iter=5)
    assert model.quadratic is not None


def test_random_phase_classes_need_the_quadratic_decision():
    # Raw complex spectrum with a random phase per frame: the affine optimum is the zero rule.
    train = make(5, 8, size=32, noise=0.3, seed=3)
    test = make(5, 4, size=32, noise=0.3, seed=3, split=1)
    common = dict(steps=60, gradient_check=False, batch_size=128, rank=1, seed=1)
    linear = run(train, test, "complex", JointConfig(decision="linear", **common))
    automatic = run(train, test, "complex", JointConfig(**common))
    assert automatic["heldout_argmax_macro_f1"] > linear["heldout_argmax_macro_f1"] + 0.3
    assert automatic["heldout_argmax_macro_f1"] > 0.6


def test_no_restart_and_no_stop_before_the_epoch_gate():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15), (-0.2, 1.3)], 7)
    output = fit(data, config=JointConfig(steps=24, rank=1, batch_size=8, gradient_check=False, seed=2,
                                          eval_every=1, patience=1, restarts=3, min_epochs=2.0, learning_rate=0.5))
    plan = output.diagnostics["adaptive"]
    assert plan["gate_steps"] == min(24, 2 * plan["batches_per_epoch"])
    restarts = [event for event in output.diagnostics["events"] if event.get("event") == "restart"]
    assert all(event["at_step"] >= plan["gate_steps"] for event in restarts)
    assert output.diagnostics["steps_run"] >= plan["gate_steps"]
    # Legacy schedule (2.6.1): the same patience could stop or restart from the first evaluations.
    legacy = fit(data, config=JointConfig(steps=24, rank=1, batch_size=8, gradient_check=False, seed=2,
                                          eval_every=1, patience=1, restarts=0, schedule_revision=1,
                                          learning_rate=0.5))
    assert legacy.diagnostics["adaptive"]["gate_steps"] == 0


def test_adaptive_budget_learning_rate_and_coverage_are_recorded():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 8)
    first = fit(data, config=JointConfig(rank=1, batch_size=12, gradient_check=False, seed=3, max_epochs=4))
    second = fit(data, config=JointConfig(rank=1, batch_size=12, gradient_check=False, seed=3, max_epochs=4))
    d = first.diagnostics
    plan = d["adaptive"]
    assert d["steps_configured"] == "auto" and plan["adaptive_budget"]
    assert plan["min_steps"] <= d["steps_run"] <= plan["max_steps"]
    assert d["epochs_run"] >= min(2.0, plan["max_steps"] / plan["batches_per_epoch"]) - 1e-9
    probe = plan["learning_rate_probe"]
    assert plan["learning_rate"] in [0.035 * f for f in (3.0, 1.0, 0.3, 0.1)]
    assert len(probe["candidates"]) == 4 and probe["selection_split"].startswith("train")
    # Deterministic: the same data and seed choose the same rate and reach the same state.
    assert second.diagnostics["adaptive"]["learning_rate"] == plan["learning_rate"]
    assert second.diagnostics["loss"] == pytest.approx(d["loss"], abs=1e-12)
    coverage = d["coverage"]
    assert coverage["fraction_unique_rows_seen"] == 1.0 and coverage["min_uses_per_row"] >= 1
    assert sum(item["rows"] for item in coverage["per_class"].values()) == coverage["rows"]
    assert coverage["speakers"]["with_rows_seen"] == coverage["speakers"]["count"] == 3
    assert d["convergence"]["status"] in {"converged", "budget_exhausted_still_improving"}


def test_a_constant_decision_is_never_reported_as_converged():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 9)
    common = dict(steps=4, rank=1, batch_size=12, gradient_check=False, seed=3, learning_rate=1e-12, eval_every=2)
    off = fit(data, config=JointConfig(decision_fallback="off", **common))
    conv = off.diagnostics["convergence"]
    assert off.diagnostics["selected_state"] == "initial"
    assert conv["decision_is_zero"] and not conv["converged"]
    assert conv["status"] == "no_progress_constant_decision"
    assert np.abs(off.model.weights).max() == 0
    # Default: the convex decision on the selected representation replaces the zero rule when better.
    on = fit(data, config=JointConfig(**common))
    assert on.diagnostics["decision_fallback"]["accepted"]
    assert on.diagnostics["selected_state"] == "convex_decision_fallback"
    assert on.diagnostics["convergence"]["status"] == "decision_from_convex_fallback"
    assert not on.diagnostics["convergence"]["converged"]
    assert np.abs(on.model.weights).max() > 0
    assert on.diagnostics["monitor"]["best_objective"] < off.diagnostics["monitor"]["best_objective"]


def test_legacy_checkpoints_resume_only_under_their_own_schedule(tmp_path):
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 6)
    legacy = dict(steps=8, rank=1, batch_size=12, gradient_check=False, seed=4, eval_every=2, learning_rate=0.035,
                  patience=4, restarts=2, decision="linear")
    path = tmp_path / "joint.pt"
    fit(data, config=JointConfig(**legacy, checkpoint=str(path), stop_after=3))
    payload = torch.load(path, map_location="cpu", weights_only=False)
    for key in ("schedule_revision", "decision_fallback", "min_epochs", "max_epochs", "min_steps", "max_steps",
                "plateau_tolerance", "lr_reference", "lr_candidates", "lr_probe_steps"):
        payload["config"].pop(key)
    torch.save(payload, path)
    old = dict(legacy, schedule_revision=1, decision_fallback="off", min_epochs=0.0)
    resumed = fit(data, config=JointConfig(**old, checkpoint=str(path), resume=True))
    assert resumed.diagnostics["steps_run"] == 8
    with pytest.raises(ValueError, match="other data or another configuration"):
        fit(data, config=JointConfig(**legacy, checkpoint=str(path), resume=True))


@pytest.mark.parametrize("classes", [7, 40])
def test_many_classes_learn_a_useful_decision(classes):
    train = make(classes, 6, records=1, frames=6, size=64, noise=0.3, seed=5)
    test = make(classes, 3, records=1, frames=6, size=64, noise=0.3, seed=5, split=1)
    result = run(train, test, "abs", JointConfig(gradient_check=False, rank=1, seed=0, max_epochs=6, batch_size=128))
    assert not result["zero_classifier"]
    assert result["heldout_argmax_macro_f1"] > 0.7
    assert result["convergence"]["status"] != "no_progress_constant_decision"


def test_non_informative_data_does_not_produce_a_useful_decision():
    train = make(7, 6, records=1, frames=6, size=64, noise=0.3, seed=5, informative=False)
    test = make(7, 3, records=1, frames=6, size=64, noise=0.3, seed=5, split=1, informative=False)
    result = run(train, test, "abs", JointConfig(gradient_check=False, rank=1, seed=0, max_epochs=6, batch_size=128))
    assert result["heldout_argmax_macro_f1"] < 0.3  # chance is 1/7


def test_optimization_status_keeps_failures_apart_from_rejections():
    from phonolab.research import _optimization_status, _replay_selected

    candidate = {"status": "rejected"}
    _optimization_status(candidate, {"convergence": {"status": "budget_exhausted_still_improving"}})
    assert candidate["status"] == "optimization_inconclusive"
    assert candidate["rejection"]["kind"] == "optimization"
    constant = {"status": "rejected"}
    _optimization_status(constant, {"convergence": {"status": "no_progress_constant_decision"}})
    assert constant["status"] == "rejected"
    assert constant["rejection"]["reason"] == "no_learnable_signal_for_decision_family"
    accepted = {"status": "experimental_invariant"}
    _optimization_status(accepted, {"convergence": {"status": "budget_exhausted_still_improving"}})
    assert accepted["status"] == "experimental_invariant"
    assert _replay_selected({"status": "optimization_inconclusive"}, "inconclusive")
    assert _replay_selected({"status": "rejected", "optimizer": {"selected_state": "initial"}}, "inconclusive")
    assert not _replay_selected({"status": "rejected", "optimizer": {"selected_state": "best_monitored"}},
                                "inconclusive")


def test_decision_diagnostics_separate_argmax_from_the_strict_rule():
    from phonolab.validation import Observation, Prediction, decision_diagnostics

    def item(label, scores, unknown=False, abstained=False):
        windows = np.asarray([scores, scores])
        return Prediction(Observation(label, "s", "src", "c", (label,)), np.asarray(scores), windows,
                          abstained=abstained, unknown=unknown, window_abstained=np.array([abstained] * 2),
                          window_eligible=np.array([True, True]), window_unknown=np.array([unknown] * 2))

    report = decision_diagnostics([item("a", [0.4, 0.1, 0.1], unknown=True), item("b", [0.2, 0.3, 0.1], unknown=True),
                                   item("c", [0.1, 0.2, 0.9]), item("a", [0.3, 0.35, 0.1], abstained=True)],
                                  ["a", "b", "c"])
    assert report["used_for_acceptance"] is False
    assert report["argmax_per_record"]["accuracy"] == pytest.approx(0.75)
    assert report["statuses_per_record"]["unknown_rate"] == pytest.approx(0.5)
    assert report["statuses_per_window"]["ambiguous_rate"] == pytest.approx(0.25)
    assert report["scores_per_class"]["c"]["own_class"]["mean"] == pytest.approx(0.9)


def test_journal_refuses_another_algorithm_revision(tmp_path):
    from phonolab.state import Journal

    with Journal(tmp_path / "r.sqlite3", create=True) as journal:
        journal.initialize({"a": 1}, "id", [], {"size": 1})
        with journal.conn:
            journal._set("algorithm_revision", "2.6.2")
        with pytest.raises(ValueError, match="--from-results"):
            journal.initialize({"a": 1}, "id", [], {"size": 1})


def test_reports_are_appended_during_the_run(tmp_path):
    from phonolab.state import Journal

    with Journal(tmp_path / "r.sqlite3", create=True) as journal:
        journal.initialize({"a": 1}, "id", [], {"size": 10})
        rows = [{"signature": f"s{i}", "finite_index": i, "mode": "exhaustive", "status": "rejected", "score": 0.0,
                 "expression": f"e{i}"} for i in range(3)]
        journal.commit(rows[:2], 2, None)
        journal.append_reports(tmp_path, rows[:2])
        journal.commit(rows[2:], 3, None)
        journal.append_reports(tmp_path, rows[2:])
        raw = (tmp_path / "formulas.csv").read_bytes()
        assert raw.count(b"\xef\xbb\xbf") == 1
        with (tmp_path / "formulas.csv").open(encoding="utf-8-sig") as file:
            assert [row["signature"] for row in csv.DictReader(file)] == ["s0", "s1", "s2"]
        audit = json.loads((tmp_path / "audit.json").read_text(encoding="utf-8"))
        assert audit["totals"]["trials"] == 3 and audit["report"]["kind"] == "incremental"
