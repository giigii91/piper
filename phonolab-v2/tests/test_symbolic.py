import numpy as np
import pytest

from phonolab.ast import FormulaError, Node, Spec, constant, evaluate, infer, leaf, parameter, value_and_grad
from phonolab.enumerate import FormulaSpace


def test_complex_matrix_tensor_dag_and_serialization():
    x, y = leaf("x"), leaf("y")
    matrix = Node("outer", (x, y))
    gram = Node("matmul", (matrix, Node("transpose", (Node("conj", (matrix,)),))))
    expression = Node("trace", (gram,))
    a = np.array([3 + 4j, -1j, 2])
    b = np.array([2, 1j])
    specs = {"x": Spec((3,), "complex", lookback=10), "y": Spec((2,), "complex")}
    model = Node.from_dict(expression.to_dict())
    assert model == expression
    assert model.inputs() == {"x", "y"}
    assert infer(model, specs, causal=True).lookback == 10
    cache = {}
    actual = evaluate(model, {"x": a, "y": b}, specs=specs, cache=cache)
    np.testing.assert_allclose(actual, np.linalg.norm(np.outer(a, b)) ** 2)
    assert sum(node == matrix for node in cache) == 1
    assert infer(Node("add", (expression, expression)), specs).cost == infer(expression, specs).cost + 1
    fibres = Node("stack", (matrix, matrix))
    assert infer(fibres, specs).shape == (2, 3, 2)
    contracted = Node("contract", (fibres, y))
    np.testing.assert_allclose(
        evaluate(contracted, {"x": a, "y": b}, specs=specs),
        np.einsum("ijk,k->ij", np.stack((np.outer(a, b),) * 2), b),
    )


def test_literal_dynamic_domains_budgets_and_future():
    x = leaf("x")
    with pytest.raises(FormulaError, match="literal"):
        infer(Node("log", (constant(-1),)), {})
    with pytest.raises(FormulaError, match="numeric result"):
        evaluate(Node("div", (x, x)), {"x": np.array([0.0, 1.0])})
    with pytest.raises(FormulaError, match="future"):
        infer(x, {"x": Spec(lookahead=1)}, causal=True)
    with pytest.raises(FormulaError, match="cost"):
        infer(Node("outer", (x, x)), {"x": Spec((32,))}, max_cost=100)
    with pytest.raises(FormulaError, match="storage"):
        infer(x, {"x": Spec((32,))}, max_bytes=100)
    with pytest.raises(FormulaError, match="equal length"):
        infer(Node("dot", (x, leaf("y"))), {"x": Spec((32,)), "y": Spec((16,))})
    assert infer(Node("rank", (x,)), {"x": Spec((2, 2), "complex")}).differentiable is False
    assert constant(1) != constant(1 + 0j)


def test_batch_axis_preserved_for_mixed_logical_axes():
    x, v, matrix = map(leaf, ("x", "v", "matrix"))
    specs = {"x": Spec(), "v": Spec((2,)), "matrix": Spec((3, 2))}
    inputs = {
        "x": np.arange(4.0),
        "v": np.arange(8.0).reshape(4, 2),
        "matrix": np.arange(6.0).reshape(3, 2),
    }
    node = Node("matmul", (matrix, Node("add", (v, x))))
    values = evaluate(node, inputs, specs=specs)
    expected = np.stack([inputs["matrix"] @ (vector + value) for vector, value in zip(inputs["v"], inputs["x"])])
    np.testing.assert_allclose(values, expected)
    np.testing.assert_allclose(
        evaluate(Node("stack", (v, v)), inputs, specs=specs),
        np.stack((inputs["v"], inputs["v"]), axis=1),
    )


def test_typed_rank_unrank_resume_and_explicit_equivalence():
    x, y, vector = map(leaf, ("x", "y", "vector"))
    terminals = [x, y, vector, constant(2)]
    specs = {"x": Spec(), "y": Spec(), "vector": Spec((3,))}
    space = FormulaSpace(terminals, ["add", "sub", "sin", "norm", ("take", 2)], 2, 5, 3, specs)
    prefix = list(space.iter(0, 7))
    resumed = FormulaSpace(terminals, ["add", "sub", "sin", "norm", ("take", 2)], 2, 5, 3, specs)
    formulas = prefix + list(resumed.iter(7))
    assert len(set(formulas)) == len(formulas) == space.size
    assert [space.rank(node) for node in formulas] == list(range(space.size))
    for node in formulas:
        infer(node, specs)
    assert space.rank(Node("add", (x, y))) == space.rank(Node("add", (y, x)))
    assert space.rank(Node("sub", (x, y))) != space.rank(Node("sub", (y, x)))
    assert space.coverage(space.size)["coverage_percent"] == 100
    binary = FormulaSpace([x, y], ["add"], 1)
    assert binary.coverage(2) == {
        "domain_size": 5,
        "ordered_domain_size": 6,
        "removed_by_proven_commutativity": 1,
        "visited": 2,
        "unvisited": 3,
        "coverage_percent": 40,
    }


