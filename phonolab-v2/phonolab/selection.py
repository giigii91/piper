"""Selection of default values without the final evaluation set (INT-03, L11).

Two things live here:

* :data:`DEFAULT_PROVENANCE` - how the weakest-pair defaults (``end_to_end.WORST_PAIR_DEFAULT`` and
  ``optimize.WORST_PAIR_WEIGHT``) were chosen. Both were kept at 0 by a human decision after reading tables that
  contained the TEST scores of the historical synthetic benchmark (``docs/ETAPA-2.md`` §3.3). Those TEST scores
  describe that benchmark under its own conditions; they are not independent evidence for the choice.
* :func:`select_on_development` and :func:`select_worst_pair_weight` - a selection flow that receives only the
  development splits (TRAIN to fit, VAL to score). The final split is never passed, so it cannot change the choice
  and its absence cannot stop it.

:data:`FROZEN_FINAL_SET` reserves a separate synthetic set (seeds disjoint from those of the historical selection)
for a future independent comparison. Nothing in L11 evaluates anything on it.
"""

from __future__ import annotations

import hashlib
from typing import Callable, Mapping, Sequence

import numpy as np

#: Splits a selection may read. Anything else (``test``, a final set) is outside the selection.
DEVELOPMENT_SPLITS = ("train", "val")

#: INT-03: provenance of the defaults chosen with the historical TEST scores of the synthetic benchmark.
DEFAULT_PROVENANCE = {
    "WORST_PAIR_DEFAULT": {
        "location": "phonolab/end_to_end.py",
        "value": 0.0,
        "parameters": ["decision_worst_pair", "representation_worst_pair"],
        "chosen_by": "human decision after reading VAL and TEST tables",
        "historical_test_used": True,
        "benchmark": "phonolab.jointbench, synthetic corpus (6 classes, 18 speakers, 2 takes), 6 formulas, "
                     "seeds 0-2, 80 steps, joint optimisation (2.2.0)",
        "evidence": ["docs/ETAPA-2.md §3.3", "docs/rezultate-2.1/etapa-2/worst-pair/wp_summary.json"],
        "historical_val_accuracy": {"0, 0": 0.613, "0.1, 0.1": 0.5749, "0.1, 0": 0.5958, "0, 0.1": 0.5565,
                                    "0.03, 0.03": 0.5948},
        "val_only_rule_would_choose": "0, 0",
        "independent_evidence": False,
        "note": "The TEST columns describe that benchmark under its conditions; they are not independent evidence "
                "for the default. On the same runs VAL alone ranks 0, 0 first, so a VAL-only rule gives the same "
                "value; an independent comparison needs FROZEN_FINAL_SET and has not been run.",
    },
    "WORST_PAIR_WEIGHT": {
        "location": "phonolab/optimize.py",
        "value": 0.0,
        "parameters": ["worst_pair"],
        "chosen_by": "human decision after reading the TEST table (classic decision on fixed formula outputs)",
        "historical_test_used": True,
        "benchmark": "docs/rezultate-2.1/etapa-2/classic_worst_pair.py, 6 formulas, seeds 0-2, 80 iterations",
        "evidence": ["docs/ETAPA-2.md §3.3", "docs/rezultate-2.1/etapa-2/worst-pair/classic_wp.json"],
        "historical_val_accuracy": {"0": 0.4071, "0.1": 0.4078, "0.3": 0.4085},
        "val_only_rule_would_choose": "0.3",
        "independent_evidence": False,
        "note": "VAL accuracies differ by at most 0.0014 with no uncertainty estimate; the exact-maximum VAL rule "
                "would pick 0.3. The default 0 rests on 'no measurable effect', not on a VAL-only selection; it is "
                "kept unchanged and marked, pending an independent comparison on FROZEN_FINAL_SET.",
    },
}

#: INT-03: a synthetic set fixed apart from any selection, for a future independent comparison. Same generator and
#: benchmark settings as the historical runs, seeds disjoint from the seeds 0-2 used to choose the defaults.
FROZEN_FINAL_SET = {
    "generator": "phonolab.benchcorpus.generate",
    "spec": {"classes": 6, "speakers": 18, "takes": 2,
             "conditions": ["clean", "noise", "whisper", "echo", "overlap"], "overlap_pairs": 2},
    "seeds": [1000, 1001, 1002],
    "selection_seeds_excluded": [0, 1, 2],
    "used": False,
}


def corpus_digest(rows) -> str:
    """SHA-256 of the generated corpus as it is written: 16-bit PCM, labels, speaker, condition and split."""
    digest = hashlib.sha256()
    for row in rows:
        pcm = np.rint(np.clip(row.pcm, -1, 1) * 32767).astype("<i2")
        digest.update(pcm.tobytes())
        digest.update("|".join((*row.labels, row.speaker, row.condition, row.split, row.record)).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def select_on_development(candidates: Sequence[float], evaluate: Callable[[float], Mapping[str, float]], *,
                          metric: str = "accuracy") -> dict:
    """Return the candidate with the largest development ``metric``; an exact tie keeps the smallest candidate (the
    weakest added term). ``evaluate(candidate)`` sees only what the caller gives it: no tolerance is applied."""
    if not candidates:
        raise ValueError("no candidate to select")
    scores = {float(candidate): dict(evaluate(float(candidate))) for candidate in candidates}
    values = {candidate: score[metric] for candidate, score in scores.items()}
    if any(value is None or not np.isfinite(value) for value in values.values()):
        raise ValueError(f"development metric {metric!r} is missing or not finite: {values}")
    best = max(values.values())
    selected = min(candidate for candidate, value in values.items() if value == best)
    return {"selected": selected, "metric": metric, "rule": "maximum on VAL; exact tie -> smallest candidate",
            "development_scores": scores}


def select_worst_pair_weight(development: Mapping, labels, node, parameters, specs, weights=(0.0, 0.1, 0.3), *,
                             max_iter: int = 80, metric: str = "accuracy") -> dict:
    """INT-03 (L11): choose the weakest-pair weight of the classic decision (``fit_model``) from the development
    splits only: fitted on ``development["train"]``, scored on ``development["val"]``. No other key is read."""
    from .ast import evaluate
    from .end_to_end import JointTransform
    from .jointbench import score
    from .optimize import fit_model

    train, val = development["train"], development["val"]
    values = np.asarray(evaluate(node, {"x": train["x"]}, parameters, specs=specs))
    identity = JointTransform({})

    def scored(weight):
        model = fit_model(values, train["labels"], train["speakers"], conditions=train["conditions"],
                          owners=train["owners"], classes=labels, objective={"worst_pair": weight}, max_iter=max_iter)
        return score(model, identity, parameters, node, val, specs, labels)

    result = select_on_development(weights, scored, metric=metric)
    result["splits_read"] = list(DEVELOPMENT_SPLITS)
    return result
