"""Lotul L06 al remedierii (AUDIT_COMPLET.md, ST-20): raportul de vorbitori folosește aceleași valori canonice și
aceeași regulă de conflict TXT / CSV ca încărcătorul pentru partiția fiecărei înregistrări.

Toate datele sunt sintetice: un tabel Common Voice construit aici (două conturi ``client_a`` și ``client_b``),
segmente WAV de zgomot generat cu sămânță fixă, legate textual (coloana ``speaker`` numește clipul sursă). Nu se
decodează niciun clip. Încărcătorul este cel public (``load_dataset``); raportul este cel exportat de
``link_speakers`` (``speakers-report.json``, ``speakers-persons.csv``, ``speakers-report.md``).

Patru cazuri, fiecare comparat între încărcător și raport:

* partiția numai în CSV;
* partiția numai în TXT (comportamentul valid existent);
* forme echivalente în TXT și CSV (``Validation`` / ``val``);
* conflict: TXT ``train``, CSV ``test`` pentru aceeași înregistrare.

Numele noi (``resolve_split``, ``split_declarations``) sunt importate în interiorul testelor: pe revizia veche
testele eșuează individual, fără eroare de colectare.
"""

import csv
import json
from collections import Counter

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab.dataset import DatasetError, load_dataset
from phonolab.speakers import link_speakers

RATE = 16000
CLIENTS = {"cv_a1": "client_a", "cv_a2": "client_a", "cv_b1": "client_b"}
#: fișier -> clipul sursă (deci contul); a1 și a2 sunt aceeași persoană
FILES = {"a1.wav": "cv_a1", "a2.wav": "cv_a2", "b1.wav": "cv_b1"}

# partiția din TXT și din CSV pe fiecare caz (gol = nedeclarată acolo)
CASES = {
    "csv_only": {"a1.wav": ("", "train"), "a2.wav": ("", "test"), "b1.wav": ("", "train")},
    "txt_only": {"a1.wav": ("train", ""), "a2.wav": ("test", ""), "b1.wav": ("train", "")},
    "equivalent": {"a1.wav": ("Validation", "val"), "a2.wav": ("val", ""), "b1.wav": ("", "TRAIN")},
    "conflict": {"a1.wav": ("train", "test"), "a2.wav": ("train", ""), "b1.wav": ("", "train")},
}


def _write(path, header, rows, delimiter):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def _corpus(tmp_path, case, *, txt_split_column=True, csv_split_column=True):
    rng = np.random.default_rng(20)
    _write(tmp_path / "validated.tsv", ["client_id", "path", "sentence", "up_votes", "down_votes", "locale"],
           [[client, f"{stem}.mp3", f"propozitia {stem}", "2", "0", "ro"] for stem, client in CLIENTS.items()], "\t")
    root = tmp_path / case
    (root / "wav").mkdir(parents=True)
    txt, details = [], []
    for name, stem in FILES.items():
        wavfile.write(root / "wav" / name, RATE, np.rint(0.2 * rng.standard_normal(4000) * 32767).astype(np.int16))
        in_txt, in_csv = CASES[case][name]
        txt.append([name, stem, "a"] + ([in_txt] if txt_split_column else []))
        details.append([name] + ([in_csv] if csv_split_column else []))
    _write(root / "transcript.txt", ["file", "speaker", "phoneme"] + (["split"] if txt_split_column else []), txt, "|")
    _write(root / "transcript.csv", ["file"] + (["split"] if csv_split_column else []), details, ",")
    return root, [tmp_path / "validated.tsv"]


def _report(tmp_path, root, tables):
    out = tmp_path / f"raport-{root.name}"
    result = link_speakers(root, tables, report=out)
    exported = json.loads((out / "speakers-report.json").read_text(encoding="utf-8"))
    assert exported["declared_split_leakage"] == result["declared_split_leakage"]
    return exported, out


def _loader_splits(root):
    """Partiția fiecărei înregistrări după încărcătorul public (strict; nicio grupare nu le leagă, deci fiecare
    păstrează partiția declarată)."""
    return {record.file: record.split for record in load_dataset(root).records}


def _persons_csv(out):
    with (out / "speakers-persons.csv").open(encoding="utf-8") as handle:
        return {row["client_id"]: row for row in csv.DictReader(handle)}


def _expected_persons(loader):
    per = {}
    for name, stem in FILES.items():
        per.setdefault(CLIENTS[stem], Counter())[loader[name]] += 1
    return per


# --------------------------------------------------------------------------------------------- cele patru cazuri

def test_split_only_in_csv_is_kept_by_the_report(tmp_path):
    root, tables = _corpus(tmp_path, "csv_only", txt_split_column=False)
    loader = _loader_splits(root)
    assert loader == {"a1.wav": "train", "a2.wav": "test", "b1.wav": "train"}
    report, _ = _report(tmp_path, root, tables)
    assert report["segments"]["linked"] == 3 and report["persons"]["client_ids"] == 2
    leakage = report["declared_split_leakage"]
    assert leakage["persons_in_several_splits"] == 1
    assert leakage["examples"] == {"client_a": ["test", "train"]}
    assert report["split_declarations"]["by_split"] == {"train": 2, "val": 0, "test": 1}
    assert report["split_declarations"]["by_source"] == {"csv": 3}


def test_split_only_in_txt_keeps_the_existing_result(tmp_path):
    root, tables = _corpus(tmp_path, "txt_only", csv_split_column=False)
    loader = _loader_splits(root)
    assert loader == {"a1.wav": "train", "a2.wav": "test", "b1.wav": "train"}
    report, _ = _report(tmp_path, root, tables)
    leakage = report["declared_split_leakage"]
    assert leakage["persons_in_several_splits"] == 1
    assert leakage["examples"] == {"client_a": ["test", "train"]}            # ieșirea existentă, neschimbată


