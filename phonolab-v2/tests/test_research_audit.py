"""Regressions of the 2.6.2 research audit (defects found on a Quadro M1000M).

1. Gradient verification without PCM frames: ``_gradient_checks`` unpacked
   ``engine.features(...)``, which returned a bare tensor when
   ``time_frames`` was empty (the GPU-resident joint path). 81 of 100 formulas
   were recorded as *rejected* with ``too many values to unpack``.
2. ``KeyError: 'stream_launches'`` in the statistics delta of ``discover``:
   GPU counters appear only after the first streamed batch.
3. Software errors are journaled apart from mathematical rejections, with the
   traceback, stage and formula; a repeated defect stops the research; the
   affected formulas can be evaluated again after the fix.
"""

import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_end_to_end import formula, specimens  # noqa: E402

import fake_cuda  # noqa: E402
from phonolab import cli, end_to_end, research  # noqa: E402
from phonolab.ast import Node, Spec, leaf, parameter  # noqa: E402
from phonolab.end_to_end import JointConfig, fit_joint, fit_joint_many  # noqa: E402
from phonolab.failures import (InsufficientData, Rejection, SoftwareErrorMonitor, SystematicSoftwareError,  # noqa: E402
                               fingerprint, record_failure)
from phonolab.optimize import ConstantFeatures  # noqa: E402
from phonolab.ast import FormulaError  # noqa: E402
from phonolab.state import Journal, stats_delta  # noqa: E402

torch = pytest.importorskip("torch")

BUG = "too many values to unpack (expected 2)"


@pytest.fixture(scope="module", autouse=True)
def one_torch_thread():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(previous)


def _data():
    return specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 10)


def _spectral_only(data, fitter, expressions, **options):
    """The GPU-resident joint path: complex RFFT terminals, no ``time_frames``."""
    _, coefficients, labels, speakers, records, owners, conditions = data
    return fitter(expressions, {"spectral": coefficients}, labels, speakers,
                  specs={"spectral": Spec((3, 17), "complex")}, layouts={"spectral": "time-frequency"},
                  conditions=conditions, owners=owners, record_ids=records, **options)


def _assert_verified(diagnostics):
    summary = diagnostics["gradient_verification"]
    assert summary["passed"], summary["failed"]
    assert summary["strict_rows"] > 0
    assert diagnostics["gradient_checks"] and diagnostics["gradient_checks_after_training"]
    assert "windowed_pcm" not in {row["block"] for row in diagnostics["gradient_checks"]}


# --------------------------------------------------------------------------- #
# 1. Gradient verification on spectral inputs without PCM frames.
# --------------------------------------------------------------------------- #

def test_fit_joint_verifies_gradients_without_time_frames():
    output = _spectral_only(_data(), fit_joint, formula(), config=JointConfig(steps=5, rank=1, gradient_check=True))
    _assert_verified(output.diagnostics)
    assert output.diagnostics["steps_run"] > 0 and np.isfinite(output.diagnostics["loss"])


def test_fit_joint_many_verifies_gradients_without_time_frames():
    second = Node("abs", (Node("add", (leaf("spectral"), Node("mul", (parameter(0), leaf("spectral"))))),))
    outputs = _spectral_only(_data(), fit_joint_many, [formula(), second],
                             config=JointConfig(steps=4, rank=1, gradient_check=True), errors="collect")
    assert len(outputs) == 2
    for output in outputs:
        assert not isinstance(output, BaseException), output
        _assert_verified(output.diagnostics)


def test_a_defect_in_one_formula_is_isolated_from_the_group(monkeypatch):
    """Before 2.6.2 an exception in the initial gradient verification of one member aborted the whole
    ``fit_joint_many`` group, and the research attributed it to every formula of the group."""
    original = end_to_end._gradient_checks
    second = Node("abs", (Node("add", (leaf("spectral"), Node("mul", (parameter(0), leaf("spectral"))))),))

    def selective(engine, member, rows):
        if member.expression.op == "abs" and member.expression.args[0].op == "add":
            _raise_bug()
        return original(engine, member, rows)

    monkeypatch.setattr(end_to_end, "_gradient_checks", selective)
    config = JointConfig(steps=3, rank=1, gradient_check=True)
    good, bad = _spectral_only(_data(), fit_joint_many, [formula(), second], config=config, errors="collect")
    assert isinstance(bad, ValueError) and str(bad) == BUG
    _assert_verified(good.diagnostics)
    # Every formula failing still gives one exception per formula in collect mode ...
    only_bad = _spectral_only(_data(), fit_joint_many, [second, second], config=config, errors="collect")
    assert [str(item) for item in only_bad] == [BUG, BUG]
    # ... and the error itself in raise mode.
    with pytest.raises(ValueError, match="too many values"):
        _spectral_only(_data(), fit_joint, second, config=config)


