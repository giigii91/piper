"""Stage C on a corpus: per-record measurements stored compactly, with deterministic RESUME.

``measure_dataset`` analyses every record of a dataset with :func:`phonolab.measurement.analyze` and
:func:`phonolab.tracking.describe` and stores, per record, only the *measured* results (track points,
descriptors, events, relations, transients, distributed regions) -- never the STFT matrices, which are
regenerated deterministically from the audio and the configuration when needed.

Storage: ``<results>/measurements.sqlite``

* ``meta``: configuration (``MeasureConfig.to_dict``), its key, phonolab version, measurement revision;
* ``records``: one row per record (id, PCM hash, configuration key, duration, seconds of computation,
  compressed NPZ payload: JSON structure + binary arrays, small JSON summary). Rows are committed one by one, so an interrupted
  run resumes after the last committed record.

RESUME refuses a different configuration or version, and a record whose PCM hash changed: the results
would no longer be regenerable from the stored key. Use a new results directory instead.

AC-37 (L15): the version and the revision are nominal -- two implementations can carry the same ones. The base
also stores the fingerprints of the code that produced the raw measurements (:func:`raw_producer`) and of the code
that regenerates the derived per-point fits on load (:func:`derived_producer`). RESUME refuses another producer, and
a base without the record (written before L15), instead of mixing records of two implementations; opening a base
never writes a producer into it. :func:`load_measurement` reports both statuses, and refuses derivatives regenerated
by another code than the recorded one unless the caller accepts it explicitly (the result is then labelled).

The measurements depend only on the audio and the configuration, but every row also stores the record's
metadata (labels, partition, speaker and speaker unit, source recording, phonetic interval, condition,
provenance) with a hash. On RESUME a record whose audio is unchanged but whose metadata changed keeps its
spectral measurements and gets its metadata updated (reported field by field); a record whose audio equals
an already measured one reuses that computation. Rows of records that no longer exist are removed, and
the report lists audio shared between partitions and source units spread over several partitions:
measurements are never read with a stale partition. A causal configuration is described causally
(:func:`phonolab.tracking.describe` follows ``config.alignment``) and regenerated with causal fits.

AC-36 (L16): the audio of *every* stored row that is still in the dataset is checked before anything is written --
the selected records and the rows outside the selection (``splits`` / ``limit``) alike. A row whose PCM changed
never receives the metadata of the new audio: RESUME is refused (nothing written), or, when the caller asks for it
(``invalidate_changed``, CLI ``--invalidate-changed``), the row is archived (``invalidated_records``: its stored
identity and metadata, never the new ones) and removed before any metadata update or reuse; a selected record is then
measured again from its current audio, one outside the selection stays absent until a run selects it.

AC-35 (L16): the payload has a schema version (:data:`PAYLOAD_SCHEMA`) and keeps the multiresolution diagnostics of
:func:`phonolab.tracking.describe` / :func:`phonolab.causal.assemble` (``ambiguous_points``, ``cross_resolution`` --
the statuses of every resolution -- and ``causal``) next to the per-point ``cross`` / ``cross_flags`` columns.
:func:`load_measurement` returns them with ``diagnostics``: STORED (checked against the point columns), or, for a
payload written before L16, RECOMPUTED_FROM_POINT_COLUMNS (the same functions on the stored columns, cross-checked
against the stored totals) or NOT_RECOVERABLE (``None``, never a default value).
"""

from __future__ import annotations

import io
import json
import sqlite3
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import __version__, crossres
from .dataset import load_dataset
from .fourier import SpectralEngine
from .measurement import DITHER_STATUS, FORMAT_INTERPRETATION, MEASUREMENT_REVISION, MeasureConfig, analyze
from .tracking import describe, phase_deviation, trajectory_fits

DATABASE = "measurements.sqlite"


class MeasureResumeError(ValueError):
    pass


class MeasureProducerError(MeasureResumeError):
    """AC-37 (L15): stored measurements and the current code are not demonstrably the same implementation."""


#: AC-37 (L15): entry points of the code that produces the stored (raw) measurements: the analysis and the
#: description modules entirely (``measurement``, ``tracking`` and their imports), and here the compaction
RAW_PRODUCERS = (("measure_run", "compact"), ("measure_run", "pack"), ("measure_run", "summary_of"))
#: ... and of the code that regenerates the derived per-point fits on load (``tracking`` entirely: the fits) and
#: (AC-35, L16) checks or recomputes the multiresolution diagnostics from the stored point columns
DERIVED_PRODUCERS = (("measure_run", "unpack"), ("measure_run", "regenerate"), ("measure_run", "stored_diagnostics"))


