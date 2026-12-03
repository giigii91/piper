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
