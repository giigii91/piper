"""Lotul L15 al remedierii (AUDIT_COMPLET.md: DSR-06, AC-37, DSR-09).

DSR-06: un tabel C autentic, măsurat cu altă fereastră sau alt hop, aliniat la aceleași segmente, era VERIFIED și
se combina cu setul de evenimente ca și cum ar descrie aceeași măsurătoare. Acum ``stage_d.analyze`` compară
configurația completă a tabelului C cu cea a setului de evenimente (``context_compatibility``): orice câmp diferit
exclude descriptorii C din rezultatul combinat, iar raportul spune câmpul și cele două valori.

AC-37: baza de măsurători C (``measure_run``) compara numai versiunea și revizia nominale. Acum ea înregistrează
amprentele producătorului măsurătorilor brute și ale producătorului derivatelor; RESUME refuză alt producător (și o
bază fără înregistrare), deschiderea nu scrie nimic, iar citirea refuză derivatele regenerate de alt cod (sau le
etichetează, la cerere explicită).

DSR-09: starea VERIFIED / COMPATIBLE_ASSUMED a primei înregistrări a unei revizii se decidea după toate intrările
cache-ului, deci și ale altor revizii. Acum fiecare intrare își păstrează revizia, iar înregistrarea numără numai
intrările reviziei ei; intrările vechi, fără revizie, sunt tratate separat (originea cache-ului). Tabelul C urmează
aceeași regulă de acceptare ca setul de evenimente (``--accept-assumed-cache``), cu eticheta păstrată în raport.

Toate datele sunt sintetice (tonuri și zgomot generate aici). Producătorul „B” este simulat: aceeași versiune
nominală, altă implementare (funcții înlocuite) și amprenta pe care ar avea-o codul ei. Revizia „B” este o valoare
de probă a constantei de revizie. Testele nu importă nume noi la nivelul modulului: pe codul anterior fiecare test
eșuează la aserțiunea lui.
"""

import json
import sqlite3
from pathlib import Path

import numpy as np
import pytest

from phonolab import context as context_module
from phonolab import events as events_module
from phonolab import measure_run
from phonolab import stage_d as stage_d_module
from phonolab.context import load_context, measure_context, verify_provenance
from phonolab.measurement import MeasureConfig
from phonolab.stage_d import StageDError, analyze, collect_events, eventset_provenance, write_report

from test_remediere_l04 import ANALYSIS, population_root

CONFIG = MeasureConfig(resolutions_s=(0.016,))
MODES = ("isolated",)
VOLATILE = ("phases", "total_seconds", "checkpoint", "dataset_check")   # durate, căi, starea reutilizării


@pytest.fixture
def corpus(tmp_path):
    root, _ = population_root(tmp_path / "date", excluded=0)
    return root, load_context(root, splits=("train",))


def _table(corpus_, cache, config=CONFIG):
    return measure_context(corpus_, cache, config=config, splits=("train",), modes=MODES)


def _events(corpus_, cache, config=CONFIG):
    return collect_events(corpus_, cache, config=config, modes=MODES)


def _segments(eventset):
    return {str(item["segment_id"]): item for item in eventset.meta}


def _stable(report):
    return json.loads(json.dumps({k: v for k, v in report.items() if k not in VOLATILE}, default=str, sort_keys=True))


def _revision_b(monkeypatch):
    """Revizia de probă „B” (evenimente și măsurători C), după ce cache-urile conțin revizia curentă „A”."""
    monkeypatch.setattr(events_module, "EVENTS_REVISION", "B-proba")
    monkeypatch.setattr(stage_d_module, "EVENTS_REVISION", "B-proba")
    monkeypatch.setattr(context_module, "CONTEXT_REVISION", "B-proba")


# ------------------------------------------------------------------------------------------------ DSR-06

