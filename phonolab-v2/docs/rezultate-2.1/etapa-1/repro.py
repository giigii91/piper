"""Usage: python repro.py <package root> <formula names, comma separated> <output.json>

Point 1 reproduction: loss terms and gradients of one update, full batch vs micro-batches."""
import sys, json, numpy as np, torch
root = sys.argv[1]
sys.path.insert(0, root)
torch.set_num_threads(2)
from phonolab import jointbench as jb
from phonolab.ast import Node, Spec
from phonolab.end_to_end import JointConfig, fit_joint

class A: classes=6; speakers=18; takes=2; seed=0; window=256; hop=64; anchor_step=80
data, labels, source = jb.build(A, None)
specs = {"x": Spec(source.shape(), "complex")}
tr = data["train"]
out = {}
for name in sys.argv[2].split(","):
    node = Node.from_dict(jb.FORMULAS[name])
    for micro in (512, 128, 64):
        fit = fit_joint(node, {"x": tr["x"]}, tr["labels"], tr["speakers"], specs=specs, layouts={"x": "time-frequency"},
                        fft_sizes={"x": 256}, time_frames={"x": tr["frames"]}, conditions=tr["conditions"],
                        owners=tr["owners"], record_ids=tr["records"], classes=labels,
                        config=JointConfig(steps=1, gradient_check=False, micro_batch=micro, seed=0))
        row = fit.diagnostics["trace"][0]
        out.setdefault(name, {})[micro] = {"loss": row["loss"], "terms": row["terms"], "grad": row["gradient_norms"],
                                           "seconds": fit.diagnostics["training_wall_seconds"]}
json.dump(out, open(sys.argv[3], "w", encoding="utf-8"), indent=1)
for name, rows in out.items():
    print(name)
    keys = sorted(rows[512]["terms"])
    for k in ["loss"] + keys:
        vals = [rows[m]["loss"] if k == "loss" else rows[m]["terms"][k] for m in (512, 128, 64)]
        flag = "" if max(abs(v - vals[0]) for v in vals) <= 1e-9 * max(1, abs(vals[0])) else "  <-- DIFFERS"
        print(f"  {k:28s}" + " ".join(f"{v:12.6f}" for v in vals) + flag)
    for k in sorted(rows[512]["grad"]):
        vals = [rows[m]["grad"][k] for m in (512, 128, 64)]
        rel = max(abs(v - vals[0]) for v in vals) / max(abs(vals[0]), 1e-300)
        print(f"  grad {k:23s}" + " ".join(f"{v:12.6e}" for v in vals) + f"  rel {rel:.2e}")