def raw_producer() -> str:
    """Fingerprint (:func:`phonolab.provenance.producer_fingerprint`) of the code producing the raw measurements."""
    from .provenance import producer_fingerprint

    return producer_fingerprint(RAW_PRODUCERS, ("measure_run",), ("measurement", "tracking"))


def derived_producer() -> str:
    """Fingerprint of the code regenerating the derived values of a stored measurement on load."""
    from .provenance import producer_fingerprint

    return producer_fingerprint(DERIVED_PRODUCERS, ("measure_run",), ("tracking",))


PRODUCER_KEYS = {"raw_producer": raw_producer, "derived_producer": derived_producer}


def producer_status(stored: dict) -> dict:
    """AC-37: every producer of a base (``meta`` rows) against the current code: VERIFIED, CHANGED,
    INVALID_STORED or NOT_RECORDED (base written before L15) -- :func:`phonolab.provenance.compare_fingerprint`."""
    from .provenance import compare_fingerprint

    return {key: compare_fingerprint(stored.get(key), current()) for key, current in PRODUCER_KEYS.items()}


def _encode(value, arrays: list):
    """JSON-compatible form; numpy arrays are moved to ``arrays`` and replaced by ``{"__array__": i}``."""
    if isinstance(value, np.ndarray):
        arrays.append(np.ascontiguousarray(value))
        return {"__array__": len(arrays) - 1}
    if isinstance(value, dict):
        return {str(key): _encode(item, arrays) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_encode(item, arrays) for item in value]
    if isinstance(value, (np.floating, float)):
        value = float(value)
        return value if np.isfinite(value) else {"__float__": str(value)}
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def _decode(value, arrays):
    if isinstance(value, dict):
        if "__array__" in value:
            return arrays[f"a{value['__array__']}"]
        if "__float__" in value:
            return float(value["__float__"])
        return {key: _decode(item, arrays) for key, item in value.items()}
    if isinstance(value, list):
        return [_decode(item, arrays) for item in value]
    return value


# per-point quantities that are regenerated from the stored track points (deterministic), not stored
_DERIVED = ("frequency", "amplitude", "phase_deviation")
_NARROW = {"frame": np.int32, "flags": np.uint8, "cross_flags": np.uint8, "snr_db": np.float32}
#: integer point columns (bit fields and indices): restored as int64, never as floats
_INTEGER = ("frame", "flags", "cross", "cross_flags")


#: AC-35 (L16): layout version of a stored payload. 2: the multiresolution diagnostics are stored; a payload without
#: ``payload_schema`` was written before L16 (only ``unresolved_points`` and the point columns)
PAYLOAD_SCHEMA = 2
#: AC-35: the global multiresolution diagnostics of a description (statuses of every point are in its columns)
DIAGNOSTIC_KEYS = ("unresolved_points", "ambiguous_points", "cross_resolution", "causal")


def compact(described: dict) -> dict:
    """Measured values only. Per resolution, the points of all tracks form one columnar table (track ``i``
    owns rows ``offsets[i]:offsets[i+1]``); integer, flag and SNR columns are narrowed, frequency, time,
    amplitude and phase stay Float64. Scalar descriptors are kept; per-point fits are regenerated on load.

    AC-35 (L16): the multiresolution diagnostics (:data:`DIAGNOSTIC_KEYS`) are stored as described, with the
    schema version; ``causal`` is the description's own label (a centred description has none: False)."""
    output = {"payload_schema": PAYLOAD_SCHEMA, "unresolved_points": described["unresolved_points"],
              "ambiguous_points": described["ambiguous_points"],
              "cross_resolution": [{"size": item["size"], "points_by_status": dict(item["points_by_status"])}
                                   for item in described["cross_resolution"]],
              "causal": bool(described.get("causal", False)), "resolutions": []}
    for result in described["resolutions"]:
        tracks, columns, lengths = [], {}, []
        for track in result["tracks"]:
            item = {key: value for key, value in track.items() if key not in _DERIVED and key != "arrays"}
            item["frequency_mean"] = track["frequency"]["mean"]
            tracks.append(item)
            lengths.append(len(track["arrays"]["frame"]))
            for key, value in track["arrays"].items():
                if key != "frame_time":   # frame_time = frame * hop / sample rate
                    columns.setdefault(key, []).append(value)
        points = {key: np.concatenate(values).astype(_NARROW.get(key, values[0].dtype)) for key, values in columns.items()}
        offsets = np.concatenate(([0], np.cumsum(lengths))).astype(np.int64)
        output["resolutions"].append({**{key: value for key, value in result.items() if key != "tracks"},
                                      "tracks": tracks, "points": points, "offsets": offsets})
    return output


