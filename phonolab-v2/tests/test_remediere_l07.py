"""Lotul L07 al remedierii (AUDIT_COMPLET.md: ST-16, DSR-30).

ST-16: încărcătorul unea într-o componentă orice înregistrări cu același alias local (``speaker``) sau cu același
cont (``source_client_id``) și dădea întregii componente ``speaker = clients[0]`` și ``speaker_unit =
client_id``. Două conturi cu același alias deveneau o singură persoană în auditul datasetului, iar un rând care
avea numai aliasul era atribuit primului cont, deși aliasul indica două conturi.

DSR-30: un alias legat documentat și necontradictoriu de un singur cont transmitea rândului care avea numai aliasul
``speaker_unit = client_id``, dar cu ``source_client_id`` gol. Etapa D nu accepta tipul ``client_id``
(``CONFIRMED_KINDS``), deci rândul ieșea din analiza ``confirmed_speaker``, cu tot contrastul dintre înregistrările
aceluiași cont.

Acum încărcătorul păstrează două lucruri distincte:
* gruparea conservatoare (``Record.speaker``, ``Record.group``) folosită pentru împărțire și pentru protecția
  împotriva scurgerilor, neschimbată;
* identitatea statistică pe rând (``speaker_identity``, ``speaker_identity_state``, ``speaker_identity_link``):
  contul propriu, contul unui alias univoc (cu originea legăturii) sau o stare explicită: alias ambiguu, persoană
  declarată, identitate necunoscută.
Auditul datasetului, contextul și etapa D folosesc identitatea pe rând; D raportează motivul fiecărui rând exclus
din ``confirmed_speaker`` și dacă dovada identifică un cont sau o persoană.

Testele nu importă nume noi la nivelul modulului: pe codul anterior fiecare test eșuează la aserțiunea lui. Toate
datele sunt sintetice (tonuri generate aici).
"""

import json
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab import stage_d as stage_d_module
from phonolab.context import load_context
from phonolab.dataset import DatasetError, load_dataset
from phonolab.dataset_audit import audit_dataset
from phonolab.measurement import MeasureConfig
from phonolab.stage_d import analyze, collect_events, design_for

RATE = 16000
LABELS = ("a", "e", "s", "m")
FREQ = {"a": 500.0, "e": 900.0, "s": 2500.0, "m": 250.0}
#: înregistrări-sursă de umplutură, fiecare cu contul ei (unitățile independente ale analizei D)
FILLERS = (("C", "c", "acct-C"), ("D", "d", "acct-D"), ("E", "e", "acct-E"), ("F", "f", "acct-F"))
#: (înregistrarea-sursă, aliasul din coloana speaker, contul declarat sau "")
CASES = {
    "ambiguous": (("A", "spk", "acct-A"), ("B", "spk", "acct-B"), ("X", "spk", "")),
    "univocal": (("A", "spk", "acct-A"), ("X", "spk", "")),
    "unknown": (("A", "spk", "acct-A"), ("U", "anon", "")),
}
CONFIG = MeasureConfig(resolutions_s=(0.016,))
ANALYSIS = dict(unit_mode="confirmed_speaker", bootstrap=4, test_bootstrap=4, min_units=2, synthetic_audits=False,
                cancel=False, profiles=False)


# ------------------------------------------------------------------------------------------------ corpus sintetic

