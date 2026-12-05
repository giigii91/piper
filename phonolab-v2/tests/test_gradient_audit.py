"""Audit 2.6.0: gradient checks at tied scores, order-independent subgradients, false positives never accepted."""

import numpy as np
import pytest

from phonolab.ast import Node, Spec, leaf, parameter

torch = pytest.importorskip("torch")

from phonolab.end_to_end import (JointConfig, _compare_directional, _prepare, _verify_gradients,  # noqa: E402
                                 fit_joint, tied_extreme)


@pytest.fixture(scope="module", autouse=True)
def one_torch_thread():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(previous)


CARRIERS = (("a", 6), ("e", 10), ("i", 4), ("o", 8), ("u", 12))


def specimens(speakers, seed, carriers=CARRIERS):
    """Five balanced classes: with more than two classes the zero decision ties every negative logit."""
    rng = np.random.default_rng(seed)
    length, index = 32, np.arange(32)
    pcm, labels, groups, records, owners, conditions = [], [], [], [], [], []
    for number, (shift, loudness) in enumerate(speakers):
        for label, carrier in carriers:
            record = f"{seed}:{number}:{label}"
            for condition, multiplier in (("clean", 1.0), ("perturbed", 1.65)):
                for time in range(2):
                    phase = rng.normal(0.0, 0.1, size=(3, 1)) + time * 0.13
                    wave = (np.sin(2 * np.pi * index * (carrier + shift) / length + phase)
                            + 0.42 * np.sin(2 * np.pi * index * (3 + 0.25 * shift) / length + phase * 0.3))
                    wave *= loudness * multiplier * np.array([0.75, 1.0, 0.8])[:, None]
                    pcm.append(wave + rng.normal(0, 0.015 * loudness, wave.shape))
                    labels.append(label)
                    groups.append(f"s{seed}-{number}")
                    records.append(record + condition)
                    owners.append(record)
                    conditions.append(condition)
    pcm = np.asarray(pcm)
    coefficients = np.fft.rfft(pcm, axis=-1)
    coefficients.setflags(write=False)
    return pcm, coefficients, labels, groups, records, owners, conditions


def formula():
    return Node("abs", (Node("mul", (parameter(0), leaf("spectral"))),))


COMMON = dict(specs={"spectral": Spec((3, 17), "complex")}, layouts={"spectral": "time-frequency"},
              fft_sizes={"spectral": 32})


def prepared(data, **options):
    pcm, coefficients, labels, speakers, records, owners, conditions = data
    return _prepare([formula()], {"spectral": coefficients}, labels, speakers, time_frames={"spectral": pcm},
                    conditions=conditions, owners=owners, record_ids=records, weights=None, classes=None,
                    config=JointConfig(**options), objective=None, device="cpu", gpu_count=1, enabled=None,
                    fit_ast=True, fit_transform=True, **COMMON)


def test_tied_extreme_is_exact_and_shares_the_subgradient_between_ties():
    values = torch.tensor([[0.0, 0.0, 0.0, 0.0], [1.0, 3.0, 3.0, 2.0], [5.0, -1.0, 2.0, 0.5], [7.0, 7.0, 7.0, 7.0]],
                          dtype=torch.float64, requires_grad=True)
    valid = torch.tensor([[True, True, True, True], [True, True, True, False], [True, False, True, True],
                          [False, False, False, False]])
    for largest in (True, False):
        result = tied_extreme(torch, values, valid, largest=largest)
        fill = torch.full_like(values, -1e4 if largest else 1e4)
        masked = torch.where(valid, values, fill)
        expected = masked.max(dim=1).values if largest else masked.min(dim=1).values
        assert torch.equal(result.detach(), expected.detach())
        (gradient,) = torch.autograd.grad(result.sum(), values)
        tied = valid & (masked == expected[:, None])
        share = tied.double() / tied.sum(dim=1, keepdim=True).clamp_min(1)
        assert torch.equal(gradient, share)
    # Unique extremes: value and gradient bit-identical to torch.max/torch.min.
    rng = np.random.default_rng(0)
    values = torch.tensor(rng.standard_normal((50, 7)), requires_grad=True)
    valid = torch.tensor(rng.random((50, 7)) < 0.7)
    valid[:, 0] = True
    weights = torch.tensor(rng.standard_normal(50))
    for largest in (True, False):
        fill = torch.full_like(values, -1e4 if largest else 1e4)
        masked = torch.where(valid, values, fill)
        reference = masked.max(dim=1).values if largest else masked.min(dim=1).values
        (expected,) = torch.autograd.grad((weights * reference).sum(), values)
        result = tied_extreme(torch, values, valid, largest=largest)
        (actual,) = torch.autograd.grad((weights * result).sum(), values)
        assert torch.equal(result.detach(), reference.detach()) and torch.equal(actual, expected)


