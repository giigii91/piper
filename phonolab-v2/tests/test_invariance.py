import numpy as np

from phonolab.invariance import invariance_report


def _corpus(rng, class_shift, speaker_shift, speakers=8, classes=3, rows=6):
    values, labels, groups, records, conditions = [], [], [], [], []
    for speaker in range(speakers):
        offset = rng.normal(0, speaker_shift, 4)
        for label in range(classes):
            for take, condition in enumerate(("clean", "noisy")):
                center = np.zeros(4)
                center[label] = class_shift
                values.append(center + offset + rng.normal(0, 1.0 + take * 0.2, (rows, 4)))
                labels.extend([f"c{label}"] * rows)
                groups.extend([f"s{speaker}"] * rows)
                records.extend([f"s{speaker}-c{label}-{take}"] * rows)
                conditions.extend([condition] * rows)
    return np.concatenate(values), labels, groups, records, conditions


def test_an_invariant_relation_is_verified_without_a_classifier():
    values, labels, speakers, records, conditions = _corpus(np.random.default_rng(0), 4.0, 0.3)
    report = invariance_report(values, labels, speakers, conditions=conditions, records=records)
    assert report["verified"] and report["permutation_p_value"] == 0.05
    assert report["leave_one_speaker_out_accuracy"] > 0.9 > report["chance"]
    # Finite cells (12 rows per speaker and class) bias the fraction up by about 1/12.
    assert report["speaker_fraction_of_within_variance"] < 0.2
    assert "condition_fraction_of_within_variance" in report


def test_speaker_identity_is_not_mistaken_for_a_phonetic_invariant():
    # Classes barely differ; speakers dominate the outputs.
    values, labels, speakers, records, conditions = _corpus(np.random.default_rng(1), 0.05, 6.0)
    report = invariance_report(values, labels, speakers, conditions=conditions, records=records)
    assert not report["verified"]
    assert report["speaker_fraction_of_within_variance"] > 0.8


def test_labels_unrelated_to_the_outputs_fail_the_recording_permutation_test():
    rng = np.random.default_rng(2)
    values, labels, speakers, records, conditions = _corpus(rng, 0.0, 0.3)
    report = invariance_report(values, labels, speakers, conditions=conditions, records=records)
    assert not report["verified"]
    assert report["permutation_p_value"] > 0.05 or report["leave_one_speaker_out_accuracy"] <= report["chance"]


def test_multi_label_and_nonfinite_rows_are_excluded_and_complex_outputs_are_split():
    values, labels, speakers, records, conditions = _corpus(np.random.default_rng(3), 4.0, 0.3)
    complex_values = values[:, :2] + 1j * values[:, 2:]
    labels = list(labels)
    labels[0] = None
    complex_values[1] = np.nan
    report = invariance_report(complex_values, labels, speakers, conditions=conditions, records=records)
    assert report["rows"] == len(values) - 2 and report["coordinates"] == 4 and report["verified"]


def test_constant_outputs_and_a_single_speaker_are_reported_not_verified():
    values, labels, speakers, records, _ = _corpus(np.random.default_rng(4), 4.0, 0.3)
    assert invariance_report(np.ones_like(values), labels, speakers, records=records)["status"] == "constant"
    assert invariance_report(values, labels, ["one"] * len(values))["status"] == "insufficient"
