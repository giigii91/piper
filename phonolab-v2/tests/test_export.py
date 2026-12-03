import ctypes
from dataclasses import replace
import json
from pathlib import Path
import runpy
import shutil
import subprocess

import numpy as np
import pytest
from scipy.special import expit

from phonolab.ast import Node, constant, leaf, parameter
from phonolab.export import ExportError, export_model, load_model
from phonolab.features import FeatureSpec
from phonolab.recognize import DecisionRule, RecognizerModel, StreamingRecognizer


def _rule(shape=(), *, complex_features=False, min_margin=0):
    width = int(np.prod(shape)) if shape else 1
    width *= 2 if complex_features else 1
    return DecisionRule(
        ("â", "ə"), np.zeros(width), np.full(width, 10.0),
        np.tile([[-0.35, 0.53]], (width, 1)), [0.19, -0.07], [0.45, 0.54],
        shape, complex_features, min_margin,
    )


def _model(*, scalar=False):
    if scalar:
        sources = {"a": FeatureSpec(11, "hann", "fast", "complex", 2, lag=2),
                   "b": FeatureSpec(18, "hamming", "slow", "phase", None, channel=1, hz=320)}
        expression = Node("add", (Node("abslog", (leaf("a"),)), Node("mul", (parameter(0), leaf("b")))))
        return RecognizerModel(expression, sources, _rule(), (0.25,), 3, 10.5, 6.0, 1000)
    sources = {"a": FeatureSpec(14, "hann", "slow", "complex", 2, history=3),
               "b": FeatureSpec(25, "blackman", "fast", "observed_frequency", 4, lag=2, channel=1)}
    expression = Node("mul", (Node("abs", (leaf("a"),)), leaf("b")))
    return RecognizerModel(expression, sources, _rule((3,)), fast_hop=2, slow_ms=12.0, decision_ms=2, multilabel=True)


def test_stream_positions_causality_and_chunk_invariance():
    model = _model()
    rng = np.random.default_rng(1)
    audio = rng.normal(size=(208, 2))
    online = StreamingRecognizer(model, 1000, 2, hop=1, block_frames=13)
    results = []
    for block in np.split(audio, [1, 5, 14, 26, 56, 90, 92, 175]):
        results.extend(online.push(block))
    anchors = np.arange(len(audio))
    assert [row["sample"] for row in results] == anchors.tolist()
    offline = model.predict_scores(audio, 1000, anchors=anchors)
    np.testing.assert_allclose(np.asarray([list(row["scores"].values()) for row in results], dtype=float), offline, atol=1e-14)
    changed = audio.copy()
    changed[97:] += 150
    np.testing.assert_array_equal(model.predict_scores(changed, 1000, anchors=anchors[:97]), offline[:97])
    metrics = online.metrics()
    assert metrics["history_samples"] == model.history_samples(1000)
    assert metrics["retained_audio_bytes"] <= metrics["history_samples"] * 2 * 8
    assert metrics["lookahead_samples"] == 0


@pytest.mark.parametrize("kind", ("json", "binary", "python"))
def test_round_trip(kind, tmp_path):
    model = replace(_model(), artifact={"mode": "production", "status": "independently_validated",
                                       "vocabulary_digest": "test-locked-classes"})
    path = export_model(model, tmp_path / f"model.{kind}", kind)
    restored = runpy.run_path(str(path))["MODEL"] if kind == "python" else load_model(path)
    assert restored.to_dict() == model.to_dict()
    audio = np.random.default_rng(2).normal(size=(80, 2))
    np.testing.assert_array_equal(restored.predict_scores(audio, 1000), model.predict_scores(audio, 1000))
    if kind == "binary":
        broken = bytearray(path.read_bytes())
        broken[12] ^= 0x04
        path.write_bytes(broken)
        with pytest.raises(ExportError, match="integrity"):
            load_model(path)


def _compile(tmp_path: Path, model: RecognizerModel, compiler: str, kind: str) -> ctypes.CDLL:
    host = shutil.which(compiler)
    if host is None:
        pytest.skip(f"compiler unavailable: {compiler}")
    source = export_model(model, tmp_path / ("model.cpp" if kind == "cpp" else "model.c"), kind, experimental=True)
    library = tmp_path / "model.so"
    standard = "c++11" if kind == "cpp" else "c99"
    subprocess.run([host, f"-std={standard}", "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC", "-O2", str(source), "-lm", "-o", str(library)], check=True)
    return ctypes.CDLL(str(library))


