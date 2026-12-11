"""Lotul L17 al remedierii (AUDIT_COMPLET.md: DSR-25, EN-10, EN-34).

DSR-25: un NPZ al setului de evenimente (``EventSet``) sau al tabelului C (``ContextTable``) era verificat numai prin
metadatele lui (chei de măsurare, producător, digestul setului de date). Nimic nu lega ``names`` / ``rows`` / ``cols``
/ ``values`` / ``states`` de acele metadate: o valoare schimbată, două coloane permutate, intrările a două segmente
schimbate între ele sau o stare modificată rămâneau VERIFIED și intrau în analiză. Acum fiecare arhivă salvează un
digest al conținutului (toate tablourile), recalculat la încărcare înainte de orice utilizare; tablourile sunt
verificate și structural (dimensiuni, indici, unicitate, stări). O arhivă scrisă înainte de L17, fără digest, primește
statutul CONTENT_DIGEST_NOT_RECORDED, niciodată VERIFIED.

EN-10: ``discover --inherit-results`` compara versiunea pachetului, configurația și identitatea datelor, dar nu revizia
algoritmului de optimizare, pe care RESUME o compară. Scorurile și coeficienții altei revizii (sau ai unei revizii
necunoscute) erau importați ca rezultate curente. Acum importul aplică același criteriu ca RESUME, înainte ca jurnalul
destinație să fie scris, iar un import acceptat păstrează ambele identități.

EN-34: blocarea setului independent conținea semnătura AST, manifestul și modul extern, nu modelul numeric. Un model
cu aceeași formulă și alt coeficient sau alt prag era evaluat sub aceeași blocare. Acum blocarea conține digestul
modelului serializat și al calibrării deciziei; un model diferit este refuzat înainte de prima citire a setului final
(verificat cu un monitor de acces la fișierele lui).

Toate datele sunt sintetice. Testele nu importă nume noi la nivelul modulului: pe codul anterior fiecare test eșuează
la aserțiunea lui.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pytest

from phonolab import cli, research, state
from phonolab import stage_d as stage_d_module
from phonolab.context import ContextError, ContextTable, load_context, measure_context, verify_provenance
from phonolab.measurement import MeasureConfig
from phonolab.recognize import RecognizerModel
from phonolab.stage_d import (EventSet, StageDError, analyze as analyze_d, collect_events, eventset_digest,
                              eventset_provenance, write_report)
from phonolab.state import Journal, digest

from test_remediere_l04 import ANALYSIS, population_root

CONFIG = MeasureConfig(resolutions_s=(0.016,))
MODES = ("isolated",)


# =========================================================================================== DSR-25

@pytest.fixture(scope="module")
def archives(tmp_path_factory):
    """Un set de evenimente și un tabel C valide, salvate prin calea normală, pe corpusul sintetic D (L04)."""
    base = tmp_path_factory.mktemp("l17_npz")
    root, _ = population_root(base / "date", excluded=0)
    corpus = load_context(root, splits=("train",))
    eventset = collect_events(corpus, base / "events.sqlite", config=CONFIG, modes=MODES)
    eventset.save(base / "events.npz")
    table = measure_context(corpus, base / "c_cache", config=CONFIG, splits=("train",), modes=MODES)
    table.save(base / "context.npz")
    return {"root": root, "base": base, "eventset": eventset, "table": table}


def _arrays(path):
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key].copy() for key in data.files}


def _rewrite(source, target, change, *, drop=()):
    arrays = _arrays(source)
    change(arrays)
    for key in drop:
        arrays.pop(key, None)
    np.savez_compressed(target, **arrays)
    return target


def _same_shape_columns(eventset):
    """Două coloane cu aceleași rânduri stocate (aceeași formă) și valori diferite."""
    by_rows = {}
    for j in range(len(eventset.names)):
        rows = tuple(sorted(eventset.rows[eventset.cols == j].tolist()))
        if len(rows) >= 3:
            by_rows.setdefault(rows, []).append(j)
    for columns in by_rows.values():
        for a in columns:
            for b in columns:
                if a < b and not np.array_equal(eventset.values[eventset.cols == a], eventset.values[eventset.cols == b]):
                    return a, b
    raise AssertionError("no two columns of the same shape")


def _event_changes(eventset):
    j, k = _same_shape_columns(eventset)
    segments = sorted(set(eventset.rows.tolist()))
    a, b = segments[0], segments[1]
    first = int(np.flatnonzero(np.isfinite(eventset.values))[0])

    def one_value(x):
        x["values"][first] += 1.0

    def swap_columns(x):
        cols = x["cols"].copy()
        cols[x["cols"] == j], cols[x["cols"] == k] = k, j
        x["cols"] = cols

    def swap_segments(x):                            # intrările segmentului a sunt atribuite lui b și invers
        rows = x["rows"].copy()
        rows[x["rows"] == a], rows[x["rows"] == b] = b, a
        x["rows"] = rows

    def one_state(x):
        x["states"][first] = 3 if x["states"][first] != 3 else 1

    def swap_meta(x):                                # rândurile metadatelor a două segmente, valorile pe loc
        meta = json.loads(str(x["meta"]))
        meta[a], meta[b] = meta[b], meta[a]
        x["meta"] = np.asarray(json.dumps(meta, ensure_ascii=False))

    return {"one_value": one_value, "swap_columns": swap_columns, "swap_segments": swap_segments,
            "one_state": one_state, "swap_meta_rows": swap_meta}


@pytest.mark.parametrize("case", ["one_value", "swap_columns", "swap_segments", "one_state", "swap_meta_rows"])
def test_dsr25_changed_eventset_content_is_refused_on_load(archives, tmp_path, case):
    """Arhivă structural validă, cu numele și metadatele originale (cu excepția permutării rândurilor metadatelor),
    dar alt conținut: refuzată la încărcare (CONTENT_DIGEST_MISMATCH), deci înainte de proveniență și de analiză.
    Controlul intact se încarcă, este VERIFIED și are digestul setului din memorie."""
    eventset = archives["eventset"]
    source = archives["base"] / "events.npz"
    tampered = _rewrite(source, tmp_path / f"{case}.npz", _event_changes(eventset)[case])
    original, changed = _arrays(source), _arrays(tampered)
    unchanged = {"one_value": ("names", "meta", "rows", "cols", "states"), "swap_columns": ("names", "meta", "values"),
                 "swap_segments": ("names", "meta", "cols", "values"), "one_state": ("names", "meta", "values"),
                 "swap_meta_rows": ("names", "rows", "cols", "values", "states")}[case]
    for key in unchanged:
        np.testing.assert_array_equal(changed[key], original[key])
    with pytest.raises(StageDError, match="CONTENT_DIGEST_MISMATCH"):
        EventSet.load(tampered)
    intact = EventSet.load(_rewrite(source, tmp_path / "intact.npz", lambda x: None))
    assert eventset_provenance(intact)["status"] == "VERIFIED"
    assert eventset_provenance(intact)["content"] == "VERIFIED"
    assert eventset_digest(intact) == eventset_digest(eventset)


def _table_changes(table):
    values = table.values
    p, q = next((p, q) for p in range(values.shape[1]) for q in range(p + 1, values.shape[1])
                if np.array_equal(np.isfinite(values[:, p]), np.isfinite(values[:, q]))
                and not np.allclose(values[:, p], values[:, q], equal_nan=True))
    cell = tuple(np.argwhere(np.isfinite(values))[0])
    ra, rb = [i for i, item in enumerate(table.meta) if not item.get("excluded_reason")][:2]

    def one_value(x):
        x["values"][cell] += 1.0

    def swap_columns(x):
        for key in ("values", "states"):
            x[key][:, [p, q]] = x[key][:, [q, p]]

    def swap_rows(x):
        for key in ("values", "states"):
            x[key][[ra, rb]] = x[key][[rb, ra]]

    def one_state(x):
        x["states"][cell] = 3 if x["states"][cell] != 3 else 1

    return {"one_value": one_value, "swap_columns": swap_columns, "swap_rows": swap_rows, "one_state": one_state}


@pytest.mark.parametrize("case", ["one_value", "swap_columns", "swap_rows", "one_state"])
def test_dsr25_changed_context_table_content_is_refused_on_load(archives, tmp_path, case):
    """Același risc la tabelul C (matrice rânduri x descriptori): o valoare, două coloane, două rânduri sau o stare
    schimbate sub numele și metadatele originale -> refuzat la încărcare. Controlul intact: VERIFIED față de setul de
    evenimente și descriptorii C intră în analiză."""
    source = archives["base"] / "context.npz"
    tampered = _rewrite(source, tmp_path / f"{case}.npz", _table_changes(archives["table"])[case])
    for key in ("names", "meta", "provenance"):
        np.testing.assert_array_equal(_arrays(tampered)[key], _arrays(source)[key])
    with pytest.raises(ContextError, match="CONTENT_DIGEST_MISMATCH"):
        ContextTable.load(tampered)
    intact = ContextTable.load(source)
    segments = {str(item.get("segment_id")): item for item in archives["eventset"].meta}
    prov = verify_provenance(intact, segments)
    assert prov["status"] == "VERIFIED" and prov["content"] == "VERIFIED"


def _cli_args(root, work, out, *extra):
    return ["stage-d", "--dataset", str(root), "--events", str(work / "events.npz"), "--event-cache",
            str(work / "cache.sqlite"), "--checkpoint", str(work / "ckpt"), "--output", str(out), "--mode", "isolated",
            "--config", json.dumps({"resolutions_s": [0.016]}), "--min-units", "2", "--bootstrap", "4",
            "--test-bootstrap", "4", "--no-cancellation", "--no-profiles", "--no-synthetic-audits", *extra]


def _cli(arguments, capsys):
    try:
        code = cli.main(arguments)
    except SystemExit as stop:
        code = stop.code
    captured = capsys.readouterr()
    return code, captured.err


def test_dsr25_cli_detects_the_change_before_analysis_and_checkpoint(archives, tmp_path, capsys, monkeypatch):
    """Calea reală (``stage-d``): după o rulare cu checkpoint, o valoare schimbată în NPZ-ul evenimentelor sau o
    coloană permutată în tabelul C opresc comanda (cod 2, CONTENT_DIGEST_MISMATCH) înainte ca analiza să înceapă și
    fără ca checkpointul să fie atins; fișierele intacte se reutilizează (VERIFIED, aceleași rezultate)."""
    root = archives["root"]
    work = tmp_path / "lucru"
    work.mkdir()
    shutil.copy(archives["base"] / "context.npz", work / "context.npz")
    table = ("--context-table", str(work / "context.npz"))
    code, err = _cli(_cli_args(root, work, tmp_path / "o1", *table), capsys)
    assert code in (0, None), err[-2000:]
    first = json.loads((tmp_path / "o1" / "summary.json").read_text(encoding="utf-8"))
    assert first["events_provenance"]["status"] == "VERIFIED"
    checkpoint = sorted(p.name for p in (work / "ckpt").iterdir())
    snapshot = {name: (work / "ckpt" / name).read_bytes() for name in checkpoint}
    intact_events = (work / "events.npz").read_bytes()
    entered = []
    real = stage_d_module.analyze
    monkeypatch.setattr(stage_d_module, "analyze", lambda *a, **k: entered.append(1) or real(*a, **k))
    _rewrite(work / "events.npz", work / "events.npz", _event_changes(archives["eventset"])["one_value"])
    code, err = _cli(_cli_args(root, work, tmp_path / "o2", *table), capsys)
    assert code == 2 and "CONTENT_DIGEST_MISMATCH" in err
    (work / "events.npz").write_bytes(intact_events)
    _rewrite(work / "context.npz", work / "context.npz", _table_changes(archives["table"])["swap_columns"])
    code, err = _cli(_cli_args(root, work, tmp_path / "o3", *table), capsys)
    assert code == 2 and "CONTENT_DIGEST_MISMATCH" in err
    assert not entered and not (tmp_path / "o2").exists() and not (tmp_path / "o3").exists()
    assert sorted(p.name for p in (work / "ckpt").iterdir()) == checkpoint
    assert all((work / "ckpt" / name).read_bytes() == data for name, data in snapshot.items())
    shutil.copy(archives["base"] / "context.npz", work / "context.npz")
    code, err = _cli(_cli_args(root, work, tmp_path / "o4", *table), capsys)    # control: intact, reutilizat
    assert code in (0, None) and "collected again" not in err and entered
    again = json.loads((tmp_path / "o4" / "summary.json").read_text(encoding="utf-8"))
    assert again["events_provenance"]["status"] == "VERIFIED"
    assert again["aggregated_provenance"]["status"] == "VERIFIED"
    # setul colectat acum și cel reutilizat sunt citite prin aceeași cale: aceeași proveniență exportată
    assert again["events_provenance"] == first["events_provenance"]


def test_dsr25_archives_written_before_l17_get_their_effective_status(archives, tmp_path, capsys):
    """Arhive fără digest (scrise înainte de L17): se încarcă, dar statutul exportat este CONTENT_DIGEST_NOT_RECORDED
    -- în ``eventset_provenance``, în raport și în ``summary.json``; ``provenance="require"`` le refuză; tabelul C nu
    intră în analiză. ``stage-d`` recolectează setul de evenimente (nimic recalculat), iar noul NPZ are digestul.
    Structura rămâne verificată și fără digest: un indice de coloană în afara numelor este refuzat."""
    eventset = archives["eventset"]
    drop = ("content_digest", "content_scheme")
    old_events = _rewrite(archives["base"] / "events.npz", tmp_path / "old_events.npz", lambda x: None, drop=drop)
    old_table = _rewrite(archives["base"] / "context.npz", tmp_path / "old_context.npz", lambda x: None, drop=drop)
    reopened = EventSet.load(old_events)
    prov = eventset_provenance(reopened)
    assert prov["status"] == "CONTENT_DIGEST_NOT_RECORDED" and prov["content"] == "NOT_RECORDED"
    c_table = ContextTable.load(old_table)
    segments = {str(item.get("segment_id")): item for item in eventset.meta}
    assert verify_provenance(c_table, segments)["status"] == "CONTENT_DIGEST_NOT_RECORDED"
    report = analyze_d(reopened, context_table=c_table, provenance="report", **ANALYSIS)
    assert report["events_provenance"]["status"] == "CONTENT_DIGEST_NOT_RECORDED"
    assert report["aggregated_provenance"]["status"] == "CONTENT_DIGEST_NOT_RECORDED"
    assert report["aggregated_provenance"]["acceptance"]["accepted"] is False
    write_report(report, tmp_path / "raport")
    exported = json.loads((tmp_path / "raport" / "summary.json").read_text(encoding="utf-8"))
    assert exported["events_provenance"]["status"] == "CONTENT_DIGEST_NOT_RECORDED"
    with pytest.raises(StageDError, match="CONTENT_DIGEST_NOT_RECORDED"):
        analyze_d(reopened, provenance="require", **ANALYSIS)
    # control: același tabel C, salvat cu digest, intră în analiză
    verified = analyze_d(eventset, context_table=ContextTable.load(archives["base"] / "context.npz"), **ANALYSIS)
    assert verified["aggregated_provenance"]["acceptance"]["accepted"] is True
    # fără digest, structura e verificată: o coloană inexistentă este refuzată
    broken = _rewrite(old_events, tmp_path / "broken.npz", lambda x: x.__setitem__("cols", x["cols"] + len(x["names"])))
    with pytest.raises(StageDError, match="EVENTSET_STRUCTURE_INVALID"):
        EventSet.load(broken)
    work = tmp_path / "lucru"
    work.mkdir()
    shutil.copy(old_events, work / "events.npz")
    for part in archives["base"].glob("events.sqlite*"):                         # cache-ul evenimentelor brute
        shutil.copy(part, work / part.name.replace("events.sqlite", "cache.sqlite"))
    code, err = _cli(_cli_args(archives["root"], work, tmp_path / "o1"), capsys)
    assert code in (0, None) and "provenance CONTENT_DIGEST_NOT_RECORDED" in err and "collected again" in err
    renewed = EventSet.load(work / "events.npz")
    assert renewed.integrity["status"] == "VERIFIED" and eventset_provenance(renewed)["status"] == "VERIFIED"
    assert (renewed.stats["computed"], renewed.stats["reused"]) == (0, len(renewed.meta))
    assert eventset_digest(renewed) == eventset_digest(eventset)


# =========================================================================================== EN-10

SEARCH = ["--windows", "32", "--properties", "amplitude", "--flows", "fast", "--depth", "1", "--batch-size", "6",
          "--scalars-only"]


def _run(*arguments):
    try:
        return cli.main([*arguments, "--device", "cpu", "--quiet"])
    except SystemExit as stop:
        return stop.code


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    root = tmp_path_factory.mktemp("l17_research") / "corpus"
    assert cli.main(["synth", "--output", str(root), "--speakers", "8", "--repeats", "1", "--sample-rate", "8000"]) == 0
    return root


def _journal(results):
    with Journal(results / "research.sqlite3") as journal:
        meta = {key: journal.get(key) for key in ("version", "algorithm_revision", "inherited_from",
                                                  "inherited_identity", "counts")}
        return meta, list(journal.trials())


def _dump(results):
    """Tot conținutul unui jurnal (metadate și rezultate), pentru a verifica absența oricărei scrieri."""
    with sqlite3.connect(results / "research.sqlite3") as connection:
        return (sorted(connection.execute("SELECT key, value FROM metadata").fetchall()),
                connection.execute("SELECT * FROM trials ORDER BY sequence").fetchall())


def _source(corpus, results, revision, monkeypatch):
    """Un jurnal scris cu revizia ``revision`` a algoritmului (``None``: scris înainte ca revizia să fie
    înregistrată), aceeași versiune a pachetului, același corpus și aceeași configurație."""
    if revision is not None:
        monkeypatch.setattr(state, "ALGORITHM_REVISION", revision)
    assert _run("discover", "--dataset", str(corpus), "--results", str(results), *SEARCH, "--experiments", "12") == 0
    monkeypatch.undo()
    if revision is None:
        with sqlite3.connect(results / "research.sqlite3") as connection:
            connection.execute("DELETE FROM metadata WHERE key='algorithm_revision'")
    return _journal(results)


@pytest.mark.parametrize("revision", ["2.6.1-optimizer-before", None], ids=["other_revision", "unknown_revision"])
def test_en10_results_of_another_revision_are_not_imported(corpus, tmp_path, monkeypatch, capsys, revision):
    """Același corpus, aceeași configurație și versiune, altă revizie (sau una necunoscută): RESUME direct este
    refuzat, iar importul trebuie refuzat la fel, înainte ca jurnalul destinație să existe. Mesajul numește ambele
    identități. Pe un jurnal destinație deja inițializat, importul este refuzat fără nicio scriere."""
    source = tmp_path / "sursa"
    meta, trials = _source(corpus, source, revision, monkeypatch)
    assert meta["version"] == state.__version__ and meta["algorithm_revision"] == revision
    assert [t for t in trials if t.get("score") is not None]
    capsys.readouterr()
    assert _run("resume", "--results", str(source), "--experiments", "6") == 2          # criteriul RESUME
    target = tmp_path / "destinatie"
    code = _run("discover", "--dataset", str(corpus), "--results", str(target), *SEARCH, "--experiments", "0",
                "--inherit-results", str(source))
    message = capsys.readouterr().err
    assert code == 2
    assert not (target / "research.sqlite3").exists()
    assert (revision or "necunoscută") in message and state.ALGORITHM_REVISION in message
    assert _journal(source) == (meta, trials)                                            # sursa neatinsă
    # API, pe un jurnal destinație inițializat (gol): refuz înaintea oricărei scrieri
    existing = tmp_path / "existenta"
    assert _run("discover", "--dataset", str(corpus), "--results", str(existing), *SEARCH, "--experiments", "0") == 0
    before = _dump(existing)
    with pytest.raises(ValueError, match=state.ALGORITHM_REVISION):
        research.discover([str(corpus)], existing, None, experiments=0, batch_size=6, resume=True, device="cpu",
                          inherit=source)
    assert _dump(existing) == before


def test_en10_control_same_revision_is_imported_with_both_identities(corpus, tmp_path, monkeypatch):
    """Control: aceeași revizie -> importul este acceptat, scorurile sunt cele ale sursei, iar istoricul importului
    păstrează identitatea jurnalului sursă și pe cea a codului care importă; jurnalul rezultat se poate relua."""
    source = tmp_path / "sursa"
    meta, trials = _source(corpus, source, state.ALGORITHM_REVISION, monkeypatch)
    target = tmp_path / "destinatie"
    assert _run("discover", "--dataset", str(corpus), "--results", str(target), *SEARCH, "--experiments", "0",
                "--inherit-results", str(source)) == 0
    imported_meta, imported = _journal(target)
    assert imported_meta["algorithm_revision"] == meta["algorithm_revision"] == state.ALGORITHM_REVISION
    record = imported_meta["inherited_identity"]
    assert record["status"] == "COMPATIBLE" and record["imported_trials"] == len(imported) > 0
    assert record["source"]["algorithm_revision"] == record["destination"]["algorithm_revision"]
    assert record["source"]["journal"] == str((source / "research.sqlite3").resolve())
    by_signature = {t["signature"]: t for t in trials}
    assert all(t.get("score") == by_signature[t["signature"]].get("score") for t in imported)
    assert any(t.get("score") is not None for t in imported)
    assert _run("resume", "--results", str(target), "--experiments", "6") == 0


# =========================================================================================== EN-34

ACCESS = {"root": None, "paths": []}


def _monitor(event, args):
    root = ACCESS["root"]
    if root is None or event not in ("open", "os.listdir", "os.scandir", "os.walk") or not args:
        return
    target = args[0]
    if isinstance(target, bytes):
        target = target.decode(errors="replace")
    if isinstance(target, (str, Path)) and str(target).startswith(root):
        ACCESS["paths"].append(str(target))


sys.addaudithook(_monitor)


@pytest.fixture(scope="module")
def fixed(corpus, tmp_path_factory):
    """Un jurnal cu o formulă evaluată și un set independent extern sintetic (alți vorbitori, alt seed)."""
    base = tmp_path_factory.mktemp("l17_holdout")
    results = base / "rezultate"
    assert _run("discover", "--dataset", str(corpus), "--results", str(results), *SEARCH, "--experiments", "12") == 0
    external = base / "extern"
    assert cli.main(["synth", "--output", str(external), "--speakers", "4", "--repeats", "1", "--sample-rate", "8000",
                     "--seed", "7"]) == 0
    with Journal(results / "research.sqlite3") as journal:
        signature = next(t["signature"] for t in journal.trials() if "model" in t)
    return {"results": results, "external": external, "signature": signature}


@pytest.fixture
def journal_copy(fixed, tmp_path):
    results = tmp_path / "rezultate"
    shutil.copytree(fixed["results"], results)
    return results


def _evaluate(fixed, results):
    """``independent_test`` cu monitorul de acces armat pe setul final: (rezultat sau eroare, accese)."""
    ACCESS.update(root=str(fixed["external"]), paths=[])
    try:
        outcome = research.independent_test(results, roots=[str(fixed["external"])], external=True,
                                            signature=fixed["signature"], device="cpu")
    except ValueError as exc:
        outcome = exc
    finally:
        accesses, ACCESS["root"] = list(ACCESS["paths"]), None
    return outcome, accesses


def _change_model(results, signature, change):
    with sqlite3.connect(results / "research.sqlite3") as connection:
        record = json.loads(connection.execute("SELECT record FROM trials WHERE signature=?", (signature,)).fetchone()[0])
        change(record["model"])
        connection.execute("UPDATE trials SET record=? WHERE signature=?", (json.dumps(record), signature))


def _metadata(results, *keys):
    with Journal(results / "research.sqlite3") as journal:
        return {key: journal.get(key) for key in keys}


@pytest.mark.parametrize("change", ["coefficient", "threshold"])
def test_en34_changed_rule_after_fixation_is_refused_before_the_final_set_is_read(fixed, journal_copy, change):
    """Aceeași formulă (AST), același manifest: după fixare se schimbă un coeficient al clasificatorului, respectiv un
    prag de decizie. Evaluarea este refuzată înainte de primul acces la setul final (monitorul nu vede niciun fișier al
    lui), blocarea și rezultatul independent rămân cele de la fixare. Monitorul vede accesele la evaluarea fixării."""
    first, accesses = _evaluate(fixed, journal_copy)
    assert not isinstance(first, Exception) and accesses
    lock = _metadata(journal_copy, "holdout_lock", "independent")

    def modify(model):
        classifier = model["classifier"]
        if change == "coefficient":
            classifier["weights"][0][0] = classifier["weights"][0][0] * 1.5 + 0.1
        else:
            classifier["thresholds"][0] = min(0.99, classifier["thresholds"][0] + 0.2)

    _change_model(journal_copy, fixed["signature"], modify)
    with Journal(journal_copy / "research.sqlite3") as journal:
        assert journal.best(fixed["signature"])["signature"] == lock["holdout_lock"]["signature"]
    outcome, accesses = _evaluate(fixed, journal_copy)
    assert isinstance(outcome, ValueError), "the changed model was evaluated under the same lock"
    assert accesses == []
    assert _metadata(journal_copy, "holdout_lock", "independent") == lock


def test_en34_control_unchanged_model_saved_and_reloaded_continues(fixed, journal_copy):
    """Control: modelul fixat, salvat și reîncărcat (``RecognizerModel`` din JSON și înapoi) fără modificări,
    continuă evaluarea sintetică sub aceeași blocare, cu același rezultat; blocarea conține identitatea modelului."""
    first, _ = _evaluate(fixed, journal_copy)
    lock = _metadata(journal_copy, "holdout_lock")["holdout_lock"]
    assert lock.get("model_digest") == digest(first["model"])

    def reload(model):
        model.clear()
        model.update(json.loads(json.dumps(RecognizerModel.from_dict(json.loads(json.dumps(first["model"]))).to_dict())))

    _change_model(journal_copy, fixed["signature"], reload)
    again, accesses = _evaluate(fixed, journal_copy)
    assert not isinstance(again, Exception) and accesses
    assert again["report"] == first["report"] and again["holdout"] == first["holdout"]
    assert _metadata(journal_copy, "holdout_lock")["holdout_lock"] == lock


def test_en34_lock_written_before_l17(fixed, journal_copy):
    """O blocare scrisă înainte de L17 (fără identitatea modelului): modelul fixat este cel al rezultatului independent
    înregistrat sub ea -- același model continuă și blocarea este completată; un model schimbat este refuzat fără acces
    la setul final; fără rezultat independent, blocarea este refuzată (modelul fixat nu poate fi demonstrat)."""
    first, _ = _evaluate(fixed, journal_copy)
    lock = _metadata(journal_copy, "holdout_lock")["holdout_lock"]
    legacy = {key: lock[key] for key in ("signature", "dataset", "external")}
    with sqlite3.connect(journal_copy / "research.sqlite3") as connection:
        connection.execute("UPDATE metadata SET value=? WHERE key='holdout_lock'", (json.dumps(legacy),))
    again, accesses = _evaluate(fixed, journal_copy)
    assert not isinstance(again, Exception) and accesses and again["report"] == first["report"]
    completed = _metadata(journal_copy, "holdout_lock")["holdout_lock"]
    assert completed.get("model_digest") == lock["model_digest"]
    with sqlite3.connect(journal_copy / "research.sqlite3") as connection:
        connection.execute("UPDATE metadata SET value=? WHERE key='holdout_lock'", (json.dumps(legacy),))
    _change_model(journal_copy, fixed["signature"],
                  lambda model: model["classifier"]["weights"][0].__setitem__(0, model["classifier"]["weights"][0][0] + 1))
    outcome, accesses = _evaluate(fixed, journal_copy)
    assert isinstance(outcome, ValueError) and accesses == []
    with sqlite3.connect(journal_copy / "research.sqlite3") as connection:
        connection.execute("DELETE FROM metadata WHERE key='independent'")
    outcome, accesses = _evaluate(fixed, journal_copy)
    assert isinstance(outcome, ValueError) and accesses == []
