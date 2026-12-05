"""Typed formula trees and vectorized evaluation of their shared subgraphs."""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import nullcontext
from dataclasses import dataclass, field, replace
import math
from numbers import Complex, Integral, Real
from typing import Any, Mapping, MutableMapping, Sequence

import numpy as np

from .failures import Rejection


_DEFAULT_INDEX = {"take": 0, "row": 0, "col": 0, "lag": 1, "autocorrelation": 1}


class FormulaError(Rejection):
    """The formula is ill-typed, outside its domain, or exceeds its budget."""


@dataclass(frozen=True, eq=False)
class Node:
    op: str
    args: tuple[Node, ...] = ()
    value: Any = None
    _hash: int = field(init=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "args", tuple(self.args))
        if not isinstance(self.op, str) or any(not isinstance(node, Node) for node in self.args):
            raise FormulaError("Invalid AST node")
        if self.value is None and self.op in _DEFAULT_INDEX:
            object.__setattr__(self, "value", _DEFAULT_INDEX[self.op])
        if self.value is not None and not isinstance(self.value, (str, Complex)):
            raise FormulaError("Invalid AST payload")
        object.__setattr__(self, "_hash", hash(self._identity()))

    def _identity(self) -> tuple[Any, ...]:
        payload = self.value
        if self.op == "const" and isinstance(payload, Complex):
            if isinstance(payload, Real):
                if payload == 0:
                    payload = (math.copysign(1, payload),)
            else:
                payload = (float(payload.real).hex(), float(payload.imag).hex())
        return self.op, self.args, payload

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Node) and self._identity() == other._identity()

    def __hash__(self) -> int:
        return self._hash

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"op": self.op}
        if self.args:
            result["args"] = [arg.to_dict() for arg in self.args]
        if self.value is not None:
            value = self.value
            if isinstance(value, Complex) and not isinstance(value, Real):
                value = {"real": float(value.real), "imag": float(value.imag)}
            elif isinstance(value, Integral):
                value = int(value)
            elif isinstance(value, Real):
                value = float(value)
            result["value"] = value
        return result

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Node:
        value = data.get("value")
        if isinstance(value, dict):
            if set(value) != {"real", "imag"}:
                raise FormulaError("Invalid complex AST payload")
            value = complex(value["real"], value["imag"])
        return cls(data["op"], tuple(cls.from_dict(arg) for arg in data.get("args", ())), value)

    def inputs(self) -> frozenset[str]:
        if self.op == "input":
            return frozenset((self.value,))
        return frozenset().union(*(arg.inputs() for arg in self.args))

    def __str__(self) -> str:
        if self.op in {"input", "const"}:
            return str(self.value)
        if self.op == "param":
            return f"p[{self.value}]"
        suffix = "" if self.value is None else f"[{self.value}]"
        return f"{self.op}{suffix}({', '.join(map(str, self.args))})"


def leaf(name: str) -> Node:
    if not isinstance(name, str) or not name:
        raise FormulaError("An input needs a name")
    return Node("input", value=name)


def constant(value: complex | float) -> Node:
    if isinstance(value, bool) or not isinstance(value, Complex):
        raise FormulaError("Constants must be finite numbers")
    try:
        normalized = float(value) if isinstance(value, Real) else complex(value)
    except OverflowError as exc:
        raise FormulaError("Constant exceeds the numerical range") from exc
    if not np.isfinite(normalized):
        raise FormulaError("Constants must be finite numbers")
    return Node("const", value=normalized)


def parameter(index: int) -> Node:
    if isinstance(index, bool) or not isinstance(index, Integral) or index < 0:
        raise FormulaError("Parameter indices must be nonnegative integers")
    return Node("param", value=int(index))


@dataclass(frozen=True)
class Spec:
    shape: tuple[int, ...] = ()
    kind: str = "real"
    differentiable: bool = True  # Eligible away from mathematical singularities.
    cost: int = 0
    bytes: int = 0
    lookback: int = 0
    lookahead: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "shape", tuple(self.shape))
        if self.kind not in {"real", "complex"} or any(
            isinstance(axis, bool) or not isinstance(axis, Integral) or axis <= 0
            for axis in self.shape
        ):
            raise FormulaError("Invalid shape or numerical kind")
        if min(self.cost, self.bytes, self.lookback, self.lookahead) < 0:
            raise FormulaError("Cost, size and temporal dependencies must be nonnegative")


