"""Stage C benchmark: numeric audit, speed per second of audio, memory, storage and latency (CPU).

Run from the project directory:

    python bench/measure_benchmark.py --output docs/rezultate-2.1/etapa-C

Writes ``measure-audit.json/.md`` (error of every descriptor on known signals), ``measure-benchmark.json``
(timings, memory, payload size, cache reuse) and ``latency.json``. No GPU is used unless ``--device`` says
so; on a machine without CUDA only the CPU numbers are produced.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from phonolab.fourier import SpectralEngine  # noqa: E402
from phonolab.measure_audit import _jsonable, write_audit  # noqa: E402
from phonolab.measure_run import compact, pack  # noqa: E402
from phonolab.measurement import MeasureConfig, analyze  # noqa: E402
from phonolab.tracking import describe, latency_report  # noqa: E402

RATE = 16000


def speech_like(seconds: float, seed: int = 0) -> np.ndarray:
    """Harmonic source with vibrato and gliding pitch, a noise burst and a click (not a phoneme model:
    only a load that exercises tracks, crossings, transients and regions)."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * RATE)) / RATE
    f0 = 120 + 30 * np.sin(2 * np.pi * 0.7 * t) + 4 * np.sin(2 * np.pi * 5.5 * t)
    phase = 2 * np.pi * np.cumsum(f0) / RATE
    x = sum((0.3 / k) * np.cos(k * phase) for k in range(1, 25) if k * 180 < RATE / 2)
    envelope = 0.5 * (1 + np.tanh(20 * np.sin(2 * np.pi * 1.3 * t)))
    x = x * envelope
    burst = (np.mod(t, 0.8) < 0.08) * 0.05 * rng.standard_normal(len(t))
    x = x + burst + 1e-4 * rng.standard_normal(len(t))
    x[int(0.4 * RATE)::int(0.9 * RATE)] += 0.5
    return x


def timing(config: MeasureConfig, seconds: float, device: str, repeats: int) -> dict:
    x = speech_like(seconds)
    engine = SpectralEngine(device, precision=config.precision)
    rows = []
    for _ in range(repeats):
        engine.clear_cache()
        started = time.perf_counter()
        analysis = analyze(x, RATE, config, engine)
        analysis_seconds = time.perf_counter() - started
        started = time.perf_counter()
        described = describe(analysis)
        describe_seconds = time.perf_counter() - started
        rows.append((analysis_seconds, describe_seconds, analysis.timings))
    best = min(rows, key=lambda row: row[0] + row[1])
    tracemalloc.start()
    analysis = analyze(x, RATE, config, engine)
    described = describe(analysis)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    matrices = sum(4 * resolution.X.size * resolution.X.itemsize for resolution in analysis.resolutions)
    payload = len(pack(compact(described)))
    points = sum(track["points"] for result in described["resolutions"] for track in result["tracks"])
    # cache reuse: the same record analysed again with the same identity
    engine.clear_cache()
    analyze(x, RATE, config, engine, identity="bench")
    hits_before = engine.stats["cache_hits"]
    started = time.perf_counter()
    analyze(x, RATE, config, engine, identity="bench")
    cached_seconds = time.perf_counter() - started
    return {
        "audio_seconds": seconds, "device": engine.backend.name, "precision": config.precision,
        "analysis_s_per_audio_s": best[0] / seconds, "describe_s_per_audio_s": best[1] / seconds,
        "per_resolution_analysis_s_per_audio_s": {str(size): value / seconds for size, value in best[2].items()},
        "peak_python_memory_bytes": int(peak),
        "in_memory_matrices_bytes_per_audio_s": matrices / seconds,
        "stored_payload_bytes_per_audio_s": payload / seconds,
        "matrices_to_payload_ratio": matrices / payload,
        "track_points_per_audio_s": points / seconds,
        "cache_hits_on_repeat": engine.stats["cache_hits"] - hits_before,
        "repeat_analysis_with_cache_s_per_audio_s": cached_seconds / seconds,
        "tracks_per_resolution": {str(result["size"]): len(result["tracks"]) for result in described["resolutions"]},
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--repeats", type=int, default=2)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    config = MeasureConfig()
    audit = write_audit(args.output, config)
    failed = [item["check"] for item in audit["checks"] if not item["passed"]]
    results = {"timing": [timing(config, seconds, args.device, args.repeats) for seconds in (1.0, 4.0)],
               "timing_float32": timing(MeasureConfig(precision="float32"), 1.0, args.device, args.repeats),
               "audit_checks": len(audit["checks"]), "audit_failed": failed,
               "config": config.to_dict(), "key": config.key()}
    (args.output / "measure-benchmark.json").write_text(json.dumps(_jsonable(results), indent=1), encoding="utf-8")
    (args.output / "latency.json").write_text(
        json.dumps(_jsonable({"centered": latency_report(config, RATE),
                              "causal": latency_report(MeasureConfig(alignment="causal"), RATE)}), indent=1),
        encoding="utf-8")
    print(json.dumps(_jsonable({"audit_checks": len(audit["checks"]), "failed": failed,
                                "timing": results["timing"], "float32": results["timing_float32"]}), indent=1))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
