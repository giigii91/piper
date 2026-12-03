"""Same-data, same-budget comparison of joint optimizers on the hard synthetic corpus.

Usage:
    phonolab benchmark --joint --output runs/joint-new.json [--device cuda --gpu-count 2]
    python bench/joint_benchmark.py --output runs/joint-new.json
    python bench/joint_benchmark.py --package-root <dir-with-old-phonolab> --legacy --output runs/joint-old.json

The corpus generator and scoring always come from this file, so an older
package (``--package-root``) is trained on byte-identical data.

The script never touches TEST while selecting anything. TEST is scored once per
formula after training, with the frozen model.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

FORMULAS = {
    "F1 abslog(x)": {"op": "abslog", "args": [{"op": "input", "value": "x"}]},
    "F2 mean(abslog(x))": {"op": "mean", "args": [{"op": "abslog", "args": [{"op": "input", "value": "x"}]}]},
    "F3 mean(mean(abslog(x)))": {"op": "mean", "args": [{"op": "mean", "args": [
        {"op": "abslog", "args": [{"op": "input", "value": "x"}]}]}]},
    "F4 abs(autocorr1(row2(x)))": {"op": "abs", "args": [{"op": "autocorrelation", "value": 1, "args": [
        {"op": "row", "value": 2, "args": [{"op": "input", "value": "x"}]}]}]},
    "F5 norm(row2(p0*x))": {"op": "norm", "args": [{"op": "row", "value": 2, "args": [
        {"op": "mul", "args": [{"op": "param", "value": 0}, {"op": "input", "value": "x"}]}]}]},
    "F6 abslog(row2(x))": {"op": "abslog", "args": [{"op": "row", "value": 2, "args": [{"op": "input", "value": "x"}]}]},
}


def _corpus():
    """The generator next to this file, independent of which ``phonolab`` is imported."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("_phonolab_benchcorpus", Path(__file__).with_name("benchcorpus.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def build(args, phonolab=None):
    corpus = _corpus()
    CorpusSpec, generate = corpus.CorpusSpec, corpus.generate
    from phonolab.features import FeatureExtractor, FeatureSpec

    spec = CorpusSpec(classes=args.classes, speakers=args.speakers, takes=args.takes, seed=args.seed,
                      conditions=("clean", "noise", "whisper", "echo", "overlap"), overlap_pairs=2)
    rows = generate(spec)
    source = FeatureSpec(args.window, "hann", "fast", "complex", history=3)
    extractor = FeatureExtractor(fast_hop=args.hop)
    need = (source.history - 1) * args.hop + args.window
    data = {split: {"x": [], "frames": [], "labels": [], "speakers": [], "conditions": [], "owners": [], "records": []}
            for split in ("train", "val", "test")}
    from phonolab.end_to_end import tapered_pcm_frames
    for row in rows:
        first = -(-(need - 1) // args.hop) * args.hop
        anchors = np.arange(first, len(row.pcm), args.anchor_step, dtype=np.int64)
        x = extractor.inputs(row.pcm[:, None], spec.sample_rate, {"x": source}, anchors)["x"]
        frames = tapered_pcm_frames(row.pcm[:, None], spec.sample_rate, source, anchors, fast_hop=args.hop)
        part = data[row.split]
        part["x"].append(x)
        part["frames"].append(frames)
        n = len(anchors)
        part["labels"].extend([row.labels] * n)
        part["speakers"].extend([row.speaker] * n)
        part["conditions"].extend([row.condition] * n)
        part["owners"].extend([row.owner] * n)
        part["records"].extend([row.record] * n)
    for part in data.values():
        part["x"] = np.concatenate(part["x"])
        part["frames"] = np.concatenate(part["frames"])
        part["x"].setflags(write=False)
    labels = tuple(sorted({label for row in rows for label in row.labels}))
    return data, labels, source


def score(model, transform, parameters, node, part, specs, labels):
    from phonolab.ast import evaluate

    inputs = transform.apply({"x": part["x"]})
    values = evaluate(node, inputs, parameters, specs=specs)
    probabilities = model.predict_scores(values)
    truth = np.asarray([[label in row for label in labels] for row in part["labels"]])
    single = truth.sum(axis=1) == 1
    winner = probabilities.argmax(axis=1)
    accuracy = float(np.mean(truth[single][np.arange(single.sum()), winner[single]]))
    predicted = np.zeros_like(truth)
    predicted[np.arange(len(winner)), winner] = True
    precision = []
    for k in range(len(labels)):
        chosen = predicted[single, k]
        precision.append(float(np.mean(truth[single, k][chosen])) if chosen.any() else 0.0)
    multi = ~single
    overlap = None
    if multi.any():
        sets = probabilities[multi] >= 0.5
        overlap = float(np.mean(np.all(sets == truth[multi], axis=1)))
        top2 = np.argsort(-probabilities[multi], axis=1)[:, :2]
        top2_hit = float(np.mean([truth[multi][i, top2[i]].all() for i in range(multi.sum())]))
    conditions = {}
    for condition in sorted(set(part["conditions"])):
        mask = np.asarray(part["conditions"]) == condition
        sel = mask & single
        if sel.any():
            conditions[condition] = float(np.mean(truth[sel][np.arange(sel.sum()), winner[sel]]))
    predicted_classes = len(set(winner[single].tolist()))
    return {"accuracy": accuracy, "macro_precision": float(np.mean(precision)), "overlap_exact": overlap,
            "overlap_top2": top2_hit if multi.any() else None, "by_condition": conditions,
            "distinct_predicted_classes": predicted_classes}


def arguments(parser):
    parser.add_argument("--package-root", type=Path)
    parser.add_argument("--legacy", action="store_true", help="call the original fit_joint signature")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--classes", type=int, default=6)
    parser.add_argument("--speakers", type=int, default=18)
    parser.add_argument("--takes", type=int, default=2)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--window", type=int, default=256)
    parser.add_argument("--hop", type=int, default=64)
    parser.add_argument("--anchor-step", type=int, default=80)
    parser.add_argument("--steps", type=int, default=20)
    parser.add_argument("--max-rows", type=int, default=512)
    parser.add_argument("--formulas", default="all")
    parser.add_argument("--options", default="{}", help="JSON JointConfig overrides (new engine)")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--gpu-count", type=int, default=1)
    return parser


def main(argv=None):
    args = arguments(argparse.ArgumentParser()).parse_args(argv)
    return run(args)


def run(args):
    if args.package_root:
        sys.path.insert(0, str(args.package_root.resolve()))
    import phonolab
    import torch

    torch.set_num_threads(args.threads)
    from phonolab.ast import Node, Spec
    from phonolab.end_to_end import JointConfig, fit_joint

    data, labels, source = build(args, phonolab)
    specs = {"x": Spec(source.shape(), "complex")}
    chosen = FORMULAS if args.formulas == "all" else {k: v for k, v in FORMULAS.items() if k.split()[0] in args.formulas.split(",")}
    results = {"package": str(Path(phonolab.__file__).parent), "labels": labels,
               "rows": {split: int(len(part["x"])) for split, part in data.items()}, "formulas": {}}
    train = data["train"]
    for name, tree in chosen.items():
        node = Node.from_dict(tree)
        options = dict(steps=args.steps, max_rows=args.max_rows, seed=args.seed)
        if not args.legacy:
            options.update(json.loads(args.options))
        started = time.perf_counter()
        try:
            fit = fit_joint(node, {"x": train["x"]}, train["labels"], train["speakers"], specs=specs,
                            layouts={"x": "time-frequency"}, fft_sizes={"x": args.window},
                            time_frames={"x": train["frames"]}, conditions=train["conditions"],
                            owners=train["owners"], record_ids=train["records"], classes=labels,
                            config=JointConfig(**options), device=args.device, gpu_count=args.gpu_count)
        except Exception as exc:  # recorded, never hidden
            results["formulas"][name] = {"error": f"{type(exc).__name__}: {exc}"}
            print(name, "ERROR", exc, flush=True)
            continue
        seconds = time.perf_counter() - started
        trace = [row["loss"] for row in fit.diagnostics["trace"]]
        entry = {"seconds": seconds, "loss_first": trace[0], "loss_max": max(trace), "loss_last_step": trace[-1],
                 "loss_returned": fit.diagnostics["loss"], "rows_used": fit.diagnostics.get("rows_used"),
                 "rows_total": fit.diagnostics.get("rows_total")}
        for key in ("selected_state", "optimizer", "epochs_run", "representation", "restarts", "observations_seen",
                    "stop_reason", "precision", "micro_batch", "data_residency", "polish"):
            if key in fit.diagnostics:
                entry[key] = fit.diagnostics[key]
        for split in ("train", "val", "test"):
            entry[split] = score(fit.model, fit.transform, fit.parameters, node, data[split], specs, labels)
        results["formulas"][name] = entry
        print(name, json.dumps({k: entry[k] for k in ("seconds", "loss_first", "loss_max", "loss_returned")}),
              {s: (round(entry[s]["accuracy"], 4), round(entry[s]["macro_precision"], 4), entry[s]["overlap_exact"],
                   entry[s]["distinct_predicted_classes"]) for s in ("train", "val", "test")}, flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    return results


if __name__ == "__main__":
    main()
