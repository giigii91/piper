import json

import numpy as np
import pytest

from phonolab.ast import FormulaError, Node, Spec, evaluate, leaf, parameter
from phonolab.end_to_end import (JointConfig, JointTransform, _cubic_sample, _TorchArray, fit_joint, fit_joint_many,
                                 representation_report, tapered_pcm_frames)


torch = pytest.importorskip("torch")


@pytest.fixture(scope="module", autouse=True)
def one_torch_thread():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(previous)


def specimens(speakers, seed):
    rng = np.random.default_rng(seed)
    length = 32
    streams, labels, groups, records, owners, conditions = [], [], [], [], [], []
    index = np.arange(length)
    for number, (frequency_shift, loudness) in enumerate(speakers):
        for label, carrier in (("a", 6), ("e", 10)):
            record = f"{seed}:{number}:{label}"
            for condition, multiplier in (("clean", 1.0), ("perturbed", 1.65)):
                for time in range(2):
                    phase = rng.normal(0.0, 0.1, size=(3, 1)) + time * 0.13
                    pcm = (
                        np.sin(2 * np.pi * index * (carrier + frequency_shift) / length + phase)
                        + 0.42 * np.sin(2 * np.pi * index * (3 + 0.25 * frequency_shift) / length + phase * 0.3)
                    )
                    pcm *= loudness * multiplier * np.array([0.75, 1.0, 0.8])[:, None]
                    pcm += rng.normal(0, 0.015 * loudness, pcm.shape)
                    streams.append(pcm)
                    labels.append(label)
                    groups.append(f"s{seed}-{number}")
                    records.append(record + condition)
                    owners.append(record)
                    conditions.append(condition)
    pcm = np.asarray(streams)
    coefficients = np.fft.rfft(pcm, axis=-1)
    coefficients.setflags(write=False)
    return pcm, coefficients, labels, groups, records, owners, conditions


def formula():
    # Uses vector interdependence plus a coefficient inside the AST.
    return Node("abs", (Node("mul", (parameter(0), leaf("spectral"))),))


def fit(data, **options):
    pcm, coefficients, labels, speakers, records, owners, conditions = data
    return fit_joint(formula(), {"spectral": coefficients}, labels, speakers,
                     specs={"spectral": Spec((3, 17), "complex")}, layouts={"spectral": "time-frequency"},
                     fft_sizes={"spectral": 32}, time_frames={"spectral": pcm}, conditions=conditions,
                     owners=owners, record_ids=records, **options)


def test_joint_gradient_follows_exact_fourier_ast_and_shared_law():
    data = specimens([(-0.3, 0.55), (0.25, 0.9), (0.0, 1.1)], 3)
    preserved = data[1].copy()
    output = fit(data, config=JointConfig(steps=5, rank=1, seed=13))
    checks = {row["block"]: row for row in output.diagnostics["gradient_checks"]}
    gradient = output.diagnostics["gradient_max_norms"]
    for block in ("frequency", "time", "amplitude", "phase", "spectral_matrix", "temporal_matrix", "ast", "windowed_pcm"):
        assert checks[block]["passed"], checks[block]
        assert gradient[block] > 1e-9
    assert output.diagnostics["fft"]["spectral"]["origin"] == "direct_windowed_pcm"
    assert output.diagnostics["fft"]["spectral"]["max_relative_difference"] < 1e-12
    assert output.diagnostics["hard_negative_rows"] == len(data[2])
    assert output.diagnostics["temporal_pairs"] > 0
    assert output.diagnostics["terms"]["paired_stability"] > 0
    np.testing.assert_array_equal(data[1], preserved)
    assert not data[1].flags.writeable


