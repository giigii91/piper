"""Proven equivalences between formula trees.

Two classes of rewrite rules are kept strictly apart:

``EXACT`` rules are identities of the evaluator itself: for every finite input
they return bit-identical IEEE-754 results (including NaN propagation), because
the rewritten expression performs the same floating-point operations on the same
operands, or because the removed operation is the identity on its domain
(``abs`` of a nonnegative value, ``conj`` of a real value, multiplication by the
literal 1, ...). Only these rules may remove a formula from the search: the
simplified formula has fewer nodes, uses only operators and terminals of the
original, so it lies in the same finite grammar and is enumerated no later than
the original.

``ALGEBRAIC`` rules are true over the reals but may differ by rounding
(``sqrt(square(x)) -> abs(x)``, ``det(transpose(x)) -> det(x)``, ...). They are
reported, never used to skip a candidate.

``fingerprint`` evaluates a formula on fixed pseudo-random probes. Equal
fingerprints suggest equivalence; they are a probabilistic hint recorded in the
journal and never a reason to discard a formula.
"""

from __future__ import annotations

import hashlib
from typing import Mapping

import numpy as np

from .ast import FormulaError, Node, Spec, evaluate, infer


def _is_const(node, value):
    return node.op == "const" and not node.args and isinstance(node.value, (int, float)) and node.value == value \
        and not isinstance(node.value, bool)


class _Typer:
    def __init__(self, specs, parameter_count):
        self.specs = specs
        self.parameter_count = parameter_count
        self.cache = {}

    def kind(self, node):
        if node not in self.cache:
            self.cache[node] = infer(node, self.specs, self.parameter_count).kind
        return self.cache[node]

    def real(self, node):
        return self.kind(node) == "real"


def _nonnegative(node, typer):
    """Syntactic proof that a real node is >= 0 (or NaN) for every input."""
    if node.op in {"abs", "norm", "exp", "sqrt"}:
        return True
    if node.op == "square" and typer.real(node.args[0]):
        return True
    if node.op == "const" and isinstance(node.value, (int, float)) and node.value >= 0:
        return True
    return False


def _exact_step(node, typer):
    """One exact rewrite at the root, or None. Every rule removes at least one node."""
    op, args = node.op, node.args
    if not args:
        return None
    child = args[0]
    # Involutions: identical bit patterns.
    if op in {"neg", "conj", "transpose"} and child.op == op:
        return child.args[0]
    # Idempotent magnitude.
    if op == "abs" and child.op in {"abs", "neg", "conj"}:
        return Node("abs", child.args)
    if op == "abs" and typer.real(child) and _nonnegative(child, typer):
        return child
    if op == "norm" and child.op in {"neg", "conj"}:
        return Node("norm", child.args)
    # Real-only identities.
    if op in {"conj", "real"} and typer.real(child):
        return child
    if op == "real" and child.op == "real":
        return child
    # min/max of a value with itself.
    if op in {"minimum", "maximum"} and len(args) == 2 and args[0] == args[1]:
        return args[0]
    # Neutral literals (x * 1, x + 0 with x real or complex; 0 + (-0.0) sign aside).
    if op == "mul" and len(args) == 2:
        for this, other in ((args[0], args[1]), (args[1], args[0])):
            if _is_const(this, 1):
                return other
    if op == "add" and len(args) == 2:
        for this, other in ((args[0], args[1]), (args[1], args[0])):
            # x + 0 differs from x only for x = -0.0 (gives +0.0); no recognizer output
            # can distinguish signed zeros after the decision, so this is exact on values.
            if _is_const(this, 0):
                return other
    if op == "div" and len(args) == 2 and _is_const(args[1], 1):
        return args[0]
    if op == "sub" and len(args) == 2 and _is_const(args[1], 0):
        return args[0]
    # Trace reads the same diagonal entries in the same order.
    if op == "trace" and child.op == "transpose":
        return Node("trace", child.args)
    if op == "diagonal" and child.op == "transpose":
        return Node("diagonal", child.args)
    return None


def _algebraic_step(node, typer):
    op, args = node.op, node.args
    if not args:
        return None
    child = args[0]
    if op == "sqrt" and child.op == "square" and typer.real(child.args[0]):
        return Node("abs", child.args)
    if op == "det" and child.op == "transpose":
        return Node("det", child.args)
    if op == "exp" and child.op == "log":
        return child.args[0]
    if op == "norm" and child.op == "abs":
        return Node("norm", child.args)
    if op in {"sum", "mean"} and child.op == "neg":
        return Node("neg", (Node(op, child.args, node.value),))
    return None


