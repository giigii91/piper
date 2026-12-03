from dataclasses import replace

import json

import numpy as np
import pytest

from phonolab.validation import (
    AcceptanceCriteria,
    Observation,
    Prediction,
    adjust_p_values,
    baseline_controls,
    calibrate_decision,
    calibrate_permutations,
    classify,
    evaluate,
    evaluate_target,
    leave_one_out,
)


LABELS = ("a", "ă")


def _row(record, speaker, labels, score, *, source=None, condition="normal",
         windows=1, synthetic=False, **provenance):
    observation = Observation(record, speaker, source or record, condition, labels, synthetic, **provenance)
    window_scores = np.repeat(np.array(score)[None, :], windows, axis=0)
    return Prediction(observation, score, window_scores)


def test_balances_speakers_recordings_and_windows():
    rows = [
        _row("1", "s1", ("a",), (0.1, 0.9), windows=400),
        _row("2", "s1", ("ă",), (0.1, 0.9)),
        _row("3", "s2", ("a",), (0.9, 0.1)),
    ]
    report = evaluate(rows, LABELS)
    assert report["per_window"]["exact_match"] == pytest.approx(0.75)
    assert report["per_record"]["exact_match"] == pytest.approx(0.75)
    assert report["per_window"]["per_label"]["a"]["recall"] == pytest.approx(2 / 3)
    assert report["per_window"]["per_label"]["a"]["false_negative"] == 400
    assert report["speaker_stability"]["minimum_exact_match"] == pytest.approx(0.5)
    assert report["recordings"]["1"]["windows"] == 400
    assert json.dumps(report, allow_nan=False)


def test_multilabel_silence_abstention_and_synthetic_separation():
    mixed = _row("mix", "s1", LABELS, (0.8, 0.7), synthetic=True, speakers=("s1", "s2"))
    silence = _row("silence", "s2", (), (0.0, 0.1), synthetic=True, condition="silence")
    abstention = Prediction(Observation("absent", "s3", "other", "", ("a",)), None)
    report = evaluate([mixed, silence, abstention], LABELS, thresholds={"a": 0.3, "ă": 0.6})
    assert report["per_record"]["exact_match"] == pytest.approx(2 / 3)
    assert report["per_record"]["coverage"] == pytest.approx(2 / 3)
    assert report["record_window_coverage"] == pytest.approx(2 / 3)
    assert report["per_window"]["coverage"] == 1
    assert report["per_record"]["per_label"]["a"]["support_with_prediction"] == 1
    assert report["by_origin"]["synthetic"]["per_record"]["exact_match"] == 1
    assert report["by_origin"]["natural"]["per_record"]["coverage"] == 0
    assert report["counts"]["multi_speaker"] == 1


def test_explicit_decisions_and_input_errors():
    row = _row("1", "s1", ("a",), (0.45, 0.3))
    explicit = Prediction(row.observation, row.scores, row.window_scores, [True, False])
    assert evaluate([explicit], LABELS)["per_record"]["exact_match"] == 1
    assert evaluate([row], LABELS)["per_record"]["exact_match"] == 0
    with pytest.raises(ValueError, match="Observation ids"):
        evaluate([row, explicit], LABELS)
    with pytest.raises(ValueError, match="boolean"):
        evaluate([Prediction(row.observation, row.scores, decision=[1, 0])], LABELS)
    with pytest.raises(ValueError, match="Unknown reference"):
        evaluate([row], ["z"])


