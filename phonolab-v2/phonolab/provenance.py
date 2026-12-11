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

DSR-09 (L15): "empty" means empty *of the revision*. Every entry stores its revision (:func:`tag_revisions`), the
record counts the entries of its own revision (:func:`revision_counts`), so a cache that holds only revision A
records the first revision B exactly as an empty cache would. Entries written before L15 have no stored revision
(*unattributed*): they make a new record COMPATIBLE_ASSUMED only when their origin is not verified (:func:`_origin`).
Records written before L15 keep their recorded status and say how they were counted.

DSR-25 (L17): the *content* of a saved archive (an event set, a stage C table) is bound to its identities by
:func:`content_digest` -- SHA-256 over every stored array (name, dtype, shape, bytes), written next to them at
save time. :func:`check_content` recomputes it on load: a value, a column assignment, a row index, a state or a
metadata row changed after saving is refused before the archive is used. The digest lives in the same archive:
it detects accidental mixing and edits, not a deliberate forgery (whoever rewrites the arrays can rewrite it).
An archive written before L17 has none: NOT_RECORDED (its content cannot be shown to be the produced one).
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np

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


#: DSR-09 (L15): how ``entries_at_record`` of a producer record was counted. Records written before L15 (column
#: NULL) counted every entry of the cache, of every revision -- kept as recorded, never reinterpreted
COUNTING_REVISION = "entries of the revision"
COUNTING_BEFORE_L15 = "every entry of the cache, all revisions (before L15)"
#: DSR-09 (L15): fields of a producer record copied into an event set / a stage C table -- the record only (stable:
#: the current counts grow with every write and would change the digest of an unchanged table on RESUME)
PRODUCER_RECORD_FIELDS = ("revision", "status", "cache_origin", "entries_at_record", "counting")


def tag_revisions(connection, table: str) -> None:
    """DSR-09 (L15): a ``revision`` column on the entry table of a cache. Entries written before L15 keep it NULL
    (their revision is not stored: *unattributed*); every entry written since carries its revision."""
    columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    if "revision" not in columns:
        with connection:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN revision TEXT")


def revision_counts(connection, table: str, revision: str) -> tuple[int, int]:
    """Entries of ``revision`` and unattributed entries (written before L15, revision unknown) of a cache."""
    own = connection.execute(f"SELECT COUNT(*) FROM {table} WHERE revision = ?", (revision,)).fetchone()[0]
    unattributed = connection.execute(f"SELECT COUNT(*) FROM {table} WHERE revision IS NULL").fetchone()[0]
    return int(own), int(unattributed)


def _origin(connection, unattributed: int) -> str:
    """DSR-09 (L15): were the unattributed entries (written before L15) written by recorded producers?

    VERIFIED when the cache held no entry at its first producer record: from then on every writer (PAS 8 and
    later) recorded and checked the producer of its revision before writing, so an unattributed entry belongs to
    a revision that has a record -- never to a revision recorded for the first time now. Before L15 the record
    counted every entry of the cache, so a producer_v2 record VERIFIED with 0 entries proves an empty cache at
    that moment. Otherwise (entries older than any record, PAS 8 records whose count was not kept, a cache with
    entries and no record at all): COMPATIBLE_ASSUMED -- an unattributed entry may be of any revision. Decided
    once and stored (``cache_origin``)."""
    connection.execute("CREATE TABLE IF NOT EXISTS cache_origin (status TEXT NOT NULL)")
    row = connection.execute("SELECT status FROM cache_origin").fetchone()
    if row is not None:
        return row[0]
    recorded = connection.execute("SELECT COUNT(*) FROM producer").fetchone()[0]
    if not recorded:
        status = "VERIFIED" if not unattributed else "COMPATIBLE_ASSUMED"
    else:
        empty = connection.execute("SELECT COUNT(*) FROM producer_v2 WHERE recorded_status = 'VERIFIED' "
                                   "AND entries_at_record = 0").fetchone()[0]
        status = "VERIFIED" if empty else "COMPATIBLE_ASSUMED"
    with connection:
        connection.execute("INSERT INTO cache_origin VALUES (?)", (status,))
    return status


