"""D10 (requirements 16 / 33): code identity of cached results.

* :func:`module_closure` -- a module and every ``phonolab`` module it imports, directly or transitively (the
  sources are parsed, nothing is imported);
* :func:`producer_fingerprint` -- SHA-256 of the code that *produces* a cached measurement: the whole source
  of the measurement modules (and of their imports) and, inside a module that also holds code which does not
  produce the cached values (the stored events and the features derived from them live in one module), only
  the functions, classes and module constants reached from the producing entry points (AST call graph);
* :func:`check_producer` -- the guard of a measurement cache keyed by revisions: the fingerprint of the code
  that wrote the entries of one revision is stored with the entries; the same revision with another
  producing code is refused (the entries are then not demonstrably compatible: the revision must change,
  which changes every key). Entries whose producing code is unchanged stay usable -- nothing compatible is
  recomputed.
"""

from __future__ import annotations

import ast
import hashlib
import re
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parent

_IMPORT = re.compile(r"^\s*(?:from\s+(?:\.|phonolab\.?)([\w.]*)\s+import\s+([^#\n]+)|import\s+phonolab\.([\w.]+))", re.M)


class ProducerChanged(RuntimeError):
    """The code producing a cached revision changed without a new revision."""


def module_closure(modules: Sequence[str]) -> list[str]:
    """``modules`` and every ``phonolab`` module they import, directly or transitively (``from .x import``,
    ``from . import x``, ``from phonolab.x import``, imports inside functions included)."""
    seen, todo = set(), list(modules)
    while todo:
        name = todo.pop()
        if name in seen or not (ROOT / f"{name}.py").exists():
            continue
        seen.add(name)
        for package_from, names, plain in _IMPORT.findall((ROOT / f"{name}.py").read_text(encoding="utf-8")):
            if plain:
                todo.append(plain.split(".")[0])
            elif package_from:
                todo.append(package_from.split(".")[0])
            else:  # from . import a, b as c
                todo += [part.strip().split(" ")[0].strip("()") for part in names.split(",") if part.strip()]
    return sorted(seen)


def _definitions(module: str) -> tuple[str, dict]:
    source = (ROOT / f"{module}.py").read_text(encoding="utf-8")
    out = {}
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out[node.name] = node
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                if isinstance(target, ast.Name):
                    out[target.id] = node
    return source, out


def reached(roots: Sequence[tuple[str, str]], local: Sequence[str]) -> list[tuple[str, str]]:
    """Definitions of the ``local`` modules reached from ``roots`` (``(module, name)``): every name a reached
    definition loads, resolved in its own module first, then in the other ``local`` modules (an unresolved
    name belongs to a whole-source module or to a library)."""
    defs = {m: _definitions(m)[1] for m in local}
    seen, todo = set(), list(roots)
    while todo:
        module, name = todo.pop()
        if (module, name) in seen or name not in defs.get(module, {}):
            continue
        seen.add((module, name))
        for node in ast.walk(defs[module][name]):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                owner = next((m for m in (module, *local) if node.id in defs[m]), None)
                if owner is not None:
                    todo.append((owner, node.id))
    return sorted(seen)


def producer_fingerprint(roots: Sequence[tuple[str, str]], local: Sequence[str], whole: Sequence[str]) -> str:
    """SHA-256 of the whole sources of :func:`module_closure` (``whole``) and of the source of every definition
    of the ``local`` modules reached from ``roots`` (:func:`reached`)."""
    h = hashlib.sha256()
    for name in module_closure(whole):
        if name in local:
            continue
        h.update(f"module:{name}\n".encode())
        h.update((ROOT / f"{name}.py").read_bytes())
    sources = {m: _definitions(m) for m in local}
    for module, name in reached(roots, local):
        source, defs = sources[module]
        h.update(f"def:{module}.{name}\n".encode())
        h.update((ast.get_source_segment(source, defs[name]) or "").encode())
    return h.hexdigest()


def check_producer(connection, revision: str, code: str, entries: int) -> dict:
    """Guard of a measurement cache (module docstring). ``connection``: the cache's SQLite connection;
    ``revision``: the revision that is part of every key; ``code``: :func:`producer_fingerprint`;
    ``entries``: stored entries (for the report). Raises :class:`ProducerChanged` on a mismatch."""
    connection.execute("CREATE TABLE IF NOT EXISTS producer (revision TEXT PRIMARY KEY, code TEXT)")
    row = connection.execute("SELECT code FROM producer WHERE revision = ?", (revision,)).fetchone()
    if row is None:
        with connection:
            connection.execute("INSERT INTO producer VALUES (?, ?)", (revision, code))
        # entries written before the guard existed: their compatibility rests on the revision (and on the
        # static check of the producing code since that revision, docs/pasi/PAS-8.md)
        return {"status": "RECORDED" if not entries else "RECORDED_WITH_EARLIER_ENTRIES", "revision": revision,
                "code": code[:16], "entries": int(entries)}
    if row[0] != code:
        raise ProducerChanged(f"the code producing the cached revision {revision} changed ({row[0][:16]} -> "
                              f"{code[:16]}): its entries are not demonstrably compatible -- change the revision "
                              "(new keys) or use another cache")
    return {"status": "VERIFIED", "revision": revision, "code": code[:16], "entries": int(entries)}


__all__ = ["ProducerChanged", "module_closure", "reached", "producer_fingerprint", "check_producer"]