UNARY_ELEMENTWISE = frozenset(
    "neg square sqrt log log1p exp sin cos tan tanh sigmoid abs abslog conj real imag phase".split()
)
BINARY_ELEMENTWISE = frozenset("add sub mul div sdiv pow minimum maximum atan2".split())
UNARY_VECTOR = frozenset("diff derivative cumsum integral lag".split())
UNARY_REDUCTIONS = frozenset("sum mean norm take autocorrelation".split())
UNARY_MATRIX = frozenset("transpose diagonal det trace rank eigvals svdvals row col".split())
BINARY_VECTOR = frozenset("dot outer correlation covariance phase_difference frequency_ratio".split())
BINARY_STRUCTURAL = frozenset(("matmul", "contract", "stack", "concat"))
OPERATORS = {
    **dict.fromkeys(UNARY_ELEMENTWISE | UNARY_VECTOR | UNARY_REDUCTIONS | UNARY_MATRIX, 1),
    **dict.fromkeys(BINARY_ELEMENTWISE | BINARY_VECTOR | BINARY_STRUCTURAL, 2),
}
COMMUTATIVE = frozenset(("add", "mul"))
NON_DIFFERENTIABLE = frozenset(("rank", "eigvals", "svdvals"))
REAL_ONLY = frozenset(("minimum", "maximum", "atan2", "sigmoid", "frequency_ratio"))
REAL_RESULT = frozenset(
    ("real", "imag", "abs", "abslog", "phase", "norm", "rank", "svdvals", "phase_difference")
)
INDEXED = frozenset(_DEFAULT_INDEX)


def operator_descriptor(value: str | Sequence[Any]) -> tuple[str, Any]:
    """Normalize an operator name or an indexed operator stored as a JSON pair."""
    if isinstance(value, str):
        op, literal = value, None
    else:
        if not isinstance(value, Sequence) or len(value) != 2:
            raise FormulaError("An operator descriptor must contain a name and a literal index")
        op, literal = value
    if not isinstance(op, str) or op not in OPERATORS:
        raise FormulaError(f"Unknown operator: {op}")
    if literal is None and op in INDEXED:
        literal = _DEFAULT_INDEX[op]
    if literal is not None and (
        op not in INDEXED or isinstance(literal, bool) or not isinstance(literal, Integral) or literal < 0
    ):
        raise FormulaError(f"Invalid literal argument for operator: {op}")
    return op, literal


def _index(op: str, value: Any, length: int) -> int:
    index = _DEFAULT_INDEX[op] if value is None else value
    if isinstance(index, bool) or not isinstance(index, Integral) or not 0 <= index < length:
        raise FormulaError(f"{op}: index or lag is outside [0, {length})")
    return int(index)


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise FormulaError(message)


def operation_spec(op: str, operands: Sequence[Spec], value: Any = None) -> Spec:
    """Infer an operator's local type and estimated operation/memory costs."""
    if OPERATORS.get(op) != len(operands):
        raise FormulaError(f"Unknown operator or wrong arity: {op}")
    if value is not None and op not in INDEXED:
        raise FormulaError(f"{op} does not take a literal argument")
    a = operands[0].shape
    b = operands[1].shape if len(operands) == 2 else ()
    kind = "complex" if any(item.kind == "complex" for item in operands) else "real"
    _require(op not in REAL_ONLY or kind == "real", f"{op} requires real operands")
    output = a
    work = 1

    if op in BINARY_ELEMENTWISE:
        try:
            output = np.broadcast_shapes(a, b)
        except ValueError as exc:
            raise FormulaError(f"Incompatible broadcast shapes for {op}: {a}, {b}") from exc
    elif op in UNARY_VECTOR | UNARY_REDUCTIONS:
        _require(bool(a), f"{op} requires at least one logical axis")
        if op in INDEXED:
            _index(op, value, a[-1])
        if op in UNARY_REDUCTIONS:
            output = a[:-1]
            work = a[-1] if op != "take" else 1
    elif op in UNARY_MATRIX:
        _require(len(a) >= 2, f"{op} requires a matrix")
        rows, columns = a[-2:]
        if op == "transpose":
            output = a[:-2] + (columns, rows)
        elif op in {"diagonal", "svdvals"}:
            output = a[:-2] + (min(rows, columns),)
            work = rows * columns if op == "svdvals" else 1
        elif op in {"det", "eigvals", "trace", "rank"}:
            if op in {"det", "eigvals", "trace"}:
                _require(rows == columns, f"{op} requires square matrices")
            output = a[:-2] + ((rows,) if op == "eigvals" else ())
            work = rows * columns * min(rows, columns) if op != "trace" else rows
        else:
            axis = -2 if op == "row" else -1
            _index(op, value, a[axis])
            output = a[:-2] + (a[-1] if op == "row" else a[-2],)
    elif op in BINARY_VECTOR:
        if op in {"phase_difference", "frequency_ratio"}:
            try:
                output = np.broadcast_shapes(a, b)
            except ValueError as exc:
                raise FormulaError(f"Incompatible broadcast shapes for {op}: {a}, {b}") from exc
        else:
            _require(len(a) == len(b) == 1, f"{op} requires two vectors")
            if op == "outer":
                output = a + b
            else:
                _require(a == b, f"{op} requires vectors of equal length")
                output = ()
                work = a[-1] * (5 if op in {"correlation", "covariance"} else 1)
    elif op == "matmul":
        _require(bool(a) and bool(b), "matmul requires vectors or matrices")
        _require(a[-1] == b[-2 if len(b) > 1 else -1], "matmul inner dimensions differ")
        try:
            leading = np.broadcast_shapes(a[:-2], b[:-2])
        except ValueError as exc:
            raise FormulaError("matmul leading dimensions differ") from exc
        output = leading + a[-2:-1] + (b[-1:] if len(b) > 1 else ())
        work = 2 * a[-1]
    elif op == "contract":
        _require(bool(a) and bool(b) and a[-1] == b[0], "contract boundary dimensions differ")
        _require(len(a) + len(b) <= 27, "contract exceeds the supported logical rank")
        output = a[:-1] + b[1:]
        work = 2 * a[-1]
    elif op == "stack":
        _require(a == b, "stack expects identical logical shapes")
        output = (2,) + a
    elif op == "concat":
        _require(len(a) <= 1 and len(b) <= 1, "concat expects scalars or vectors")
        output = (math.prod(a) + math.prod(b),)

    if op in REAL_RESULT:
        kind = "real"
    elif op == "eigvals":
        kind = "complex"
    size = math.prod(output)
    return Spec(
        output,
        kind,
        op not in NON_DIFFERENTIABLE and all(item.differentiable for item in operands),
        size * work,
        size * (16 if kind == "complex" else 8),
        max(item.lookback for item in operands),
        max(item.lookahead for item in operands),
    )


