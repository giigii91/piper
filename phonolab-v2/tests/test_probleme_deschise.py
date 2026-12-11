"""Problems found during the remediation, outside the 156 audited IDs (PROGRES_REMEDIERE.md, N-5 ...).

An open problem gets a regression case marked ``xfail(strict=True)``: it states the expected behaviour, fails on the
current code, and turns into an error (XPASS) as soon as the behaviour changes, so the registry has to be updated
together with the fix. Once the problem is fixed, the marker is removed and the same assertions run as a normal test.
The controls next to it pass and must keep passing.

* N-5, fixed in L08b: an unconfirmed acoustic candidate no longer decides NOT_INDEPENDENT (same assertions as the
  case registered before the fix; the ``xfail`` marker was removed).
"""

from __future__ import annotations

import json

import pytest

from phonolab.dataset_audit import audit_dataset
from test_remediere_l08 import _voice, write_corpus

#: Two synthetic voices with no sample in common (different fundamental and noise seed), taken from the L08 stress
#: population (f0 = 90 + 2.3 i Hz, seed i, 0.8 s): voice 94 was used before, voice 100 is in TEST.
USED, NEW = _voice(0.8, 90 + 2.3 * 94, seed=94), _voice(0.8, 90 + 2.3 * 100, seed=100)


@pytest.fixture
def previous(tmp_path):
    corpus = write_corpus(tmp_path / "used", [("u094.wav", USED, "u94", "clips/u94.mp3", "train")])
    audit_dataset(corpus, tmp_path / "used-audit")
    return tmp_path / "used-audit"


def _previous_use(tmp_path, previous, audio):
    corpus = write_corpus(tmp_path / "new", [("t100.wav", audio, "t100", "clips/t100.mp3", "test")])
    audit_dataset(corpus, tmp_path / "new-audit", previous=[previous], independence_scope="test")
    return json.loads((tmp_path / "new-audit" / "dataset-audit.json").read_text(encoding="utf-8"))["previous_use"]


def test_unconfirmed_acoustic_candidate_does_not_decide_not_independent(tmp_path, previous):
    result = _previous_use(tmp_path, previous, NEW)
    levels = result["comparisons"][0]["levels"]
    assert levels["pcm"]["state"] == "INDEPENDENT"                       # no exact copy
    assert levels["content"]["examples"]                                 # the candidate stays reported, with positions
    assert levels["content"]["state"] != "NOT_INDEPENDENT"               # but it is not proof of reuse
    assert result["state"] != "NOT_INDEPENDENT"


def test_exact_pcm_copy_is_its_own_evidence(tmp_path, previous):
    """Control: an exact copy is proved by the PCM level, independently of the acoustic comparison."""
    result = _previous_use(tmp_path, previous, USED)
    levels = result["comparisons"][0]["levels"]
    assert levels["pcm"]["state"] == "NOT_INDEPENDENT" and levels["pcm"]["examples"] == ["0/t100.wav"]
    assert result["state"] == "NOT_INDEPENDENT"
