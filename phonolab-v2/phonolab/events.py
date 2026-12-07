"""Etapa D: evenimentele individuale ale unui segment (nu numai descriptorii agregați ai etapei C).

For one phonetic interval in one mode (``internal`` / ``isolated`` / ``context``, the analyses of
:mod:`phonolab.surfaces`) and every resolution:

* **components** -- the clean points of every trajectory inside the interval's frames (clean = no flag at
  all, and the mixture check could run there, as in :mod:`phonolab.surfaces`). Per component: median
  frequency, its standard error, median level (dB re full scale), frequency / level slope (longest run of
  consecutive clean points, >= 3) and curvature (>= 5), times of the first / last clean point and of the
  level maximum (relative to the interval start), clean points, longest run;
* **peak clusters** -- every candidate peak of the frames (clean or flagged) grouped in frequency (gap > one
  main-lobe half width splits a cluster): median frequency, frames with a clean / flagged peak, median
  level of the clean ones. A flagged cluster is *missing evidence*, never an absence;
* **bands** -- energy of fixed third-octave bands relative to the interval energy (dB), UNMEASURABLE when a
  band is narrower than the main lobe or the frames are below the floor;
* **transients** inside the interval, **regions** (distributed energy) overlapping it;
* evidence scalars -- frames, alive fraction, flagged candidate fraction, ``complete`` (every frame alive,
  no flagged candidate, no unclean track point).

:func:`segment_features` turns them into named scalar features with PRESENT / ABSENT / UNMEASURABLE states,
with two component selectors: ``rank`` (k-th component by frequency, PRESENT only if *no* flagged or
untracked peak lies below it -- the rank is then certain) and ``crank`` (k-th among the clean components;
exploratory: a hidden lower component would shift it). No phoneme-specific feature exists here: selectors
are relative orders, never frequency lists.

Cache: :class:`EventCache` (SQLite), key = acoustic identity (:func:`phonolab.context.measurement_key`
fields) + :data:`EVENTS_REVISION`; metadata never enters a key.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import sqlite3
from pathlib import Path
from typing import Mapping

import numpy as np

from .measurement import LOBE_HALF_WIDTH, MEASUREMENT_REVISION, MeasureConfig
from .surfaces import (ABSENT, MODES, PRESENT, UNMEASURABLE, energy_spectrum, floor_energy, frame_centres,
                       select_frames, unresolved_coverage)

EVENTS_REVISION = "D1"
#: clean points inside the interval for a trajectory to count as a component
MIN_COMPONENT_POINTS = 3
#: components addressed by the rank selectors
RANKS = 4
#: third-octave band edges (Hz), generic (not phoneme specific)
BAND_EDGES = tuple(float(62.5 * 2 ** (k / 3)) for k in range(0, 23))
COMPONENT_FIELDS = ("frequency_hz", "frequency_se_hz", "level_db", "frequency_slope_hz_per_s",
                    "frequency_curvature_hz_per_s2", "level_slope_db_per_s", "level_curvature_db_per_s2",
                    "first_s", "last_s", "peak_time_s", "clean_points", "longest_run")
CLUSTER_FIELDS = ("frequency_hz", "clean_frames", "flagged_frames", "level_db")
#: per component property -> (feature suffix, unit)
COMPONENT_FEATURES = {"frequency_hz": ("f", "Hz"), "level_db": ("L", "dB"), "frequency_slope_hz_per_s": ("fs", "Hz/s"),
                      "frequency_curvature_hz_per_s2": ("fc", "Hz/s^2"), "level_slope_db_per_s": ("Ls", "dB/s"),
                      "level_curvature_db_per_s2": ("Lc", "dB/s^2"), "first_s": ("ton", "s"),
                      "last_s": ("toff", "s"), "peak_time_s": ("tmax", "s")}


def _run_slices(frames: np.ndarray) -> list[slice]:
    """Runs of consecutive frame indices (no gap)."""
    if not len(frames):
        return []
    cut = np.flatnonzero(np.diff(frames) != 1) + 1
    edges = np.concatenate([[0], cut, [len(frames)]])
    return [slice(int(a), int(b)) for a, b in zip(edges[:-1], edges[1:])]


def _fit(times: np.ndarray, values: np.ndarray, degree: int) -> float:
    if len(times) < degree + 1 + (1 if degree == 1 else 2) or np.ptp(times) <= 0:
        return math.nan
    t = times - times.mean()
    coefficients = np.polyfit(t, values, degree)
    return float(coefficients[-2] if degree == 1 else 2 * coefficients[0])


def _components(tracks, frames, checked, start_s, frame_times) -> np.ndarray:
    selected = np.zeros(int(frames.max()) + 1, dtype=bool)
    verified = np.zeros_like(selected)
    selected[frames] = True
    verified[frames] = True if checked is None else np.asarray(checked, dtype=bool)
    rows, unclean = [], 0
    for track in tracks:
        arrays = track["arrays"]
        frame = np.asarray(arrays["frame"])
        index = np.minimum(frame, frames.max())
        inside = (frame <= frames.max()) & selected[index]
        mask = inside & (np.asarray(arrays["flags"]) == 0) & verified[index]
        unclean += int((inside & ~mask).sum())
        if mask.sum() < MIN_COMPONENT_POINTS:
            continue
        f = np.asarray(arrays["frequency"], dtype=float)[mask]
        amp = np.asarray(arrays["amplitude"], dtype=float)[mask]
        level = 20 * np.log10(np.maximum(amp, 1e-300))
        times = frame_times[frame[mask]] - start_s
        runs = _run_slices(frame[mask])
        longest = max(runs, key=lambda item: item.stop - item.start)
        t_run, f_run, l_run = times[longest], f[longest], level[longest]
        rows.append((float(np.median(f)), float(np.std(f, ddof=1) / math.sqrt(len(f))) if len(f) > 1 else math.nan,
                     float(np.median(level)), _fit(t_run, f_run, 1), _fit(t_run, f_run, 2), _fit(t_run, l_run, 1),
                     _fit(t_run, l_run, 2), float(times.min()), float(times.max()), float(times[np.argmax(amp)]),
                     float(mask.sum()), float(longest.stop - longest.start)))
    table = np.asarray(rows, dtype=float).reshape(-1, len(COMPONENT_FIELDS))
    return table[np.argsort(table[:, 0])] if len(table) else table, unclean


def _clusters(peaks, frames, lobe_hz) -> np.ndarray:
    chosen = np.isin(peaks.frame, frames)
    f = np.asarray(peaks.frequency)[chosen]
    if not len(f):
        return np.zeros((0, len(CLUSTER_FIELDS)))
    clean = (np.asarray(peaks.flags)[chosen] == 0)
    level = 20 * np.log10(np.maximum(np.asarray(peaks.amplitude)[chosen], 1e-300))
    frame = np.asarray(peaks.frame)[chosen]
    order = np.argsort(f)
    f, clean, level, frame = f[order], clean[order], level[order], frame[order]
    cut = np.flatnonzero(np.diff(f) > lobe_hz) + 1
    rows = []
    for part in np.split(np.arange(len(f)), cut):
        c = clean[part]
        rows.append((float(np.median(f[part][c] if c.any() else f[part])), float(len(set(frame[part][c].tolist()))),
                     float(len(set(frame[part][~c].tolist()))), float(np.median(level[part][c])) if c.any() else math.nan))
    return np.asarray(rows, dtype=float)


def _bands(resolution, frames, alive) -> tuple[np.ndarray, np.ndarray]:
    values = np.full(len(BAND_EDGES) - 1, np.nan)
    states = np.full(len(BAND_EDGES) - 1, UNMEASURABLE, dtype=np.int8)
    if not alive.any():
        return values, states
    energy = energy_spectrum(resolution, frames[alive]).mean(axis=0)
    total = float(energy.sum())
    lobe = LOBE_HALF_WIDTH[resolution.spec.window] * resolution.bin_hz
    floor = floor_energy(resolution) / max(len(resolution.frequencies), 1)
    for j, (low, high) in enumerate(zip(BAND_EDGES[:-1], BAND_EDGES[1:])):
        if high - low < 2 * lobe or high > resolution.sample_rate / 2:
            continue                                   # narrower than the main lobe: not separable
        band = (resolution.frequencies >= low) & (resolution.frequencies < high)
        e = float(energy[band].sum())
        if e > floor * band.sum() and total > 0:
            values[j], states[j] = 10 * math.log10(e / total), PRESENT
    return values, states


def segment_events(analysis, description, start_s: float, end_s: float, mode: str, peaks=None) -> dict:
    """Events of the interval ``[start_s, end_s)`` (analysis timeline) in ``mode``; see the module docstring."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    peaks = peaks if peaks is not None else [resolution.peaks() for resolution in analysis.resolutions]
    out = {"mode": mode, "duration_s": end_s - start_s, "resolutions": []}
    for index, resolution in enumerate(analysis.resolutions):
        frames = select_frames(resolution, start_s, end_s, mode)
        label = f"{resolution.spec.size * 1000 / resolution.sample_rate:g}"
        entry = {"label": label, "frames": int(len(frames)), "lobe_hz": LOBE_HALF_WIDTH[resolution.spec.window] * resolution.bin_hz,
                 "hop_s": resolution.spec.hop / resolution.sample_rate}
        if not len(frames):
            entry.update(alive_fraction=0.0, complete=False, components=np.zeros((0, len(COMPONENT_FIELDS))),
                         clusters=np.zeros((0, len(CLUSTER_FIELDS))), bands=np.full(len(BAND_EDGES) - 1, np.nan),
                         band_states=np.full(len(BAND_EDGES) - 1, UNMEASURABLE, dtype=np.int8),
                         flagged_fraction=math.nan, transients=np.zeros(0), regions=np.zeros((0, 3)), energy_db=math.nan)
            out["resolutions"].append(entry)
            continue
        energy = energy_spectrum(resolution, frames).sum(axis=1)
        alive = energy > floor_energy(resolution)
        checked = unresolved_coverage(analysis, index, frames)
        result = description["resolutions"][index]
        frame_times = frame_centres(resolution)
        components, unclean = _components(result["tracks"], frames, checked, start_s, frame_times)
        clusters = _clusters(peaks[index], frames, entry["lobe_hz"])
        chosen = np.isin(peaks[index].frame, frames)
        flagged = int(np.sum(np.asarray(peaks[index].flags)[chosen] != 0))
        bands, band_states = _bands(resolution, frames, alive)
        hits = [item["time_s"] - start_s for item in result["transients"] if item["frame"] in set(frames.tolist())]
        regions = []
        for item in result["regions"]:
            times = np.asarray(item["trajectory"]["time_s"])
            inside = (times >= start_s) & (times < end_s)
            if inside.any():
                regions.append((float(np.median(np.asarray(item["trajectory"]["centroid_hz"])[inside])), item["bandwidth_hz"],
                                float(np.median(np.asarray(item["trajectory"]["energy_db"])[inside]))))
        entry.update(alive_fraction=float(alive.mean()), components=components, clusters=clusters, bands=bands,
                     band_states=band_states, flagged_fraction=flagged / max(int(chosen.sum()), 1) if chosen.any() else 0.0,
                     complete=bool(alive.all() and flagged == 0 and unclean == 0),
                     transients=np.asarray(hits, dtype=float), regions=np.asarray(regions, dtype=float).reshape(-1, 3),
                     energy_db=float(10 * math.log10(max(float(energy[alive].mean()) if alive.any() else 0.0, 1e-300))))
        out["resolutions"].append(entry)
    return out