def infer(
    node: Node,
    specs: Mapping[str, Spec],
    parameter_count: int = 0,
    *,
    max_cost: int | None = None,
    max_bytes: int | None = None,
    causal: bool = False,
) -> Spec:
    """Check all AST nodes, count unique operations, and resolve dependency bounds."""
    seen: dict[Node, Spec] = {}
    literals: dict[Node, Any] = {}

    def inspect(current: Node) -> Spec:
        if current in seen:
            return seen[current]
        if current.op in {"input", "const", "param"}:
            _require(not current.args, "Terminals cannot have children")
            if current.op == "input":
                _require(isinstance(current.value, str) and current.value in specs, f"Unknown input: {current.value}")
                result = specs[current.value]
                logical_bytes = math.prod(result.shape) * (16 if result.kind == "complex" else 8)
                result = replace(result, bytes=max(result.bytes, logical_bytes))
            elif current.op == "param":
                parameter(current.value)
                _require(current.value < parameter_count, "Unknown numeric parameter")
                result = Spec(bytes=8)
            else:
                constant(current.value)
                kind = "real" if isinstance(current.value, Real) else "complex"
                result = Spec(kind=kind, bytes=8 if kind == "real" else 16)
                literals[current] = np.asarray(current.value, dtype=np.float64 if kind == "real" else np.complex128)
        else:
            operands = tuple(map(inspect, current.args))
            result = operation_spec(current.op, operands, current.value)
            _require(max_cost is None or result.cost <= max_cost, f"Formula cost {result.cost} exceeds budget")
            _require(max_bytes is None or result.bytes <= max_bytes, f"Formula storage {result.bytes} exceeds budget")
            if all(arg in literals for arg in current.args):
                # Literal subtrees can be rejected without evaluating any recording.
                with np.errstate(all="ignore"):
                    try:
                        value = _apply(
                            current, [literals[arg] for arg in current.args], operands, np, 0
                        )
                    except (ArithmeticError, ValueError, np.linalg.LinAlgError) as exc:
                        raise FormulaError(f"Invalid literal subtree: {current}") from exc
                _require(bool(np.all(np.isfinite(value))), f"Invalid literal subtree: {current}")
                literals[current] = value
        seen[current] = result
        return result

    root = inspect(node)
    cost = sum(spec.cost for spec in seen.values())
    memory = sum(spec.bytes for spec in seen.values())
    _require(max_cost is None or cost <= max_cost, f"Formula cost {cost} exceeds budget")
    _require(max_bytes is None or memory <= max_bytes, f"Formula storage {memory} exceeds budget")
    _require(not causal or root.lookahead == 0, "Formula depends on future samples")
    return Spec(root.shape, root.kind, root.differentiable, cost, memory, root.lookback, root.lookahead)


