"""Synthetic many-class benchmark for the joint optimizer (2.6.2 audit).

Generic, language-free data: every class owns ``components`` spectral peaks at
random bins (drawn from a seeded generator, not phoneme-specific); every
speaker scales all frequencies and the loudness; each frame has its own random
phase and additive noise. ``informative=False`` draws the peak pattern of each
frame independently of its label: no classifier can beat chance there.

The rows are the complete complex RFFT of one rectangular window (history 1),
fed to ``fit_joint`` exactly as the research engine does (per-recording weights,
speakers, conditions, owners, recording ids). Held-out speakers measure what
the fitted representation and decision transfer.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from phonolab.ast import Node, Spec, evaluate, leaf  # noqa: E402
from phonolab.end_to_end import JointConfig, fit_joint  # noqa: E402


def make(classes, speakers, *, records=2, frames=8, size=64, seed=0, split=0, informative=True, components=3,
         noise=0.35, imbalance=1.0, durations=None):
    """``seed`` fixes the class patterns (shared by every split); ``split`` draws other speakers and frames."""
    bins = size // 2 + 1
    patterns = np.random.default_rng([seed, classes, size])
    pattern = patterns.uniform(3, bins - 4, size=(classes, components))
    amplitude = patterns.uniform(0.6, 1.4, size=(classes, components))
    rng = np.random.default_rng([seed, classes, speakers, split])
    shift = rng.uniform(0.92, 1.08, size=speakers)
    gain = np.exp(rng.normal(0, 0.5, size=speakers))
    # imbalance: class k keeps a fraction imbalance ** (k / (classes - 1)) of its recordings (>= 1).
    per_class = [max(1, int(round(records * imbalance ** (k / max(1, classes - 1))))) for k in range(classes)]
    t = np.arange(size)
    spectra, labels, speaker_ids, record_ids, conditions, owners, weights = [], [], [], [], [], [], []
    for s in range(speakers):
        for k in range(classes):
            for r in range(per_class[k]):
                length = frames if durations is None else int(rng.choice(durations))
                record = f"s{s}-c{k}-r{r}"
                for f in range(length):
                    source = k if informative else int(rng.integers(classes))
                    phase = rng.uniform(0, 2 * np.pi, size=components)
                    wave = sum(amplitude[source, j] * np.sin(2 * np.pi * pattern[source, j] * shift[s] * t / size + phase[j])
                               for j in range(components))
                    wave = gain[s] * wave + noise * rng.standard_normal(size)
                    spectra.append(np.fft.rfft(wave)[None, :])
                    labels.append(f"k{k:02d}")
                    speaker_ids.append(f"s{s}")
                    record_ids.append(record)
                    conditions.append("clean")
                    owners.append(record)
                    weights.append(1.0 / length)
    spectra = np.asarray(spectra)
    return {"spectra": spectra, "labels": labels, "speakers": speaker_ids, "records": record_ids,
            "conditions": conditions, "owners": owners, "weights": np.asarray(weights), "bins": bins, "size": size}


FORMULAS = {"abs": Node("abs", (leaf("spectral"),)), "complex": leaf("spectral")}


def features(fit, node, spectra):
    transformed = fit.transform.apply({"spectral": spectra})
    return evaluate(node, transformed, fit.parameters)


def macro_f1(truth, predicted, classes):
    scores = []
    for label in classes:
        tp = sum(1 for a, b in zip(truth, predicted) if a == label and b == label)
        fp = sum(1 for a, b in zip(truth, predicted) if a != label and b == label)
        fn = sum(1 for a, b in zip(truth, predicted) if a == label and b != label)
        scores.append(0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return float(np.mean(scores))


def run(train, test, formula, config, objective=None):
    node = FORMULAS[formula]
    started = time.perf_counter()
    fit = fit_joint(node, {"spectral": train["spectra"]}, train["labels"], train["speakers"],
                    specs={"spectral": Spec((1, train["bins"]), "complex")}, layouts={"spectral": "time-frequency"},
                    conditions=train["conditions"], owners=train["owners"], record_ids=train["records"],
                    weights=train["weights"], config=config, objective=objective)
    seconds = time.perf_counter() - started
    classes = fit.model.labels
    out = {}
    for split, data in (("train", train), ("heldout", test)):
        logits = fit.model.logits(features(fit, node, data["spectra"]))
        predicted = [classes[i] for i in logits.argmax(axis=1)]
        out[f"{split}_argmax_macro_f1"] = macro_f1(data["labels"], predicted, classes)
        out[f"{split}_argmax_accuracy"] = float(np.mean([a == b for a, b in zip(data["labels"], predicted)]))
    d = fit.diagnostics
    weights = np.abs(fit.model.weights)
    if fit.model.quadratic is not None:
        weights = np.maximum(weights, np.abs(fit.model.quadratic))
    out.update(seconds=seconds, steps=d["steps"], steps_run=d["steps_run"], epochs=d["epochs_run"],
               best_step=d["monitor"]["best_step"], selected=d["selected_state"], stop=d["stop_reason"],
               restarts=d["restarts"], initial_monitor=d["monitor"]["initial_objective"],
               best_monitor=d["monitor"]["best_objective"], max_abs_weight=float(weights.max()),
               zero_classifier=bool(weights.max() == 0 and np.abs(fit.model.bias).max() == 0),
               gradient_passed=(d.get("gradient_verification") or {}).get("passed"),
               adaptive=d.get("adaptive"), convergence=d.get("convergence"))
    return out


if __name__ == "__main__":
    classes, speakers, formula = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    options = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
    data = {key: options.pop(key) for key in ("informative", "size", "noise", "records", "frames", "imbalance",
                                              "components", "durations") if key in options}
    seed = options.pop("data_seed", 0)
    objective = options.pop("objective", None)
    train = make(classes, speakers, seed=seed, **data)
    test = make(classes, 8, seed=seed, split=1, **data)
    print(json.dumps({"rows": len(train["labels"]), **run(train, test, formula, JointConfig(**options), objective)},
                     default=str))