@pytest.mark.parametrize(("compiler", "kind"), [("cc", "c"), ("c++", "cpp")])
def test_compiled_scores_equal_python(compiler, kind, tmp_path):
    model = _model(scalar=True)
    model = replace(model, classifier=replace(model.classifier, calibration_scale=[1.2, 0.8],
                                               calibration_bias=[-0.1, 0.2], background_labels=("ə",)))
    library = _compile(tmp_path, model, compiler, kind)
    double_array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    predict = library.phonolab_predict
    predict.argtypes = [double_array, ctypes.c_size_t, ctypes.c_int64, ctypes.c_int, ctypes.c_int, double_array]
    audio = np.random.default_rng(10).normal(size=(145, 2))
    predict_at = library.phonolab_predict_at
    predict_at.argtypes = [double_array, ctypes.c_size_t, ctypes.c_int64, ctypes.c_int64, ctypes.c_int,
                           ctypes.c_int, double_array]
    result = np.empty((len(audio), 2))
    valid = model.history_valid(np.arange(len(audio)), 1000)
    for anchor in range(len(audio)):
        code = 0 if valid[anchor] else -3
        assert predict(audio, len(audio), anchor, 1000, 2, result[anchor]) == code
        offset = max(0, anchor - model.history_samples(1000) + 1)
        retained = audio[offset:anchor + 1]
        scores = np.empty(2)
        assert predict_at(retained, len(retained), offset, anchor, 1000, 2, scores) == code
        np.testing.assert_array_equal(scores, result[anchor])
    expected = model.predict_scores(audio, 1000, np.arange(len(audio)))
    np.testing.assert_allclose(result, expected, rtol=0, atol=1e-13)
    assert predict(audio, len(audio), 0, 1600, 2, result[0]) == -1
    assert predict(audio, len(audio), len(audio), 1000, 2, result[0]) == -1
    library.phonolab_label.argtypes = [ctypes.c_int]
    library.phonolab_label.restype = ctypes.c_char_p
    assert library.phonolab_label(0).decode() == "â"
    library.phonolab_artifact_json.restype = ctypes.c_char_p
    assert json.loads(library.phonolab_artifact_json())["mode"] == "experimental"
    decide = library.phonolab_decide
    decide.argtypes = [double_array]
    decisions, statuses = model.decide_status(result, valid)
    expected_codes = {"UNKNOWN": -1, "AMBIGUOUS": -2, "INSUFFICIENT_HISTORY": -1}
    for scores, labels, status in zip(result, decisions, statuses):
        expected_code = model.classifier.labels.index(labels[0]) if labels else expected_codes[status]
        assert decide(scores) == expected_code


def test_fixed_point_certification_and_integer_evaluation(tmp_path):
    a = FeatureSpec(17, "hamming", "fast", "real", 3, lag=1)
    b = FeatureSpec(16, "rectangular", "slow", "complex", 4, channel=1)
    formula = Node("add", (leaf("a"), Node("mul", (Node("imag", (leaf("b"),)), constant(0.33)))))
    coefficients = _rule()
    model = RecognizerModel(formula, {"a": a, "b": b}, coefficients, fast_hop=2, slow_ms=4.5, sample_rate=1000)
    library = _compile(tmp_path, model, "cc", "fixed")
    predict = library.phonolab_predict_fixed
    predict.argtypes = [np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS"), ctypes.c_size_t,
                        ctypes.c_int64, ctypes.c_int64, ctypes.c_int, ctypes.c_int,
                        np.ctypeslib.ndpointer(dtype=np.int64, flags="C_CONTIGUOUS")]
    library.phonolab_logit_error_bound.restype = ctypes.c_double
    samples = np.random.default_rng(3).integers(-32768, 32768, size=(100, 2), dtype=np.int32)
    shift = library.phonolab_logit_fraction_bits()
    bound = library.phonolab_logit_error_bound()
    assert 0 < bound < 1e-3
    logits = np.empty((len(samples), 2), dtype=np.int64)
    valid = model.history_valid(np.arange(len(samples)), 1000)
    for anchor in range(len(samples)):
        offset = max(0, anchor - model.history_samples(1000) + 1)
        retained = samples[offset:anchor + 1]
        assert predict(retained, len(retained), offset, anchor, 1000, 2, logits[anchor]) == (0 if valid[anchor] else -3)
    expected = model.predict_scores(samples, 1000, np.arange(len(samples)))
    actual = expit(logits[valid].astype(float) / 2**shift)
    np.testing.assert_allclose(actual, expected[valid], rtol=0, atol=bound / 4)
    decide = library.phonolab_decide_fixed
    decide.argtypes = [np.ctypeslib.ndpointer(dtype=np.int64, flags="C_CONTIGUOUS")]
    decided = [decide(row) for row in logits[valid]]
    reference, _ = model.decide_status(expected[valid])
    assert any(index >= 0 for index in decided)
    assert all(labels == (model.classifier.labels[index],) for index, labels in zip(decided, reference) if index >= 0)
    with pytest.raises(ExportError, match="error bound"):
        export_model(model, tmp_path / "impossible.c", "fixed", fixed_logit_error=1e-20, experimental=True)
    with pytest.raises(ExportError, match="affine"):
        export_model(_model(scalar=True), tmp_path / "nonlinear.c", "fixed", experimental=True)