def test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks():
    data = _data()
    config = JointConfig(steps=3, rank=1, gradient_check=True)
    pcm, coefficients, labels, speakers, records, owners, conditions = data
    with_pcm = fit_joint(formula(), {"spectral": coefficients}, labels, speakers,
                         specs={"spectral": Spec((3, 17), "complex")}, layouts={"spectral": "time-frequency"},
                         fft_sizes={"spectral": 32}, time_frames={"spectral": pcm}, conditions=conditions,
                         owners=owners, record_ids=records, config=config)
    without = _spectral_only(data, fit_joint, formula(), config=config)
    blocks = {row["block"] for row in with_pcm.diagnostics["gradient_checks"]}
    assert "windowed_pcm" in blocks
    assert {row["block"] for row in without.diagnostics["gradient_checks"]} == blocks - {"windowed_pcm"}


def test_feature_methods_have_one_return_shape_each(monkeypatch):
    """``features`` -> tensor, ``features_with_pcm`` / ``features_with_spectra`` -> pairs, for both PCM cases."""
    seen = []
    original = end_to_end._gradient_checks

    def spy(engine, member, rows):
        plain = engine.features(member, rows)
        pair = engine.features_with_pcm(member, rows)
        spectra = engine.features_with_spectra(member, rows)
        seen.append((bool(engine.time_frames), plain, pair, spectra))
        return original(engine, member, rows)

    monkeypatch.setattr(end_to_end, "_gradient_checks", spy)
    data = _data()
    config = JointConfig(steps=2, rank=1, gradient_check=True)
    _spectral_only(data, fit_joint, formula(), config=config)
    pcm, coefficients, labels, speakers, records, owners, conditions = data
    fit_joint(formula(), {"spectral": coefficients}, labels, speakers, specs={"spectral": Spec((3, 17), "complex")},
              layouts={"spectral": "time-frequency"}, fft_sizes={"spectral": 32}, time_frames={"spectral": pcm},
              conditions=conditions, owners=owners, record_ids=records, config=config)
    assert {has_pcm for has_pcm, *_ in seen} == {False, True}
    for has_pcm, plain, (features, frames), (features_again, spectra) in seen:
        assert torch.is_tensor(plain) and torch.is_tensor(features) and torch.is_tensor(features_again)
        assert torch.equal(plain.detach(), features.detach()) and torch.equal(plain.detach(), features_again.detach())
        assert isinstance(frames, list) and isinstance(spectra, dict)
        assert bool(any(frames)) == has_pcm


def test_inputs_with_validity_always_returns_a_pair():
    from phonolab.features import FeatureExtractor, FeatureSpec as Source

    extractor = FeatureExtractor()
    samples = np.sin(np.arange(64) / 3.0)
    specs = {"grid": Source(16, property="amplitude", history=2)}
    anchors = np.arange(20, 40)
    plain = extractor.inputs(samples, 1000, specs, anchors)
    outputs, validity = extractor.inputs_with_validity(samples, 1000, specs, anchors)
    assert isinstance(plain, dict) and set(plain) == set(outputs) == {"grid"}
    np.testing.assert_array_equal(plain["grid"], outputs["grid"])
    assert validity.combined.dtype == bool and validity.combined.shape[0] == len(anchors)
    assert set(validity.sources) == {"grid"}


# --------------------------------------------------------------------------- #
# 2. Dynamic statistics counters.
# --------------------------------------------------------------------------- #