@pytest.mark.parametrize("changed", [{"window": "hann"}, {"hop_s": 0.002}], ids=["numai-fereastra", "numai-hopul"])
def test_dsr06_other_window_or_hop_is_excluded_from_the_combined_result_with_the_reason(tmp_path, corpus, changed):
    """Aceeași sursă, aceleași segmente, aceeași rezoluție nominală (16 ms); se schimbă numai fereastra, apoi numai
    hopul. Tabelul C este autentic (proveniență VERIFIED) și are alte valori decât tabelul cu setări identice, dar
    nu intră în rezultatul combinat: raportul spune câmpul diferit și cele două valori."""
    _, corpus_ = corpus
    eventset = _events(corpus_, tmp_path / "events.sqlite")
    other = _table(corpus_, tmp_path / "c_alt", MeasureConfig(resolutions_s=(0.016,), **changed))
    same = _table(corpus_, tmp_path / "c_same")
    assert verify_provenance(other, _segments(eventset))["status"] == "VERIFIED"      # tabel C autentic
    assert other.names == same.names and tuple(other.provenance["config"]["resolutions_s"]) == (0.016,)
    measured = (other.states == same.states) & np.isfinite(other.values) & np.isfinite(same.values)
    assert np.any(measured & (other.values != same.values))                         # altă măsurătoare, observabil
    report = analyze(eventset, context_table=other, **ANALYSIS)
    (field, value), = changed.items()
    assert report["aggregated"].get("status") == "CONFIG_INCOMPATIBLE"
    assert report["aggregated"]["compatibility"]["differences"] == {
        field: {"events": CONFIG.to_dict()[field], "stage_c": value}}
    assert field in report["aggregated"]["reason"]
    assert "features" not in report["aggregated"] and "held_out" not in report["aggregated"]
    assert "aggregated:" not in json.dumps(report, default=str)                     # nicăieri în analiza combinată
    write_report(report, tmp_path / "out")
    summary = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))
    assert summary["aggregated"]["status"] == "CONFIG_INCOMPATIBLE"
    assert summary["aggregated_compatibility"]["differences"] == report["aggregated"]["compatibility"]["differences"]


def test_dsr06_identical_settings_reach_the_d_analysis_and_report(tmp_path, corpus):
    """Control pozitiv: aceleași setări efective -> descriptorii C intră în descompunere (descoperire și held-out),
    în analiza combinată și în raportul scris, cu compatibilitatea COMPATIBLE."""
    _, corpus_ = corpus
    eventset = _events(corpus_, tmp_path / "events.sqlite")
    table = _table(corpus_, tmp_path / "c_same")
    report = analyze(eventset, context_table=table, **ANALYSIS)
    aggregated = report["aggregated"]
    descriptors = [n for n in table.names if not stage_d_module.is_evidence(n)]
    assert aggregated.get("compatibility") == "COMPATIBLE" and aggregated.get("provenance_status") == "VERIFIED"
    assert report["aggregated_compatibility"]["differences"] == {}
    assert sorted(aggregated["features"]) == sorted(descriptors) and descriptors
    assert "held_out" in aggregated
    combined = json.dumps({k: v for k, v in report.items() if k != "aggregated"}, default=str)
    assert "aggregated:" in combined                                              # și în analiza combinată
    write_report(report, tmp_path / "out")
    summary = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))
    assert summary["aggregated"]["compatibility"] == "COMPATIBLE" and "summary" in summary["aggregated"]
    written = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "out").iterdir() if p.suffix in (".json", ".csv"))
    assert all(name in written for name in descriptors)


# ------------------------------------------------------------------------------------------------ DSR-09