def test_fixed_point_folds_the_full_scale_input_convention(tmp_path):
    a = FeatureSpec(17, "hamming", "fast", "real", 3, lag=1)
    formula = Node("mul", (leaf("a"), constant(2.0)))
    rule = _rule()
    model = RecognizerModel(formula, {"a": a}, replace(rule, scale=rule.scale / 32768), fast_hop=2, slow_ms=4.5,
                            sample_rate=1000, input_scale="full_scale")
    library = _compile(tmp_path, model, "cc", "fixed")
    predict = library.phonolab_predict_fixed
    predict.argtypes = [np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS"), ctypes.c_size_t,
                        ctypes.c_int64, ctypes.c_int64, ctypes.c_int, ctypes.c_int,
                        np.ctypeslib.ndpointer(dtype=np.int64, flags="C_CONTIGUOUS")]
    library.phonolab_logit_error_bound.restype = ctypes.c_double
    samples = np.random.default_rng(5).integers(-32768, 32768, size=(80, 1), dtype=np.int32)
    shift, bound = library.phonolab_logit_fraction_bits(), library.phonolab_logit_error_bound()
    anchors = np.arange(len(samples))
    valid = model.history_valid(anchors, 1000)
    logits = np.zeros((len(samples), 2), dtype=np.int64)
    for anchor in anchors[valid]:
        assert predict(samples[:anchor + 1].copy(), anchor + 1, 0, anchor, 1000, 1, logits[anchor]) == 0
    # Python consumes the same integers through the model's own input convention.
    expected = model.predict_scores(model.pcm_input(samples, 16), 1000, anchors)
    np.testing.assert_allclose(expit(logits[valid].astype(float) / 2**shift), expected[valid], rtol=0, atol=bound / 4)
    assert np.ptp(expected[valid][:, 0]) > 1e-3


def test_native_scope_is_checked(tmp_path):
    with pytest.raises(ExportError, match="scalar"):
        export_model(_model(), tmp_path / "unsupported.c", "c", experimental=True)
    assert not (tmp_path / "unsupported.c").exists()


def test_stream_reuses_causal_rows_and_retries_smaller_blocks(monkeypatch):
    model = _model()
    session = StreamingRecognizer(model, 1000, 2, hop=1, block_frames=32)
    original = session.extractor.inputs

    def bounded(samples, sample_rate, specs, anchors, **kwargs):
        if len(anchors) > 4:
            raise MemoryError("injected spectral budget failure")
        return original(samples, sample_rate, specs, anchors, **kwargs)

    monkeypatch.setattr(session.extractor, "inputs", bounded)
    audio = np.random.default_rng(42).normal(size=(105, 2))
    actual = session.push(audio)
    assert [row["sample"] for row in actual] == list(range(len(audio)))
    expected = model.predict_scores(audio, 1000, np.arange(len(audio)))
    np.testing.assert_allclose(np.asarray([list(row["scores"].values()) for row in actual], dtype=float), expected, atol=1e-14)
    metrics = session.metrics()
    assert metrics["oom_retries"] == 3
    assert metrics["fourier_counters"]["rows_reused"] > 0


def test_aligned_causal_terms_survive_export(tmp_path):
    from phonolab.optimize import AlignmentLaw

    spectrum = FeatureSpec(10, "hann", "fast", "aligned_complex", history=3)
    law = AlignmentLaw((0.0, 0.5, 1.0), (0.0, 0.47, 1.0), (0.0, 0.7, 1.0), 2.0,
                       diagnostics={"training_metadata": True})
    expression = Node("abs", (leaf("spectrum"),))
    model = RecognizerModel(expression, {"spectrum": spectrum}, _rule((3, 6)), fast_hop=2,
                            alignment={"spectrum": law.to_dict()}, sample_rate=1000)
    restored = load_model(export_model(model, tmp_path / "aligned.bin", "bin", experimental=True))
    assert "diagnostics" not in restored.alignment["spectrum"]
    samples = np.random.default_rng(8).normal(size=90)
    anchors = np.arange(len(samples))
    observed = restored.predict_scores(samples, 1000, anchors=anchors)
    session = StreamingRecognizer(restored, 1000, hop=1, block_frames=9)
    actual = session.push(samples[:36]) + session.push(samples[36:])
    np.testing.assert_allclose(np.asarray([list(row["scores"].values()) for row in actual], dtype=float), observed, atol=1e-14)
    with pytest.raises(ExportError, match="alignment"):
        export_model(restored, tmp_path / "aligned.c", "c", experimental=True)


