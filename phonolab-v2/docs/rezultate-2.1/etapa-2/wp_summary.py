import json, sys, numpy as np
"""Usage: wp_summary.py DIRECTORY MODE[,MODE...] [OUTPUT.json] - averages wp-MODE-seed{0,1,2}.json."""
S = sys.argv.pop(1)
keys = ("accuracy", "worst_pair_accuracy", "mean_pair_accuracy", "worst_class_recall")
out = {}
for mode in sys.argv[1].split(","):
    agg = {}
    for seed in range(3):
        d = json.load(open(f"{S}/wp-{mode}-seed{seed}.json", encoding="utf-8"))
        for f, v in d["formulas"].items():
            for split in ("val", "test"):
                for k in keys:
                    agg.setdefault((split, k), []).append(v[split][k])
                    agg.setdefault((split, k, f), []).append(v[split][k])
    out[mode] = {split: {k: float(np.mean(agg[(split, k)])) for k in keys} for split in ("val", "test")}
    out[mode]["per_formula_test_accuracy"] = {f: float(np.mean(agg[("test", "accuracy", f)])) for f in d["formulas"]}
    print(mode, {s: {k: round(v, 4) for k, v in out[mode][s].items()} for s in ("val", "test")})
if len(sys.argv) > 2:
    json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), indent=1)