def regenerate(stored: dict, config: MeasureConfig, sample_rate: int) -> dict:
    """Rebuild every track's point arrays and add back the per-point fits (slope, curvature, standard
    errors, phase deviation): the same functions as the analysis, so the values are identical. A causal
    configuration regenerates causal fits (only past points), as the causal engine computed them."""
    causal = config.alignment == "causal"
    count = len(stored["resolutions"])
    for index, result in enumerate(stored["resolutions"]):
        frames_per_window = result["size"] / result["hop"]
        bin_hz = sample_rate / result["size"]
        points, offsets = result.pop("points", {}), result.pop("offsets", np.zeros(1, np.int64))
        # AC-18 (L13): more than 15 longer resolutions are stored as rows of 60-bit words. A one-word column there
        # was written before L13, through int64 / float64, and may hold wrapped or rounded statuses: refused, never
        # reinterpreted (remeasure into a new results directory)
        cross = points.get("cross")
        if cross is not None and len(cross) and count - index - 1 > crossres.WORD_POSITIONS and np.ndim(cross) == 1:
            raise MeasureResumeError(f"stored cross-resolution statuses of {count} resolutions predate L13 (one 64-bit "
                                     "word per point cannot hold them exactly): remeasure into a new results directory")
        for index, track in enumerate(result["tracks"]):
            lower, upper = int(offsets[index]), int(offsets[index + 1])
            arrays = {key: np.asarray(value[lower:upper], dtype=np.int64 if key in _INTEGER else np.float64)
                      for key, value in points.items()}
            arrays["frame_time"] = arrays["frame"] * result["hop"] / sample_rate
            track["arrays"] = arrays
            fits = trajectory_fits(arrays, config, frames_per_window, causal=causal)
            track["frequency"] = {"mean": track["frequency_mean"], "slope_hz_per_s": fits["frequency"]["slope"],
                                  "slope_se": fits["frequency"]["slope_se"],
                                  "curvature_hz_per_s2": fits["frequency"]["curvature"],
                                  "curvature_se": fits["frequency"]["curvature_se"]}
            track["amplitude"] = {"db": fits["level_db"], "slope_db_per_s": fits["amplitude"]["slope"],
                                  "slope_se": fits["amplitude"]["slope_se"],
                                  "curvature_db_per_s2": fits["amplitude"]["curvature"]}
            track["phase_deviation"], _ = phase_deviation(arrays, config, fits["half_width"], bin_hz,
                                                          result["hop"] / sample_rate)
    return stored


def point_diagnostics(resolutions: list) -> dict | None:
    """AC-35 (L16): the multiresolution diagnostics of a stored payload recomputed from its point columns, with the
    functions of :func:`phonolab.tracking.cross_resolution_evidence`: per resolution except the longest, the tally
    of the decisive status (:func:`phonolab.crossres.combined` of the statuses packed in ``cross``) of every point,
    and the totals of the ``cross_flags`` (UNRESOLVED; any other flag: ambiguous). ``None`` when a resolution with
    points lacks one of the columns (nothing can be recomputed)."""
    count = len(resolutions)
    tallies, unresolved, ambiguous = [], 0, 0
    for index, result in enumerate(resolutions[:-1]):
        points = result.get("points") or {}
        offsets = np.asarray(result.get("offsets", np.zeros(1, np.int64)))
        size = int(offsets[-1]) if len(offsets) else 0
        tally = {name: 0 for name in crossres.STATUS_NAMES}
        if size:
            if "cross" not in points or "cross_flags" not in points:
                return None
            positions = count - index - 1
            for word in crossres.from_words(points["cross"]):
                tally[crossres.STATUS_NAMES[crossres.combined(crossres.unpack(word, positions))]] += 1
            flags = np.asarray(points["cross_flags"]).astype(np.int64)
            unresolved += int(np.sum(flags == crossres.UNRESOLVED))
            ambiguous += int(np.sum((flags != 0) & (flags != crossres.UNRESOLVED)))
        tallies.append({"size": result["size"], "points_by_status": tally})
    return {"unresolved_points": unresolved, "ambiguous_points": ambiguous, "cross_resolution": tallies}