def test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15), (-0.2, 1.3)], 8)
    # 16 unseen rows from speakers outside the training warp range; the step size is
    # pinned so the check is a regression test of this configuration (4/4 seeds pass).
    output = fit(data, config=JointConfig(steps=24, rank=1, mode="alternating", gradient_check=False,
                                          learning_rate=0.03))
    assert {row["trainable"] for row in output.diagnostics["trace"]} == {"ast", "classifier", "transform"}
    assert output.diagnostics["loss"] < output.diagnostics["trace"][0]["loss"]
    unknown = specimens([(-0.55, 0.45), (0.55, 1.5)], 81)
    transformed = output.transform.apply({"spectral": unknown[1]})["spectral"]
    restored = JointTransform.from_dict(json.loads(json.dumps(output.transform.to_dict(), allow_nan=False)))
    observed_first = restored.apply({"spectral": unknown[1][:1]})["spectral"]
    np.testing.assert_allclose(observed_first[0], transformed[0], rtol=1e-12, atol=1e-12)
    candidate = evaluate(formula(), {"spectral": transformed}, output.parameters,
                         specs={"spectral": Spec((3, 17), "complex")})
    assert np.mean(np.equal(output.model.predict(candidate), unknown[2])) >= 0.8


def test_sampling_and_unsupported_ast_are_reported():
    data = specimens([(-0.4, 0.55), (0.3, 1.25)], 7)
    output = fit(data, config=JointConfig(steps=3, rank=0, max_rows=10, sampling="fixed", gradient_check=False),
                 enabled={"amplitude"}, fit_ast=False)
    assert output.diagnostics["aggregate"] == "deterministic_sample"
    assert len(output.diagnostics["sampled_row_indices"]) == 10
    assert output.parameters == (1.0,)
    invalid = Node("rank", (leaf("spectral"),))
    with pytest.raises(FormulaError, match="requires a differentiable AST"):
        fit_joint(invalid, {"spectral": data[1]}, data[2], data[3], specs={"spectral": Spec((3, 17), "complex")},
                  layouts={"spectral": "time-frequency"})


def test_direct_tapered_pcm_matches_each_causal_fourier_position():
    from phonolab.features import FeatureExtractor, FeatureSpec

    raw = np.random.default_rng(42).standard_normal((300, 2))
    spec = FeatureSpec(45, "hann", "fast", "complex", history=3, lag=2, channel=1)
    anchors = np.array([80, 90, 100, 200])
    sample_rate = 8000
    frames = tapered_pcm_frames(raw, sample_rate, spec, anchors, fast_hop=3)
    by_feature = FeatureExtractor(fast_hop=3).inputs(raw, sample_rate, {"x": spec}, anchors)["x"]
    np.testing.assert_allclose(np.fft.rfft(frames, axis=-1), by_feature, atol=1e-12, rtol=1e-12)
    assert not frames.flags.writeable


@pytest.mark.skipif(not torch.cuda.is_available(), reason="Torch CUDA unavailable")
def test_joint_cuda_matches_cpu_on_a_small_float64_fit():
    data = specimens([(-0.15, 0.65), (0.25, 1.15)], 12)
    config = JointConfig(steps=4, gradient_check=False, rank=1, seed=19)
    cpu = fit(data, config=config, device="cpu")
    cuda = fit(data, config=config, device="cuda", gpu_count=min(2, torch.cuda.device_count()))
    assert abs(cpu.diagnostics["loss"] - cuda.diagnostics["loss"]) < 2e-8
    a = cpu.transform.apply({"spectral": data[1]})["spectral"]
    b = cuda.transform.apply({"spectral": data[1]})["spectral"]
    np.testing.assert_allclose(a, b, atol=1e-7, rtol=1e-8)


def test_epoch_sampling_uses_every_observation_and_never_returns_worse_than_initial():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15), (-0.2, 1.3), (0.15, 0.7), (0.35, 1.05)], 5)
    output = fit(data, config=JointConfig(steps=12, rank=1, batch_size=16, gradient_check=False, seed=2,
                                          monitor="speaker_holdout"))
    diagnostics = output.diagnostics
    assert diagnostics["aggregate"] == "full" and diagnostics["rows_used"] == len(data[2])
    assert diagnostics["observations_seen"] == diagnostics["train_rows"]
    assert diagnostics["epochs_run"] >= 1
    monitor = diagnostics["monitor"]
    assert monitor["kind"] == "speaker_holdout"
    assert monitor["best_objective"] <= monitor["initial_objective"]
    assert diagnostics["selected_state"] in {"initial", "best_monitored"}
    rep = diagnostics["representation"]
    assert rep["initial"]["features"]["fisher_ratio"] > 0 and rep["selected"]["features"]["fisher_ratio"] > 0


