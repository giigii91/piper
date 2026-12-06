"""Decision and threshold audit for many classes (2.6.2 optimizer audit, section 3).

For K classes of the generic synthetic benchmark (``optimizer_benchmark.make``),
the joint fit runs on TRAIN speakers; thresholds and the ambiguity margin are
calibrated exactly as in the research (``calibrate_decision``, minimax on a
disjoint calibration speaker set); held-out speakers are then decided with the
strict rule (thresholds, UNKNOWN, AMBIGUOUS). The report separates:

* representation separability (``representation`` diagnostics of the fit);
* how much class information the scores carry (argmax, diagnostic only);
* what the strict thresholded rule does with it (recognized / UNKNOWN /
  AMBIGUOUS, per recording and per window), before and after calibration.

Usage: ``python decision_audit.py K [speakers] [json options]``.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from optimizer_benchmark import FORMULAS, features, make  # noqa: E402
from phonolab.ast import Spec  # noqa: E402
from phonolab.end_to_end import JointConfig, fit_joint  # noqa: E402
from phonolab.recognize import STATUS_CODE, DecisionRule  # noqa: E402
from phonolab.validation import Observation, Prediction, calibrate_decision, decision_diagnostics  # noqa: E402


def predictions(rule, fit, node, data):
    scores = rule.predict_scores(features(fit, node, data["spectra"]))
    records = {}
    for row, record in enumerate(data["records"]):
        records.setdefault(record, []).append(row)
    out, correct = [], []
    for record, rows in records.items():
        window = scores[rows]
        record_scores = window.mean(axis=0)
        record_mask, record_codes = rule.decide_codes(record_scores[None, :])
        _, window_codes = rule.decide_codes(window)
        label = data["labels"][rows[0]]
        chosen = [name for name, flag in zip(rule.labels, record_mask[0]) if flag]
        correct.append(bool(record_codes[0] == STATUS_CODE["RECOGNIZED"]) and chosen == [label])
        observation = Observation(record, data["speakers"][rows[0]], record, "clean", (label,))
        out.append(Prediction(observation, record_scores, window,
                              abstained=bool(record_codes[0] == STATUS_CODE["AMBIGUOUS"]),
                              unknown=bool(record_codes[0] == STATUS_CODE["UNKNOWN"]),
                              window_abstained=window_codes == STATUS_CODE["AMBIGUOUS"],
                              window_eligible=np.ones(len(rows), dtype=bool),
                              window_unknown=window_codes == STATUS_CODE["UNKNOWN"]))
    return out, float(np.mean(correct))


def audit(classes, speakers=24, formula="abs", options=None):
    options = dict(options or {})
    data = {key: options.pop(key) for key in ("size", "noise", "records", "frames") if key in options}
    data.setdefault("size", 128)
    data.setdefault("noise", 0.6)
    train = make(classes, speakers, **data)
    calibration = make(classes, 6, split=2, **data)
    heldout = make(classes, 8, split=1, **data)
    node = FORMULAS[formula]
    started = time.perf_counter()
    fit = fit_joint(node, {"spectral": train["spectra"]}, train["labels"], train["speakers"],
                    specs={"spectral": Spec((1, train["bins"]), "complex")}, layouts={"spectral": "time-frequency"},
                    conditions=train["conditions"], owners=train["owners"], record_ids=train["records"],
                    weights=train["weights"], config=JointConfig(**{"gradient_check": False, **options}))
    seconds = time.perf_counter() - started
    rule = DecisionRule.from_dict(fit.model.to_dict())
    labels = rule.labels
    held, strict_before = predictions(rule, fit, node, heldout)
    before = decision_diagnostics(held, labels)
    calibrated = calibrate_decision(predictions(rule, fit, node, calibration)[0], labels)
    from dataclasses import replace

    rule = replace(rule, thresholds=np.asarray(calibrated["thresholds"]), min_margin=float(calibrated["min_margin"]))
    held, strict_after = predictions(rule, fit, node, heldout)
    after = decision_diagnostics(held, labels)
    representation = fit.diagnostics["representation"]["selected"]["features"]

    def brief(report):
        return {"argmax_record_accuracy": report["argmax_per_record"]["accuracy"],
                "argmax_window_accuracy": report["argmax_per_window"]["accuracy"],
                "record_statuses": {k: report["statuses_per_record"][k] for k in
                                    ("recognized_rate", "unknown_rate", "ambiguous_rate")},
                "window_statuses": {k: report["statuses_per_window"][k] for k in
                                    ("recognized_rate", "unknown_rate", "ambiguous_rate")},
                "top1_top2_gap_median": (report["top1_top2_gap"] or {}).get("q50")}

    own = [item["own_class"]["q50"] for item in after["scores_per_class"].values() if item["own_class"]]
    other = [item["other_classes"]["q50"] for item in after["scores_per_class"].values() if item["other_classes"]]
    return {"classes": classes, "speakers": speakers, "formula": formula, "fit_seconds": seconds,
            "chance": 1 / classes, "convergence": fit.diagnostics["convergence"]["status"],
            "representation": {key: representation.get(key) for key in
                               ("fisher_ratio", "worst_pair_fisher", "speaker_fraction",
                                "leave_one_speaker_out_accuracy") if key in representation},
            "thresholds_fixed_0_5": {**brief(before), "strict_record_correct_rate": strict_before},
            "thresholds_calibrated": {**brief(after), "strict_record_correct_rate": strict_after,
                                      "threshold_median": float(np.median(calibrated["thresholds"])),
                                      "threshold_min": float(np.min(calibrated["thresholds"])),
                                      "threshold_max": float(np.max(calibrated["thresholds"])),
                                      "min_margin": calibrated["min_margin"]},
            "median_score_own_class": float(np.median(own)) if own else None,
            "median_score_other_classes": float(np.median(other)) if other else None}


if __name__ == "__main__":
    classes = int(sys.argv[1])
    speakers = int(sys.argv[2]) if len(sys.argv) > 2 else 24
    options = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    formula = options.pop("formula", "abs")
    print(json.dumps(audit(classes, speakers, formula, options), default=float))