def check_producer(connection, revision: str, code: str, entries: int, unattributed: int = 0) -> dict:
    """Guard of a measurement cache (module docstring). ``connection``: the cache's SQLite connection;
    ``revision``: the revision that is part of every key; ``code``: :func:`producer_fingerprint` (64 hex);
    ``entries``: stored entries **of this revision**; ``unattributed`` (DSR-09, L15): stored entries whose revision
    is not stored (written before L15). Raises :class:`ProducerChanged` on a changed or malformed stored
    fingerprint.

    Returns ``status`` VERIFIED (recorded while the cache held no entry of the revision: every entry was
    written by this code) or COMPATIBLE_ASSUMED (the cache already held entries of the revision when the producer
    was first recorded, or unattributed entries of unverified origin (:func:`_origin`) -- PAS 8 records included,
    whose entry count was not kept: their compatibility rests on the revision only), the full ``code`` and the
    counts. DSR-09: entries of *other* revisions have other keys and never change the status of this one; a record
    written before L15 (whose count included every revision) keeps its recorded status (``counting`` says how it
    was counted)."""
    if not valid_fingerprint(code):
        raise ValueError(f"invalid producer fingerprint {code!r}")
    connection.execute("CREATE TABLE IF NOT EXISTS producer (revision TEXT PRIMARY KEY, code TEXT)")
    connection.execute("CREATE TABLE IF NOT EXISTS producer_v2 (revision TEXT PRIMARY KEY, code TEXT, "
                       "recorded_status TEXT, entries_at_record INTEGER)")
    if "counting" not in {row[1] for row in connection.execute("PRAGMA table_info(producer_v2)")}:
        with connection:
            connection.execute("ALTER TABLE producer_v2 ADD COLUMN counting TEXT")
    origin = _origin(connection, int(unattributed))
    row = connection.execute("SELECT code, recorded_status, entries_at_record, counting FROM producer_v2 "
                             "WHERE revision = ?", (revision,)).fetchone()
    if row is None:
        legacy = connection.execute("SELECT code FROM producer WHERE revision = ?", (revision,)).fetchone()
        if legacy is not None:
            # PAS 8 record: the entries already present then were not counted -- assumed, never verified
            row = (legacy[0], "COMPATIBLE_ASSUMED", None, "not counted (PAS 8 record)")
        else:
            verified = not entries and (not unattributed or origin == "VERIFIED")
            row = (code, "VERIFIED" if verified else "COMPATIBLE_ASSUMED", int(entries), COUNTING_REVISION)
            with connection:
                connection.execute("INSERT INTO producer VALUES (?, ?)", (revision, code))
        status = compare_fingerprint(row[0], code)
        if status == "VERIFIED":
            with connection:
                connection.execute("INSERT OR IGNORE INTO producer_v2 VALUES (?, ?, ?, ?, ?)", (revision, *row))
    else:
        status = compare_fingerprint(row[0], code)
        row = (*row[:3], row[3] or COUNTING_BEFORE_L15)
    if status != "VERIFIED":
        raise ProducerChanged(f"the code producing the cached revision {revision} does not match its record "
                              f"({status}: {str(row[0])[:16]!r} -> {code[:16]}): its entries are not demonstrably "
                              "compatible -- change the revision (new keys) or use another cache")
    return {"status": row[1], "revision": revision, "code": code, "entries": int(entries),
            "unattributed_entries": int(unattributed), "cache_origin": origin,
            "entries_at_record": row[2], "counting": row[3],
            "rule": "VERIFIED: every entry of the revision written by this code; COMPATIBLE_ASSUMED: entries of the "
                    "revision older than the record, or entries without a stored revision of unverified origin "
                    "(compatibility by revision, not verified); entries of other revisions do not count"}


#: DSR-25 (L17): key of the stored content digest in an NPZ archive and the scheme that computes it
CONTENT_DIGEST_KEY = "content_digest"
CONTENT_SCHEME_KEY = "content_scheme"
CONTENT_SCHEME = "npz-arrays-sha256-v1"


class ContentMismatch(ValueError):
    """The arrays of an archive are not the ones its stored content digest was computed from."""


def content_digest(arrays: Mapping[str, np.ndarray]) -> str:
    """DSR-25 (L17): SHA-256 of every array of an archive except the digest itself -- name, dtype (with its byte
    order), shape and bytes, in name order. A changed value, column index, row index, state, name or metadata row
    changes it."""
    h = hashlib.sha256(CONTENT_SCHEME.encode())
    for name in sorted(arrays):
        if name in (CONTENT_DIGEST_KEY, CONTENT_SCHEME_KEY):
            continue
        array = np.ascontiguousarray(np.asarray(arrays[name]))
        if array.dtype.hasobject:
            raise TypeError(f"{name}: object arrays have no stable content digest")
        h.update(json.dumps([name, array.dtype.str, list(array.shape)]).encode() + b"\0")
        h.update(array.tobytes() + b"\0")
    return h.hexdigest()


def with_content_digest(arrays: dict) -> dict:
    """The arrays to save, with their content digest and its scheme."""
    return {**arrays, CONTENT_DIGEST_KEY: np.asarray(content_digest(arrays)),
            CONTENT_SCHEME_KEY: np.asarray(CONTENT_SCHEME)}


def check_content(arrays: Mapping[str, np.ndarray], source: str = "archive") -> dict:
    """DSR-25 (L17): ``{"status": "VERIFIED"}`` when the stored digest is the one recomputed from the loaded
    arrays; ``NOT_RECORDED`` for an archive written before L17 (no digest); raises :class:`ContentMismatch` when
    the digest differs, is malformed or comes from an unknown scheme."""
    if CONTENT_DIGEST_KEY not in arrays:
        return {"status": "NOT_RECORDED", "reason": f"{source}: no content digest (written before L17)"}
    stored = str(arrays[CONTENT_DIGEST_KEY])
    scheme = str(arrays[CONTENT_SCHEME_KEY]) if CONTENT_SCHEME_KEY in arrays else None
    if scheme != CONTENT_SCHEME:
        raise ContentMismatch(f"{source}: CONTENT_SCHEME_UNKNOWN ({scheme!r}, expected {CONTENT_SCHEME!r})")
    if not valid_fingerprint(stored):
        raise ContentMismatch(f"{source}: CONTENT_DIGEST_INVALID_STORED ({stored[:16]!r})")
    current = content_digest(arrays)
    if current != stored:
        raise ContentMismatch(f"{source}: CONTENT_DIGEST_MISMATCH -- the stored arrays (names, rows, columns, values, "
                              f"states, metadata) are not the ones saved (stored {stored[:12]}..., recomputed "
                              f"{current[:12]}...)")
    return {"status": "VERIFIED", "digest": stored, "scheme": scheme}


__all__ = ["ProducerChanged", "FINGERPRINT_STATUSES", "valid_fingerprint", "compare_fingerprint", "module_closure",
           "reached", "producer_fingerprint", "check_producer", "tag_revisions", "revision_counts",
           "COUNTING_REVISION", "COUNTING_BEFORE_L15", "PRODUCER_RECORD_FIELDS", "CONTENT_DIGEST_KEY",
           "CONTENT_SCHEME_KEY", "CONTENT_SCHEME", "ContentMismatch", "content_digest", "with_content_digest",
           "check_content"]