def test_equivalent_forms_count_one_canonical_split(tmp_path):
    root, tables = _corpus(tmp_path, "equivalent")
    loader = _loader_splits(root)
    assert loader == {"a1.wav": "val", "a2.wav": "val", "b1.wav": "train"}
    report, _ = _report(tmp_path, root, tables)
    leakage = report["declared_split_leakage"]
    assert leakage["persons_in_several_splits"] == 0 and leakage["examples"] == {}
    declarations = report["split_declarations"]
    assert declarations["by_split"] == {"train": 1, "val": 2, "test": 0}
    assert declarations["by_source"] == {"csv": 1, "txt": 1, "txt+csv": 1}
    assert declarations["loader_refuses"] is False and declarations["problems"] == []


def test_txt_csv_conflict_follows_the_loader_rule_and_is_reported(tmp_path):
    root, tables = _corpus(tmp_path, "conflict")
    with pytest.raises(DatasetError, match=r"Conflicting split in TXT and CSV for 0/a1\.wav"):
        load_dataset(root)
    report, out = _report(tmp_path, root, tables)
    declarations = report["split_declarations"]
    assert declarations["loader_refuses"] is True
    assert declarations["by_state"]["CONFLICT"] == 1 and declarations["by_state"]["DECLARED"] == 2
    assert declarations["problems"] == [{"file": "a1.wav", "state": "CONFLICT", "txt": "train", "csv": "test",
                                         "error": "Conflicting split in TXT and CSV ('train' / 'test')"}]
    # nicio parte aleasă pentru înregistrarea în conflict: nici train (TXT), nici test (CSV)
    assert declarations["by_split"] == {"train": 2, "val": 0, "test": 0}
    leakage = report["declared_split_leakage"]
    assert leakage["persons_in_several_splits"] == 0
    assert leakage["persons_with_undetermined_split"] == 1 and leakage["undetermined_examples"] == ["client_a"]
    persons = _persons_csv(out)
    assert persons["client_a"]["segments_conflict"] == "1" and persons["client_a"]["segments_train"] == "1"
    assert persons["client_a"]["segments_test"] == "0"
    markdown = (out / "speakers-report.md").read_text(encoding="utf-8")
    assert "Încărcătorul refuză acest dataset" in markdown and "a1.wav CONFLICT TXT='train' CSV='test'" in markdown


# --------------------------------------------------------------------------------------------- raportul exportat

@pytest.mark.parametrize("case", ["csv_only", "txt_only", "equivalent"])
def test_exported_per_speaker_totals_match_the_loader(tmp_path, case):
    root, tables = _corpus(tmp_path, case, txt_split_column=case != "csv_only", csv_split_column=case != "txt_only")
    expected = _expected_persons(_loader_splits(root))
    report, out = _report(tmp_path, root, tables)
    persons = _persons_csv(out)
    assert set(persons) == set(expected) == {"client_a", "client_b"}
    for client, counts in expected.items():
        row = persons[client]
        assert int(row["segments"]) == sum(counts.values())
        for split in ("train", "val", "test"):
            assert int(row[f"segments_{split}"]) == counts.get(split, 0), (case, client, split)
        assert all(row[f"segments_{key}"] == "0" for key in ("undeclared", "conflict", "invalid", "unreadable"))
        assert row["splits"].split(";") == [s for s in ("train", "val", "test") if counts.get(s)]
        assert row["several_splits"] == ("true" if len(counts) > 1 else "false")
    # totalurile pe vorbitor însumează segmentele legate; JSON-ul exportat spune același lucru ca CSV-ul
    assert sum(int(row["segments"]) for row in persons.values()) == report["segments"]["linked"]
    detail = {item["client_id"]: item for item in report["persons_detail"]}
    assert {c: {k: v for k, v in d["segments_by_split"].items() if v} for c, d in detail.items()} == \
           {c: dict(counts) for c, counts in expected.items()}


# --------------------------------------------------------------------------------------------- regula comună

def test_loader_and_report_share_one_split_rule(tmp_path):
    from phonolab.dataset import resolve_split, split_declarations

    assert resolve_split("Validation", "val")["split"] == "val"
    assert resolve_split("", "valid") == {"split": "val", "state": "DECLARED", "source": "csv", "txt": "",
                                          "csv": "valid", "error": ""}
    assert resolve_split("train", "test")["state"] == "CONFLICT"
    assert resolve_split("dev", "")["state"] == "INVALID"
    assert resolve_split("", "")["state"] == "UNDECLARED"
    # aceleași declarații pe care le folosește raportul, citite ca de încărcător
    root, tables = _corpus(tmp_path, "equivalent")
    assert {name: d["split"] for name, d in split_declarations(root).items()} == _loader_splits(root)
    # o valoare necunoscută: încărcătorul refuză, raportul o semnalează cu mesajul încărcătorului
    root, tables = _corpus(tmp_path, "conflict")
    (root / "transcript.txt").write_text("file|speaker|phoneme|split\na1.wav|cv_a1|a|dev\na2.wav|cv_a2|a|train\n"
                                         "b1.wav|cv_b1|a|\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="Unknown split 'dev'"):
        load_dataset(root)
    report, _ = _report(tmp_path, root, tables)
    problem = report["split_declarations"]["problems"][0]
    assert problem["file"] == "a1.wav" and problem["state"] == "INVALID" and "Unknown split 'dev'" in problem["error"]
    assert report["declared_split_leakage"]["persons_with_undetermined_split"] == 1
