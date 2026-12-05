"""CPU research outcomes of one source tree: formula and joint (direct PCM and spectral-only) journals."""
import json, sys, tempfile
from pathlib import Path
root = Path(sys.argv[1]); sys.path.insert(0, str(root))
from phonolab import cli
from phonolab.state import Journal
runs = {
    "formula": ["--windows", "32", "--properties", "amplitude,phase", "--flows", "fast", "--depth", "1",
                "--experiments", "24", "--batch-size", "6"],
    "joint_pcm": ["--training-mode", "joint", "--windows", "32", "--flows", "fast", "--properties", "complex",
                  "--histories", "2", "--full-spectra-only", "--operators", "abs,abslog,mean", "--depth", "1",
                  "--experiments", "13", "--batch-size", "13", "--joint", json.dumps({"steps": 3, "gradient_check": True})],
    "joint_spectral_only": ["--training-mode", "joint", "--windows", "32", "--flows", "fast", "--properties", "complex",
                  "--histories", "2", "--full-spectra-only", "--operators", "abs,abslog,mean", "--depth", "1",
                  "--experiments", "13", "--batch-size", "13",
                  "--joint", json.dumps({"steps": 3, "gradient_check": True, "direct_pcm": False})],
}
out = {}
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    cli.main(["synth", "--output", str(tmp / "c"), "--speakers", "8", "--repeats", "1", "--sample-rate", "8000"])
    for name, extra in runs.items():
        code = None
        try:
            code = cli.main(["discover", "--dataset", str(tmp / "c"), "--results", str(tmp / name), "--device", "cpu", *extra, "--quiet"])
        except SystemExit as exc:
            code = exc.code
        with Journal(tmp / name / "research.sqlite3") as journal:
            trials = list(journal.trials())
            counts = journal.get("counts")
        out[name] = {"exit": code, "counts_keys": sorted(counts),
                     "trials": [{"finite_index": t["finite_index"], "expression": t["expression"], "status": t["status"],
                                 "score": t.get("score"), "error": (t.get("error") or "")[:160],
                                 "loss": (t.get("optimizer") or {}).get("loss"),
                                 "steps_run": (t.get("optimizer") or {}).get("steps_run"),
                                 "gradient_passed": ((t.get("optimizer") or {}).get("gradient_verification") or {}).get("passed")}
                                for t in trials]}
print(json.dumps(out, indent=1, ensure_ascii=False))