def stored_diagnostics(stored: dict, config: MeasureConfig, summary: dict | None = None) -> dict:
    """AC-35 (L16): the multiresolution diagnostics of a stored payload (still columnar: before :func:`regenerate`)
    with an explicit status. Schema :data:`PAYLOAD_SCHEMA`: STORED, checked against the point columns
    (STORED_INCONSISTENT otherwise, values kept as stored). Before L16 (no ``payload_schema``): the statuses of every
    point are stored (``cross``, ``cross_flags``), so ``ambiguous_points`` and ``cross_resolution`` are recomputed
    from them and ``causal`` is the stored configuration's alignment (``describe`` follows it) --
    RECOMPUTED_FROM_POINT_COLUMNS when the recomputed totals equal the stored ones (``unresolved_points`` of the
    payload, both totals of the row's summary); otherwise NOT_RECOVERABLE and the three values are ``None``.
    An unknown schema is refused. Fills ``stored`` and returns the status record."""
    schema = stored.get("payload_schema")
    recomputed = point_diagnostics(stored["resolutions"])
    causal = config.alignment == "causal"
    if schema == PAYLOAD_SCHEMA:
        checks = {key: recomputed is not None and stored.get(key) == recomputed[key]
                  for key in ("unresolved_points", "ambiguous_points", "cross_resolution")}
        checks["causal"] = stored.get("causal") is causal
        return {"status": "STORED" if all(checks.values()) else "STORED_INCONSISTENT", "schema": schema,
                "checks": checks}
    if schema is not None:
        raise MeasureResumeError(f"payload schema {schema!r} is unknown to this code (known: {PAYLOAD_SCHEMA} and the "
                                 "layout before L16)")
    checks = {"unresolved_points": recomputed is not None and stored.get("unresolved_points") == recomputed["unresolved_points"]}
    for key in ("unresolved_points", "ambiguous_points"):
        if summary is not None and key in summary:
            checks[f"summary_{key}"] = recomputed is not None and summary[key] == recomputed[key]
    recovered = recomputed is not None and all(checks.values())
    stored.update(ambiguous_points=recomputed["ambiguous_points"] if recovered else None,
                  cross_resolution=recomputed["cross_resolution"] if recovered else None,
                  causal=causal if recovered else None)
    return {"status": "RECOMPUTED_FROM_POINT_COLUMNS" if recovered else "NOT_RECOVERABLE", "schema": None,
            "written": "before L16 (payload without the multiresolution diagnostics)", "checks": checks,
            "sources": {"unresolved_points": "stored",
                        "ambiguous_points": "recomputed from the stored cross_flags of every point",
                        "cross_resolution": "recomputed from the stored cross statuses of every point",
                        "causal": "the stored configuration (alignment)"} if recovered else {},
            "not_recoverable": [] if recovered else ["ambiguous_points", "cross_resolution", "causal"]}


def pack(described: dict) -> bytes:
    """One compressed NPZ blob: the JSON structure plus the binary arrays it references."""
    arrays: list = []
    structure = json.dumps(_encode(described, arrays), separators=(",", ":")).encode("utf-8")
    buffer = io.BytesIO()
    np.savez_compressed(buffer, structure=np.frombuffer(structure, dtype=np.uint8),
                        **{f"a{index}": array for index, array in enumerate(arrays)})
    return buffer.getvalue()


def unpack(blob: bytes) -> dict:
    with np.load(io.BytesIO(blob), allow_pickle=False) as data:
        arrays = {key: data[key] for key in data.files if key != "structure"}
        structure = json.loads(data["structure"].tobytes().decode("utf-8"))
    return _decode(structure, arrays)


def _connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    connection.execute("""CREATE TABLE IF NOT EXISTS records (
        id TEXT PRIMARY KEY, pcm_hash TEXT NOT NULL, config_key TEXT NOT NULL, split TEXT, label TEXT,
        sample_rate INTEGER, seconds REAL, compute_seconds REAL, payload BLOB NOT NULL, summary TEXT NOT NULL)""")
    columns = {row[1] for row in connection.execute("PRAGMA table_info(records)")}
    for name in ("metadata", "metadata_hash"):     # databases written before these columns existed
        if name not in columns:
            connection.execute(f"ALTER TABLE records ADD COLUMN {name} TEXT")
    return connection