def test_cli_stream_pcm16(tmp_path):
    import json
    import sys

    model = _model(scalar=True)
    path = export_model(model, tmp_path / "cli_model.json", "json", experimental=True)
    audio = np.random.default_rng(6).integers(-32000, 32000, size=(31, 2), dtype="<i2")
    command = [sys.executable, "-m", "phonolab", "stream", "--model", str(path), "--stdin-pcm16",
               "--sample-rate", "1000", "--channels", "2", "--chunk", "7"]
    result = subprocess.run(command, input=audio.tobytes(), check=True, capture_output=True)
    frames = [json.loads(line) for line in result.stdout.splitlines()]
    actual = [[frame["scores"][label] for label in model.classifier.labels] for frame in frames]
    np.testing.assert_allclose(np.asarray(actual, dtype=float), model.predict_scores(audio, 1000), atol=1e-14)
    assert json.loads(result.stderr)["metrics"]["samples"] == len(audio)


def test_history_unknown_and_ambiguity_have_distinct_statuses():
    rule = DecisionRule(("a", "e", "background"), [0], [1], [[0, 0, 0]], [0, 0, 0],
                        [0.60, 0.65, 0.55], min_margin=0.08, background_labels=("background",))
    scores = np.asarray([[0.57, 0.58, 0.47], [0.72, 0.70, 0.10], [0.81, 0.55, 0.10],
                         [0.65, 0.20, 0.90], [0.70, 0.20, 0.66], [0.99, 0.10, 0.10],
                         [np.nan, np.nan, np.nan], [0.82, 0.75, 0.10]])
    valid = np.array([True, True, True, True, True, False, True, True])
    labels, statuses = rule.decide_status(scores, valid)
    assert labels == [(), (), ("a",), (), (), (), (), ()]
    assert statuses == ["UNKNOWN", "AMBIGUOUS", "RECOGNIZED", "UNKNOWN", "AMBIGUOUS",
                        "INSUFFICIENT_HISTORY", "UNKNOWN", "AMBIGUOUS"]
    assert rule.decide_status(scores, valid, multilabel=True)[0][-1] == ("a", "e")
    assert rule.decide_status(scores, valid, target="e")[0] == [()] * len(scores)


def test_startup_windows_are_not_transformed_and_domain_error_abstains():
    source = FeatureSpec(4, property="amplitude", bin=0)
    model = RecognizerModel(Node("div", (constant(1), leaf("x"))), {"x": source}, _rule(), fast_hop=2)
    samples = np.r_[np.zeros(6), np.ones(8)]
    session = StreamingRecognizer(model, 1000, hop=1)
    startup = session.push(samples[:4])
    assert all(frame["status"] == "INSUFFICIENT_HISTORY" and set(frame["scores"].values()) == {None}
               for frame in startup)
    assert session.metrics()["fourier_counters"]["fft_frames"] == 0
    later = session.push(samples[4:])
    assert later[0]["status"] == "UNKNOWN" and set(later[0]["scores"].values()) == {None}
    assert all(value is not None for value in later[-1]["scores"].values())
    assert session.metrics()["history_coverage"] == pytest.approx((len(samples) - 4) / len(samples))


def test_artifact_policy_requires_explicit_experiment_or_independent_validation(tmp_path):
    model = _model()
    path = tmp_path / "artifact.json"
    with pytest.raises(ExportError, match="production export requires"):
        export_model(model, path)
    assert not path.exists()
    experimental = load_model(export_model(model, path, experimental=True))
    assert experimental.artifact == {"mode": "experimental", "status": "unvalidated"}
    assert model.artifact is None
    bad_status = replace(model, artifact={"mode": "production", "status": "development_passed", "vocabulary_digest": "x"})
    with pytest.raises(ExportError, match="production export requires"):
        export_model(bad_status, path)
    assert load_model(path).artifact == experimental.artifact


