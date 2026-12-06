"""Convex reference (fit_model) for the many-class benchmark: what each decision family can extract.

Usage: python convex_reference.py K speakers size  (noise 1.0, as in the audit)."""
import sys, time, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from optimizer_benchmark import make, macro_f1
from phonolab.optimize import fit_model
K, S = int(sys.argv[1]), int(sys.argv[2]); size = int(sys.argv[3])
tr = make(K, S, size=size, noise=1.0); te = make(K, 8, size=size, noise=1.0, split=1)
for name, fn in (("abs", np.abs), ("complex", lambda x: x)):
    for decision in ("linear", "quadratic"):
        t = time.perf_counter()
        m = fit_model(fn(tr["spectra"]), tr["labels"], tr["speakers"], weights=tr["weights"], decision=decision, max_iter=150)
        res = {}
        for split, d in (("train", tr), ("heldout", te)):
            pred = [m.labels[i] for i in m.logits(fn(d["spectra"])).argmax(1)]
            res[split] = round(macro_f1(d["labels"], pred, m.labels), 4)
        print(name, decision, res, f"{time.perf_counter()-t:.1f}s", flush=True)
