"""engine_bench.py <out.json> [seconds]: SpectralEngine.stft time per algorithm (CPU, cache off)."""
import json, sys, time
import numpy as np
from phonolab.fourier import SpectralEngine, WindowSpec
from phonolab import fourier
algorithms = getattr(fourier, "ALGORITHMS", ("batched", "sliding"))
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 4
rate = 16000
x = np.random.default_rng(3).standard_normal(int(rate * seconds))
rows = []
for size in (256, 512, 1024, 2048):
    for hop in (1, 2, 4, 16):
        for window in ("rectangular", "hann", "blackman-harris"):
            spec = WindowSpec(size, hop, window, "causal")
            ref = SpectralEngine("cpu", cache_bytes=0, pipeline="off", max_memory=2 << 30).stft(x, rate, spec).coefficients
            row = {"size": size, "hop": hop, "window": window, "frames": len(ref)}
            for algorithm in algorithms:
                if algorithm == "sliding" and window != "rectangular" and not hasattr(fourier, "ALGORITHMS"):
                    continue
                engine = SpectralEngine("cpu", cache_bytes=0, algorithm=algorithm, max_memory=2 << 30)
                engine.stft(x[:rate // 4], rate, spec)  # warm-up (and auto calibration)
                best = []
                for _ in range(5):
                    engine.clear_cache()
                    t = time.perf_counter()
                    values = engine.stft(x, rate, spec).coefficients
                    best.append(time.perf_counter() - t)
                err = float(np.max(np.abs(values - ref)) / np.max(np.abs(ref)))
                row[algorithm] = {"seconds": float(np.median(best)), "best": min(best), "rel_error": err, "incremental_frames": engine.stats["incremental_frames"]}
            base = row["batched"]["seconds"]
            print(size, hop, window, len(ref), "  ".join(f"{a}:{row[a]['seconds']:.3f}s(x{base/row[a]['seconds']:.2f},err {row[a]['rel_error']:.0e})" for a in algorithms if a in row), flush=True)
            rows.append(row)
json.dump(rows, open(sys.argv[1], "w", encoding="utf-8"), indent=1)
