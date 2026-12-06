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
"""

from __future__ import annotations

import io
import json
import sqlite3
import time
from pathlib import Path

import numpy as np

from . import __version__
from .dataset import load_dataset
from .fourier import SpectralEngine
from .measurement import MEASUREMENT_REVISION, MeasureConfig, analyze
from .tracking import describe, phase_deviation, trajectory_fits

DATABASE = "measurements.sqlite"


class MeasureResumeError(ValueError):
    pass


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
_NARROW = {"frame": np.int32, "flags": np.uint8, "snr_db": np.float32}


def compact(described: dict) -> dict:
    """Measured values only. Per resolution, the points of all tracks form one columnar table (track ``i``
    owns rows ``offsets[i]:offsets[i+1]``); integer, flag and SNR columns are narrowed, frequency, time,
    amplitude and phase stay Float64. Scalar descriptors are kept; per-point fits are regenerated on load."""
    output = {"unresolved_points": described["unresolved_points"], "resolutions": []}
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
    errors, phase deviation): the same functions as the analysis, so the values are identical."""
    for result in stored["resolutions"]:
        frames_per_window = result["size"] / result["hop"]
        bin_hz = sample_rate / result["size"]
        points, offsets = result.pop("points", {}), result.pop("offsets", np.zeros(1, np.int64))
        for index, track in enumerate(result["tracks"]):
            lower, upper = int(offsets[index]), int(offsets[index + 1])
            arrays = {key: np.asarray(value[lower:upper], dtype=np.int64 if key in ("frame", "flags") else np.float64)
                      for key, value in points.items()}
            arrays["frame_time"] = arrays["frame"] * result["hop"] / sample_rate
            track["arrays"] = arrays
            fits = trajectory_fits(arrays, config, frames_per_window)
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
    return connection


def _check_meta(connection: sqlite3.Connection, config: MeasureConfig) -> None:
    expected = {"config_key": config.key(), "config": json.dumps(config.to_dict(), sort_keys=True),
                "version": __version__, "measurement_revision": MEASUREMENT_REVISION}
    stored = dict(connection.execute("SELECT key, value FROM meta").fetchall())
    if stored:
        different = [key for key, value in expected.items() if stored.get(key) != value]
        if different:
            raise MeasureResumeError("RESUME refused, the stored measurements were made with a different "
                                     f"{', '.join(different)}; measure into a new results directory instead")
    else:
        connection.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", expected.items())
        connection.commit()


def summary_of(described: dict, seconds: float) -> dict:
    rows = []
    for result in described["resolutions"]:
        tracks = result["tracks"]
        rows.append({"size": result["size"], "tracks": len(tracks),
                     "tracks_5_clean_points": sum(1 for track in tracks if track["clean_points"] >= 5),
                     "clean_points": int(sum(track["clean_points"] for track in tracks)),
                     "points": int(sum(track["points"] for track in tracks)),
                     "transients": len(result["transients"]), "regions": len(result["regions"]),
                     "relations": len(result["relations"]), "events": len(result["events"])})
    return {"seconds": seconds, "unresolved_points": described["unresolved_points"], "resolutions": rows}


def measure_dataset(roots, results: str | Path, *, config: MeasureConfig | None = None, device: str = "cpu",
                    splits=None, limit: int | None = None, seed: int = 0, workers: int = 1,
                    progress=None) -> dict:
    """Measure every record (or ``splits`` / the first ``limit``) and store the results; resumable."""
    config = config or MeasureConfig()
    results = Path(results)
    results.mkdir(parents=True, exist_ok=True)
    dataset = load_dataset(roots, seed=seed)
    records = [record for record in dataset.records if not splits or record.split in set(splits)]
    if limit is not None:
        records = records[:limit]
    engine = SpectralEngine(device, precision=config.precision, workers=workers)
    connection = _connect(results / DATABASE)
    try:
        _check_meta(connection, config)
        done = {row[0]: row[1] for row in connection.execute("SELECT id, pcm_hash FROM records")}
        changed = [record.id for record in records if record.id in done and done[record.id] != record.pcm_hash]
        if changed:
            raise MeasureResumeError(f"RESUME refused, the audio of {len(changed)} measured record(s) changed "
                                     f"(e.g. {changed[0]}); measure into a new results directory instead")
        measured, skipped, compute, audio_seconds = 0, 0, 0.0, 0.0
        started = time.perf_counter()
        for position, record in enumerate(records):
            if record.id in done:
                skipped += 1
                continue
            audio = record.load()
            samples = np.asarray(audio.samples, dtype=np.float64)
            began = time.perf_counter()
            analysis = analyze(samples, audio.sample_rate, config, engine, identity=("measure", record.pcm_hash))
            described = describe(analysis)
            elapsed = time.perf_counter() - began
            seconds = len(samples) / audio.sample_rate
            summary = summary_of(described, seconds)
            connection.execute(
                "INSERT INTO records (id, pcm_hash, config_key, split, label, sample_rate, seconds, compute_seconds,"
                " payload, summary) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (record.id, record.pcm_hash, config.key(), record.split, "+".join(record.labels), audio.sample_rate,
                 seconds, elapsed, pack(compact(described)), json.dumps(summary)))
            connection.commit()
            engine.clear_cache()
            measured += 1
            compute += elapsed
            audio_seconds += seconds
            if progress:
                progress(position + 1, len(records), record.id)
        total = connection.execute("SELECT COUNT(*), SUM(seconds), SUM(compute_seconds), SUM(LENGTH(payload)) "
                                   "FROM records").fetchone()
    finally:
        connection.close()
    report = {
        "records_selected": len(records), "measured_now": measured, "resumed_skipped": skipped,
        "stored_records": total[0], "stored_audio_seconds": total[1], "stored_compute_seconds": total[2],
        "stored_payload_bytes": total[3],
        "payload_bytes_per_audio_second": (total[3] / total[1]) if total[1] else None,
        "this_run": {"audio_seconds": audio_seconds, "compute_seconds": compute,
                     "compute_per_audio_second": compute / audio_seconds if audio_seconds else None,
                     "wall_seconds": time.perf_counter() - started},
        "device": device, "backend": engine.backend.name, "cuda_fallback_reason": engine.backend.fallback_reason,
        "engine_stats": dict(engine.stats),
        "config": config.to_dict(), "config_key": config.key(), "version": __version__,
        "measurement_revision": MEASUREMENT_REVISION, "database": str(results / DATABASE),
        "matrices_on_disk": False,
    }
    (results / "measure-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def load_measurement(results: str | Path, record_id: str, *, derived: bool = True) -> dict:
    """The stored measurements of one record; ``derived`` regenerates the per-point fits."""
    connection = sqlite3.connect(Path(results) / DATABASE)
    try:
        row = connection.execute("SELECT payload, sample_rate FROM records WHERE id = ?", (record_id,)).fetchone()
    finally:
        connection.close()
    if row is None:
        raise KeyError(record_id)
    stored = unpack(row[0])
    return regenerate(stored, stored_config(results), int(row[1])) if derived else stored


def stored_config(results: str | Path) -> MeasureConfig:
    connection = sqlite3.connect(Path(results) / DATABASE)
    try:
        value = connection.execute("SELECT value FROM meta WHERE key = 'config'").fetchone()
    finally:
        connection.close()
    return MeasureConfig.from_dict(json.loads(value[0]))