def test_dsr09_first_b_measurement_in_an_a_only_base_has_the_status_of_an_empty_base(tmp_path, corpus, monkeypatch):
    """O bază cu numai revizia A; prima scriere B are același statut ca aceeași măsurătoare B scrisă într-o bază
    goală (evenimente și măsurători C), cu numărătorile reviziei B. Înregistrarea A rămâne neschimbată."""
    _, corpus_ = corpus
    revision_a = events_module.EVENTS_REVISION
    events_a = _events(corpus_, tmp_path / "mixt.sqlite")
    table_a = _table(corpus_, tmp_path / "c_mixt")
    assert events_a.stats["producer_check"] == table_a.provenance["producer_check"] == "VERIFIED"
    _revision_b(monkeypatch)
    mixed, empty = _events(corpus_, tmp_path / "mixt.sqlite"), _events(corpus_, tmp_path / "gol.sqlite")
    table_mixed, table_empty = _table(corpus_, tmp_path / "c_mixt"), _table(corpus_, tmp_path / "c_gol")
    for name, a_base, b_base in (("evenimente", mixed.stats, empty.stats),
                                 ("C", table_mixed.provenance, table_empty.provenance)):
        assert a_base["producer_check"] == b_base["producer_check"] == "VERIFIED", name
        assert a_base["producer_record"] == b_base["producer_record"], name
        assert (a_base["producer_record"]["entries_at_record"], a_base["producer_record"]["cache_origin"]) == (0, "VERIFIED")
    assert eventset_provenance(mixed)["status"] == eventset_provenance(empty)["status"] == "VERIFIED"
    assert verify_provenance(table_mixed, _segments(mixed))["status"] == "VERIFIED"
    with sqlite3.connect(tmp_path / "mixt.sqlite") as connection:
        records = dict((r[0], r[1:]) for r in connection.execute(
            "SELECT revision, recorded_status, entries_at_record FROM producer_v2"))
        counts = dict(connection.execute("SELECT revision, COUNT(*) FROM events GROUP BY revision"))
    assert records == {revision_a: ("VERIFIED", 0), "B-proba": ("VERIFIED", 0)}
    assert counts == {revision_a: len(events_a.meta), "B-proba": len(mixed.meta)}
    # raportul după reluare (a doua colectare în baza mixtă: totul reutilizat) = rularea de la zero
    resumed = _events(corpus_, tmp_path / "mixt.sqlite")
    assert resumed.stats["reused"] == len(resumed.meta) and resumed.stats.get("computed", 0) == 0
    table_resumed = _table(corpus_, tmp_path / "c_mixt")
    r = analyze(resumed, context_table=table_resumed, provenance="require", **ANALYSIS)
    z = analyze(empty, context_table=table_empty, provenance="require", **ANALYSIS)
    assert r["aggregated"].get("provenance_status") == "VERIFIED" and r["aggregated"]["features"]
    assert _stable(r) == _stable(z)


def _pre_l15(path: Path, table: str, *, records: bool) -> None:
    """Rescrie un cache în formatul de dinainte de L15: intrări fără coloana ``revision``, ``producer_v2`` fără
    ``counting``, fără ``cache_origin``; ``records=False``: și fără nicio înregistrare a producătorului (D10)."""
    schema = {"events": "key TEXT PRIMARY KEY, mode TEXT, blob BLOB",
              "measures": "key TEXT PRIMARY KEY, layout TEXT, mode TEXT, identity TEXT, vals BLOB, states BLOB, support BLOB"}
    columns = ", ".join(part.split()[0] for part in schema[table].split(", "))
    with sqlite3.connect(path) as connection:
        connection.execute(f"CREATE TABLE old_{table} ({schema[table]})")
        connection.execute(f"INSERT INTO old_{table} SELECT {columns} FROM {table}")
        connection.execute(f"DROP TABLE {table}")
        connection.execute(f"ALTER TABLE old_{table} RENAME TO {table}")
        connection.execute("DROP TABLE IF EXISTS cache_origin")
        connection.execute("CREATE TABLE old_v2 (revision TEXT PRIMARY KEY, code TEXT, recorded_status TEXT, "
                           "entries_at_record INTEGER)")
        connection.execute("INSERT INTO old_v2 SELECT revision, code, recorded_status, entries_at_record FROM producer_v2")
        connection.execute("DROP TABLE producer_v2")
        connection.execute("ALTER TABLE old_v2 RENAME TO producer_v2")
        if not records:
            connection.execute("DROP TABLE producer_v2")
            connection.execute("DROP TABLE producer")


