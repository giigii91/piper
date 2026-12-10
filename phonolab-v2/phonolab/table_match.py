"""Univocal association of the rows of two tables (AR-09).

Comparing two revisions of a table (stage C / D, before / after) needs to know which row of one table describes the
same observation as a row of the other. A dictionary keyed by the file name keeps the *last* row of every name: two
segments of one file (two intervals) are then both compared with one old row, and two disjoint tables give an
empty comparison that an ``all(...)`` declares identical.

:func:`match_rows` associates rows only when the available information makes the association unique:

* rows are candidates when their segment id (``segment_id``, else ``file``) is equal and every identifying field
  (:data:`IDENTITY_FIELDS`) present and non-empty on *both* rows is equal (a field missing on one side cannot
  confirm or refute anything; it is counted as unverified);
* a connected group of candidates is a pair only when it is one old row and one new row; any other group (two new
  rows that fit one old row, two old rows that fit one new row, identical rows) is AMBIGUOUS and reported -- no row
  of it is paired;
* a new row whose id exists in the old table but whose identifying fields contradict every old row of that id is a
  CONFLICT (a different observation under the same name), never a pair.

The verdict separates "nothing in common" (``NO_OVERLAP``: zero comparisons) from equality: :func:`metadata_identical`
returns ``None`` when there is no pair, never ``True`` by an empty ``all``.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable, Mapping, Sequence

#: fields that identify the observation of a row beyond its id (interval, source, partition, audio identity)
IDENTITY_FIELDS = ("split", "source_record_id", "source", "start", "stop", "sample_rate", "source_pcm_sha256",
                   "segment_pcm_sha256")


def _row_id(item: Mapping) -> str:
    value = item.get("segment_id")
    if value in (None, ""):
        value = item.get("file", "")
    return str(value)


def _present(item: Mapping, name: str) -> bool:
    value = item.get(name)
    return value is not None and str(value) != "" and str(value).lower() != "nan"


@dataclass
class RowMatch:
    """Result of :func:`match_rows` (indices are row positions in the tables given)."""

    pairs: list[tuple[int, int]] = field(default_factory=list)          # (new row, old row)
    ambiguous: list[dict] = field(default_factory=list)                 # {"segment_id", "new": [...], "old": [...]}
    conflicts: list[dict] = field(default_factory=list)                 # {"segment_id", "new": i, "old": [...]}
    new_only: list[int] = field(default_factory=list)
    old_only: list[int] = field(default_factory=list)
    unverified_fields: dict[str, int] = field(default_factory=dict)     # pairs where a field was absent on a side
    new_rows: int = 0
    old_rows: int = 0

    @property
    def status(self) -> str:
        if self.ambiguous:
            return "AMBIGUOUS"
        if not self.pairs:
            return "NO_OVERLAP"
        if self.conflicts or self.new_only or self.old_only:
            return "PARTIAL"
        return "MATCHED"

    def summary(self) -> dict:
        return {"status": self.status, "new_rows": self.new_rows, "old_rows": self.old_rows,
                "pairs": len(self.pairs), "ambiguous_groups": len(self.ambiguous),
                "ambiguous_new_rows": sum(len(group["new"]) for group in self.ambiguous),
                "ambiguous_old_rows": sum(len(group["old"]) for group in self.ambiguous),
                "conflicts": len(self.conflicts), "new_only": len(self.new_only), "old_only": len(self.old_only),
                "unverified_fields": dict(sorted(self.unverified_fields.items())),
                "ambiguous_examples": self.ambiguous[:10], "conflict_examples": self.conflicts[:10]}


def match_rows(new_meta: Sequence[Mapping], old_meta: Sequence[Mapping], *, new_rows: Iterable[int] | None = None,
               old_rows: Iterable[int] | None = None, fields: Sequence[str] = IDENTITY_FIELDS) -> RowMatch:
    """Associate rows of ``new_meta`` with rows of ``old_meta`` (see the module docstring). ``new_rows`` /
    ``old_rows`` restrict the association to those row positions (e.g. the TRAIN rows); the result is the same
    whatever the order of the rows."""
    new_rows = list(range(len(new_meta))) if new_rows is None else [int(i) for i in new_rows]
    old_rows = list(range(len(old_meta))) if old_rows is None else [int(i) for i in old_rows]
    out = RowMatch(new_rows=len(new_rows), old_rows=len(old_rows))
    old_by_id: dict[str, list[int]] = defaultdict(list)
    for j in old_rows:
        old_by_id[_row_id(old_meta[j])].append(j)
    new_by_id: dict[str, list[int]] = defaultdict(list)
    for i in new_rows:
        new_by_id[_row_id(new_meta[i])].append(i)

    def compatible(a: Mapping, b: Mapping) -> bool:
        return all(str(a[name]) == str(b[name]) for name in fields if _present(a, name) and _present(b, name))

    unverified: dict[str, int] = defaultdict(int)
    matched_old: set[int] = set()
    for name in sorted(new_by_id):
        news, olds = new_by_id[name], old_by_id.get(name, [])
        if not olds:
            out.new_only += news
            continue
        candidates = {i: [j for j in olds if compatible(new_meta[i], old_meta[j])] for i in news}
        for i, found in candidates.items():
            if not found:
                out.conflicts.append({"segment_id": name, "new": i, "old": list(olds)})
        # connected groups of the candidate graph (new rows and old rows of this id)
        parent: dict[tuple[str, int], tuple[str, int]] = {}

        def find(x):
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for i, found in candidates.items():
            for j in found:
                parent[find(("new", i))] = find(("old", j))
        groups: dict[tuple[str, int], dict[str, list[int]]] = defaultdict(lambda: {"new": [], "old": []})
        for i, found in candidates.items():
            if found:
                groups[find(("new", i))]["new"].append(i)
        for j in olds:
            if ("old", j) in parent:
                groups[find(("old", j))]["old"].append(j)
        for group in groups.values():
            group["new"].sort()
            group["old"].sort()
            matched_old.update(group["old"])
            if len(group["new"]) == 1 and len(group["old"]) == 1:
                i, j = group["new"][0], group["old"][0]
                out.pairs.append((i, j))
                for field_name in fields:
                    if _present(new_meta[i], field_name) != _present(old_meta[j], field_name):
                        unverified[field_name] += 1
            else:
                out.ambiguous.append({"segment_id": name, **group})
    out.old_only = sorted(j for j in old_rows if j not in matched_old)
    out.pairs.sort()
    out.new_only.sort()
    out.unverified_fields = dict(unverified)
    return out


def metadata_identical(new_meta: Sequence[Mapping], old_meta: Sequence[Mapping], match: RowMatch) -> bool | None:
    """Are the metadata of every associated pair identical? ``None`` when nothing was associated (no overlap or
    only ambiguity) -- an absence of comparisons is never reported as equality."""
    if not match.pairs:
        return None
    return all(dict(new_meta[i]) == dict(old_meta[j]) for i, j in match.pairs)