def test_joint_law_roundtrip_and_explicit_native_rejection(tmp_path):
    source = FeatureSpec(8, property="complex", history=2)
    law = {"format": "joint_spectral_v1", "laws": {"x": {"layout": "time-frequency", "degree": 1,
            "reference": 1.0, "enabled": ["amplitude"], "coefficients": {"amplitude": np.full((6, 3), 0.08).tolist()}}}}
    model = RecognizerModel(Node("abs", (leaf("x"),)), {"x": source}, _rule((2, 5)), joint_transform=law)
    audio = np.random.default_rng(42).normal(size=40)
    anchors = np.arange(len(audio))
    restored = load_model(export_model(model, tmp_path / "joint.bin", "bin", experimental=True))
    np.testing.assert_array_equal(restored.predict_scores(audio, 1000, anchors), model.predict_scores(audio, 1000, anchors))
    ablated = replace(model, joint_transform=None).predict_scores(audio, 1000, anchors)
    assert not np.array_equal(ablated, model.predict_scores(audio, 1000, anchors), equal_nan=True)
    for fmt in ("c", "fixed"):
        with pytest.raises(ExportError, match="alignment"):
            export_model(model, tmp_path / f"joint.{fmt}", fmt, experimental=True)


def test_native_projection_of_multiple_scalar_terms(tmp_path):
    sources = {"a": FeatureSpec(8, "hann", bin=2, property="real"),
               "b": FeatureSpec(12, "hamming", bin=3, lag=2, property="imag")}
    rule = replace(_rule((2,)), calibration_scale=[0.8, 1.1], calibration_bias=[0.1, -0.15])
    model = RecognizerModel(Node("concat", (leaf("a"), leaf("b"))), sources, rule, sample_rate=1000, target="â")
    audio = np.random.default_rng(42).integers(-100, 100, size=(101,), dtype=np.int32)
    anchors = np.arange(len(audio))
    scores = model.predict_scores(audio, 1000, anchors=anchors)
    valid = model.history_valid(anchors, 1000)
    double_array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    integer_array = np.ctypeslib.ndpointer(dtype=np.int64, flags="C_CONTIGUOUS")
    for fmt in ("c", "fixed"):
        folder = tmp_path / fmt
        library = _compile(folder, model, "cc", fmt)
        if fmt == "c":
            predict = library.phonolab_predict
            predict.argtypes = [double_array, ctypes.c_size_t, ctypes.c_int64, ctypes.c_int, ctypes.c_int, double_array]
            for anchor in anchors[valid]:
                observed = np.empty(2)
                assert predict(audio.astype(float), len(audio), anchor, 1000, 1, observed) == 0
                np.testing.assert_allclose(observed, scores[anchor], rtol=0, atol=1e-13)
        else:
            predict = library.phonolab_predict_fixed
            predict.argtypes = [np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS"), ctypes.c_size_t,
                                ctypes.c_int64, ctypes.c_int64, ctypes.c_int, ctypes.c_int, integer_array]
            library.phonolab_logit_error_bound.restype = ctypes.c_double
            bound = library.phonolab_logit_error_bound()
            for anchor in anchors[valid]:
                logits = np.empty(2, dtype=np.int64)
                assert predict(audio, len(audio), 0, anchor, 1000, 1, logits) == 0
                observed = expit(logits.astype(float) / 2**library.phonolab_logit_fraction_bits())
                np.testing.assert_allclose(observed, scores[anchor], rtol=0, atol=bound / 4)


def test_native_phase_trajectory_wrap_and_mixed_types(tmp_path):
    sources = {"a": FeatureSpec(2, property="complex", bin=1),
               "b": FeatureSpec(2, property="delta_phase", bin=1)}
    ast = Node("phase_difference", (leaf("a"), Node("mul", (constant(0.42), leaf("b")))))
    model = RecognizerModel(ast, sources, _rule(), fast_hop=1, sample_rate=1000)
    audio = np.asarray([0, 3, 0, 3, 3, 0, 3, 0, 0, 3], dtype=float)
    anchors = np.arange(len(audio))
    library = _compile(tmp_path, model, "cc", "c")
    predict = library.phonolab_predict
    double_array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    predict.argtypes = [double_array, ctypes.c_size_t, ctypes.c_int64, ctypes.c_int, ctypes.c_int, double_array]
    for anchor, scores in zip(anchors, model.predict_scores(audio, 1000, anchors=anchors)):
        derived = np.empty(2)
        status = predict(audio, len(audio), anchor, 1000, 1, derived)
        assert status == (0 if np.isfinite(scores).all() else -3)
        np.testing.assert_allclose(derived, scores, atol=1e-14, rtol=0)