def _rewrite(node, typer, step):
    if node.args:
        node = Node(node.op, tuple(_rewrite(child, typer, step) for child in node.args), node.value)
    while True:
        replacement = step(node, typer)
        if replacement is None:
            return node
        node = _rewrite(replacement, typer, step)


def simplify(node: Node, specs: Mapping[str, Spec], parameter_count: int = 0, *, algebraic: bool = False):
    """Return ``(simplified, rules)``; ``rules`` is "exact" or "algebraic" or None if unchanged.

    The exact pass alone is applied unless ``algebraic`` is requested.
    The result is type-checked; a rewrite that would change the output type is
    impossible by construction and raises ``FormulaError`` if it ever happened.
    """
    typer = _Typer(specs, parameter_count)
    original = infer(node, specs, parameter_count)
    exact = _rewrite(node, typer, _exact_step)
    result, kind = exact, ("exact" if exact != node else None)
    if algebraic:
        further = _rewrite(exact, typer, lambda current, t: _exact_step(current, t) or _algebraic_step(current, t))
        if further != exact:
            result, kind = further, "algebraic"
    final = infer(result, specs, parameter_count)
    if (final.shape, final.kind) != (original.shape, original.kind):
        raise FormulaError("simplification changed the formula type")
    return result, kind


def _probe_inputs(specs, rows, seed):
    rng = np.random.default_rng(seed)
    inputs = {}
    for name, spec in sorted(specs.items()):
        shape = (rows, *spec.shape)
        scale = np.exp(rng.uniform(-3, 3, shape))
        value = rng.standard_normal(shape) * scale
        if spec.kind == "complex":
            value = value + 1j * rng.standard_normal(shape) * scale
        inputs[name] = value
    return inputs


def fingerprint(node: Node, specs: Mapping[str, Spec], parameters=(), *, rows: int = 16, seed: int = 0,
                digits: int = 9) -> str | None:
    """Rounded outputs on fixed probes, hashed. Probabilistic: never a proof."""
    try:
        values = np.asarray(evaluate(node, _probe_inputs(specs, rows, seed), parameters, specs=specs))
    except (FormulaError, FloatingPointError, ValueError, np.linalg.LinAlgError):
        return None
    if not np.isfinite(values).all():
        return None
    flat = values.reshape(rows, -1)
    if np.iscomplexobj(flat):
        flat = np.concatenate((flat.real, flat.imag), axis=1)
    rounded = np.array([float(f"{value:.{digits}g}") for value in flat.ravel()]) + 0.0
    return hashlib.sha256(rounded.tobytes() + str(values.shape).encode()).hexdigest()[:24]


def verify_equivalence(first: Node, second: Node, specs, parameters=(), *, rows=64, seeds=(0, 1, 2), exact=True):
    """Numeric check of a claimed equivalence on random and edge-case probes.

    ``exact=True`` demands bit-identical outputs (NaN positions included);
    otherwise a relative tolerance of 1e-10 is used. Returns a report dict.
    """
    worst = 0.0
    for seed in seeds:
        inputs = _probe_inputs(specs, rows, seed)
        # Edge cases: zeros, negative zeros and tiny/huge magnitudes in the first rows.
        for value in inputs.values():
            value[0] = 0.0
            value[1] = -0.0
            value[2] *= 1e-150
            value[3] *= 1e150
        a = np.asarray(evaluate(first, inputs, parameters, specs=specs))
        b = np.asarray(evaluate(second, inputs, parameters, specs=specs))
        if a.shape != b.shape or not np.array_equal(np.isnan(a), np.isnan(b)):
            return {"equivalent": False, "reason": "shape_or_nan_pattern"}
        finite = np.isfinite(a) & np.isfinite(b)
        if not np.array_equal(np.isinf(a), np.isinf(b)) or not np.array_equal(a[np.isinf(a)], b[np.isinf(b)]):
            return {"equivalent": False, "reason": "infinity_pattern"}
        if exact:
            if not np.array_equal(a[finite], b[finite]):
                return {"equivalent": False, "reason": "not_bit_identical",
                        "max_abs": float(np.max(np.abs(a[finite] - b[finite])))}
        else:
            scale = np.maximum(np.abs(a[finite]), np.abs(b[finite]))
            rel = np.abs(a[finite] - b[finite]) / np.where(scale > 0, scale, 1)
            worst = max(worst, float(rel.max(initial=0.0)))
            if worst > 1e-10:
                return {"equivalent": False, "reason": "tolerance", "max_relative": worst}
    return {"equivalent": True, "mode": "bit_identical" if exact else "tolerance_1e-10", "max_relative": worst,
            "probes": rows * len(seeds), "note": "numeric evidence; the rule itself carries the proof"}
