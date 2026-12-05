"""Manually fused kernels: each must reproduce the unfused computation bit for bit."""

import numpy as np
import pytest

from phonolab.recognize import AMBIGUOUS, INSUFFICIENT_HISTORY, RECOGNIZED, UNKNOWN, DecisionRule


def _reference_decide_status(rule, scores, valid=None, *, multilabel=False, target=None):
    """The row-by-row decision rule of 2.5.0, kept verbatim as the reference."""
    scores = np.asarray(scores, dtype=np.float64)
    eligible = np.ones(len(scores), dtype=bool) if valid is None else np.asarray(valid, dtype=bool)
    background = np.isin(rule.labels, rule.background_labels)
    target_idx = None if target is None else rule.labels.index(target)
    indices = np.arange(len(rule.labels))
    decisions, statuses = [], []
    for row, full_history in zip(scores, eligible):
        labels = ()
        status = UNKNOWN
        if not full_history:
            status = INSUFFICIENT_HISTORY
        elif np.all(np.isfinite(row) & (row >= 0) & (row <= 1)):
            passed = row >= rule.thresholds
            accepted = np.flatnonzero(passed & ~background)
            if target_idx is not None:
                accepted = accepted[accepted == target_idx]
            if len(accepted):
                best = accepted[np.argmax(row[accepted])]
                bg_score = np.max(row[passed & background], initial=-np.inf)
                if bg_score > row[best] and bg_score - row[best] >= rule.min_margin:
                    status = UNKNOWN
                elif np.isfinite(bg_score) and row[best] - bg_score < rule.min_margin:
                    status = AMBIGUOUS
                elif multilabel and target is None:
                    labels = tuple(rule.labels[index] for index in accepted)
                    status = RECOGNIZED
                elif row[best] - np.max(row[indices != best], initial=-np.inf) < rule.min_margin:
                    status = AMBIGUOUS
                else:
                    labels = (rule.labels[best],)
                    status = RECOGNIZED
        decisions.append(labels)
        statuses.append(status)
    return decisions, statuses


def _rule(width, background, margin, rng):
    labels = tuple(f"c{index}" for index in range(width))
    return DecisionRule(labels, [0.0], [1.0], np.zeros((1, width)), np.zeros(width),
                        rng.choice([0.2, 0.4, 0.5, 0.6], width), min_margin=margin,
                        background_labels=labels[width - background:] if background else ())


def _scores(rng, rows, width):
    # Values on a coarse grid create exact ties and exact margin equalities.
    scores = rng.integers(0, 11, (rows, width)) / 10.0
    scores[rng.random((rows, width)) < 0.02] = np.nan
    scores[rng.random((rows, width)) < 0.01] = 1.5
    scores[rng.random((rows, width)) < 0.01] = -0.1
    scores[rng.random((rows, width)) < 0.01] = np.inf
    return scores


@pytest.mark.parametrize("width,background", [(1, 0), (2, 0), (3, 1), (5, 2), (8, 0), (8, 3)])
def test_fused_decision_kernel_equals_the_row_rule(width, background):
    rng = np.random.default_rng(width * 10 + background)
    for margin in (1e-12, 0.1, 0.2, 0.5):
        rule = _rule(width, background, margin, rng)
        scores = _scores(rng, 600, width)
        valid = rng.random(600) > 0.1
        targets = [None] + [label for label in rule.labels if label not in rule.background_labels][:2]
        for target in targets:
            for multilabel in (False, True):
                for mask in (None, valid):
                    expected = _reference_decide_status(rule, scores, mask, multilabel=multilabel, target=target)
                    assert rule.decide_status(scores, mask, multilabel=multilabel, target=target) == expected
                    chosen, codes = rule.decide_codes(scores, mask, multilabel=multilabel, target=target)
                    assert chosen.shape == scores.shape and codes.shape == (len(scores),)


def test_fused_decision_kernel_handles_empty_and_rejects_bad_shapes():
    rng = np.random.default_rng(1)
    rule = _rule(3, 1, 0.1, rng)
    assert rule.decide_status(np.empty((0, 3))) == ([], [])
    with pytest.raises(ValueError):
        rule.decide_codes(np.zeros((2, 4)))
    with pytest.raises(ValueError):
        rule.decide_codes(np.zeros((2, 3)), np.ones(3, dtype=bool))
    with pytest.raises(ValueError):
        rule.decide_codes(np.zeros((2, 3)), target=rule.background_labels[0])


