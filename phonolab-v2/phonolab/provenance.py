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

D11 (PAS 9): a fingerprint is the full SHA-256 (64 lowercase hex digits, :func:`valid_fingerprint`); every
comparison is exact (:func:`compare_fingerprint`) -- an empty, truncated or malformed value is INVALID, never a
prefix that matches everything. Verified provenance and assumed compatibility are kept apart: the entries a
cache held when its producer was first recorded were written by code nobody recorded -- their status stays
COMPATIBLE_ASSUMED (reported, never VERIFIED); a cache recorded empty is VERIFIED from then on.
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


_FINGERPRINT = re.compile(r"^[0-9a-f]{64}$")
#: D11: statuses of a stored fingerprint against the current one
FINGERPRINT_STATUSES = ("VERIFIED", "CHANGED", "INVALID_STORED", "NOT_RECORDED")


def valid_fingerprint(value) -> bool:
    """A full SHA-256 hex digest (64 lowercase hex digits); anything else (empty, truncated, other) is invalid."""
    return isinstance(value, str) and bool(_FINGERPRINT.match(value))


def compare_fingerprint(stored, current: str) -> str:
    """Exact comparison of a stored fingerprint with the current one (D11): VERIFIED (equal), CHANGED,
    INVALID_STORED (malformed, empty or truncated: never accepted) or NOT_RECORDED (``None``)."""
    if not valid_fingerprint(current):
        raise ValueError(f"invalid current fingerprint {current!r}")
    if stored is None:
        return "NOT_RECORDED"
    if not valid_fingerprint(stored):
        return "INVALID_STORED"
    return "VERIFIED" if stored == current else "CHANGED"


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
    ``revision``: the revision that is part of every key; ``code``: :func:`producer_fingerprint` (64 hex);
    ``entries``: stored entries. Raises :class:`ProducerChanged` on a changed or malformed stored fingerprint.

    Returns ``status`` VERIFIED (recorded while the cache held no entry of the revision: every entry was
    written by this code) or COMPATIBLE_ASSUMED (the cache already held entries when the producer was first
    recorded -- PAS 8 records included, whose entry count was not kept: their compatibility rests on the
    revision only), the full ``code`` and the counts."""
    if not valid_fingerprint(code):
        raise ValueError(f"invalid producer fingerprint {code!r}")
    connection.execute("CREATE TABLE IF NOT EXISTS producer (revision TEXT PRIMARY KEY, code TEXT)")
    connection.execute("CREATE TABLE IF NOT EXISTS producer_v2 (revision TEXT PRIMARY KEY, code TEXT, "
                       "recorded_status TEXT, entries_at_record INTEGER)")
    row = connection.execute("SELECT code, recorded_status, entries_at_record FROM producer_v2 WHERE revision = ?",
                             (revision,)).fetchone()
    if row is None:
        legacy = connection.execute("SELECT code FROM producer WHERE revision = ?", (revision,)).fetchone()
        if legacy is not None:
            # PAS 8 record: the entries already present then were not counted -- assumed, never verified
            row = (legacy[0], "COMPATIBLE_ASSUMED", None)
        else:
            row = (code, "VERIFIED" if not entries else "COMPATIBLE_ASSUMED", int(entries))
            with connection:
                connection.execute("INSERT INTO producer VALUES (?, ?)", (revision, code))
        status = compare_fingerprint(row[0], code)
        if status == "VERIFIED":
            with connection:
                connection.execute("INSERT OR IGNORE INTO producer_v2 VALUES (?, ?, ?, ?)", (revision, *row))
    else:
        status = compare_fingerprint(row[0], code)
    if status != "VERIFIED":
        raise ProducerChanged(f"the code producing the cached revision {revision} does not match its record "
                              f"({status}: {str(row[0])[:16]!r} -> {code[:16]}): its entries are not demonstrably "
                              "compatible -- change the revision (new keys) or use another cache")
    return {"status": row[1], "revision": revision, "code": code, "entries": int(entries),
            "entries_at_record": row[2],
            "rule": "VERIFIED: every entry written by this code; COMPATIBLE_ASSUMED: entries older than the record "
                    "(compatibility by revision, not verified)"}


__all__ = ["ProducerChanged", "FINGERPRINT_STATUSES", "valid_fingerprint", "compare_fingerprint", "module_closure",
           "reached", "producer_fingerprint", "check_producer"]
