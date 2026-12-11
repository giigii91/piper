"""L08b (N-5): the conclusion drawn from each kind of evidence, in the audit of one corpus (between its splits) and in
the comparison with corpora already used (``previous_use``).

Synthetic data only (the voices of the L08 stress population and of the registered N-5 case). Every situation is
checked in the returned report and in the exported files (``dataset-audit.json``, ``dataset-audit.md``):

1. an exact PCM copy between the compared partitions is NOT_INDEPENDENT, also when the acoustic analysis of the copy
   is inconclusive;
2. an approximate acoustic match alone is an unconfirmed candidate: kept with positions and BER, the independence
   stays UNVERIFIED, never NOT_INDEPENDENT, never called the same audio content;
3. an incomplete search without proof is UNVERIFIED, with the alignments verified and the reason it stopped;
4. a control without overlap, checked completely, keeps the protocol verdict (INDEPENDENT) and names the methods and
   the population checked.

The detection thresholds are the defaults of L08 (``max_ber = 0.2``, ``min_overlap_seconds = 0.08``); only the
alignment budget is lowered in situation 3, to make the search incomplete on purpose.
"""

from __future__ import annotations

import json

import pytest

from phonolab.dataset_audit import audit_dataset
from test_probleme_deschise import NEW, USED
from test_remediere_l08 import _near, _st26, _voice, write_corpus

#: Six voices of the stress generator, 2.3 Hz apart, with no sample in common: their codes collide often enough that
#: a budget of 1 or 2 alignments leaves searches incomplete, while the default budget completes them.
CLOSE = [_voice(0.8, 90 + 2.3 * i, seed=i) for i in range(6)]
SPLITS = ("train", "val", "test")


def _exported(output):
    report = json.loads((output / "dataset-audit.json").read_text(encoding="utf-8"))
    markdown = (output / "dataset-audit.md").read_text(encoding="utf-8")
    splits = markdown.split("## Audio între partițiile corpusului")[1].split("## Independența față de")[0]
    previous = markdown.split("## Independența față de corpusurile folosite")[1]
    return report, splits, previous


def _inside(tmp_path, items, **options):
    audit_dataset(write_corpus(tmp_path / "corpus", items), tmp_path / "audit", **options)
    report, splits, _ = _exported(tmp_path / "audit")
    return report["leakage"]["audio_across_splits"], report["leakage"]["content_overlaps_across_splits"], splits


def _previous(tmp_path, used_items, new_items, **options):
    audit_dataset(write_corpus(tmp_path / "used", used_items), tmp_path / "used-audit")
    audit_dataset(write_corpus(tmp_path / "new", new_items), tmp_path / "new-audit", previous=[tmp_path / "used-audit"],
                  independence_scope="test", **options)
    report, _, previous = _exported(tmp_path / "new-audit")
    return report["previous_use"], previous


def _states(verdict):
    return {key: level["state"] for key, level in verdict["levels"].items()}


def _no_same_content_wording(markdown):
    assert "Același conținut audio" not in markdown and "Conținut comun:" not in markdown


# ------------------------------------------------------------------------------------------- 1. exact PCM copy

