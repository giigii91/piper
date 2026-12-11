"""Deterministic numerical fitting, spectral alignment and adaptive formula search."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Sequence

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from .ast import FormulaError
from .failures import InsufficientData, Rejection


@dataclass(frozen=True)
class OptimizationResult:
    coefficients: np.ndarray
    loss: float
    gradient_norm: float | None
    iterations: int
    evaluations: int
    method: str
    converged: bool
    trace: tuple[dict, ...]

    def to_dict(self) -> dict:
        return {
            "coefficients": self.coefficients.tolist(),
            "loss": self.loss,
            "gradient_norm": self.gradient_norm,
            "iterations": self.iterations,
            "evaluations": self.evaluations,
            "method": self.method,
            "converged": self.converged,
            "trace": list(self.trace),
        }


def finite_difference(objective: Callable, coefficients: np.ndarray, step: float = 1e-5) -> np.ndarray:
    """Central differences with a step relative to each coefficient's scale."""
    coefficients = np.asarray(coefficients, dtype=np.float64)
    if coefficients.ndim != 1 or step <= 0 or not np.isfinite(step):
        raise ValueError("finite differences require a coefficient vector and a positive finite step")
    derivative = np.empty_like(coefficients)
    for index, value in enumerate(coefficients):
        delta = step * max(1.0, abs(value))
        plus, minus = coefficients.copy(), coefficients.copy()
        plus[index] += delta
        minus[index] -= delta
        derivative[index] = (objective(plus) - objective(minus)) / (2 * delta)
    return derivative


def optimize_coefficients(
    objective: Callable,
    initial: Sequence[float],
    *,
    gradient: Callable | bool | None = None,
    bounds: tuple[float, float] | Sequence[tuple[float, float]] = (-8.0, 8.0),
    strategy: str = "hybrid",
    max_iter: int = 100,
    tolerance: float = 1e-8,
) -> OptimizationResult:
    """Fit bounded coefficients using exact derivatives or a derivative-free search.

    Pass ``gradient=True`` when objective returns both value and gradient. Passing
    a gradient callable keeps the objective compatible with scalar verification.
    """
    initial = np.asarray(initial, dtype=np.float64)
    if initial.ndim != 1 or not initial.size or not np.isfinite(initial).all():
        raise ValueError("initial coefficients must form a nonempty finite vector")
    if max_iter < 1 or tolerance <= 0 or not np.isfinite(tolerance):
        raise ValueError("optimizer needs positive iterations and tolerance")
    intervals = np.asarray(bounds, dtype=np.float64)
    if intervals.shape == (2,):
        intervals = np.broadcast_to(intervals, (initial.size, 2))
    if intervals.shape != (initial.size, 2) or not np.isfinite(intervals).all() or np.any(intervals[:, 0] > intervals[:, 1]):
        raise ValueError("invalid coefficient bounds")
    initial = np.clip(initial, intervals[:, 0], intervals[:, 1])
    methods = {
        "hybrid": "L-BFGS-B" if gradient is not None else "Powell",
        "gradient": "L-BFGS-B",
        "projected-gradient": "projected-gradient",
        "lbfgsb": "L-BFGS-B",
        "powell": "Powell",
        "derivative-free": "Powell",
    }
    if strategy not in methods:
        raise ValueError(f"unknown optimizer {strategy!r}")
    method = methods[strategy]
    if method != "Powell" and gradient is None:
        raise ValueError("selected optimizer requires a gradient")

    trace = []
    evaluations = 0
    last_x = None
    last_value = None
    last_gradient = None

    def evaluate(x):
        nonlocal evaluations, last_x, last_value, last_gradient
        if last_x is not None and np.array_equal(x, last_x):
            return last_value, last_gradient
        evaluations += 1
        if gradient is True:
            value, derivative = objective(x)
        else:
            value = objective(x)
            derivative = gradient(x) if callable(gradient) and method != "Powell" else None
        value = float(value)
        if not np.isfinite(value):
            raise FloatingPointError("nonfinite optimization objective")
        if derivative is not None:
            derivative = np.asarray(derivative, dtype=np.float64)
            if derivative.shape != x.shape or not np.isfinite(derivative).all():
                raise FloatingPointError("nonfinite or misshaped objective gradient")
        last_x, last_value, last_gradient = np.array(x, copy=True), value, derivative
        return value, derivative

    def record(x):
        value, derivative = evaluate(x)
        trace.append({
            "iteration": len(trace),
            "loss": value,
            "gradient_norm": None if derivative is None else float(np.linalg.norm(derivative)),
        })

    record(initial)
    if method == "projected-gradient":
        coefficients = initial
        converged = False
        iterations = 0
        for iteration in range(1, max_iter + 1):
            value, derivative = evaluate(coefficients)
            projected = np.clip(coefficients - derivative, intervals[:, 0], intervals[:, 1])
            if np.linalg.norm(projected - coefficients, ord=np.inf) <= tolerance:
                converged = True
                break
            step_size = 1.0
            while step_size > np.finfo(np.float64).eps:
                trial = np.clip(coefficients - step_size * derivative, intervals[:, 0], intervals[:, 1])
                delta = trial - coefficients
                if evaluate(trial)[0] <= value + 1e-4 * np.dot(derivative, delta):
                    break
                step_size *= 0.5
            else:
                break
            coefficients = trial
            iterations = iteration
            record(coefficients)
    else:
        options = {"maxiter": max_iter}
        if method == "L-BFGS-B":
            options.update(ftol=tolerance, gtol=tolerance)
        if method == "Powell":
            options.update(ftol=tolerance, xtol=tolerance)

        def function(x):
            result = evaluate(x)
            return result[0] if method == "Powell" else result

        result = minimize(function, initial, jac=method != "Powell", method=method,
                          bounds=intervals, callback=record, options=options)
        coefficients = result.x
        iterations = int(result.nit)
        converged = bool(result.success)
    loss, derivative = evaluate(coefficients)
    norm = None if derivative is None else float(np.linalg.norm(derivative))
    return OptimizationResult(coefficients, loss, norm, iterations, evaluations, method, converged, tuple(trace))