def test_acceptance_needs_nonconstant_model_and_independent_natural_evidence():
    criteria = AcceptanceCriteria(strict=False)
    natural = [
        _row("1", "s1", ("a",), (0.9, 0.1)), _row("2", "s1", ("ă",), (0.1, 0.9)),
        _row("3", "s2", ("a",), (0.9, 0.1)), _row("4", "s2", ("ă",), (0.1, 0.9)),
    ]
    synthetic = [
        _row("5", "q1", ("a",), (0.9, 0.1), synthetic=True),
        _row("6", "q1", ("ă",), (0.1, 0.9), synthetic=True),
        _row("7", "q2", ("a",), (0.9, 0.1), synthetic=True),
        _row("8", "q2", ("ă",), (0.1, 0.9), synthetic=True),
    ]
    validation = evaluate(natural, LABELS)
    synthetic_only = evaluate(synthetic, LABELS)
    natural_test = [
        _row("9", "t1", ("a",), (0.9, 0.1)), _row("10", "t1", ("ă",), (0.1, 0.9)),
        _row("11", "t2", ("a",), (0.9, 0.1)), _row("12", "t2", ("ă",), (0.1, 0.9)),
    ]
    mixed = evaluate(natural_test + synthetic, LABELS)
    assert classify(validation, criteria, train_macro_f1=1)["status"] == "promising_candidate"
    assert classify(validation, criteria, train_macro_f1=1, constant=True, adjusted_p=0.01)["status"] == "rejected"
    result = classify(validation, criteria, train_macro_f1=1, adjusted_p=0.01,
                      independent_report=synthetic_only, independent_disjoint=True)
    assert result["status"] == "experimental_invariant"
    assert result["independent_checks"]["has_natural_holdout"] is False
    assert result["independent_outcome"] == "failed"
    assert classify(validation, criteria, train_macro_f1=1, adjusted_p=0.01,
                    independent_report=mixed)["status"] == "experimental_invariant"
    overlap = classify(validation, criteria, train_macro_f1=1, adjusted_p=0.01,
                       independent_report=validation, independent_disjoint=True)
    assert overlap["independent_checks"]["verified_disjoint"] is False
    assert classify(validation, criteria, train_macro_f1=1, adjusted_p=0.01,
                    independent_report=mixed, independent_disjoint=True)["status"] == "independently_validated"


def test_acceptance_detects_train_validation_gap_and_numeric_failure():
    data = [_row("1", "s1", ("a",), (0.9, 0.1)), _row("2", "s2", ("ă",), (0.8, 0.2))]
    result = classify(evaluate(data, LABELS), AcceptanceCriteria(strict=False), train_macro_f1=1)
    assert result["validation_checks"]["train_gap"] is False
    assert result["status"] == "rejected"
    result = classify(evaluate(data, LABELS), AcceptanceCriteria(max_numeric_error=1e-6),
                      train_macro_f1=0.3, numeric_error=1e-3)
    assert result["validation_checks"]["numeric_error"] is False


def test_leave_one_out_protects_every_source_of_a_mixture():
    rows = [
        _row("a", "s1", ("a",), (0.9, 0.1), source="x"),
        _row("b", "s2", ("ă",), (0.1, 0.9), source="y"),
        _row("c", "s3", ("a",), (0.9, 0.1), source="z"),
        _row("d", "s3", ("ă",), (0.1, 0.9), source="z"),
        _row("mix", "s1", LABELS, (0.9, 0.9), synthetic=True, source="x",
             speakers=("s1", "s2"), sources=("x", "y"), origin_ids=("a", "b")),
    ]
    row_by_id = {row.observation.id: row for row in rows}

    def fit(train, held):
        test_sources = set.union(*(set(row.provenance_sources) for row in held))
        assert test_sources
        assert all(not set(row.provenance_sources) & test_sources for row in train)
        return [row_by_id[row.id] for row in held]

    result = leave_one_out([row.observation for row in rows], fit, group="source", labels=LABELS)
    assert result["group_count"] == 3
    assert result["independent_folds_possible"]
    assert result["multi_group_records_excluded_from_aggregate"] == 1
    assert result["aggregate"]["counts"]["recordings"] == 4
    assert [fold["held_records"] for fold in result["folds"]] == [2, 2, 2]


def test_permutations_reproducible_preserve_origin_linkage_and_correct_family():
    observations = (
        Observation("a", "s1", "x", "n", ("a",)),
        Observation("b", "s1", "x", "n", ("ă",)),
        Observation("a+", "s1", "x", "gain", ("a",), True, origin="a"),
        Observation("mix", "s1", "x", "mix", LABELS, True, origin_ids=("a", "b")),
    )

    def score(rows):
        assert rows[2].labels == rows[0].labels
        assert set(rows[3].labels) == set(rows[0].labels) | set(rows[1].labels)
        return float(rows[0].labels == ("a",))

    result = calibrate_permutations(observations, score, permutations=16, seed=7, hypotheses=2)
    assert result == calibrate_permutations(observations, score, permutations=16, seed=7, hypotheses=2)
    assert 0 < result["permutations_changing_labels"] < 16
    assert result["p_values"] == [(result["null_exceedances"][0] + 1) / 17]
    assert result["adjusted_p"] == pytest.approx(min(1, 2 * result["p_values"][0]))
    assert adjust_p_values([0.03, 0.01, 0.02]) == pytest.approx([0.04, 0.03, 0.04])
    with pytest.raises(ValueError, match="requires scoring all"):
        calibrate_permutations(observations, score, permutations=16, hypotheses=2, correction="max-statistic")


