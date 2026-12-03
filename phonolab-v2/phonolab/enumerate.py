"""Implicit rank/unrank for a finite typed expression grammar.

Depth counts edges from the root to its deepest leaf. The component budget
counts occurrences of input terminals, including repeated uses of one input.
Local swaps of mathematically commutative operators are the only algebraic
equivalence used to reduce the search domain.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
import math
from numbers import Integral
from typing import Any, Iterator, Mapping, Sequence

from .ast import COMMUTATIVE, OPERATORS, FormulaError, Node, Spec, infer, operation_spec, operator_descriptor


@dataclass(frozen=True, order=True)
class _Key:
    nodes: int
    depth: int
    components: int
    shape: tuple[int, ...]
    kind: str


@dataclass(frozen=True)
class _Rule:
    op: str
    value: Any
    children: tuple[_Key, ...]
    terminal_group: bool = False


@dataclass
class _Group:
    terminals: list[Node] = field(default_factory=list)
    rules: list[_Rule] = field(default_factory=list)
    offsets: list[int] = field(default_factory=list)
    index: dict[_Rule, int] = field(default_factory=dict)
    size: int = 0
    ordered_size: int = 0

    def append(self, rule: _Rule, size: int, ordered_size: int) -> None:
        self.offsets.append(self.size)
        self.index[rule] = self.size
        self.rules.append(rule)
        self.size += size
        self.ordered_size += ordered_size


def _pair_rank(first: int, second: int, size: int) -> int:
    return first * size - first * (first - 1) // 2 + second - first


def _pair_unrank(index: int, size: int) -> tuple[int, int]:
    # The prefix of row i is i*(2*size+1-i)/2. Integer sqrt gives a
    # candidate within one row; a correction avoids arbitrary precision float.
    edge = 2 * size + 1
    row = (edge - math.isqrt(edge * edge - 8 * index)) // 2
    if _pair_rank(row, row, size) > index:
        row -= 1
    return row, row + index - _pair_rank(row, row, size)


class FormulaSpace:
    """Rank valid shapes without instantiating the individual formula trees.

    Operators are names or (name, literal argument) pairs. The domain can
    include dtype-valid but semantically undefined trees (such as division by
    a signal whose value is zero). The evaluator reports these separately.
    """
    def __init__(
        self,
        terminals: Sequence[Node],
        operators: Sequence[str | tuple[str, Any]],
        max_depth: int,
        max_nodes: int | None = None,
        max_components: int | None = None,
        specs: Mapping[str, Spec] | None = None,
        parameter_count: int | None = None,
    ):
        if isinstance(max_depth, bool) or not isinstance(max_depth, Integral) or max_depth < 0:
            raise ValueError("Formula depth must be a nonnegative integer")
        self.max_depth = int(max_depth)
        self.terminals = tuple(dict.fromkeys(terminals))
        self.operators = tuple(dict.fromkeys(map(operator_descriptor, operators)))
        arity = max((OPERATORS[op] for op, _ in self.operators), default=0)
        if arity == 2:
            max_possible = (1 << (self.max_depth + 1)) - 1
        else:
            max_possible = self.max_depth + 1 if arity == 1 else 1
        self.max_nodes = max_possible if max_nodes is None else min(max_nodes, max_possible)
        self.max_components = self.max_nodes if max_components is None else max_components
        if self.max_nodes < 1 or self.max_components < 0:
            raise ValueError("Invalid formula node or component budget")
        if any(node.args or node.op not in {"input", "const", "param"} for node in self.terminals):
            raise ValueError("Grammar terminals must be input names, constants or parameters")
        input_specs = {node.value: Spec() for node in self.terminals if node.op == "input"} if specs is None else specs
        if parameter_count is None:
            parameter_count = max((node.value + 1 for node in self.terminals if node.op == "param"), default=0)

        self._groups: dict[_Key, _Group] = {}
        self._terminals: dict[Node, tuple[_Key, int]] = {}
        self._by_nodes: dict[int, list[_Key]] = {}
        self._operator_signatures: dict[tuple[Any, ...], tuple[tuple[int, ...], str] | None] = {}
        for node in self.terminals:
            spec = infer(node, input_specs, parameter_count)
            count = int(node.op == "input")
            if count > self.max_components:
                continue
            key = _Key(1, 0, count, spec.shape, spec.kind)
            group = self._group(key)
            self._terminals[node] = key, len(group.terminals)
            group.terminals.append(node)
        for key in self._by_nodes.get(1, ()):
            group = self._groups[key]
            group.append(_Rule("", None, (), True), len(group.terminals), len(group.terminals))
        for nodes in range(2, self.max_nodes + 1) if self.operators else ():
            for op, value in self.operators:
                if OPERATORS[op] == 1:
                    for key in self._by_nodes.get(nodes - 1, ()):
                        self._add(op, value, (key,))
                elif nodes >= 3:
                    for first_size in range(1, nodes - 1):
                        second_size = nodes - 1 - first_size
                        if op in COMMUTATIVE and first_size > second_size:
                            break
                        for first in self._by_nodes.get(first_size, ()):
                            for second in self._by_nodes.get(second_size, ()):
                                if op in COMMUTATIVE and first > second:
                                    continue
                                self._add(op, value, (first, second))
        self._keys = tuple(sorted(self._groups))
        self._offsets: list[int] = []
        self._key_offsets: dict[_Key, int] = {}
        self.size = 0
        self.ordered_size = 0
        for key in self._keys:
            group = self._groups[key]
            self._key_offsets[key] = self.size
            self._offsets.append(self.size)
            self.size += group.size
            self.ordered_size += group.ordered_size

    def _group(self, key: _Key) -> _Group:
        if key not in self._groups:
            self._groups[key] = _Group()
            self._by_nodes.setdefault(key.nodes, []).append(key)
        return self._groups[key]

    def _add(self, op: str, value: Any, keys: tuple[_Key, ...]) -> None:
        depth = max(key.depth for key in keys) + 1
        components = sum(key.components for key in keys)
        if depth > self.max_depth or components > self.max_components:
            return
        types = tuple((key.shape, key.kind) for key in keys)
        signature = (op, value, types)
        if signature not in self._operator_signatures:
            try:
                spec = operation_spec(op, [Spec(shape, kind) for shape, kind in types], value)
                self._operator_signatures[signature] = spec.shape, spec.kind
            except FormulaError:
                self._operator_signatures[signature] = None
        output = self._operator_signatures[signature]
        if output is None:
            return
        key = _Key(1 + sum(item.nodes for item in keys), depth, components, *output)
        children = [self._groups[child] for child in keys]
        size = math.prod(child.size for child in children)
        ordered_size = math.prod(child.ordered_size for child in children)
        if op in COMMUTATIVE and len(keys) == 2:
            if keys[0] == keys[1]:
                size = (size + children[0].size) // 2
            else:
                ordered_size *= 2
        self._group(key).append(_Rule(op, value, keys), size, ordered_size)

    def unrank(self, index: int) -> Node:
        if not 0 <= index < self.size:
            raise IndexError("Formula index is outside the configured finite domain")
        group_index = bisect_right(self._offsets, index) - 1
        return self._unrank_group(self._keys[group_index], index - self._offsets[group_index])

    def _unrank_group(self, key: _Key, index: int) -> Node:
        group = self._groups[key]
        rule_index = bisect_right(group.offsets, index) - 1
        rule = group.rules[rule_index]
        local = index - group.offsets[rule_index]
        if rule.terminal_group:
            return group.terminals[local]
        if len(rule.children) == 1:
            return Node(rule.op, (self._unrank_group(rule.children[0], local),), rule.value)
        first, second = rule.children
        if rule.op in COMMUTATIVE and first == second:
            a, b = _pair_unrank(local, self._groups[second].size)
        else:
            a, b = divmod(local, self._groups[second].size)
        return Node(rule.op, (self._unrank_group(first, a), self._unrank_group(second, b)), rule.value)

    def rank(self, node: Node) -> int:
        """Return the index, accepting a commutative permutation of its tree."""
        try:
            key, local = self._rank_group(node)
            return self._key_offsets[key] + local
        except (KeyError, FormulaError) as exc:
            raise ValueError(f"Formula lies outside the configured domain: {node}") from exc

    def _rank_group(self, node: Node) -> tuple[_Key, int]:
        if not node.args:
            return self._terminals[node]
        children = [self._rank_group(child) for child in node.args]
        if node.op in COMMUTATIVE:
            children.sort()
        keys = tuple(key for key, _ in children)
        spec = operation_spec(node.op, [Spec(key.shape, key.kind) for key in keys], node.value)
        key = _Key(
            1 + sum(child.nodes for child in keys),
            1 + max(child.depth for child in keys),
            sum(child.components for child in keys),
            spec.shape,
            spec.kind,
        )
        rule = _Rule(node.op, node.value, keys)
        offset = self._groups[key].index[rule]
        if len(children) == 1:
            return key, offset + children[0][1]
        a, b = children[0][1], children[1][1]
        second_count = self._groups[keys[1]].size
        local = _pair_rank(a, b, second_count) if node.op in COMMUTATIVE and keys[0] == keys[1] else a * second_count + b
        return key, offset + local

    def iter(self, start: int = 0, stop: int | None = None) -> Iterator[Node]:
        end = self.size if stop is None else min(stop, self.size)
        if not 0 <= start <= self.size or end < start:
            raise ValueError("Invalid finite enumeration range")
        return (self.unrank(index) for index in range(start, end))

    def __iter__(self) -> Iterator[Node]:
        return self.iter()

    def coverage(self, cursor: int) -> dict[str, int | float]:
        """Report canonical coverage assuming a committed contiguous cursor."""
        if not 0 <= cursor <= self.size:
            raise ValueError("Coverage cursor is outside the finite domain")
        return {
            "domain_size": self.size,
            "ordered_domain_size": self.ordered_size,
            "removed_by_proven_commutativity": self.ordered_size - self.size,
            "visited": cursor,
            "unvisited": self.size - cursor,
            "coverage_percent": 100.0 * (cursor / self.size) if self.size else 100.0,
        }