def test_dsr09_old_entries_without_complete_provenance(tmp_path, corpus, monkeypatch):
    """Intrări vechi (fără revizia stocată): (1) cache scris de codul D10–L14, cu A înregistrat VERIFIED pe un cache
    gol -> intrările vechi au producători înregistrați, B este VERIFIED, A rămâne VERIFIED; (2) cache cu intrări și
    fără nicio înregistrare (înainte de D10) -> originea lor nu este verificată, prima înregistrare este
    COMPATIBLE_ASSUMED (raportată ca atare), nu VERIFIED; (3) o înregistrare B scrisă înainte de L15 ca
    COMPATIBLE_ASSUMED din cauza intrărilor A își păstrează statutul (nu este reinterpretată) și spune cum a fost
    numărată."""
    _, corpus_ = corpus
    n = len(_events(corpus_, tmp_path / "vechi.sqlite").meta)
    _events(corpus_, tmp_path / "fara.sqlite")
    _pre_l15(tmp_path / "vechi.sqlite", "events", records=True)
    _pre_l15(tmp_path / "fara.sqlite", "events", records=False)
    # (1) A rămâne VERIFIED; intrările vechi sunt numărate separat, nu ca intrări ale reviziei
    again = _events(corpus_, tmp_path / "vechi.sqlite")
    assert again.stats["producer_check"] == "VERIFIED" and again.stats["reused"] == n
    assert again.stats["producer_record"]["cache_origin"] == "VERIFIED"
    cache = events_module.EventCache(tmp_path / "vechi.sqlite")
    counts = cache.verify_producer()
    cache.close()
    assert (counts["entries"], counts["unattributed_entries"]) == (0, n)          # n intrări vechi, fără revizie
    _revision_b(monkeypatch)
    b_old = _events(corpus_, tmp_path / "vechi.sqlite")
    assert b_old.stats["producer_check"] == "VERIFIED" and b_old.stats["producer_record"]["entries_at_record"] == 0
    # (2) fără înregistrare: originea intrărilor nu este verificată -> COMPATIBLE_ASSUMED, explicit
    b_none = _events(corpus_, tmp_path / "fara.sqlite")
    assert b_none.stats["producer_check"] == "COMPATIBLE_ASSUMED"
    assert b_none.stats["producer_record"]["cache_origin"] == "COMPATIBLE_ASSUMED"
    assert b_none.stats["producer_record"]["entries_at_record"] == 0                # nicio intrare B: n vechi
    assert eventset_provenance(b_none)["status"] == "COMPATIBLE_ASSUMED"
    # (3) înregistrare veche, numărată pe tot cache-ul: păstrată, cu modul de numărare
    with sqlite3.connect(tmp_path / "vechi.sqlite") as connection:
        connection.execute("DELETE FROM producer_v2 WHERE revision = 'B-proba'")
        connection.execute("UPDATE producer_v2 SET counting = NULL")
        connection.execute("INSERT INTO producer_v2 (revision, code, recorded_status, entries_at_record) "
                           "SELECT 'B-proba', code, 'COMPATIBLE_ASSUMED', ? FROM producer WHERE revision = 'B-proba'", (n,))
    kept = _events(corpus_, tmp_path / "vechi.sqlite")
    assert kept.stats["producer_check"] == "COMPATIBLE_ASSUMED"
    assert kept.stats["producer_record"]["counting"].endswith("(before L15)")
    assert kept.stats["producer_record"]["entries_at_record"] == n


def _assumed_table(corpus_, tmp_path):
    """Un tabel C COMPATIBLE_ASSUMED: cache cu intrări și fără înregistrare a producătorului (înainte de D10)."""
    _table(corpus_, tmp_path / "c_asumat")
    _pre_l15(tmp_path / "c_asumat" / "measures.sqlite", "measures", records=False)
    table = _table(corpus_, tmp_path / "c_asumat")
    assert table.provenance["producer_check"] == "COMPATIBLE_ASSUMED"
    return table


