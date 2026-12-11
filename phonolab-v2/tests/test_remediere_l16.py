"""Lotul L16 al remedierii (AUDIT_COMPLET.md: AC-35, AC-36, DSR-20).

AC-35: payload-ul unei măsurători C păstra numai ``unresolved_points`` și coloanele pe punct; ``ambiguous_points``,
``cross_resolution`` (stările pe fiecare rezoluție) și eticheta ``causal`` se pierdeau la salvare. Acum payload-ul are
o versiune de schemă și păstrează diagnosticul; ``load_measurement`` îl verifică față de coloanele pe punct
(``diagnostics``: STORED). Un payload scris înainte de L16 primește un statut explicit:
RECOMPUTED_FROM_POINT_COLUMNS (aceleași funcții pe coloanele stocate, verificate față de totalurile stocate) sau
NOT_RECOVERABLE (``None``, nu valori implicite).

AC-36: o reluare limitată (``limit`` / ``splits``) verifica PCM-ul numai al înregistrărilor selectate, dar actualiza
metadatele tuturor rândurilor. Un rând neselectat, cu alt PCM sub același identificator, primea astfel metadatele
noului audio peste măsurătoarea veche. Acum PCM-ul fiecărui rând stocat este verificat înainte de orice scriere:
RESUME este refuzat sau, la cerere explicită (``invalidate_changed``), rândul este arhivat cu identitatea și
metadatele lui vechi și eliminat; reluarea care îl include îl măsoară din nou.

DSR-20: amprenta producătorului acoperea numai evenimentele brute; proprietățile derivate (``segment_features``,
``trajectory``, grupurile din ``GroupLedger``) nu aveau producător. Un NPZ ale cărui derivate erau calculate de alt cod
rămânea VERIFIED și era reutilizat. Acum setul de evenimente înregistrează amprenta producătorului derivatelor
(``features_producer``), verificată separat de cea a evenimentelor brute; registrul grupurilor este cheiat și după ea.

Toate datele sunt sintetice (tonuri generate aici). În proba DSR-20 cu mecanismul normal al amprentei, implementarea
unei proprietăți derivate (``apc``, în ``trajectory.phase_properties``) este modificată într-o copie a arborelui
testat, rulată în subproces: amprenta este calculată de sistem din sursă, nu injectată. Testele nu importă nume noi
la nivelul modulului: pe codul anterior fiecare test eșuează la aserțiunea lui.
"""

import inspect
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

import phonolab
from phonolab import crossres
from phonolab import events as events_module
from phonolab import measure_run
from phonolab import stage_d as stage_d_module
from phonolab.context import load_context
from phonolab.dataset import load_dataset, make_synthetic_dataset
from phonolab.measurement import MeasureConfig, analyze
from phonolab.stage_d import EventSet, StageDError, analyze as analyze_d, collect_events, eventset_provenance
from phonolab.tracking import describe

from test_remediere_l04 import ANALYSIS, population_root

RATE = 16000
T = np.arange(int(0.6 * RATE)) / RATE
#: AC-35: două perechi de tonuri neseparabile la ferestrele scurte. Cu configurația de mai jos, fiecare are 21 de
#: puncte marcate (cross_flags != 0), dar cu alte stări (MIXTURE / AMBIGUOUS / ALTERNATIVES) și pe alte rezoluții
PAIRS = {"1.wav": 0.3 * np.cos(2 * np.pi * 1000 * T) + 0.24 * np.cos(2 * np.pi * 1045 * T),
         "2.wav": 0.3 * np.cos(2 * np.pi * 1000 * T) + 0.27 * np.cos(2 * np.pi * 1046 * T)}
MULTI = dict(resolutions_s=(0.004, 0.016, 0.064, 0.128, 0.24), window="blackman-harris")
AC36_CONFIG = MeasureConfig(resolutions_s=(0.008,))
COLUMNS = ("id", "pcm_hash", "config_key", "split", "label", "sample_rate", "seconds", "payload", "summary",
           "metadata", "metadata_hash")


# ------------------------------------------------------------------------------------------------------ AC-35

def _pair_dataset(root_dir):
    root = make_synthetic_dataset(root_dir, speakers=3, repeats=1, labels=("a",))
    for name, x in PAIRS.items():
        wavfile.write(root / "wav" / name, RATE, np.rint(x * 32767).astype(np.int16))
    return root