def identity_root(tmp_path, case, *, order="natural", splits=None, name="corpus", declared_person=()):
    """Un corpus cu înregistrările-sursă ale cazului și cele 4 de umplutură. Fiecare sursă are 4 segmente (a, e, s,
    m), tăiate exact din ea; fiecare segment este un rând TXT cu aliasul sursei și un rând CSV cu contul ei (gol
    pentru rândurile care au numai aliasul). ``splits``: partiția declarată pe sursă (implicit train peste tot;
    ``{}``: nicio partiție declarată). ``order="reversed"``: aceleași rânduri în ordine inversă în toate tabelele.
    ``declared_person``: sursele ale căror rânduri declară ``speaker_unit=person`` în CSV."""
    rng = np.random.default_rng(7)
    root = Path(tmp_path) / name
    (root / "wav").mkdir(parents=True)
    header = "file|source|word|word_index|phone_index|xpf|prev|next|start_sec|end_sec|duration_ms|transcript"
    info, text, details = [], [], []
    n = int(0.06 * RATE)
    for k_source, (source_id, alias, account) in enumerate((*CASES[case], *FILLERS)):
        split = "train" if splits is None else splits.get(source_id, "")
        source = f"rec{source_id}.wav"
        folder = root / "_work" / "corpus" / source_id
        folder.mkdir(parents=True)
        pieces, position, rows = [np.zeros(int(0.1 * RATE))], int(0.1 * RATE), []
        for label in LABELS:
            t = np.arange(n) / RATE
            pieces.append((0.1 + 0.02 * k_source) * np.cos(2 * np.pi * FREQ[label] * (1 + 0.01 * k_source) * t)
                          + 0.002 * rng.standard_normal(n))
            rows.append((label, position, position + n))
            position += n
        pieces.append(np.zeros(int(0.1 * RATE)))
        pcm = np.round(np.concatenate(pieces) * 32767).astype(np.int16)
        wavfile.write(folder / source, RATE, pcm)
        for k, (label, start, stop) in enumerate(rows):
            file = f"{source_id}{k}.wav"
            wavfile.write(root / "wav" / file, RATE, pcm[start:stop].copy())
            info.append(f"{file}|{source}|w|0|{k}|{label}|||{start / RATE:.6f}|{stop / RATE:.6f}|{n / RATE * 1000:.1f}|t")
            text.append(f"{file}|{alias}|{label}|||{split}")
            details.append(f"{file},{account},{'person' if source_id in declared_person else ''}")
    if order == "reversed":
        info, text, details = info[::-1], text[::-1], details[::-1]
    (root / "segments_info.csv").write_text("\n".join([header, *info]) + "\n", encoding="utf-8")
    (root / "transcript.txt").write_text("\n".join(["file|speaker|phoneme|emotion|condition|split", *text]) + "\n",
                                         encoding="utf-8")
    (root / "transcript.csv").write_text("\n".join(["file,source_client_id,speaker_unit", *details]) + "\n",
                                         encoding="utf-8")
    return root


def _files(source_id):
    return [f"{source_id}{k}.wav" for k in range(len(LABELS))]


def _identities(dataset):
    """Identitatea pe rând a încărcătorului: fișier -> (stare, identitate, legătura decodată); ``None`` pe codul
    anterior, care nu o avea."""
    return {record.file: (getattr(record, "speaker_identity_state", None), getattr(record, "speaker_identity", None),
                          json.loads(getattr(record, "speaker_identity_link", "") or "{}")) for record in dataset.records}


def _confirmed_rows(root):
    """Rândurile pe care analiza D ``confirmed_speaker`` le primește din contextul TRAIN (metadatele segmentelor,
    exact cum le transmite ``collect_events``): fișier -> unitate, plus dovezile ``design_for``."""
    corpus = load_context(root, splits=("train",))
    meta = [segment.metadata() for segment in corpus.segments]
    design, keep, evidence = design_for(meta, "confirmed_speaker")
    units = dict(zip([m["segment_id"] for m, k in zip(meta, keep) if k], design.unit.tolist()))
    excluded = [m["segment_id"] for m, k in zip(meta, keep) if not k]
    return units, sorted(excluded), evidence


def _audit(root, tmp_path, tag):
    out = Path(tmp_path) / f"audit-{tag}"
    report = audit_dataset(root, out)
    return report, out


# ------------------------------------------------------------------------------------------------ alias ambiguu

