"""summarize.py <label=glob> ...: mean over formulas and seeds of accuracy and separation (initial -> selected)."""
import glob, json, sys
import numpy as np
for spec in sys.argv[1:]:
    label, pattern = spec.split("=", 1)
    rows = []
    for path in sorted(glob.glob(pattern)):
        data = json.load(open(path, encoding="utf-8"))
        for name, entry in data["formulas"].items():
            if "error" in entry:
                continue
            rep = entry.get("representation", {})
            row = {"acc_val": entry["val"]["accuracy"], "acc_test": entry["test"]["accuracy"],
                   "pair_test": entry["test"]["worst_pair_accuracy"], "class_test": entry["test"]["worst_class_recall"]}
            for space in ("features", "spectrum_log_magnitude"):
                a, b = rep.get("initial", {}).get(space, {}), rep.get("selected", {}).get(space, {})
                if "fisher_ratio" in a and "fisher_ratio" in b:
                    row[f"{space}_fisher_gain"] = b["fisher_ratio"] / a["fisher_ratio"]
                    row[f"{space}_worst_gain"] = b["worst_pair_distance_ratio"] / a["worst_pair_distance_ratio"]
                    row[f"{space}_worst_sel"] = b["worst_pair_distance_ratio"]
                    row[f"{space}_tradeoff"] = float(b["fisher_ratio"] > a["fisher_ratio"] and
                                                     b["worst_pair_distance_ratio"] < a["worst_pair_distance_ratio"])
            rows.append(row)
    keys = sorted({k for r in rows for k in r})
    print(f"== {label}: {len(rows)} fits")
    for k in keys:
        values = [r[k] for r in rows if k in r and r[k] is not None]
        if values:
            print(f"   {k:36s} mean {np.mean(values):.4f}  median {np.median(values):.4f}")