def test_stats_delta_accepts_counters_that_appear_during_the_run():
    prior = {"fft_frames": 10, "cache_bytes": 500, "incremental_max_check_error": 1e-12}
    current = {"fft_frames": 25, "cache_bytes": 900, "incremental_max_check_error": 3e-13,
               "stream_launches": 4, "stream_slot_waits": 0, "pinned_upload_bytes": 4096, "label": "x", "flag": True}
    counters, maxima = stats_delta(prior, current)
    assert counters == {"fft_frames": 15, "stream_launches": 4, "stream_slot_waits": 0, "pinned_upload_bytes": 4096}
    assert maxima == {"incremental_max_check_error": 3e-13}
    # A recreated engine restarts its counters: the new value is the work done since.
    assert stats_delta({"fft_frames": 50}, {"fft_frames": 7})[0] == {"fft_frames": 7}


def test_journal_accumulates_new_counters_and_keeps_maxima(tmp_path):
    with Journal(tmp_path / "j.sqlite3", create=True) as journal:
        journal.initialize({}, "identity", [], {"size": 1})
        journal.commit([], 0, {}, counts={"fft_frames": 3}, maxima={"incremental_max_check_error": 2e-12})
        journal.commit([], 0, {}, counts={"fft_frames": 2, "stream_launches": 5},
                       maxima={"incremental_max_check_error": 1e-12})
        counts = journal.get("counts")
    assert counts["fft_frames"] == 5 and counts["stream_launches"] == 5 and counts["batches"] == 2
    assert counts["incremental_max_check_error"] == 2e-12


def _corpus(tmp_path):
    corpus = tmp_path / "corpus"
    if not corpus.exists():
        assert cli.main(["synth", "--output", str(corpus), "--speakers", "8", "--repeats", "1",
                         "--sample-rate", "8000"]) == 0
    return corpus


FORMULA = ["--windows", "32", "--properties", "amplitude,phase", "--flows", "fast", "--depth", "1",
           "--batch-size", "6"]


def _joint(**options):
    return ["--training-mode", "joint", "--windows", "32", "--flows", "fast", "--properties", "complex",
            "--histories", "2", "--full-spectra-only", "--operators", "abs,abslog,mean", "--depth", "1",
            "--batch-size", "6", "--joint", json.dumps({"steps": 3, "gradient_check": True, **options})]


def _counting_launches(monkeypatch, per_group=7):
    """Counters created by the engine only once work is streamed, as on a GPU."""
    original = research.Experiment.evaluate_group

    def evaluate_group(self, *args, **kwargs):
        stats = self.engine.stats
        for key, step in (("stream_launches", per_group), ("stream_slot_waits", 0), ("pinned_upload_bytes", 1024)):
            stats[key] = stats.get(key, 0) + step
        return original(self, *args, **kwargs)

    monkeypatch.setattr(research.Experiment, "evaluate_group", evaluate_group)


def _discover(corpus, results, *extra, command="discover"):
    source = ["--dataset", str(corpus)] if corpus is not None else []
    return cli.main([command, *source, "--results", str(results), "--device", "cpu", *extra, "--quiet"])


def test_counters_appearing_mid_research_are_journaled_and_resumed(tmp_path, monkeypatch):
    corpus = _corpus(tmp_path)
    results = tmp_path / "run"
    # An existing journal written without the GPU counters ...
    assert _discover(corpus, results, *FORMULA, "--experiments", "6") == 0
    with Journal(results / "research.sqlite3") as journal:
        before = journal.get("counts")
    assert "stream_launches" not in before
    # ... resumed while the counters appear during the run (KeyError before 2.6.2).
    _counting_launches(monkeypatch)
    assert _discover(None, results, "--experiments", "12", "--batch-size", "6", command="resume") == 0
    with Journal(results / "research.sqlite3") as journal:
        counts = journal.get("counts")
        summary = journal.summary()
        profile = journal.get("profile_last_run")
    assert counts["batches"] == before["batches"] + 2
    assert counts["stream_launches"] == 2 * 7 and counts["stream_slot_waits"] == 0
    assert counts["pinned_upload_bytes"] == 2 * 1024
    assert counts["fft_frames"] >= before["fft_frames"]
    assert summary["totals"]["stream_launches"] == 14 and summary["software_errors"]["current"] == 0
    assert profile["spectral"]["stream_launches"] == 14
    # A further resume adds to the stored counters instead of replacing them.
    assert _discover(None, results, "--experiments", "6", "--batch-size", "6", command="resume") == 0
    with Journal(results / "research.sqlite3") as journal:
        assert journal.get("counts")["stream_launches"] == 21