def test_all_rows_are_visited_with_record_preserving_batches():
    from phonolab.end_to_end import _record_batches

    rng = np.random.default_rng(0)
    records = np.repeat(np.arange(40), 3)
    target = np.zeros((120, 4))
    target[np.arange(120), records % 4] = 1
    whole = _record_batches(np.arange(120), records, target, 25, rng, unit=0)
    joined = np.concatenate(whole)
    assert sorted(joined.tolist()) == list(range(120))
    for batch in whole:
        # unit=0: a recording never straddles two batches.
        assert set(records[batch]).isdisjoint(set(records[np.setdiff1d(joined, batch)]))
        assert len(set((records[batch] % 4).tolist())) == 4
    pairs = _record_batches(np.arange(120), records, target, 25, np.random.default_rng(0), unit=2)
    assert sorted(np.concatenate(pairs).tolist()) == list(range(120))
    # Consecutive pairs stay together and batches mix more recordings than whole-record batches.
    for batch in pairs:
        members = set(batch.tolist())
        for row in batch:
            partner = row + 1 if row % 3 == 0 else row - 1 if row % 3 == 1 else None
            if partner is not None:
                assert partner in members
    assert np.mean([len(set(records[b])) for b in pairs]) > np.mean([len(set(records[b])) for b in whole])


def test_checkpoint_resume_is_exact(tmp_path):
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 6)
    base = dict(steps=8, rank=1, batch_size=12, gradient_check=False, seed=4, eval_every=2)
    full = fit(data, config=JointConfig(**base))
    path = tmp_path / "joint.pt"
    fit(data, config=JointConfig(**base, checkpoint=str(path), stop_after=3))
    resumed = fit(data, config=JointConfig(**base, checkpoint=str(path), resume=True))
    assert abs(full.diagnostics["loss"] - resumed.diagnostics["loss"]) < 1e-10
    np.testing.assert_allclose(full.model.weights, resumed.model.weights, atol=1e-10)
    for name, law in full.transform.laws.items():
        for key, value in law["coefficients"].items():
            np.testing.assert_allclose(value, resumed.transform.laws[name]["coefficients"][key], atol=1e-10)
    with pytest.raises(ValueError, match="other data or another configuration"):
        fit(data, config=JointConfig(**{**base, "seed": 5}, checkpoint=str(path), resume=True))


def test_checkpoints_written_before_new_options_existed_still_resume(tmp_path):
    # A 2.1.1 checkpoint has no "average" nor "hardware_profile": 2.2.0 refused it.
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 6)
    base = dict(steps=8, rank=1, batch_size=12, gradient_check=False, seed=4, eval_every=2)
    full = fit(data, config=JointConfig(**base))
    path = tmp_path / "joint.pt"
    fit(data, config=JointConfig(**base, checkpoint=str(path), stop_after=3))
    payload = torch.load(path, map_location="cpu", weights_only=False)
    for key in ("average", "hardware_profile"):
        payload["config"].pop(key)
    payload.pop("average", None)
    torch.save(payload, path)
    resumed = fit(data, config=JointConfig(**base, checkpoint=str(path), resume=True))
    assert abs(full.diagnostics["loss"] - resumed.diagnostics["loss"]) < 1e-10
    # A missing option is read as its default, so a non-default value still differs.
    with pytest.raises(ValueError, match="other data or another configuration"):
        fit(data, config=JointConfig(**base, average=0.9, checkpoint=str(path), resume=True))


def test_optimizer_comparison_population_and_many_formulas():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 9)
    pcm, coefficients, labels, speakers, records, owners, conditions = data
    second = Node("abslog", (leaf("spectral"),))
    fits = fit_joint_many([formula(), second], {"spectral": coefficients}, labels, speakers,
                          specs={"spectral": Spec((3, 17), "complex")}, layouts={"spectral": "time-frequency"},
                          conditions=conditions, owners=owners, record_ids=records,
                          config=JointConfig(steps=6, rank=1, optimizer="compare", compare=("adam", "sgd"),
                                             population=2, gradient_check=False, batch_size=16))
    assert len(fits) == 2
    for result in fits:
        comparison = result.diagnostics["optimizer_comparison"]
        assert {row["optimizer"] for row in comparison["candidates"]} == {"adam", "sgd"}
        assert result.diagnostics["optimizer"] == comparison["selected"]
        assert len(result.diagnostics["population"]) == 2


