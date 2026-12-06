"""Balanced evaluation, independent acceptance, and statistical controls."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, fields, replace
from math import isfinite
from typing import Any

import numpy as np


@dataclass(frozen=True)
class Observation:
    id: str
    speaker: str
    source: str
    condition: str
    labels: tuple[str, ...]
    synthetic: bool = False
    origin: str | None = None
    sources: tuple[str, ...] = ()
    speakers: tuple[str, ...] = ()
    origin_ids: tuple[str, ...] = ()
    origin_kind: str | None = None

    def __post_init__(self) -> None:
        if not self.id or not self.speaker or not self.source:
            raise ValueError("An observation needs an id, speaker, and source")
        for key in ("labels", "sources", "speakers", "origin_ids"):
            field_values = getattr(self, key)
            if isinstance(field_values, str):
                raise ValueError(f"{key} must be a collection of strings")
            values = tuple(dict.fromkeys(field_values))
            if any(not isinstance(value, str) or not value for value in values):
                raise ValueError(f"{key} must contain nonempty strings")
            object.__setattr__(self, key, tuple(sorted(values)))
        origin_kind = self.origin_kind or ("synthetic" if self.synthetic else "natural")
        if origin_kind not in {"natural", "synthetic", "tts", "unknown"}:
            raise ValueError(f"Unknown observation origin kind {origin_kind!r}")
        object.__setattr__(self, "origin_kind", origin_kind)

    @property
    def provenance_sources(self) -> tuple[str, ...]:
        return self.sources or (self.source,)

    @property
    def provenance_speakers(self) -> tuple[str, ...]:
        return self.speakers or (self.speaker,)

    @property
    def origins(self) -> tuple[str, ...]:
        return self.origin_ids or (self.origin or self.id,)

    @property
    def speaker_key(self) -> str:
        speakers = self.provenance_speakers
        return speakers[0] if len(speakers) == 1 else " + ".join(speakers)


@dataclass(frozen=True)
class Prediction:
    observation: Observation
    scores: Any
    window_scores: Any = None
    decision: Any = None
    window_decisions: Any = None
    abstained: bool | None = None
    window_abstained: Any = None
    window_eligible: Any = None
    unknown: bool | None = None
    window_unknown: Any = None


@dataclass(frozen=True)
class _Counts:
    units: int
    covered: int
    matches: int
    truth: np.ndarray
    confusion: np.ndarray
    score_sums: np.ndarray
    margin_sum: float
    margin_count: int
    margin_min: float | None
    minimum_score: np.ndarray
    maximum_score: np.ndarray


def _validate_vocabulary(labels: Sequence[str]) -> tuple[str, ...]:
    vocabulary = tuple(labels)
    if not vocabulary or len(set(vocabulary)) != len(vocabulary) or any(
        not isinstance(label, str) or not label for label in vocabulary
    ):
        raise ValueError("Evaluation requires a nonempty vocabulary of unique labels")
    return vocabulary


def _check_observations(observations: Sequence[Observation]) -> None:
    if len({item.id for item in observations}) != len(observations):
        raise ValueError("Observation ids must be unique")


def _threshold_array(thresholds: float | Sequence[float] | Mapping[str, float],
                     labels: tuple[str, ...]) -> np.ndarray:
    if isinstance(thresholds, Mapping):
        if set(thresholds) != set(labels):
            raise ValueError("Threshold mapping must match the label vocabulary")
        thresholds = [thresholds[label] for label in labels]
    values = np.asarray(thresholds, dtype=np.float64)
    if values.ndim == 0:
        values = np.broadcast_to(values, (len(labels),))
    if values.shape != (len(labels),) or not np.isfinite(values).all():
        raise ValueError("Supply one finite threshold per label or a shared scalar")
    return values


def _count(scores: Any, decisions: Any, truth: np.ndarray, thresholds: np.ndarray,
           *, record: bool, abstained=None) -> _Counts:
    width = len(truth)
    if scores is None:
        rows = np.full((1, width), np.nan) if record else np.empty((0, width))
    else:
        array = np.asarray(scores)
        if np.iscomplexobj(array):
            raise ValueError("Classification scores must be real")
        rows = np.asarray(array, dtype=np.float64)
        if record:
            if rows.shape != (width,):
                raise ValueError("A recording score must have shape (labels,)")
            rows = rows[np.newaxis, :]
        if rows.ndim != 2 or rows.shape[1] != width:
            raise ValueError("Window scores must have shape (windows, labels)")
    covered = np.isfinite(rows).all(axis=1)
    if abstained is not None:
        abstained = np.asarray(abstained)
        if record and abstained.ndim == 0:
            abstained = abstained.reshape(1)
        if abstained.shape != covered.shape or abstained.dtype != np.bool_:
            raise ValueError("An abstention mask must be boolean and match the score rows")
        covered &= ~abstained
    finite_rows = rows[covered]
    if decisions is None:
        predicted = finite_rows >= thresholds
    else:
        decisions = np.asarray(decisions)
        if record and decisions.shape == (width,):
            decisions = decisions[np.newaxis, :]
        if decisions.dtype != np.bool_ or decisions.shape != rows.shape:
            raise ValueError("Decisions must be boolean and match the score shape")
        predicted = decisions[covered]
    positive = predicted.sum(axis=0, dtype=np.int64)
    negative = len(finite_rows) - positive
    confusion = np.stack((positive * truth, positive * ~truth, negative * ~truth, negative * truth))
    matches = int(np.all(predicted == truth, axis=1).sum())
    sums = finite_rows.sum(axis=0)
    score_sums = np.stack((sums * truth, sums * ~truth))
    margin = 0.0
    margin_count = 0
    margin_min = None
    if len(finite_rows):
        if truth.any() and (~truth).any():
            row_margins = finite_rows[:, truth].min(axis=1) - finite_rows[:, ~truth].max(axis=1)
        else:
            row_margins = ((finite_rows - thresholds) * np.where(truth, 1.0, -1.0)).min(axis=1)
        margin = float(row_margins.sum())
        margin_count = len(finite_rows)
        margin_min = float(row_margins.min())
    return _Counts(len(rows), len(finite_rows), matches, truth, confusion, score_sums, margin, margin_count,
                   margin_min, finite_rows.min(axis=0, initial=np.inf),
                   finite_rows.max(axis=0, initial=-np.inf))


def _ratio(num: float, den: float) -> float | None:
    return float(num / den) if den else None


def _mean(values: Iterable[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return float(np.mean(known)) if known else None


def _sequential_sum(values: np.ndarray, shape: tuple[int, ...]) -> np.ndarray:
    """Sum along axis 0 strictly in row order (``np.cumsum`` is sequential), like a Python ``+=`` loop."""
    if not len(values):
        return np.zeros(shape, dtype=np.float64)
    return np.cumsum(values, axis=0)[-1]


def _summary_totals(rows: Sequence[tuple[Observation, _Counts]], width: int) -> dict[str, Any]:
    """Accumulators of ``_summary``, computed by one fused pass over the stacked counts.

    Integer totals are exact; weighted floating totals are summed in the same
    order as the row loop they replace, so every metric is bit-identical.
    """
    used = [(obs, counts) for obs, counts in rows if counts.units]
    speaker_records = Counter(obs.speaker_key for obs, _ in used)
    count = len(used)
    unit = np.fromiter((counts.units for _, counts in used), dtype=np.int64, count=count)
    covered_units = np.fromiter((counts.covered for _, counts in used), dtype=np.int64, count=count)
    matched = np.fromiter((counts.matches for _, counts in used), dtype=np.int64, count=count)
    margin_counts = np.fromiter((counts.margin_count for _, counts in used), dtype=np.int64, count=count)
    margin_sums = np.fromiter((counts.margin_sum for _, counts in used), dtype=np.float64, count=count)
    records_per_speaker = np.fromiter((speaker_records[obs.speaker_key] for obs, _ in used), dtype=np.int64, count=count)
    weight = 1.0 / (records_per_speaker * unit)
    truth = np.asarray([counts.truth for _, counts in used], dtype=bool).reshape(count, width)
    confusion = np.asarray([counts.confusion for _, counts in used], dtype=np.int64).reshape(count, 4, width)
    score_sums = np.asarray([counts.score_sums for _, counts in used], dtype=np.float64).reshape(count, 2, width)
    absent = np.stack((truth, ~truth), axis=1) * (unit - covered_units)[:, None, None]

    units, covered, matches = int(unit.sum()), int(covered_units.sum()), int(matched.sum())
    total_weight, covered_weight, match_weight, margin_weight, margin_sum = (
        float(value) for value in _sequential_sum(
            np.stack((weight * unit, weight * covered_units, weight * matched, weight * margin_counts,
                      weight * margin_sums), axis=1), (5,)))
    minima = [counts.margin_min for _, counts in used if counts.margin_min is not None]
    margin_min = min(minima) if minima else None
    raw = confusion.sum(axis=0) if count else np.zeros((4, width), dtype=np.int64)
    balanced = _sequential_sum(weight[:, None, None] * confusion, (4, width))
    sums = _sequential_sum(weight[:, None, None] * score_sums, (2, width))
    all_support = (unit[:, None] * truth).sum(axis=0) if count else np.zeros(width, dtype=np.int64)
    abstentions = absent.sum(axis=0) if count else np.zeros((2, width), dtype=np.int64)
    balanced_abstentions = _sequential_sum(weight[:, None, None] * absent, (2, width))
    speakers = np.empty(count, dtype=object)
    speakers[:] = [obs.speaker_key for obs, _ in used]
    return {
        "units": units, "covered": covered, "matches": matches, "total_weight": total_weight,
        "covered_weight": covered_weight, "match_weight": match_weight, "margin_weight": margin_weight,
        "margin_sum": margin_sum, "margin_min": margin_min, "raw": raw, "balanced": balanced, "sums": sums,
        "all_support": all_support, "abstentions": abstentions, "balanced_abstentions": balanced_abstentions,
        "support_speakers": [set(speakers[truth[:, index]].tolist()) for index in range(width)],
        "negative_speakers": [set(speakers[~truth[:, index]].tolist()) for index in range(width)],
        "speakers": len(speaker_records),
    }


def _summary(rows: Sequence[tuple[Observation, _Counts]], labels: tuple[str, ...]) -> dict[str, Any]:
    totals = _summary_totals(rows, len(labels))
    units, covered, matches = totals["units"], totals["covered"], totals["matches"]
    total_weight, covered_weight, match_weight = totals["total_weight"], totals["covered_weight"], totals["match_weight"]
    margin_weight, margin_sum, margin_min = totals["margin_weight"], totals["margin_sum"], totals["margin_min"]
    raw, balanced, sums, all_support = totals["raw"], totals["balanced"], totals["sums"], totals["all_support"]
    abstentions, balanced_abstentions = totals["abstentions"], totals["balanced_abstentions"]
    support_speakers, negative_speakers = totals["support_speakers"], totals["negative_speakers"]
    per_label = {}
    for index, label in enumerate(labels):
        tp, fp, tn, fn = balanced[:, index]
        support = int(all_support[index])
        precision = _ratio(tp, tp + fp)
        positive_abstained, negative_abstained = balanced_abstentions[:, index]
        # A withheld positive is a false negative. A withheld negative is a
        # coverage error and cannot count as a correct rejection or false alarm.
        total_positive = tp + fn + positive_abstained
        total_negative = tn + fp + negative_abstained
        recall = _ratio(tp, total_positive)
        positive_score = _ratio(sums[0, index], tp + fn)
        negative_score = _ratio(sums[1, index], tn + fp)
        per_label[label] = {
            "accuracy": _ratio(tp + tn, total_positive + total_negative),
            "covered_accuracy": _ratio(tp + tn, tp + tn + fp + fn),
            "precision": 0.0 if precision is None and support and tp + fn else precision,
            "recall": recall,
            "sensitivity": recall,
            "f1": _ratio(2 * tp, 2 * tp + fp + fn + positive_abstained),
            "specificity": _ratio(tn, total_negative),
            "false_positive_rate": _ratio(fp, total_negative),
            "false_negative_rate": _ratio(fn + positive_abstained, total_positive),
            "negative_error_rate": _ratio(fp + negative_abstained, total_negative),
            "balanced_accuracy": _mean((recall, _ratio(tn, total_negative)))
            if total_positive and total_negative else None,
            "support": support,
            "negative_support": units - support,
            "support_speakers": len(support_speakers[index]),
            "negative_support_speakers": len(negative_speakers[index]),
            "support_with_prediction": int(raw[0, index] + raw[3, index]),
            "true_positive": int(raw[0, index]),
            "false_positive": int(raw[1, index]),
            "true_negative": int(raw[2, index]),
            "false_negative": int(raw[3, index] + abstentions[0, index]),
            "covered_false_negative": int(raw[3, index]),
            "abstained_positive": int(abstentions[0, index]),
            "abstained_negative": int(abstentions[1, index]),
            "mean_positive_score": positive_score,
            "mean_negative_score": negative_score,
            "separation": None if positive_score is None or negative_score is None
            else positive_score - negative_score,
        }
    return {
        "units": units,
        "covered": covered,
        "raw_exact_matches": matches,
        "coverage": _ratio(covered_weight, total_weight),
        "exact_match": _ratio(match_weight, total_weight),
        "covered_exact_match": _ratio(match_weight, covered_weight),
        "macro_f1": _mean(metric["f1"] for metric in per_label.values()),
        "macro_recall": _mean(metric["recall"] for metric in per_label.values()),
        "margin": _ratio(margin_sum, margin_weight),
        "minimum_margin": margin_min,
        "speakers": totals["speakers"],
        "per_label": per_label,
    }


def _group_summary(rows: Sequence[tuple[Observation, _Counts, _Counts]], labels: tuple[str, ...],
                   group: Callable[[Observation], Iterable[str]], *, include_windows: bool = False
                   ) -> dict[str, Any]:
    grouped = defaultdict(list)
    for observation, record, windows in rows:
        for key in group(observation):
            grouped[key].append((observation, record, windows))
    output = {}
    for key, items in sorted(grouped.items()):
        record_summary = _summary([(observation, record) for observation, record, _ in items], labels)
        if include_windows:
            record_summary["per_window"] = _summary(
                [(observation, windows) for observation, _, windows in items], labels
            )
        output[key] = record_summary
    return output


def _stability(grouped: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    estimates = [metrics["exact_match"] for metrics in grouped.values() if metrics["exact_match"] is not None]
    return {
        "groups": len(estimates),
        "minimum_exact_match": min(estimates, default=None),
        "mean_exact_match": _mean(estimates),
        "exact_match_std": float(np.std(estimates)) if estimates else None,
    }


def _scope_metrics(rows: Sequence[tuple[Observation, _Counts, _Counts]],
                   vocabulary: tuple[str, ...]) -> dict[str, Any]:
    observations = tuple(observation for observation, _, _ in rows)
    return {
        "counts": {
            "recordings": len(rows),
            "speakers": len({speaker for observation in observations for speaker in observation.provenance_speakers}),
            "sources": len({source for observation in observations for source in observation.provenance_sources}),
            **{kind: sum(obs.origin_kind == kind for obs in observations)
               for kind in ("natural", "synthetic", "tts", "unknown")},
            "multi_speaker": sum(len(observation.provenance_speakers) > 1 for observation in observations),
        },
        "per_record": _summary([(observation, record) for observation, record, _ in rows], vocabulary),
        "per_window": _summary([(observation, windows) for observation, _, windows in rows], vocabulary),
        "record_window_coverage": _ratio(sum(windows.covered > 0 for _, _, windows in rows), len(rows)),
    }


BACKGROUND_GROUPS = ("silence", "noise", "artificial", "no_voice")


def _background_groups(observation: Observation) -> tuple[str, ...]:
    if observation.labels:
        return ()
    condition = observation.condition.casefold().replace("-", "_").replace(" ", "_")
    if "silence" in condition or "liniște" in condition or "liniste" in condition:
        return ("silence",)
    if "tone" in condition or "ton_artificial" in condition or "artificial" in condition:
        return ("artificial",)
    if "no_voice" in condition or "fără_voce" in condition or "fara_voce" in condition:
        # The built-in no_voice control is broadband noise. Other explicitly
        # annotated nonvocal clips can contain arbitrary background.
        return ("no_voice", "noise") if condition.startswith("aug:no_voice") else ("no_voice",)
    if "noise" in condition or "zgomot" in condition:
        return ("noise",)
    return ("no_voice",)


def _direction_tally(rows, index, expect_present):
    rows = [(observation, count) for observation, count in rows if count.units]
    speakers = Counter(observation.provenance_speakers for observation, _ in rows)
    decisions, errors = (0, 3) if expect_present else (2, 1)
    count = covered = correct = incorrect = 0
    weighted_correct = weighted_error = weighted_covered = 0.0
    observations_with_score = []
    for observation, tally in rows:
        weight = 1 / (speakers[observation.provenance_speakers] * tally.units)
        hit = int(tally.confusion[decisions, index])
        error = int(tally.confusion[errors, index])
        count += tally.units
        covered += tally.covered
        correct += hit
        incorrect += error
        weighted_correct += hit * weight
        weighted_error += error * weight
        weighted_covered += tally.covered * weight
        if tally.covered:
            observations_with_score.append(tally.minimum_score[index] if expect_present else tally.maximum_score[index])
    return {
        "support": count, "recordings": len(rows), "speakers": len(speakers), "covered": covered,
        "correct": correct, "wrong_decision": incorrect, "abstained": count - covered,
        "correct_rate": _ratio(weighted_correct, len(speakers)),
        "wrong_decision_rate": _ratio(weighted_error, len(speakers)),
        "coverage": _ratio(weighted_covered, len(speakers)),
        "edge_score": (float(min(observations_with_score) if expect_present else max(observations_with_score))
                       if observations_with_score else None),
    }


def _direction(positive_rows, negative_rows, index, threshold):
    positive = _direction_tally(positive_rows, index, True)
    negative = _direction_tally(negative_rows, index, False)
    sensitivity, specificity = positive["correct_rate"], negative["correct_rate"]
    false_positive = negative["wrong_decision_rate"]
    positive_edge, negative_edge = positive["edge_score"], negative["edge_score"]
    return {
        "evidence": "evaluated" if positive["support"] and negative["support"] else "insufficient_evidence",
        "positive": positive, "negative": negative,
        "sensitivity": sensitivity,
        "precision": _ratio(positive["correct"], positive["correct"] + negative["wrong_decision"]),
        "balanced_precision": _ratio(sensitivity, sensitivity + false_positive)
        if sensitivity is not None and false_positive is not None else None,
        "specificity": specificity,
        "false_positive_rate": false_positive,
        "false_negative_rate": None if sensitivity is None else min(1.0, max(0.0, 1 - sensitivity)),
        "score_gap": None if positive_edge is None or negative_edge is None else positive_edge - negative_edge,
        "robust_margin": None if positive_edge is None or negative_edge is None
        else min(positive_edge - threshold, threshold - negative_edge),
        "false_positive": negative["wrong_decision"],
        "false_negative": positive["wrong_decision"] + positive["abstained"],
        "negative_abstentions": negative["abstained"],
    }


def _comparisons(rows, labels, opposing_labels, thresholds):
    pairwise = []
    background = {}
    on_background = {kind: [] for kind in BACKGROUND_GROUPS}
    by_label = defaultdict(list)
    for row in rows:
        for label in row[0].labels:
            by_label[label].append(row)
        for kind in _background_groups(row[0]):
            on_background[kind].append(row)
    for index, target in enumerate(labels):
        target_present = by_label[target]
        for rival in opposing_labels:
            if rival == target:
                continue
            positive = [row for row in target_present if rival not in row[0].labels]
            negative = [row for row in by_label[rival] if target not in row[0].labels]
            pairwise.append({
                "target": target, "rival": rival,
                "per_record": _direction([(obs, record) for obs, record, _ in positive],
                                         [(obs, record) for obs, record, _ in negative],
                                         index, thresholds[index]),
                "per_window": _direction([(obs, windows) for obs, _, windows in positive],
                                         [(obs, windows) for obs, _, windows in negative],
                                         index, thresholds[index]),
            })
        background[target] = {
            kind: {
                "per_record": _direction([(obs, record) for obs, record, _ in target_present],
                                         [(obs, record) for obs, record, _ in negative],
                                         index, thresholds[index]),
                "per_window": _direction([(obs, windows) for obs, _, windows in target_present],
                                         [(obs, windows) for obs, _, windows in negative],
                                         index, thresholds[index]),
            }
            for kind, negative in on_background.items()
        }
    return pairwise, background


def _group_extremes(groups):
    extremes = {}
    for key in ("exact_match", "coverage", "minimum_margin"):
        values = {name: metrics[key] for name, metrics in groups.items() if metrics[key] is not None}
        extremes[key] = {"value": None, "group": None}
        if values:
            group = min(values, key=values.get)
            extremes[key] = {"value": values[group], "group": group}
    return extremes


def _label_stability(groups, labels):
    output = {}
    for label in labels:
        values = {name: metrics["per_label"][label] for name, metrics in groups.items()}
        metrics = {}
        for key in ("sensitivity", "specificity", "false_positive_rate", "false_negative_rate"):
            known = {name: scores[key] for name, scores in values.items() if scores[key] is not None}
            worst = (max if key.endswith("_rate") else min)(known, key=known.get) if known else None
            metrics[key] = {"groups_with_evidence": len(known), "worst_group": worst,
                            "worst_value": None if worst is None else known[worst],
                            "std": None if not known else float(np.std(list(known.values())))}
        output[label] = metrics
    return output


def _select_target(values, index):
    return None if values is None else np.asarray(values)[..., [index]]


def _abstained_mask(abstained, unknown, is_positive):
    if unknown is None or not is_positive:
        return abstained
    return unknown if abstained is None else np.logical_or(abstained, unknown)


def _eligibility_summary(rows, eligible_rows):
    fractions = defaultdict(list)
    for (obs, _, requested), (_, _, eligible) in zip(rows, eligible_rows):
        fractions[obs.provenance_speakers].append(_ratio(eligible.units, requested.units) or 0.0)
    return _mean(_mean(items) for items in fractions.values())


def evaluate(predictions: Iterable[Prediction], labels: Sequence[str], *,
             thresholds: float | Sequence[float] | Mapping[str, float] = 0.5,
             groups: bool = True, target: str | None = None,
             negative_labels: Sequence[str] = ()) -> dict[str, Any]:
    """Evaluate equal-weight speakers, then recordings, then windows within a recording.

    An abstention is an error and a missed positive for each present label.
    Covered accuracy is reported separately. A finite all-negative decision remains a valid
    prediction for silence or other recordings whose label set is empty.
    """
    vocabulary = _validate_vocabulary(labels)
    threshold_values = _threshold_array(thresholds, vocabulary)
    opposing_labels = tuple(dict.fromkeys((*vocabulary, *negative_labels)))
    target_index = None
    if target is not None:
        if target not in vocabulary:
            raise ValueError(f"Target {target!r} is absent from the model vocabulary")
        target_index = vocabulary.index(target)
        vocabulary = (target,)
        threshold_values = threshold_values[[target_index]]
    predictions = tuple(predictions)
    observations = tuple(prediction.observation for prediction in predictions)
    _check_observations(observations)
    label_set = set(opposing_labels)
    rows = []
    eligible_rows = []
    for prediction in predictions:
        observation = prediction.observation
        if set(observation.labels) - label_set:
            raise ValueError(f"Unknown reference labels in {observation.id}")
        truth = np.isin(vocabulary, observation.labels)
        record_scores, window_scores = prediction.scores, prediction.window_scores
        decision, window_decisions = prediction.decision, prediction.window_decisions
        if target_index is not None:
            record_scores, window_scores, decision, window_decisions = (
                _select_target(value, target_index)
                for value in (record_scores, window_scores, decision, window_decisions)
            )
        record = _count(record_scores, decision, truth, threshold_values, record=True,
                        abstained=_abstained_mask(prediction.abstained, prediction.unknown, truth.any()))
        eligible = prediction.window_eligible
        eligible_counts = None
        abstained = _abstained_mask(prediction.window_abstained, prediction.window_unknown, truth.any())
        if eligible is not None:
            eligible = np.asarray(eligible)
            if (window_scores is None or eligible.dtype != np.bool_ or
                    eligible.shape != (len(window_scores),)):
                raise ValueError("A window eligibility mask must be boolean and match the score rows")
            if abstained is not None:
                abstained = np.asarray(abstained)
                if abstained.dtype != np.bool_ or abstained.shape != eligible.shape:
                    raise ValueError("An abstention mask must be boolean and match the score rows")
            abstained = ~eligible if abstained is None else abstained | ~eligible
            eligible_counts = _count(np.asarray(window_scores)[eligible],
                                     None if window_decisions is None else np.asarray(window_decisions)[eligible],
                                     truth, threshold_values, record=False, abstained=abstained[eligible])
        windows = _count(window_scores, window_decisions, truth, threshold_values, record=False,
                         abstained=abstained)
        rows.append((observation, record, windows))
        eligible_rows.append((observation, record, windows if eligible_counts is None else eligible_counts))
    eligible_summary = _summary([(obs, windows) for obs, _, windows in eligible_rows], vocabulary)
    output = {
        "labels": list(vocabulary),
        "target": target,
        "comparison_labels": list(opposing_labels),
        "thresholds": dict(zip(vocabulary, threshold_values.tolist())),
        **_scope_metrics(rows, vocabulary),
        "per_eligible_window": eligible_summary,
        "window_eligible_fraction": _eligibility_summary(rows, eligible_rows),
        "raw_window_eligible_fraction": _ratio(eligible_summary["units"], sum(windows.units for _, _, windows in rows)),
        "positive_records_without_covered_window": sum(
            bool(windows.truth.any()) and windows.covered == 0 for _, _, windows in eligible_rows
        ),
        "recording_exact_match_basis": "all_recordings",
        "window_reference_basis": "clip_labels_inherited_by_window",
        "margin_basis": "minimum_positive_minus_maximum_negative_score_or_signed_threshold_distance",
    }
    if not groups:
        return output
    speakers = _group_summary(rows, vocabulary, lambda obs: (obs.speaker_key,), include_windows=True)
    conditions = _group_summary(rows, vocabulary, lambda obs: (obs.condition or "unspecified",), include_windows=True)
    sources = _group_summary(rows, vocabulary, lambda obs: obs.provenance_sources)
    origin_groups = {}
    for origin in ("natural", "synthetic", "tts", "unknown"):
        items = [row for row in rows if row[0].origin_kind == origin]
        eligible_items = [row for row in eligible_rows if row[0].origin_kind == origin]
        origin_speakers = _group_summary(items, vocabulary, lambda obs: (obs.speaker_key,))
        origin_conditions = _group_summary(items, vocabulary, lambda obs: (obs.condition or "unspecified",))
        origin_groups[origin] = {
            **_scope_metrics(items, vocabulary),
            "per_eligible_window": _summary([(obs, windows) for obs, _, windows in eligible_items], vocabulary),
            "per_condition": origin_conditions,
            "speaker_stability": _stability(origin_speakers),
            "condition_stability": _stability(origin_conditions),
        }
    pairwise, background = _comparisons(rows, vocabulary, opposing_labels, threshold_values)
    if any(item.window_eligible is not None for item in predictions):
        eligible_pairs, eligible_background = _comparisons(eligible_rows, vocabulary, opposing_labels, threshold_values)
        for pair, eligible_pair in zip(pairwise, eligible_pairs):
            pair["per_eligible_window"] = eligible_pair["per_window"]
        for label, kinds in background.items():
            for kind, stats in kinds.items():
                stats["per_eligible_window"] = eligible_background[label][kind]["per_window"]
    output.update({
        "per_speaker": speakers,
        "per_condition": conditions,
        "per_source": sources,
        "recordings": {
            obs.id: {
                "labels": list(obs.labels), "speakers": list(obs.provenance_speakers),
                "sources": list(obs.provenance_sources), "condition": obs.condition,
                "synthetic": obs.synthetic, "recording_covered": bool(record.covered),
                "origin_kind": obs.origin_kind,
                "recording_exact_match": bool(record.matches),
                "windows": windows.units, "windows_covered": windows.covered,
                "windows_eligible": eligible.units,
                "window_eligible_fraction": _ratio(eligible.units, windows.units),
                "window_exact_matches": windows.matches,
            }
            for (obs, record, windows), (_, _, eligible) in zip(rows, eligible_rows)
        },
        "by_origin": origin_groups,
        "speaker_stability": _stability(speakers),
        "condition_stability": _stability(conditions),
        "pairwise": pairwise,
        "background": background,
        "worst_group": {"speaker": _group_extremes(speakers), "condition": _group_extremes(conditions)},
        "within_class_stability": {
            "speaker": _label_stability(speakers, vocabulary),
            "condition": _label_stability(conditions, vocabulary),
        },
    })
    return output


def evaluate_target(predictions, labels, target, **kwargs):
    return evaluate(predictions, labels, target=target, **kwargs)


def _calibration_rows(predictions, vocabulary):
    rows, targets, weights = [], [], []
    speaker_counts = Counter(pred.observation.provenance_speakers for pred in predictions)
    for prediction in predictions:
        truth = np.isin(vocabulary, prediction.observation.labels)
        views = []
        if prediction.scores is not None:
            views.append(np.asarray(prediction.scores, dtype=np.float64).reshape(1, -1))
        if prediction.window_scores is not None:
            windows = np.asarray(prediction.window_scores, dtype=np.float64)
            if prediction.window_eligible is not None:
                windows = windows[np.asarray(prediction.window_eligible, dtype=bool)]
            if len(windows):
                views.append(windows)
        for scores in views:
            if scores.ndim != 2 or scores.shape[1] != len(vocabulary):
                raise ValueError("Calibration scores must have one column per model label")
            scores = scores[np.isfinite(scores).all(axis=1)]
            if len(scores):
                if np.any((scores < 0) | (scores > 1)):
                    raise ValueError("Calibration expects scores in [0, 1]")
                rows.append(scores)
                targets.append(np.broadcast_to(truth, scores.shape))
                weights.append(np.full(len(scores), 1 / (
                    len(views) * len(scores) * speaker_counts[prediction.observation.provenance_speakers]
                )))
    if not rows:
        return np.empty((0, len(vocabulary))), np.empty((0, len(vocabulary)), dtype=bool), np.empty(0)
    return np.concatenate(rows), np.concatenate(targets), np.concatenate(weights)


def _fit_threshold(values, truth, weights):
    lowest_positive = float(values[truth].min())
    highest_negative = float(values[~truth].max())
    if lowest_positive > highest_negative:
        midpoint = highest_negative + (lowest_positive - highest_negative) / 2
        if midpoint > highest_negative:
            return midpoint
    order = np.argsort(values, kind="stable")
    values, truth, weights = values[order], truth[order], weights[order]
    distinct = np.unique(values)
    thresholds = np.unique(np.r_[0.0, 0.5, 1.0, distinct,
                                 distinct[:-1] + np.diff(distinct) / 2])
    split = np.searchsorted(values, thresholds)
    positives = np.r_[0.0, np.cumsum(weights * truth)]
    negatives = np.r_[0.0, np.cumsum(weights * ~truth)]
    recall = 1 - positives[split] / positives[-1]
    specificity = negatives[split] / negatives[-1]
    # Prioritize the weaker of the two decisions, then balanced accuracy.
    # Prefer a central threshold when the observed error counts are tied.
    winner = np.lexsort((np.abs(thresholds - 0.5), -(recall + specificity),
                         -np.minimum(recall, specificity)))[0]
    return float(thresholds[winner])


def calibrate_decision(predictions, labels, *, target=None, multilabel=False,
                       minimum_coverage=1.0, minimum_examples=2):
    """Fit thresholds and an ambiguity margin on a caller-supplied development subset."""
    vocabulary = _validate_vocabulary(labels)
    predictions = tuple(predictions)
    _check_observations(tuple(pred.observation for pred in predictions))
    if target is not None and target not in vocabulary:
        raise ValueError(f"Unknown calibration target {target!r}")
    if not 0 < minimum_coverage <= 1 or minimum_examples < 1:
        raise ValueError("Calibration requires positive support and coverage")
    scores, truth, weights = _calibration_rows(predictions, vocabulary)
    thresholds = np.full(len(vocabulary), 0.5)
    support = {}
    for index, label in enumerate(vocabulary):
        if target is not None and label != target:
            continue
        positives = sum(label in pred.observation.labels and pred.scores is not None and
                        bool(np.isfinite(np.asarray(pred.scores)).all()) for pred in predictions)
        negatives = sum(label not in pred.observation.labels and pred.scores is not None and
                        bool(np.isfinite(np.asarray(pred.scores)).all()) for pred in predictions)
        sufficient = min(positives, negatives) >= minimum_examples
        support[label] = {"positive_recordings": positives, "negative_recordings": negatives,
                          "sufficient": sufficient}
        if sufficient:
            thresholds[index] = _fit_threshold(scores[:, index], truth[:, index], weights)
    margin = 0.0
    margin_support = None
    eligible_for_margin = truth.any(axis=1)
    if eligible_for_margin.any() and target is None and not multilabel and len(vocabulary) > 1:
        possible_scores = scores[eligible_for_margin]
        possible_weights = weights[eligible_for_margin]
        tops = np.partition(possible_scores, len(vocabulary) - 2, axis=1)[:, -2:]
        gaps = tops[:, 1] - tops[:, 0]
        order = np.argsort(gaps, kind="stable")
        allowed = (1 - minimum_coverage) * possible_weights.sum()
        cutoff = min(len(order) - 1, np.searchsorted(np.cumsum(possible_weights[order]), allowed, side="right"))
        margin = float(gaps[order[cutoff]] / 2)
        margin_support = _ratio(float(possible_weights[gaps >= margin].sum()), float(possible_weights.sum()))
    return {
        "thresholds": thresholds.tolist(), "min_margin": margin, "label_support": support,
        "sufficient": bool(support) and all(item["sufficient"] for item in support.values()),
        "method": "minimax_balanced_development",
        "minimum_coverage": minimum_coverage, "margin_coverage": margin_support,
        "margin_scope": "positive_reference_rows",
        "recordings": len(predictions), "score_rows": len(scores),
    }


def baseline_controls(training, evaluation, labels, *, seed=0, target=None,
                      train_nuisance=None, evaluation_nuisance=None, permuted_report=None):
    """Fit simple controls on TRAIN and evaluate on identically labeled held records."""
    vocabulary = _validate_vocabulary(labels)
    training, evaluation = tuple(training), tuple(evaluation)
    _check_observations(training)
    _check_observations(evaluation)
    if target is not None and target not in vocabulary:
        raise ValueError(f"Unknown baseline target {target!r}")
    if not training:
        raise ValueError("Baseline controls require training observations")
    train_truth = np.asarray([np.isin(vocabulary, obs.labels) for obs in training], dtype=bool)
    counts = Counter(obs.provenance_speakers for obs in training)
    weights = np.array([1 / counts[obs.provenance_speakers] for obs in training])
    prevalence = weights @ train_truth / weights.sum()
    rng = np.random.default_rng(seed)
    count = len(evaluation)
    majority = np.zeros(len(vocabulary), dtype=bool)
    majority[np.argmax(prevalence)] = True
    if target is not None:
        majority[vocabulary.index(target)] = prevalence[vocabulary.index(target)] >= 0.5

    def report(scores):
        result = evaluate((Prediction(obs, score) for obs, score in zip(evaluation, scores)),
                          vocabulary, target=target, groups=False)
        return {"status": "evaluated", "per_record": result["per_record"], "target": target}

    if target is None:
        random_class = rng.integers(len(vocabulary), size=count)
        random_scores = (np.arange(len(vocabulary)) == random_class[:, None]).astype(float)
    else:
        random_scores = (rng.random((count, len(vocabulary))) >= 0.5).astype(float)
    output = {
        "majority": report(np.broadcast_to(majority, (count, len(vocabulary)))),
        "random": report(random_scores),
        "constant_positive": report(np.ones((count, len(vocabulary)))),
        "constant_negative": report(np.zeros((count, len(vocabulary)))),
        "constant_by_label": {
            label: report(np.broadcast_to(np.arange(len(vocabulary)) == index, (count, len(vocabulary))))
            for index, label in enumerate(vocabulary)
        },
        "permuted": permuted_report if permuted_report is not None else {"status": "not_run"},
        "seed": seed,
    }
    for name in ("duration", "padding"):
        available = train_nuisance is not None and evaluation_nuisance is not None
        if available:
            try:
                train_values = np.array([train_nuisance[obs.id][name] for obs in training], dtype=np.float64)
                held_values = np.array([evaluation_nuisance[obs.id][name] for obs in evaluation], dtype=np.float64)
            except (KeyError, TypeError, ValueError):
                available = False
            else:
                available = (train_values.shape == (len(training),) and held_values.shape == (count,)
                             and np.isfinite(train_values).all() and np.isfinite(held_values).all())
        if not available:
            output[name] = {"status": "unavailable"}
            continue
        score = np.broadcast_to(prevalence, (count, len(vocabulary))).copy()
        centers = {}
        for index, label in enumerate(vocabulary):
            positive = train_truth[:, index]
            if not positive.any() or positive.all():
                continue
            center_positive = float(np.average(train_values[positive], weights=weights[positive]))
            center_negative = float(np.average(train_values[~positive], weights=weights[~positive]))
            centers[label] = {"positive": center_positive, "negative": center_negative}
            d_pos, d_neg = np.abs(held_values - center_positive), np.abs(held_values - center_negative)
            score[:, index] = np.divide(d_neg, d_pos + d_neg, out=score[:, index], where=d_pos + d_neg > 0)
        output[name] = {**report(score), "training_centers": centers, "method": "nearest_weighted_centroid"}
    return output


@dataclass(frozen=True)
class AcceptanceCriteria:
    min_macro_f1: float = 0.8
    min_recall: float = 0.65
    min_specificity: float = 0.75
    min_exact_match: float = 0.75
    min_record_coverage: float = 0.95
    min_window_coverage: float = 0.9
    min_record_window_coverage: float = 0.9
    min_margin: float = 0.0
    min_speaker_exact_match: float = 0.55
    min_condition_exact_match: float = 0.55
    min_speakers: int = 2
    min_label_support: int = 2
    min_label_speakers: int = 1
    max_train_gap: float = 0.2
    max_complexity: int | None = None
    max_cost: int | None = None
    max_numeric_error: float | None = None
    max_adjusted_p: float | None = 0.05
    require_natural_independent: bool = True
    strict: bool = True
    min_pair_recordings: int = 2
    min_pair_speakers: int = 2
    required_backgrounds: tuple[str, ...] = BACKGROUND_GROUPS
    min_robust_margin: float = 1e-8
    min_window_eligible_fraction: float = 0.8

    def __post_init__(self) -> None:
        signed = {"min_margin"}
        counts = {"min_speakers", "min_label_support", "min_label_speakers", "max_complexity", "max_cost",
                  "min_pair_recordings", "min_pair_speakers"}
        backgrounds = tuple(dict.fromkeys(self.required_backgrounds))
        if set(backgrounds) - set(BACKGROUND_GROUPS):
            raise ValueError("Unknown required background category")
        object.__setattr__(self, "required_backgrounds", backgrounds)
        for field in fields(self):
            value = getattr(self, field.name)
            if value is None or field.name in {"require_natural_independent", "strict", "required_backgrounds"}:
                continue
            if not isinstance(value, (int, float)) or not isfinite(value):
                raise ValueError(f"Invalid acceptance threshold {field.name}")
            if field.name in counts and (value < 0 or int(value) != value):
                raise ValueError(f"{field.name} must be a nonnegative integer")
            if field.name not in counts | signed and (value < 0 or (value > 1 and field.name != "max_numeric_error")):
                raise ValueError(f"Threshold {field.name} lies outside the allowed domain")
        if self.strict and self.min_robust_margin <= 0:
            raise ValueError("Strict assessment requires a positive robust margin")


_STATUSES = {
    "experimental_invariant": "Invariant experimental",
    "promising_candidate": "Candidat promițător",
    "partially_stable": "Relație parțial stabilă",
    "condition_dependent": "Formulă dependentă de condiție",
    "rejected": "Formulă respinsă",
    "independently_validated": "Formulă validată independent",
    "insufficient_evidence": "Dovezi insuficiente",
}


def false_positive_count(report: Mapping[str, Any]) -> int:
    """All false positives of a report: per recording, per (eligible) window and in every directional comparison.

    A false positive is a decision for a class on a recording or window that
    does not contain it (another phoneme, silence, noise or any other
    background). High sensitivity never compensates for it.
    """
    total = 0
    scopes = [report.get("per_record"), report.get("per_eligible_window", report.get("per_window"))]
    for scope in scopes:
        if scope:
            total += sum(int(row.get("false_positive") or 0) for row in scope.get("per_label", {}).values())
    comparisons = list(report.get("pairwise", ()))
    comparisons += [comparison for directions in report.get("background", {}).values()
                    for comparison in directions.values() if isinstance(comparison, Mapping)]
    for comparison in comparisons:
        for level in ("per_record", "per_eligible_window", "per_window"):
            result = comparison.get(level)
            if isinstance(result, Mapping):
                total += int(result.get("false_positive") or 0)
    return total


def _performance_checks(report: Mapping[str, Any], criteria: AcceptanceCriteria) -> dict[str, bool]:
    record = report["per_record"]
    window = report.get("per_eligible_window", report["per_window"]) if criteria.strict else report["per_window"]
    per_label = record["per_label"]

    def at_least(value: float | None, bound: float) -> bool:
        return value is not None and value >= bound

    return {
        "macro_f1": at_least(record["macro_f1"], criteria.min_macro_f1),
        "recall_each_label": all(at_least(row["recall"], criteria.min_recall) for row in per_label.values()),
        "specificity_each_label": all(at_least(row["specificity"], criteria.min_specificity)
                                      for row in per_label.values()),
        "exact_match": at_least(record["exact_match"], criteria.min_exact_match),
        "record_coverage": at_least(record["coverage"], criteria.min_record_coverage),
        "window_coverage": at_least(window["coverage"], criteria.min_window_coverage),
        "record_window_coverage": at_least(report["record_window_coverage"], criteria.min_record_window_coverage),
        "margin": at_least(record["margin"], criteria.min_margin),
        "speaker_stability": at_least(report.get("speaker_stability", {}).get("minimum_exact_match"),
                                     criteria.min_speaker_exact_match),
        "condition_stability": at_least(report.get("condition_stability", {}).get("minimum_exact_match"),
                                        criteria.min_condition_exact_match),
        "speaker_count": report["counts"]["speakers"] >= criteria.min_speakers,
        "label_support": all(row["support"] >= criteria.min_label_support for row in per_label.values()),
        "label_speakers": all(row["support_speakers"] >= criteria.min_label_speakers for row in per_label.values()),
        # Unconditional (strict or not): no accepted formula may produce a false
        # positive, whatever its sensitivity.
        "zero_false_positives": false_positive_count(report) == 0,
    }


def _strict_checks(report, criteria):
    pairwise = [(item["target"], item["rival"], None, item) for item in report.get("pairwise", ())]
    background = [(target, None, kind, directions[kind])
                  for target, directions in report.get("background", {}).items()
                  for kind in criteria.required_backgrounds]
    missing, failures = [], []
    for target, rival, kind, comparison in (*pairwise, *background):
        for level in ("per_record", "per_window"):
            result = comparison.get("per_eligible_window", comparison[level]) if level == "per_window" else comparison[level]
            identity = {"target": target, "rival": rival, "background": kind, "level": level}
            support = result["evidence"] == "evaluated" and all(
                result[polarity]["recordings"] >= criteria.min_pair_recordings
                and result[polarity]["speakers"] >= criteria.min_pair_speakers
                for polarity in ("positive", "negative")
            )
            if not support:
                missing.append({**identity, "positive": result["positive"], "negative": result["negative"]})
                continue
            margin = result["robust_margin"]
            if (result["false_positive"] or result["false_negative"] or result["negative_abstentions"] or
                    margin is None or margin < criteria.min_robust_margin):
                failures.append({**identity, "false_positive": result["false_positive"],
                                 "false_negative": result["false_negative"],
                                 "negative_abstentions": result["negative_abstentions"], "robust_margin": margin})
    expected_pairs = len(report["labels"]) * max(0, len(report.get("comparison_labels", ())) - 1)
    if len(pairwise) < expected_pairs or len(background) < len(report["labels"]) * len(criteria.required_backgrounds):
        missing.append({"reason": "comparison_diagnostics_missing"})
    scopes = (report["per_record"], report.get("per_eligible_window", report["per_window"]))
    full_coverage = (
        all(scope["units"] > 0 and scope["covered"] == scope["units"] for scope in scopes)
        and report["record_window_coverage"] == 1
        and report.get("positive_records_without_covered_window", 0) == 0
    )
    zero_confusions = all(
        counts["false_positive"] == 0 and counts["false_negative"] == 0 and counts["abstained_negative"] == 0
        for scope in scopes for counts in scope["per_label"].values()
    )
    return {
        "strict_evidence": not missing and report["counts"]["speakers"] >= criteria.min_speakers
        and all(row["support"] >= criteria.min_label_support and row["support_speakers"] >= criteria.min_label_speakers
                for row in report["per_record"]["per_label"].values()),
        "strict_full_coverage": full_coverage,
        "strict_eligible_temporal_fraction": report.get("window_eligible_fraction") is not None
        and report["window_eligible_fraction"] >= criteria.min_window_eligible_fraction,
        "strict_zero_confusions": zero_confusions,
        "strict_directional_margins": not missing and not failures,
    }, missing, failures


def _report_overlap(development: Mapping[str, Any], holdout: Mapping[str, Any]) -> dict[str, int] | None:
    if "recordings" not in development or "recordings" not in holdout:
        return None
    development_rows, holdout_rows = development["recordings"], holdout["recordings"]
    overlap = {"recordings": len(development_rows.keys() & holdout_rows.keys())}
    for key in ("speakers", "sources"):
        development_keys = {identity for row in development_rows.values() for identity in row[key]}
        holdout_keys = {identity for row in holdout_rows.values() for identity in row[key]}
        overlap[key] = len(development_keys & holdout_keys)
    return overlap


def _evidence_scope(report, split):
    counts = report["counts"]
    if counts["natural"]:
        return "natural_holdout" if split == "holdout" else "development_validation"
    if counts.get("tts", 0) or counts.get("unknown", 0):
        return f"unverified_or_tts_{split}"
    return "synthetic_holdout" if split == "holdout" else "synthetic_validation_only"


def classify(validation_report: Mapping[str, Any], criteria: AcceptanceCriteria | None = None, *,
             train_macro_f1: float | None = None, constant: bool = False,
             complexity: int | None = None, cost: int | None = None,
             numeric_error: float | None = None, adjusted_p: float | None = None,
             independent_report: Mapping[str, Any] | None = None,
             independent_disjoint: bool = False) -> dict[str, Any]:
    """Apply gates fixed before the independent test. Failure never retunes a formula."""
    criteria = criteria or AcceptanceCriteria()
    checks = _performance_checks(validation_report, criteria)
    missing_directions, failed_directions = [], []
    if criteria.strict:
        strict_checks, missing_directions, failed_directions = _strict_checks(validation_report, criteria)
        checks.update(strict_checks)
    validation_f1 = validation_report["per_record"]["macro_f1"]
    gap = None if train_macro_f1 is None or validation_f1 is None else train_macro_f1 - validation_f1
    checks["nonconstant"] = not constant
    checks["train_gap"] = gap is not None and isfinite(gap) and gap <= criteria.max_train_gap
    for key, measured, bound in (
        ("complexity", complexity, criteria.max_complexity),
        ("cost", cost, criteria.max_cost),
        ("numeric_error", numeric_error, criteria.max_numeric_error),
    ):
        checks[key] = bound is None or (measured is not None and isfinite(measured) and 0 <= measured <= bound)
    statistical = criteria.max_adjusted_p is None or (
        adjusted_p is not None and 0 <= adjusted_p <= criteria.max_adjusted_p
    )
    independent_checks = None
    natural_checks = None
    overlap = None
    independent_missing_directions, independent_failed_directions = [], []
    if independent_report is not None:
        independent_checks = _performance_checks(independent_report, criteria)
        if criteria.strict:
            extra, independent_missing_directions, independent_failed_directions = _strict_checks(
                independent_report, criteria
            )
            independent_checks.update(extra)
        overlap = _report_overlap(validation_report, independent_report)
        independent_checks["verified_disjoint"] = independent_disjoint and (
            overlap is None or not any(overlap.values())
        )
        independent_checks["has_natural_holdout"] = (
            not criteria.require_natural_independent or independent_report["counts"]["natural"] > 0
        )
        if criteria.require_natural_independent and any(
            independent_report["counts"].get(kind, 0) for kind in ("synthetic", "tts", "unknown")
        ):
            natural = independent_report.get("by_origin", {}).get("natural")
            natural_checks = _performance_checks(natural, criteria) if natural is not None else None
            independent_checks["natural_holdout_passes_checks"] = (
                natural_checks is not None and all(natural_checks.values())
            )
            if criteria.strict:
                independent_checks["natural_holdout_zero_confusions"] = natural is not None and all(
                    row["false_positive"] == 0 and row["false_negative"] == 0
                    for row in natural["per_record"]["per_label"].values()
                )
    if constant:
        status = "rejected"
    elif criteria.strict and not checks["strict_evidence"]:
        status = "insufficient_evidence"
    elif all(checks.values()) and statistical:
        status = "experimental_invariant"
        if independent_checks is not None and all(independent_checks.values()):
            status = "independently_validated"
    elif constant or (gap is not None and gap > criteria.max_train_gap) or not checks["record_coverage"]:
        status = "rejected"
    elif checks["macro_f1"] and not checks["condition_stability"]:
        status = "condition_dependent"
    elif checks["macro_f1"] and checks["margin"]:
        status = "promising_candidate"
    elif checks["margin"] and validation_f1 is not None and validation_f1 > 0:
        status = "partially_stable"
    else:
        status = "rejected"
    return {
        "status": status,
        "status_ro": _STATUSES[status],
        "validation_checks": {**checks, "permutation_control": statistical},
        "independent_checks": independent_checks,
        "independent_natural_checks": natural_checks,
        "validation_holdout_overlap": overlap,
        "independent_outcome": (
            "not_run" if independent_checks is None else "passed" if all(independent_checks.values()) else "failed"
        ),
        "evidence_scope": _evidence_scope(independent_report, "holdout")
        if status == "independently_validated" else _evidence_scope(validation_report, "validation"),
        "criteria": asdict(criteria),
        "train_validation_f1_gap": gap,
        "adjusted_p": adjusted_p,
        "strict_candidate": criteria.strict and all(checks.values()),
        "missing_directions": missing_directions,
        "failed_directions": failed_directions,
        "independent_missing_directions": independent_missing_directions,
        "independent_failed_directions": independent_failed_directions,
        "all_validation_checks_pass": all(checks.values()) and statistical,
    }


def leave_one_out(observations: Iterable[Observation],
                  fit_predict: Callable[[tuple[Observation, ...], tuple[Observation, ...]], Iterable[Prediction]],
                  *, group: str, labels: Sequence[str], thresholds: float = 0.5,
                  require_train_classes: bool = True, target: str | None = None,
                  negative_labels: Sequence[str] = ()) -> dict[str, Any]:
    """Refit in every development-only fold using the supplied callback."""
    rows = tuple(observations)
    _check_observations(rows)
    vocabulary = _validate_vocabulary(labels)
    if group == "speaker":
        memberships = [row.provenance_speakers for row in rows]
    elif group == "source":
        memberships = [row.provenance_sources for row in rows]
    else:
        raise ValueError("group must be 'speaker' or 'source'")
    folds = []
    aggregate = []
    all_keys = sorted({key for memberships_row in memberships for key in memberships_row})
    for key in all_keys:
        held = tuple(row for row, keys in zip(rows, memberships) if key in keys)
        held_origins = {origin for row in held for origin in row.origins}
        held_sources = {source for row in held for source in row.provenance_sources}
        held_speakers = {speaker for row in held for speaker in row.provenance_speakers}
        train = tuple(row for row in rows
                      if held_origins.isdisjoint(row.origins)
                      and held_sources.isdisjoint(row.provenance_sources)
                      and (group == "source" or held_speakers.isdisjoint(row.provenance_speakers)))
        fold = {"group": key, "train_records": len(train), "held_records": len(held)}
        if not train:
            folds.append({**fold, "status": "insufficient_training_groups", "metrics": None})
            continue
        if require_train_classes:
            support = Counter(label for row in train for label in row.labels)
            missing_positive = [label for label in vocabulary if not support[label]]
            missing_negative = [label for label in vocabulary if support[label] == len(train)]
            if missing_positive or missing_negative:
                folds.append({
                    **fold, "status": "insufficient_training_class_support", "metrics": None,
                    "missing_positive_labels": missing_positive, "missing_negative_labels": missing_negative,
                })
                continue
        predictions = tuple(fit_predict(train, held))
        if len(predictions) != len(held) or {item.observation for item in predictions} != set(held):
            raise ValueError(f"Fold {key} must return one prediction for every unchanged held observation")
        single_group_ids = {row.id for row, keys in zip(rows, memberships) if keys == (key,)}
        aggregate.extend(pred for pred in predictions if pred.observation.id in single_group_ids)
        folds.append({
            **fold, "status": "evaluated",
            "metrics": evaluate(predictions, vocabulary, thresholds=thresholds, groups=False,
                                target=target, negative_labels=negative_labels)
        })
    evaluated_folds = sum(fold["status"] == "evaluated" for fold in folds)
    return {
        "group": group,
        "folds": folds,
        "group_count": len(all_keys),
        "evaluated_folds": evaluated_folds,
        "independent_folds_possible": evaluated_folds > 0,
        "all_folds_evaluated": bool(folds) and evaluated_folds == len(folds),
        "aggregate": evaluate(aggregate, vocabulary, thresholds=thresholds, target=target,
                              negative_labels=negative_labels) if aggregate else None,
        "multi_group_records_excluded_from_aggregate": sum(len(keys) > 1 for keys in memberships),
    }


def adjust_p_values(p_values: Sequence[float], *, method: str = "holm",
                    hypotheses: int | None = None) -> list[float]:
    """Adjust a fixed family or include unreported hypotheses conservatively."""
    p = np.asarray(p_values, dtype=np.float64)
    if p.ndim != 1 or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("p-values must be finite values in [0, 1]")
    m = len(p) if hypotheses is None else hypotheses
    if not isinstance(m, (int, np.integer)) or m < len(p):
        raise ValueError("hypotheses must cover the entire supplied family")
    if method == "bonferroni":
        return np.minimum(1, m * p).tolist()
    if method != "holm":
        raise ValueError("method must be 'holm' or 'bonferroni'")
    order = np.argsort(p, kind="stable")
    result = np.empty_like(p)
    result[order] = np.minimum(1, np.maximum.accumulate((m - np.arange(len(p))) * p[order]))
    return result.tolist()


def _permutation_blocks(observations: tuple[Observation, ...], unit: str
                        ) -> tuple[dict[str, Observation], list[list[tuple[str, ...]]]]:
    canonical = {obs.id: obs for obs in observations if obs.origins == (obs.id,)}
    for obs in observations:
        if set(obs.origins) - canonical.keys():
            raise ValueError(f"Permutation requires the original observation for {obs.id}")
        expected = set().union(*(set(canonical[origin].labels) for origin in obs.origins))
        if obs.labels and expected != set(obs.labels):
            raise ValueError(f"Origin labels do not account for labels of {obs.id}")
    buckets = defaultdict(list)
    if unit == "source-block":
        sources = defaultdict(list)
        for obs in canonical.values():
            if not obs.labels:
                continue
            if len(obs.provenance_sources) != 1:
                raise ValueError("Source-block permutation requires single-source originals")
            sources[obs.provenance_sources[0]].append(obs.id)
        for _, ids in sorted(sources.items()):
            sequence = tuple(sorted(ids))
            buckets[len(sequence)].append(sequence)
    else:
        for obs in sorted(canonical.values(), key=lambda row: row.id):
            if not obs.labels:
                continue
            if unit == "within-speaker":
                if len(obs.provenance_speakers) != 1:
                    raise ValueError("Within-speaker permutation requires single-speaker originals")
                stratum = obs.provenance_speakers[0]
            elif unit == "within-source":
                if len(obs.provenance_sources) != 1:
                    raise ValueError("Within-source permutation requires single-source originals")
                stratum = obs.provenance_sources[0]
            elif unit == "record":
                stratum = ""
            else:
                raise ValueError("Unknown permutation unit")
            buckets[stratum].append((obs.id,))
    return canonical, list(buckets.values())


def calibrate_permutations(observations: Iterable[Observation],
                           score_callback: Callable[[tuple[Observation, ...]], float | Sequence[float]],
                           *, permutations: int = 999, seed: int = 0,
                           hypotheses: int | None = None, observed: float | Sequence[float] | None = None,
                           unit: str = "within-speaker", correction: str = "bonferroni") -> dict[str, Any]:
    """One-sided permutation control for predeclared or fully replayed score functions.

    Within-speaker exchangeability is the default. Origin-linked augmentations retain
    the assigned labels of their originals, and mixtures inherit their label union.
    """
    if not isinstance(permutations, int) or permutations < 1:
        raise ValueError("permutations must be a positive integer")
    rows = tuple(observations)
    _check_observations(rows)
    if not rows:
        raise ValueError("Permutation calibration requires observations")
    aliases = {"speaker": "within-speaker", "source": "source-block"}
    unit = aliases.get(unit, unit)
    canonical, strata = _permutation_blocks(rows, unit)
    original_labels = {key: tuple(sorted(item.labels)) for key, item in canonical.items()}
    profiles = {
        block: tuple(original_labels[key] for key in block) for stratum in strata for block in stratum
    }
    movable = sum(len({profiles[block] for block in stratum}) > 1 for stratum in strata)
    rng = np.random.default_rng(seed)

    def statistic(value: float | Sequence[float]) -> np.ndarray:
        result = np.atleast_1d(np.asarray(value, dtype=np.float64))
        if result.ndim != 1 or not len(result) or not np.isfinite(result).all():
            raise ValueError("Permutation statistic must be a finite scalar or vector")
        return result

    reference = statistic(score_callback(rows) if observed is None else observed)
    family = len(reference) if hypotheses is None else hypotheses
    if not isinstance(family, (int, np.integer)) or family < len(reference):
        raise ValueError("hypotheses must be an integer covering the whole tested family")
    if correction == "max-statistic" and family != len(reference):
        raise ValueError("Max-statistic correction requires scoring all hypotheses on every permutation")
    if correction not in {"holm", "bonferroni", "max-statistic"}:
        raise ValueError("Unknown permutation correction")
    if not movable:
        return {
            "status": "no_exchangeable_label_variation", "unit": unit, "seed": seed,
            "permutations": 0, "observed": reference.tolist(), "p_values": None,
            "adjusted_p_values": None, "adjusted_p": None, "hypotheses": int(family),
            "correction": correction, "movable_strata": 0,
        }
    exceedances = np.zeros(len(reference), dtype=np.int64)
    max_exceedances = np.zeros(len(reference), dtype=np.int64)
    changed = 0
    for _ in range(permutations):
        mapping = dict(original_labels)
        for stratum in strata:
            for block, index in zip(stratum, rng.permutation(len(stratum))):
                mapping.update(zip(block, profiles[stratum[index]]))
        changed += mapping != original_labels
        permuted = tuple(replace(obs, labels=tuple(sorted(set().union(
            *(set(mapping[origin]) for origin in obs.origins)
        )))) if obs.labels else obs for obs in rows)
        values = statistic(score_callback(permuted))
        if values.shape != reference.shape:
            raise ValueError("Permutation statistics must have consistent shape")
        exceedances += values >= reference
        if correction == "max-statistic":
            max_exceedances += values.max() >= reference
    p_values = (exceedances + 1) / (permutations + 1)
    if correction == "max-statistic":
        corrected = ((max_exceedances + 1) / (permutations + 1)).tolist()
    else:
        corrected = adjust_p_values(p_values, method=correction, hypotheses=family)
    return {
        "status": "evaluated", "unit": unit, "seed": seed, "permutations": permutations,
        "permutations_changing_labels": changed, "observed": reference.tolist(),
        "null_exceedances": exceedances.tolist(), "p_values": p_values.tolist(), "adjusted_p_values": corrected,
        "adjusted_p": corrected[0] if len(corrected) == 1 else None, "hypotheses": int(family),
        "correction": correction, "movable_strata": int(movable),
        "minimum_attainable_raw_p": 1 / (permutations + 1),
    }


def decision_diagnostics(predictions: Iterable[Prediction], labels: Sequence[str]) -> dict:
    """Separate representation, calibration and abstention effects of a decision rule (diagnostic only).

    * ``argmax``: the class with the highest score is chosen for every
      single-label recording (and eligible window) of a known class, without
      thresholds or abstention. It measures how much class information the
      scores carry; it is NEVER used for acceptance, which keeps the strict
      thresholded rule with UNKNOWN and AMBIGUOUS.
    * ``statuses``: fractions of recordings and windows that the strict rule
      recognizes, leaves UNKNOWN (no class above its threshold) or AMBIGUOUS
      (several classes or a margin below ``min_margin``).
    * ``scores``: per class, quantiles of the score on recordings of that class
      and on recordings of other classes, and the top-1/top-2 gap. Scores are
      independent one-vs-rest probabilities: they are not normalized across
      classes, so with K classes their sum is not 1 and a common threshold
      behaves differently for 7 or 40 classes.
    """
    labels = list(labels)
    index = {label: position for position, label in enumerate(labels)}
    records, windows = [], []
    status_records = {"recognized": 0, "unknown": 0, "ambiguous": 0, "total": 0}
    status_windows = {"recognized": 0, "unknown": 0, "ambiguous": 0, "total": 0}
    positive = {label: [] for label in labels}
    negative = {label: [] for label in labels}
    gaps = []
    for item in predictions:
        known = [label for label in item.observation.labels if label in index]
        scores = np.asarray(item.scores, dtype=float)
        if scores.ndim == 1 and np.isfinite(scores).all():
            status_records["total"] += 1
            if item.abstained:
                status_records["ambiguous"] += 1
            elif item.unknown:
                status_records["unknown"] += 1
            else:
                status_records["recognized"] += 1
            for label, value in zip(labels, scores):
                (positive if label in known else negative)[label].append(float(value))
            if len(scores) > 1:
                ordered = np.sort(scores)
                gaps.append(float(ordered[-1] - ordered[-2]))
            if len(known) == 1:
                records.append((index[known[0]], int(np.argmax(scores))))
        window_scores = item.window_scores
        if window_scores is None:
            continue
        window_scores = np.asarray(window_scores, dtype=float)
        eligible = np.ones(len(window_scores), dtype=bool) if item.window_eligible is None else np.asarray(item.window_eligible)
        finite = eligible & np.isfinite(window_scores).all(axis=1) if window_scores.ndim == 2 else eligible
        count = int(finite.sum())
        if not count:
            continue
        status_windows["total"] += count
        abstained = np.zeros(len(finite), dtype=bool) if item.window_abstained is None else np.asarray(item.window_abstained)
        unknown = np.zeros(len(finite), dtype=bool) if item.window_unknown is None else np.asarray(item.window_unknown)
        status_windows["ambiguous"] += int((abstained & finite).sum())
        status_windows["unknown"] += int((unknown & finite & ~abstained).sum())
        status_windows["recognized"] += int((finite & ~abstained & ~unknown).sum())
        if len(known) == 1:
            chosen = np.argmax(window_scores[finite], axis=1)
            windows.extend((index[known[0]], int(value)) for value in chosen)

    def argmax(pairs):
        if not pairs:
            return {"units": 0, "accuracy": None, "macro_recall": None}
        truth = np.asarray([pair[0] for pair in pairs])
        chosen = np.asarray([pair[1] for pair in pairs])
        recalls = [float((chosen[truth == label] == label).mean()) for label in np.unique(truth)]
        return {"units": int(len(pairs)), "accuracy": float((truth == chosen).mean()),
                "macro_recall": float(np.mean(recalls)), "classes_present": int(len(recalls))}

    def rates(counts):
        total = counts["total"]
        return {**counts, **{f"{key}_rate": (counts[key] / total if total else None)
                             for key in ("recognized", "unknown", "ambiguous")}}

    def quantiles(values):
        if not values:
            return None
        array = np.asarray(values)
        return {"count": int(len(array)), "mean": float(array.mean()),
                **{f"q{int(q * 100)}": float(np.quantile(array, q)) for q in (0.1, 0.5, 0.9)}}

    chance = 1.0 / len(labels) if labels else None
    return {"diagnostic_only": True, "used_for_acceptance": False, "classes": len(labels), "chance_accuracy": chance,
            "argmax_per_record": argmax(records), "argmax_per_window": argmax(windows),
            "statuses_per_record": rates(status_records), "statuses_per_window": rates(status_windows),
            "score_normalization": "independent_one_vs_rest_sigmoids_not_normalized_across_classes",
            "top1_top2_gap": quantiles(gaps),
            "scores_per_class": {label: {"own_class": quantiles(positive[label]),
                                         "other_classes": quantiles(negative[label])} for label in labels}}