# --------------------------------------------------------------------------- #
# 3. Software errors versus mathematical rejections.
# --------------------------------------------------------------------------- #

def _raise_bug():
    raise ValueError(BUG)


def test_record_failure_separates_defects_from_rejections():
    monitor = SoftwareErrorMonitor(limit=2)
    for error, status in ((FormulaError("domain"), "rejected"), (ConstantFeatures("constant"), "rejected"),
                          (InsufficientData("no negatives"), "insufficient_evidence"),
                          (FloatingPointError("overflow"), "rejected"), (np.linalg.LinAlgError("singular"), "rejected")):
        candidate = {"expression": "x", "signature": "s"}
        assert record_failure(candidate, error, "stage", monitor) == "mathematical"
        assert candidate["status"] == status and candidate["rejection"]["kind"] == "mathematical"
        assert "software_error" not in candidate
    assert issubclass(FormulaError, Rejection) and issubclass(ConstantFeatures, Rejection)
    for error in (ValueError(BUG), KeyError("stream_launches"), TypeError("x"), RuntimeError("y")):
        candidate = {"expression": "abs(x)", "signature": "sig", "finite_index": 4, "score": 1.0}
        try:
            raise error
        except Exception as exc:
            assert record_failure(candidate, exc, "joint_fit", monitor) == "software"
        report = candidate["software_error"]
        assert candidate["status"] == "software_error" and candidate["rejection"] is None and "score" not in candidate
        assert report["stage"] == "joint_fit" and report["formula"] == "abs(x)" and report["finite_index"] == 4
        assert "Traceback" in report["traceback"] and type(error).__name__ in report["traceback"]
        assert report["fingerprint"].startswith(type(error).__name__ + "@test_research_audit.py:")
    with pytest.raises(MemoryError):
        record_failure({}, MemoryError(), "stage", monitor)
    assert monitor.total() == 4 and monitor.systematic() is None  # four distinct defects
    fingerprints = set()
    for number in range(2):  # the same defect, two formulas
        candidate = {"expression": f"f{number}"}
        try:
            _raise_bug()
        except ValueError as exc:
            record_failure(candidate, exc, "joint_fit", monitor)
            fingerprints.add(fingerprint(exc))
    assert len(fingerprints) == 1 and monitor.systematic()[:2] == (fingerprints.pop(), 2)
    with pytest.raises(SystematicSoftwareError, match="--retry-software-errors"):
        monitor.check()


def _break_joint_gradient_checks(monkeypatch):
    """Re-creates the 2.6.1 defect: every joint fit with gradient verification fails internally."""
    def broken(engine, member, rows):
        features, pcm = engine.features(member, rows)  # the 2.6.1 call: a bare tensor here
        return []

    monkeypatch.setattr(end_to_end, "_gradient_checks", broken)


def test_joint_research_without_pcm_frames_verifies_gradients_on_cpu(tmp_path):
    """The research path that failed on the GPU, forced on the CPU with ``direct_pcm: false``."""
    corpus = _corpus(tmp_path)
    results = tmp_path / "joint"
    assert _discover(corpus, results, *_joint(direct_pcm=False), "--experiments", "6") == 0
    with Journal(results / "research.sqlite3") as journal:
        trials = list(journal.trials())
        summary = journal.summary()
    assert summary["software_errors"]["current"] == 0 and "software_error" not in summary["statuses"]
    fitted = [trial for trial in trials if "optimizer" in trial]
    assert fitted
    for trial in fitted:
        assert trial["optimizer"]["gradient_verification"]["passed"]
        assert trial["optimizer"]["steps_run"] > 0
    rejected = [trial for trial in trials if trial["status"] == "rejected" and "optimizer" not in trial]
    assert all(trial["rejection"]["kind"] == "mathematical" for trial in rejected)


