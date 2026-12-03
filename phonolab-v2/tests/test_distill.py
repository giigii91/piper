from itertools import product

import numpy as np
import pytest
from scipy.special import expit

from phonolab.ast import Node, Spec, constant, evaluate, leaf
from phonolab.distill import DistillationResult, distill_teacher
from phonolab.features import FeatureExtractor, FeatureSpec, decision_anchors, history_valid
from phonolab.recognize import RecognizerModel


def test_recovers_weak_three_way_interaction_by_finite_search():
    signs = np.asarray(list(product((-1.0, 1.0), repeat=4)))
    fields = ("fast_weak_amplitude", "past_sample", "slow_phase", "distractor")
    specs = {name: Spec(lookback=index) for index, name in enumerate(fields)}

    def example(data):
        entries = dict(zip(fields, data.T))
        entries[fields[0]] = entries[fields[0]] * 1e-8
        target = 2 * np.prod(data[:, :3], axis=1)
        return entries, expit(np.column_stack((target, -target)))

    train, scores = example(np.tile(signs, (4, 1)))
    val, holdout = example(signs[::-1] * [0.8, 1.15, 0.9, 1.2])
    for name in fields:
        assert abs(np.corrcoef(train[name], scores[:, 0])[0, 1]) < 1e-15
    student = distill_teacher(train, scores, val, holdout, specs, operators=("mul",),
                              max_depth=2, max_nodes=5, max_components=3)
    assert len(student.terms) == 1
    assert student.expression.op == "mul"
    assert student.dependencies == frozenset(fields[:3])
    assert student.diagnostics["search"]["finite_domain_unvisited"] == 0
    assert student.diagnostics["teacher_fidelity"]["validation"]["logit_rmse"] < 5e-8
    assert student.fidelity(val, specs, holdout)["top_label_agreement"] == pytest.approx(1)


def test_frozen_symbolic_student_serialization_and_native_inference():
    rng = np.random.default_rng(42)
    rate = 8000
    decision_ms = 1.0
    sources = {
        spec.name: spec
        for spec in (FeatureSpec(8, property="real", bin=2), FeatureSpec(12, property="imag", bin=3))
    }
    specs = {name: spec.type_spec(rate) for name, spec in sources.items()}
    extractor = FeatureExtractor()

    def example():
        audio = rng.normal(0, 0.3, (384, 1))
        anchors = decision_anchors(len(audio), rate, decision_ms)
        anchors = anchors[history_valid(sources, anchors, rate)]
        inputs = extractor.inputs(audio, rate, sources, anchors)
        a, b = inputs.values()
        return audio, anchors, inputs, expit(np.column_stack((0.7 * a, 1.2 * b)))

    _, _, train, scores = example()
    audio, anchors, val, holdout = example()
    student = distill_teacher(train, scores, val, holdout, specs,
                              operators=(), max_depth=0, max_terms=2)
    assert student.expression.op == "concat"
    recovered = DistillationResult.from_dict(student.to_dict(include_archive=False))
    model = RecognizerModel(
        recovered.expression, {name: sources[name] for name in recovered.dependencies},
        recovered.to_decision_rule(("a", "e")), decision_ms=decision_ms, sample_rate=rate,
    )
    reloaded = RecognizerModel.from_dict(model.to_dict())
    output = reloaded.predict_scores(audio, rate, anchors)
    np.testing.assert_allclose(output, recovered.predict_scores(val, specs), rtol=1e-13, atol=1e-13)
    np.testing.assert_allclose(output, holdout, rtol=1e-7, atol=1e-8)
    np.testing.assert_array_equal(recovered.weights, student.weights)
    assert recovered.dependencies == student.dependencies
    assert not recovered.archive


def test_train_only_selection_control_and_budget():
    rng = np.random.default_rng(51)
    specs = {"x": Spec(), "y": Spec()}
    train = {name: rng.normal(size=512) for name in specs}
    validation = {name: rng.normal(size=512) for name in specs}
    scores = expit(np.column_stack((train["x"], train["y"])))
    holdout = expit(np.column_stack((validation["x"], validation["y"])))
    options = dict(operators=("mul",), max_depth=1, max_nodes=3, max_candidates=5, max_terms=2)
    student = distill_teacher(train, scores, validation, holdout, specs, **options)
    wrong_holdout = distill_teacher(train, scores, validation, 1 - holdout, specs, **options)
    assert wrong_holdout.terms == student.terms
    np.testing.assert_array_equal(wrong_holdout.weights, student.weights)
    assert wrong_holdout.diagnostics["teacher_fidelity"]["validation"]["probability_rmse"] > 0.25
    shuffled = distill_teacher(train, scores[rng.permutation(len(scores))], validation, holdout, specs, **options)
    assert shuffled.diagnostics["teacher_fidelity"]["validation"]["probability_rmse"] > 0.15
    memory_capped = distill_teacher(train, scores, validation, holdout, specs,
                                   max_library_bytes=8 * len(scores), **options)
    assert memory_capped.diagnostics["search"]["memory_limited"]
    assert memory_capped.diagnostics["search"]["attempted"] == 1
    with_invalid_proposal = distill_teacher(
        train, scores, validation, holdout, specs,
        max_library_bytes=8 * len(scores), proposals=(constant(0),), **options,
    )
    assert with_invalid_proposal.diagnostics["search"]["attempted"] == 2
    assert with_invalid_proposal.diagnostics["search"]["selected"] == 1
    constant_teacher = distill_teacher(train, np.full_like(scores, 0.5), validation, holdout, specs, **options)
    assert constant_teacher.expression is None
    assert constant_teacher.diagnostics["status"] == "no_symbolic_student"
    assert constant_teacher.diagnostics["reason"] == "constant_teacher_scores"
    assert constant_teacher.diagnostics["search"]["attempted"] == 0
    with pytest.raises(ValueError, match="nonconstant"):
        constant_teacher.to_decision_rule(("a", "e"))


