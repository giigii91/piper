"""L08 (ST-06, ST-17, ST-26): verification of content overlap between records and with corpora already used.

Synthetic data only. Every case is checked in the returned report and in the exported files
(``dataset-audit.json``, ``dataset-audit.md``).

* ST-06: an empty fingerprint anywhere (also last) does not stop the audit; the overlap is still found and the
  record that cannot be compared is named; reversing the record order keeps the result.
* ST-17: an empty TEST scope, a history without PCM hashes, incompatible fingerprint parameters and records made
  only of incomparable codes are UNVERIFIED, with eligible / compared / unverified counts per method; an overlap
  that the alignment budget does not reach makes the search incomplete; codes one bit apart are still candidates.
* N-5 (L08b): every acoustic region found is an unconfirmed candidate (kept with positions and BER); it leaves the
  level UNVERIFIED and is never NOT_INDEPENDENT by itself. The localisation criteria below are unchanged.
* ST-26: a fragment shared at known positions by two otherwise different records is localised in both; records
  without a shared fragment, with a fragment too short or uninformative, are not declared a match.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab.audio_fingerprint import FRAME, HOP, PARAMETERS, RATE, FingerprintSet, fingerprint, frames_for
from phonolab.dataset import read_audio
from phonolab.dataset_audit import audit_dataset

SR = 16000
#: Position tolerance of a region edge: codes straddling the edge of a shared fragment are partly shared, so an
#: edge is known to one analysis frame plus one hop (``FRAME + HOP`` samples at 8 kHz = 34 ms).
TOLERANCE = (FRAME + HOP) / RATE


def _voice(seconds, f0, seed=0, rate=SR):
    rng = np.random.default_rng(seed)
    t = np.arange(int(round(seconds * rate))) / rate
    phase = 2 * np.pi * np.cumsum(f0 * (1 + 0.1 * np.sin(2 * np.pi * 3 * t + seed))) / rate
    signal = sum(np.sin(k * phase) * (1 + 0.5 * np.sin(2 * np.pi * (1 + k % 4) * t + seed * k)) / k for k in range(1, 25))
    return 0.08 * signal + 0.005 * rng.standard_normal(len(t))


def _tone(seconds, frequencies, rate=SR, amplitude=0.3):
    t = np.arange(int(round(seconds * rate))) / rate
    return amplitude * sum(np.sin(2 * np.pi * f * t) for f in frequencies) / len(frequencies)


def _pcm(audio):
    return np.round(np.clip(audio, -1, 1) * 32767).astype(np.int16)


def _table(path, header, rows, sep):
    path.write_text("\n".join(sep.join(map(str, row)) for row in [header, *rows]) + "\n", encoding="utf-8")


def write_corpus(root, items, order="natural"):
    """items: (file, audio, person, source, split[, rate])."""
    (root / "wav").mkdir(parents=True, exist_ok=True)
    txt, details = [], []
    for item in items:
        name, audio, person, source, split = item[:5]
        rate = item[5] if len(item) > 5 else SR
        wavfile.write(root / "wav" / name, rate, _pcm(audio))
        txt.append([name, person or f"id-{name}", "a", "", "", split])
        details.append([name, person, source])
    if order == "reversed":
        txt, details = txt[::-1], details[::-1]
    _table(root / "transcript.txt", ["file", "speaker", "phoneme", "emotion", "condition", "split"], txt, "|")
    _table(root / "transcript.csv", ["file", "source_client_id", "source_wav"], details, ",")
    return root


def codes_of(path):
    audio = read_audio(path)
    return fingerprint(np.asarray(audio.normalized(), dtype=np.float64), audio.sample_rate)


def write_previous(directory, records, *, pcm=True, parameters=PARAMETERS):
    """A previous corpus given by its fingerprint files only. records: (id, codes, strong)."""
    directory.mkdir(parents=True, exist_ok=True)
    FingerprintSet.build([(codes, strong) for _, codes, strong in records]).save(directory / "dataset-fingerprints.npz")
    rows = [{"id": name, "split": "train", "background": False, "person": f"person-{name}",
             "source_refs": [f"stem:{name}"], "seconds": 1.0, **({"pcm_hash": f"{index:064x}"} if pcm else {})}
            for index, (name, _, _) in enumerate(records)]
    payload = {"version": 2, "dataset_fingerprint": "synthetic",
               "persons": {"train": sorted(row["person"] for row in rows), "val": [], "test": []},
               "records": rows, "content": {"file": "dataset-fingerprints.npz", "parameters": parameters}}
    if pcm:
        payload["pcm_hashes"] = {"train": sorted(row["pcm_hash"] for row in rows), "val": [], "test": []}
    (directory / "dataset-fingerprints.json").write_text(json.dumps(payload), encoding="utf-8")
    return directory


def _exported(output):
    return (json.loads((output / "dataset-audit.json").read_text(encoding="utf-8")),
            (output / "dataset-audit.md").read_text(encoding="utf-8"))


def _levels(report):
    return {key: value["state"] for key, value in report["previous_use"]["comparisons"][0]["levels"].items()}


def _counts(report):
    """(eligible, compared, unverified) per method."""
    return {key: (value["eligible"], value["compared"], value["unverified"])
            for key, value in report["previous_use"]["comparisons"][0]["levels"].items()}


def _near(value, expected):
    return abs(value - expected) <= TOLERANCE


# ------------------------------------------------------------------------------------------------ ST-06

@pytest.mark.parametrize("lengths", [[100, 0], [0, 100, 0], [0, 0], [], [100, 10]])
def test_record_counts_use_prefix_sums_with_empty_records_anywhere(lengths):
    rng = np.random.default_rng(1)
    items = [(rng.integers(1, 2 ** 32 - 1, n, dtype=np.uint64).astype(np.uint32), np.ones(n, bool)) for n in lengths]
    content = FingerprintSet.build(items)
    verifiable = content.verifiable(24)                                     # the defect: IndexError before L08
    assert verifiable.tolist() == [n >= 24 for n in lengths]


@pytest.mark.parametrize("lengths", [[100, 0], [0, 100, 0], [0, 0], [], [100, 10]])
def test_each_record_that_cannot_be_compared_is_named_with_its_reason(lengths):
    rng = np.random.default_rng(1)
    items = [(rng.integers(1, 2 ** 32 - 1, n, dtype=np.uint64).astype(np.uint32), np.ones(n, bool)) for n in lengths]
    content = FingerprintSet.build(items)
    assert content.comparable_counts().tolist() == lengths
    assert content.unverifiable_reasons(24) == [None if n >= 24 else "empty_fingerprint" if n == 0 else
                                                "too_few_comparable_frames" for n in lengths]


#: Name of the record with an empty fingerprint: the loader sorts records by file, so it is last, first or in the
#: middle of the batch; the tables are also written in natural and reversed order.
EMPTY_NAMES = {"last": "z.wav", "first": "_e.wav", "middle": "b2.wav"}


def _st06_corpus(root, position="last", order="natural"):
    recording = _voice(1.0, 140, seed=3)
    items = [("a.wav", recording[0:8000], "p1", "clips/a.mp3", "train"),
             ("b.wav", 0.7 * recording[4800:12800], "p2", "clips/b.mp3", "test"),   # shares recording[4800:8000]
             ("c.wav", _voice(0.5, 260, seed=4), "p3", "clips/c.mp3", "val"),
             (EMPTY_NAMES[position], _voice(0.01, 200, seed=5), "p4", "clips/z.mp3", "val")]  # 10 ms: empty fingerprint
    return write_corpus(root, items, order)


def _st06_result(report, position):
    leak = report["leakage"]["content_overlaps_across_splits"]
    empty = f"0/{EMPTY_NAMES[position]}"
    return {"pairs": leak["pairs"], "examples": leak["examples"], "eligible": leak["eligible"],
            "compared": leak["compared"], "unverified": leak["unverified"], "complete": leak["complete"],
            "unverifiable": [{**item, "record": "EMPTY" if item["record"] == empty else item["record"]}
                             for item in leak["unverifiable_records"]]}


def test_empty_last_fingerprint_keeps_the_audit_and_the_known_overlap(tmp_path):
    root = _st06_corpus(tmp_path / "corpus")
    report = audit_dataset(root, tmp_path / "audit")                       # before L08: IndexError, no report
    leak = report["leakage"]["content_overlaps_across_splits"]
    assert leak["pairs"] == 1
    pair = leak["examples"][0]
    assert (pair["a"], pair["b"]) == ("0/a.wav", "0/b.wav")
    assert _near(pair["a_seconds"][0], 0.3) and _near(pair["a_seconds"][1], 0.5)
    assert _near(pair["b_seconds"][0], 0.0) and _near(pair["b_seconds"][1], 0.2)
    assert leak["unverifiable_records"] == [{"record": "0/z.wav", "split": "val", "reason": "empty_fingerprint"}]
    assert (leak["eligible"], leak["compared"], leak["unverified"]) == (4, 3, 1) and leak["complete"] is False
    exported, markdown = _exported(tmp_path / "audit")
    assert exported["leakage"]["content_overlaps_across_splits"] == leak
    assert "Neverificabilă: `0/z.wav` (empty_fingerprint)" in markdown and "`0/a.wav` [train]" in markdown


def test_reordering_keeps_the_overlap_and_the_unverifiable_record(tmp_path):
    results = {}
    for position in EMPTY_NAMES:
        for order in ("natural", "reversed"):
            root = _st06_corpus(tmp_path / f"{position}-{order}", position, order)
            results[position, order] = _st06_result(audit_dataset(root, tmp_path / f"audit-{position}-{order}"), position)
    reference = results["last", "natural"]
    assert reference["pairs"] == 1 and reference["unverifiable"][0]["record"] == "EMPTY"
    assert all(result == reference for result in results.values())


# ------------------------------------------------------------------------------------------------ ST-17

@pytest.fixture
def used(tmp_path):
    """A corpus already used: 4 recordings of 4 persons, audited."""
    items = [(f"u{i}.wav", _voice(0.6, 110 + 37 * i, seed=10 + i), f"used{i}", f"clips/used{i}.mp3",
              ["train", "val", "test", "train"][i]) for i in range(4)]
    root = write_corpus(tmp_path / "used", items)
    audit_dataset(root, tmp_path / "audit-used")
    return tmp_path / "audit-used"


def _fresh(root, splits=("train", "val", "test"), extra=()):
    items = [(f"n{i}.wav", _voice(0.5, 300 + 17 * i, seed=50 + i), f"new{i}", f"clips/new{i}.mp3", split)
             for i, split in enumerate(splits)]
    return write_corpus(root, [*items, *extra])


def test_fully_identified_corpus_stays_independent(tmp_path, used):
    report = audit_dataset(_fresh(tmp_path / "new"), tmp_path / "a", previous=[used])
    assert report["previous_use"]["state"] == "INDEPENDENT"                 # control: nothing missing
    assert set(_levels(report).values()) == {"INDEPENDENT"}


def test_each_method_reports_eligible_compared_and_unverified_records(tmp_path, used):
    report = audit_dataset(_fresh(tmp_path / "new"), tmp_path / "a", previous=[used])
    assert _counts(report) == {"pcm": (3, 3, 0), "content": (3, 3, 0), "source_recordings": (3, 3, 0), "persons": (3, 3, 0)}
    _, markdown = _exported(tmp_path / "a")
    assert "| metodă | stare | eligibile | comparate | neverificate | motiv |" in markdown
    assert "| conținut audio | INDEPENDENT | 3 | 3 | 0 |" in markdown


def test_empty_test_scope_is_unverified(tmp_path, used):
    root = _fresh(tmp_path / "new", splits=("train", "val", "train"))
    report = audit_dataset(root, tmp_path / "a", previous=[used], independence_scope="test")
    previous = report["previous_use"]
    assert previous["state"] == "UNVERIFIED" and previous["test_independent_of_previous"] is False
    assert previous["records_in_scope"] == 0 and previous["reason"] == "no records in the comparison scope"
    assert _counts(report) == {key: (0, 0, 0) for key in ("pcm", "content", "source_recordings", "persons")}
    assert all("no_records_in_scope" in level["unverified_reasons"]
               for level in previous["comparisons"][0]["levels"].values())
    exported, markdown = _exported(tmp_path / "a")
    assert exported["previous_use"]["state"] == "UNVERIFIED" and "no records in the comparison scope" in markdown


def test_history_without_pcm_hashes_is_unverified(tmp_path, used):
    legacy = json.loads((used / "dataset-fingerprints.json").read_text(encoding="utf-8"))
    legacy.pop("pcm_hashes")
    for row in legacy["records"]:
        row.pop("pcm_hash")
    (used / "dataset-fingerprints.json").write_text(json.dumps(legacy), encoding="utf-8")
    report = audit_dataset(_fresh(tmp_path / "new"), tmp_path / "a", previous=[used])
    assert _levels(report)["pcm"] == "UNVERIFIED" and report["previous_use"]["state"] == "UNVERIFIED"
    assert _counts(report)["pcm"] == (3, 0, 3) and _counts(report)["content"] == (3, 3, 0)
    pcm = report["previous_use"]["comparisons"][0]["levels"]["pcm"]
    assert pcm["reason"] == "earlier fingerprint file without PCM hashes"
    _, markdown = _exported(tmp_path / "a")
    assert "| PCM | UNVERIFIED | 3 | 0 | 3 |" in markdown


def test_incompatible_fingerprint_parameters_are_unverified(tmp_path, used):
    data = json.loads((used / "dataset-fingerprints.json").read_text(encoding="utf-8"))
    data["content"]["parameters"] = {**data["content"]["parameters"], "hop": 32}
    (used / "dataset-fingerprints.json").write_text(json.dumps(data), encoding="utf-8")
    report = audit_dataset(_fresh(tmp_path / "new"), tmp_path / "a", previous=[used])
    assert _levels(report)["content"] == "UNVERIFIED" and report["previous_use"]["state"] == "UNVERIFIED"
    content = report["previous_use"]["comparisons"][0]["levels"]["content"]
    assert content["reason"] == "incompatible fingerprint parameters" and _counts(report)["content"] == (3, 0, 3)
    assert content["previous_parameters"]["hop"] == 32 and content["current_parameters"]["hop"] == HOP
    _, markdown = _exported(tmp_path / "a")
    assert "| conținut audio | UNVERIFIED | 3 | 0 | 3 |" in markdown and "incompatible fingerprint parameters" in markdown


def test_records_made_only_of_incomparable_codes_are_unverified(tmp_path, used):
    # 500 Hz and its harmonics at 8 kHz: a period of 16 samples = one hop, so every frame is identical and every
    # code is 0 (strong, but carrying no information about the content)
    tone = ("t.wav", _tone(0.5, (500, 1000, 1500), rate=RATE), "tone", "clips/tone.mp3", "test", RATE)
    root = _fresh(tmp_path / "new", extra=[tone])
    codes, strong = codes_of(root / "wav" / "t.wav")
    assert strong.sum() >= frames_for(0.08) and not codes[strong].any()
    report = audit_dataset(root, tmp_path / "a", previous=[used])
    content = report["previous_use"]["comparisons"][0]["levels"]["content"]
    assert content["state"] == "UNVERIFIED" and _counts(report)["content"] == (4, 3, 1)
    assert content["unverifiable_now"] == [{"record": "0/t.wav", "reason": "only_incomparable_codes"}]
    exported, _ = _exported(tmp_path / "a")
    assert exported["previous_use"]["comparisons"][0]["levels"]["content"]["unverifiable_reasons_now"] == {
        "only_incomparable_codes": 1}


def _random_codes(rng, n):
    return rng.integers(1, 2 ** 32 - 1, n, dtype=np.uint64).astype(np.uint32)


def _budget_history(directory, query, rng, *, decoys=60, flip=False):
    """Decoys share every 4th query code at offset 0 (many votes, BER about 0.375: never a match); the target
    holds query frames 60..99 at its frames 100..139 (fewer votes, BER 0 or 1/32)."""
    records = []
    for k in range(decoys):
        codes = _random_codes(rng, 300)
        codes[0:len(query):4] = query[0:len(query):4]
        records.append((f"prev/d{k:02d}.wav", codes, np.ones(300, bool)))
    target = _random_codes(rng, 300)
    piece = query[60:100].copy()
    if flip:  # one bit differs in every frame: no exact code in common
        piece ^= (np.uint32(1) << (np.arange(40, dtype=np.uint32) % np.uint32(32))).astype(np.uint32)
    target[100:140] = piece
    records.append(("prev/target.wav", target, np.ones(300, bool)))
    return write_previous(directory, records)


def test_overlap_beyond_the_alignment_budget_makes_the_search_incomplete(tmp_path):
    root = write_corpus(tmp_path / "new", [("q.wav", _voice(0.5, 233, seed=21), "qp", "clips/q.mp3", "test")])
    query, strong = codes_of(root / "wav" / "q.wav")
    assert strong[:120].all()
    history = _budget_history(tmp_path / "history", query, np.random.default_rng(5))
    report = audit_dataset(root, tmp_path / "a", previous=[history])        # default budget: 50 alignments
    content = report["previous_use"]["comparisons"][0]["levels"]["content"]
    assert content["state"] == "UNVERIFIED" and report["previous_use"]["state"] == "UNVERIFIED"
    assert content["incomplete_searches"] == 1 and _counts(report)["content"] == (1, 0, 1)
    budget = content["incomplete_examples"][0]
    assert budget["record"] == "0/q.wav" and budget["verified"] == 50 and budget["candidates"] > 60
    _, markdown = _exported(tmp_path / "a")
    assert "Căutare incompletă (bugetul de 50 alinieri depășit)" in markdown
    full = audit_dataset(root, tmp_path / "b", previous=[history], max_alignments=5000)
    content = full["previous_use"]["comparisons"][0]["levels"]["content"]
    # N-5 (L08b): the overlap is reached and localised, but an acoustic region alone is a candidate, not proof
    assert content["state"] == "UNVERIFIED" and content["incomplete_searches"] == 0
    assert content["unverified_reasons"] == ["unconfirmed_acoustic_candidates"]
    [hit] = content["examples"]
    assert hit["previous_record"] == "prev/target.wav" and hit["ber"] == 0.0
    assert hit["evidence"] == "unconfirmed_acoustic_candidate"
    assert hit["record_seconds"] == [round(60 * HOP / RATE, 4), round((100 * HOP + FRAME) / RATE, 4)]
    assert hit["previous_seconds"] == [round(100 * HOP / RATE, 4), round((140 * HOP + FRAME) / RATE, 4)]


def test_codes_one_bit_apart_are_still_candidates(tmp_path):
    root = write_corpus(tmp_path / "new", [("q.wav", _voice(0.5, 233, seed=21), "qp", "clips/q.mp3", "test")])
    query, _ = codes_of(root / "wav" / "q.wav")
    history = _budget_history(tmp_path / "history", query, np.random.default_rng(6), decoys=0, flip=True)
    report = audit_dataset(root, tmp_path / "a", previous=[history])
    content = report["previous_use"]["comparisons"][0]["levels"]["content"]
    # before L08: no exact vote, INDEPENDENT; N-5 (L08b): the candidate is found, but leaves the level UNVERIFIED
    assert content["state"] == "UNVERIFIED" and content["records_with_unconfirmed_candidates"] == 1
    [hit] = content["examples"]
    assert hit["previous_record"] == "prev/target.wav" and hit["ber"] == pytest.approx(1 / 32, abs=1e-4)
    assert hit["evidence"] == "unconfirmed_acoustic_candidate"
    assert "Hamming 1" in content["method_limit"]


# ------------------------------------------------------------------------------------------------ ST-26

def _st26_pair(fragment):
    a, b = _voice(2.0, 120, seed=1), _voice(2.0, 190, seed=2)
    if fragment is not None:
        a[int(0.5 * SR):int(0.5 * SR) + len(fragment)] = fragment
        b[int(1.2 * SR):int(1.2 * SR) + len(fragment)] = fragment
    return a, b


def _st26(tmp_path, fragment, name="x"):
    a, b = _st26_pair(fragment)
    one = write_corpus(tmp_path / f"{name}-one", [("A.wav", a, "pa", "clips/A.mp3", "train"),
                                                  ("B.wav", b, "pb", "clips/B.mp3", "test"),
                                                  ("C.wav", _voice(1.0, 330, seed=9), "pc", "clips/C.mp3", "val")])
    inside = audit_dataset(one, tmp_path / f"{name}-inside")
    first = write_corpus(tmp_path / f"{name}-first", [("A.wav", a, "pa", "clips/A.mp3", "train")])
    audit_dataset(first, tmp_path / f"{name}-first-audit")
    second = write_corpus(tmp_path / f"{name}-second", [("B.wav", b, "pb", "clips/B.mp3", "test")])
    across = audit_dataset(second, tmp_path / f"{name}-across", previous=[tmp_path / f"{name}-first-audit"])
    return inside, across


def test_shared_internal_fragment_is_localised_in_both_records(tmp_path):
    fragment = _voice(0.3, 260, seed=7)                                     # at 0.5 s in A and at 1.2 s in B
    inside, across = _st26(tmp_path, fragment)
    leak = inside["leakage"]["content_overlaps_across_splits"]
    assert leak["pairs"] == 1                                               # before L08: diluted by the rest, 0 pairs
    pair = leak["examples"][0]
    assert (pair["a"], pair["b"]) == ("0/A.wav", "0/B.wav") and pair["ber"] < 0.05
    assert _near(pair["a_seconds"][0], 0.5) and _near(pair["a_seconds"][1], 0.8)
    assert _near(pair["b_seconds"][0], 1.2) and _near(pair["b_seconds"][1], 1.5)
    assert pair["evidence"] == "unconfirmed_acoustic_candidate" and pair["same_pcm"] is False
    assert inside["leakage"]["audio_across_splits"]["state"] == "UNVERIFIED"   # N-5 (L08b): a candidate, not proof
    content = across["previous_use"]["comparisons"][0]["levels"]["content"]
    assert content["state"] == "UNVERIFIED" and content["unverified_reasons"] == ["unconfirmed_acoustic_candidates"]
    [hit] = content["examples"]
    assert _near(hit["record_seconds"][0], 1.2) and _near(hit["record_seconds"][1], 1.5)
    assert _near(hit["previous_seconds"][0], 0.5) and _near(hit["previous_seconds"][1], 0.8)
    _, markdown = _exported(tmp_path / "x-across")
    assert (f"Candidat acustic neconfirmat (de investigat, nu este dovadă de conținut comun): `0/B.wav` "
            f"{hit['record_seconds']} s ↔ `0/A.wav` {hit['previous_seconds']} s") in markdown
    assert "Conținut comun:" not in markdown and "Același conținut audio" not in markdown


def test_records_without_a_shared_fragment_are_not_matched(tmp_path):
    inside, across = _st26(tmp_path, None)
    assert inside["leakage"]["content_overlaps_across_splits"]["pairs"] == 0
    assert _levels(across)["content"] == "INDEPENDENT"


@pytest.mark.parametrize("kind", ["too_short", "silence", "stationary_zero_codes", "pure_tone"])
def test_short_or_uninformative_shared_fragments_are_not_declared_a_match(tmp_path, kind):
    fragment = {"too_short": _voice(0.04, 260, seed=7),                     # under min_overlap_seconds = 0.08
                "silence": np.zeros(int(0.3 * SR)),                         # weak frames
                "stationary_zero_codes": _tone(0.3, (500, 1000, 1500)),     # every code 0
                "pure_tone": _tone(0.3, (440,))}[kind]                      # periodic codes: matches itself at a lag
    inside, across = _st26(tmp_path, fragment, name=kind)
    leak = inside["leakage"]["content_overlaps_across_splits"]
    content = across["previous_use"]["comparisons"][0]["levels"]["content"]
    assert leak["pairs"] == 0 and content["overlapping_records"] == 0
    if kind == "pure_tone":                                                 # repetitive: inconclusive, not independent
        assert content["state"] == "UNVERIFIED" and content["inconclusive_records"] == ["0/B.wav"]
        assert leak["inconclusive_pairs"] == [["0/A.wav", "0/B.wav"]] and leak["complete"] is False
        assert (leak["eligible"], leak["compared"], leak["unverified"]) == (3, 1, 2)
    else:
        assert content["state"] == "INDEPENDENT"