#: Metadata stored with every measured record and compared on RESUME.
METADATA_FIELDS = ("labels", "split", "speaker", "speaker_unit", "raw_speaker", "group", "source", "source_client_id",
                   "source_aliases", "condition", "emotion", "origin", "origin_evidence", "background", "interval",
                   "provenance")
_INTERVAL_KEYS = ("start", "end", "start_sec", "end_sec", "start_s", "end_s", "begin", "offset", "offset_seconds",
                  "start_ms", "end_ms", "duration_ms")


def record_metadata(record) -> dict:
    """Everything about a record except its audio: what RESUME must keep current."""
    raw = {str(key): str(value) for key, value in dict(record.metadata).items()}
    interval = {key: raw[key] for key in _INTERVAL_KEYS if key in raw}
    provenance = {key: value for key, value in sorted(raw.items())
                  if key not in interval and key not in ("file", "speaker", "phoneme", "split", "emotion", "condition")}
    return {"labels": list(record.labels), "split": record.split, "speaker": record.speaker,
            "speaker_unit": record.speaker_unit, "raw_speaker": record.raw_speaker, "group": record.group,
            "source": record.source, "source_client_id": record.source_client_id,
            "source_aliases": list(record.source_aliases), "condition": record.condition, "emotion": record.emotion,
            "origin": record.origin, "origin_evidence": record.origin_evidence, "background": bool(record.background),
            "interval": interval, "provenance": provenance}


