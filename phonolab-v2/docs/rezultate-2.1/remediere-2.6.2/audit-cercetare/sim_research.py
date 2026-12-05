"""Formula and joint research on the simulated CUDA device (DeviceArray CuPy); torch stays on CPU."""
import json, sys, tempfile, traceback
from pathlib import Path
root = Path(sys.argv[1]); sys.path.insert(0, str(root)); sys.path.insert(0, sys.argv[3] if len(sys.argv) > 3 else str(root / "tests"))
import fake_cuda
sys.modules["cupy"] = fake_cuda.make_device()
from phonolab import cli, end_to_end
from phonolab.state import Journal
real = end_to_end._torch_devices
end_to_end._torch_devices = lambda device, gpu_count: real("cpu", 1)
mode = sys.argv[2]
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    cli.main(["synth", "--output", str(tmp / "c"), "--speakers", "8", "--repeats", "1", "--sample-rate", "8000"])
    if mode == "joint":
        extra = ["--training-mode", "joint", "--windows", "32", "--flows", "fast", "--properties", "complex",
                 "--histories", "2", "--full-spectra-only", "--operators", "abs,abslog,mean", "--depth", "1",
                 "--experiments", "6", "--batch-size", "6", "--joint", json.dumps({"steps": 3, "gradient_check": True})]
    else:
        extra = ["--windows", "32", "--properties", "amplitude,phase", "--flows", "fast", "--depth", "1",
                 "--experiments", "12", "--batch-size", "6"]
    try:
        cli.main(["discover", "--dataset", str(tmp / "c"), "--results", str(tmp / "r"), "--device", "cuda", *extra, "--quiet"])
    except SystemExit as e:
        print("EXIT", e)
    except Exception:
        traceback.print_exc()
    if (tmp / "r" / "research.sqlite3").exists():
        with Journal(tmp / "r" / "research.sqlite3") as j:
            for t in j.trials():
                print(t["status"], (t.get("error") or "")[:120])
            print(j.get("counts"))
    print("cupy state", {k: v for k, v in sys.modules["cupy"].state.items() if k != "launched_rows"})
