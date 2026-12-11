"""L14 (EN-02): injective identity of the numeric selectors of the spectral terminals.

Before L14 a selector in Hz was named ``hz{hz:g}`` (six significant digits) and ``ResearchConfig.domain_inputs``
stored the terminals by ``sources[source.name] = source``: 1000.4999 Hz and 1000.5001 Hz -- two selectors the
configuration accepts, which choose the FFT bins 1000 and 1001 with a 1 Hz spectral step -- were both
``hz1000.5``, and the second replaced the first before the grammar was enumerated. No formula could use both.

Checked here, on synthetic signals only:

* names are injective (the float is read back exactly) and the unambiguous names keep their former text;
* both selectors stay reachable in one formula, each gives the value it gives when evaluated alone, in both
  orders of the configuration -- on a signal (1000 Hz and 1001 Hz tones) where a replacement is observable;
* two requested frequencies that legitimately fall into one FFT bin (10 Hz step) measure the same values while
  keeping two distinct identities;
* saved artefacts: a configuration, a model file and a research journal written with the former names reload
  with the same results; a journal whose selectors already collided is refused on resume and its ambiguous
  formulas are reported (never guessed) when it is re-evaluated in a new journal.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from phonolab import cli, research
from phonolab.ast import Node, evaluate, leaf
from phonolab.config import ResearchConfig
from phonolab.enumerate import FormulaSpace
from phonolab.features import FeatureExtractor, FeatureSpec
from phonolab.recognize import RecognizerModel
from phonolab.state import Journal

RATE, N = 16000, 16000
A, B = 1000.4999, 1000.5001


def _spec(hz, size=N):
    return FeatureSpec(size, "rectangular", "fast", "amplitude", None, 0, 1, 0, hz)


def _config(frequencies, size=N, rate=RATE):
    return ResearchConfig(sizes=(size,), windows=("rectangular",), flows=("fast",), properties=("amplitude",),
                          frequencies=tuple(frequencies), include_vectors=False, bin_stride=size + 1, constants=(),
                          operators=("sub",), depth=1, sample_rate=rate)


def _signal():
    """1000 Hz (amplitude 0.5) and 1001 Hz (0.2), 2 s at 16 kHz: whole cycles in every 1 s rectangular window."""
    t = np.arange(2 * RATE) / RATE
    return 0.5 * np.cos(2 * np.pi * 1000 * t) + 0.2 * np.cos(2 * np.pi * 1001 * t)


ANCHORS = np.array([N - 1, N + 7999, 2 * N - 1])


def _alone(hz, size=N):
    """The selector evaluated alone, under a neutral label (independent of any terminal name)."""
    return FeatureExtractor().inputs(_signal(), RATE, {"alone": _spec(hz, size)}, ANCHORS)["alone"]


def _expected_bin(hz, size):
    """Nearest bin of the grid k * rate / size, enumerated independently."""
    return min(range(size // 2 + 1), key=lambda k: (abs(k * RATE / size - hz), k))


# --------------------------------------------------------------------------- #
# Names
# --------------------------------------------------------------------------- #

def test_en02_names_are_injective_and_unambiguous_names_are_unchanged():
    assert _spec(A).name != _spec(B).name
    # every former name that was already unambiguous keeps its exact text
    for hz in (1000.0, 1500.0, 1000.5, 0.1, 440.25, 1e-07, 123456.0, 8000.0):
        assert f"hz{hz:g}" in _spec(hz).name
    for spec in (FeatureSpec(32, bin=3), FeatureSpec(32)):
        assert ".b3." in spec.name or ".all." in spec.name
    assert _spec(A).name.split(".hz")[1].startswith("1000.4999") and _spec(B).name.split(".hz")[1].startswith("1000.5001")
    # the text of the selector reads back as exactly the requested float
    rng = np.random.default_rng(14)
    values = np.concatenate([rng.uniform(0, 24000, 4000), 1000.5 + rng.integers(-50, 50, 2000) * 1e-4,
                             np.nextafter(1000.5, [0.0, 2000.0])])
    names = {}
    for value in values:
        name = _spec(float(value), 32).name
        token = name.split(".hz", 1)[1].rsplit(".l0.h1.c0", 1)[0]
        assert float(token) == float(value)
        names.setdefault(name, set()).add(float(value))
    assert all(len(found) == 1 for found in names.values())
    # a NumPy scalar selector has the same identity as the Python float
    assert FeatureSpec(32, hz=np.float64(A)).name == FeatureSpec(32, hz=A).name


# --------------------------------------------------------------------------- #
# Configuration -> terminals -> formula inputs
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("order", [(A, B), (B, A)])
def test_en02_domain_keeps_both_selectors_in_both_orders(order):
    sources, specs, terminals = _config(order).domain_inputs()
    selectors = {name: source.hz for name, source in sources.items() if source.hz is not None}
    assert selectors == {_spec(A).name: A, _spec(B).name: B}
    assert [source.hz for source in sources.values() if source.hz is not None] == list(order)
    assert {str(node) for node in terminals} >= set(selectors)
    space = FormulaSpace(terminals, ("sub",), 1, specs=specs)
    formulas = {str(space.unrank(index)) for index in range(space.size)}
    assert f"sub({_spec(A).name}, {_spec(B).name})" in formulas or f"sub({_spec(B).name}, {_spec(A).name})" in formulas


@pytest.mark.parametrize("order", [(A, B), (B, A)])
def test_en02_formula_uses_both_selectors_each_as_when_evaluated_alone(order):
    assert (_expected_bin(A, N), _expected_bin(B, N)) == (1000, 1001)
    alone = {hz: _alone(hz) for hz in (A, B)}
    # rectangular window, whole cycles: |X[k]| = amplitude * N / 2 exactly at the tone bins
    np.testing.assert_allclose(alone[A], 0.5 * N / 2, rtol=1e-9)
    np.testing.assert_allclose(alone[B], 0.2 * N / 2, rtol=1e-9)
    sources, _, _ = _config(order).domain_inputs()
    formula = Node("sub", (leaf(_spec(A).name), leaf(_spec(B).name)))
    needed = {name: sources[name] for name in formula.inputs()}
    assert len(needed) == 2
    inputs = FeatureExtractor().inputs(_signal(), RATE, needed, ANCHORS)
    np.testing.assert_allclose(evaluate(formula, inputs), alone[A] - alone[B], rtol=1e-12)
    np.testing.assert_allclose(evaluate(formula, inputs), 2400.0, rtol=1e-9)
    for hz in (A, B):
        name = _spec(hz).name
        assert sources[name].hz == hz
        np.testing.assert_array_equal(inputs[name], alone[hz])


def test_en02_same_fft_bin_gives_equal_values_with_distinct_identities():
    """10 Hz spectral step: both frequencies are nearest to bin 100. Equal measurements are legitimate here and
    do not mean the identities were merged."""
    size = 1600
    assert _expected_bin(A, size) == _expected_bin(B, size) == 100
    sources, _, terminals = _config((A, B), size).domain_inputs()
    names = [name for name, source in sources.items() if source.hz is not None]
    assert names == [_spec(A, size).name, _spec(B, size).name] and names[0] != names[1]
    assert [sources[name].hz for name in names] == [A, B]
    inputs = FeatureExtractor().inputs(_signal(), RATE, {name: sources[name] for name in names}, ANCHORS)
    np.testing.assert_array_equal(inputs[names[0]], inputs[names[1]])
    np.testing.assert_array_equal(inputs[names[0]], _alone(A, size))
    formula = Node("sub", (leaf(names[0]), leaf(names[1])))
    np.testing.assert_array_equal(evaluate(formula, inputs), np.zeros(len(ANCHORS)))


def test_en02_saved_configuration_reloads_with_the_same_terminals():
    for frequencies in ((1000.0, 1500.0), (A, B), (B, A)):
        config = _config(frequencies)
        before = config.domain_inputs()[0]
        again = ResearchConfig.from_saved(json.loads(json.dumps(config.to_dict()))).domain_inputs()[0]
        assert list(before) == list(again) and before == again


# --------------------------------------------------------------------------- #
# Saved model: the source keeps the exact selector, the key is only a label
# --------------------------------------------------------------------------- #

def _legacy_model(journal_dir):
    with Journal(journal_dir / "research.sqlite3") as journal:
        trials = [trial for trial in journal.trials() if "model" in trial and ".hz" in trial["expression"]]
    assert trials
    return trials[0]["model"]


# --------------------------------------------------------------------------- #
# Research journals
# --------------------------------------------------------------------------- #

SEARCH = ["--windows", "32", "--properties", "amplitude", "--flows", "fast", "--depth", "1", "--batch-size", "6",
          "--scalars-only"]


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    root = tmp_path_factory.mktemp("l14") / "corpus"
    assert cli.main(["synth", "--output", str(root), "--speakers", "8", "--repeats", "1", "--sample-rate", "8000"]) == 0
    return root


def _cli(*arguments):
    try:
        return cli.main([*arguments, "--device", "cpu", "--quiet"])
    except SystemExit as stop:
        return stop.code


def _discover(corpus, results, frequencies, experiments=30):
    return _cli("discover", "--dataset", str(corpus), "--results", str(results), *SEARCH, "--frequencies",
                frequencies, "--experiments", str(experiments))


def _trials(results):
    with Journal(results / "research.sqlite3") as journal:
        return list(journal.trials()), journal.summary()


def _legacy_domain_inputs(self, identity=None):
    """The terminal construction before L14 (verbatim, with the ``hz{hz:g}`` names): the second selector with a
    name replaces the first. Used only to write a journal as the code before L14 wrote it."""
    from itertools import product

    from phonolab.ast import constant, parameter

    def name(source):
        if source.hz is None:
            return source.name
        return source.name.replace(".hz" + source.name.split(".hz", 1)[1].split(".l", 1)[0], f".hz{source.hz:g}")

    groups = list(product(self.sizes, self.windows, self.flows, self.properties, self.lags, self.histories,
                          self.channels))
    sources = {}
    for bin_id in (() if self.full_spectra_only else range(0, max(self.sizes) // 2 + 1, self.bin_stride)):
        for size, window, flow, prop, lag, history, channel in groups:
            if bin_id <= size // 2:
                source = FeatureSpec(size, window, flow, prop, bin_id, lag, history, channel)
                sources[name(source)] = source
    if self.include_vectors or self.frequencies:
        coordinates = ((None,) if self.include_vectors else ()) + tuple(self.frequencies)
        for size, window, flow, prop, lag, history, channel in groups:
            for hz in coordinates:
                source = FeatureSpec(size, window, flow, prop, None, lag, history, channel, hz)
                sources[name(source)] = source
    specs = {key: source.type_spec(self.sample_rate or 16000, self.fast_hop, self.slow_ms)
             for key, source in sources.items()}
    terminals = [leaf(key) for key in sources]
    terminals.extend(constant(value) for value in dict.fromkeys(self.constants))
    terminals.extend(parameter(index) for index in range(self.parameters))
    return sources, specs, terminals


def test_en02_new_journal_records_identity_and_both_selectors(corpus, tmp_path):
    results = tmp_path / "both"
    assert _discover(corpus, results, f"{A},{B}") == 0
    trials, summary = _trials(results)
    assert summary["domain"].get("terminal_identity") == 2
    assert summary["domain"]["spectral_terminals"] == 17 + 2
    used = {name for trial in trials for name in Node.from_dict(trial["ast"]).inputs() if ".hz" in name}
    assert used == {FeatureSpec(32, "rectangular", "fast", "amplitude", hz=hz).name for hz in (A, B)}
    # both selectors fall into bin 4 (250 Hz step): same measurements, two identities, two journal rows
    by_name = {next(iter(Node.from_dict(trial["ast"]).inputs())): trial for trial in trials
               if trial["ast"]["op"] == "input" and ".hz" in trial["ast"]["value"]}
    assert len(by_name) == 2
    assert len({trial["signature"] for trial in by_name.values()}) == 2
    assert {trial["model"]["sources"][name]["hz"] for name, trial in by_name.items()} == {A, B}
    assert _cli("resume", "--results", str(results), "--experiments", "6", "--batch-size", "6") == 0
    again, summary = _trials(results)
    assert summary["domain"].get("terminal_identity") == 2 and len(again) == len(trials) + 6


def test_en02_former_unambiguous_journal_keeps_its_results(corpus, tmp_path, monkeypatch):
    old = tmp_path / "former"
    # written as before L14: identity version 1 (names hz{hz:g}, no version in the domain)
    monkeypatch.setattr(research, "TERMINAL_IDENTITY", 1, raising=False)
    assert _discover(corpus, old, f"{A}") == 0
    monkeypatch.undo()
    trials, summary = _trials(old)
    assert "terminal_identity" not in summary["domain"]
    former = [trial for trial in trials if ".hz1000.5." in trial["expression"]]
    assert former and all(".hz1000.4999." not in trial["expression"] for trial in trials)
    # resume: same names, same domain, earlier trials untouched
    assert _cli("resume", "--results", str(old), "--experiments", "6", "--batch-size", "6") == 0
    resumed, summary = _trials(old)
    assert resumed[:len(trials)] == trials and len(resumed) == len(trials) + 6
    assert "terminal_identity" not in summary["domain"]
    # re-evaluated in a new journal: the selector gets its injective name, every scored result is the same
    target = tmp_path / "replayed"
    assert _cli("resume", "--from-results", str(old), "--dataset", str(corpus), "--results", str(target),
                "--replay-filter", "all", "--experiments", "0") == 0
    replayed, summary = _trials(target)
    assert summary["domain"]["terminal_identity"] == 2
    assert summary["replay_archive"].get("terminal_identity_ambiguities") is None
    previous = {trial["signature"]: trial for trial in resumed}
    scored = [trial for trial in replayed if previous[trial["prior_signature"]].get("score") is not None]
    assert {trial["prior_signature"] for trial in scored} == {
        trial["signature"] for trial in resumed if trial.get("score") is not None}
    for trial in scored:
        assert trial["score"] == previous[trial["prior_signature"]]["score"]
    renamed = [trial for trial in replayed if ".hz" in trial["expression"]]
    assert renamed and all(".hz1000.4999." in trial["expression"] for trial in renamed)
    assert all(previous[trial["prior_signature"]]["expression"] != trial["expression"] for trial in renamed)
    # its saved model: the key is the former name, the source the exact selector; reloading keeps the result
    model = RecognizerModel.from_dict(json.loads(json.dumps(_legacy_model(old))))
    (key, source), = model.sources.items()
    assert ".hz1000.5." in key and source.hz == A
    renamed_model = RecognizerModel.from_dict(json.loads(json.dumps({
        **model.to_dict(), "expression": {"op": "input", "value": source.name}, "sources": {source.name: source.to_dict()}})))
    t = np.arange(8000) / 8000
    signal = 0.4 * np.cos(2 * np.pi * 1000 * t) + 0.01 * np.random.default_rng(1).standard_normal(8000)
    anchors = np.arange(100, 8000, 97)
    scores = []
    for item in (model, renamed_model):
        inputs = FeatureExtractor(fast_hop=item.fast_hop, slow_ms=item.slow_ms).inputs(signal, 8000, item.sources, anchors)
        scores.append(item.score_inputs(inputs, len(anchors), sample_rate=8000))
    np.testing.assert_array_equal(scores[0], scores[1])


def test_en02_former_colliding_journal_is_refused_and_reported(corpus, tmp_path, monkeypatch, capsys):
    old = tmp_path / "collided"
    # written as before L14, with the silent replacement
    monkeypatch.setattr(research, "TERMINAL_IDENTITY", 1, raising=False)
    monkeypatch.setattr(ResearchConfig, "domain_inputs", _legacy_domain_inputs)
    assert _discover(corpus, old, f"{A},{B}") == 0
    monkeypatch.undo()
    trials, summary = _trials(old)
    assert summary["domain"]["spectral_terminals"] == 17 + 1          # one selector was lost
    ambiguous = [trial for trial in trials if ".hz1000.5." in trial["expression"]]
    assert ambiguous
    capsys.readouterr()
    # resuming would continue a domain in which 1000.4999 Hz is unreachable: refused, the journal untouched
    assert _cli("resume", "--results", str(old), "--experiments", "6", "--batch-size", "6") == 2
    message = capsys.readouterr().err
    assert "1000.4999" in message and "1000.5001" in message and "hz1000.5" in message
    assert _trials(old)[0] == trials
    # re-evaluation in a new journal: the unambiguous formulas are kept, the ambiguous ones reported
    target = tmp_path / "replayed"
    assert _cli("resume", "--from-results", str(old), "--dataset", str(corpus), "--results", str(target),
                "--replay-filter", "all", "--experiments", "0") == 0
    replayed, summary = _trials(target)
    report = summary["replay_archive"]["terminal_identity_ambiguities"]
    (name, candidates), = report["names"].items()
    assert ".hz1000.5." in name and sorted(item["hz"] for item in candidates) == [A, B]
    assert report["structures_not_stored"] == {name: len(ambiguous)}
    assert len(replayed) == len(trials) - len(ambiguous)
    assert not [trial for trial in replayed if ".hz" in trial["expression"]]