def test_ambiguous_alias_keeps_each_account_and_reports_the_alias_only_row(tmp_path):
    root = identity_root(tmp_path, "ambiguous")
    # comportamentul observabil întâi: persoana exportată de audit pentru B și pentru rândul X
    report, out = _audit(root, tmp_path, "ambiguous")
    fingerprints = json.loads((out / "dataset-fingerprints.json").read_text(encoding="utf-8"))
    persons = {item["id"].split("/", 1)[1]: item["person"] for item in fingerprints["records"]}
    assert {persons[f] for f in _files("B")} == {"acct-B"}               # nu acct-A (clients[0])
    assert {persons[f] for f in _files("X")} == {None}                   # nicio dovadă pentru A sau B
    assert report["identity"]["per_split"]["train"]["persons"] == 6
    dataset = load_dataset(root)
    ids = _identities(dataset)
    for source_id, account in (("A", "acct-A"), ("B", "acct-B")):
        for file in _files(source_id):
            state, identity, link = ids[file]
            assert (state, identity) == ("ACCOUNT", account)            # contul propriu, nu clients[0]
            assert link["evidence"] == "own_account"
            assert link["alias_also_used_by_accounts"] == sorted({"acct-A", "acct-B"} - {account})
    for file in _files("X"):
        state, identity, link = ids[file]
        assert (state, identity) == ("AMBIGUOUS_ALIAS", "")            # nicio dovadă pentru A sau B
        assert link["alias"] == "spk" and link["accounts"] == ["acct-A", "acct-B"]
    records = {record.file: record for record in dataset.records}
    assert records["X0.wav"].speaker_unit == "unverified"
    assert {records[f].speaker_unit for f in _files("A") + _files("B")} == {"client_id"}
    # gruparea conservatoare pentru împărțire rămâne: A, B și X sunt un singur grup, în aceeași partiție
    group = {records[f].group for f in _files("A") + _files("B") + _files("X")}
    assert len(group) == 1
    assert len({records[f].speaker for f in _files("A") + _files("B") + _files("X")}) == 1

    # auditul datasetului: conturile se numără separat, rândul ambiguu nu este persoană
    identity = report["identity"]
    assert identity["per_split"]["train"]["accounts"] == 6               # A, B, C, D, E, F
    assert identity["per_split"]["train"]["declared_persons"] == 0
    assert identity["identity_states"]["AMBIGUOUS_ALIAS"] == 4
    assert identity["ambiguous_aliases"] == [{"alias": "spk", "accounts": ["acct-A", "acct-B"], "records": 4}]
    assert identity["per_split"]["train"]["speaker_link_groups"] == 5    # grupul spk + C, D, E, F
    markdown = (out / "dataset-audit.md").read_text(encoding="utf-8")
    assert "Alias ambiguu `spk`" in markdown and "nicio dovadă pentru vreunul dintre conturi" in markdown

    # etapa D, confirmed_speaker: A și B rămân conturile lor, X este exclus cu motivul lui
    units, excluded, evidence = _confirmed_rows(root)
    assert {units[f] for f in _files("A")} == {"acct-A"} and {units[f] for f in _files("B")} == {"acct-B"}
    assert excluded == sorted(_files("X"))
    assert evidence["excluded_by_reason"] == {"ambiguous_alias": 4}
    assert evidence["rows_by_identity_state"]["AMBIGUOUS_ALIAS"] == 4
    assert evidence["ambiguous_aliases"] == [{"alias": "spk", "accounts": ["acct-A", "acct-B"], "rows": 4}]


# ------------------------------------------------------------------------------------------------ alias univoc