def test_tied_extreme_subgradient_does_not_depend_on_class_order():
    values = torch.zeros((3, 5), dtype=torch.float64, requires_grad=True)
    valid = torch.tensor([[True, False, True, True, True]] * 3)
    permutation = torch.tensor([3, 0, 4, 2, 1])
    (gradient,) = torch.autograd.grad(tied_extreme(torch, values, valid, largest=True).sum(), values)
    permuted = values.detach()[:, permutation].clone().requires_grad_(True)
    (moved,) = torch.autograd.grad(tied_extreme(torch, permuted, valid[:, permutation], largest=True).sum(), permuted)
    assert torch.equal(moved, gradient[:, permutation])
    # torch.max alone sends everything to the first tied class (the defect of 2.6.0).
    old = torch.where(valid, values, torch.full_like(values, -1e4)).max(dim=1).values.sum()
    (first,) = torch.autograd.grad(old, values)
    assert first[0].tolist() == [1.0, 0.0, 0.0, 0.0, 0.0]


def test_separation_subgradient_at_the_zero_decision_is_symmetric_over_balanced_classes():
    engine, members, micro, *_ = prepared(specimens([(-0.3, 0.55), (0.25, 0.9), (0.0, 1.1)], 3), steps=1, rank=1,
                                          seed=13, gradient_check=False)
    member = members[0][1]
    rows = engine.train_rows
    features = engine.features(member, rows).detach()
    _, logits = member.logits(features)
    assert float((logits.max() - logits.min()).detach()) < 1e-20  # every logit equal: the separation hinge sits on a kink
    (gradient,) = torch.autograd.grad(engine.terms(member, features, rows)["separation"], member.bias)
    # Balanced classes, all logits equal: every class receives the same push (2.6.0: +0.075 ... -0.15 by label order).
    assert float(gradient.max() - gradient.min()) < 1e-15


def test_directional_comparison_separates_kinks_from_wrong_gradients():
    smooth = lambda t: (t + 0.3) ** 2 + 3 * t  # noqa: E731
    row = _compare_directional(smooth, 3.6, 1e-6)
    assert row["passed"] and row["kind"] == "gradient" and row["differentiable"]
    row = _compare_directional(smooth, 3.7, 1e-6)
    assert not row["passed"] and row["differentiable"]  # a wrong gradient is never excused as a kink
    kink = lambda t: max(t, 0.0) * 0.9 + min(t, 0.0) * -0.3 + 2.0  # noqa: E731 - slopes -0.3 (left), 0.9 (right)
    for analytic, passed in ((0.075, True), (-0.3, True), (0.9, True), (0.95, False), (-0.4, False)):
        row = _compare_directional(kink, analytic, 1e-6)
        assert row["kind"] == "subgradient" and not row["differentiable"] and row["passed"] is passed
        assert row["left_derivative"] == pytest.approx(-0.3) and row["right_derivative"] == pytest.approx(0.9)
    steep = lambda t: 1e6 * t * t  # noqa: E731 - large curvature, still differentiable
    row = _compare_directional(steep, 0.0, 1e-6)
    assert row["passed"] and row["differentiable"]
    # C1 but not C2 with a breakpoint inside the first step (cubic interpolation crossing a grid point):
    # the central difference at 1e-6 is off by 0.25, a smaller step recovers the exact derivative 0.
    bend = lambda t: 1e3 * max(t - 3e-7, 0.0) ** 2  # noqa: E731
    row = _compare_directional(bend, 0.0, 1e-6)
    assert row["passed"] and row["differentiable"] and row["step"] < 1e-6 and row["refined_from_step"] == 1e-6
    # A wrong gradient keeps its discrepancy at every step and fails.
    row = _compare_directional(bend, 0.01, 1e-6)
    assert not row["passed"] and row["differentiable"]