@pytest.mark.parametrize("audio", ["stationary", "voice"])
def test_exact_pcm_copy_between_splits_is_not_independent_even_if_inconclusive(tmp_path, audio):
    signal = USED if audio == "stationary" else _voice(0.8, 150, seed=1)
    verdict, leak, markdown = _inside(tmp_path, [("u.wav", signal, "p1", "clips/u.mp3", "train"),
                                                 ("t.wav", signal, "p2", "clips/t.mp3", "test")])
    assert verdict["state"] == "NOT_INDEPENDENT"
    assert verdict["levels"]["pcm"]["state"] == "NOT_INDEPENDENT" and verdict["levels"]["pcm"]["proved"] == 2
    assert verdict["levels"]["pcm"]["examples"] == [{"records": ["0/t.wav", "0/u.wav"], "splits": ["test", "train"]}]
    # the loader moved the copy into one split; the audit compares the splits the corpus declares
    assert verdict["records_moved_by_loader"] == 1
    # the acoustic analysis of an exact copy is inconclusive here (the pair control matches as well elsewhere)
    assert verdict["levels"]["content"]["state"] == "UNVERIFIED" and leak["inconclusive_pairs"] == [["0/t.wav", "0/u.wav"]]
    assert "inconclusive_search" in verdict["levels"]["content"]["unverified_reasons"]
    assert verdict["conclusion"]["statement"].startswith("NOT_INDEPENDENT: dovadă certă la PCM (înregistrări cu dovadă: 2).")
    assert "**Stare: NOT_INDEPENDENT.** NOT_INDEPENDENT: dovadă certă la PCM (înregistrări cu dovadă: 2)." in markdown
    assert "| acest corpus | PCM | NOT_INDEPENDENT | 2 | 2 | 0 |" in markdown
    assert "- Copii PCM exacte între partiții (înregistrări): 2 [['0/t.wav', '0/u.wav']]." in markdown
    _no_same_content_wording(markdown)
    # the loader-side counter still reads 0 duplicates (splits after reassignment); it is labelled as such
    report = json.loads((tmp_path / "audit" / "dataset-audit.json").read_text(encoding="utf-8"))
    assert report["leakage"]["pcm_duplicates_in_several_splits"] == 0 and "nu cele declarate" in report["leakage"]["counts_basis"]
    full = (tmp_path / "audit" / "dataset-audit.md").read_text(encoding="utf-8")
    assert "după repartizarea încărcătorului (partiții atribuite, nu cele declarate;" in full


def test_exact_pcm_copy_of_a_used_record_is_not_independent_even_if_inconclusive(tmp_path):
    previous, markdown = _previous(tmp_path, [("u094.wav", USED, "u94", "clips/u94.mp3", "train")],
                                   [("t100.wav", USED, "t100", "clips/t100.mp3", "test")])
    levels = previous["comparisons"][0]["levels"]
    assert previous["state"] == "NOT_INDEPENDENT" and levels["pcm"]["state"] == "NOT_INDEPENDENT"
    assert levels["pcm"]["examples"] == ["0/t100.wav"]
    assert levels["content"]["state"] == "UNVERIFIED" and levels["content"]["inconclusive_records"] == ["0/t100.wav"]
    assert previous["conclusion"].startswith("NOT_INDEPENDENT: dovadă certă la PCM (înregistrări cu dovadă: 1).")
    assert "- **Stare: NOT_INDEPENDENT**" in markdown and "| PCM | NOT_INDEPENDENT | 1 | 1 | 0 |" in markdown
    assert "Înregistrări neconcludente (controlul perechii nu separă regiunea): ['0/t100.wav']." in markdown
    _no_same_content_wording(markdown)


# ------------------------------------------------------------------- 2. unconfirmed approximate acoustic match

def test_acoustic_candidate_between_splits_leaves_independence_unverified(tmp_path):
    verdict, leak, markdown = _inside(tmp_path, [("u094.wav", USED, "p1", "clips/u.mp3", "train"),
                                                 ("t100.wav", NEW, "p2", "clips/t.mp3", "test")])
    assert verdict["state"] == "UNVERIFIED" and _states(verdict) == {"pcm": "INDEPENDENT", "content": "UNVERIFIED"}
    assert verdict["levels"]["content"]["unverified_reasons"] == ["unconfirmed_acoustic_candidates"]
    assert verdict["levels"]["content"]["proved"] == 0
    [pair] = leak["examples"]
    assert pair["evidence"] == "unconfirmed_acoustic_candidate" and pair["same_pcm"] is False
    assert (pair["a"], pair["b"]) == ("0/t100.wav", "0/u094.wav") and 0 < pair["ber"] <= 0.2
    assert len(pair["a_seconds"]) == len(pair["b_seconds"]) == 2                     # kept for investigation
    assert "independența rămâne neverificată" in verdict["conclusion"]["statement"]
    assert ("- Candidat acustic neconfirmat (de investigat, nu este dovadă de conținut comun): "
            f"`0/t100.wav` [test] {pair['a_seconds']} s ↔ `0/u094.wav` [train] {pair['b_seconds']} s "
            f"({pair['overlap_seconds']} s, BER {pair['ber']}).") in markdown
    assert "**Stare: UNVERIFIED.** UNVERIFIED: independența rămâne neverificată" in markdown
    assert "| acest corpus | conținut audio | UNVERIFIED | 2 | 2 | 0 | unconfirmed_acoustic_candidates |" in markdown
    _no_same_content_wording(markdown)