def _broadcast_logical(values: Sequence[Any], specs: Sequence[Spec], batch_ndim: int) -> list[Any]:
    if not batch_ndim:
        return list(values)
    rank = max(len(spec.shape) for spec in specs)
    return [
        value.reshape(value.shape[:batch_ndim] + (1,) * (rank - len(spec.shape)) + spec.shape)
        for value, spec in zip(values, specs)
    ]


def _apply(node: Node, values: Sequence[Any], specs: Sequence[Spec], xp: Any, batch_ndim: int) -> Any:
    op = node.op
    a = values[0]
    b = values[1] if len(values) == 2 else None
    if op in BINARY_ELEMENTWISE | {"phase_difference", "frequency_ratio"}:
        a, b = _broadcast_logical(values, specs, batch_ndim)
        if op == "sdiv":
            denominator = xp.abs(b)
            return a * (xp.conj(b) / xp.maximum(denominator, 1e-12)) / xp.maximum(denominator, 1e-12)
        if op == "phase_difference":
            a, b = (xp.angle(value) if spec.kind == "complex" else value for value, spec in zip((a, b), specs))
            return xp.angle(xp.exp(1j * (a - b)))
        methods = {
            "add": "add", "sub": "subtract", "mul": "multiply", "div": "divide",
            "pow": "power", "minimum": "minimum", "maximum": "maximum", "atan2": "arctan2",
            "frequency_ratio": "divide",
        }
        return getattr(xp, methods[op])(a, b)
    if op in UNARY_ELEMENTWISE:
        if op == "sigmoid":
            inverse = xp.exp(-xp.abs(a))
            return xp.where(a >= 0, 1 / (1 + inverse), inverse / (1 + inverse))
        if op == "abslog":
            return xp.log1p(xp.abs(a))
        methods = {"neg": "negative", "phase": "angle"}
        return getattr(xp, methods.get(op, op))(a)
    if op in UNARY_VECTOR:
        if op in {"diff", "derivative"}:
            return xp.concatenate((xp.zeros_like(a[..., :1]), a[..., 1:] - a[..., :-1]), axis=-1)
        if op in {"cumsum", "integral"}:
            return xp.cumsum(a, axis=-1)
        lag = _index(op, node.value, a.shape[-1])
        return xp.concatenate((xp.zeros_like(a[..., :lag]), a[..., :-lag]), axis=-1) if lag else a
    if op == "take":
        return a[..., _index(op, node.value, a.shape[-1])]
    if op == "autocorrelation":
        lag = _index(op, node.value, a.shape[-1])
        first = a[..., :-lag] if lag else a
        second = a[..., lag:]
        return xp.mean(xp.conj(first) * second, axis=-1)
    if op in {"sum", "mean"}:
        return getattr(xp, op)(a, axis=-1)
    if op == "norm":
        return xp.linalg.norm(a, axis=-1)
    if op == "transpose":
        return xp.swapaxes(a, -2, -1)
    if op == "diagonal":
        return xp.diagonal(a, axis1=-2, axis2=-1)
    if op == "trace":
        return xp.trace(a, axis1=-2, axis2=-1)
    if op in {"det", "eigvals"}:
        result = getattr(xp.linalg, op)(a)
        if op == "eigvals" and result.dtype.kind != "c":
            return result.astype(xp.complex64 if result.dtype.itemsize <= 4 else xp.complex128)
        return result
    if op == "svdvals":
        return xp.linalg.svd(a, compute_uv=False)
    if op == "rank":
        return xp.linalg.matrix_rank(a)
    if op == "row":
        return a[..., _index(op, node.value, a.shape[-2]), :]
    if op == "col":
        return a[..., :, _index(op, node.value, a.shape[-1])]
    if op == "outer":
        return a[..., :, None] * b[..., None, :]
    if op == "dot":
        return xp.sum(xp.conj(a) * b, axis=-1)
    if op in {"covariance", "correlation"}:
        a = a - xp.mean(a, axis=-1, keepdims=True)
        b = b - xp.mean(b, axis=-1, keepdims=True)
        result = xp.mean(xp.conj(a) * b, axis=-1)
        if op == "correlation":
            result = result / xp.sqrt(xp.mean(xp.abs(a) ** 2, axis=-1) * xp.mean(xp.abs(b) ** 2, axis=-1))
        return result
    if op == "matmul":
        a_vector, b_vector = (len(spec.shape) == 1 for spec in specs)
        if a_vector:
            a = a[..., None, :]
        if b_vector:
            b = b[..., None]
        if batch_ndim:
            logical_leading = max(a.ndim, b.ndim) - batch_ndim - 2
            a = a.reshape(a.shape[:batch_ndim] + (1,) * (batch_ndim + logical_leading + 2 - a.ndim) + a.shape[batch_ndim:])
            b = b.reshape(b.shape[:batch_ndim] + (1,) * (batch_ndim + logical_leading + 2 - b.ndim) + b.shape[batch_ndim:])
        result = xp.matmul(a, b)
        if a_vector:
            result = xp.squeeze(result, axis=-2)
        if b_vector:
            result = xp.squeeze(result, axis=-1)
        return result
    if op == "contract":
        symbols = "abcdefghijklmnopqrstuvwxyz"
        a_rank, b_rank = (len(spec.shape) for spec in specs)
        a_labels = symbols[:a_rank]
        b_labels = symbols[a_rank - 1:a_rank + b_rank - 1]
        return xp.einsum(f"...{a_labels},...{b_labels}->...{a_labels[:-1]}{b_labels[1:]}", a, b)
    if op == "stack":
        a, b = xp.broadcast_arrays(a, b)
        return xp.stack((a, b), axis=batch_ndim)
    if op == "concat":
        a = a.reshape(a.shape[:batch_ndim] + (math.prod(specs[0].shape),))
        b = b.reshape(b.shape[:batch_ndim] + (math.prod(specs[1].shape),))
        leading = np.broadcast_shapes(a.shape[:-1], b.shape[:-1])
        return xp.concatenate((xp.broadcast_to(a, leading + a.shape[-1:]),
                               xp.broadcast_to(b, leading + b.shape[-1:])), axis=-1)
    raise FormulaError(f"Unknown operator: {op}")


