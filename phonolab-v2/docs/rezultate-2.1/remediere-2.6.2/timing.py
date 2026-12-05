"""Repeated timing (median of 7) of joint fits and the CPU FFT pipeline, for one source tree."""
import json, statistics, sys, time
from pathlib import Path
root = Path(sys.argv[1]); sys.path.insert(0, str(root)); sys.path.insert(0, str(root / "tests"))
from phonolab import doctor
from phonolab.end_to_end import JointConfig
from test_end_to_end import specimens, fit
out = {}
data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 10)
fit(data, config=JointConfig(steps=2, rank=1, gradient_check=False))  # warm-up
for precision in ("float64", "auto"):
    times = []
    for _ in range(7):
        started = time.perf_counter()
        fit(data, config=JointConfig(steps=20, rank=1, precision=precision, gradient_check=False))
        times.append(time.perf_counter() - started)
    out[f"joint_{precision}_median_seconds"] = statistics.median(times)
pipe = [doctor._fft_pipeline("cpu", seconds_of_audio=8, repeats=3) for _ in range(5)]
out["cpu_pipeline_median_speedup"] = statistics.median(p["speedup"] for p in pipe)
out["cpu_pipeline_median_sequential"] = statistics.median(p["sequential_best_seconds"] for p in pipe)
out["cpu_pipeline_median_pipelined"] = statistics.median(p["pipelined_best_seconds"] for p in pipe)
print(json.dumps(out))
Path(sys.argv[2]).write_text(json.dumps(out, indent=1), encoding="utf-8")