def _metadata_hash(metadata: dict) -> str:
    import hashlib

    return hashlib.sha256(json.dumps(metadata, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _check_meta(connection: sqlite3.Connection, config: MeasureConfig) -> dict:
    """The stored configuration, version, revision and (AC-37) producers must be the current ones; a new base
    records them. Nothing is written into an existing base (a refused RESUME leaves it as it was)."""
    expected = {"config_key": config.key(), "config": json.dumps(config.to_dict(), sort_keys=True),
                "version": __version__, "measurement_revision": MEASUREMENT_REVISION}
    stored = dict(connection.execute("SELECT key, value FROM meta").fetchall())
    if stored:
        different = [key for key, value in expected.items() if stored.get(key) != value]
        if different:
            raise MeasureResumeError("RESUME refused, the stored measurements were made with a different "
                                     f"{', '.join(different)}; measure into a new results directory instead")
        # AC-37: the same nominal version may be another implementation -- the producers must be the recorded ones
        status = producer_status(stored)
        wrong = {key: value for key, value in status.items() if value != "VERIFIED"}
        if wrong:
            raise MeasureProducerError(
                "RESUME refused, the stored measurements are not demonstrably produced by the current code ("
                + ", ".join(f"{key} {value}" for key, value in wrong.items())
                + "; NOT_RECORDED: base written before L15): new records would be mixed with records of another "
                  "implementation of the same version; measure into a new results directory instead")
        return status
    connection.executemany("INSERT INTO meta (key, value) VALUES (?, ?)",
                           [*expected.items(), *((key, current()) for key, current in PRODUCER_KEYS.items())])
    connection.commit()
    return {key: "VERIFIED" for key in PRODUCER_KEYS}


def summary_of(described: dict, seconds: float) -> dict:
    rows = []
    for result in described["resolutions"]:
        tracks = result["tracks"]
        rows.append({"size": result["size"], "tracks": len(tracks),
                     "tracks_5_clean_points": sum(1 for track in tracks if track["clean_points"] >= 5),
                     # valid local measurements (C7); confirmed: also confirmed by the longer resolutions
                     "clean_points": int(sum(track["clean_points"] for track in tracks)),
                     "confirmed_points": int(sum(track.get("confirmed_points", 0) for track in tracks)),
                     "points": int(sum(track["points"] for track in tracks)),
                     "transients": len(result["transients"]), "regions": len(result["regions"]),
                     "relations": len(result["relations"]), "events": len(result["events"])})
    return {"seconds": seconds, "unresolved_points": described["unresolved_points"],
            "ambiguous_points": described.get("ambiguous_points", 0), "resolutions": rows}


def measure_dataset(roots, results: str | Path, *, config: MeasureConfig | None = None, device: str = "cpu",
                    splits=None, limit: int | None = None, seed: int = 0, workers: int = 1,
                    progress=None, invalidate_changed: bool = False) -> dict:
    """Measure every record (or ``splits`` / the first ``limit``) and store the results; resumable.

    AC-36 (L16): a stored row whose audio changed -- selected or not -- refuses the RESUME before anything is
    written, unless ``invalidate_changed``: the row is then archived and removed first (module docstring)."""
    config = config or MeasureConfig()
    results = Path(results)
    results.mkdir(parents=True, exist_ok=True)
    dataset = load_dataset(roots, seed=seed)
    every = {record.id: record for record in dataset.records}
    records = [record for record in dataset.records if not splits or record.split in set(splits)]
    if limit is not None:
        records = records[:limit]
    engine = SpectralEngine(device, precision=config.precision, workers=workers)
    connection = _connect(results / DATABASE)
    metadata_updates: dict[str, list[str]] = {}
    removed, reused = [], []
    try:
        producers = _check_meta(connection, config)
        done = {row[0]: {"pcm_hash": row[1], "metadata": json.loads(row[2]) if row[2] else None, "hash": row[3]}
                for row in connection.execute("SELECT id, pcm_hash, metadata, metadata_hash FROM records")}
        # AC-36 (L16): every stored row still in the dataset, selected or not, before any write (a row outside the
        # selection would otherwise get the metadata of its new audio over the measurements of the old one)
        selected = {record.id for record in records}
        changed = sorted(record_id for record_id, row in done.items()
                         if record_id in every and row["pcm_hash"] != every[record_id].pcm_hash)
        if changed and not invalidate_changed:
            outside = sum(1 for record_id in changed if record_id not in selected)
            raise MeasureResumeError(
                f"RESUME refused, the audio of {len(changed)} measured record(s) changed (e.g. {changed[0]}; {outside} "
                "outside this selection): their stored measurements belong to other audio and would receive its "
                "metadata; measure into a new results directory instead, or invalidate them explicitly "
                "(invalidate_changed=True / --invalidate-changed: archived, removed, measured again when selected)")
        invalidated = []
        if changed:
            connection.execute("CREATE TABLE IF NOT EXISTS invalidated_records (id TEXT NOT NULL, pcm_hash TEXT, "
                               "config_key TEXT, split TEXT, label TEXT, metadata TEXT, metadata_hash TEXT, "
                               "reason TEXT NOT NULL)")
            for record_id in changed:
                # the stored identity and metadata only -- never the new audio's
                connection.execute("INSERT INTO invalidated_records SELECT id, pcm_hash, config_key, split, label, "
                                   "metadata, metadata_hash, 'PCM_CHANGED' FROM records WHERE id = ?", (record_id,))
                connection.execute("DELETE FROM records WHERE id = ?", (record_id,))
                invalidated.append({"id": record_id, "stored_pcm_hash": done[record_id]["pcm_hash"],
                                    "current_pcm_hash": every[record_id].pcm_hash, "selected": record_id in selected})
                del done[record_id]
        # rows of records that are no longer part of the dataset: never read again with a stale partition
        for record_id in sorted(set(done) - set(every)):
            connection.execute("DELETE FROM records WHERE id = ?", (record_id,))
            removed.append(record_id)
            del done[record_id]
        # metadata of every stored record that is still in the dataset (selected or not) is kept current
        for record_id, row in done.items():
            metadata = record_metadata(every[record_id])
            digest = _metadata_hash(metadata)
            if row["hash"] != digest:
                before = row["metadata"] or {}
                metadata_updates[record_id] = sorted(key for key in METADATA_FIELDS if before.get(key) != metadata.get(key))
                record = every[record_id]
                connection.execute("UPDATE records SET split = ?, label = ?, metadata = ?, metadata_hash = ? WHERE id = ?",
                                   (record.split, "+".join(record.labels), json.dumps(metadata, ensure_ascii=False),
                                    digest, record_id))
        connection.commit()
        by_audio = {row["pcm_hash"]: record_id for record_id, row in done.items()}
        measured, skipped, compute, audio_seconds = 0, 0, 0.0, 0.0
        started = time.perf_counter()
        for position, record in enumerate(records):
            if record.id in done:
                skipped += 1
                continue
            metadata = record_metadata(record)
            source_row = by_audio.get(record.pcm_hash)
            if source_row is not None:
                # identical audio: the spectral measurements are identical; only the metadata differs
                row = connection.execute("SELECT sample_rate, seconds, payload, summary FROM records WHERE id = ?",
                                         (source_row,)).fetchone()
                connection.execute(
                    "INSERT INTO records (id, pcm_hash, config_key, split, label, sample_rate, seconds, compute_seconds,"
                    " payload, summary, metadata, metadata_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (record.id, record.pcm_hash, config.key(), record.split, "+".join(record.labels), row[0], row[1], 0.0,
                     row[2], row[3], json.dumps(metadata, ensure_ascii=False), _metadata_hash(metadata)))
                connection.commit()
                reused.append({"id": record.id, "same_audio_as": source_row})
                continue
            audio = record.load()
            samples = np.asarray(audio.samples, dtype=np.float64)
            began = time.perf_counter()
            analysis = analyze(samples, audio.sample_rate, config, engine, identity=("measure", record.pcm_hash))
            described = describe(analysis)     # causal configurations are described causally
            elapsed = time.perf_counter() - began
            seconds = len(samples) / audio.sample_rate
            summary = summary_of(described, seconds)
            connection.execute(
                "INSERT INTO records (id, pcm_hash, config_key, split, label, sample_rate, seconds, compute_seconds,"
                " payload, summary, metadata, metadata_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (record.id, record.pcm_hash, config.key(), record.split, "+".join(record.labels), audio.sample_rate,
                 seconds, elapsed, pack(compact(described)), json.dumps(summary), json.dumps(metadata, ensure_ascii=False),
                 _metadata_hash(metadata)))
            connection.commit()
            by_audio.setdefault(record.pcm_hash, record.id)
            engine.clear_cache()
            measured += 1
            compute += elapsed
            audio_seconds += seconds
            if progress:
                progress(position + 1, len(records), record.id)
        total = connection.execute("SELECT COUNT(*), SUM(seconds), SUM(compute_seconds), SUM(LENGTH(payload)) "
                                   "FROM records").fetchone()
        integrity = partition_integrity(connection)
    finally:
        connection.close()
    report = {
        "records_selected": len(records), "measured_now": measured, "resumed_skipped": skipped,
        "reused_identical_audio": len(reused), "reused": reused[:50],
        "metadata_updated": len(metadata_updates),
        "metadata_updated_fields": dict(sorted(Counter(field for fields in metadata_updates.values() for field in fields).items())),
        "metadata_updated_examples": dict(list(metadata_updates.items())[:20]),
        "removed_records_no_longer_in_dataset": len(removed), "removed_examples": removed[:20],
        # AC-36 (L16): rows whose audio changed, archived and removed before any update (invalidate_changed)
        "invalidated_changed_audio": len(invalidated), "invalidated_examples": invalidated[:20],
        "invalidated_not_measured_again": sorted(item["id"] for item in invalidated if not item["selected"])[:20],
        "partition_integrity": integrity,
        "stored_records": total[0], "stored_audio_seconds": total[1], "stored_compute_seconds": total[2],
        "stored_payload_bytes": total[3],
        "payload_bytes_per_audio_second": (total[3] / total[1]) if total[1] else None,
        "this_run": {"audio_seconds": audio_seconds, "compute_seconds": compute,
                     "compute_per_audio_second": compute / audio_seconds if audio_seconds else None,
                     "wall_seconds": time.perf_counter() - started},
        "device": device, "backend": engine.backend.name, "cuda_fallback_reason": engine.backend.fallback_reason,
        "engine_stats": dict(engine.stats), "causal": config.alignment == "causal",
        "config": config.to_dict(), "config_key": config.key(), "version": __version__,
        "measurement_revision": MEASUREMENT_REVISION, "database": str(results / DATABASE),
        # AC-37: every stored record was produced by the recorded (and current) code
        "producers": {"status": producers, **{key: current() for key, current in PRODUCER_KEYS.items()}},
        "matrices_on_disk": False,
        # PAS 9: the per-frame format is the grid of the decoded samples (never the confirmed original
        # format); the Widrow condition is observed, never proven, and removes no bound
        "sample_format": {**FORMAT_INTERPRETATION, "dither": DITHER_STATUS},
    }
    (results / "measure-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def partition_integrity(connection: sqlite3.Connection) -> dict:
    """Stored rows against the partition rules: identical audio in different partitions, and speaker
    units / source recordings present in more than one partition (both would leak between partitions)."""
    audio, units, sources = defaultdict(set), defaultdict(set), defaultdict(set)
    for record_id, pcm_hash, split, metadata in connection.execute("SELECT id, pcm_hash, split, metadata FROM records"):
        audio[pcm_hash].add(split)
        values = json.loads(metadata) if metadata else {}
        if values.get("speaker"):
            units[(values.get("speaker_unit", ""), values["speaker"])].add(split)
        if values.get("group"):
            sources[values["group"]].add(split)
    shared_audio = sorted(key for key, splits in audio.items() if len(splits) > 1)
    shared_units = sorted(f"{unit}:{speaker}" for (unit, speaker), splits in units.items() if len(splits) > 1)
    shared_sources = sorted(key for key, splits in sources.items() if len(splits) > 1)
    return {"identical_audio_in_several_partitions": len(shared_audio), "audio_examples": shared_audio[:10],
            "speaker_units_in_several_partitions": len(shared_units), "speaker_unit_examples": shared_units[:10],
            "source_groups_in_several_partitions": len(shared_sources), "source_examples": shared_sources[:10],
            "clean": not (shared_audio or shared_units or shared_sources)}


def stored_metadata(results: str | Path) -> dict[str, dict]:
    """Current metadata of every stored record (the partition to use is this one, never a cached copy)."""
    connection = sqlite3.connect(Path(results) / DATABASE)
    try:
        return {row[0]: json.loads(row[1]) if row[1] else {} for row in connection.execute("SELECT id, metadata FROM records")}
    finally:
        connection.close()


def load_measurement(results: str | Path, record_id: str, *, derived: bool = True,
                     accept_other_derivation: bool = False) -> dict:
    """The stored measurements of one record; ``derived`` regenerates the per-point fits.

    AC-37 (L15): ``provenance`` gives the status of both producers against the current code. The raw values are
    the stored ones whatever the status (reported). Derivatives regenerated by a code other than the recorded one
    (CHANGED, INVALID_STORED, or NOT_RECORDED for a base written before L15) are refused
    (:class:`MeasureProducerError`) -- they would be combined silently with the stored measurements -- unless
    ``accept_other_derivation``; the result is then labelled ``DERIVED_BY_OTHER_PRODUCER``. Reading writes nothing.

    AC-35 (L16): ``diagnostics`` (:func:`stored_diagnostics`) says whether the multiresolution diagnostics
    (``ambiguous_points``, ``cross_resolution``, ``causal``) are the stored ones or recomputed from the point columns
    of a payload written before L16 (or not recoverable: ``None``)."""
    connection = sqlite3.connect(Path(results) / DATABASE)
    try:
        row = connection.execute("SELECT payload, sample_rate, summary FROM records WHERE id = ?",
                                 (record_id,)).fetchone()
        meta = dict(connection.execute("SELECT key, value FROM meta").fetchall())
    finally:
        connection.close()
    if row is None:
        raise KeyError(record_id)
    status = producer_status(meta)
    provenance = {"raw_producer": status["raw_producer"], "derived_producer": status["derived_producer"],
                  "recorded": {key: meta.get(key) for key in PRODUCER_KEYS}, "derived": bool(derived)}
    stored = unpack(row[0])
    config = MeasureConfig.from_dict(json.loads(meta["config"]))
    diagnostics = stored_diagnostics(stored, config, json.loads(row[2]) if row[2] else None)
    if derived:
        if status["derived_producer"] != "VERIFIED":
            if not accept_other_derivation:
                raise MeasureProducerError(
                    f"the derived values of {record_id} would be regenerated by another code than the recorded one "
                    f"(derived_producer {status['derived_producer']}): read with derived=False, or accept it "
                    "explicitly (accept_other_derivation=True, labelled DERIVED_BY_OTHER_PRODUCER)")
            provenance["status"] = "DERIVED_BY_OTHER_PRODUCER"
        stored = regenerate(stored, config, int(row[1]))
    provenance.setdefault("status", "VERIFIED" if all(value == "VERIFIED" for value in status.values())
                          else "RAW_PRODUCER_" + status["raw_producer"] if status["raw_producer"] != "VERIFIED"
                          else "RAW_VERIFIED_DERIVED_PRODUCER_" + status["derived_producer"])
    stored["provenance"] = provenance
    stored["diagnostics"] = diagnostics
    return stored


def stored_config(results: str | Path) -> MeasureConfig:
    connection = sqlite3.connect(Path(results) / DATABASE)
    try:
        value = connection.execute("SELECT value FROM meta WHERE key = 'config'").fetchone()
    finally:
        connection.close()
    return MeasureConfig.from_dict(json.loads(value[0]))
