import json
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab import cli
from phonolab.dataset import load_dataset
from phonolab.export import load_model
from phonolab.research import Experiment
from phonolab.state import Journal


def test_cli_research_checkpoint_and_independent_stream(tmp_path, monkeypatch):
    corpus = tmp_path / "foneme"
    results = tmp_path / "research"
    messages = []
    monkeypatch.setattr(cli, "_print", lambda value, file=None: messages.append(value))

    def run(*arguments):
        messages.clear()
        assert cli.main([str(item) for item in arguments]) == 0
        return messages.copy()

    assert run("synth", "--output", corpus, "--speakers", 8, "--repeats", 1)[0]["synthetic"]
    dataset = load_dataset(corpus)
    holdout = dataset.by_split("test")
    assert len({record.speaker for record in holdout}) == 2

    input_splits = []
    predict_splits = []
    original_inputs = Experiment._record_inputs
    original_predict = Experiment.predict

    def checked_inputs(self, record, sources, **kwargs):
        input_splits.append(record.split)
        return original_inputs(self, record, sources, **kwargs)

    def checked_predict(self, model, records):
        predict_splits.append({record.split for record in records})
        return original_predict(self, model, records)

    monkeypatch.setattr(Experiment, "_record_inputs", checked_inputs)
    monkeypatch.setattr(Experiment, "predict", checked_predict)
    common = ("--results", results, "--device", "cpu")
    # The simple frequency coordinates come from the synthetic fixture's known ratio.
    first = run("discover", *common, "--dataset", corpus, "--experiments", 3, "--batch-size", 2,
                "--windows", 32, "--flows", "fast", "--properties", "amplitude", "--scalars-only",
                "--bin-stride", 32, "--frequencies", "500,1500", "--constant-grid", "1:1:1",
                "--operators", "div", "--depth", 1, "--max-components", 2, "--max-nodes", 3,
                "--quiet")[0]
    assert first["coverage"]["cursor"] == first["coverage"]["attempted"] == 3
    assert first["coverage"]["size"] == 20
    assert first["coverage"]["unattempted"] == 17
    assert not (results / "independent.json").exists()
    journal_path = results / "research.sqlite3"
    with Journal(journal_path) as journal:
        initial = [item["signature"] for item in journal.trials()]
        assert journal.get("holdout_lock") is None

    final = run("resume", *common, "--experiments", 20, "--batch-size", 7, "--quiet")[0]
    assert final["coverage"]["cursor"] == final["coverage"]["attempted"] == final["coverage"]["size"] == 20
    assert final["coverage"]["unattempted"] == 0
    assert final["coverage"]["attempted_percent"] == 100
    assert final["coverage"]["evaluated"] < final["coverage"]["attempted"]
    assert final["coverage"]["evaluated_percent"] == 5 * final["coverage"]["evaluated"]
    assert set(input_splits) == {"train", "val"}
    assert not predict_splits
    with Journal(journal_path) as journal:
        trials = list(journal.trials())
        assert [item["finite_index"] for item in trials] == list(range(20))
        assert [item["signature"] for item in trials[:3]] == initial
        assert len({item["signature"] for item in trials}) == 20
        # div(x, 1) is proven bit-identical to x: recorded, pointing to an earlier index, never scored.
        equivalents = [item for item in trials if item["status"] == "proven_equivalent"]
        assert equivalents and all("model" not in item for item in equivalents)
        assert all(int(item["equivalent_finite_index"]) < int(item["finite_index"]) for item in equivalents)
        assert journal.get("holdout_lock") is None
    ratio_candidates = [item for item in trials if item["ast"]["op"] == "div"
                        and {source["hz"] for source in item.get("dependencies", {}).values()} == {500, 1500}]
    assert len(ratio_candidates) == 2
    assert all("model" in item for item in ratio_candidates)

    calibrated = run("calibrate", *common, "--permutations", 5, "--all-formulas")[0]
    assert calibrated["reference_split"] == "val"
    assert calibrated["selected_signature"] in calibrated["p_by_signature"]
    assert predict_splits and all(splits == {"val"} for splits in predict_splits)
    with Journal(journal_path) as journal:
        assert journal.get("holdout_lock") is None

    predict_splits.clear()
    tested = run("test", *common)[0]
    assert tested["synthetic_only"]
    assert 0 <= tested["record_f1"] <= 1
    assert predict_splits and all(splits == {"test"} for splits in predict_splits)
    independent = json.loads((results / "independent.json").read_text(encoding="utf-8"))
    assert independent["precision"] == "float64"
    with Journal(journal_path) as journal:
        lock = journal.get("holdout_lock")
        assert lock["signature"] == independent["signature"]

    artifact = tmp_path / "recognizer.json"
    with pytest.raises(SystemExit) as unqualified:
        run("export", "--results", results, "--format", "json", "--output", artifact)
    assert unqualified.value.code == 2
    assert not artifact.exists()
    exported = run("export", "--results", results, "--format", "json", "--output", artifact, "--experimental")[0]
    assert exported["mode"] == "experimental"
    assert Path(exported["output"]) == artifact
    assert exported["signature"] == lock["signature"]
    model = load_model(artifact)
    sample = holdout[0]
    audio = sample.load()
    batch = model.predict_scores(audio.samples, audio.sample_rate)
    streamed = run("stream", "--model", artifact, "--wav", sample.path, "--chunk", 127)
    metric = streamed.pop()["metrics"]
    assert metric["evaluations"] == len(batch) == len(streamed)
    assert metric["lookahead_samples"] == 0
    assert {label for frame in streamed for label in frame["scores"]} == set(dataset.labels)
    times = [frame["sample"] for frame in streamed]
    assert times == model.anchors(audio.frames, audio.sample_rate).tolist()
    assert streamed[0]["status"] == "INSUFFICIENT_HISTORY"
    streamed_scores = np.asarray([[frame["scores"][label] for label in model.classifier.labels]
                                  for frame in streamed], dtype=float)
    np.testing.assert_allclose(streamed_scores, batch, atol=1e-12, rtol=0)

    with pytest.raises(SystemExit) as rejection:
        run("test", *common, "--signature", next(item["signature"] for item in ratio_candidates
                                                   if item["signature"] != lock["signature"]))
    assert rejection.value.code == 2

    def replace_one_sample(record):
        source = record.load()
        changed = source.pcm.copy()
        changed[0] += 1
        wavfile.write(record.path, source.sample_rate, changed)

    replace_one_sample(sample)
    test_only_change = run("resume", *common, "--experiments", 1, "--quiet")[0]
    assert test_only_change["coverage"] == final["coverage"]
    with pytest.raises(SystemExit) as changed_holdout:
        run("test", *common)
    assert changed_holdout.value.code == 2

    replace_one_sample(dataset.by_split("val")[0])
    with pytest.raises(SystemExit) as changed_validation:
        run("resume", *common, "--experiments", 1, "--quiet")
    assert changed_validation.value.code == 2
    with Journal(journal_path) as journal:
        assert journal.get("cursor") == 20
        assert journal.get("holdout_lock") == lock
    assert json.loads((results / "independent.json").read_text(encoding="utf-8")) == independent


