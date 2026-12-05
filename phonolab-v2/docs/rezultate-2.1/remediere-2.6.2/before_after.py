"""Before/after 2.6.2 on CPU: research outcomes, joint fit (float64 and auto), CPU pipeline timing."""
import json, sys, tempfile, time
from pathlib import Path
root = Path(sys.argv[1]); out = sys.argv[2]
sys.path.insert(0, str(root)); sys.path.insert(0, str(root / "tests"))
import numpy as np
from phonolab import cli, doctor, pipeline
from phonolab.state import Journal
from phonolab.end_to_end import JointConfig
from test_end_to_end import specimens, fit

result = {}
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    corpus = tmp / "corpus"
    cli.main(["synth", "--output", str(corpus), "--speakers", "8", "--repeats", "1", "--sample-rate", "8000"])
    runs = {
        "formula": ["--windows", "32", "--properties", "amplitude,phase", "--flows", "fast", "--depth", "1",
                    "--experiments", "12", "--batch-size", "6"],
        "joint": ["--training-mode", "joint", "--windows", "32", "--flows", "fast", "--properties", "complex",
                  "--histories", "2", "--full-spectra-only", "--operators", "abs,abslog,mean", "--depth", "1",
                  "--experiments", "6", "--batch-size", "6", "--joint", json.dumps({"steps": 3, "gradient_check": True})]}
    for name, extra in runs.items():
        started = time.perf_counter()
        cli.main(["discover", "--dataset", str(corpus), "--results", str(tmp / name), "--device", "cpu", *extra, "--quiet"])
        with Journal(tmp / name / "research.sqlite3") as journal:
            result[f"research_{name}"] = {"seconds": time.perf_counter() - started, "trials": [
                (t["finite_index"], t["status"], t.get("score"), (t.get("optimizer") or {}).get("loss")) for t in journal.trials()]}
        pipeline.set_mode("auto")
for precision in ("float64", "auto"):
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 10)
    started = time.perf_counter()
    output = fit(data, config=JointConfig(steps=20, rank=1, precision=precision, gradient_check=False))
    result[f"joint_{precision}"] = {"seconds": time.perf_counter() - started, "loss": output.diagnostics["loss"],
                                    "weights": output.model.weights.tolist(), "precision": output.diagnostics["precision"]}
result["doctor_cpu_pipeline"] = doctor._fft_pipeline("cpu", seconds_of_audio=8, repeats=3)
Path(out).write_text(json.dumps(result, indent=1, default=float), encoding="utf-8")
print("done", out)