def test_verification_restores_every_coefficient_bit_for_bit():
    engine, members, micro, *_ = prepared(specimens([(-0.3, 0.55), (0.25, 0.9), (0.0, 1.1)], 4), steps=1, rank=1,
                                          seed=5, gradient_check=False)
    member = members[0][1]
    before = {key: value.detach().clone() for key, value in member.trainable.items()}
    probe = engine.chunks(engine.train_rows, 64)[0]
    for point in (False, True):
        _verify_gradients(engine, member, probe, differentiable_point=point)
        for key, value in member.trainable.items():
            assert torch.equal(value.detach(), before[key]), key
            assert value.grad is None


def test_gradient_is_verified_at_ties_at_a_differentiable_point_and_after_training():
    pcm, coefficients, labels, speakers, records, owners, conditions = specimens(
        [(-0.3, 0.55), (0.25, 0.9), (0.0, 1.1)], 3)
    output = fit_joint(formula(), {"spectral": coefficients}, labels, speakers, time_frames={"spectral": pcm},
                       conditions=conditions, owners=owners, record_ids=records,
                       config=JointConfig(steps=6, rank=1, seed=13), **COMMON)
    diagnostics = output.diagnostics
    initial = [row for row in diagnostics["gradient_checks"] if row["point"] == "current"]
    perturbed = [row for row in diagnostics["gradient_checks"] if row["point"] == "perturbed_differentiable"]
    final = diagnostics["gradient_checks_after_training"]
    summary = diagnostics["gradient_verification"]
    assert summary["passed"] and summary["strict_at_differentiable_points"] and summary["perturbed_points_differentiable"]
    # The zero decision ties every logit: the classifier directions are kinks, checked as subgradients.
    kinks = {row["block"] for row in initial if not row["differentiable"]}
    assert "classifier_bias" in kinks and kinks <= {"classifier_bias", "classifier_weight", "classifier_quadratic",
                                                    "all_coefficients_random_direction"}
    assert all(row["passed"] for row in initial)
    # Strict equality with central differences away from the ties and on the trained coefficients.
    for rows in (perturbed, [row for row in final if row["point"] == "current"]):
        blocks = {row["block"] for row in rows}
        assert {"classifier_bias", "all_coefficients_random_direction", "windowed_pcm", "ast"} <= blocks
        assert all(row["kind"] == "gradient" and row["passed"] for row in rows), rows


