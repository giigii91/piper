import numpy as np
import pytest

from phonolab.ast import Node, Spec, leaf
from phonolab.enumerate import FormulaSpace
from phonolab.simplify import fingerprint, simplify, verify_equivalence

SPECS = {"x": Spec((5,), "complex"), "r": Spec((5,), "real"), "m": Spec((3, 3), "real")}


def n(op, *args, value=None):
    return Node(op, tuple(args), value)


@pytest.mark.parametrize("before, after", [
    (n("abs", n("abs", leaf("x"))), n("abs", leaf("x"))),
    (n("neg", n("neg", leaf("r"))), leaf("r")),
    (n("conj", n("conj", leaf("x"))), leaf("x")),
    (n("abs", n("neg", leaf("x"))), n("abs", leaf("x"))),
    (n("abs", n("conj", leaf("x"))), n("abs", leaf("x"))),
    (n("abs", n("square", leaf("r"))), n("square", leaf("r"))),
    (n("conj", leaf("r")), leaf("r")),
    (n("maximum", leaf("r"), leaf("r")), leaf("r")),
    (n("trace", n("transpose", leaf("m"))), n("trace", leaf("m"))),
    (n("transpose", n("transpose", leaf("m"))), leaf("m")),
    (n("norm", n("neg", leaf("x"))), n("norm", leaf("x"))),
])
def test_exact_rules_are_bit_identical(before, after):
    simplified, kind = simplify(before, SPECS)
    assert simplified == after and kind == "exact"
    report = verify_equivalence(before, after, SPECS, exact=True)
    assert report["equivalent"], report


def test_algebraic_rules_are_reported_but_not_exact():
    node = n("sqrt", n("square", leaf("r")))
    assert simplify(node, SPECS) == (node, None)
    simplified, kind = simplify(node, SPECS, algebraic=True)
    assert simplified == n("abs", leaf("r")) and kind == "algebraic"
    assert verify_equivalence(node, simplified, SPECS, exact=False)["equivalent"]


def test_non_identities_are_not_rewritten_and_are_detected():
    node = n("abs", n("square", leaf("x")))  # complex square is not nonnegative
    assert simplify(node, SPECS) == (node, None)
    assert not verify_equivalence(n("abs", leaf("r")), leaf("r"), SPECS)["equivalent"]


def test_fingerprint_separates_different_formulas_and_matches_equivalent_ones():
    a = fingerprint(n("abs", n("neg", leaf("x"))), SPECS)
    b = fingerprint(n("abs", leaf("x")), SPECS)
    c = fingerprint(n("square", n("abs", leaf("x"))), SPECS)
    assert a == b and a != c


def test_every_exact_simplification_of_the_grammar_stays_in_the_grammar():
    specs = {"x": Spec((4,), "complex")}
    space = FormulaSpace([leaf("x")], ["abs", "neg", "conj", "norm", "square", "add", "mul"], 3, specs=specs)
    reduced = 0
    for node in space:
        simplified, kind = simplify(node, specs)
        if kind:
            reduced += 1
            # Fewer nodes, same grammar: enumerated before the original.
            assert space.rank(simplified) < space.rank(node)
    assert reduced > 0