def _matrix(features, expected_shape=None, complex_features=None):
    array = np.asarray(features)
    if array.ndim == 0:
        raise ValueError("features need a leading observation dimension")
    shape = array.shape[1:]
    is_complex = np.iscomplexobj(array)
    if expected_shape is not None and tuple(expected_shape) != shape:
        raise ValueError(f"expected feature shape {tuple(expected_shape)}, got {shape}")
    if complex_features is not None and not complex_features and is_complex:
        raise ValueError("model expects real-valued features")
    width = int(np.prod(shape, dtype=np.int64)) if shape else 1
    if width == 0:
        raise FormulaError("empty feature output")
    array = array.reshape(array.shape[0], width)
    if is_complex or complex_features:
        array = np.concatenate((array.real, array.imag), axis=1)
    array = np.ascontiguousarray(array, dtype=np.float64)
    if not np.isfinite(array).all():
        raise FormulaError("formula produced nonfinite features")
    return array, shape, is_complex


QUADRATIC_WIDTH_LIMIT = 32
DECISIONS = ("auto", "linear", "quadratic")


def resolve_decision(decision, width, complex_output=False):
    """``auto``: diagonal quadratic terms for narrow or complex-valued formula outputs.

    One-dimensional and other narrow outputs need interval decisions (a class in
    the middle of the range is unreachable for a monotone rule). Wide outputs
    are already linearly rich; doubling their coefficients mainly adds variance
    (measured: TRAIN 0.99 / TEST 0.79 quadratic vs 0.94 / 0.86 affine on a
    387-wide formula of the synthetic benchmark).

    Complex-valued outputs (real and imaginary parts as coordinates) are the
    exception: when the phase of a spectral coefficient is not fixed relative to
    the analysis window, every affine function of (Re X, Im X) has a class mean
    that does not depend on the energy |X|^2 = Re^2 + Im^2, so the affine
    optimum of a class-balanced objective is the constant (zero) rule. The
    diagonal quadratic terms contain |X|^2 exactly (equal coefficients on Re^2
    and Im^2) and keep the full complex value available to the affine part
    (measured, 2.6.2: 27 classes, 97 speakers, raw complex spectrum: affine
    macro-F1 0.05 heldout at chance 0.037, quadratic 0.83).
    """
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {DECISIONS}")
    if decision == "auto":
        return "quadratic" if width <= QUADRATIC_WIDTH_LIMIT or complex_output else "linear"
    return decision


def decision_logits(matrix, center, scale, weights, bias, quadratic=None):
    """Affine plus optional diagonal quadratic decision on normalized formula outputs.

    With z = (x - center) / scale the logit of class k is
    ``z @ W[:, k] + (z * z) @ Q[:, k] + b[k]``. A negative Q lets one scalar
    formula value identify a bounded interval, which an affine sigmoid cannot:
    for a scalar output every affine logit is monotone, so at most the two
    extreme classes along that output can ever win.
    """
    normalized = (matrix - center) / scale
    logits = normalized @ weights + bias
    if quadratic is not None:
        logits = logits + (normalized * normalized) @ quadratic
    return logits


