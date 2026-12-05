import json, sys, numpy as np
a, b = sys.argv[1], sys.argv[2]
for key in ("accuracy", "worst_pair_accuracy", "worst_class_recall"):
    d = []
    for s in (0, 1, 2):
        A, B = json.load(open(f"{a}_s{s}.json", encoding="utf-8"))["formulas"], json.load(open(f"{b}_s{s}.json", encoding="utf-8"))["formulas"]
        d += [B[f]["test"][key] - A[f]["test"][key] for f in A if "test" in A[f] and "test" in B.get(f, {})]
    d = np.array(d)
    print(f"{b} - {a} TEST {key:20s} mean {d.mean():+.4f}  sd {d.std(ddof=1):.4f}  se {d.std(ddof=1)/np.sqrt(len(d)):.4f}  better {np.sum(d>0)}/{len(d)} worse {np.sum(d<0)}")
