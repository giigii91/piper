"""Sparse symbolic regression of a frozen teacher's decision scores."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import chain, islice
from typing import Any, Mapping, Sequence

import numpy as np
from scipy.special import expit, logit

from .ast import FormulaError, Node, Spec, evaluate_many, infer, leaf
from .enumerate import FormulaSpace
from .recognize import DecisionRule


DEFAULT_OPERATORS = ("add", "sub", "mul", "sdiv", "square", "sin", "cos", "phase_difference")
DISTILLATION_VERSION = 1


def _scores(value, name):
    scores = np.asarray(value, dtype=np.float64)
    if scores.ndim != 2 or not scores.shape[0] or not scores.shape[1]:
        raise ValueError(f"{name} must be an observation-by-class matrix")
    if not np.all(np.isfinite(scores)) or np.any((scores < 0) | (scores > 1)):
        raise ValueError(f"{name} must contain finite probabilities")
    return scores


def _weights(value, count):
    if value is None:
        return np.full(count, 1 / count, dtype=np.float64)
    weights = np.asarray(value, dtype=np.float64)
    if weights.shape != (count,) or np.any(weights < 0) or not np.isfinite(weights).all():
        raise ValueError("Observation weights must be finite and nonnegative")
    largest = weights.max()
    if largest <= 0:
        raise ValueError("Observation weights need positive total mass")
    weights = weights / largest
    return weights / weights.sum()


def _logits(scores):
    boundary = np.finfo(np.float64).eps
    return logit(np.clip(scores, boundary, 1 - boundary))


def _projection(terms):
    if len(terms) == 1:
        return terms[0]
    middle = len(terms) // 2
    return Node("concat", (_projection(terms[:middle]), _projection(terms[middle:])))


@dataclass(frozen=True)
class DistillationResult:
    terms: tuple[Node, ...]
    center: np.ndarray
    scale: np.ndarray
    weights: np.ndarray
    bias: np.ndarray
    diagnostics: Mapping[str, Any]
    archive: tuple[Mapping[str, Any], ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "terms", tuple(self.terms))
        for field in ("center", "scale", "weights", "bias"):
            value = np.asarray(getattr(self, field), dtype=np.float64).copy()
            if not np.isfinite(value).all():
                raise ValueError("Student coefficients must be finite")
            value.flags.writeable = False
            object.__setattr__(self, field, value)
        width = len(self.terms)
        if self.bias.ndim != 1 or self.bias.size == 0:
            raise ValueError("The student needs at least one output")
        if self.center.shape != (width,) or self.scale.shape != (width,) or self.weights.shape != (width, self.bias.size):
            raise ValueError("Symbolic terms and student coefficients differ in size")
        if np.any(self.scale <= 0) or any(not node.inputs() for node in self.terms):
            raise ValueError("Invalid scale or constant-only symbolic term")

    @property
    def expression(self) -> Node | None:
        return _projection(self.terms) if self.terms else None

    @property
    def dependencies(self) -> frozenset[str]:
        return frozenset().union(*(term.inputs() for term in self.terms))

    def predict_logits(self, inputs, specs, observations=None):
        """Apply the extracted formulas and coefficients without the teacher."""
        if observations is None:
            counts = {np.asarray(inputs[name]).shape[0] for name in self.dependencies
                      if np.asarray(inputs[name]).ndim == 1 + len(specs[name].shape)}
            if len(counts) != 1:
                raise ValueError("Provide the number of observations for a broadcast-only batch")
            observations = next(iter(counts))
        if not self.terms:
            return np.broadcast_to(self.bias, (observations, self.bias.size)).copy()
        values = evaluate_many(self.terms, inputs, specs, observations)
        for value in values:
            if isinstance(value, FormulaError):
                raise value
        matrix = np.column_stack(values)
        if matrix.shape != (observations, len(self.terms)) or np.iscomplexobj(matrix):
            raise FormulaError("A student term must produce one real value per observation")
        logits = ((matrix - self.center) / self.scale) @ self.weights + self.bias
        if not np.all(np.isfinite(logits)):
            raise FormulaError("Nonfinite student logits")
        return logits

    def predict_scores(self, inputs, specs, observations=None):
        return expit(self.predict_logits(inputs, specs, observations))

    def fidelity(self, inputs, specs, teacher_scores, weights=None, *, thresholds=None):
        """Compare a frozen student to same-position teacher scores on any split."""
        teacher = _scores(teacher_scores, "Teacher scores")
        if teacher.shape[1] != self.bias.size:
            raise ValueError("The teacher output size differs from the student")
        logits = self.predict_logits(inputs, specs, len(teacher))
        return _fidelity(teacher, logits, _weights(weights, len(teacher)), thresholds)

    def to_decision_rule(self, labels, thresholds=None, min_margin=0.0, *, background_labels=()) -> DecisionRule:
        if not self.terms:
            raise ValueError("The student did not recover a nonconstant symbolic formula")
        labels = tuple(labels)
        if thresholds is None:
            thresholds = np.full(len(labels), 0.5)
        shape = () if len(self.terms) == 1 else (len(self.terms),)
        return DecisionRule(labels, self.center, self.scale, self.weights, self.bias, thresholds,
                            feature_shape=shape, min_margin=min_margin, background_labels=tuple(background_labels))

    def to_dict(self, *, include_archive=True):
        return {
            "version": DISTILLATION_VERSION,
            "terms": [term.to_dict() for term in self.terms],
            "expression": None if self.expression is None else self.expression.to_dict(),
            "dependencies": sorted(self.dependencies),
            "center": self.center.tolist(),
            "scale": self.scale.tolist(),
            "weights": self.weights.tolist(),
            "bias": self.bias.tolist(),
            "diagnostics": dict(self.diagnostics),
            **({"archive": list(self.archive)} if include_archive else {}),
        }

    @classmethod
    def from_dict(cls, data):
        if data.get("version") != DISTILLATION_VERSION:
            raise ValueError("Unsupported symbolic student version")
        terms = tuple(Node.from_dict(item) for item in data["terms"])
        bias = np.asarray(data["bias"])
        weights = np.asarray(data["weights"])
        if not terms and weights.shape == (0,):
            weights = weights.reshape((0, bias.size))
        result = cls(terms, data["center"], data["scale"], weights, bias,
                     data["diagnostics"], tuple(data.get("archive", ())))
        expression = None if result.expression is None else result.expression.to_dict()
        if data.get("expression", expression) != expression:
            raise ValueError("Serialized student expression disagrees with its terms")
        if data.get("dependencies", sorted(result.dependencies)) != sorted(result.dependencies):
            raise ValueError("Serialized student dependencies disagree with its terms")
        return result


def _fidelity(teacher, student_logits, weights, thresholds=None):
    if thresholds is None:
        thresholds = 0.5
    else:
        thresholds = np.asarray(thresholds, dtype=np.float64)
        if thresholds.shape != (teacher.shape[1],) or np.any((thresholds < 0) | (thresholds > 1)) or not np.isfinite(thresholds).all():
            raise ValueError("Thresholds must be one finite probability per output")
    student = expit(student_logits)
    delta = student - teacher
    teacher_maxima = teacher == teacher.max(axis=1, keepdims=True)
    student_maxima = student == student.max(axis=1, keepdims=True)
    return {
        "observations": len(teacher),
        "probability_rmse": float(np.sqrt(weights @ np.mean(delta ** 2, axis=1))),
        "logit_rmse": float(np.sqrt(weights @ np.mean((student_logits - _logits(teacher)) ** 2, axis=1))),
        "probability_max_abs_error": float(np.max(np.abs(delta))),
        "top_label_agreement": float(weights @ (student.argmax(axis=1) == teacher.argmax(axis=1))),
        "teacher_argmax_ties": int(np.count_nonzero(teacher_maxima.sum(axis=1) > 1)),
        "student_argmax_ties": int(np.count_nonzero(student_maxima.sum(axis=1) > 1)),
        "threshold_labelset_agreement": float(weights @ np.all((student >= 0.5) == (teacher >= 0.5), axis=1)),
    }


def _normalize(value, weights, sqrt_weights):
    peak = float(np.max(np.abs(value)))
    if not peak:
        return None
    scaled = value / peak
    center = float(weights @ scaled)
    centered = scaled - center
    scale = float(np.linalg.norm(sqrt_weights * centered))
    if not np.isfinite(scale) or scale <= 16 * np.finfo(np.float64).eps or not scale * peak > 0:
        return None
    return sqrt_weights * (centered / scale), center * peak, scale * peak


def _fit_sparse(library, target, *, max_terms, ridge, min_gain):
    residual = target.copy()
    baseline_loss = float(np.sum(residual ** 2))
    loss = baseline_loss
    max_terms = min(max_terms, library.shape[1])
    basis = np.empty((len(target), max_terms))
    available = np.ones(library.shape[1], dtype=bool)
    norms = np.einsum("ni,ni->i", library, library)
    selected: list[int] = []
    coefficients = np.empty((0, target.shape[1]))
    trace = [loss]
    for step in range(max_terms):
        contrast = library.T @ residual
        gains = np.sum(contrast * contrast, axis=1) / (np.maximum(norms, 1e-12) + ridge)
        gains[~available | (norms <= 1e-10)] = -1
        index = int(np.argmax(gains))
        if gains[index] <= min_gain * max(baseline_loss, 1e-12):
            break
        indices = [*selected, index]
        design = library[:, indices]
        glm = design.T @ design + ridge * np.eye(len(indices))
        trial = np.linalg.solve(glm, design.T @ target)
        trial_residual = target - design @ trial
        trial_loss = float(np.sum(trial_residual ** 2))
        if loss - trial_loss <= min_gain * max(baseline_loss, 1e-12):
            break
        direction = library[:, index].copy()
        if step:
            previous = basis[:, :step]
            direction -= previous @ (previous.T @ direction)
        direction /= np.linalg.norm(direction)
        basis[:, step] = direction
        norms -= (direction @ library) ** 2
        available[index] = False
        selected = indices
        coefficients = trial
        residual = trial_residual
        loss = trial_loss
        trace.append(loss)
    return selected, coefficients, trace


def distill_teacher(
    train_inputs: Mapping[str, Any],
    train_scores,
    val_inputs: Mapping[str, Any],
    val_scores,
    specs: Mapping[str, Spec],
    *,
    operators: Sequence = DEFAULT_OPERATORS,
    terminals: Sequence[Node] | None = None,
    proposals: Sequence[Node] = (),
    max_depth: int = 3,
    max_nodes: int = 7,
    max_components: int = 4,
    max_candidates: int = 2048,
    max_terms: int = 4,
    ridge: float = 1e-8,
    min_gain: float = 1e-9,
    train_weights=None,
    val_weights=None,
    max_library_bytes: int = 128 * 1024 ** 2,
) -> DistillationResult:
    """Search TRAIN for a sparse AST dictionary that matches frozen scores.

    The finite search visits proposals first and then an ordered prefix of
    the configured grammar. All observed nonconstant real scalar terms stay
    eligible until fitting completes. Validation scores are used only for the
    final fidelity measurement.
    """
    if min(max_candidates, max_terms, max_library_bytes) < 1:
        raise ValueError("Distillation budgets must be positive")
    if min(ridge, min_gain) < 0 or not np.isfinite([ridge, min_gain]).all():
        raise ValueError("Invalid regularization or improvement threshold")
    train = _scores(train_scores, "TRAIN scores")
    validation = _scores(val_scores, "VALIDATION scores")
    if train.shape[1] != validation.shape[1]:
        raise ValueError("The teacher output size differs between splits")
    weights = _weights(train_weights, len(train))
    validation_weights = _weights(val_weights, len(validation))
    sqrt_weights = np.sqrt(weights)
    target = _logits(train)
    bias = weights @ target
    centered_target = sqrt_weights[:, None] * (target - bias)
    peak_target = max(1.0, float(np.max(np.abs(target))))
    constant_teacher = bool(np.max(np.abs(centered_target)) <= 16 * np.finfo(np.float64).eps * peak_target)
    grammar = FormulaSpace(
        [leaf(name) for name in specs] if terminals is None else terminals,
        operators,
        max_depth,
        max_nodes,
        max_components,
        specs,
    )
    possible = 0 if constant_teacher else min(max_candidates, grammar.size + len(proposals))
    capacity = min(possible, max_library_bytes // (8 * len(train)))
    if possible and capacity == 0:
        raise MemoryError("The symbolic dictionary budget cannot hold one TRAIN column")
    library = np.empty((len(train), capacity), dtype=np.float64, order="F")
    archive: list[dict[str, Any]] = []
    terms: list[Node] = []
    locations: list[tuple[float, float]] = []
    term_entries: list[dict[str, Any]] = []
    seen_nodes: set[Node] = set()
    seen_ranks: set[int] = set()

    def candidates():
        for node in chain(proposals, grammar):
            if node in seen_nodes:
                continue
            try:
                rank = grammar.rank(node)
            except ValueError:
                rank = None
            if rank is not None and rank in seen_ranks:
                continue
            seen_nodes.add(node)
            if rank is not None:
                seen_ranks.add(rank)
            yield node, rank

    stream = iter(candidates())
    while len(archive) < possible and len(terms) < capacity:
        remaining_attempts = possible - len(archive)
        remaining_columns = capacity - len(terms)
        batch = list(islice(stream, min(remaining_attempts, remaining_columns, 32)))
        if not batch:
            break
        review = []
        for term, rank in batch:
            entry = {"expression": str(term), "ast": term.to_dict(), "finite_index": rank}
            archive.append(entry)
            try:
                candidate = infer(term, specs, max_bytes=max_library_bytes, causal=True)
                if candidate.shape or candidate.kind != "real" or not term.inputs():
                    raise FormulaError("The student dictionary uses real scalar signal terms")
            except FormulaError as exc:
                entry.update(status="rejected", reason=str(exc))
                continue
            review.append((term, entry))
        outputs = evaluate_many([term for term, _ in review], train_inputs, specs, len(train),
                                max_workspace_bytes=max_library_bytes)
        for (term, entry), value in zip(review, outputs):
            if isinstance(value, FormulaError):
                entry.update(status="rejected", reason=str(value))
                continue
            normalized = _normalize(np.asarray(value, dtype=np.float64), weights, sqrt_weights)
            if normalized is None:
                entry.update(status="rejected", reason="constant on TRAIN at Float64 precision")
                continue
            library[:, len(terms)], center, scale = normalized
            terms.append(term)
            locations.append((center, scale))
            term_entries.append(entry)
            entry["status"] = "eligible"

    selected, coefficients, trace = _fit_sparse(
        library[:, :len(terms)], centered_target, max_terms=max_terms, ridge=ridge, min_gain=min_gain,
    )
    for index in selected:
        term_entries[index]["status"] = "selected"
    center = np.array([locations[index][0] for index in selected])
    scale = np.array([locations[index][1] for index in selected])
    diagnostics = {
        "status": "symbolic_student" if selected else "no_symbolic_student",
        "reason": (
            None if selected else "constant_teacher_scores" if constant_teacher
            else "no_nonconstant_candidates" if not terms else "no_training_improvement"
        ),
        "training_objective": "weighted_teacher_logit_squared_error",
        "selection_split": "train",
        "search": {
            "finite_domain_size": grammar.size,
            "finite_domain_visited": len(seen_ranks),
            "finite_domain_unvisited": grammar.size - len(seen_ranks),
            "attempted": len(archive),
            "eligible": len(terms),
            "selected": len(selected),
            "candidate_budget": max_candidates,
            "library_bytes": library.nbytes,
            "memory_limited": capacity < possible and len(terms) == capacity and len(archive) < possible,
        },
        "training_squared_error_trace": trace,
        "teacher_fidelity": {},
    }
    result = DistillationResult(tuple(terms[index] for index in selected), center, scale,
                                coefficients, bias, diagnostics, tuple(archive))
    for split, inputs, scores, split_weights in (
        ("train", train_inputs, train, weights), ("validation", val_inputs, validation, validation_weights),
    ):
        try:
            logits = result.predict_logits(inputs, specs, len(scores))
        except FormulaError as exc:
            diagnostics["teacher_fidelity"][split] = {"observations": len(scores), "error": str(exc)}
        else:
            diagnostics["teacher_fidelity"][split] = _fidelity(scores, logits, split_weights)
    return result
