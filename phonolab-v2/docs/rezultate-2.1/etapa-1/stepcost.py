"""Usage: python stepcost.py <output.json> <threads> [package root, default: this phonolab-v2]

Cost of the gradient computation of ONE 512-row batch on the same engine and state:
old per-micro-batch averaging (2.1.0, wrong for group terms) vs exact two-pass VJP (2.1.1)."""
import sys, json, time, pathlib, numpy as np, torch
torch.set_num_threads(int(sys.argv[2]))
HERE = pathlib.Path(__file__).resolve().parents[3] if len(sys.argv) < 4 else pathlib.Path(sys.argv[3])  # optional: package root
sys.path.insert(0, str(HERE))
from phonolab import jointbench as jb
from phonolab.ast import Node, Spec
from phonolab.end_to_end import JointConfig, _prepare

class A: classes=6; speakers=18; takes=2; seed=0; window=256; hop=64; anchor_step=80
data, labels, source = jb.build(A, None)
tr = data["train"]
result = {}
for name in ("F1 abslog(x)", "F2 mean(abslog(x))"):
    engine, members, *_ = _prepare([Node.from_dict(jb.FORMULAS[name])], {"x": tr["x"]}, tr["labels"], tr["speakers"],
        specs={"x": Spec(source.shape(), "complex")}, layouts={"x": "time-frequency"}, fft_sizes={"x": 256},
        time_frames={"x": tr["frames"]}, conditions=tr["conditions"], owners=tr["owners"], record_ids=tr["records"],
        weights=None, classes=labels, config=JointConfig(steps=1, gradient_check=False, seed=0), objective=None,
        device="cpu", gpu_count=1, enabled=None, fit_ast=True, fit_transform=True)
    member = members[0][1]
    rows = np.sort(np.random.default_rng(0).choice(engine.train_rows, 512, replace=False))
    weights = engine.row_weights["train"]

    def old(micro):
        pieces = engine.chunks(rows, micro) if len(rows) > micro else [rows]
        total = float(weights[rows].sum())
        for piece in pieces:
            terms = engine.terms(member, engine.features(member, piece), piece)
            (engine.total(member, terms) * (float(weights[piece].sum()) / total)).backward()

    def new(micro):
        engine.batch_objective(member, rows, micro)

    for micro in (512, 128, 64):
        for label, fn in (("old_averaging", old), ("exact_two_pass", new)):
            times = []
            for rep in range(7):
                for p in member.trainable.values():
                    p.grad = None
                started = time.perf_counter(); fn(micro); times.append(time.perf_counter() - started)
            value = float(np.median(times[1:]))
            result.setdefault(name, {}).setdefault(str(micro), {})[label] = value
            print(name, micro, label, f"{value*1000:.1f} ms", flush=True)
json.dump(result, open(sys.argv[1], "w", encoding="utf-8"), indent=1)