@dataclass(frozen=True)
class FormulaModel:
    labels: tuple[str, ...]
    center: np.ndarray
    scale: np.ndarray
    weights: np.ndarray
    bias: np.ndarray
    thresholds: np.ndarray
    feature_shape: tuple[int, ...]
    complex_features: bool
    min_margin: float = 0.0
    diagnostics: dict | None = None
    quadratic: np.ndarray | None = None

    def __post_init__(self):
        feature_count = (int(np.prod(self.feature_shape)) if self.feature_shape else 1) * (2 if self.complex_features else 1)
        label_count = len(self.labels)
        if not label_count or len(set(self.labels)) != label_count or any(not item for item in self.labels):
            raise ValueError("invalid classifier labels")
        if feature_count < 1 or any(size < 1 for size in self.feature_shape):
            raise ValueError("invalid classifier feature shape")
        for name, shape in (("center", (feature_count,)), ("scale", (feature_count,)),
                            ("weights", (feature_count, label_count)), ("bias", (label_count,)),
                            ("thresholds", (label_count,))):
            array = np.array(getattr(self, name), dtype=np.float64, copy=True)
            if array.shape != shape or not np.isfinite(array).all():
                raise ValueError(f"invalid classifier {name}")
            array.setflags(write=False)
            object.__setattr__(self, name, array)
        if self.quadratic is not None:
            quadratic = np.array(self.quadratic, dtype=np.float64, copy=True)
            if quadratic.shape != (feature_count, label_count) or not np.isfinite(quadratic).all():
                raise ValueError("invalid classifier quadratic coefficients")
            quadratic.setflags(write=False)
            object.__setattr__(self, "quadratic", quadratic if quadratic.any() else None)
        if (self.scale <= 0).any() or (self.thresholds < 0).any() or (self.thresholds > 1).any():
            raise ValueError("invalid classifier normalization or thresholds")
        if not 0 <= self.min_margin <= 1:
            raise ValueError("min_margin must be between zero and one")

    @property
    def classes(self) -> tuple[str, ...]:
        return self.labels

    def logits(self, features) -> np.ndarray:
        matrix, _, _ = _matrix(features, self.feature_shape, self.complex_features)
        return decision_logits(matrix, self.center, self.scale, self.weights, self.bias, self.quadratic)

    def predict_scores(self, features) -> np.ndarray:
        return expit(self.logits(features))

    def decisions(self, features, *, multilabel=False) -> np.ndarray:
        scores = self.predict_scores(features)
        if multilabel:
            return scores >= self.thresholds
        winners = scores.argmax(axis=1)
        accepted = np.ones(len(winners), dtype=bool)
        if self.min_margin and len(self.labels) > 1:
            top = np.partition(scores, -2, axis=1)[:, -2:]
            accepted = top[:, 1] - top[:, 0] >= self.min_margin
        result = np.zeros_like(scores, dtype=bool)
        result[np.flatnonzero(accepted), winners[accepted]] = True
        return result

    def predict(self, features, *, multilabel=False) -> list:
        decisions = self.decisions(features, multilabel=multilabel)
        result = [tuple(label for label, accepted in zip(self.labels, row) if accepted) for row in decisions]
        return result if multilabel else [labels[0] if labels else None for labels in result]

    def predict_multilabel(self, features) -> list[tuple[str, ...]]:
        return self.predict(features, multilabel=True)

    def to_dict(self) -> dict:
        return {
            "labels": list(self.labels),
            "center": self.center.tolist(),
            "scale": self.scale.tolist(),
            "weights": self.weights.tolist(),
            "bias": self.bias.tolist(),
            "thresholds": self.thresholds.tolist(),
            "feature_shape": list(self.feature_shape),
            "complex_features": self.complex_features,
            "min_margin": self.min_margin,
            "diagnostics": self.diagnostics,
            "quadratic": None if self.quadratic is None else self.quadratic.tolist(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> FormulaModel:
        return cls(tuple(data["labels"]), data["center"], data["scale"], data["weights"], data["bias"],
                   data["thresholds"], tuple(data["feature_shape"]), data["complex_features"],
                   data.get("min_margin", 0.0), data.get("diagnostics"), data.get("quadratic"))


class ConstantFeatures(Rejection):
    """Every feature is numerically constant in the training data."""


def _targets(labels, classes=None):
    sets = [frozenset((label,)) if isinstance(label, str) else frozenset(label) for label in labels]
    vocabulary = tuple(sorted(set().union(*sets))) if classes is None else tuple(classes)
    if len(set(vocabulary)) < 2 or len(set(vocabulary)) != len(vocabulary) or any(not label for label in vocabulary):
        raise InsufficientData("training requires at least two unique nonempty phoneme labels")
    if set().union(*sets) - set(vocabulary):
        raise ValueError("training target outside configured classes")
    target = np.asarray([[label in row for label in vocabulary] for row in sets], dtype=np.float64)
    if not len(target) or np.any(target.sum(axis=0) == 0) or np.any(target.sum(axis=0) == len(target)):
        raise InsufficientData("every class requires positive and negative training observations")
    return vocabulary, target


def _weighted_samples(count, weights, speakers):
    weights = np.ones(count) if weights is None else np.asarray(weights, dtype=np.float64)
    if weights.shape != (count,) or not np.isfinite(weights).all() or (weights <= 0).any():
        raise ValueError("per-observation weights must be positive finite values")
    if speakers is not None:
        speakers = np.asarray(speakers, dtype=str)
        if speakers.shape != (count,):
            raise ValueError("every observation needs a speaker identifier")
        _, indices = np.unique(speakers, return_inverse=True)
        totals = np.bincount(indices, weights=weights)
        weights = weights / totals[indices]
    return weights / weights.sum()


def _group_contrasts(matrix, targets, groups, weights, within=None):
    """Contrasts between weighted group centroids within each target label."""
    if groups is None:
        return np.empty((0, matrix.shape[1]))
    groups = np.asarray(groups, dtype=str)
    if groups.shape != (len(matrix),):
        raise ValueError("every observation needs a group identifier")
    if within is not None:
        within = np.asarray(within, dtype=str)
        if within.shape != (len(matrix),):
            raise ValueError("every observation needs a parent recording identifier")
    contrasts = []
    for class_index in range(targets.shape[1]):
        mask = targets[:, class_index] > 0
        rows = np.flatnonzero(mask)
        parent_iter = (rows,) if within is None else (rows[within[rows] == parent] for parent in np.unique(within[rows]))
        for parent_rows in parent_iter:
            group_names, group_indices = np.unique(groups[parent_rows], return_inverse=True)
            if len(group_names) < 2:
                continue
            masses = np.bincount(group_indices, weights=weights[parent_rows])
            means = np.zeros((len(group_names), matrix.shape[1]))
            np.add.at(means, group_indices, matrix[parent_rows] * weights[parent_rows, None])
            means /= masses[:, None]
            contrasts.extend(means - means.mean(axis=0))
    return np.asarray(contrasts).reshape(len(contrasts), matrix.shape[1])


# INT-03 (L11) provenance: kept at 0 by a human decision after reading the TEST table of the historical synthetic
# benchmark (docs/ETAPA-2.md §3.3, classic decision): no measurable effect. That TEST table is not independent evidence;
# on VAL the three weights differ by at most 0.0014. See phonolab.selection.DEFAULT_PROVENANCE["WORST_PAIR_WEIGHT"]
# and phonolab.selection.select_worst_pair_weight (VAL-only flow); enable the term via objective.
WORST_PAIR_WEIGHT = 0.0
WORST_PAIR_TEMPERATURE = 0.25


def _worst_pair_setup(target, weights):
    """Rows with one label, their class and per-class mass; None when fewer than two classes occur."""
    single = target.sum(axis=1) == 1
    if single.sum() < 2 or target.shape[1] < 2:
        return None
    labels = target[single].argmax(axis=1)
    rows_weights = weights[single]
    mass = np.bincount(labels, weights=rows_weights, minlength=target.shape[1])
    present = np.flatnonzero(mass > 0)
    if len(present) < 2:
        return None
    first, second = np.triu_indices(len(present), 1)
    return single, labels, rows_weights, mass, present[first], present[second]


def _worst_pair(logits, setup, temperature=WORST_PAIR_TEMPERATURE, derivative=True):
    """Log-mean-exp over class pairs of the weighted pairwise ranking loss, and d/dlogits.

    For a row of class a and a rival b the loss is softplus(l_b - l_a); each
    direction is a weighted mean over the rows of its class and each pair
    averages both directions. Between the mean (temperature -> inf) and the
    maximum (temperature -> 0) over pairs.
    """
    single, labels, rows_weights, mass, first, second = setup
    rows = logits[single]
    count = len(rows)
    difference = rows - rows[np.arange(count), labels][:, None]
    loss = np.logaddexp(0.0, difference)
    classes = logits.shape[1]
    directed = np.zeros((classes, classes))
    np.add.at(directed, labels, rows_weights[:, None] * loss)
    directed /= np.where(mass > 0, mass, 1.0)[:, None]
    pairs = 0.5 * (directed[first, second] + directed[second, first])
    peak = pairs.max()
    exponent = np.exp((pairs - peak) / temperature)
    value = peak + temperature * np.log(exponent.mean())
    if not derivative:
        return float(value), None
    share = exponent / exponent.sum()
    weight = np.zeros((classes, classes))
    np.add.at(weight, (first, second), 0.5 * share)
    np.add.at(weight, (second, first), 0.5 * share)
    rival = weight[labels] * (rows_weights / mass[labels])[:, None] * expit(difference)
    own = rival.sum(axis=1)
    rival[np.arange(count), labels] -= own
    gradient = np.zeros_like(logits)
    gradient[single] = rival
    return float(value), gradient


DEFAULT_OBJECTIVE = {
    "classification": 1.0,
    "separation": 0.05,
    "speaker_stability": 0.035,
    "condition_stability": 0.035,
    "paired_stability": 0.07,
    "regularization": 0.002,
    # Smooth maximum over class pairs of the pairwise ranking loss (weakest pair).
    "worst_pair": WORST_PAIR_WEIGHT,
}


def classifier_objective(matrix, target, weights, *, speakers=None, conditions=None, owners=None, objective=None):
    """Return a scalar and the exact reverse derivative through affine logits.

    All group penalties are contrasts within the training positives. Group
    identifiers are consumed here and are absent from the fitted decision rule.
    """
    coefficients = dict(DEFAULT_OBJECTIVE)
    if objective:
        unknown = set(objective) - coefficients.keys()
        if unknown:
            raise ValueError(f"unknown objective terms {sorted(unknown)}")
        coefficients.update(objective)
    if any(not np.isfinite(value) or value < 0 for value in coefficients.values()) or coefficients["classification"] <= 0:
        raise ValueError("objective weights must be nonnegative and classification must have positive weight")
    classes = target.shape[1]
    pos_weight = weights @ target
    neg_weight = weights @ (1.0 - target)
    normalized = weights[:, None] * (target / pos_weight + (1.0 - target) / neg_weight) / (2 * classes)
    signed = 2 * target - 1
    penalties = []
    for key, groups, parents in (("speaker_stability", speakers, None),
                                  ("condition_stability", conditions, None),
                                  ("paired_stability", conditions if owners is not None else None, owners)):
        if coefficients[key]:
            contrast = _group_contrasts(matrix, target, groups, weights, parents)
            if len(contrast):
                penalties.append((key, coefficients[key] / (len(contrast) * classes), contrast))
    n_features = matrix.shape[1]
    pair_setup = _worst_pair_setup(target, weights) if coefficients["worst_pair"] else None

    def evaluate(flat, *, breakdown=False, derivative=True):
        projection = flat[:n_features * classes].reshape(n_features, classes)
        bias = flat[n_features * classes:]
        logits = matrix @ projection + bias
        classification = coefficients["classification"] * np.sum(normalized * np.logaddexp(0.0, -signed * logits))
        gap = np.maximum(0.0, 1.0 - signed * logits)
        separation = coefficients["separation"] * np.sum(normalized * gap ** 2)
        regularization = coefficients["regularization"] * (np.sum(projection ** 2) + np.sum(bias ** 2))
        loss = classification + separation + regularization
        metrics = {"classification": float(classification), "separation": float(separation),
                   "regularization": float(regularization)}
        if pair_setup is not None:
            worst, d_worst = _worst_pair(logits, pair_setup, derivative=derivative and not breakdown)
            loss += coefficients["worst_pair"] * worst
            metrics["worst_pair"] = float(coefficients["worst_pair"] * worst)
        if derivative and not breakdown:
            d_logits = coefficients["classification"] * normalized * (expit(logits) - target)
            d_logits -= 2 * coefficients["separation"] * normalized * signed * gap
            if pair_setup is not None:
                d_logits += coefficients["worst_pair"] * d_worst
            d_weights = matrix.T @ d_logits + 2 * coefficients["regularization"] * projection
            d_bias = d_logits.sum(axis=0) + 2 * coefficients["regularization"] * bias
        for key, penalty, contrast in penalties:
            projected = contrast @ projection
            variation = penalty * np.sum(projected ** 2)
            loss += variation
            metrics[key] = float(variation)
            if derivative and not breakdown:
                d_weights += 2 * penalty * (contrast.T @ projected)
        if breakdown:
            return metrics
        if not derivative:
            return float(loss)
        return float(loss), np.concatenate((d_weights.ravel(), d_bias))

    return evaluate


def _random_pattern_fit(loss, initial, bound, max_iter, seed):
    """Bounded derivative-free control with two objective probes per step."""
    generator = np.random.default_rng(seed)
    point = initial.copy()
    value = loss(point, derivative=False)
    trace = [{"iteration": 0, "loss": value, "gradient_norm": None}]
    for iteration in range(1, max_iter + 1):
        radius = 0.6 / (np.sqrt(point.size) * iteration ** 0.25)
        direction = radius * generator.choice((-1, 1), size=point.shape)
        probes = [np.clip(point + offset, -bound, bound) for offset in (direction, -direction)]
        losses = [loss(probe, derivative=False) for probe in probes]
        best = int(np.argmin(losses))
        if losses[best] < value:
            point, value = probes[best], losses[best]
        trace.append({"iteration": iteration, "loss": value, "gradient_norm": None})
    return OptimizationResult(point, value, None, max_iter, 2 * max_iter + 1, "random-pattern", False, tuple(trace))


def fit_model(
    features,
    labels: Sequence[str | Iterable[str]],
    speakers=None,
    *,
    conditions=None,
    owners=None,
    weights=None,
    classes=None,
    thresholds=0.5,
    min_margin=0.0,
    objective=None,
    seed=0,
    strategy="hybrid",
    max_iter=80,
    coefficient_bound=8.0,
    decision="auto",
) -> FormulaModel:
    """Fit a deterministic, group-balanced decision rule on training outputs.

    ``decision="quadratic"`` adds one diagonal quadratic coefficient per output
    coordinate and class, fitted jointly with the affine part. The objective
    stays convex in the decision coefficients. ``"linear"`` keeps the
    historical affine rule; ``"auto"`` (default) chooses by output width.
    """
    matrix, shape, is_complex = _matrix(features)
    decision = resolve_decision(decision, matrix.shape[1], is_complex)
    names, target = _targets(labels, classes)
    if len(matrix) != len(target):
        raise ValueError("feature and target counts differ")
    sample_weights = _weighted_samples(len(matrix), weights, speakers)
    center = sample_weights @ matrix
    centered = matrix - center
    variance = sample_weights @ (centered ** 2)
    scale = np.sqrt(variance)
    numeric_floor = 16 * np.finfo(np.float64).eps * np.max(np.abs(matrix), axis=0)
    varying = scale > numeric_floor
    if not varying.any():
        raise ConstantFeatures("formula yields constant training features")
    scale[~varying] = 1.0
    matrix = centered / scale
    width = matrix.shape[1]
    if decision == "quadratic":
        # z*z - 1 has zero weighted mean for every varying coordinate, so the
        # bias keeps its meaning. Constant coordinates contribute nothing.
        squares = np.where(varying, matrix * matrix - 1.0, 0.0)
        matrix = np.concatenate((matrix, squares), axis=1)
    loss = classifier_objective(matrix, target, sample_weights, speakers=speakers,
                                conditions=conditions, owners=owners, objective=objective)
    features_count = matrix.shape[1]
    labels_count = len(names)
    initial = np.zeros((features_count + 1) * labels_count)
    if strategy == "random-pattern":
        optimizer = _random_pattern_fit(loss, initial, coefficient_bound, max_iter, seed)
    elif strategy in {"powell", "derivative-free"}:
        optimizer = optimize_coefficients(lambda point: loss(point, derivative=False), initial, strategy=strategy,
                                          bounds=(-coefficient_bound, coefficient_bound), max_iter=max_iter)
    else:
        optimizer = optimize_coefficients(loss, initial, gradient=True, strategy=strategy,
                                          bounds=(-coefficient_bound, coefficient_bound), max_iter=max_iter)
    coefficients = optimizer.coefficients
    diagnostics = optimizer.to_dict()
    del diagnostics["coefficients"]
    diagnostics["objective_terms"] = loss(coefficients, breakdown=True)
    diagnostics["seed"] = seed
    diagnostics["decision"] = decision
    threshold_array = np.broadcast_to(np.asarray(thresholds, dtype=np.float64), (labels_count,)).copy()
    projection = coefficients[:features_count * labels_count].reshape(features_count, labels_count)
    bias = coefficients[features_count * labels_count:].copy()
    quadratic = None
    if decision == "quadratic":
        projection, quadratic = projection[:width], projection[width:].copy()
        quadratic[~varying] = 0.0
        bias = bias - quadratic.sum(axis=0)
    return FormulaModel(names, center, scale, projection, bias, threshold_array, shape, is_complex,
                        float(min_margin), diagnostics, quadratic)


def _marginals(spectrum):
    spectrum = np.asarray(spectrum)
    if spectrum.ndim < 2 or any(length == 0 for length in spectrum.shape) or not np.isfinite(spectrum).all():
        raise ValueError("a finite spectrum with time and frequency axes is required")
    magnitude = np.abs(spectrum) if np.iscomplexobj(spectrum) else np.abs(spectrum.astype(np.float64, copy=False))
    peak = magnitude.max()
    power = (magnitude / peak) ** 2 if peak else np.zeros_like(magnitude, dtype=np.float64)
    time = power.sum(axis=tuple(range(1, power.ndim)), dtype=np.float64)
    frequency = power.sum(axis=(0, *range(2, power.ndim)), dtype=np.float64)
    return time, frequency, peak


def _axis(length, coordinates, name):
    positions = np.arange(length, dtype=np.float64) if coordinates is None else np.asarray(coordinates, dtype=np.float64)
    if positions.shape != (length,) or not np.isfinite(positions).all() or np.any(np.diff(positions) <= 0):
        raise ValueError(f"{name} coordinates must be finite and strictly increasing")
    span = positions[-1] - positions[0]
    return positions, (positions - positions[0]) / span if span else np.zeros(length), span


def _quantiles(mass, relative, knots):
    positive = mass > 0
    if not positive.any() or len(mass) == 1:
        return knots.copy()
    mass = mass[positive] / np.sum(mass[positive])
    cdf = np.cumsum(mass) - mass / 2
    quantiles = np.interp(knots, np.r_[0.0, cdf, 1.0], np.r_[0.0, relative[positive], 1.0])
    return 0.999 * quantiles + 0.001 * knots


@dataclass(frozen=True)
class AlignmentLaw:
    """Regularized monotone alignment with dynamic, observation-only coefficients.

    The complex FFT and its original axes remain in the caller's ownership. This
    object estimates complementary time and frequency coordinates plus optional
    amplitude/phase compensation. Its input can be a causal prefix or history.
    """

    knots: tuple[float, ...]
    time_reference: tuple[float, ...]
    frequency_reference: tuple[float, ...]
    amplitude_reference: float
    strength: float = 0.35
    amplitude_strength: float = 0.25
    phase_strength: float = 0.25
    diagnostics: dict | None = None

    def __post_init__(self):
        for name in ("knots", "time_reference", "frequency_reference"):
            axis = tuple(float(value) for value in getattr(self, name))
            if (len(axis) != len(self.knots) or len(axis) < 2 or not np.isfinite(axis).all()
                    or axis[0] != 0.0 or axis[-1] != 1.0 or np.any(np.diff(axis) <= 0)):
                raise ValueError(f"invalid alignment {name}")
            object.__setattr__(self, name, axis)
        if self.amplitude_reference <= 0 or not np.isfinite(self.amplitude_reference):
            raise ValueError("invalid amplitude reference")
        if any(not 0 <= weight < 1 for weight in (self.strength, self.amplitude_strength, self.phase_strength)):
            raise ValueError("alignment strengths must lie in [0, 1)")

    def coordinates(self, spectrum, *, frequencies=None, positions=None) -> dict:
        time_mass, freq_mass, peak = _marginals(spectrum)
        times, time_relative, time_span = _axis(len(time_mass), positions, "time")
        freqs, freq_relative, freq_span = _axis(len(freq_mass), frequencies, "frequency")
        knots = np.asarray(self.knots)
        observed_time = _quantiles(time_mass, time_relative, knots)
        observed_freq = _quantiles(freq_mass, freq_relative, knots)
        if peak == 0.0:
            adjusted_times, adjusted_freqs = times.copy(), freqs.copy()
        else:
            adjusted_times = (1 - self.strength) * times + self.strength * (times[0] + time_span * np.interp(time_relative, observed_time, self.time_reference))
            adjusted_freqs = (1 - self.strength) * freqs + self.strength * (freqs[0] + freq_span * np.interp(freq_relative, observed_freq, self.frequency_reference))
        return {"time": adjusted_times, "frequency": adjusted_freqs,
                "time_knots": observed_time, "frequency_knots": observed_freq}

    def compensate(self, spectrum, *, frequencies=None, positions=None) -> dict:
        spectrum = np.asarray(spectrum)
        result = self.coordinates(spectrum, frequencies=frequencies, positions=positions)
        positions, _, _ = _axis(spectrum.shape[0], positions, "time")
        peak = np.abs(spectrum).max()
        if peak and self.amplitude_strength:
            log_gain = self.amplitude_strength * (np.log(self.amplitude_reference) - np.log(peak))
            gain = float(np.exp(np.clip(log_gain, -np.log(16.0), np.log(16.0))))
        else:
            gain = 1.0
        phase_drift = np.zeros(spectrum.shape[1:])
        phase = np.zeros(spectrum.shape, dtype=np.float64)
        if self.phase_strength and np.iscomplexobj(spectrum) and len(positions) > 1 and peak > 0:
            scaled = spectrum / peak
            products = scaled[1:] * scaled[:-1].conj()
            if frequencies is not None:
                interval_shape = (-1,) + (1,) * (spectrum.ndim - 1)
                frequency_shape = (1, -1) + (1,) * (spectrum.ndim - 2)
                carrier = 2 * np.pi * np.diff(positions).reshape(interval_shape) * np.asarray(frequencies).reshape(frequency_shape)
                products *= np.exp(-1j * carrier)
            phase_drift = np.angle(products.sum(axis=0)) / np.mean(np.diff(positions))
            time_shape = (-1,) + (1,) * (spectrum.ndim - 1)
            phase = self.phase_strength * (positions - positions[0]).reshape(time_shape) * phase_drift
        compensated = spectrum * gain
        if np.iscomplexobj(spectrum):
            compensated = compensated * np.exp(-1j * phase)
        if not np.isfinite(compensated).all():
            raise FloatingPointError("nonfinite compensated spectrum")
        result.update(complex=compensated, amplitude_gain=gain, phase_drift=phase_drift)
        return result

    def transform(self, values, *, layout=None, frequencies=None, positions=None):
        """Apply the law separately to each batched causal observation.

        Supported logical layouts are scalar, frequency vector, time vector,
        and time by frequency matrix. The leading batch is never an axis of
        alignment. The result is a research view on the original nominal grid.
        """
        values = np.asarray(values)
        defaults = {1: "scalar", 2: "frequency", 3: "time-frequency"}
        if layout is None:
            layout = defaults.get(values.ndim)
        dimensions = {"scalar": 1, "frequency": 2, "time": 2, "time-frequency": 3}
        if layout not in dimensions or values.ndim != dimensions[layout]:
            raise ValueError("unsupported alignment feature layout")
        if not len(values):
            return values.copy()
        if layout == "scalar":
            shaped = values[:, None, None]
        elif layout == "frequency":
            shaped = values[:, None, :]
        elif layout == "time":
            shaped = values[:, :, None]
        else:
            shaped = values
        t = _axis(shaped.shape[1], positions, "time")[0]
        f = _axis(shaped.shape[2], frequencies, "frequency")[0]
        result = np.empty(shaped.shape, dtype=np.result_type(values.dtype, np.float64))
        for index, spectrum in enumerate(shaped):
            aligned = self.compensate(spectrum, frequencies=frequencies, positions=positions)
            coefficients = aligned["complex"]
            if len(f) > 1:
                coefficients = np.apply_along_axis(lambda row: np.interp(f, aligned["frequency"], row), 1, coefficients)
            if len(t) > 1:
                coefficients = np.apply_along_axis(lambda col: np.interp(t, aligned["time"], col), 0, coefficients)
            result[index] = coefficients
        return result.reshape(values.shape)

    def to_dict(self):
        return {"knots": list(self.knots), "time_reference": list(self.time_reference),
                "frequency_reference": list(self.frequency_reference), "amplitude_reference": self.amplitude_reference,
                "strength": self.strength, "amplitude_strength": self.amplitude_strength,
                "phase_strength": self.phase_strength, "diagnostics": self.diagnostics}

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


def fit_alignment(
    spectra,
    groups=None,
    *,
    weights=None,
    frequencies=None,
    positions=None,
    knot_count=9,
    regularization=0.25,
    strength=0.35,
    amplitude_strength=0.25,
    phase_strength=0.25,
) -> AlignmentLaw:
    """Fit reference axes on training spectra with equal total weight per group.

    Pass per-recording physical frequencies and time positions where available.
    Each warped axis remains a strictly monotone mapping regarding the input
    axis. Labels are unnecessary for fitting and never passed to compensation.
    """
    spectra = list(spectra)
    if not spectra or knot_count < 3 or regularization < 0 or not np.isfinite(regularization):
        raise ValueError("alignment needs training spectra, at least three knots and finite regularization")
    count = len(spectra)
    importance = _weighted_samples(count, weights, groups)
    axes = []
    for coordinates in (positions, frequencies):
        coordinates = [None] * count if coordinates is None else list(coordinates)
        if len(coordinates) != count:
            raise ValueError("axis metadata must correspond to each spectrum")
        axes.append(coordinates)
    knots = np.linspace(0.0, 1.0, knot_count)
    time_quantiles, frequency_quantiles, peaks = [], [], []
    for spectrum, time_coordinates, freq_coordinates in zip(spectra, *axes):
        time_mass, frequency_mass, peak = _marginals(spectrum)
        _, time_axis, _ = _axis(len(time_mass), time_coordinates, "time")
        _, frequency_axis, _ = _axis(len(frequency_mass), freq_coordinates, "frequency")
        time_quantiles.append(_quantiles(time_mass, time_axis, knots))
        frequency_quantiles.append(_quantiles(frequency_mass, frequency_axis, knots))
        peaks.append(peak)

    def fit_reference(observations):
        matrix = np.asarray(observations)[:, 1:-1]
        anchor = knots[1:-1]

        def loss(reference):
            deviations = reference - matrix
            drift = reference - anchor
            value = importance @ np.sum(deviations ** 2, axis=1) + regularization * np.sum(drift ** 2)
            gradient = 2 * (importance @ deviations + regularization * drift)
            return value, gradient

        fit = optimize_coefficients(loss, anchor, gradient=True, bounds=(0.0, 1.0),
                                    strategy="gradient", max_iter=40, tolerance=1e-12)
        return tuple(np.r_[0.0, fit.coefficients, 1.0]), fit.to_dict()

    time_ref, time_fit = fit_reference(time_quantiles)
    freq_ref, freq_fit = fit_reference(frequency_quantiles)
    peaks = np.asarray(peaks)
    nonzero = peaks > 0
    amplitude = float(np.exp(importance[nonzero] @ np.log(peaks[nonzero]) / importance[nonzero].sum())) if nonzero.any() else 1.0
    diagnostics = {"observations": count, "regularization": regularization, "time_fit": time_fit, "frequency_fit": freq_fit}
    return AlignmentLaw(tuple(knots), time_ref, freq_ref, amplitude, strength, amplitude_strength, phase_strength, diagnostics)


def _node_paths(node, prefix=()):
    yield prefix, node
    for index, child in enumerate(node.args):
        yield from _node_paths(child, (*prefix, index))


def _replace(node, path, replacement):
    if not path:
        return replacement
    index, *rest = path
    args = list(node.args)
    args[index] = _replace(args[index], rest, replacement)
    return type(node)(node.op, tuple(args), node.value)


def _node_key(node):
    import json

    return json.dumps(node.to_dict(), sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _canonical(node):
    from .ast import COMMUTATIVE, Node

    if not node.args:
        return node
    args = tuple(_canonical(child) for child in node.args)
    if node.op in COMMUTATIVE:
        args = tuple(sorted(args, key=_node_key))
    return Node(node.op, args, node.value)


class Evolution:
    """Checkpointable mutation and recombination with a curated parent reservoir.

    ``observe`` consumes both weak and strong outcomes. A fixed-size elite set
    guides optimization, while a separately sampled reservoir retains weak or
    unevaluated structures. The experiment journal is the complete archive.
    """

    def __init__(self, seed=0, *, reservoir_size=128, elite_size=32):
        if reservoir_size < 1 or elite_size < 1:
            raise ValueError("evolutionary parent capacities must be positive")
        self.seed = seed
        self.reservoir_size = reservoir_size
        self.elite_size = elite_size
        self.rng = np.random.Generator(np.random.PCG64(seed))
        self.reservoir = []
        self.elite = []
        self.observations = 0
        self.proposals = 0

    def observe(self, node, score=None):
        node = _canonical(node)
        if score is not None:
            score = float(score)
            if not np.isfinite(score):
                raise ValueError("evolutionary scores must be finite or absent")
        record = (node, score)
        self.observations += 1
        if len(self.reservoir) < self.reservoir_size:
            self.reservoir.append(record)
        else:
            index = int(self.rng.integers(self.observations))
            if index < self.reservoir_size:
                self.reservoir[index] = record
        if score is not None:
            self.elite = [item for item in self.elite if item[0] != node]
            self.elite.append(record)
            self.elite.sort(key=lambda item: (-item[1], _node_key(item[0])))
            del self.elite[self.elite_size:]

    def _choice(self, items):
        return items[int(self.rng.integers(len(items)))]

    def _parent(self):
        if self.elite and self.rng.random() < 0.65:
            return self._choice(self.elite)[0]
        return self._choice(self.reservoir)[0]

    def propose(self, terminals, operators, max_depth, mode="adaptive", *, specs=None,
                max_components=None, max_nodes=None, exclude=None, attempts=256):
        from .ast import FormulaError, OPERATORS, Node, infer, leaf

        terminals = tuple(leaf(value) if isinstance(value, str) else value for value in terminals)
        operators = tuple(dict.fromkeys((op, None) if isinstance(op, str) else tuple(op) for op in operators))
        if not terminals or max_depth < 0 or mode not in {"adaptive", "free", "evolutionary"} or attempts < 1:
            raise ValueError("invalid evolutionary search configuration")
        if any(len(entry) != 2 or entry[0] not in OPERATORS for entry in operators):
            raise ValueError("unknown evolutionary operator")

        def generate(depth):
            if depth <= 0 or not operators or self.rng.random() < 0.35:
                return self._choice(terminals)
            operator, value = self._choice(operators)
            args = tuple(generate(depth - 1) for _ in range(OPERATORS[operator]))
            return Node(operator, args, value)

        def mutate(parent):
            path, target = self._choice(tuple(_node_paths(parent)))
            remaining = max_depth - len(path)
            operator_by_arity = tuple(entry for entry in operators if OPERATORS[entry[0]] == len(target.args))
            variant = int(self.rng.integers(5))
            if variant == 0:
                replacement = generate(remaining)
            elif variant == 1:
                replacement = self._choice(tuple(_node_paths(self._parent())))[1]
            elif variant == 2 and operator_by_arity:
                operator, value = self._choice(operator_by_arity)
                replacement = Node(operator, target.args, value)
            elif variant == 3 and operators and remaining > 0:
                operator, value = self._choice(operators)
                args = [self._choice(terminals) for _ in range(OPERATORS[operator])]
                args[int(self.rng.integers(len(args)))] = target
                replacement = Node(operator, tuple(args), value)
            else:
                replacement = self._choice(target.args) if target.args else self._choice(terminals)
            return _replace(parent, path, replacement)

        for _ in range(attempts):
            if mode != "free" and self.reservoir and self.rng.random() < 0.8:
                candidate = mutate(self._parent())
            else:
                candidate = generate(max_depth)
            candidate = _canonical(candidate)
            paths = tuple(_node_paths(candidate))
            inputs = candidate.inputs()
            if not inputs or max(len(path) for path, _ in paths) > max_depth:
                continue
            if max_components is not None and sum(item.op == "input" for _, item in paths) > max_components:
                continue
            if max_nodes is not None and len(paths) > max_nodes:
                continue
            if specs is not None:
                parameter_count = max((value.value + 1 for _, value in paths if value.op == "param"), default=0)
                try:
                    infer(candidate, specs, parameter_count)
                except FormulaError:
                    continue
            if exclude is None or not exclude(candidate):
                self.proposals += 1
                return candidate
        raise FormulaError("no eligible adaptive formula found within proposal budget")

    def to_dict(self):
        return {
            "seed": self.seed, "reservoir_size": self.reservoir_size, "elite_size": self.elite_size,
            "rng_state": self.rng.bit_generator.state, "observations": self.observations, "proposals": self.proposals,
            "reservoir": [[node.to_dict(), score] for node, score in self.reservoir],
            "elite": [[node.to_dict(), score] for node, score in self.elite],
        }

    @classmethod
    def from_dict(cls, state):
        from .ast import Node

        evolution = cls(state["seed"], reservoir_size=state["reservoir_size"], elite_size=state["elite_size"])
        evolution.rng.bit_generator.state = state["rng_state"]
        evolution.observations = state["observations"]
        evolution.proposals = state["proposals"]
        evolution.reservoir = [(Node.from_dict(node), score) for node, score in state["reservoir"]]
        evolution.elite = [(Node.from_dict(node), score) for node, score in state["elite"]]
        return evolution


@dataclass(frozen=True)
class FormulaParameterFit:
    coefficients: np.ndarray
    model: FormulaModel
    optimizer: OptimizationResult


def fit_formula_parameters(
    node,
    inputs,
    labels,
    speakers=None,
    *,
    specs=None,
    initial=None,
    conditions=None,
    owners=None,
    weights=None,
    classes=None,
    objective=None,
    strategy="hybrid",
    parameter_bound=4.0,
    parameter_regularization=1e-3,
    max_iter=25,
    model_max_iter=80,
    decision="auto",
) -> FormulaParameterFit:
    """Fit coefficients embedded in an AST, then recalibrate its decision rule.

    Alternating fitting freezes the baseline decision rule for the AST step so
    its derivative is exact. Then it refits the rule on the new formula outputs.
    Validation and test observations never enter these two steps.
    """
    from . import ast

    parameter_count = max((part.value + 1 for _, part in _node_paths(node) if part.op == "param"), default=0)
    if not parameter_count:
        raise ValueError("parameterized fitting requires at least one AST parameter")
    start = np.ones(parameter_count) if initial is None else np.asarray(initial, dtype=np.float64)
    if start.shape != (parameter_count,) or not np.isfinite(start).all():
        raise ValueError("invalid starting AST parameters")
    if parameter_bound <= 0 or parameter_regularization < 0 or not np.isfinite([parameter_bound, parameter_regularization]).all():
        raise ValueError("invalid parameter bounds or regularization")
    if np.max(np.abs(start)) > parameter_bound:
        raise ValueError("starting AST parameters lie outside the configured bounds")
    baseline = ast.evaluate(node, inputs, start, specs=specs)
    model_options = dict(conditions=conditions, owners=owners, weights=weights, classes=classes,
                         objective=objective, max_iter=model_max_iter, decision=decision)
    labels = list(labels)
    model = fit_model(baseline, labels, speakers, **model_options)
    _, target = _targets(labels, model.labels)
    sample_weights = _weighted_samples(len(target), weights, speakers)
    pos_weight = sample_weights @ target
    neg_weight = sample_weights @ (1.0 - target)
    normalized = sample_weights[:, None] * (target / pos_weight + (1.0 - target) / neg_weight) / (2 * len(model.labels))
    signed = 2 * target - 1
    penalties = dict(DEFAULT_OBJECTIVE)
    penalties.update(objective or {})

    def objective_on_logits(logits, derivative=None):
        classification = penalties["classification"] * np.sum(normalized * np.logaddexp(0.0, -signed * logits))
        gap = np.maximum(0.0, 1.0 - signed * logits)
        loss = classification + penalties["separation"] * np.sum(normalized * gap ** 2)
        gradient = np.zeros(parameter_count)
        if derivative is not None:
            chain = penalties["classification"] * normalized * (expit(logits) - target)
            chain -= 2 * penalties["separation"] * normalized * signed * gap
            gradient = np.einsum("nc,ncp->p", chain, derivative)
        for name, groups, parents in (("speaker_stability", speakers, None),
                                       ("condition_stability", conditions, None),
                                       ("paired_stability", conditions if owners is not None else None, owners)):
            if not penalties[name] or groups is None:
                continue
            contrast = _group_contrasts(logits, target, groups, sample_weights, parents)
            if contrast.size == 0:
                continue
            factor = penalties[name] / contrast.size
            loss += factor * np.sum(contrast ** 2)
            if derivative is not None:
                jac = _group_contrasts(derivative.reshape(len(logits), -1), target, groups, sample_weights, parents)
                gradient += 2 * factor * np.einsum("nc,ncp->p", contrast, jac.reshape(*contrast.shape, parameter_count))
        return loss, gradient

    analytic = strategy not in {"powell", "derivative-free"}
    if analytic:
        try:
            ast.value_and_grad(node, inputs, start, specs=specs)
        except (AttributeError, ast.FormulaError, NotImplementedError):
            if strategy != "hybrid":
                raise
            analytic = False

    def value_at(parameters):
        change = parameters - start
        regularization = parameter_regularization * np.dot(change, change)
        penalty_gradient = 2 * parameter_regularization * change
        try:
            if analytic:
                values, jacobian = ast.value_and_grad(node, inputs, parameters, specs=specs)
            else:
                values = ast.evaluate(node, inputs, parameters, specs=specs)
            matrix, _, _ = _matrix(values, model.feature_shape, model.complex_features)
        except (ast.FormulaError, FloatingPointError):
            return (1e6 + regularization, penalty_gradient) if analytic else 1e6 + regularization
        logits = model.logits(values)
        derivative = None
        if analytic:
            jacobian = jacobian.reshape(len(target), -1, parameter_count)
            if model.complex_features:
                jacobian = np.concatenate((jacobian.real, jacobian.imag), axis=1)
            normalized = (matrix - model.center) / model.scale
            # d logit / d z = W + 2 z Q  (per observation for the quadratic part)
            local = model.weights[None] if model.quadratic is None else (
                model.weights[None] + 2 * normalized[:, :, None] * model.quadratic[None])
            derivative = np.einsum("nfp,nfc->ncp", jacobian / model.scale[None, :, None],
                                   np.broadcast_to(local, (len(target), *model.weights.shape)), optimize=True)
        loss, gradient = objective_on_logits(logits, derivative)
        return (loss + regularization, gradient + penalty_gradient) if analytic else loss + regularization

    result = optimize_coefficients(value_at, start, gradient=True if analytic else None,
                                   bounds=(-parameter_bound, parameter_bound), strategy=strategy, max_iter=max_iter)
    values = ast.evaluate(node, inputs, result.coefficients, specs=specs)
    updated = fit_model(values, labels, speakers, **model_options)
    return FormulaParameterFit(result.coefficients, updated, result)