def test_dsr09_accept_assumed_cache_gives_the_same_decision_for_the_event_set_and_the_c_descriptors(
        tmp_path, corpus, monkeypatch):
    """Matricea deciziilor, prin funcția apelată de CLI: EventSet și tabel C, fiecare VERIFIED sau
    COMPATIBLE_ASSUMED, cu opțiunea dezactivată (``require``) și activată (``require_or_assumed``). Aceeași regulă
    pentru amândouă: asumatul este admis numai cu opțiunea și își păstrează eticheta în raport."""
    _, corpus_ = corpus
    verified = _events(corpus_, tmp_path / "ev.sqlite")
    _events(corpus_, tmp_path / "ev_asumat.sqlite")
    _pre_l15(tmp_path / "ev_asumat.sqlite", "events", records=False)
    assumed = _events(corpus_, tmp_path / "ev_asumat.sqlite")
    assert eventset_provenance(assumed)["status"] == "COMPATIBLE_ASSUMED"
    table_verified, table_assumed = _table(corpus_, tmp_path / "c_ok"), _assumed_table(corpus_, tmp_path)
    decisions = {}
    for mode in ("require", "require_or_assumed"):
        for e_name, eventset in (("VERIFIED", verified), ("COMPATIBLE_ASSUMED", assumed)):
            for c_name, table in (("VERIFIED", table_verified), ("COMPATIBLE_ASSUMED", table_assumed)):
                try:
                    report = analyze(eventset, context_table=table, provenance=mode, **ANALYSIS)
                except StageDError as error:
                    assert "event set provenance COMPATIBLE_ASSUMED" in str(error)
                    decisions[(mode, e_name, c_name)] = ("EventSet refuzat", None)
                    continue
                aggregated = report["aggregated"]
                assert report["aggregated_provenance"]["status"] == c_name
                decisions[(mode, e_name, c_name)] = (
                    report["events_provenance"]["status"],
                    aggregated.get("provenance_status") if "features" in aggregated else aggregated.get("status"))
    assert decisions == {
        ("require", "VERIFIED", "VERIFIED"): ("VERIFIED", "VERIFIED"),
        ("require", "VERIFIED", "COMPATIBLE_ASSUMED"): ("VERIFIED", "PROVENANCE_COMPATIBLE_ASSUMED"),
        ("require", "COMPATIBLE_ASSUMED", "VERIFIED"): ("EventSet refuzat", None),
        ("require", "COMPATIBLE_ASSUMED", "COMPATIBLE_ASSUMED"): ("EventSet refuzat", None),
        ("require_or_assumed", "VERIFIED", "VERIFIED"): ("VERIFIED", "VERIFIED"),
        ("require_or_assumed", "VERIFIED", "COMPATIBLE_ASSUMED"): ("VERIFIED", "COMPATIBLE_ASSUMED"),
        ("require_or_assumed", "COMPATIBLE_ASSUMED", "VERIFIED"): ("COMPATIBLE_ASSUMED", "VERIFIED"),
        ("require_or_assumed", "COMPATIBLE_ASSUMED", "COMPATIBLE_ASSUMED"): ("COMPATIBLE_ASSUMED", "COMPATIBLE_ASSUMED"),
    }
    # eticheta COMPATIBLE_ASSUMED rămâne în raportul scris
    report = analyze(verified, context_table=table_assumed, provenance="require_or_assumed", **ANALYSIS)
    write_report(report, tmp_path / "out")
    summary = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))
    assert summary["aggregated"]["provenance_status"] == "COMPATIBLE_ASSUMED"
    assert summary["aggregated"]["acceptance"] == {"accepted": True, "status": "COMPATIBLE_ASSUMED",
                                                   "rule": "require_or_assumed", "accept_assumed_cache": True,
                                                   "label": "COMPATIBLE_ASSUMED"}
    assert summary["aggregated_provenance"]["status"] == "COMPATIBLE_ASSUMED"


