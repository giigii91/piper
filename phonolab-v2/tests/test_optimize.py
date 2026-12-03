import json

import numpy as np
import pytest

from phonolab.ast import Node, Spec, leaf, parameter
from phonolab.optimize import (
    AlignmentLaw,
    ConstantFeatures,
    Evolution,
    FormulaModel,
    classifier_objective,
    finite_difference,
    fit_alignment,
    fit_formula_parameters,
    fit_model,
    optimize_coefficients,
)


def test_model_gradient_matches_finite_differences_with_groups():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(8, 3))
    target = np.tile([[1.0, 0.0], [0.0, 1.0]], (4, 1))
    speakers = np.repeat(["one", "two"], 4)
    conditions = np.tile(["clean", "noise"], 4)
    # Each class appears in clean and noise for each speaker in this setup.
    conditions = conditions.reshape(4, 2)
    conditions[1::2] = conditions[1::2, ::-1]
    conditions = conditions.ravel()
    objective = classifier_objective(
        x, target, np.full(len(x), 1 / len(x)), speakers=speakers,
        conditions=conditions, owners=speakers,
    )
    theta = rng.uniform(-0.2, 0.2, 8)
    value, gradient = objective(theta)
    numeric = finite_difference(lambda state: objective(state)[0], theta)
    np.testing.assert_allclose(gradient, numeric, rtol=1e-5, atol=1e-8)
    optimized = optimize_coefficients(objective, theta, gradient=True)
    assert optimized.loss < value
    assert optimized.trace[-1]["loss"] < optimized.trace[0]["loss"]


def test_bounded_projected_and_derivative_free_optimization():
    def loss(x):
        return (x[0] - 3.0) ** 2 + (x[1] + 0.25) ** 2

    def gradient(x):
        return 2 * (x - np.array([3.0, -0.25]))

    for algorithm, derivative in (("projected-gradient", gradient), ("derivative-free", None)):
        result = optimize_coefficients(loss, [0.0, 0.0], gradient=derivative, bounds=(-1.0, 1.0), strategy=algorithm)
        np.testing.assert_allclose(result.coefficients, [1.0, -0.25], atol=1e-5)


def test_decision_rule_accepts_complex_tensors_and_rejects_constant_features():
    rng = np.random.default_rng(9)
    x = rng.normal(0.0, 0.03, (12, 2, 2)).astype(np.complex128)
    x[:6, 0, 1] = -2j
    x[6:, 0, 1] = 2j
    labels = ["â"] * 6 + ["ă"] * 6
    speakers = ["s1", "s2", "s3"] * 4
    model = fit_model(x, labels, speakers)
    assert model.predict(x) == labels
    assert model.predict_multilabel(x) == [(label,) for label in labels]
    restored = FormulaModel.from_dict(json.loads(json.dumps(model.to_dict(), allow_nan=False)))
    np.testing.assert_array_equal(restored.predict_scores(x), model.predict_scores(x))
    with pytest.raises(ConstantFeatures):
        fit_model(np.ones((12, 2, 2)), labels, speakers)


def test_alignment_changes_coordinates_without_rewriting_spectrum():
    frames = np.linspace(0.0, 0.06, 7)
    bins = np.linspace(0.0, 1000.0, 11)
    envelope = np.exp(-((bins - 300.0) / 120.0) ** 2)[None, :]
    spectrum = envelope * np.exp(2j * np.pi * frames[:, None] * (bins + 3.0))
    shifted = np.roll(spectrum * 2.0, 3, axis=1)
    original = shifted.copy()
    law = fit_alignment([spectrum, shifted], ["s1", "s2"], frequencies=[bins, bins], positions=[frames, frames])
    output = law.compensate(shifted, frequencies=bins, positions=frames)
    assert np.all(np.diff(output["frequency"]) > 0)
    assert np.all(np.diff(output["time"]) > 0)
    np.testing.assert_array_equal(shifted, original)
    assert 0.0 < output["amplitude_gain"] < 1.0
    assert np.max(np.abs(output["frequency"] - bins)) > 1.0
    silence = law.compensate(np.zeros_like(shifted), frequencies=bins, positions=frames)
    np.testing.assert_array_equal(silence["frequency"], bins)
    np.testing.assert_array_equal(silence["complex"], 0)
    checkpoint = AlignmentLaw.from_dict(json.loads(json.dumps(law.to_dict())))
    np.testing.assert_array_equal(checkpoint.compensate(shifted)["complex"], law.compensate(shifted)["complex"])


def test_evolution_resume_preserves_rng_and_weak_parents():
    evolution = Evolution(72, reservoir_size=8, elite_size=3)
    terminals = tuple(leaf(name) for name in ("x", "y", "z"))
    operators = ("square", "sin", "sub", "add", "mul")
    specs = {node.value: Spec() for node in terminals}
    for score in (-5.0, -0.5, None, 2.0):
        proposal = evolution.propose(terminals, operators, 3, specs=specs)
        evolution.observe(proposal, score)
    resumed = Evolution.from_dict(json.loads(json.dumps(evolution.to_dict(), allow_nan=False)))
    assert {score for _, score in resumed.reservoir} >= {-5.0, None, 2.0}
    for score in range(10):
        actual = evolution.propose(terminals, operators, 3, specs=specs)
        assert actual == resumed.propose(terminals, operators, 3, specs=specs)
        evolution.observe(actual, score)
        resumed.observe(actual, score)
    assert resumed.to_dict() == evolution.to_dict()


def test_formula_ast_parameters_learn_from_multichannel_relationship():
    values_a = np.array([-3.0, -2.0, -1.0, 1.0, 2.0, 3.0])
    noise = np.array([0.75, -0.75, 0.5, -0.5, 0.75, -0.75])
    values_b = -values_a * 0.35 + noise
    node = Node("add", (leaf("a"), Node("mul", (parameter(0), leaf("b")))))
    fitted = fit_formula_parameters(
        node, {"a": values_a, "b": values_b}, ["a"] * 3 + ["e"] * 3,
        ["s1", "s2", "s3"] * 2, specs={"a": Spec(), "b": Spec()}, initial=[1.0],
    )
    assert fitted.optimizer.method == "L-BFGS-B"
    assert fitted.optimizer.gradient_norm is not None
    assert abs(fitted.coefficients[0] - 1.0) > 1e-5
    assert fitted.optimizer.loss < fitted.optimizer.trace[0]["loss"]
    assert fitted.model.predict(values_a + fitted.coefficients[0] * values_b) == ["a"] * 3 + ["e"] * 3
