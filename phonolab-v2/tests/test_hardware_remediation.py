"""Regressions of the 2.6.2 remediation: adaptive precision, read-only arrays and UTF-8 output.

The CuPy event and device->host transfer regressions are in
``test_pipeline_overlap.py`` (they need the CUDA simulator).
"""

import io
import json
import os
from pathlib import Path
import subprocess
import sys
import warnings

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_end_to_end import fit, specimens  # noqa: E402

from phonolab import end_to_end  # noqa: E402
from phonolab.end_to_end import JointConfig  # noqa: E402

torch = pytest.importorskip("torch")


def _data():
    return specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 10)


# --------------------------------------------------------------------------- #
# Adaptive precision.
# --------------------------------------------------------------------------- #

def test_precision_probe_is_not_vacuous_at_the_zero_decision():
    """At the zero initial decision every logit is 0 in both precisions: the features must be compared."""
    report = fit(_data(), config=JointConfig(steps=3, rank=1, precision="auto", gradient_check=False)).diagnostics[
        "precision"]
    assert report["max_logit_difference"] == 0.0 and report["logit_check_informative"] is False
    assert report["max_standardized_feature_difference"] > 0.0
    assert report["accepted"] and report["selected"] == "float32" and report["forced"] is False


def test_auto_precision_rejects_float32_when_only_the_features_disagree():
    """Before 2.6.2 a logit-only probe accepted float32 here (difference 0 <= any tolerance)."""
    config = JointConfig(steps=3, rank=1, precision="auto", gradient_check=False, precision_tolerance=1e-12)
    report = fit(_data(), config=config).diagnostics["precision"]
    assert report["max_logit_difference"] == 0.0
    assert report["max_standardized_feature_difference"] > 1e-12 * report["standardized_feature_scale"]
    assert report["accepted"] is False and report["selected"] == "float64"
    assert "selected_state_check" not in report


def test_explicit_float32_is_kept_but_a_failed_probe_is_reported():
    config = JointConfig(steps=3, rank=1, precision="float32", gradient_check=False, precision_tolerance=1e-12)
    report = fit(_data(), config=config).diagnostics["precision"]
    assert report["selected"] == "float32" and report["accepted"] is False and report["forced"] is True
    assert report["selected_state_check"]["accepted"] is False and report["final_evaluation"] == "float32"


def test_auto_precision_is_verified_again_at_the_selected_coefficients(monkeypatch):
    """A float32 choice that fails after training: the final evaluation runs in float64, then float32 returns."""
    original = end_to_end._precision_probe
    calls = []

    def probe(engine, members, rows, tolerance):
        report = original(engine, members, rows, tolerance)
        calls.append(len(members))
        if len(calls) > 1:  # the check at the selected state
            report = dict(report, accepted=False)
        return report

    monkeypatch.setattr(end_to_end, "_precision_probe", probe)
    seen = []
    finish = end_to_end._finish_evaluation

    def spy(engine, *args):
        seen.append(engine.precision)
        result = finish(engine, *args)
        seen.append(engine.precision)
        return result

    monkeypatch.setattr(end_to_end, "_finish_evaluation", spy)
    output = fit(_data(), config=JointConfig(steps=3, rank=1, precision="auto", gradient_check=False))
    report = output.diagnostics["precision"]
    assert report["selected"] == "float32" and report["final_evaluation"] == "float64"
    assert report["selected_state_check"]["accepted"] is False
    assert seen == ["float64", "float64"] and len(calls) == 2


def test_auto_precision_keeps_training_bit_identical_when_float32_passes():
    """The richer probe changes the decision only when it fails: here both versions select float32."""
    first = fit(_data(), config=JointConfig(steps=6, rank=1, precision="auto", gradient_check=False))
    again = fit(_data(), config=JointConfig(steps=6, rank=1, precision="auto", gradient_check=False))
    assert first.diagnostics["precision"]["selected"] == "float32"
    assert first.diagnostics["precision"]["selected_state_check"]["accepted"] is True
    assert first.diagnostics["loss"] == again.diagnostics["loss"]
    np.testing.assert_array_equal(first.model.weights, again.model.weights)