def _run_cli(root, work, out, capsys, *extra):
    from phonolab.cli import main

    main(["stage-d", "--dataset", str(root), "--events", str(work / "events.npz"), "--event-cache",
          str(work / "cache.sqlite"), "--checkpoint", str(work / "ckpt"), "--output", str(out), "--mode", "isolated",
          "--config", json.dumps({"resolutions_s": [0.016]}), "--min-units", "2", "--bootstrap", "4",
          "--test-bootstrap", "4", "--no-cancellation", "--no-profiles", "--no-synthetic-audits", *extra])
    capsys.readouterr()
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    files = {p.name: p.read_bytes() for p in sorted(out.iterdir()) if p.name != "summary.json"}
    return summary, {k: v for k, v in summary.items() if k not in VOLATILE}, files


def test_dsr09_cli_option_on_and_off_and_resume_equals_a_run_from_scratch(tmp_path, corpus, capsys):
    """CLI ``stage-d`` cu un tabel C COMPATIBLE_ASSUMED: fără ``--accept-assumed-cache`` descriptorii C sunt excluși
    cu motivul; cu opțiunea intră, etichetați COMPATIBLE_ASSUMED. Reluarea (același cache, același checkpoint) dă
    același raport ca o rulare de la zero pe aceleași intrări."""
    root, corpus_ = corpus
    table = _assumed_table(corpus_, tmp_path)
    table.save(tmp_path / "c.npz")
    work, fresh = tmp_path / "lucru", tmp_path / "zero"
    work.mkdir(), fresh.mkdir()
    off, _, _ = _run_cli(root, work, tmp_path / "o1", capsys, "--context-table", str(tmp_path / "c.npz"))
    assert off["aggregated"]["status"] == "PROVENANCE_COMPATIBLE_ASSUMED" and "summary" not in off["aggregated"]
    on, on_stable, on_files = _run_cli(root, work, tmp_path / "o2", capsys, "--context-table", str(tmp_path / "c.npz"),
                                       "--accept-assumed-cache")
    assert on["aggregated"].get("provenance_status") == "COMPATIBLE_ASSUMED" and "summary" in on["aggregated"]
    assert on["aggregated"]["acceptance"]["accept_assumed_cache"] is True
    resumed, resumed_stable, resumed_files = _run_cli(root, work, tmp_path / "o3", capsys, "--context-table",
                                                      str(tmp_path / "c.npz"), "--accept-assumed-cache")
    assert any(name.endswith("_resumed") for name in resumed["phases"])
    scratch, scratch_stable, scratch_files = _run_cli(root, fresh, tmp_path / "o4", capsys, "--context-table",
                                                      str(tmp_path / "c.npz"), "--accept-assumed-cache")
    assert not any(name.endswith("_resumed") for name in scratch["phases"])
    assert resumed_stable == scratch_stable == on_stable and resumed_files == scratch_files == on_files


def test_dsr09_demonstrated_incompatibility_is_refused_even_with_the_option(tmp_path, corpus):
    """Cu opțiunea activată: un tabel C cu altă fereastră (DSR-06), un tabel C al altui producător și un set de
    evenimente al altui producător sunt respinse; opțiunea admite numai COMPATIBLE_ASSUMED."""
    _, corpus_ = corpus
    eventset = _events(corpus_, tmp_path / "ev.sqlite")
    other_window = _table(corpus_, tmp_path / "c_hann", MeasureConfig(resolutions_s=(0.016,), window="hann"))
    report = analyze(eventset, context_table=other_window, provenance="require_or_assumed", **ANALYSIS)
    assert report["aggregated"].get("status") == "CONFIG_INCOMPATIBLE" and "features" not in report["aggregated"]
    other_producer = _table(corpus_, tmp_path / "c_prod")
    other_producer.provenance["producer"] = "f" * 64
    report = analyze(eventset, context_table=other_producer, provenance="require_or_assumed", **ANALYSIS)
    assert report["aggregated"]["status"] == "PROVENANCE_PRODUCER_CHANGED" and "features" not in report["aggregated"]
    assert report["aggregated"]["provenance"].get("acceptance", {}).get("accepted") is False
    eventset.stats["producer"] = "f" * 64
    with pytest.raises(StageDError, match="PRODUCER_CHANGED"):
        analyze(eventset, provenance="require_or_assumed", **ANALYSIS)