def test_reports_impossible_independent_split_and_nonexchangeable_labels():
    observations = [Observation("same-a", "one", "source", "", ("a",))]
    result = leave_one_out(observations, None, group="speaker", labels=LABELS)
    assert result["independent_folds_possible"] is False
    assert result["folds"][0]["status"] == "insufficient_training_groups"
    null = calibrate_permutations(observations, lambda rows: 1.0, permutations=16)
    assert null["status"] == "no_exchangeable_label_variation"
    assert null["adjusted_p"] is None


def test_reports_folds_missing_positive_and_negative_controls():
    rows = [Observation("one", "s1", "x", "", ("a",)), Observation("two", "s2", "y", "", ("ă",))]
    result = leave_one_out(rows, None, group="speaker", labels=LABELS)
    assert not result["all_folds_evaluated"]
    assert result["folds"][0]["status"] == "insufficient_training_class_support"
    assert result["folds"][0]["missing_positive_labels"] == ["a"]
    assert result["folds"][0]["missing_negative_labels"] == ["ă"]


THREE = ("a", "ă", "t͡ʃ")


def _strict_rows(prefix):
    rows = []
    for speaker_number in range(2):
        speaker = f"{prefix}{speaker_number}"
        for index, label in enumerate(THREE):
            scores = np.full(len(THREE), 0.1)
            scores[index] = 0.9
            rows.append(_row(f"{speaker}-{index}", speaker, (label,), scores, windows=2))
        for condition in ("silence", "noise", "tone", "no_voice"):
            rows.append(_row(f"{speaker}-{condition}", speaker, (), (0.1, 0.1, 0.1), condition=condition,
                             windows=2, synthetic=True))
    return rows


def test_strict_all_ordered_unicode_pairs_and_backgrounds():
    rows = _strict_rows("development")
    report = evaluate(rows, THREE)
    assert {(item["target"], item["rival"]) for item in report["pairwise"]} == {
        (a, b) for a in THREE for b in THREE if a != b
    }
    assert report["background"]["t͡ʃ"]["noise"]["per_record"]["negative"]["support"] == 2
    assert report["background"]["a"]["silence"]["per_window"]["specificity"] == 1
    assert report["pairwise"][0]["per_window"]["robust_margin"] == pytest.approx(0.4)
    assert report["within_class_stability"]["speaker"]["t͡ʃ"]["sensitivity"]["worst_value"] == 1
    result = classify(report, train_macro_f1=1, adjusted_p=0.01)
    assert result["strict_candidate"]
    assert result["status"] == "experimental_invariant"
    incomplete = evaluate([item for item in rows if item.observation.condition != "tone"], THREE)
    result = classify(incomplete, train_macro_f1=1, adjusted_p=0.01)
    assert result["status"] == "insufficient_evidence"
    assert any(item["background"] == "artificial" for item in result["missing_directions"])


def test_warmup_and_ambiguity_have_distinct_coverage_and_fn():
    rows = [replace(item, window_eligible=np.array([False, True])) for item in _strict_rows("warm")]
    report = evaluate(rows, THREE)
    assert report["window_eligible_fraction"] == 0.5
    assert report["per_window"]["per_label"]["a"]["false_negative"] == 2
    assert report["per_eligible_window"]["per_label"]["a"]["false_negative"] == 0
    assert report["per_eligible_window"]["coverage"] == 1
    assert report["per_window"]["covered_exact_match"] == 1
    criteria = AcceptanceCriteria(min_window_eligible_fraction=0.5)
    assert classify(report, criteria, train_macro_f1=1)["strict_candidate"]
    assert not classify(report, train_macro_f1=1)["strict_candidate"]
    rows[0] = replace(rows[0], window_abstained=np.array([False, True]), abstained=True)
    report = evaluate(rows, THREE)
    assert report["per_record"]["per_label"]["a"]["false_negative"] == 1
    assert report["per_eligible_window"]["per_label"]["a"]["false_negative"] == 1
    assert report["positive_records_without_covered_window"] == 1
    assert not classify(report, criteria, train_macro_f1=1)["strict_candidate"]


def test_target_scope_still_tests_every_other_phoneme_and_background():
    rows = _strict_rows("target")
    sliced = [replace(row, scores=np.asarray(row.scores)[[1]],
                      window_scores=row.window_scores[:, [1]]) for row in rows]
    target = evaluate_target(sliced, ("ă",), "ă", negative_labels=("a", "t͡ʃ"))
    assert target["labels"] == ["ă"]
    assert {(item["target"], item["rival"]) for item in target["pairwise"]} == {
        ("ă", "a"), ("ă", "t͡ʃ")
    }
    assert target["per_record"]["per_label"]["ă"]["specificity"] == 1
    assert classify(target, train_macro_f1=1)["strict_candidate"]