def test_acoustic_candidate_with_a_used_record_leaves_independence_unverified(tmp_path):
    """The registered N-5 case (USED / NEW), read in the exported files."""
    previous, markdown = _previous(tmp_path, [("u094.wav", USED, "u94", "clips/u94.mp3", "train")],
                                   [("t100.wav", NEW, "t100", "clips/t100.mp3", "test")])
    levels = previous["comparisons"][0]["levels"]
    assert previous["state"] == "UNVERIFIED" and previous["test_independent_of_previous"] is False
    assert {key: level["state"] for key, level in levels.items()} == {
        "pcm": "INDEPENDENT", "content": "UNVERIFIED", "source_recordings": "INDEPENDENT", "persons": "INDEPENDENT"}
    [hit] = levels["content"]["examples"]
    assert hit["evidence"] == "unconfirmed_acoustic_candidate" and hit["previous_record"] == "0/u094.wav"
    assert previous["conclusion"].startswith("UNVERIFIED: independența rămâne neverificată — conținut audio: "
                                             "candidați acustici neconfirmați (nu sunt dovadă).")
    assert (f"- Candidat acustic neconfirmat (de investigat, nu este dovadă de conținut comun): `0/t100.wav` "
            f"{hit['record_seconds']} s ↔ `0/u094.wav` {hit['previous_seconds']} s "
            f"({hit['overlap_seconds']} s, BER {hit['ber']}).") in markdown
    assert "- **Stare: UNVERIFIED**" in markdown and "| conținut audio | UNVERIFIED | 1 | 1 | 0 | unconfirmed_acoustic_candidates |" in markdown
    _no_same_content_wording(markdown)


# ---------------------------------------------------------------------------- 3. incomplete search, no proof

def test_incomplete_search_between_splits_is_unverified_with_its_counts(tmp_path):
    items = [(f"v{i}.wav", CLOSE[i], f"p{i}", f"clips/v{i}.mp3", SPLITS[i % 3]) for i in range(6)]
    verdict, leak, markdown = _inside(tmp_path, items, max_alignments=2)
    content = verdict["levels"]["content"]
    assert verdict["state"] == "UNVERIFIED" and leak["pairs"] == 0 and content["proved"] == 0
    assert content["unverified_reasons"] == ["records_not_compared", "incomplete_search"]
    assert (content["eligible"], content["compared"], content["unverified"]) == (6, 4, 2)
    assert (content["alignments_verified"], content["alignment_candidates"], content["max_candidates"]) == (8, 10, 2)
    assert {item["stop_reason"] for item in leak["incomplete_examples"]} == {"alignment_budget_reached"}
    assert all(item["verified"] == 2 < item["candidates"] for item in leak["incomplete_examples"])
    assert "căutare incompletă (bugetul de alinieri atins)" in verdict["conclusion"]["statement"]
    assert ("- Căutare incompletă (bugetul de 2 alinieri depășit), înregistrări: 2; căutarea s-a oprit la buget "
            "(alignment_budget_reached); alinieri verificate 8 din 10 candidate") in markdown
    _no_same_content_wording(markdown)