def test_replay_fits_new_unicode_inventory(tmp_path):
    old_data, extended_data = tmp_path / "old-data", tmp_path / "new-data"
    old, extended = tmp_path / "old-run", tmp_path / "new-run"
    base = ("t͡ʃ", "ŋ")
    enlarged = (*base, "ɾ̃")
    for destination, labels in ((old_data, base), (extended_data, enlarged)):
        assert cli.main(["synth", "--output", str(destination), "--speakers", "8",
                         "--repeats", "1", "--sample-rate", "8000", "--labels", ",".join(labels)]) == 0
    assert cli.main(["discover", "--dataset", str(old_data), "--results", str(old), "--device", "cpu",
                     "--windows", "32", "--properties", "amplitude", "--flows", "fast", "--full-spectra-only",
                     "--depth", "0", "--constant-grid", "0:0:1", "--experiments", "2", "--quiet"]) == 0
    assert cli.main(["resume", "--from-results", str(old), "--dataset", str(extended_data),
                     "--results", str(extended), "--device", "cpu", "--experiments", "2", "--quiet"]) == 0
    with Journal(old / "research.sqlite3") as original, Journal(extended / "research.sqlite3") as new:
        assert set(original.get("provenance")["declared_vocabulary"]) == set(base)
        assert set(new.get("provenance")["declared_vocabulary"]) == set(enlarged)
        assert original.get("holdout_lock") is new.get("holdout_lock") is None
        assert new.summary()["modes"] == {"revalidated_structure": 2}
        fitted = [row for row in new.trials() if "model" in row]
        assert len(fitted) == 1
        assert set(fitted[0]["model"]["classifier"]["labels"]) == set(enlarged)
        assert len(fitted[0]["validation"]["pairwise"]) == 6
        assert fitted[0]["prior_signature"] == fitted[0]["signature"]


