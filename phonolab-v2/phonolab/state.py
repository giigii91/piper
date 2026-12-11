"""Transactional research journal. A batch and its cursor commit together."""

import csv
import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path

from . import ALGORITHM_REVISION, __version__


def json_text(value, *, indent=None):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=indent, allow_nan=False)


def digest(value):
    return hashlib.sha256(json_text(value).encode("utf-8")).hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as file:
        file.write(json_text(value, indent=2) + "\n")
        file.flush()
        os.fsync(file.fileno())
    temporary.replace(path)


# Engine statistics are monotone counters unless listed here. Counters may appear at any
# time (the CUDA pipeline creates ``stream_launches``, ``stream_slot_waits``,
# ``pinned_upload_bytes``, ``async_downloads``... on first use): a key absent from the
# previous snapshot counts from zero.
GAUGE_STATS = frozenset({"cache_bytes"})                     # current level: not accumulated
MAXIMUM_STATS = frozenset({"incremental_max_check_error"})   # running maximum: accumulated by max


def stats_delta(prior, current):
    """``(counters, maxima)`` accumulated between two snapshots of engine statistics.

    * counters: ``current - prior`` with missing prior keys taken as 0; a counter
      lower than before (engine recreated) contributes its current value;
    * maxima: the current running maximum (combined with ``max`` when stored);
    * gauges and non-numeric entries are not accumulated.
    """
    counters, maxima = {}, {}
    for key, value in current.items():
        if key in GAUGE_STATS or isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if key in MAXIMUM_STATS:
            maxima[key] = value
            continue
        before = prior.get(key, 0)
        before = before if isinstance(before, (int, float)) and not isinstance(before, bool) else 0
        counters[key] = value - before if value >= before else value
    return counters, maxima


