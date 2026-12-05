"""Adaptive precision probe: report of the 'auto' decision on the test specimens (several seeds/configs)."""
import json, sys
sys.path.insert(0, "tests")
import numpy as np
from test_end_to_end import specimens, fit
from phonolab.end_to_end import JointConfig

rows = []
for seed in (0, 1, 2):
    for warm in (False, True):
        data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 10)
        out = fit(data, config=JointConfig(steps=20, rank=1, precision="auto", gradient_check=False,
                                           seed=seed, warm_start=warm))
        report = out.diagnostics["precision"]
        rows.append({"seed": seed, "warm_start": warm, "loss": out.diagnostics["loss"],
                     "weights": out.model.weights.tolist(), "report": report})
        print(seed, warm, json.dumps(report))
json.dump(rows, open(sys.argv[1], "w", encoding="utf-8"), indent=1)