@pytest.fixture(scope="module")
def ac35(tmp_path_factory):
    """Aceeași bază sintetică, măsurată centrat și cauzal; descrierea înainte de salvare din același PCM."""
    out = {}
    for alignment in ("centered", "causal"):
        tmp = tmp_path_factory.mktemp(f"ac35_{alignment}")
        root = _pair_dataset(tmp / "data")
        config = MeasureConfig(alignment=alignment, **MULTI)
        measure_run.measure_dataset(root, tmp / "m", config=config, limit=2)
        before = {}
        for record in load_dataset(root).records[:2]:
            audio = record.load()
            before[record.id] = describe(analyze(np.asarray(audio.samples, np.float64), audio.sample_rate, config))
        out[alignment] = (tmp / "m", before)
    return out


def _marked(described):
    return sum(int(np.sum(np.asarray(track["arrays"]["cross_flags"]) != 0))
               for result in described["resolutions"] for track in result["tracks"])


def _point_statuses(described):
    """Asocierea stare -> punct: pe rezoluție și pistă, cuvintele ``cross`` și flagurile ``cross_flags``."""
    return [[(tuple(crossres.from_words(track["arrays"]["cross"])),
              tuple(np.asarray(track["arrays"]["cross_flags"]).astype(int).tolist())) for track in result["tracks"]]
            for result in described["resolutions"]]


def test_ac35_equal_marked_totals_with_different_diagnostics_survive_save_and_load(ac35):
    """Două înregistrări cu același număr total de puncte marcate, dar alte stări pe alte rezoluții: după salvare
    și ``load_measurement`` (cu și fără derivate), stările pe rezoluție, totalurile, eticheta cauzală și asocierea
    fiecărei stări cu punctul ei sunt cele dinainte de salvare. Un contor total egal nu le-ar deosebi."""
    results, before = ac35["centered"]
    ids = sorted(before)
    first, second = (before[i] for i in ids)
    assert _marked(first) == _marked(second) > 0                         # premisa: același total marcat
    assert first["cross_resolution"] != second["cross_resolution"]       # ... cu alte diagnostice
    for record_id in ids:
        for derived in (True, False):
            loaded = measure_run.load_measurement(results, record_id, derived=derived)
            assert (loaded.get("diagnostics") or {}).get("status") == "STORED"
            assert loaded.get("cross_resolution") == before[record_id]["cross_resolution"]
            assert loaded.get("ambiguous_points") == before[record_id]["ambiguous_points"]
            assert loaded.get("unresolved_points") == before[record_id]["unresolved_points"]
            assert loaded.get("causal") is False
        assert _point_statuses(measure_run.load_measurement(results, record_id)) == _point_statuses(before[record_id])
    loaded = [measure_run.load_measurement(results, record_id) for record_id in ids]
    assert loaded[0].get("cross_resolution") != loaded[1].get("cross_resolution")


def test_ac35_causal_stream_keeps_its_label_and_its_statuses(ac35):
    """Flux cauzal: ``causal`` True și stările pe rezoluție ale motorului cauzal trec neschimbate prin salvare."""
    results, before = ac35["causal"]
    for record_id, described in before.items():
        assert described["causal"] is True
        loaded = measure_run.load_measurement(results, record_id)
        assert loaded.get("causal") is True
        assert loaded.get("cross_resolution") == described["cross_resolution"]
        assert loaded.get("ambiguous_points") == described["ambiguous_points"]
        assert (loaded.get("diagnostics") or {}).get("status") == "STORED"
        assert _point_statuses(loaded) == _point_statuses(described)


def _rewrite_payload(results, record_id, change):
    with sqlite3.connect(results / measure_run.DATABASE) as connection:
        blob = connection.execute("SELECT payload FROM records WHERE id = ?", (record_id,)).fetchone()[0]
        stored = measure_run.unpack(blob)
        change(stored)
        connection.execute("UPDATE records SET payload = ? WHERE id = ?", (measure_run.pack(stored), record_id))


def _pre_l16(stored):
    for key in ("payload_schema", "ambiguous_points", "cross_resolution", "causal"):
        stored.pop(key, None)


def _snapshot(results):
    with sqlite3.connect(results / measure_run.DATABASE) as connection:
        return (connection.execute("SELECT key, value FROM meta ORDER BY key").fetchall(),
                connection.execute("SELECT * FROM records ORDER BY id").fetchall())


