"""Where the time of one joint update goes (CPU, F1 and F2, 512 rows)."""
import sys, time, pathlib, numpy as np, torch
torch.set_num_threads(2)
sys.path.insert(0, "/home/user/piper/phonolab-v2")
from phonolab import jointbench as jb
from phonolab.ast import Node, Spec
from phonolab.end_to_end import JointConfig, _prepare, _TorchArray, _law, _torch_evaluate, _torch_model_features
class A: classes=6; speakers=18; takes=2; seed=0; window=256; hop=64; anchor_step=80
data, labels, source = jb.build(A, None)
tr = data["train"]
for name in ("F1 abslog(x)", "F2 mean(abslog(x))"):
    engine, members, *_ = _prepare([Node.from_dict(jb.FORMULAS[name])], {"x": tr["x"]}, tr["labels"], tr["speakers"],
        specs={"x": Spec(source.shape(), "complex")}, layouts={"x": "time-frequency"}, fft_sizes={"x": 256},
        time_frames={"x": tr["frames"]}, conditions=tr["conditions"], owners=tr["owners"], record_ids=tr["records"],
        weights=None, classes=labels, config=JointConfig(steps=1, gradient_check=False, seed=0), objective=None,
        device="cpu", gpu_count=1, enabled=None, fit_ast=True, fit_transform=True)
    m = members[0][1]
    rows = np.sort(np.random.default_rng(0).choice(engine.train_rows, 512, replace=False))
    xp = _TorchArray(torch, engine.primary, engine.precision)
    T = {}
    def t(key, fn):
        times=[]
        for _ in range(5):
            s=time.perf_counter(); out=fn(); times.append(time.perf_counter()-s)
        T[key]=np.median(times[1:])*1000; return out
    tensors,_ = t("fetch+rfft", lambda: engine.fetch_inputs(xp, rows, engine.primary))
    params = {k: v for k, v in m.law_params["x"].items()}
    law = t("law(forward)", lambda: _law(xp, tensors["x"], params, m.config.degree, m.references["x"], m.laws["x"], m.enabled, m.config.interpolation))
    out = t("ast+features", lambda: _torch_model_features(_torch_evaluate(m.expression, {"x": law}, m.ast, engine.specs, xp), xp))
    feats = engine.features(m, rows)
    t("terms+total", lambda: engine.total(m, engine.terms(m, feats, rows)))
    def full():
        for p in m.trainable.values(): p.grad=None
        engine.batch_objective(m, rows, 512)
    t("full update (fwd+bwd)", full)
    print(name, {k: round(v,1) for k,v in T.items()})

from torch.profiler import profile, ProfilerActivity
with profile(activities=[ProfilerActivity.CPU]) as prof:
    for _ in range(3):
        for p in m.trainable.values(): p.grad=None
        engine.batch_objective(m, rows, 512)
print(prof.key_averages().table(sort_by="self_cpu_time_total", row_limit=22))