def test_implicit_many_component_search():
    terms = [leaf(f"bin{i}") for i in range(5000)]
    space = FormulaSpace(terms, ["add", "sub"], 4, 15, 8)
    assert space.size > 10 ** 30
    for index in (0, 4999, len(terms), space.size // 2, space.size - 1):
        assert space.rank(space.unrank(index)) == index
    assert space.coverage(0)["unvisited"] == space.size


def test_forward_mode_matches_finite_differences():
    x, v = leaf("x"), leaf("v")
    p, q = parameter(0), parameter(1)
    numerator = Node("sin", (Node("mul", (p, x)),))
    denominator = Node("add", (constant(1), Node("square", (q,))))
    scalar = Node("div", (numerator, denominator))
    vector = Node("mul", (v, scalar))
    formula = Node("norm", (vector,))
    specs = {"x": Spec(), "v": Spec((2,), "complex")}
    inputs = {"x": np.array([0.6, 1.1]), "v": np.array([[1 + 2j, 2], [1j, 3]])}
    coefficients = np.array([0.7, -0.5])
    values, gradient = value_and_grad(formula, inputs, coefficients, specs=specs)
    np.testing.assert_allclose(values, evaluate(formula, inputs, coefficients, specs=specs))
    for index in range(len(coefficients)):
        step = np.eye(len(coefficients))[index] * 1e-6
        upper = evaluate(formula, inputs, coefficients + step, specs=specs)
        lower = evaluate(formula, inputs, coefficients - step, specs=specs)
        np.testing.assert_allclose(gradient[:, index], (upper - lower) / (2e-6), rtol=1e-7, atol=1e-9)


def test_indexed_operator_json_resume_and_default_index_alias():
    import json

    x = leaf("x")
    specs = {"x": Spec((3,))}
    configured_ops = ["lag", ("lag", 1), ("lag", 2), ("take", 2)]
    original = FormulaSpace([x], configured_ops, 2, specs=specs)
    resumed = FormulaSpace([x], json.loads(json.dumps(configured_ops)), 2, specs=specs)
    assert original.size == resumed.size
    assert [node.to_dict() for node in original] == [node.to_dict() for node in resumed]
    assert original.rank(Node("lag", (x,))) == original.rank(Node("lag", (x,), 1))
    assert len(original.operators) == 3
    with pytest.raises(FormulaError, match="literal"):
        FormulaSpace([x], [["lag", -1]], 1, specs=specs)


def test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks(monkeypatch):
    from phonolab import ast

    x, y, z = map(leaf, ("x", "y", "z"))
    specs = {name: Spec() for name in ("x", "y", "z")}
    inputs = {"x": np.arange(5.0), "y": np.ones(5), "z": np.arange(1.0, 6.0)}
    first = Node("add", (x, y))
    second = Node("add", (x, z))
    bad = Node("div", (y, x))
    formula = Node("mul", (first, second))
    original = ast._apply
    calls = []

    def memory_limited(node, values, logical, xp, batch_ndim):
        calls.append((node.op, batch_ndim))
        if node.op == "add" and batch_ndim == 2:
            raise MemoryError("simulated multi-formula OOM")
        return original(node, values, logical, xp, batch_ndim)

    monkeypatch.setattr(ast, "_apply", memory_limited)
    results = ast.evaluate_many([first, second, formula, bad, constant(2)], inputs, specs, 5)
    assert isinstance(results[3], FormulaError)
    assert calls.count(("add", 2)) == 1
    assert calls.count(("add", 1)) == 2
    for node, result in zip([first, second, formula], results[:3]):
        np.testing.assert_array_equal(result, ast.evaluate(node, inputs, specs=specs))
    np.testing.assert_array_equal(results[4], np.full(5, 2.0))


def test_matrix_spectral_operations_and_temporal_relations():
    matrix, series = leaf("matrix"), leaf("series")
    values = np.array([[[3.0, 0.0], [1.0, 2.0]], [[2.0, 1.0], [0.0, 4.0]]])
    traces = np.array([[1.0, 3.0, 6.0], [2.0, 6.0, 7.0]])
    inputs = {"matrix": values, "series": traces}
    specs = {"matrix": Spec((2, 2)), "series": Spec((3,), lookback=2)}
    for operation, expected in (
        ("det", np.linalg.det(values)),
        ("rank", np.linalg.matrix_rank(values)),
        ("diag", np.diagonal(values, axis1=-2, axis2=-1)),
        ("eigvals", np.linalg.eigvals(values)),
        ("svdvals", np.linalg.svd(values, compute_uv=False)),
    ):
        node = Node("diagonal" if operation == "diag" else operation, (matrix,))
        np.testing.assert_allclose(evaluate(node, inputs, specs=specs), expected)
    np.testing.assert_allclose(evaluate(Node("lag", (series,), 2), inputs, specs=specs), [[0, 0, 1], [0, 0, 2]])
    np.testing.assert_allclose(evaluate(Node("diff", (series,)), inputs, specs=specs), [[0, 2, 3], [0, 4, 1]])
    np.testing.assert_allclose(
        evaluate(Node("autocorrelation", (series,), 1), inputs, specs=specs),
        np.mean(traces[:, :-1] * traces[:, 1:], axis=-1),
    )
