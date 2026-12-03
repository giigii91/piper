"""Measure resident spectral blocks and grouped AST throughput on available hardware."""

from time import perf_counter

import numpy as np

from .ast import FormulaError, Node, Spec, constant, evaluate_many, leaf
from .features import FeatureExtractor, FeatureSpec
from .fourier import SpectralEngine
from .hardware import default_memory_limit


def tune_pipeline(device="auto", *, size=512, precision="float64", max_memory=None,
                  gpu_count=None, workers=1, fft_batch_rows=256):
    budget = default_memory_limit() if max_memory is None else int(max_memory)
    engine = SpectralEngine(device=device, precision=precision, max_memory=budget,
                            gpu_count=gpu_count, workers=workers, batch_rows=fft_batch_rows, cache_bytes=0)
    backend = engine.backend
    resident = bool(backend.devices)
    device_id = backend.devices[0] if resident else None
    xp = backend.array_module(device_resident=resident)
    extractor = FeatureExtractor(engine)
    width = size // 2 + 1
    reference = {
        "x": FeatureSpec(size, property="complex"),
        "y": FeatureSpec(size, property="complex", lag=1),
    }
    specs = {name: Spec((width,), "complex") for name in reference}
    basis = Node("mul", (leaf("x"), Node("conj", (leaf("y"),))))
    candidates = [Node("abs", (Node("add", (basis, constant(index / 16))),)) for index in range(16)]
    source = np.random.default_rng(907).standard_normal(size + 128 * 16)
    records = []
    for rows in (16, 48, 128):
        anchors = np.arange(size, size + rows * 16, 16, dtype=np.int64)
        for width_in_nodes in (1, 4, 16):
            if rows * width * (192 + width_in_nodes * 64) > budget // 2:
                continue
            try:
                with backend.context(device_id):
                    samples = engine.to_device(source, device_id) if resident else source

                    def measure():
                        started = perf_counter()
                        inputs = extractor.inputs(samples, 16000, reference, anchors,
                                                  device_resident=resident, device_id=device_id)
                        after_fft = perf_counter()
                        outputs = evaluate_many(candidates[:width_in_nodes], inputs, specs, rows,
                                                xp=xp, max_workspace_bytes=budget // 4)
                        if any(isinstance(item, FormulaError) for item in outputs):
                            raise RuntimeError("Profilul AST a produs rezultate nevalide.")
                        if resident:
                            xp.cuda.get_current_stream().synchronize()
                        elapsed = perf_counter() - started
                        return elapsed, after_fft - started

                    measure()
                    timings = [measure() for _ in range(2)]
            except backend.oom_types:
                backend.release()
                continue
            median, features_seconds = np.median(timings, axis=0)
            records.append({
                "anchor_rows": rows, "formulas": width_in_nodes, "profile_seconds": float(median),
                "feature_stage_seconds": float(features_seconds),
                "candidate_window_evaluations_per_second": float(rows * width_in_nodes / median),
            })
    if not records:
        return {"device": backend.name, "measurements": [], "recommended": {},
                "scope": "spectral_observables_and_grouped_AST"}
    winner = max(records, key=lambda row: row["candidate_window_evaluations_per_second"])
    return {"device": backend.name, "measurements": records,
            "recommended": {"anchor_rows": winner["anchor_rows"], "formulas": winner["formulas"]},
            "scope": "spectral_observables_and_grouped_AST", "precision": precision, "width": size,
            "transfer_scope": "audio_resident_before_timing" if resident else "host"}