def _reference_totals(rows, width):
    """The accumulation loop of 2.5.0 ``_summary``, verbatim."""
    from collections import Counter

    raw = np.zeros((4, width), dtype=np.int64)
    balanced = np.zeros((4, width), dtype=np.float64)
    sums = np.zeros((2, width), dtype=np.float64)
    all_support = np.zeros(width, dtype=np.int64)
    abstentions = np.zeros((2, width), dtype=np.int64)
    balanced_abstentions = np.zeros((2, width), dtype=np.float64)
    support_speakers = [set() for _ in range(width)]
    negative_speakers = [set() for _ in range(width)]
    units = covered = matches = 0
    total_weight = covered_weight = match_weight = margin_weight = margin_sum = 0.0
    margin_min = None
    speaker_records = Counter(obs.speaker_key for obs, counts in rows if counts.units)
    for obs, counts in rows:
        if not counts.units:
            continue
        weight = 1.0 / (speaker_records[obs.speaker_key] * counts.units)
        units += counts.units
        covered += counts.covered
        matches += counts.matches
        total_weight += weight * counts.units
        covered_weight += weight * counts.covered
        match_weight += weight * counts.matches
        margin_weight += weight * counts.margin_count
        margin_sum += weight * counts.margin_sum
        if counts.margin_min is not None:
            margin_min = counts.margin_min if margin_min is None else min(margin_min, counts.margin_min)
        raw += counts.confusion
        balanced += weight * counts.confusion
        sums += weight * counts.score_sums
        all_support += counts.units * counts.truth
        skipped = counts.units - counts.covered
        absent = np.stack((counts.truth, ~counts.truth)) * skipped
        abstentions += absent
        balanced_abstentions += weight * absent
        for index in np.flatnonzero(counts.truth):
            support_speakers[index].add(obs.speaker_key)
        for index in np.flatnonzero(~counts.truth):
            negative_speakers[index].add(obs.speaker_key)
    return {"units": units, "covered": covered, "matches": matches, "total_weight": total_weight,
            "covered_weight": covered_weight, "match_weight": match_weight, "margin_weight": margin_weight,
            "margin_sum": margin_sum, "margin_min": margin_min, "raw": raw, "balanced": balanced, "sums": sums,
            "all_support": all_support, "abstentions": abstentions, "balanced_abstentions": balanced_abstentions,
            "support_speakers": support_speakers, "negative_speakers": negative_speakers,
            "speakers": len(speaker_records)}


@pytest.mark.parametrize("width", [1, 2, 5])
def test_fused_summary_accumulation_is_bit_identical(width):
    from phonolab.validation import Observation, _count, _summary_totals

    rng = np.random.default_rng(width)
    for trial in range(40):
        rows = []
        for index in range(int(rng.integers(0, 60))):
            speaker = f"s{rng.integers(0, 7)}"
            observation = Observation(f"r{index}", speaker, "src", "clean", ("x",), False, f"o{index}")
            truth = rng.random(width) < 0.4
            windows = int(rng.integers(0, 9))
            scores = rng.random((windows, width)) * rng.choice([1.0, 1e-7, 3e5])
            scores[rng.random((windows, width)) < 0.1] = np.nan
            abstained = rng.random(windows) < 0.2
            rows.append((observation, _count(scores, None, truth, rng.random(width), record=False, abstained=abstained)))
        expected, actual = _reference_totals(rows, width), _summary_totals(rows, width)
        assert expected.keys() == actual.keys()
        for key, value in expected.items():
            if isinstance(value, np.ndarray):
                np.testing.assert_array_equal(actual[key], value)
                assert actual[key].dtype == value.dtype
            else:
                assert actual[key] == value and type(actual[key]) is type(value), key


def _reference_frames(samples, starts, size, taper, dtype):
    """The unfused 2.5.0 frame builder, verbatim (index, mask, clip, gather, cast, zero, taper)."""
    indices = starts[:, None] + np.arange(size)
    valid = (indices >= 0) & (indices < len(samples))
    np.clip(indices, 0, len(samples) - 1, out=indices)
    frames = samples[indices].astype(dtype, copy=False)
    np.copyto(frames, np.dtype(dtype).type(0), where=~valid[..., None])
    frames *= taper[None, :, None]
    return frames


@pytest.mark.parametrize("window", ["rectangular", "hann", "flat-top", "bartlett"])
def test_fused_frame_builder_is_bit_identical(window):
    from phonolab.fourier import WindowSpec, gather_frames, window_values

    rng = np.random.default_rng(3)
    for sample_dtype in (np.int16, np.float32, np.float64):
        for channels in (1, 3):
            audio = (rng.standard_normal((700, channels)) * (3000 if sample_dtype == np.int16 else 1)).astype(sample_dtype)
            views = [audio, audio[::2], np.ascontiguousarray(audio[:, 0])[:, None]]
            for samples in views:
                for dtype in ("float32", "float64"):
                    for size in (16, 64):
                        taper = window_values(WindowSpec(size, 1, window), dtype)
                        for starts in (np.arange(0, len(samples) - size, 5), np.arange(-size, len(samples) + 3, 7),
                                       np.array([-3]), np.array([len(samples) - 2]), np.array([4, 9, 200]),
                                       np.array([50, 3, 120, -4, 60])):  # unsorted, one over the edge
                            expected = _reference_frames(samples, starts.astype(np.int64), size, taper, dtype)
                            actual = gather_frames(samples, starts.astype(np.int64), size, taper, dtype)
                            assert actual.dtype == expected.dtype and actual.shape == expected.shape
                            # Byte equality: values and the sign of zeros.
                            assert actual.tobytes() == expected.tobytes()
    # Sparse frames hanging over an edge are left to the unfused builder.
    taper = window_values(WindowSpec(16, 1, window))
    assert gather_frames(np.zeros((100000, 1)), np.array([-5, 99990]), 16, taper, "float64") is None