def test_phase_trajectory_cross_resolution_distillation():
    rng = np.random.default_rng(105)
    past, current = leaf("fast_phase_history"), leaf("slow_phase")
    phase_lag = Node("phase_difference", (Node("take", (past,), 0), current))
    law = Node("sin", (phase_lag,))
    specs = {
        "fast_phase_history": Spec((2,), "complex", lookback=4),
        "slow_phase": Spec(kind="complex", lookback=8),
    }

    def data():
        lagged, recent, reference = rng.uniform(-np.pi, np.pi, (3, 384))
        inputs = {
            "fast_phase_history": np.exp(1j * np.column_stack((lagged, recent))),
            "slow_phase": np.exp(1j * reference),
        }
        relation = np.sin(lagged - reference)
        return inputs, expit(np.column_stack((3 * relation, -3 * relation)))

    train, scores = data()
    validation, holdout = data()
    result = distill_teacher(train, scores, validation, holdout, specs,
                             operators=(("take", 0), ("take", 1), "phase_difference", "sin"),
                             max_depth=3, max_nodes=5, max_components=3)
    assert len(result.terms) == 1
    assert result.expression.inputs() == law.inputs()
    actual = evaluate(result.expression, validation, specs=specs)
    expected = evaluate(law, validation, specs=specs)
    np.testing.assert_allclose(actual, expected, atol=1e-14)
    assert result.diagnostics["teacher_fidelity"]["validation"]["probability_rmse"] < 1e-8


def test_discovers_weak_nonlinear_four_component_law_from_waveforms():
    rate = 8000
    anchor = 127
    widths = (12, 16, 20, 24)
    bins = (3, 5, 4, 3)
    lags = (100, 76, 48, 20)
    properties = ("real", "real", "complex", "complex")
    features = [
        FeatureSpec(width, property=prop, bin=index, lag=lag)
        for width, index, lag, prop in zip(widths, bins, lags, properties)
    ]
    selectors = {item.name: item for item in features}
    specs = {item.name: item.type_spec(rate) for item in features}
    extractor = FeatureExtractor()

    def examples(factors):
        columns = {name: [] for name in selectors}
        for weak, strong, past_phase, recent_phase in factors:
            samples = np.zeros(anchor + 1)
            values = (weak * 1e-8, strong, np.exp(1j * past_phase), np.exp(1j * recent_phase))
            for selector, value in zip(features, values):
                coefficients = np.zeros(selector.size // 2 + 1, dtype=np.complex128)
                coefficients[selector.bin] = value
                coefficients[1] = 4 + 0.5j
                end = anchor - selector.lag + 1
                samples[end - selector.size:end] = np.fft.irfft(coefficients, selector.size)
            spectra = extractor.inputs(samples, rate, selectors, np.array([anchor]))
            for name in selectors:
                columns[name].append(spectra[name][0])
        columns = {name: np.asarray(values) for name, values in columns.items()}
        logits = 2.4 * factors[:, 0] * factors[:, 1] * np.sin(factors[:, 2] - factors[:, 3])
        return columns, expit(np.column_stack((logits, -logits)))

    phases = (-2.4, -0.8, 0.8, 2.4)
    train_patterns = np.asarray(list(product((-1, 1), (-1, 1), phases, phases)))
    train_patterns[:, 0] *= 0.9 + 0.22 * np.sin(train_patterns[:, 3])
    train_patterns[:, 1] *= 0.95 + 0.19 * np.cos(train_patterns[:, 2])
    train, scores = examples(train_patterns)
    rng = np.random.default_rng(42)
    test_patterns = rng.uniform((-1.2, -1.2, -np.pi, -np.pi), (1.2, 1.2, np.pi, np.pi), (48, 4))
    validation, holdout = examples(test_patterns)
    for value in train.values():
        for view in (value.real, value.imag):
            if np.std(view) > 1e-16:
                assert abs(np.corrcoef(view, scores[:, 0])[0, 1]) < 1e-7
    student = distill_teacher(
        train, scores, validation, holdout, specs,
        operators=("mul", "phase_difference", "sin"), max_depth=3, max_nodes=8,
        max_components=4, max_candidates=30_000, max_terms=1,
    )
    assert student.diagnostics["search"]["finite_domain_unvisited"] == 0
    assert student.dependencies == frozenset(selectors)
    assert student.diagnostics["teacher_fidelity"]["validation"]["probability_rmse"] < 1e-7