def evaluate(
    node: Node,
    inputs: Mapping[str, Any],
    parameters: Sequence[Any] = (),
    *,
    xp: Any = np,
    cache: MutableMapping[Node, Any] | None = None,
    specs: Mapping[str, Spec] | None = None,
    batch_axis: int | None = 0,
    validate: bool = True,
) -> Any:
    """Evaluate vectorized observations, optionally retaining common AST subgraphs.

    An external cache belongs to one fixed input batch, backend and parameter state.
    Logical ranks are inferred from the arrays when specs are absent.
    """
    if batch_axis not in (0, None):
        raise FormulaError("Only a leading batch axis is supported")
    memory: MutableMapping[Node, Any] = {} if cache is None else cache
    input_specs = {} if specs is None else specs
    dependencies: dict[Node, Spec] = {}
    arrays: dict[str, Any] = {}
    batch_size: int | None = None
    for name in node.inputs():
        if name not in inputs:
            raise FormulaError(f"Unknown input: {name}")
        array = xp.asarray(inputs[name])
        if array.dtype.kind in "bui":
            array = array.astype(xp.float64)
        _require(array.dtype.kind in "fc", f"Input {name} must be numerical")
        arrays[name] = array
        if specs is None:
            continue
        if name not in input_specs:
            raise FormulaError(f"No logical shape for input: {name}")
        shape = input_specs[name].shape
        if array.shape == shape:
            continue
        if batch_axis is None or array.ndim != len(shape) + 1 or array.shape[1:] != shape:
            raise FormulaError(f"Input {name} has shape {array.shape}, expected {shape} or a matching batch")
        if batch_size is not None and batch_size != array.shape[0]:
            raise FormulaError("Inputs differ in number of observations")
        batch_size = array.shape[0]
    gpu_checks: list[Any] = []

    def walk(current: Node) -> Any:
        if current in dependencies:
            return memory[current]
        if current.op in {"input", "const", "param"}:
            _require(not current.args, "Terminals cannot have children")
            if current.op == "input":
                value = arrays[current.value]
                logical = input_specs.get(current.value, Spec(value.shape, "complex" if value.dtype.kind == "c" else "real"))
                _require(logical.kind == "complex" or value.dtype.kind != "c", f"Input {current.value} must be real")
            else:
                if current.op == "param":
                    parameter(current.value)
                    _require(current.value < len(parameters), "Unknown numeric parameter")
                    scalar = parameters[current.value]
                else:
                    scalar = constant(current.value).value
                value = xp.asarray(scalar)
                if value.dtype.kind in "bui":
                    value = value.astype(xp.float64)
                _require(value.shape == (), "Expected a scalar coefficient")
                _require(current.op != "param" or value.dtype.kind != "c", "Parameters must be real")
                logical = Spec(kind="complex" if value.dtype.kind == "c" else "real")
            if batch_size is not None and value.shape == logical.shape:
                value = value[None, ...]
            if current in memory:
                value = memory[current]
        else:
            operands = [walk(child) for child in current.args]
            logical_operands = [dependencies[child] for child in current.args]
            logical = operation_spec(current.op, logical_operands, current.value)
            value = memory[current] if current in memory else _apply(
                current, operands, logical_operands, xp, int(batch_size is not None)
            )
        if validate and current not in memory:
            finite = xp.all(xp.isfinite(value))
            if xp is np:
                _require(bool(finite), f"Invalid numeric result at {current.op}: {current}")
            else:
                gpu_checks.append(finite)
        dependencies[current] = logical
        memory[current] = value
        return value

    error_state = np.errstate(all="ignore") if xp is np else nullcontext()
    try:
        with error_state:
            result = walk(node)
    except (ArithmeticError, np.linalg.LinAlgError) as exc:
        raise FormulaError(f"Invalid numerical domain: {node}") from exc
    if gpu_checks and not bool(xp.all(xp.stack(gpu_checks))):
        for visited in dependencies:
            memory.pop(visited, None)
        raise FormulaError(f"Formula produced a nonfinite value: {node}")
    return result