def test_cubic_interpolation_is_exact_on_grid_and_c1_in_position():
    xp = _TorchArray(torch, torch.device("cpu"))
    values = torch.as_tensor(np.random.default_rng(1).standard_normal((1, 1, 9)))
    grid = torch.arange(9, dtype=torch.float64)[None, None]
    np.testing.assert_allclose(_cubic_sample(xp, values, grid).numpy(), values.numpy(), atol=1e-14)
    # Derivative with respect to position is continuous across integer positions.
    for point in (2.0, 5.0):
        left = torch.tensor([[[point - 1e-7]]], dtype=torch.float64, requires_grad=True)
        right = torch.tensor([[[point + 1e-7]]], dtype=torch.float64, requires_grad=True)
        _cubic_sample(xp, values, left).sum().backward()
        _cubic_sample(xp, values, right).sum().backward()
        assert abs(left.grad.item() - right.grad.item()) < 1e-5


def test_float32_precision_is_verified_against_float64():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 10)
    output = fit(data, config=JointConfig(steps=3, rank=1, precision="auto", gradient_check=False))
    report = output.diagnostics["precision"]
    assert report["requested"] == "auto" and "max_logit_difference" in report
    assert report["selected"] in {"float32", "float64"}
    assert report["accepted"] == (report["selected"] == "float32")


def test_representation_report_detects_separation_and_speaker_leakage():
    rng = np.random.default_rng(3)
    labels = np.repeat([0, 1, 2], 60)
    speakers = np.tile(np.repeat(np.arange(6), 10), 3)
    separated = np.eye(3)[labels] * 5 + rng.normal(0, 0.3, (180, 3))
    leaked = rng.normal(0, 0.1, (180, 3)) + np.eye(6)[speakers][:, :3] * 4
    good, bad = representation_report(separated, labels, speakers), representation_report(leaked, labels, speakers)
    assert good["fisher_ratio"] > 50 and bad["fisher_ratio"] < 0.2
    assert good["leave_one_speaker_out_nearest_centroid_accuracy"] == 1.0
    assert bad["speaker_fraction_of_within_variance"] > 0.9


def test_spill_pool_streams_large_inputs_to_memory_mapped_rows(tmp_path):
    from phonolab.end_to_end import SpillPool

    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 6)
    pcm, coefficients = data[0], data[1]
    pool = SpillPool(budget=coefficients[:5].nbytes, directory=tmp_path)
    for start in range(0, len(coefficients), 4):
        pool.append("spectral", coefficients[start:start + 4])
        pool.append("spectral::pcm", pcm[start:start + 4])
    arrays = pool.result()
    assert pool.report()["spilled_to_disk"] and isinstance(arrays["spectral"], np.memmap)
    np.testing.assert_array_equal(arrays["spectral"], coefficients)
    np.testing.assert_array_equal(arrays["spectral::pcm"], pcm)
    in_memory = fit(data, config=JointConfig(steps=4, rank=1, gradient_check=False, seed=3))
    spilled = fit((arrays["spectral::pcm"], arrays["spectral"], *data[2:]),
                  config=JointConfig(steps=4, rank=1, gradient_check=False, seed=3))
    assert abs(in_memory.diagnostics["loss"] - spilled.diagnostics["loss"]) < 1e-12
    arrays = None
    pool.close()


def _prepared(data, **options):
    from phonolab.end_to_end import _prepare

    pcm, coefficients, labels, speakers, records, owners, conditions = data
    return _prepare([formula()], {"spectral": coefficients}, labels, speakers,
                    specs={"spectral": Spec((3, 17), "complex")}, layouts={"spectral": "time-frequency"},
                    fft_sizes={"spectral": 32}, time_frames={"spectral": pcm}, conditions=conditions, owners=owners,
                    record_ids=records, weights=None, classes=None, config=JointConfig(**options), objective=None,
                    device="cpu", gpu_count=1, enabled=None, fit_ast=True, fit_transform=True)


def _non_trivial_state(member, seed):
    # Move the law and AST away from the identity so every term and block is active.
    generator = torch.Generator().manual_seed(seed)
    with torch.no_grad():
        for key, value in member.trainable.items():
            value.add_(0.05 * torch.randn(value.shape, generator=generator, dtype=value.dtype))