@pytest.mark.parametrize("classes", [40, 100, 200])
def test_gradient_and_recognizer_sizes_from_classes(classes):
    from phonolab.optimize import fit_model
    from phonolab.recognize import DecisionRule

    vocabulary = tuple(f"ʃ{i}͡ɾ" for i in range(classes))
    coordinate = np.linspace(-1.0, 1.0, classes)
    data = np.column_stack((coordinate, coordinate ** 2))
    values = np.concatenate((data, data + 0.0001))
    model = fit_model(values, vocabulary * 2, ["s1"] * classes + ["s2"] * classes,
                      classes=vocabulary, max_iter=3)
    assert model.weights.shape == (2, classes)
    runtime = DecisionRule.from_dict(model.to_dict())
    scores = runtime.predict_scores(values)
    assert scores.shape == (2 * classes, classes)
    assert runtime.labels == vocabulary
    assert len(runtime.decide_status(scores)[1]) == len(values)


def test_long_formula_on_short_clips_cannot_learn_padding(tmp_path):
    corpus, results = tmp_path / "short", tmp_path / "audit"
    assert cli.main(["synth", "--output", str(corpus), "--speakers", "8", "--sample-rate", "2000",
                     "--labels", "ɟ,ŋ", "--repeats", "1"]) == 0
    assert cli.main(["discover", "--dataset", str(corpus), "--results", str(results), "--device", "cpu",
                     "--windows", "4096", "--properties", "amplitude", "--flows", "fast",
                     "--full-spectra-only", "--analysis-hop", "1", "--depth", "0",
                     "--constant-grid", "0:0:1", "--experiments", "2", "--quiet"]) == 0
    with Journal(results / "research.sqlite3") as journal:
        summary = journal.summary()
        statuses = summary["statuses"]
        assert statuses == {"insufficient_evidence": 1, "rejected": 1}
        counts = summary["profile_last_run"]["temporal_counts"]
        assert counts["requested"] > 0
        assert counts["eligible"] == counts["formula_window_evaluations"] == 0
        assert journal.best() is None


def test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial(tmp_path):
    corpus, results = tmp_path / "noise", tmp_path / "research"
    wav = corpus / "wav"
    wav.mkdir(parents=True)
    seed = np.random.default_rng(907)
    rows = []
    labels = ("ŋ", "ʃ", "t͡s")
    for speaker in range(12):
        split = "train" if speaker < 6 else "val" if speaker < 10 else "test"
        for label in labels:
            path = f"{len(rows)}.wav"
            pcm = np.round(seed.normal(0.0, 0.04, 600) * 32767).astype(np.int16)
            wavfile.write(wav / path, 8000, pcm)
            rows.append(f"{path}|voice-{speaker}|{label}||generated-control|{split}")
    header = "file|speaker|phoneme|emotion|condition|split\n"
    transcript = corpus / "transcript.txt"
    transcript.write_text(header + "\n".join(rows) + "\n", encoding="utf-8")
    initial_order = load_dataset(corpus)
    transcript.write_text(header + "\n".join(reversed(rows)) + "\n", encoding="utf-8")
    assert load_dataset(corpus).fingerprint == initial_order.fingerprint
    assert cli.main(["discover", "--dataset", str(corpus), "--results", str(results), "--device", "cpu",
                     "--windows", "32", "--properties", "amplitude", "--flows", "fast",
                     "--analysis-ms", "5", "--bin-stride", "8", "--depth", "0", "--experiments", "7", "--quiet"]) == 0
    with Journal(results / "research.sqlite3") as journal:
        summary = journal.summary()
        assert summary["totals"]["scored"] >= 1
        assert set(summary["statuses"]).isdisjoint({"independently_validated", "experimental_invariant"})
        assert journal.best(production=True) is None


def test_pipeline_autotuner_returns_measured_bounds():
    from phonolab.tuning import tune_pipeline

    result = tune_pipeline("cpu", size=32, max_memory=8 * 1024**2)
    assert result["scope"] == "spectral_observables_and_grouped_AST"
    fastest = max(result["measurements"], key=lambda row: row["candidate_window_evaluations_per_second"])
    assert result["recommended"] == {key: fastest[key] for key in ("anchor_rows", "formulas")}
    assert all(row["profile_seconds"] > 0 for row in result["measurements"])