def value_and_grad(
    node: Node,
    inputs: Mapping[str, Any],
    parameters: Sequence[float],
    *,
    xp: Any = np,
    specs: Mapping[str, Spec] | None = None,
) -> tuple[Any, Any]:
    """Differentiate the DAG with respect to real coefficients in forward mode.

    The Jacobian adds one trailing axis for the coefficients. Smooth scalar,
    vector and matrix operations stay on the selected array backend. Rank and
    spectral decompositions require a derivative-free optimizer when they
    depend on a coefficient. At ties and absolute-value cusps the routine
    uses symmetric subgradients.
    """
    values: dict[Node, Any] = {}
    output = evaluate(node, inputs, parameters, xp=xp, specs=specs, cache=values)
    input_specs = {} if specs is None else specs
    batch_ndim = int(any(
        xp.asarray(inputs[name]).ndim > len(input_specs[name].shape)
        for name in node.inputs()
    )) if specs is not None else 0
    types: dict[Node, Spec] = {}
    tangents: dict[Node, tuple[Any | None, ...]] = {}

    def walk(current: Node) -> tuple[Any | None, ...]:
        if current in tangents:
            return tangents[current]
        value = values[current]
        if current.op == "param":
            types[current] = Spec()
            result = tuple(xp.ones_like(value) if i == current.value else None for i in range(len(parameters)))
        elif not current.args:
            types[current] = input_specs.get(
                current.value,
                Spec(value.shape[batch_ndim:], "complex" if value.dtype.kind == "c" else "real"),
            )
            result = (None,) * len(parameters)
        else:
            children = [walk(child) for child in current.args]
            logical = [types[child] for child in current.args]
            types[current] = operation_spec(current.op, logical, current.value)
            operands = [values[child] for child in current.args]
            result = tuple(
                _tangent(current, value, operands, derivatives, logical, xp, batch_ndim)
                if any(derivative is not None for derivative in derivatives) else None
                for derivatives in zip(*children)
            )
        tangents[current] = result
        return result

    error_state = np.errstate(all="ignore") if xp is np else nullcontext()
    try:
        with error_state:
            derivatives = walk(node)
            if derivatives:
                jacobian = xp.stack([
                    xp.zeros_like(output) if part is None else xp.broadcast_to(part, output.shape)
                    for part in derivatives
                ], axis=-1)
            else:
                jacobian = xp.empty(output.shape + (0,), dtype=output.dtype)
    except (ArithmeticError, np.linalg.LinAlgError) as exc:
        raise FormulaError(f"Derivative undefined: {node}") from exc
    _require(bool(xp.all(xp.isfinite(jacobian))), f"Nonfinite derivative: {node}")
    return output, jacobian


