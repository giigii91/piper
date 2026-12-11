"""L11 (EN-05, INT-03): partitions of the synthetic benchmark corpus and provenance of the weakest-pair defaults.

* EN-05: with three non-empty partitions requested and exactly three independent speakers, the generated corpus gives
  one speaker to each of TRAIN, VAL and TEST and no speaker to two partitions (checked on the generated rows and after
  writing and loading the dataset). Too few speakers or invalid fractions are refused before anything is generated.
  Larger corpora whose historical split was already valid keep it exactly; changing the partition never changes the
  PCM or the labels. The corpora of ``test_integrity`` (3 speakers) now get a TEST speaker and keep their checks.
* INT-03: the provenance of ``WORST_PAIR_DEFAULT`` / ``WORST_PAIR_WEIGHT`` matches the constants and the archived
  historical runs. On an artificial corpus the weight selection finishes when the final split is inaccessible, and
  replacing only the final split does not change the chosen weight or any development score.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pytest

from phonolab import benchcorpus, end_to_end, jointbench, optimize, selection
from phonolab.benchcorpus import CorpusSpec, generate, split_counts, write_dataset
from phonolab.dataset import load_dataset

ROOT = Path(__file__).resolve().parents[1]
INTEGRITY_SPECS = {
    "overlap": dict(classes=3, speakers=3, takes=1, conditions=("clean", "overlap"), overlap_pairs=2,
                    labels=("ɑ", "ʃ", "ŋ"), duration=0.05),
    "xy": dict(classes=2, speakers=3, takes=1, duration=0.05, conditions=("clean",), labels=("x", "y")),
    "xyz": dict(classes=3, speakers=3, takes=1, duration=0.05, conditions=("clean",), labels=("x", "y", "日")),
}


def _speakers_by_split(rows):
    by = defaultdict(set)
    for row in rows:
        by[row.split].add(row.speaker)
    return by


def _historical_counts(speakers, fractions):
    """The rule before L11, verbatim: TRAIN and VAL rounded, TEST the rest (possibly empty)."""
    train = max(1, round(speakers * fractions[0]))
    val = max(1, round(speakers * fractions[1]))
    return train, val, speakers - train - val


# ----------------------------------------------------------------------------------------------------- EN-05


@pytest.mark.parametrize("fractions", [(0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (1.0, 1.0, 1.0)])
def test_three_speakers_give_one_speaker_per_partition(fractions, tmp_path):
    spec = CorpusSpec(classes=2, speakers=3, takes=1, duration=0.03, conditions=("clean",), split_fractions=fractions)
    rows = generate(spec)
    by = _speakers_by_split(rows)
    assert {split: len(by[split]) for split in benchcorpus.SPLITS} == {"train": 1, "val": 1, "test": 1}
    assert by["train"].isdisjoint(by["val"]) and by["train"].isdisjoint(by["test"]) and by["val"].isdisjoint(by["test"])
    assert set().union(*by.values()) == {row.speaker for row in rows}
    # The same holds in the written corpus, as the loader reads it.
    dataset = load_dataset(write_dataset(tmp_path / "corpus", spec))
    loaded = defaultdict(set)
    for record in dataset.records:
        loaded[record.split].add(record.speaker)
    assert {split: len(loaded[split]) for split in benchcorpus.SPLITS} == {"train": 1, "val": 1, "test": 1}
    assert sum(len(speakers) for speakers in loaded.values()) == 3
    assert "insufficient_independent_groups" not in {issue.code for issue in dataset.issues}


@pytest.mark.parametrize("options, message", [
    (dict(speakers=2), "three speakers"),
    (dict(speakers=0), "three speakers"),
    (dict(speakers=6, split_fractions=(0.5, 0.5, 0.0)), "three finite positive"),
    (dict(speakers=6, split_fractions=(0.7, 0.4, -0.1)), "three finite positive"),
    (dict(speakers=6, split_fractions=(0.6, 0.2)), "three finite positive"),
    (dict(speakers=6, split_fractions=(0.6, 0.2, 0.1, 0.1)), "three finite positive"),
    (dict(speakers=6, split_fractions=(0.6, float("nan"), 0.2)), "three finite positive"),
    (dict(speakers=6, split_fractions=(0.6, float("inf"), 0.2)), "three finite positive"),
])
def test_impossible_partitions_are_refused_before_generation(options, message, tmp_path):
    with pytest.raises(ValueError, match=message):
        CorpusSpec(classes=2, takes=1, duration=0.03, conditions=("clean",), **options)
    with pytest.raises(ValueError, match="at least 3 speakers"):
        split_counts(2, (0.6, 0.2, 0.2))
    assert not (tmp_path / "corpus").exists()


def test_valid_historical_splits_are_kept_exactly():
    fractions_cases = [(0.6, 0.2, 0.2), (0.5, 0.25, 0.25), (0.7, 0.15, 0.15), (0.34, 0.33, 0.33), (0.8, 0.1, 0.1)]
    kept = changed = 0
    for fractions in fractions_cases:
        for speakers in range(3, 61):
            old = _historical_counts(speakers, fractions)
            new = split_counts(speakers, fractions)
            assert sum(new) == speakers and min(new) >= 1
            if old[2] >= 1:
                assert new == old
                kept += 1
            else:
                changed += 1
    assert kept > changed > 0
    # The benchmark corpus (18 speakers) keeps 11/4/3, and 4 or 5 speakers keep their historical split.
    for speakers, expected in ((18, (11, 4, 3)), (4, (2, 1, 1)), (5, (3, 1, 1))):
        rows = generate(CorpusSpec(speakers=speakers, takes=1, duration=0.03, conditions=("clean",)))
        by = _speakers_by_split(rows)
        assert tuple(len(by[split]) for split in benchcorpus.SPLITS) == expected
        assert sum(len(v) for v in by.values()) == speakers


def test_largest_remainder_fallback_is_exact_and_ordered():
    assert split_counts(3, (0.6, 0.2, 0.2)) == (1, 1, 1)
    assert split_counts(10, (0.9, 0.05, 0.05)) == (7, 2, 1)  # remainders 0.3/0.35/0.35: tie broken by order
    # Historical rule gives TRAIN 10 of 5 speakers; fallback: quotas 1, 0.5, 0.5 for the 2 left, tie -> VAL.
    assert split_counts(5, (2.0, 1.0, 1.0)) == (2, 2, 1)
    assert split_counts(6, (1.0, 1.0, 1.0)) == (2, 2, 2)


def test_partition_change_never_changes_pcm_or_labels():
    def rows_of(fractions):
        return generate(CorpusSpec(speakers=18, takes=1, duration=0.03, conditions=("clean", "overlap"),
                                   split_fractions=fractions))
    first, second = rows_of((0.6, 0.2, 0.2)), rows_of((0.2, 0.2, 0.6))
    assert len(first) == len(second)
    assert any(a.split != b.split for a, b in zip(first, second))
    for a, b in zip(first, second):
        assert np.array_equal(a.pcm, b.pcm)
        assert (a.labels, a.speaker, a.condition, a.record, a.owner) == (b.labels, b.speaker, b.condition, b.record, b.owner)


@pytest.mark.parametrize("name", sorted(INTEGRITY_SPECS))
def test_integrity_corpora_get_a_test_speaker_and_keep_their_checks(name, tmp_path):
    spec = CorpusSpec(**INTEGRITY_SPECS[name])
    rows = generate(spec)
    by = _speakers_by_split(rows)
    assert all(len(by[split]) == 1 for split in benchcorpus.SPLITS)
    assert sum(len(v) for v in by.values()) == len({row.speaker for row in rows}) == 3
    dataset = load_dataset(write_dataset(tmp_path / name, spec))
    assert set(dataset.labels) == set(spec.labels)
    assert "insufficient_independent_groups" not in {issue.code for issue in dataset.issues}
    if name == "overlap":
        overlaps = [record for record in dataset.records if record.condition == "overlap"]
        assert overlaps and all(len(record.labels) == 2 for record in overlaps)
        assert not any("+" in label for label in dataset.labels)


# ----------------------------------------------------------------------------------------------------- INT-03


def test_provenance_matches_the_constants_and_the_archived_runs():
    joint, classic = selection.DEFAULT_PROVENANCE["WORST_PAIR_DEFAULT"], selection.DEFAULT_PROVENANCE["WORST_PAIR_WEIGHT"]
    assert joint["value"] == end_to_end.WORST_PAIR_DEFAULT
    assert all(end_to_end.DEFAULT_JOINT_OBJECTIVE[name] == joint["value"] for name in joint["parameters"])
    assert classic["value"] == optimize.WORST_PAIR_WEIGHT == optimize.DEFAULT_OBJECTIVE["worst_pair"]
    for record in (joint, classic):
        assert record["historical_test_used"] is True and record["independent_evidence"] is False
        for evidence in record["evidence"]:
            assert (ROOT / evidence.split(" §")[0]).is_file()
    archive = ROOT / "docs" / "rezultate-2.1" / "etapa-2" / "worst-pair"
    summary = json.loads((archive / "wp_summary.json").read_text(encoding="utf-8"))
    modes = {"0, 0": "off", "0.1, 0.1": "on", "0.1, 0": "dec", "0, 0.1": "rep", "0.03, 0.03": "low"}
    for weights, value in joint["historical_val_accuracy"].items():
        assert abs(summary[modes[weights]]["val"]["accuracy"] - value) <= 5e-5
    assert max(joint["historical_val_accuracy"], key=joint["historical_val_accuracy"].get) == joint["val_only_rule_would_choose"]
    means = json.loads((archive / "classic_wp.json").read_text(encoding="utf-8"))["mean_over_seeds"]
    for weight, value in classic["historical_val_accuracy"].items():
        mean = float(np.mean([means[formula][str(float(weight))]["val"]["accuracy"] for formula in means]))
        assert abs(mean - value) <= 5e-5
    assert max(classic["historical_val_accuracy"], key=classic["historical_val_accuracy"].get) == classic["val_only_rule_would_choose"]
    frozen = selection.FROZEN_FINAL_SET
    assert frozen["used"] is False and not set(frozen["seeds"]) & set(frozen["selection_seeds_excluded"])


class _FinalSplitGuard(Mapping):
    """The benchmark data with the final split inaccessible; records every key read."""

    def __init__(self, data):
        self._data, self.reads = data, []

    def __getitem__(self, key):
        self.reads.append(key)
        if key not in selection.DEVELOPMENT_SPLITS:
            raise PermissionError(f"final split {key!r} is not accessible during selection")
        return self._data[key]

    def __iter__(self):
        return iter(self._data)

    def __len__(self):
        return len(self._data)


WEIGHTS = (0.0, 0.1, 0.3, 1.0)


class _Args:
    classes, speakers, takes, window, hop, anchor_step = 4, 6, 1, 256, 64, 80

    def __init__(self, seed):
        self.seed = seed


@pytest.fixture(scope="module")
def artificial():
    from phonolab.ast import Node, Spec

    data, labels, source = jointbench.build(_Args(0), None)
    other, other_labels, _ = jointbench.build(_Args(7), None)
    assert other_labels == labels and all(len(data[split]["x"]) for split in ("train", "val", "test"))
    # F3 on 4 classes: the development scores differ between weights, so the choice is not a trivial tie.
    node = Node.from_dict(jointbench.FORMULAS["F3 mean(mean(abslog(x)))"])
    return data, other, labels, node, {"x": Spec(source.shape(), "complex")}


def _select(development, artificial):
    _, _, labels, node, specs = artificial
    return selection.select_worst_pair_weight(development, labels, node, (), specs, WEIGHTS, max_iter=10)


def test_selection_finishes_with_the_final_split_inaccessible(artificial):
    data = artificial[0]
    guarded = _FinalSplitGuard(data)
    result = _select(guarded, artificial)
    assert result["selected"] in WEIGHTS
    assert set(guarded.reads) <= set(selection.DEVELOPMENT_SPLITS) and "test" not in guarded.reads
    assert result["splits_read"] == ["train", "val"]
    assert set(result["development_scores"]) == set(WEIGHTS)
    accuracy = {w: s["accuracy"] for w, s in result["development_scores"].items()}
    assert len(set(accuracy.values())) > 1
    assert result["selected"] == min(w for w, value in accuracy.items() if value == max(accuracy.values()))
    with pytest.raises(PermissionError):
        guarded["test"]
    # Without the final split at all, the result is the same.
    assert _select({"train": data["train"], "val": data["val"]}, artificial) == result


def test_changing_only_the_final_split_does_not_change_the_choice(artificial):
    data, other = artificial[0], artificial[1]
    replaced = dict(data, test=other["test"])
    old_x, new_x = data["test"]["x"], replaced["test"]["x"]
    assert old_x.shape != new_x.shape or not np.array_equal(old_x, new_x)
    assert replaced["train"] is data["train"] and replaced["val"] is data["val"]
    first, second = _select(data, artificial), _select(replaced, artificial)
    assert first["selected"] == second["selected"]
    assert first["development_scores"] == second["development_scores"]


def test_selection_rule_is_exact_maximum_with_smallest_candidate_on_ties():
    scores = {0.0: 0.5, 0.1: 0.7, 0.3: 0.7}
    result = selection.select_on_development((0.3, 0.1, 0.0), lambda w: {"accuracy": scores[w]})
    assert result["selected"] == 0.1
    with pytest.raises(ValueError, match="not finite"):
        selection.select_on_development((0.0,), lambda w: {"accuracy": float("nan")})
