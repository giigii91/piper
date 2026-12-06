"""Term-by-term audit of the joint objective: weighted values and gradient geometry.

For one stratified batch, at the initial point (zero decision) and after a short
training, every objective term is differentiated separately. Reported per term:
weighted value, gradient norm on the decision and on the spectral law, and the
cosine with the classification gradient (negative = the term pulls against
phoneme identification).
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from optimizer_benchmark import FORMULAS, make  # noqa: E402
from phonolab import end_to_end as e2e  # noqa: E402
from phonolab.ast import Spec  # noqa: E402


def gradients(engine, member, batch):
    torch = engine.torch
    rows = np.asarray(batch)
    out = {}
    with torch.no_grad():
        pass
    for key in e2e.DEFAULT_JOINT_OBJECTIVE:
        for p in member.trainable.values():
            p.grad = None
        features = engine.features(member, rows)
        terms = engine.terms(member, features, rows)
        weight = engine.objective_weights[key] * member.multipliers.get(key, 1.0)
        value = weight * terms[key]
        if value.requires_grad:
            value.backward()
        grad = {"decision": [], "law": []}
        for name, p in member.trainable.items():
            g = p.grad if p.grad is not None else torch.zeros_like(p)
            grad["law" if "::" in name else "decision"].append(g.flatten())
        out[key] = {"value": float(value.detach()), "raw": float(terms[key].detach()),
                    **{part: torch.cat(vs) if vs else torch.zeros(0) for part, vs in grad.items()}}
    reference = out["classification"]
    report = {}
    for key, row in out.items():
        entry = {"weighted_value": row["value"], "raw_value": row["raw"]}
        for part in ("decision", "law"):
            g, c = row[part], reference[part]
            norm = float(g.norm()) if g.numel() else 0.0
            entry[f"{part}_grad_norm"] = norm
            entry[f"{part}_cos_with_classification"] = (float(g @ c / (g.norm() * c.norm()))
                                                        if g.numel() and norm > 0 and float(c.norm()) > 0 else None)
        report[key] = entry
    return report


def main(classes, speakers, formula, options):
    data_options = {key: options.pop(key) for key in ("size", "noise") if key in options}
    steps = options.pop("audit_steps", 40)
    train = make(classes, speakers, **data_options)
    config = e2e.JointConfig(**{"gradient_check": False, **options})
    prepared = e2e._prepare([FORMULAS[formula]], {"spectral": train["spectra"]}, train["labels"], train["speakers"],
                            specs={"spectral": Spec((1, train["bins"]), "complex")},
                            layouts={"spectral": "time-frequency"}, fft_sizes=None, time_frames=None,
                            conditions=train["conditions"], owners=train["owners"], record_ids=train["records"],
                            weights=train["weights"], classes=None, config=config, objective=None, device="cpu",
                            gpu_count=1, enabled=None, fit_ast=True, fit_transform=True)
    engine, members, micro, eval_size, initial_monitor, batch_size = prepared[:6]
    member = members[0][1]
    batch = e2e._record_batches(engine.train_rows, engine.records, engine.target, batch_size,
                                np.random.default_rng([0, 0]), 2)[0]
    result = {"multipliers": dict(member.multipliers), "initial": gradients(engine, member, batch)}
    engine.config = replace(engine.config, steps=steps, patience=10 ** 6)
    trained = e2e._train(engine, members, micro, eval_size, initial_monitor, batch_size)
    result["trained_steps"] = trained["steps_run"]
    result["trained"] = gradients(engine, member, batch)
    return result


if __name__ == "__main__":
    output = main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], json.loads(sys.argv[4]) if len(sys.argv) > 4 else {})
    print(json.dumps(output))