def measure_events(samples: np.ndarray, sample_rate: int, start: int, stop: int, mode: str, config=None, *,
                   context: tuple | None = None) -> dict:
    """:func:`segment_events` of ``[start, stop)`` of a recording (same analyses as ``measure_interval``)."""
    from .measurement import analyze, analyze_interior
    from .tracking import describe

    if mode == "internal":
        piece = analyze_interior(np.asarray(samples)[start:stop], sample_rate, config)
        return segment_events(piece, describe(piece), 0.0, (stop - start) / sample_rate, "internal")
    if mode == "isolated":
        piece = analyze(np.asarray(samples)[start:stop], sample_rate, config)
        return segment_events(piece, describe(piece), 0.0, (stop - start) / sample_rate, "isolated")
    if context is None:
        full = analyze(samples, sample_rate, config)
        context = (full, describe(full), [resolution.peaks() for resolution in full.resolutions])
    full, description, peaks = context
    return segment_events(full, description, start / sample_rate, stop / sample_rate, "context", peaks=peaks)


# ----------------------------------------------------------------------------------------- features

def feature_catalogue(labels: list[str], modes=MODES) -> list[dict]:
    """Names, units and families of every feature of :func:`segment_features`."""
    rows = []
    for mode in modes:
        for label in labels:
            for selector in ("rank", "crank"):
                for k in range(1, RANKS + 1):
                    for field, (suffix, unit) in COMPONENT_FEATURES.items():
                        rows.append({"name": f"{mode}:res{label}:{selector}{k}:{suffix}", "mode": mode, "resolution": label,
                                     "selector": selector, "rank": k, "property": suffix, "unit": unit,
                                     "family": "component"})
            for j in range(len(BAND_EDGES) - 1):
                rows.append({"name": f"{mode}:res{label}:band{j}_db", "mode": mode, "resolution": label, "unit": "dB",
                             "property": f"band{j}", "family": "band", "band_hz": (BAND_EDGES[j], BAND_EDGES[j + 1])})
            for name, unit in (("components", "count"), ("energy_db", "dB"), ("region_centroid_hz", "Hz"),
                               ("region_bandwidth_hz", "Hz"), ("first_transient_s", "s")):
                rows.append({"name": f"{mode}:res{label}:{name}", "mode": mode, "resolution": label, "unit": unit,
                             "property": name, "family": "segment"})
    return rows