def test_univocal_alias_reaches_stage_d_under_the_account_with_the_origin_of_the_link(tmp_path):
    root = identity_root(tmp_path, "univocal")
    # comportamentul observabil întâi: rândurile X în analiza D confirmed_speaker, sub unitatea A
    units, excluded, evidence = _confirmed_rows(root)
    assert excluded == []
    assert {units.get(f) for f in _files("X")} == {"acct-A"}
    dataset = load_dataset(root)
    ids = _identities(dataset)
    for file in _files("X"):
        state, identity, link = ids[file]
        assert (state, identity) == ("ACCOUNT_BY_ALIAS", "acct-A")
        assert link["alias"] == "spk" and link["account"] == "acct-A"
        assert link["linking_records"] == [f"0/{f}" for f in _files("A")]   # originea legăturii
        assert link["basis"] == "same_alias_declared_with_account"
    records = {record.file: record for record in dataset.records}
    assert records["X0.wav"].speaker_unit == "client_id" and records["X0.wav"].source_client_id == ""

    report, _ = _audit(root, tmp_path, "univocal")
    assert report["identity"]["per_split"]["train"]["accounts"] == 5          # A (cu X), C, D, E, F
    assert report["identity"]["alias_links"] == [{"alias": "spk", "account": "acct-A", "records": 4,
                                                  "basis": "same_alias_declared_with_account",
                                                  "linking_records": [f"0/{f}" for f in _files("A")]}]

    assert evidence["speakers_by_recording_count"] == {1: 4, 2: 1}           # A are acum două înregistrări
    assert evidence["evidence_level"] == "SPEAKER_ACROSS_RECORDINGS"
    assert evidence["evidence_identifies"] == {"account": 5, "person": 0}
    assert evidence["alias_links"] == [{"alias": "spk", "account": "acct-A", "rows": 4,
                                        "basis": "same_alias_declared_with_account",
                                        "linking_records": [f"0/{f}" for f in _files("A")]}]


def test_univocal_alias_rows_are_analysed_by_stage_d_under_the_account(tmp_path):
    """Traseul complet: încărcătorul, contextul TRAIN, evenimentele și ``analyze`` cu ``confirmed_speaker``."""
    root = identity_root(tmp_path, "univocal")
    corpus = load_context(root, splits=("train",))
    eventset = collect_events(corpus, tmp_path / "events.sqlite", config=CONFIG, modes=("isolated",))
    report = analyze(eventset, **ANALYSIS)
    assert report["evidence"]["rows_with_identity"] == len(eventset.meta) == 24
    assert report["coverage"]["unit_label"]["acct-A"] == {label: 2 for label in LABELS}   # A + X
    assert report["population"]["by_unit"]["acct-A"]["measured"] == 8
    assert "UNIT_UNKNOWN" not in report["population"]["by_unit"]
    assert report["evidence"]["alias_links"][0]["linking_records"] == [f"0/{f}" for f in _files("A")]


# ------------------------------------------------------------------------------------------------ identitate necunoscută

def test_unknown_identity_stays_counted_with_its_exclusion_reason(tmp_path):
    root = identity_root(tmp_path, "unknown")
    units, excluded, evidence = _confirmed_rows(root)
    assert excluded == sorted(_files("U"))                               # exclus din confirmed_speaker ...
    assert evidence.get("excluded_by_reason") == {"no_account_no_link": 4}  # ... cu motivul lui
    dataset = load_dataset(root)
    ids = _identities(dataset)
    for file in _files("U"):
        state, identity, link = ids[file]
        assert (state, identity) == ("UNKNOWN", "")
        assert link["speaker_unit"] == "unverified" and link["alias"] == "anon"
    report, _ = _audit(root, tmp_path, "unknown")
    assert report["identity"]["identity_states"]["UNKNOWN"] == 4
    assert report["identity"]["per_split"]["train"]["files"] == 24          # rândurile rămân numărate
    assert evidence["rows_by_identity_state"]["UNKNOWN"] == 4
    assert evidence["rows_with_identity"] + evidence["excluded_rows"] == 24


def test_unknown_identity_is_counted_in_the_stage_d_population(tmp_path):
    root = identity_root(tmp_path, "unknown")
    corpus = load_context(root, splits=("train",))
    eventset = collect_events(corpus, tmp_path / "events.sqlite", config=CONFIG, modes=("isolated",))
    report = analyze(eventset, **ANALYSIS)
    assert report["population"]["by_unit"][stage_d_module.UNIT_UNKNOWN]["measured"] == 4
    assert report["evidence"].get("excluded_by_reason") == {"no_account_no_link": 4}
    assert report["rows"] == 24 and report["evidence"]["rows_with_identity"] == 20