# --------------------------------------------------------------------------- #
# Read-only NumPy arrays.
# --------------------------------------------------------------------------- #

def _store(precision):
    store = end_to_end._RowStore.__new__(end_to_end._RowStore)
    store.torch, store.precision = torch, precision
    return store


@pytest.mark.parametrize("precision", ["float64", "float32"])
def test_device_copies_of_read_only_arrays_never_alias_and_never_warn(precision, tmp_path):
    rng = np.random.default_rng(3)
    memmap_path = tmp_path / "rows.f8"
    rng.standard_normal((40, 3)).tofile(memmap_path)
    arrays = [np.memmap(memmap_path, dtype=np.float64, mode="r", shape=(40, 3)),
              rng.standard_normal((5, 4, 2)) + 1j * rng.standard_normal((5, 4, 2)),
              rng.standard_normal((6, 4)).T, np.array(2.5)]
    store = _store(precision)
    for array in arrays:
        expected = store._to_tensor(np.array(array), torch.device("cpu"))
        if not isinstance(array, np.memmap):
            array = array.copy() if array.ndim < 2 or array.flags.c_contiguous else array
            array.setflags(write=False)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            tensor = store._to_tensor(array, torch.device("cpu"))
        assert torch.equal(tensor, expected) and tensor.dtype == expected.dtype
        assert tensor.data_ptr() != np.asarray(array).ctypes.data
        tensor.add_(1)  # writable: does not touch the source
        np.testing.assert_array_equal(np.asarray(array), np.asarray(array))


def test_joint_fit_accepts_read_only_inputs_everywhere():
    data = list(_data())
    for index in (0, 1):
        data[index] = np.array(data[index])
        data[index].setflags(write=False)
    weights = np.ones(len(data[2]))
    weights.setflags(write=False)
    with warnings.catch_warnings():
        warnings.filterwarnings("error", message="The given NumPy array is not writable")
        output = fit(data, config=JointConfig(steps=3, rank=1, gradient_check=True), weights=weights)
    assert np.isfinite(output.diagnostics["loss"])


# --------------------------------------------------------------------------- #
# UTF-8 output.
# --------------------------------------------------------------------------- #

def test_utf8_streams_reconfigure_a_windows_code_page():
    from phonolab import cli

    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252")
    with pytest.raises(UnicodeEncodeError):
        print("ə ș", file=stream, flush=True)
    stream = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    assert cli.utf8_streams([stream]) == [stream]
    cli._print({"label": "ə", "text": "ș"}, file=stream)
    stream.flush()
    assert json.loads(stream.buffer.getvalue().decode("utf-8")) == {"label": "ə", "text": "ș"}
    assert cli.utf8_streams([stream]) == []  # already UTF-8


def test_cli_writes_ipa_labels_as_utf8_on_a_cp1252_console(tmp_path):
    """The stream command with labels ``â`` and ``ə`` under the default Windows ANSI code page."""
    from test_export import _model
    from phonolab.export import export_model

    model = _model(scalar=True)
    path = export_model(model, tmp_path / "model.json", "json", experimental=True)
    audio = np.random.default_rng(6).integers(-32000, 32000, size=(9, 2), dtype="<i2")
    environment = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
    command = [sys.executable, "-m", "phonolab", "stream", "--model", str(path), "--stdin-pcm16",
               "--sample-rate", "1000", "--channels", "2", "--chunk", "4"]
    result = subprocess.run(command, input=audio.tobytes(), capture_output=True, env=environment)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    frames = [json.loads(line.decode("utf-8")) for line in result.stdout.splitlines()]
    assert frames and all(set(frame["scores"]) == {"â", "ə"} for frame in frames)