def segment_features(events: dict) -> dict[str, tuple[int, float]]:
    """Named scalar features (state, value) of one segment-mode (see the module docstring)."""
    out: dict[str, tuple[int, float]] = {}
    mode = events["mode"]
    for entry in events["resolutions"]:
        prefix = f"{mode}:res{entry['label']}"
        components, clusters = np.asarray(entry["components"]), np.asarray(entry["clusters"])
        complete, lobe = bool(entry["complete"]), float(entry["lobe_hz"])
        frames = entry["frames"]
        # clusters not explained by a component (within one lobe) or carrying flagged peaks
        doubtful = []
        for row in clusters:
            explained = len(components) and np.min(np.abs(components[:, 0] - row[0])) <= lobe
            if row[2] > 0 or not explained:
                doubtful.append(row[0])
        doubtful = np.asarray(doubtful)
        for k in range(1, RANKS + 1):
            have = len(components) >= k
            for selector in ("rank", "crank"):
                for field, (suffix, _) in COMPONENT_FEATURES.items():
                    name = f"{prefix}:{selector}{k}:{suffix}"
                    if have:
                        value = float(components[k - 1, COMPONENT_FIELDS.index(field)])
                        certain = selector == "crank" or not np.any(doubtful < components[k - 1, 0] + lobe)
                        if certain and np.isfinite(value):
                            out[name] = (PRESENT, value)
                        else:
                            out[name] = (UNMEASURABLE, math.nan)
                    elif frames and complete and not len(doubtful):
                        out[name] = (ABSENT, math.nan)      # fully clean evidence: fewer than k components
                    else:
                        out[name] = (UNMEASURABLE, math.nan)
        for j, (value, state) in enumerate(zip(entry["bands"], entry["band_states"])):
            out[f"{prefix}:band{j}_db"] = (int(state), float(value))
        if frames and (complete or len(components)):
            out[f"{prefix}:components"] = (PRESENT, float(len(components))) if complete else (UNMEASURABLE, math.nan)
        else:
            out[f"{prefix}:components"] = (UNMEASURABLE, math.nan)
        out[f"{prefix}:energy_db"] = (PRESENT, float(entry["energy_db"])) if np.isfinite(entry["energy_db"]) else (UNMEASURABLE, math.nan)
        regions = np.asarray(entry["regions"]).reshape(-1, 3)
        if len(regions):
            strongest = regions[np.argmax(regions[:, 2])]
            out[f"{prefix}:region_centroid_hz"] = (PRESENT, float(strongest[0]))
            out[f"{prefix}:region_bandwidth_hz"] = (PRESENT, float(strongest[1]))
        else:
            out[f"{prefix}:region_centroid_hz"] = out[f"{prefix}:region_bandwidth_hz"] = (UNMEASURABLE, math.nan)
        hits = np.asarray(entry["transients"])
        out[f"{prefix}:first_transient_s"] = (PRESENT, float(hits.min())) if len(hits) else (UNMEASURABLE, math.nan)
    return out