# ------------------------------------------------------------------------------------------------ AC-37

AC_CONFIG = MeasureConfig(resolutions_s=(0.008,))


def _slopes(stored):
    return np.concatenate([np.ravel(np.asarray(track["frequency"]["slope_hz_per_s"], dtype=float))
                           for result in stored["resolutions"] for track in result["tracks"]])


def _meta(results):
    with sqlite3.connect(results / measure_run.DATABASE) as connection:
        return (connection.execute("SELECT key, value FROM meta ORDER BY key").fetchall(),
                connection.execute("SELECT id, pcm_hash, payload FROM records ORDER BY id").fetchall())


def _producer_b(monkeypatch):
    """Producătorul B: aceeași ``__version__`` și ``MEASUREMENT_REVISION``, altă implementare a datelor brute
    (``describe``) și a derivatelor (``trajectory_fits``), cu amprentele pe care le-ar avea codul lui."""
    describe, fits = measure_run.describe, measure_run.trajectory_fits

    def describe_b(analysis):
        out = describe(analysis)
        out["unresolved_points"] += 1000
        return out

    def fits_b(*args, **kwargs):
        out = fits(*args, **kwargs)
        out["frequency"] = {**out["frequency"], "slope": np.asarray(out["frequency"]["slope"]) * 2.0 + 1.0}
        return out

    monkeypatch.setattr(measure_run, "describe", describe_b)
    monkeypatch.setattr(measure_run, "trajectory_fits", fits_b)
    monkeypatch.setattr(measure_run, "PRODUCER_KEYS", {"raw_producer": lambda: "b" * 64,
                                                       "derived_producer": lambda: "c" * 64}, raising=False)


@pytest.fixture
def ac_base(tmp_path):
    from phonolab.dataset import load_dataset, make_synthetic_dataset

    root = make_synthetic_dataset(tmp_path / "data", speakers=3, repeats=1)
    ids = [record.id for record in load_dataset(root).records]
    results = tmp_path / "m"
    first = measure_run.measure_dataset(root, results, config=AC_CONFIG, limit=3)
    assert first["measured_now"] == 3
    return root, results, ids


def test_ac37_resume_by_another_producer_of_the_same_version_is_refused(ac_base, monkeypatch):
    """RESUME cu producătorul B (aceeași versiune nominală) este refuzat înainte de orice scriere: cheia și
    proveniența bazei sunt aceleași înainte și după. Control: redeschisă cu producătorul original, baza se reia și
    dă aceleași valori."""
    root, results, ids = ac_base
    before = _meta(results)
    a_raw = measure_run.load_measurement(results, ids[0], derived=False)
    a_slopes = _slopes(measure_run.load_measurement(results, ids[0]))
    _producer_b(monkeypatch)
    with pytest.raises(measure_run.MeasureResumeError, match="producer"):
        measure_run.measure_dataset(root, results, config=AC_CONFIG, limit=5)
    assert _meta(results) == before                                    # nimic scris: meta și înregistrări
    monkeypatch.undo()
    resumed = measure_run.measure_dataset(root, results, config=AC_CONFIG, limit=5)
    assert (resumed["measured_now"], resumed["resumed_skipped"]) == (2, 3)
    assert resumed["producers"]["status"] == {"raw_producer": "VERIFIED", "derived_producer": "VERIFIED"}
    again = measure_run.load_measurement(results, ids[0])
    assert again["provenance"]["status"] == "VERIFIED"
    assert np.array_equal(_slopes(again), a_slopes, equal_nan=True)
    assert measure_run.load_measurement(results, ids[0], derived=False)["unresolved_points"] == a_raw["unresolved_points"]