def test_incomplete_search_against_a_used_corpus_is_unverified_with_its_counts(tmp_path):
    previous, markdown = _previous(tmp_path, [(f"u{i}.wav", CLOSE[i], f"pu{i}", f"clips/u{i}.mp3", "train") for i in (0, 2, 4)],
                                   [(f"n{i}.wav", CLOSE[i], f"pn{i}", f"clips/n{i}.mp3", "test") for i in (1, 3, 5)],
                                   max_alignments=1)
    content = previous["comparisons"][0]["levels"]["content"]
    assert previous["state"] == "UNVERIFIED" and content["examples"] == [] and content["proved"] == 0
    assert content["unverified_reasons"] == ["records_not_compared", "incomplete_search"]
    assert (content["eligible"], content["compared"], content["unverified"]) == (3, 1, 2)
    assert (content["alignments_verified"], content["alignment_candidates"]) == (2, 4)
    assert {item["stop_reason"] for item in content["incomplete_examples"]} == {"alignment_budget_reached"}
    assert ("- Căutare incompletă (bugetul de 1 alinieri depășit), înregistrări: 2; căutarea s-a oprit la buget "
            "(alignment_budget_reached); alinieri verificate 2 din 4 candidate") in markdown
    assert "| conținut audio | UNVERIFIED | 3 | 1 | 2 | records_not_compared; incomplete_search |" in markdown


# --------------------------------------------------------------------------- 4. control without any overlap

def test_complete_control_between_splits_is_independent_and_names_methods_and_population(tmp_path):
    items = [(f"v{i}.wav", CLOSE[i], f"p{i}", f"clips/v{i}.mp3", SPLITS[i % 3]) for i in range(6)]
    verdict, leak, markdown = _inside(tmp_path, items)                          # default budget: complete
    assert verdict["state"] == "INDEPENDENT" and _states(verdict) == {"pcm": "INDEPENDENT", "content": "INDEPENDENT"}
    assert leak["complete"] is True and leak["pairs"] == 0 and leak["incomplete_searches"] == 0
    conclusion = verdict["conclusion"]
    assert conclusion["verified_methods"] == ["pcm", "content"]
    assert conclusion["population"]["records"] == 6 and conclusion["population"]["per_split"] == {"train": 2, "val": 2, "test": 2}
    assert conclusion["statement"].startswith("INDEPENDENT conform protocolului: metode verificate complet — PCM (")
    assert "6 din 6 comparate" in conclusion["statement"] and "Populație:" in conclusion["statement"]
    assert f"**Stare: INDEPENDENT.** {conclusion['statement']}" in markdown
    assert "| acest corpus | conținut audio | INDEPENDENT | 6 | 6 | 0 |  |" in markdown


def test_complete_control_against_a_used_corpus_is_independent_and_names_methods_and_population(tmp_path):
    previous, markdown = _previous(tmp_path, [(f"u{i}.wav", CLOSE[i], f"pu{i}", f"clips/u{i}.mp3", "train") for i in (0, 2, 4)],
                                   [(f"n{i}.wav", CLOSE[i], f"pn{i}", f"clips/n{i}.mp3", "test") for i in (1, 3, 5)])
    comparison = previous["comparisons"][0]
    assert previous["state"] == "INDEPENDENT" and previous["test_independent_of_previous"] is True
    assert comparison["conclusion"]["verified_methods"] == ["pcm", "content", "source_recordings", "persons"]
    assert comparison["conclusion"]["population"] == {"scope": "test", "records_in_scope": 3,
                                                      "speech_records_in_scope": 3, "previous_records": 3}
    assert previous["conclusion"].startswith("INDEPENDENT conform protocolului: metode verificate complet — PCM (")
    assert f"- Concluzie: {previous['conclusion']}" in markdown


# ------------------------------------------------------------------------------- ST-26 localisation is kept

def test_st26_shared_fragment_is_still_localised_as_a_candidate(tmp_path):
    inside, across = _st26(tmp_path, _voice(0.3, 260, seed=7))
    [pair] = inside["leakage"]["content_overlaps_across_splits"]["examples"]
    assert _near(pair["a_seconds"][0], 0.5) and _near(pair["a_seconds"][1], 0.8)
    assert _near(pair["b_seconds"][0], 1.2) and _near(pair["b_seconds"][1], 1.5)
    assert pair["ber"] < 0.05 and pair["evidence"] == "unconfirmed_acoustic_candidate"
    [hit] = across["previous_use"]["comparisons"][0]["levels"]["content"]["examples"]
    assert _near(hit["record_seconds"][0], 1.2) and _near(hit["previous_seconds"][0], 0.5)
    assert inside["leakage"]["audio_across_splits"]["state"] == across["previous_use"]["state"] == "UNVERIFIED"
