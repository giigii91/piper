"""Usage: python timing.py <package root to time> <output.json> <threads>

Wall time of training updates for several micro-batch sizes (same data, same 512-row batches)."""
import sys, json, time, numpy as np, torch
root = sys.argv[1]
sys.path.insert(0, root)
torch.set_num_threads(int(sys.argv[3]))
HERE = __import__("pathlib").Path(__file__).resolve().parents[3]  # phonolab-v2 (this version: corpus generator)
sys.path.insert(0, str(HERE))
import importlib.util
spec = importlib.util.spec_from_file_location("jb", HERE / "phonolab" / "jointbench.py")
jb = importlib.util.module_from_spec(spec); spec.loader.exec_module(jb)
sys.path.pop(0)
import phonolab
assert phonolab.__file__.startswith(root), phonolab.__file__
from phonolab.ast import Node, Spec
from phonolab.end_to_end import JointConfig, fit_joint
class A: classes=6; speakers=18; takes=2; seed=0; window=256; hop=64; anchor_step=80
data, labels, source = jb.build(A, None)
specs = {"x": Spec(source.shape(), "complex")}
tr = data["train"]
result = {}
for name in ("F1 abslog(x)", "F2 mean(abslog(x))"):
    node = Node.from_dict(jb.FORMULAS[name])
    for micro in (512, 128, 64):
        reps = []
        for rep in range(3):
          times = []
          for steps in (3, 23):
            started = time.perf_counter()
            r = fit_joint(node, {"x": tr["x"]}, tr["labels"], tr["speakers"], specs=specs, layouts={"x": "time-frequency"},
                      fft_sizes={"x": 256}, time_frames={"x": tr["frames"]}, conditions=tr["conditions"],
                      owners=tr["owners"], record_ids=tr["records"], classes=labels,
                      config=JointConfig(steps=steps, gradient_check=False, micro_batch=micro, seed=0, eval_every=1000))
            times.append(time.perf_counter() - started)
            assert r.diagnostics["steps"] == steps if "steps" in r.diagnostics else True
          reps.append((times[1] - times[0]) / 20)
        per_update = float(np.median(reps))
        result.setdefault(name, {})[micro] = per_update
        print(name, micro, f"{per_update*1000:.1f} ms/update", flush=True)
json.dump(result, open(sys.argv[2], "w", encoding="utf-8"), indent=1)