def test_ac37_reading_an_old_measurement_that_needs_regenerated_derivatives(ac_base, monkeypatch):
    """Citirea unei măsurători A cu producătorul B: derivatele ar fi regenerate de alt cod -> refuz; valorile brute
    se citesc, cu statutul raportat; acceptarea explicită etichetează rezultatul (și derivatele diferă observabil).
    Control: cu producătorul original, aceleași valori ca înainte, VERIFIED."""
    _, results, ids = ac_base
    a_slopes = _slopes(measure_run.load_measurement(results, ids[0]))
    before = _meta(results)
    _producer_b(monkeypatch)
    with pytest.raises(measure_run.MeasureResumeError, match="derived"):
        measure_run.load_measurement(results, ids[0])
    raw = measure_run.load_measurement(results, ids[0], derived=False)
    assert raw["provenance"]["raw_producer"] == "CHANGED" and raw["provenance"]["status"] == "RAW_PRODUCER_CHANGED"
    labelled = measure_run.load_measurement(results, ids[0], accept_other_derivation=True)
    assert labelled["provenance"]["status"] == "DERIVED_BY_OTHER_PRODUCER"
    assert not np.array_equal(_slopes(labelled), a_slopes, equal_nan=True)
    assert _meta(results) == before
    monkeypatch.undo()
    control = measure_run.load_measurement(results, ids[0])
    assert control["provenance"]["status"] == "VERIFIED"
    assert np.array_equal(_slopes(control), a_slopes, equal_nan=True)


def test_ac37_base_without_a_producer_record_gets_an_explicit_status(ac_base):
    """O bază scrisă înainte de L15 (fără amprentele producătorilor): reluarea este refuzată (NOT_RECORDED),
    citirea derivatelor cere acceptare explicită, iar deschiderea nu-i adaugă nicio amprentă."""
    root, results, ids = ac_base
    with sqlite3.connect(results / measure_run.DATABASE) as connection:
        connection.execute("DELETE FROM meta WHERE key IN ('raw_producer', 'derived_producer')")
    before = _meta(results)
    with pytest.raises(measure_run.MeasureResumeError, match="NOT_RECORDED"):
        measure_run.measure_dataset(root, results, config=AC_CONFIG, limit=5)
    with pytest.raises(measure_run.MeasureResumeError, match="NOT_RECORDED"):
        measure_run.load_measurement(results, ids[0])
    labelled = measure_run.load_measurement(results, ids[0], accept_other_derivation=True)
    assert labelled["provenance"]["status"] == "DERIVED_BY_OTHER_PRODUCER"
    assert labelled["provenance"]["derived_producer"] == "NOT_RECORDED"
    assert _meta(results) == before


def test_ac37_resumed_base_equals_a_base_measured_from_scratch(ac_base, tmp_path):
    """Baza reluată (3 + 2 înregistrări) = baza măsurată de la zero (5): aceleași payload-uri, aceeași meta,
    aceleași producători; citirile dau aceleași valori și același statut."""
    root, results, ids = ac_base
    measure_run.measure_dataset(root, results, config=AC_CONFIG, limit=5)
    scratch = tmp_path / "zero"
    measure_run.measure_dataset(root, scratch, config=AC_CONFIG, limit=5)
    (meta_r, rows_r), (meta_s, rows_s) = _meta(results), _meta(scratch)
    assert meta_r == meta_s and {k for k, _ in meta_r} >= {"raw_producer", "derived_producer"}
    assert rows_r == rows_s and len(rows_r) == 5
    for record_id in ids[:5]:
        r, s = measure_run.load_measurement(results, record_id), measure_run.load_measurement(scratch, record_id)
        assert r["provenance"]["status"] == s["provenance"]["status"] == "VERIFIED"
        assert np.array_equal(_slopes(r), _slopes(s), equal_nan=True)