@pytest.mark.parametrize("alignment", ["centered", "causal"])
def test_ac35_payload_written_before_l16_gets_an_explicit_status(ac35, tmp_path, alignment):
    """Un payload fără diagnostic (scris înainte de L16): stările fiecărui punct sunt stocate, deci diagnosticul se
    recalculează din coloane (RECOMPUTED_FROM_POINT_COLUMNS, cu sursa fiecărei valori) și este cel dinainte de
    salvare; ``causal`` vine din configurația stocată. Un payload vechi ale cărui totaluri stocate contrazic coloanele
    este NOT_RECOVERABLE (valori ``None``, nu implicite). O schemă necunoscută este refuzată. Citirea nu scrie nimic."""
    source, before = ac35[alignment]
    results = tmp_path / "m"
    shutil.copytree(source, results)
    record_id = sorted(before)[0]
    _rewrite_payload(results, record_id, _pre_l16)
    snapshot = _snapshot(results)
    loaded = measure_run.load_measurement(results, record_id, derived=False)
    diagnostics = loaded.get("diagnostics") or {}
    assert diagnostics.get("status") == "RECOMPUTED_FROM_POINT_COLUMNS" and diagnostics.get("schema") is None
    assert set(diagnostics.get("sources") or {}) == {"unresolved_points", "ambiguous_points", "cross_resolution", "causal"}
    assert loaded.get("cross_resolution") == before[record_id]["cross_resolution"]
    assert loaded.get("ambiguous_points") == before[record_id]["ambiguous_points"]
    assert loaded.get("causal") is (alignment == "causal")
    assert _snapshot(results) == snapshot
    # totaluri stocate în contradicție cu coloanele: nimic nu se recuperează, nimic nu primește o valoare implicită
    _rewrite_payload(results, record_id, lambda s: s.update(unresolved_points=s["unresolved_points"] + 1))
    broken = measure_run.load_measurement(results, record_id, derived=False)
    assert (broken.get("diagnostics") or {}).get("status") == "NOT_RECOVERABLE"
    assert broken.get("ambiguous_points") is None and broken.get("cross_resolution") is None
    assert "causal" in broken and broken["causal"] is None
    _rewrite_payload(results, record_id, lambda s: s.update(payload_schema=99))
    with pytest.raises(measure_run.MeasureResumeError, match="schema"):
        measure_run.load_measurement(results, record_id, derived=False)


# ------------------------------------------------------------------------------------------------------ AC-36

def _rows(results):
    with sqlite3.connect(Path(results) / measure_run.DATABASE) as connection:
        return {row[0]: row for row in connection.execute(f"SELECT {', '.join(COLUMNS)} FROM records")}


def _wav(root, record_id):
    return root / "wav" / record_id.split("/")[-1]