def _objective_and_gradient(engine, member, rows, micro):
    for parameter in member.trainable.values():
        parameter.grad = None
    value, terms, _, _ = engine.batch_objective(member, rows, micro)
    return value, terms, {key: p.grad.detach().clone() for key, p in member.trainable.items() if p.grad is not None}


def test_micro_batch_accumulation_is_exact_for_every_term_and_gradient():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 21)
    engine, members, *_ = _prepared(data, steps=1, rank=1, gradient_check=False, warm_start=True, seed=1)
    member = members[0][1]
    _non_trivial_state(member, 3)
    rows = engine.train_rows
    value, terms, gradient = _objective_and_gradient(engine, member, rows, len(rows))
    # The non-additive terms are active, otherwise the test would prove nothing.
    for key in ("representation_separation", "representation_speaker", "speaker_stability", "condition_stability",
                "paired_stability", "worst_group", "temporal", "decision_worst_pair", "representation_worst_pair"):
        assert terms[key] > 1e-8, key
    scale = max(float(g.abs().max()) for g in gradient.values())
    for micro in (13, 7, 3, 1):
        other_value, other_terms, other_gradient = _objective_and_gradient(engine, member, rows, micro)
        assert abs(other_value - value) <= 1e-12 * max(1.0, abs(value))
        for key, term in terms.items():
            assert abs(other_terms[key] - term) <= 1e-12 * max(1.0, abs(term)), (micro, key)
        assert other_gradient.keys() == gradient.keys()
        for key, g in gradient.items():
            assert float((other_gradient[key] - g).abs().max()) <= 1e-10 * scale, (micro, key)


def test_previous_per_micro_batch_averaging_is_detected_as_wrong():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 22)
    engine, members, *_ = _prepared(data, steps=1, rank=1, gradient_check=False, warm_start=True, seed=1)
    member = members[0][1]
    rows = engine.train_rows
    _, exact, _ = _objective_and_gradient(engine, member, rows, len(rows))
    averaged, mass = {}, 0.0
    weights = engine.row_weights["train"]
    with torch.no_grad():
        for piece in engine.chunks(rows, 3):
            piece_terms = engine.terms(member, engine.features(member, piece), piece)
            share = float(weights[piece].sum())
            mass += share
            for key, term in piece_terms.items():
                averaged[key] = averaged.get(key, 0.0) + float(term) * share
    averaged = {key: value / mass for key, value in averaged.items()}
    # One recording (one class) per 3-row micro-batch: the old estimate had no class separation at all.
    assert averaged["representation_separation"] == 0.0 < exact["representation_separation"]


def test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective():
    data = specimens([(-0.4, 0.55), (0.3, 0.95)], 23)
    engine, members, *_ = _prepared(data, steps=1, rank=1, gradient_check=False, warm_start=True, seed=2)
    member = members[0][1]
    _non_trivial_state(member, 5)
    rows = engine.train_rows
    _, _, gradient = _objective_and_gradient(engine, member, rows, 2)
    generator = torch.Generator().manual_seed(9)
    direction = {key: torch.randn(g.shape, generator=generator, dtype=g.dtype) for key, g in gradient.items()}
    norm = sum(float(d.square().sum()) for d in direction.values()) ** 0.5
    analytic = sum(float((gradient[key] * d).sum()) for key, d in direction.items()) / norm
    step = 1e-6

    def shifted(sign):
        with torch.no_grad():
            for key, d in direction.items():
                member.trainable[key].add_(d, alpha=sign * step / norm)
        value = engine.evaluate(member, rows, "train", len(rows))[0]
        with torch.no_grad():
            for key, d in direction.items():
                member.trainable[key].add_(d, alpha=-sign * step / norm)
        return value

    numeric = (shifted(1) - shifted(-1)) / (2 * step)
    assert abs(numeric - analytic) <= 1e-6 * max(1.0, abs(analytic))