def test_background_false_positives_and_tts_provenance():
    rows = _strict_rows("background")
    silence = rows[3]
    rows[3] = replace(silence, scores=(0.9, 0.1, 0.1), window_scores=np.array([[0.9, 0.1, 0.1]]))
    report = evaluate(rows, THREE)
    assert report["background"]["a"]["silence"]["per_record"]["false_positive"] == 1
    result = classify(report, train_macro_f1=1, adjusted_p=0.01)
    assert not result["strict_candidate"]
    assert any(item["background"] == "silence" for item in result["failed_directions"])
    tts = [replace(row, observation=replace(row.observation, origin_kind="tts"))
           for row in _strict_rows("tts")]
    holdout = evaluate(tts, THREE)
    assert holdout["counts"]["natural"] == 0
    assert holdout["counts"]["tts"] == len(tts)
    assert not classify(evaluate(_strict_rows("val"), THREE), train_macro_f1=1, adjusted_p=0.01,
                        independent_report=holdout, independent_disjoint=True)["independent_checks"]["has_natural_holdout"]


def test_threshold_and_margin_fit_have_support_and_baselines_fit_only_train():
    predictions = _strict_rows("cal")
    calibration = calibrate_decision(predictions, THREE)
    assert json.dumps(calibration, allow_nan=False)
    assert calibration["thresholds"] == pytest.approx((0.5, 0.5, 0.5))
    assert calibration["sufficient"]
    # Background samples calibrate the per-class thresholds. Their tied low
    # scores must not constrain the ambiguity margin for voiced positives.
    assert calibration["min_margin"] == pytest.approx(0.4)
    assert calibrate_decision(predictions[:3], THREE)["sufficient"] is False
    assert calibrate_decision([item for item in predictions if item.observation.labels],
                              THREE)["min_margin"] == pytest.approx(0.4)
    training = [item.observation for item in predictions]
    evaluated = [item.observation for item in _strict_rows("baseline")]
    nuisance = {item.id: {"duration": 3.0 if "ă" in item.labels else 1.0, "padding": 0.0}
                for item in (*training, *evaluated)}
    baselines = baseline_controls(training, evaluated, THREE, target="ă",
                                  train_nuisance=nuisance, evaluation_nuisance=nuisance)
    assert baselines["duration"]["per_record"]["macro_f1"] == 1
    assert baselines["majority"]["per_record"]["per_label"]["ă"]["recall"] == 0
    assert baselines["permuted"]["status"] == "not_run"


def test_abstention_negative_is_not_a_false_alarm_or_correct_rejection():
    absent = _row("background", "s1", (), (0.1, 0.1))
    positive = _row("a", "s1", ("a",), (0.9, 0.1))
    report = evaluate([replace(absent, abstained=True), positive], LABELS)
    diagnostic = report["per_record"]["per_label"]["a"]
    assert diagnostic["specificity"] == 0
    assert diagnostic["false_positive"] == 0
    assert diagnostic["abstained_negative"] == 1
    assert diagnostic["covered_accuracy"] == 1


def test_unknown_is_scored_against_permuted_reference_without_leaking_original_label():
    known = _row("a", "s1", ("a",), (0.1, 0.1))
    withheld = replace(known, unknown=True, window_unknown=np.array([True]))
    positive = evaluate([withheld], LABELS)
    assert positive["per_record"]["per_label"]["a"]["false_negative"] == 1
    assert positive["per_record"]["coverage"] == 0
    replaced_reference = replace(withheld, observation=replace(known.observation, labels=()))
    negative = evaluate([replaced_reference], LABELS)
    assert negative["per_record"]["coverage"] == 1
    assert negative["per_record"]["per_label"]["a"]["specificity"] == 1


def test_permutations_keep_negative_augmentations_unlabeled():
    rows = (
        Observation("a", "s1", "x", "normal", ("a",)),
        Observation("b", "s1", "x", "normal", ("ă",)),
        Observation("silence", "s1", "x", "aug:silence", (), synthetic=True, origin="a"),
    )

    def metric(references):
        assert references[2].labels == ()
        return float(references[0].labels == ("a",))

    result = calibrate_permutations(rows, metric, permutations=20, seed=3)
    assert result["status"] == "evaluated"
    assert result["permutations_changing_labels"] > 0