def _move_b(root):
    """B trece la vorbitorul 1 (partiția val): splitul, vorbitorul și grupul se schimbă, identificatorul rămâne."""
    for name in ("transcript.txt", "transcript.csv"):
        lines = (root / name).read_text(encoding="utf-8").splitlines()
        lines = [line.replace("synthetic-0-000", "synthetic-0-001").replace("|train", "|val")
                 if line.startswith("2.wav") else line for line in lines]
        (root / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _change(root, scenario, a, b):
    if scenario == "copy_of_a":                    # B devine copia lui A, sub același identificator
        shutil.copy(_wav(root, a), _wav(root, b))
    elif scenario == "new_pcm_new_split":          # alt PCM și altă partiție
        rate, pcm = wavfile.read(_wav(root, a))
        wavfile.write(_wav(root, b), rate, (pcm // 2).astype(np.int16))
        _move_b(root)
    elif scenario == "same_pcm_new_split":         # martor: același PCM, metadate schimbate
        _move_b(root)


@pytest.fixture
def ac36(tmp_path):
    root = make_synthetic_dataset(tmp_path / "data", speakers=3, repeats=1)
    records = load_dataset(root).records
    a, b = records[0].id, records[1].id
    results = tmp_path / "m"
    first = measure_run.measure_dataset(root, results, config=AC36_CONFIG, limit=2)
    assert first["measured_now"] == 2
    return tmp_path, root, results, a, b


def _decoded(rows):
    """Conținutul bazei, fără durata de calcul: payload decodat (structură și tablouri), sumar, metadate."""
    out = {}
    for record_id, row in rows.items():
        values = dict(zip(COLUMNS, row))
        payload = measure_run.unpack(values.pop("payload"))
        out[record_id] = (values, json.dumps(payload, sort_keys=True, default=lambda a: np.asarray(a).tolist()))
    return out


def _assert_equals_scratch(tmp_path, root, results):
    fresh = tmp_path / "zero"
    measure_run.measure_dataset(root, fresh, config=AC36_CONFIG, limit=2)
    assert _decoded(_rows(results)) == _decoded(_rows(fresh))


@pytest.mark.parametrize("scenario", ["copy_of_a", "new_pcm_new_split"])
def test_ac36_partial_resume_refuses_before_writing_when_an_unselected_record_changed(ac36, scenario):
    """PCM-ul lui B schimbat (același identificator); reluare care procesează numai A: refuzată înainte de orice
    scriere. Rândul B rămâne octet cu octet cel vechi (hash, split, metadate, măsurătoare): nu primește identitatea sau
    metadatele noului audio."""
    tmp_path, root, results, a, b = ac36
    before, snapshot = _rows(results), _snapshot(results)
    _change(root, scenario, a, b)
    new = {record.id: record for record in load_dataset(root).records}
    assert new[b].pcm_hash != before[b][1]
    with pytest.raises(measure_run.MeasureResumeError, match="changed"):
        measure_run.measure_dataset(root, results, config=AC36_CONFIG, limit=1)
    assert _snapshot(results) == snapshot
    after = _rows(results)[b]
    assert after == before[b]
    assert after[1] != new[b].pcm_hash
    if scenario == "new_pcm_new_split":
        assert json.loads(after[9]) != measure_run.record_metadata(new[b])


@pytest.mark.parametrize("scenario", ["copy_of_a", "new_pcm_new_split"])
def test_ac36_explicit_invalidation_then_resume_with_b_equals_a_measurement_from_scratch(ac36, scenario):
    """Cu ``invalidate_changed``: reluarea numai cu A arhivează rândul B (identitatea și metadatele lui vechi, nu
    cele noi) și îl elimină înainte de orice actualizare; B nu mai poate fi citit, nu intră în partiții. Reluarea
    care include B îl măsoară din nou; baza este atunci identică (payload, sumar, metadate, hash) cu o măsurare de la
    zero pe aceleași intrări."""
    tmp_path, root, results, a, b = ac36
    assert "invalidate_changed" in inspect.signature(measure_run.measure_dataset).parameters
    before = _rows(results)
    _change(root, scenario, a, b)
    new = {record.id: record for record in load_dataset(root).records}
    report = measure_run.measure_dataset(root, results, config=AC36_CONFIG, limit=1, invalidate_changed=True)
    assert report["invalidated_changed_audio"] == 1 and report["invalidated_not_measured_again"] == [b]
    assert report["invalidated_examples"][0]["selected"] is False
    rows = _rows(results)
    assert set(rows) == {a} and rows[a] == before[a]
    with sqlite3.connect(results / measure_run.DATABASE) as connection:
        archived = connection.execute("SELECT id, pcm_hash, split, metadata, metadata_hash, reason "
                                      "FROM invalidated_records").fetchall()
    assert archived == [(b, before[b][1], before[b][3], before[b][9], before[b][10], "PCM_CHANGED")]
    assert new[b].pcm_hash not in {value for row in archived for value in row}
    assert b not in measure_run.stored_metadata(results)
    with pytest.raises(KeyError):
        measure_run.load_measurement(results, b)
    resumed = measure_run.measure_dataset(root, results, config=AC36_CONFIG, limit=2)
    assert resumed["resumed_skipped"] == 1 and resumed["stored_records"] == 2
    assert _rows(results)[b][1] == new[b].pcm_hash
    _assert_equals_scratch(tmp_path, root, results)


@pytest.mark.parametrize("scenario", ["identical", "same_pcm_new_split"])
def test_ac36_controls_with_identical_pcm_resume_and_equal_a_measurement_from_scratch(ac36, scenario):
    """Martori: PCM-ul lui B neschimbat (eventual cu alt split). Reluarea numai cu A este acceptată și păstrează
    măsurătoarea lui B; metadatele lui sunt cele curente (actualizate când s-au schimbat). Reluarea cu B nu măsoară
    nimic din nou, iar baza este identică cu o măsurare de la zero."""
    tmp_path, root, results, a, b = ac36
    before = _rows(results)
    _change(root, scenario, a, b)
    new = {record.id: record for record in load_dataset(root).records}
    report = measure_run.measure_dataset(root, results, config=AC36_CONFIG, limit=1)
    assert report.get("invalidated_changed_audio", 0) == 0
    assert report["metadata_updated"] == (1 if scenario == "same_pcm_new_split" else 0)
    row = _rows(results)[b]
    assert row[1] == before[b][1] == new[b].pcm_hash and row[7] == before[b][7]
    assert json.loads(row[9]) == measure_run.record_metadata(new[b])
    resumed = measure_run.measure_dataset(root, results, config=AC36_CONFIG, limit=2)
    assert (resumed["measured_now"], resumed["resumed_skipped"]) == (0, 2)
    _assert_equals_scratch(tmp_path, root, results)


def test_ac36_cli_measure_option(ac36, capsys):
    """CLI ``measure``: fără opțiune, refuz; cu ``--invalidate-changed``, rândul schimbat este invalidat și raportat."""
    from phonolab.cli import main

    tmp_path, root, results, a, b = ac36
    _change(root, "new_pcm_new_split", a, b)
    args = ["measure", "--dataset", str(root), "--results", str(results), "--limit", "1", "--config",
            json.dumps({"resolutions_s": [0.008]})]
    with pytest.raises((measure_run.MeasureResumeError, SystemExit)):
        main(args)
    capsys.readouterr()
    assert main(args + ["--invalidate-changed"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed.get("invalidated_changed_audio") == 1
    assert set(_rows(results)) == {a}


# ------------------------------------------------------------------------------------------------------ DSR-20

DRIVER = r'''
import contextlib, io, json, sys
import numpy as np
action = sys.argv[1]
if action == "cli":
    from phonolab.cli import main
    err = io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        main(sys.argv[2:])
    print(json.dumps({"stderr": err.getvalue()}))
else:
    from phonolab import events
    from phonolab.stage_d import EventSet, eventset_provenance
    es = EventSet.load(sys.argv[2])
    prov = eventset_provenance(es)
    apc = {j for j, n in enumerate(es.names) if n.endswith(":apc")}
    values = sorted(float(v) for v, c in zip(es.values, es.cols) if c in apc and np.isfinite(v))
    print(json.dumps({"status": prov["status"], "raw_producer": prov.get("raw_producer"),
                      "features_producer": prov.get("features_producer"), "apc": values,
                      "events_code": events.events_producer(),
                      "features_code": getattr(events, "features_producer", lambda: None)(),
                      "events_file": events.__file__, "stats_reused": (es.stats or {}).get("reused"),
                      "stats_computed": (es.stats or {}).get("computed")}))
'''


def _cli_args(root, work, out):
    return ["stage-d", "--dataset", str(root), "--events", str(work / "events.npz"), "--event-cache",
            str(work / "cache.sqlite"), "--checkpoint", str(work / "ckpt"), "--output", str(out), "--mode", "isolated",
            "--config", json.dumps({"resolutions_s": [0.016]}), "--min-units", "2", "--bootstrap", "4",
            "--test-bootstrap", "4", "--no-cancellation", "--no-profiles", "--no-synthetic-audits"]


def test_dsr20_changed_derivation_is_detected_by_the_normal_fingerprint_mechanism(tmp_path):
    """Mecanismul normal: o copie a arborelui testat în care numai implementarea unei proprietăți derivate
    (``apc``) este schimbată; PCM-ul, configurația și producătorul evenimentelor brute rămân aceleași (amprenta
    brută, calculată de fiecare arbore, este identică). NPZ-ul salvat de codul original și redeschis prin
    ``stage-d`` sub codul nou nu este VERIFIED (FEATURES_PRODUCER_CHANGED, brutele VERIFIED): este recolectat din
    cache-ul de evenimente (brutele reutilizate), iar valorile lui sunt cele ale unei colectări de la zero cu codul nou.
    Cu codul original, NPZ-ul se reutilizează."""
    original = Path(phonolab.__file__).resolve().parents[1]
    modified = tmp_path / "arbore"
    shutil.copytree(original / "phonolab", modified / "phonolab", ignore=shutil.ignore_patterns("__pycache__"))
    source = (modified / "phonolab" / "trajectory.py").read_text(encoding="utf-8")
    old = 'out["apc"] = bartlett(residuals, dlevel, times[position])[0]'
    assert source.count(old) == 1
    (modified / "phonolab" / "trajectory.py").write_text(
        source.replace(old, 'out["apc"] = 0.5 * bartlett(residuals, dlevel, times[position])[0]'), encoding="utf-8")
    driver = tmp_path / "driver.py"
    driver.write_text(DRIVER, encoding="utf-8")
    root, _ = population_root(tmp_path / "date", excluded=0)

    def run(tree, *args):
        done = subprocess.run([sys.executable, str(driver), *args], env=dict(os.environ, PYTHONPATH=str(tree)),
                              capture_output=True, text=True, cwd=tmp_path)
        assert done.returncode == 0, done.stderr[-2000:]
        return json.loads(done.stdout.strip().splitlines()[-1])

    work = tmp_path / "lucru"
    work.mkdir()
    first = run(original, "cli", *_cli_args(root, work, tmp_path / "o1"))
    assert "collected again" not in first["stderr"]
    old_npz = run(original, "prov", str(work / "events.npz"))
    assert old_npz["status"] == "VERIFIED" and old_npz["apc"]
    reuse = run(original, "cli", *_cli_args(root, work, tmp_path / "o2"))          # control: reutilizare
    assert "collected again" not in reuse["stderr"]
    seen = run(modified, "prov", str(work / "events.npz"))
    assert Path(seen["events_file"]).resolve().is_relative_to(modified.resolve())
    assert seen["events_code"] == old_npz["events_code"]                         # producătorul brut: același
    assert seen["status"] == "FEATURES_PRODUCER_CHANGED"
    assert seen["features_code"] != old_npz["features_code"]                     # detectat de sistem, din sursă
    assert (seen["raw_producer"], seen["features_producer"]) == ("VERIFIED", "CHANGED")
    rerun = run(modified, "cli", *_cli_args(root, work, tmp_path / "m1"))
    assert "provenance FEATURES_PRODUCER_CHANGED" in rerun["stderr"] and "collected again" in rerun["stderr"]
    summary = json.loads((tmp_path / "m1" / "summary.json").read_text(encoding="utf-8"))
    assert summary["events_provenance"]["status"] == "VERIFIED"
    recollected = run(modified, "prov", str(work / "events.npz"))
    assert recollected["status"] == "VERIFIED" and recollected["stats_computed"] == 0 and recollected["stats_reused"] > 0
    fresh = tmp_path / "zero"
    fresh.mkdir()
    run(modified, "cli", *_cli_args(root, fresh, tmp_path / "z1"))
    scratch = run(modified, "prov", str(fresh / "events.npz"))
    assert recollected["apc"] == scratch["apc"] != old_npz["apc"]
    back = run(original, "prov", str(work / "events.npz"))
    assert back["status"] == "FEATURES_PRODUCER_CHANGED"                         # simetric: alt cod, nu VERIFIED


@pytest.fixture
def d_corpus(tmp_path):
    root, _ = population_root(tmp_path / "date", excluded=0)
    return root, load_context(root, splits=("train",))


def _run_cli(root, work, out, capsys):
    from phonolab.cli import main

    main(_cli_args(root, work, out))
    captured = capsys.readouterr()
    return captured.err, json.loads((out / "summary.json").read_text(encoding="utf-8"))


def test_dsr20_old_npz_without_the_derived_fingerprint_gets_its_effective_status(d_corpus, tmp_path, capsys):
    """NPZ scris înainte de L16 (fără amprenta derivatelor): statutul exportat este FEATURES_PRODUCER_NOT_RECORDED
    (brutele VERIFIED), nu VERIFIED -- în ``eventset_provenance``, în raport și în ``summary.json``; analiza care cere
    proveniența îl refuză; ``stage-d`` îl recolectează din cache (evenimentele brute reutilizate, nimic recalculat), iar
    noul NPZ are amprenta și este VERIFIED."""
    root, corpus = d_corpus
    work = tmp_path / "lucru"
    work.mkdir()
    eventset = collect_events(corpus, work / "cache.sqlite", config=MeasureConfig(resolutions_s=(0.016,)),
                              modes=("isolated",))
    eventset.stats.pop("features_producer", None)
    eventset.save(work / "events.npz")
    reopened = EventSet.load(work / "events.npz")
    prov = eventset_provenance(reopened)
    assert prov["status"] == "FEATURES_PRODUCER_NOT_RECORDED"
    assert (prov.get("raw_producer"), prov.get("features_producer")) == ("VERIFIED", "NOT_RECORDED")
    report = analyze_d(reopened, provenance="report", **ANALYSIS)
    assert report["events_provenance"]["status"] == "FEATURES_PRODUCER_NOT_RECORDED"
    stage_d_module.write_report(report, tmp_path / "raport")
    exported = json.loads((tmp_path / "raport" / "summary.json").read_text(encoding="utf-8"))
    assert exported["events_provenance"]["status"] == "FEATURES_PRODUCER_NOT_RECORDED"
    with pytest.raises(StageDError, match="FEATURES_PRODUCER_NOT_RECORDED"):
        analyze_d(reopened, provenance="require", **ANALYSIS)
    err, summary = _run_cli(root, work, tmp_path / "o1", capsys)
    assert "provenance FEATURES_PRODUCER_NOT_RECORDED" in err
    assert summary["events_provenance"]["status"] == "VERIFIED"
    renewed = EventSet.load(work / "events.npz")
    assert renewed.stats.get("features_producer") == events_module.features_producer()
    assert (renewed.stats["computed"], renewed.stats["reused"]) == (0, len(renewed.meta))
    assert eventset_provenance(renewed)["status"] == "VERIFIED"
    err, _ = _run_cli(root, work, tmp_path / "o2", capsys)                    # control: acum se reutilizează
    assert "collected again" not in err


def test_dsr20_reaction_to_a_changed_derived_fingerprint_after_save_and_reopen(d_corpus, tmp_path, capsys,
                                                                               monkeypatch):
    """Reacția la schimbare (amprentă injectată: verifică reacția, nu detectarea, care e probată mai sus): NPZ salvat
    și redeschis prin ``stage-d`` sub alt producător al derivatelor -> FEATURES_PRODUCER_CHANGED, recolectat; cu
    producătorul original, reutilizat (VERIFIED)."""
    root, _ = d_corpus
    work = tmp_path / "lucru"
    work.mkdir()
    err, summary = _run_cli(root, work, tmp_path / "o1", capsys)
    assert summary["events_provenance"]["status"] == "VERIFIED"
    err, _ = _run_cli(root, work, tmp_path / "o2", capsys)
    assert "collected again" not in err
    monkeypatch.setattr(events_module, "features_producer", lambda: "d" * 64, raising=False)
    monkeypatch.setattr(stage_d_module, "features_producer", lambda: "d" * 64, raising=False)
    prov = eventset_provenance(EventSet.load(work / "events.npz"))
    assert prov["status"] == "FEATURES_PRODUCER_CHANGED" and prov.get("raw_producer") == "VERIFIED"
    err, summary = _run_cli(root, work, tmp_path / "m1", capsys)
    assert "provenance FEATURES_PRODUCER_CHANGED" in err
    assert EventSet.load(work / "events.npz").stats.get("features_producer") == "d" * 64
    monkeypatch.undo()
    err, _ = _run_cli(root, work, tmp_path / "o3", capsys)
    assert "provenance FEATURES_PRODUCER_CHANGED" in err                        # înapoi la original: recolectat
    err, summary = _run_cli(root, work, tmp_path / "o4", capsys)
    assert "collected again" not in err and summary["events_provenance"]["status"] == "VERIFIED"


def test_dsr20_group_ledger_does_not_reuse_groups_of_another_derived_producer(tmp_path, monkeypatch):
    """Registrul grupurilor (valori derivate persistente) este cheiat și după producătorul derivatelor: grupurile
    examinate de alt cod al aceleiași revizii nu se reutilizează; sub același cod, da."""
    path = tmp_path / "groups.sqlite"
    ledger = events_module.GroupLedger(path)
    ledger.put("seg", "isolated:res16:rank", (1, 2, 3), {"x": 1.5})
    ledger.set_cursor("seg", "isolated:res16:rank", 4)
    ledger.close()
    monkeypatch.setattr(events_module, "features_producer", lambda: "e" * 64, raising=False)
    other = events_module.GroupLedger(path)
    assert other.get("seg", "isolated:res16:rank", (1, 2, 3)) is None
    assert other.cursor("seg", "isolated:res16:rank") == 0
    other.close()
    monkeypatch.undo()
    same = events_module.GroupLedger(path)
    assert same.get("seg", "isolated:res16:rank", (1, 2, 3)) == {"x": 1.5}
    assert same.cursor("seg", "isolated:res16:rank") == 4
    same.close()