def test_training_trajectory_does_not_depend_on_the_micro_batch_size():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 24)
    base = dict(steps=4, rank=1, gradient_check=False, warm_start=True, seed=6, eval_every=1)
    whole = fit(data, config=JointConfig(**base))
    split = fit(data, config=JointConfig(**base, micro_batch=5))
    for a, b in zip(whole.diagnostics["trace"], split.diagnostics["trace"]):
        assert abs(a["loss"] - b["loss"]) <= 1e-9 * max(1.0, abs(a["loss"]))
    assert abs(whole.diagnostics["loss"] - split.diagnostics["loss"]) <= 1e-9
    # Coordinates whose gradient is at rounding level (~1e-16) receive Adam steps of
    # lr * g / (sqrt(v) + eps) that depend on that rounding; they stay below 1e-7.
    np.testing.assert_allclose(whole.model.weights, split.model.weights, rtol=0, atol=1e-7)
    for name, law in whole.transform.laws.items():
        for key, value in law["coefficients"].items():
            np.testing.assert_allclose(value, split.transform.laws[name]["coefficients"][key], rtol=0, atol=1e-7)


def test_monitor_evaluation_is_exact_for_any_chunk_size():
    data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 25)
    engine, members, *_ = _prepared(data, steps=1, rank=1, gradient_check=False, warm_start=True, seed=1)
    member = members[0][1]
    rows = engine.monitor_rows
    reference = engine.evaluate(member, rows, "monitor", len(rows))
    for size in (11, 4, 1):
        value, terms = engine.evaluate(member, rows, "monitor", size)
        assert abs(value - reference[0]) <= 1e-12 * max(1.0, abs(reference[0]))
        for key, term in reference[1].items():
            assert abs(terms[key] - term) <= 1e-12 * max(1.0, abs(term))


# --------------------------------------------------------------------------- #
# Stage 2: formulas optimized together on shared inputs.
# --------------------------------------------------------------------------- #

def _group_formulas():
    # Different structures over the same complete spectrum (log-magnitude row means, gained magnitude).
    log_mean = Node("mean", (Node("abslog", (leaf("spectral"),)),))
    return [formula(), log_mean, Node("abs", (Node("row", (leaf("spectral"),), 2),))]


def _fit_many(data, expressions, **options):
    pcm, coefficients, labels, speakers, records, owners, conditions = data
    return fit_joint_many(expressions, {"spectral": coefficients}, labels, speakers,
                          specs={"spectral": Spec((3, 17), "complex")}, layouts={"spectral": "time-frequency"},
                          fft_sizes={"spectral": 32}, time_frames={"spectral": pcm}, conditions=conditions,
                          owners=owners, record_ids=records, **options)


def test_group_fit_equals_separate_fits_and_shares_inputs():
    data = specimens([(-0.3, 0.55), (0.25, 0.9), (0.0, 1.1)], 31)
    expressions = _group_formulas()
    config = JointConfig(steps=6, rank=1, seed=5, batch_size=24, micro_batch=10, eval_every=2)
    together = _fit_many(data, expressions, config=config)
    for expression, joint in zip(expressions, together):
        alone = _fit_many(data, [expression], config=config)[0]
        a, b = joint.diagnostics, alone.diagnostics
        assert [row["loss"] for row in a["trace"]] == pytest.approx([row["loss"] for row in b["trace"]], rel=1e-10)
        assert a["monitor"]["best_step"] == b["monitor"]["best_step"]
        assert a["loss"] == pytest.approx(b["loss"], rel=1e-10)
        np.testing.assert_allclose(joint.model.weights, alone.model.weights, rtol=1e-8, atol=1e-10)
        for name, law in joint.transform.to_dict()["laws"].items():
            other = alone.transform.to_dict()["laws"][name]["coefficients"]
            for key, value in law["coefficients"].items():
                np.testing.assert_allclose(value, other[key], rtol=1e-8, atol=1e-10)
        # Every formula is verified by finite differences, not only the first one.
        assert a["gradient_checks"] and all(row["passed"] for row in a["gradient_checks"])
    sharing = together[0].diagnostics["shared_training"]
    assert sharing["members"] == 3 and sharing["input_cache_hits"] > sharing["input_cache_misses"]


def test_group_fit_without_cache_is_identical():
    data = specimens([(-0.3, 0.55), (0.25, 0.9)], 32)
    expressions = _group_formulas()[:2]
    options = dict(steps=4, rank=1, seed=2, batch_size=16, micro_batch=6, gradient_check=False)
    cached = _fit_many(data, expressions, config=JointConfig(**options))
    plain = _fit_many(data, expressions, config=JointConfig(input_cache_mb=0, **options))
    assert plain[0].diagnostics["shared_training"]["input_cache_hits"] == 0
    for first, second in zip(cached, plain):
        assert [row["loss"] for row in first.diagnostics["trace"]] == [row["loss"] for row in second.diagnostics["trace"]]
        np.testing.assert_array_equal(first.model.weights, second.model.weights)