class Journal:
    def __init__(self, path, *, create=False):
        self.path = Path(path)
        if create:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        elif not self.path.is_file():
            raise FileNotFoundError(f"Jurnal inexistent: {self.path}")
        self.conn = sqlite3.connect(self.path, timeout=30)
        self.conn.row_factory = sqlite3.Row
        if create:
            self.conn.executescript("""
                PRAGMA journal_mode = WAL;
                PRAGMA synchronous = FULL;
                CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS trials (
                    sequence INTEGER PRIMARY KEY,
                    signature TEXT NOT NULL UNIQUE,
                    finite_index TEXT UNIQUE,
                    mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    score REAL,
                    record TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS rank_trials ON trials(score DESC);
            """)

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def get(self, key, default=None):
        row = self.conn.execute("SELECT value FROM metadata WHERE key=?", (key,)).fetchone()
        return default if row is None else json.loads(row[0])

    def _set(self, key, value):
        self.conn.execute(
            "INSERT INTO metadata VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json_text(value)),
        )

    def initialize(self, config, training_identity, input_roots, domain):
        existing = self.get("config")
        if existing is not None:
            if existing != config or self.get("training_identity") != training_identity or self.get("domain") != domain:
                raise ValueError("Configurația sau partițiile TRAIN/VALIDATION diferă. Jurnalul original este păstrat.")
            if self.get("version") != __version__:
                raise ValueError("Versiunea algoritmului diferă de versiunea jurnalului.")
            if self.get("algorithm_revision") != ALGORITHM_REVISION:
                raise ValueError(
                    f"Revizia algoritmului de optimizare diferă (jurnal: {self.get('algorithm_revision') or 'anterioară'}, "
                    f"curentă: {ALGORITHM_REVISION}). Rezultatele vechi nu sunt amestecate cu cele noi: porniți "
                    "cercetarea într-un director nou cu --from-results <director vechi> pentru reevaluarea acelorași formule.")
            return
        with self.conn:
            for key, value in {
                "version": __version__, "algorithm_revision": ALGORITHM_REVISION, "created_at": time.time(), "config": config,
                "training_identity": training_identity, "input_roots": input_roots,
                "domain": domain, "cursor": 0, "evolution": None,
                "counts": {"batches": 0},
            }.items():
                self._set(key, value)

    def seen(self, *, signature=None, finite_index=None):
        if signature is not None:
            return self.conn.execute("SELECT 1 FROM trials WHERE signature=?", (signature,)).fetchone() is not None
        return self.conn.execute("SELECT 1 FROM trials WHERE finite_index=?", (str(finite_index),)).fetchone() is not None

    def commit(self, records, cursor, evolution, *, counts=None, maxima=None, expected_cursor=None):
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            if expected_cursor is not None and self.get("cursor") != expected_cursor:
                raise RuntimeError("Cursorul a fost modificat de alt proces.")
            self.conn.executemany("""
                INSERT INTO trials(signature,finite_index,mode,status,score,record) VALUES(?,?,?,?,?,?)
            """, [
                (record["signature"], None if record["finite_index"] is None else str(record["finite_index"]),
                 record["mode"], record["status"], record.get("score"), json_text(record))
                for record in records
            ])
            self._set("cursor", cursor)
            self._set("evolution", evolution)
            previous = self.get("counts", {})
            previous["batches"] = previous.get("batches", 0) + 1
            for key, value in (counts or {}).items():
                previous[key] = previous.get(key, 0) + value
            for key, value in (maxima or {}).items():
                previous[key] = max(previous.get(key, value), value)
            self._set("counts", previous)

    def release_inconclusive(self):
        """Release the trials whose optimization was inconclusive, exactly as software errors are released."""
        return self.release_software_errors(status="optimization_inconclusive", counter="inconclusive_retried")

    def release_software_errors(self, status="software_error", counter="software_errors_retried"):
        """Move the trials that ended in a software error to ``software_error_history``; return their records.

        The released formulas are no longer ``seen`` and are evaluated again;
        their earlier records (traceback, stage, version) stay in the history
        table and are counted in ``software_errors_retried``. The returned list
        also holds formulas released by an earlier, interrupted retry that were
        not journaled again (crash-safe: a release is never lost). A recorded
        systematic stop moves to ``software_error_stops``.
        """
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS software_error_history (
                    id INTEGER PRIMARY KEY, released_at REAL NOT NULL, signature TEXT NOT NULL,
                    finite_index TEXT, record TEXT NOT NULL)
            """)
            rows = self.conn.execute(
                "SELECT signature, finite_index, record FROM trials WHERE status=? ORDER BY sequence", (status,)
            ).fetchall()
            now = time.time()
            self.conn.executemany(
                "INSERT INTO software_error_history(released_at, signature, finite_index, record) VALUES(?,?,?,?)",
                [(now, row["signature"], row["finite_index"], row["record"]) for row in rows])
            self.conn.execute("DELETE FROM trials WHERE status=?", (status,))
            counts = self.get("counts", {})
            counts[counter] = counts.get(counter, 0) + len(rows)
            self._set("counts", counts)
            stopped = self.get("stopped_for_software_error") if status == "software_error" else None
            if stopped:
                self._set("software_error_stops", [*self.get("software_error_stops", []), stopped])
                self._set("stopped_for_software_error", None)
            pending = self.conn.execute("""
                SELECT record FROM software_error_history AS h
                 WHERE id = (SELECT MAX(id) FROM software_error_history WHERE signature = h.signature)
                   AND NOT EXISTS (SELECT 1 FROM trials WHERE trials.signature = h.signature)
                 ORDER BY id
            """).fetchall()
        return [json.loads(row[0]) for row in pending]

    def software_error_history(self):
        exists = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='software_error_history'").fetchone()
        if not exists:
            return []
        return [json.loads(row[0]) for row in self.conn.execute(
            "SELECT record FROM software_error_history ORDER BY id")]

    def best(self, signature=None, *, production=False):
        if signature is not None:
            row = self.conn.execute("SELECT record FROM trials WHERE signature=?", (signature,)).fetchone()
            result = None if row is None else json.loads(row[0])
            return result if not production or (result and result["status"] == "independently_validated") else None
        selector = "AND status = 'independently_validated'" if production else ""
        row = self.conn.execute(f"""
            SELECT record FROM trials WHERE score IS NOT NULL AND json_extract(record,'$.model') IS NOT NULL
            {selector}
            ORDER BY CASE status WHEN 'independently_validated' THEN 0
                                 WHEN 'experimental_invariant' THEN 1
                                 ELSE CASE WHEN json_extract(record,'$.discriminatory') = 1 THEN 2
                                           WHEN status = 'promising_candidate' THEN 3
                                           WHEN status = 'partially_stable' THEN 4
                                           WHEN status = 'insufficient_evidence' THEN 5 ELSE 6 END END,
                     score DESC, sequence LIMIT 1
        """).fetchone()
        return None if row is None else json.loads(row[0])

    def ranked(self, limit):
        rows = self.conn.execute("""
            SELECT record FROM trials WHERE json_extract(record,'$.model') IS NOT NULL
            ORDER BY CASE status WHEN 'independently_validated' THEN 0 WHEN 'experimental_invariant' THEN 1
                                 WHEN 'promising_candidate' THEN 2 ELSE 3 END,
                     score DESC, sequence LIMIT ?
        """, (limit,))
        return [json.loads(row[0]) for row in rows]

    def update_assessment(self, signature, status, assessment):
        row = self.best(signature)
        row.update(status=status, acceptance=assessment)
        self.conn.execute("UPDATE trials SET status=?,record=? WHERE signature=?",
                          (status, json_text(row), signature))

    def trials(self):
        for row in self.conn.execute("SELECT record FROM trials ORDER BY sequence"):
            yield json.loads(row[0])

    def summary(self):
        domain = self.get("domain", {})
        size = domain.get("size", 0)
        row = self.conn.execute("""
            SELECT COUNT(*) AS trials, COUNT(score) AS scored, COUNT(finite_index) AS finite_attempted,
                   COUNT(CASE WHEN finite_index IS NOT NULL AND score IS NOT NULL THEN 1 END) AS finite_evaluated
              FROM trials
        """).fetchone()
        statuses = dict(self.conn.execute("SELECT status, COUNT(*) FROM trials GROUP BY status"))
        modes = dict(self.conn.execute("SELECT mode, COUNT(*) FROM trials GROUP BY mode"))
        return {
            "version": self.get("version"), "created_at": self.get("created_at"),
            "configuration": self.get("config"), "domain": domain, "coverage": {
                "size": size, "cursor": self.get("cursor"), "attempted": row["finite_attempted"],
                "evaluated": row["finite_evaluated"], "unattempted": size - row["finite_attempted"],
                "attempted_percent": 100 * (row["finite_attempted"] / size) if size else 0,
                "evaluated_percent": 100 * (row["finite_evaluated"] / size) if size else 0,
            },
            "totals": {**self.get("counts", {}), "trials": row["trials"], "scored": row["scored"]},
            "statuses": statuses, "modes": modes,
            "hardware_last_run": self.get("hardware_last_run"), "inherited_from": self.get("inherited_from"),
            "independent": self.get("independent"), "replay_archive": self.get("replay_archive"),
            # EN-02 (L14): identity version of the terminal names (absent in the domain = 1, before L14) and the
            # old names an extension could not translate because distinct selectors shared them
            "terminal_identity": {"version": domain.get("terminal_identity", 1) if domain else None,
                                  "ambiguities": self.get("terminal_identity_ambiguities")},
            "profile_last_run": self.get("profile_last_run"),
            # Internal defects, kept apart from mathematical rejections.
            "software_errors": {"current": statuses.get("software_error", 0),
                                "retried": self.get("counts", {}).get("software_errors_retried", 0),
                                "last_run": self.get("software_errors_last_run"),
                                "stopped": self.get("stopped_for_software_error"),
                                "earlier_stops": len(self.get("software_error_stops") or [])},
            "calibration_current": (self.get("calibration", {}).get("scoped_trials") == row["trials"]),
            # Optimization failures, kept apart from mathematical rejections and re-evaluable.
            "optimization_inconclusive": {"current": statuses.get("optimization_inconclusive", 0),
                                          "retried": self.get("counts", {}).get("inconclusive_retried", 0)},
            "algorithm_revision": self.get("algorithm_revision"),
            # What "speaker" means in every per-speaker statistic of this journal (stage B).
            "speaker_analysis": (self.get("provenance") or {}).get("speaker_analysis"),
        }

    REPORT_FIELDS = ["signature", "finite_index", "mode", "status", "score", "expression", "error", "cost", "bytes"]

    def append_reports(self, directory, records, *, audit=True):
        """Incremental reports during a run (also RESUME): append the new rows, rewrite only audit.json.

        ``formulas.csv`` receives the rows of the batch just committed (the file
        is never rewritten here, so a large journal costs only the new rows);
        ``audit.json`` is replaced atomically. ``write_reports`` at the end of
        the run rewrites every report in journal order.
        """
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        csv_file = directory / "formulas.csv"
        new = not csv_file.exists() or csv_file.stat().st_size == 0
        with csv_file.open("a", newline="", encoding="utf-8-sig" if new else "utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=self.REPORT_FIELDS, extrasaction="ignore")
            if new:
                writer.writeheader()
            for record in records:
                writer.writerow(record)
            file.flush()
            os.fsync(file.fileno())
        if audit:
            summary = self.summary()
            summary["report"] = {"kind": "incremental", "updated_at": time.time(),
                                 "note": "formulas.csv conține rândurile comise până acum; rapoartele complete "
                                         "se rescriu la sfârșitul rulării"}
            write_json(directory / "audit.json", summary)
        return len(records)

    def write_reports(self, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        summary = self.summary()
        summary["best"] = self.best()
        write_json(directory / "audit.json", summary)
        write_json(directory / "provenance.json", self.get("provenance", {}))
        archive = directory / "archive"
        archive.mkdir(exist_ok=True)
        from contextlib import ExitStack

        categories = ("raw_properties", "intermediate_relations", "experimental_formulas", "discriminatory_candidates",
                      "accepted_invariants", "independently_validated", "rejected", "insufficient_evidence",
                      "software_errors", "optimization_inconclusive")
        csv_file = directory / "formulas.csv"
        temp = csv_file.with_suffix(".tmp")
        with ExitStack() as stack:
            file = stack.enter_context(temp.open("w", newline="", encoding="utf-8-sig"))
            handles = {key: stack.enter_context((archive / f"{key}.jsonl.tmp").open("w", encoding="utf-8"))
                       for key in categories}
            writer = csv.DictWriter(file, fieldnames=self.REPORT_FIELDS, extrasaction="ignore")
            writer.writeheader()
            accepted = []
            for trial in self.trials():
                writer.writerow(trial)
                status = trial["status"]
                summary_row = {key: trial[key] for key in ("signature", "ast", "expression", "status", "finite_index")}
                tags = ["raw_properties" if trial.get("nodes", 1) == 1 else "intermediate_relations"]
                if "score" in trial:
                    tags.append("experimental_formulas")
                if trial.get("discriminatory"):
                    tags.append("discriminatory_candidates")
                if status in {"experimental_invariant", "independently_validated"}:
                    tags.append("accepted_invariants")
                if status in {"rejected", "insufficient_evidence", "independently_validated", "optimization_inconclusive"}:
                    tags.append(status)
                for tag in tags:
                    handles[tag].write(json_text(summary_row) + "\n")
                if status == "software_error":
                    # Full report: type, message, stage, formula, traceback, version.
                    handles["software_errors"].write(json_text({**summary_row, "software_error": trial.get("software_error")}) + "\n")
                if trial["status"] in {"experimental_invariant", "independently_validated"}:
                    accepted.append(trial)
        temp.replace(csv_file)
        for key in categories:
            (archive / f"{key}.jsonl.tmp").replace(archive / f"{key}.jsonl")
        write_json(directory / "accepted.json", accepted)
        coverage = summary["coverage"]
        lines = [
            "# Auditul cercetării", "",
            f"- Formule în jurnal {summary['totals']['trials']}",
            f"- Indexuri finite încercate {coverage['attempted']} din {coverage['size']}",
            f"- Indexuri cu scor {coverage['evaluated']}",
            f"- Indexuri finite neîncercate {coverage['unattempted']}",
            f"- Procent efectiv evaluat {coverage['evaluated_percent']:.8g}%", "",
        ]
        for status, count in sorted(summary["statuses"].items()):
            lines.append(f"- {status} {count}")
        software = summary["software_errors"]
        lines += ["", "## Erori software (nu sunt respingeri matematice)", "",
                  f"- Formule cu eroare software în jurnal {software['current']}",
                  f"- Formule reevaluate după erori software {software['retried']}"]
        if software["stopped"]:
            stop = software["stopped"]
            lines.append(f"- Cercetare oprită: defect sistematic {stop['fingerprint']} ({stop['count']} formule, "
                         f"etapa {stop['stage']}): {stop['type']}: {stop['message']}")
        if software["current"]:
            lines.append("- Detalii complete (traceback, etapă, formulă): archive/software_errors.jsonl")
        inconclusive = summary["optimization_inconclusive"]
        lines += ["", "## Optimizare neconcludentă (nu sunt respingeri matematice)", "",
                  f"- Formule cu optimizare neconcludentă {inconclusive['current']}",
                  f"- Formule reevaluate după optimizare neconcludentă {inconclusive['retried']}",
                  "- Reevaluare: --retry-inconclusive (același jurnal) sau --replay-filter inconclusive"]
        (directory / "audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return summary