def test_systematic_defect_stops_the_research_and_retry_reevaluates(tmp_path, monkeypatch):
    corpus = _corpus(tmp_path)
    results = tmp_path / "stopped"
    _break_joint_gradient_checks(monkeypatch)
    # The CLI reports the stop as a failure (exit code 2), not as a completed research.
    with pytest.raises(SystemExit) as exit_code:
        _discover(corpus, results, *_joint(direct_pcm=False), "--experiments", "6", "--software-error-limit", "1")
    assert exit_code.value.code == 2
    with Journal(results / "research.sqlite3") as journal:
        trials = list(journal.trials())
        summary = journal.summary()
    stopped = summary["software_errors"]["stopped"]
    assert stopped["stage"] == "joint_fit" and BUG in stopped["message"] and stopped["count"] >= 1
    assert stopped["fingerprint"].startswith("ValueError@") and "Traceback" in stopped["traceback"]
    broken = [trial for trial in trials if trial["status"] == "software_error"]
    assert broken and summary["software_errors"]["current"] == len(broken)
    assert summary["totals"]["software_errors"] == len(broken)
    for trial in broken:
        report = trial["software_error"]
        assert trial["error"] == f"ValueError: {BUG}" and trial["rejection"] is None and "score" not in trial
        assert report["stage"] == "joint_fit" and report["formula"] == trial["expression"]
        assert "_gradient_checks" in report["traceback"] or "broken" in report["traceback"]
    # Mathematical rejections of the same run are still rejections, never software errors.
    assert all(trial["rejection"]["kind"] == "mathematical" for trial in trials if trial["status"] == "rejected")
    # The reports were written before stopping: archive and audit name the defect.
    archive = (results / "archive" / "software_errors.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(archive) == len(broken) and BUG in json.loads(archive[0])["software_error"]["traceback"]
    assert "Erori software" in (results / "audit.md").read_text(encoding="utf-8")
    assert "Cercetare oprită" in (results / "audit.md").read_text(encoding="utf-8")

    # After the fix, the affected formulas are evaluated again.
    monkeypatch.undo()
    assert _discover(None, results, "--experiments", "0", "--batch-size", "6", "--retry-software-errors",
                     command="resume") == 0
    with Journal(results / "research.sqlite3") as journal:
        retried = {trial["signature"]: trial for trial in journal.trials()}
        summary = journal.summary()
        history = journal.software_error_history()
    assert summary["software_errors"]["current"] == 0 and summary["software_errors"]["stopped"] is None
    assert summary["totals"]["trials"] == len(trials)  # --experiments 0: only the released formulas
    assert summary["software_errors"]["earlier_stops"] == 1
    assert summary["software_errors"]["retried"] >= len(broken)
    assert {item["signature"] for item in history} >= {trial["signature"] for trial in broken}
    for trial in broken:
        again = retried[trial["signature"]]
        assert again["status"] != "software_error"
        if "optimizer" in again:
            assert again["optimizer"]["gradient_verification"]["passed"]
    assert any("optimizer" in retried[trial["signature"]] for trial in broken)


def test_replay_filter_reevaluates_only_formulas_failed_by_a_defect(tmp_path, monkeypatch):
    corpus = _corpus(tmp_path)
    old = tmp_path / "old"
    original = research.Experiment.model
    calls = []

    def model(self, *args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            _raise_bug()
        return original(self, *args, **kwargs)

    monkeypatch.setattr(research.Experiment, "model", model)
    assert _discover(corpus, old, *FORMULA, "--experiments", "12") == 0
    monkeypatch.undo()
    with Journal(old / "research.sqlite3") as journal:
        failed = [trial for trial in journal.trials() if trial["status"] == "software_error"]
    assert len(failed) == 1 and failed[0]["software_error"]["stage"] == "invariance_fit_validation"
    for name, selection in (("by-status", "software_errors"), ("by-text", f"error:{BUG}")):
        target = tmp_path / name
        assert cli.main(["resume", "--from-results", str(old), "--dataset", str(corpus), "--results", str(target),
                         "--device", "cpu", "--replay-filter", selection, "--experiments", "0", "--quiet"]) == 0
        with Journal(target / "research.sqlite3") as journal:
            trials = list(journal.trials())
            manifest = journal.get("replay_archive")
        assert manifest["filter"] == selection and manifest["stored_structures"] == 1
        assert [trial["prior_signature"] for trial in trials] == [failed[0]["signature"]]
        assert trials[0]["status"] != "software_error" and "score" in trials[0]
    with pytest.raises(SystemExit) as exit_code:
        cli.main(["resume", "--results", str(tmp_path / "x"), "--replay-filter", "all", "--quiet"])
    assert exit_code.value.code == 2


# --------------------------------------------------------------------------- #
# The complete research path on the simulated CUDA device.
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("mode", ["formula", "joint"])
def test_research_on_the_simulated_cuda_device_has_no_software_errors(tmp_path, monkeypatch, mode):
    """discover --device cuda end to end: resident terminals (no PCM frames) and dynamic GPU counters."""
    corpus = _corpus(tmp_path)
    extra = _joint() if mode == "joint" else FORMULA
    outcomes = {}
    for device in ("cpu", "cuda"):
        if device == "cuda":
            cupy = fake_cuda.make_device()
            monkeypatch.setitem(sys.modules, "cupy", cupy)
            real = end_to_end._torch_devices
            monkeypatch.setattr(end_to_end, "_torch_devices", lambda device, gpu_count: real("cpu", 1))
        results = tmp_path / device
        assert cli.main(["discover", "--dataset", str(corpus), "--results", str(results), "--device", device,
                         *extra, "--experiments", "6" if mode == "joint" else "12", "--quiet"]) == 0
        with Journal(results / "research.sqlite3") as journal:
            outcomes[device] = list(journal.trials())
            summary = journal.summary()
        assert summary["software_errors"]["current"] == 0, summary["statuses"]
        assert summary["hardware_last_run"]["device"] == device
    assert sys.modules["cupy"].state["rfft_calls"] > 0
    assert summary["totals"]["stream_launches"] > 0 if mode == "joint" else True
    assert [item["finite_index"] for item in outcomes["cpu"]] == [item["finite_index"] for item in outcomes["cuda"]]
    if mode == "joint":
        # CPU fits from PCM frames (direct RFFT in the graph), the device from resident RFFT terminals:
        # the same formulas are attempted, the fitted values may differ within floating point.
        fitted = [item for item in outcomes["cuda"] if "optimizer" in item]
        assert fitted and all(item["optimizer"]["gradient_verification"]["passed"] for item in fitted)
        # The resident path has no PCM frames: exactly the case of defect 1.
        assert all("windowed_pcm" not in {row["block"] for row in item["optimizer"]["gradient_checks"]}
                   for item in fitted)
    else:
        assert [item["status"] for item in outcomes["cpu"]] == [item["status"] for item in outcomes["cuda"]]
        for left, right in zip(outcomes["cpu"], outcomes["cuda"]):
            if "score" in left:
                assert right["score"] == pytest.approx(left["score"], rel=1e-9, abs=1e-12)


def test_doctor_checks_the_complete_research_path_on_the_simulated_device(monkeypatch):
    from phonolab import doctor

    monkeypatch.setitem(sys.modules, "cupy", fake_cuda.make_device())
    real = end_to_end._torch_devices
    monkeypatch.setattr(end_to_end, "_torch_devices", lambda device, gpu_count: real("cpu", 1))
    result = doctor._research_end_to_end("cuda")
    assert result["passed"], result
    joint = result["runs"]["joint"]
    assert joint["cuda"]["joint_fitted"] > 0 and joint["cuda"]["gradient_verification_passed"]
    assert joint["cuda"]["device_counters"]["stream_launches"] > 0 and joint["cuda"]["hardware"] == "cuda"
    assert result["runs"]["formula"]["cpu_device_agree"]


def test_doctor_research_check_fails_on_a_software_error(monkeypatch):
    from phonolab import doctor

    _break_joint_gradient_checks(monkeypatch)
    result = doctor._research_end_to_end("cpu", runs={"joint": doctor.RESEARCH_RUNS["joint"]})
    assert result["passed"] is False
    assert result["runs"]["joint"]["cpu"]["software_errors"] > 0
    assert BUG in result["runs"]["joint"]["cpu"]["software_error_examples"][0]