def test_group_fit_isolates_a_formula_outside_its_domain():
    data = specimens([(-0.3, 0.55), (0.25, 0.9)], 33)
    constant = Node("abs", (Node("mul", (Node("const", (), 0.0), leaf("spectral"))),))
    expressions = [formula(), constant]
    options = dict(config=JointConfig(steps=3, rank=1, seed=1, gradient_check=False))
    with pytest.raises(ValueError):
        _fit_many(data, expressions, **options)
    fits = _fit_many(data, expressions, errors="collect", **options)
    assert isinstance(fits[1], ValueError)
    alone = _fit_many(data, [formula()], **options)[0]
    assert fits[0].diagnostics["loss"] == pytest.approx(alone.diagnostics["loss"], rel=1e-10)


def test_worst_pair_terms_lie_between_mean_and_maximum_and_target_the_confused_pair():
    from phonolab.end_to_end import _decision_worst_pair, smooth_worst

    values = torch.tensor([0.1, 0.2, 1.5], dtype=torch.float64)
    worst = float(smooth_worst(torch, values))
    assert float(values.mean()) < worst < float(values.max())
    assert float(smooth_worst(torch, values, 1e-3)) == pytest.approx(1.5, abs=1e-2)
    # Three classes; classes 0 and 1 are confused, class 2 is far away.
    labels = torch.tensor([0, 0, 1, 1, 2, 2])
    logits = torch.tensor([[1.0, 0.9, -3], [1.1, 1.0, -3], [0.9, 1.0, -3], [1.0, 1.05, -3],
                           [-3, -3, 2.0], [-3, -3, 2.1]], dtype=torch.float64, requires_grad=True)
    weights = torch.full((6,), 1 / 6, dtype=torch.float64)
    single = torch.ones(6, dtype=torch.bool)
    value = _decision_worst_pair(torch, logits, weights, single, labels, 3)
    value.backward()
    gradient = logits.grad.abs()
    # The confused pair (0, 1) receives almost all of the gradient.
    assert float(gradient[:4, :2].sum()) > 20 * float(gradient[4:].sum() + gradient[:4, 2].sum())
    pairwise_mean = []
    for a, b in ((0, 1), (0, 2), (1, 2)):
        rows_a, rows_b = labels == a, labels == b
        forward = torch.nn.functional.softplus(logits.detach()[rows_a, b] - logits.detach()[rows_a, a]).mean()
        backward = torch.nn.functional.softplus(logits.detach()[rows_b, a] - logits.detach()[rows_b, b]).mean()
        pairwise_mean.append(float(0.5 * (forward + backward)))
    assert np.mean(pairwise_mean) < float(value.detach()) < max(pairwise_mean)


def test_parameter_averaging_is_scored_by_the_monitor_and_survives_resume(tmp_path):
    data = specimens([(-0.3, 0.55), (0.25, 0.9), (0.0, 1.1)], 41)
    options = dict(steps=8, rank=1, seed=3, batch_size=16, eval_every=2, gradient_check=False, average=0.7)
    full = fit(data, config=JointConfig(**options))
    averaged = [row for row in full.diagnostics["monitor"]["evaluations"] if "averaged_objective" in row]
    assert averaged and all(np.isfinite(row["averaged_objective"]) for row in averaged)
    assert full.diagnostics["selected_state"] in {"initial", "best_monitored", "best_monitored_parameter_average"}
    checkpoint = tmp_path / "joint.pt"
    fit(data, config=JointConfig(**options, checkpoint=str(checkpoint), checkpoint_every=1, stop_after=5))
    resumed = fit(data, config=JointConfig(**options, checkpoint=str(checkpoint), resume=True))
    assert resumed.diagnostics["loss"] == pytest.approx(full.diagnostics["loss"], rel=1e-10)
    assert resumed.diagnostics["selected_state"] == full.diagnostics["selected_state"]
    with pytest.raises(ValueError):
        JointConfig(average=1.0)