# ------------------------------------------------------------------------------------------------ ordinea rândurilor

@pytest.mark.parametrize("case", sorted(CASES))
def test_row_order_keeps_attributions_and_counts(tmp_path, case):
    natural = identity_root(tmp_path, case, name="natural")
    reversed_ = identity_root(tmp_path, case, order="reversed", name="reversed")
    assert (natural / "transcript.txt").read_text() != (reversed_ / "transcript.txt").read_text()
    first, second = load_dataset(natural), load_dataset(reversed_)
    assert _identities(first) == _identities(second)
    assert first.fingerprint == second.fingerprint
    assert ({r.file: (r.split, r.group, r.speaker) for r in first.records}
            == {r.file: (r.split, r.group, r.speaker) for r in second.records})
    report_a, _ = _audit(natural, tmp_path, f"{case}-natural")
    report_b, _ = _audit(reversed_, tmp_path, f"{case}-reversed")
    assert report_a["identity"] == report_b["identity"]
    rows_a, rows_b = _confirmed_rows(natural), _confirmed_rows(reversed_)
    assert rows_a == rows_b


# ------------------------------------------------------------------------------------------------ partiții

def test_conservative_split_grouping_is_distinct_from_the_statistical_attribution(tmp_path):
    # fără partiții declarate: A, B și X (același alias) sunt repartizate împreună, deși identitățile diferă
    root = identity_root(tmp_path, "ambiguous", splits={}, name="undeclared")
    dataset = load_dataset(root, strict=False)
    records = {record.file: record for record in dataset.records}
    linked = _files("A") + _files("B") + _files("X")
    assert len({records[f].split for f in linked}) == 1 and len({records[f].group for f in linked}) == 1
    assert {getattr(records[f], "speaker_identity", None) for f in linked} == {"acct-A", "acct-B", ""}
    # partiții declarate care despart aliasul: refuzat ca scurgere, ca înainte (B în TEST, A și X în TRAIN)
    leaking = identity_root(tmp_path, "ambiguous", splits={"A": "train", "B": "test", "X": "train", "C": "train",
                                                          "D": "val", "E": "test", "F": "train"}, name="leaking")
    with pytest.raises(DatasetError, match="leak"):
        load_dataset(leaking)
    with pytest.raises(DatasetError, match="leak"):
        load_dataset(leaking, splits=("train",))
    # auditul: grupul de legături nu traversează partițiile
    report, _ = _audit(root, tmp_path, "undeclared")
    assert report["leakage"]["speaker_link_groups_in_several_splits"] == 0


# ------------------------------------------------------------------------------------------------ cont sau persoană

def test_report_says_whether_the_evidence_identifies_an_account_or_a_person(tmp_path):
    # U fără cont, dar corpusul declară că aliasul lui numește o persoană (neverificată pe audio)
    root = identity_root(tmp_path, "unknown", declared_person=("U",))
    ids = _identities(load_dataset(root))
    assert {ids[f][:2] for f in _files("U")} == {("DECLARED_PERSON", "anon")}
    assert {ids[f][:2] for f in _files("A")} == {("ACCOUNT", "acct-A")}
    report, out = _audit(root, tmp_path, "person")
    train = report["identity"]["per_split"]["train"]
    assert (train["accounts"], train["declared_persons"], train["persons"]) == (5, 1, 6)
    assert "nu o persoană verificată" in report["identity"]["evidence_note"]
    # D: regula confirmed_speaker rămâne neschimbată -- o persoană declarată nu este o identitate confirmată
    units, excluded, evidence = _confirmed_rows(root)
    assert excluded == sorted(_files("U"))
    assert evidence["excluded_by_reason"] == {"declared_person_not_confirmed": 4}
    assert evidence["evidence_identifies"] == {"account": 5, "person": 0}