# ----------------------------------------------------------------------------------------- cache

def events_key(config: MeasureConfig, identity: Mapping, mode: str, start: int, stop: int) -> str:
    text = json.dumps({"config": config.to_dict(), "config_key": config.key(), "measurement": MEASUREMENT_REVISION,
                       "events": EVENTS_REVISION,
                       "source": {key: identity[key] for key in ("pcm_sha256", "sample_rate", "length", "channels",
                                                                 "channel_used")},
                       "mode": mode, "interval": [int(start), int(stop)]}, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def _pack(events: dict) -> bytes:
    arrays, meta = {}, {"mode": events["mode"], "duration_s": events["duration_s"], "resolutions": []}
    for i, entry in enumerate(events["resolutions"]):
        scalars = {}
        for key, value in entry.items():
            if isinstance(value, np.ndarray):
                arrays[f"{i}:{key}"] = value
            else:
                scalars[key] = value
        meta["resolutions"].append(scalars)
    buffer = io.BytesIO()
    np.savez_compressed(buffer, meta=np.asarray(json.dumps(meta)), **arrays)
    return buffer.getvalue()


def _unpack(blob: bytes) -> dict:
    with np.load(io.BytesIO(blob), allow_pickle=False) as data:
        meta = json.loads(str(data["meta"]))
        for i, entry in enumerate(meta["resolutions"]):
            for key in data.files:
                if key.startswith(f"{i}:"):
                    entry[key.split(":", 1)[1]] = data[key]
    return meta


class EventCache:
    """SQLite store of :func:`segment_events` keyed by acoustic identity (:func:`events_key`)."""

    def __init__(self, path: str | Path):
        path = Path(path)
        if path.suffix != ".sqlite":
            path.mkdir(parents=True, exist_ok=True)
            path = path / "events.sqlite"
        self.path = path
        self.connection = sqlite3.connect(path)
        self.connection.execute("CREATE TABLE IF NOT EXISTS events (key TEXT PRIMARY KEY, mode TEXT, blob BLOB)")

    def get(self, key: str) -> dict | None:
        row = self.connection.execute("SELECT blob FROM events WHERE key = ?", (key,)).fetchone()
        return None if row is None else _unpack(row[0])

    def put(self, key: str, events: dict) -> None:
        with self.connection:
            self.connection.execute("INSERT OR REPLACE INTO events VALUES (?, ?, ?)", (key, events["mode"], _pack(events)))

    def count(self) -> int:
        return int(self.connection.execute("SELECT COUNT(*) FROM events").fetchone()[0])

    def close(self) -> None:
        self.connection.close()


__all__ = ["EVENTS_REVISION", "MIN_COMPONENT_POINTS", "RANKS", "BAND_EDGES", "COMPONENT_FIELDS", "CLUSTER_FIELDS",
           "COMPONENT_FEATURES", "segment_events", "measure_events", "segment_features", "feature_catalogue",
           "events_key", "EventCache"]