def test_false_positive_is_never_accepted_even_with_full_sensitivity():
    from phonolab.validation import AcceptanceCriteria, Observation, Prediction, classify, evaluate, false_positive_count

    labels = ("a", "e", "i")

    def row(record, speaker, truth, decision):
        observation = Observation(record, speaker, record, "normal", truth, False)
        scores = np.where(decision, 0.9, 0.1)
        return Prediction(observation, scores, scores[None, :], np.asarray(decision))

    rows = [row(f"{speaker}{label}{take}", speaker, (label,), np.eye(3, dtype=bool)[k])
            for speaker in ("s1", "s2", "s3", "s4") for k, label in enumerate(labels) for take in range(3)]
    clean = evaluate(rows, labels)
    assert false_positive_count(clean) == 0
    accepted = classify(clean, AcceptanceCriteria(strict=False), train_macro_f1=1, adjusted_p=0.01)
    assert accepted["status"] == "experimental_invariant"
    # One "a" recording also decided as "e": recall stays 1 for every class, specificity 0.96.
    rows[0] = row("s1a0", "s1", ("a",), np.array([True, True, False]))
    report = evaluate(rows, labels)
    assert all(item["recall"] == 1 for item in report["per_record"]["per_label"].values())
    assert false_positive_count(report) > 0
    for strict in (False, True):
        result = classify(report, AcceptanceCriteria(strict=strict), train_macro_f1=1, adjusted_p=0.01)
        assert result["validation_checks"]["zero_false_positives"] is False
        assert result["status"] not in {"experimental_invariant", "independently_validated"}
        # Not even an independent test without false positives rescues it.
        result = classify(report, AcceptanceCriteria(strict=strict), train_macro_f1=1, adjusted_p=0.01,
                          independent_report=clean, independent_disjoint=True)
        assert result["status"] not in {"experimental_invariant", "independently_validated"}


def test_pair_report_exposes_a_weakest_pair_hidden_by_a_better_average():
    from phonolab.end_to_end import pair_changes, representation_report

    rng = np.random.default_rng(2)
    labels = np.repeat(["a", "e", "i"], 40)
    noise = rng.standard_normal((120, 2)) * 0.3
    before = representation_report(noise + np.repeat([[0, 0], [1, 0], [2, 0]], 40, axis=0), labels)
    after = representation_report(noise + np.repeat([[0, 0], [0.5, 0], [12, 0]], 40, axis=0), labels)
    assert after["fisher_ratio"] > before["fisher_ratio"]  # the average improves ...
    report = pair_changes(before, after)
    assert report["mean_improved_while_worst_pair_fell"]  # ... while the weakest pair loses separation
    assert report["pairs"] == 3 and report["pairs_worsened"] == 1 and report["most_worsened_pair"] == "a|e"
    assert 0 < report["largest_relative_loss"] < 1
    assert set(before["pair_distance_ratios"]) == {"a|e", "a|i", "e|i"}


def test_pair_aggregation_option_lies_between_mean_and_worst_pair():
    from phonolab.end_to_end import _representation_terms

    rng = np.random.default_rng(4)
    labels = torch.as_tensor(np.repeat(np.arange(4), 25))
    z = torch.as_tensor(rng.standard_normal((100, 3)) + np.repeat([[0, 0, 0], [0.2, 0, 0], [3, 0, 0], [0, 4, 0]], 25,
                                                                  axis=0))
    weights = torch.full((100,), 0.01, dtype=torch.float64)
    single = torch.ones(100, dtype=torch.bool)
    mean, _, worst = _representation_terms(torch, z, weights, single, labels, None, 4)
    soft, _, _ = _representation_terms(torch, z, weights, single, labels, None, 4, temperature=1.0)
    assert float(mean) < float(soft) < float(worst) + 1.0  # log-mean-exp: above the mean, near the worst pair
    with pytest.raises(ValueError):
        JointConfig(pair_temperature=0.0)
    assert JointConfig().pair_temperature is None  # default unchanged: arithmetic mean (measured, see audit)


def test_gradient_verification_never_changes_the_trained_coefficients():
    """2.6.0 restored the random-direction perturbation as +a, -2a, +a: rounding residues changed training."""
    pcm, coefficients, labels, speakers, records, owners, conditions = specimens([(-0.3, 0.55), (0.25, 0.9)], 6)
    fits = {}
    for check in (False, True):
        output = fit_joint(formula(), {"spectral": coefficients}, labels, speakers, time_frames={"spectral": pcm},
                           conditions=conditions, owners=owners, record_ids=records,
                           config=JointConfig(steps=5, rank=1, seed=3, gradient_check=check), **COMMON)
        fits[check] = (output.transform.to_dict(), output.model.weights.tolist(), output.model.bias.tolist(),
                       list(output.parameters), output.diagnostics["loss"])
    assert fits[True] == fits[False]
