import json

import numpy as np
import pytest

from phonolab.ast import FormulaError, Node, Spec, evaluate, leaf, parameter
from phonolab.end_to_end import JointConfig, JointTransform, fit_joint, tapered_pcm_frames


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
    output = fit(data, config=JointConfig(steps=24, rank=1, mode="alternating", gradient_check=False))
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
    output = fit(data, config=JointConfig(steps=3, rank=0, max_rows=10, gradient_check=False),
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
