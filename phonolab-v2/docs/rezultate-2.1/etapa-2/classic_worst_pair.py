"""Usage: python classic_worst_pair.py <output.json> [weights, comma separated; default 0,0.1,0.3]

Classic (convex) decision on fixed formula outputs of the synthetic benchmark
corpus, 3 seeds: weakest-pair term of the objective off vs on. TEST metrics.

Provenance (INT-03, L11): this script scores VAL and TEST for every weight, and its TEST table was read when the
default ``optimize.WORST_PAIR_WEIGHT`` was kept at 0. The archived results (worst-pair/classic_wp.json) stay as they
were obtained; they describe this synthetic benchmark under these conditions and are not independent evidence for the
default. A selection that reads only TRAIN and VAL is ``phonolab.selection.select_worst_pair_weight``.
"""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from phonolab import jointbench as jb  # noqa: E402
from phonolab.ast import Node, Spec, evaluate  # noqa: E402
from phonolab.end_to_end import JointTransform  # noqa: E402
from phonolab.optimize import fit_model  # noqa: E402

weights_to_try = [float(item) for item in (sys.argv[2] if len(sys.argv) > 2 else "0,0.1,0.3").split(",")]
result = {}
for seed in (0, 1, 2):
    class Args:
        classes, speakers, takes, window, hop, anchor_step = 6, 18, 2, 256, 64, 80
    Args.seed = seed
    data, labels, source = jb.build(Args, None)
    specs = {"x": Spec(source.shape(), "complex")}
    identity = JointTransform({})
    for name, tree in jb.FORMULAS.items():
        node = Node.from_dict(tree)
        parameters = (1.0,) if "p0" in name else ()
        train = data["train"]
        values = np.asarray(evaluate(node, {"x": train["x"]}, parameters, specs=specs))
        for weight in weights_to_try:
            model = fit_model(values, train["labels"], train["speakers"], conditions=train["conditions"],
                              owners=train["owners"], classes=labels, objective={"worst_pair": weight}, max_iter=80)
            row = {split: jb.score(model, identity, parameters, node, data[split], specs, labels)
                   for split in ("val", "test")}
            result.setdefault(name, {}).setdefault(str(weight), []).append(
                {split: {key: row[split][key] for key in ("accuracy", "worst_pair_accuracy", "mean_pair_accuracy",
                                                          "worst_class_recall", "worst_pair")}
                 for split in row})
            print(seed, name, weight, {k: round(v, 4) if isinstance(v, float) else v for k, v in result[name][str(weight)][-1]["test"].items()}, flush=True)
summary = {}
for name, by_weight in result.items():
    for weight, runs in by_weight.items():
        summary.setdefault(name, {})[weight] = {
            split: {key: float(np.mean([run[split][key] for run in runs]))
                    for key in ("accuracy", "worst_pair_accuracy", "mean_pair_accuracy", "worst_class_recall")}
            for split in ("val", "test")}
json.dump({"runs": result, "mean_over_seeds": summary}, open(sys.argv[1], "w", encoding="utf-8"), indent=1)