def _tangent(
    node: Node,
    result: Any,
    values: list[Any],
    tangents: tuple[Any | None, ...],
    specs: Sequence[Spec],
    xp: Any,
    batch_ndim: int,
) -> Any:
    op = node.op
    a = values[0]
    da = tangents[0]
    if len(values) == 1:
        if op in NON_DIFFERENTIABLE:
            raise FormulaError(f"Automatic differentiation is unavailable through {op}")
        if op in {"neg", "conj", "real", "imag", "diff", "derivative", "cumsum", "integral",
                  "lag", "sum", "mean", "take", "transpose", "diagonal", "trace", "row", "col"}:
            return _apply(node, (da,), specs, xp, batch_ndim)
        if op == "square":
            return 2 * a * da
        if op == "sqrt":
            return da / (2 * result)
        if op == "log":
            return da / a
        if op == "log1p":
            return da / (a + 1)
        if op == "exp":
            return result * da
        if op == "sin":
            return xp.cos(a) * da
        if op == "cos":
            return -xp.sin(a) * da
        if op == "tan":
            return (1 + result ** 2) * da
        if op == "tanh":
            return (1 - result ** 2) * da
        if op == "sigmoid":
            return result * (1 - result) * da
        if op in {"abs", "abslog"}:
            radius = xp.abs(a)
            scale = xp.where(radius > 0, radius, 1)
            derivative = xp.real(xp.conj(a / scale) * da)
            return derivative / (1 + radius) if op == "abslog" else derivative
        if op == "phase":
            return xp.imag(da / a)
        if op == "norm":
            scale = xp.where(result > 0, result, 1)
            return xp.sum(xp.real(xp.conj(a / scale[..., None]) * da), axis=-1)
        if op == "autocorrelation":
            lag = _index(op, node.value, a.shape[-1])
            first = a[..., :-lag] if lag else a
            d_first = da[..., :-lag] if lag else da
            return xp.mean(xp.conj(d_first) * a[..., lag:] + xp.conj(first) * da[..., lag:], axis=-1)
        if op == "det":
            return result * xp.trace(xp.linalg.solve(a, da), axis1=-2, axis2=-1)
    else:
        b = values[1]
        db = tangents[1]
        if op in BINARY_ELEMENTWISE | {"frequency_ratio", "phase_difference"}:
            a, b = _broadcast_logical(values, specs, batch_ndim)
            da, db = _broadcast_logical(
                [xp.zeros_like(value) if derivative is None else derivative for value, derivative in zip(values, tangents)],
                specs,
                batch_ndim,
            )
            if op == "add":
                return da + db
            if op == "sub":
                return da - db
            if op == "mul":
                return da * b + a * db
            if op in {"div", "frequency_ratio"}:
                return (da - result * db) / b
            if op == "sdiv":
                radius = xp.abs(b)
                clipped = xp.maximum(radius, 1e-12)
                unit = b / clipped
                derivative = da * xp.conj(unit) / clipped + a * (xp.conj(db) / clipped) / clipped
                correction = xp.where(radius > 1e-12, xp.real(xp.conj(unit) * db), 0)
                return derivative - 2 * result * (correction / clipped)
            if op == "pow":
                base = 0 if tangents[0] is None else xp.where(b == 0, 0, b * xp.power(a, b - 1)) * da
                exponent = 0 if tangents[1] is None else result * xp.log(a) * db
                return base + exponent
            if op == "atan2":
                return (b * da - a * db) / (a ** 2 + b ** 2)
            if op in {"minimum", "maximum"}:
                chosen = a < b if op == "minimum" else a > b
                return xp.where(a == b, (da + db) / 2, xp.where(chosen, da, db))
            if op == "phase_difference":
                left = xp.imag(da / a) if specs[0].kind == "complex" else da
                right = xp.imag(db / b) if specs[1].kind == "complex" else db
                return left - right
        da = xp.zeros_like(a) if da is None else da
        db = xp.zeros_like(b) if db is None else db
        if op in {"stack", "concat"}:
            return _apply(node, (da, db), specs, xp, batch_ndim)
        if op in {"dot", "outer", "contract", "matmul", "covariance"}:
            return _apply(node, (da, b), specs, xp, batch_ndim) + _apply(node, (a, db), specs, xp, batch_ndim)
        if op == "correlation":
            a = a - xp.mean(a, axis=-1, keepdims=True)
            b = b - xp.mean(b, axis=-1, keepdims=True)
            da = da - xp.mean(da, axis=-1, keepdims=True)
            db = db - xp.mean(db, axis=-1, keepdims=True)
            a2 = xp.mean(xp.abs(a) ** 2, axis=-1)
            b2 = xp.mean(xp.abs(b) ** 2, axis=-1)
            d_cov = xp.mean(xp.conj(da) * b + xp.conj(a) * db, axis=-1)
            d_norm = xp.real(xp.mean(xp.conj(a) * da, axis=-1)) / a2 + xp.real(xp.mean(xp.conj(b) * db, axis=-1)) / b2
            return d_cov / xp.sqrt(a2 * b2) - result * d_norm
    raise FormulaError(f"Automatic differentiation is unavailable through {op}")