def test_joint_research_fits_formulas_of_one_terminal_set_together(tmp_path):
    """Grouped joint fits (one extraction, shared RFFT) record exactly what one-by-one fits record."""
    corpus = tmp_path / "corpus"
    assert cli.main(["synth", "--output", str(corpus), "--speakers", "8", "--repeats", "1",
                     "--sample-rate", "8000"]) == 0
    outcomes = {}
    for group_size in (0, 1):
        results = tmp_path / f"group-{group_size}"
        joint = json.dumps({"steps": 4, "gradient_check": False, "group_size": group_size})
        assert cli.main(["discover", "--dataset", str(corpus), "--results", str(results), "--device", "cpu",
                         "--training-mode", "joint", "--windows", "32", "--flows", "fast", "--properties", "complex",
                         "--histories", "2", "--full-spectra-only", "--operators", "abs,abslog,mean", "--depth", "1",
                         "--experiments", "13", "--batch-size", "13", "--joint", joint, "--quiet"]) == 0
        with Journal(results / "research.sqlite3") as journal:
            trials = list(journal.trials())
        # The finite domain is still enumerated completely and in order.
        assert [item["finite_index"] for item in trials] == list(range(13))
        outcomes[group_size] = {item["finite_index"]: item for item in trials}
    fitted = [index for index, item in outcomes[0].items() if (item.get("optimizer") or {}).get("loss") is not None]
    assert len(fitted) >= 3
    assert {outcomes[0][index]["optimizer"]["shared_training"]["group_formulas"] for index in fitted} == {len(fitted)}
    assert {outcomes[1][index]["optimizer"]["shared_training"]["group_formulas"] for index in fitted} == {1}
    for index, grouped in outcomes[0].items():
        single = outcomes[1][index]
        assert grouped["status"] == single["status"]
        if index in fitted:
            assert grouped["optimizer"]["loss"] == pytest.approx(single["optimizer"]["loss"], rel=1e-10)
            assert grouped["score"] == pytest.approx(single["score"], rel=1e-9, abs=1e-12)


def _noise_corpus(corpus, seed=911):
    wav = corpus / "wav"
    wav.mkdir(parents=True)
    rng = np.random.default_rng(seed)
    rows = []
    for speaker in range(12):
        split = "train" if speaker < 6 else "val" if speaker < 10 else "test"
        for label in ("ŋ", "ʃ", "t͡s"):
            path = f"{len(rows)}.wav"
            wavfile.write(wav / path, 8000, np.round(rng.normal(0.0, 0.04, 600) * 32767).astype(np.int16))
            rows.append(f"{path}|voice-{speaker}|{label}||generated-control|{split}")
    (corpus / "transcript.txt").write_text("file|speaker|phoneme|emotion|condition|split\n" + "\n".join(rows) + "\n",
                                           encoding="utf-8")


def test_invariance_is_verified_before_the_classifier_and_can_gate_formulas(tmp_path):
    corpus, synthetic = tmp_path / "noise", tmp_path / "synthetic"
    _noise_corpus(corpus)
    # Ten TRAIN speakers: with few recordings the recording-level permutation test cannot reach 0.05.
    assert cli.main(["synth", "--output", str(synthetic), "--speakers", "16", "--repeats", "2",
                     "--sample-rate", "8000"]) == 0
    common = ["--device", "cpu", "--windows", "32", "--properties", "amplitude", "--flows", "fast",
              "--analysis-ms", "5", "--bin-stride", "8", "--depth", "0", "--experiments", "7", "--quiet"]
    reports = {}
    for name, dataset, gate in (("noise-open", corpus, []), ("noise-gated", corpus, ["--invariance-gate"]),
                                ("synthetic-gated", synthetic, ["--invariance-gate"])):
        results = tmp_path / name
        assert cli.main(["discover", "--dataset", str(dataset), "--results", str(results), *common, *gate]) == 0
        with Journal(results / "research.sqlite3") as journal:
            reports[name] = list(journal.trials())
    open_trials = [item for item in reports["noise-open"] if "invariance" in item]
    assert open_trials and all(item["invariance"]["status"] == "evaluated" for item in open_trials)
    assert not any(item["invariance"]["verified"] for item in open_trials)
    gated = [item for item in reports["noise-gated"] if "invariance" in item]
    assert gated and all(item["status"] == "rejected" and "model" not in item for item in gated)
    assert all("fără clasificator" in item["error"] for item in gated)
    passed = [item for item in reports["synthetic-gated"] if (item.get("invariance") or {}).get("verified")]
    assert passed and all("model" in item for item in passed)


def test_command_line_mappings_survive_powershell_quote_stripping(tmp_path):
    from phonolab.textmap import parse_mapping

    expected = {"steps": 80, "gradient_check": False, "objective": {"worst_pair": 0.3}, "optimizer": "adamw",
                "checkpoint_dir": "runs/train/joint-ckpt", "compare": ["adam", "sgd"], "seed": None}
    strict = json.dumps(expected)
    assert parse_mapping(strict) == expected
    # What Windows PowerShell 5.1 passes to python for '{"steps":80,...}'.
    assert parse_mapping(strict.replace('"', "")) == expected
    stored = tmp_path / "joint.json"
    stored.write_text(json.dumps({"checkpoint_dir": "C:\\\\runs\\\\ckpt"}), encoding="utf-8")
    assert parse_mapping(f"@{stored}") == {"checkpoint_dir": "C:\\\\runs\\\\ckpt"}
    with pytest.raises(ValueError):
        parse_mapping("[1, 2]")