def evaluate_many(
    nodes: Sequence[Node],
    inputs: Mapping[str, Any],
    specs: Mapping[str, Spec],
    observations: int,
    *,
    xp: Any = np,
    max_workspace_bytes: int = 64 * 1024 ** 2,
) -> list[Any | FormulaError]:
    """Evaluate coefficient-free formulas as a shared, batched calculation DAG.

    Equal operators with matching types and shapes share a vectorized array
    operation across candidate formulas. Each output has a leading observation
    axis. An out-of-domain formula returns its own error independently of
    sibling formulas in the same vectorized block.
    """
    if observations < 0 or max_workspace_bytes < 1:
        raise ValueError("Invalid observation count or workspace budget")
    types: dict[Node, Spec] = {}
    depths: dict[Node, int] = {}
    levels: dict[int, list[Node]] = defaultdict(list)
    values: dict[Node, Any] = {}
    errors: dict[Node, FormulaError] = {}

    def visit(node: Node) -> int:
        if node in depths:
            return depths[node]
        if node in errors:
            raise errors[node]
        try:
            if node.args:
                depth = 1 + max(visit(child) for child in node.args)
                types[node] = operation_spec(node.op, [types[child] for child in node.args], node.value)
            else:
                depth = 0
                types[node] = infer(node, specs)
            depths[node] = depth
            levels[depth].append(node)
            return depth
        except FormulaError as exc:
            errors[node] = exc
            raise

    for node in nodes:
        try:
            visit(node)
        except FormulaError:
            continue

    remaining = Counter(child for level in levels.values() for node in level for child in node.args)
    remaining.update(nodes)
    terminal_checks = {}
    for node in levels.get(0, ()):
        try:
            result = evaluate(node, inputs, xp=xp, specs=specs, validate=xp is np)
            if xp is not np:
                terminal_checks[node] = xp.all(xp.isfinite(result))
            expected = (observations,) + types[node].shape
            if result.shape != expected:
                if result.shape != types[node].shape:
                    raise FormulaError(f"Incorrect observation shape for {node}")
                result = xp.broadcast_to(result, expected)
            values[node] = result
        except FormulaError as exc:
            errors[node] = exc
    if terminal_checks:
        valid = xp.asnumpy(xp.stack(list(terminal_checks.values())))
        for node, finite in zip(terminal_checks, valid):
            if not finite and node not in errors:
                errors[node] = FormulaError(f"Invalid numeric result at {node.op}: {node}")

    array_linalg_error = getattr(xp.linalg, "LinAlgError", np.linalg.LinAlgError)
    pool_oom = getattr(getattr(getattr(xp, "cuda", None), "memory", None), "OutOfMemoryError", MemoryError)

    def kernel(group: list[Node]) -> tuple[Any, Any]:
        first = group[0]
        logical = [types[child] for child in first.args]
        if len(group) == 1:
            result = _apply(first, [values[child] for child in first.args], logical, xp, 1)
            result = result[None, ...]
        else:
            operands = [
                xp.stack([values[node.args[position]] for node in group])
                for position in range(len(first.args))
            ]
            result = _apply(first, operands, logical, xp, 2)
        axes = tuple(range(1, result.ndim))
        valid = xp.all(xp.isfinite(result), axis=axes)
        backing = result
        while isinstance(backing.base, xp.ndarray):
            backing = backing.base
        if backing.nbytes > 2 * result.nbytes:
            result = result.copy()
        return result, valid if xp is np else xp.asnumpy(valid)

    def execute(group: list[Node]) -> None:
        try:
            result, valid = kernel(group)
        except (MemoryError, pool_oom) as exc:
            if len(group) == 1:
                raise MemoryError(str(exc)) from exc
        except (FormulaError, ArithmeticError, np.linalg.LinAlgError, array_linalg_error):
            if len(group) == 1:
                errors[group[0]] = FormulaError(f"Invalid numerical domain: {group[0]}")
                return
        else:
            for position, node in enumerate(group):
                if valid[position]:
                    values[node] = result[position]
                else:
                    errors[node] = FormulaError(f"Invalid numeric result at {node.op}: {node}")
            return

        # The failed kernel's temporaries have been released before shrinking
        # the block. The same candidate positions are evaluated after retry.
        middle = len(group) // 2
        execute(group[:middle])
        execute(group[middle:])

    error_state = np.errstate(all="ignore") if xp is np else nullcontext()
    with error_state:
        for depth in sorted(level for level in levels if level):
            groups = defaultdict(list)
            for node in levels[depth]:
                if child_error := next((errors[child] for child in node.args if child in errors), None):
                    errors[node] = child_error
                    continue
                signature = (
                    node.op,
                    node.value,
                    tuple((types[child].shape, types[child].kind, values[child].dtype.str) for child in node.args),
                )
                groups[signature].append(node)
            for group in groups.values():
                first = group[0]
                conservative_bytes = types[first].bytes + sum(values[child].nbytes for child in first.args)
                conservative_bytes += observations * types[first].bytes * 3
                block_size = max(1, max_workspace_bytes // max(1, conservative_bytes))
                for start in range(0, len(group), block_size):
                    execute(group[start:start + block_size])
            for node in levels[depth]:
                for child in node.args:
                    remaining[child] -= 1
                    if remaining[child] == 0:
                        values.pop(child, None)
                if remaining[node] == 0:
                    values.pop(node, None)
    return [errors[node] if node in errors else values[node] for node in nodes]
