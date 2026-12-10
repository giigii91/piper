"""Lotul L04 al remedierii (AUDIT_COMPLET.md: DSR-26).

DSR-26: etapa D vedea numai segmentele măsurate. Segmentele excluse înainte de măsurare (de exemplu la
alinierea în sursă) dispăreau din numitori și din amprente: 10 segmente eligibile ale unui fonem, din care 9
excluse, apăreau ca acoperire 1/1, iar două corpusuri cu aceleași segmente măsurabile și liste diferite de
excluderi aveau același digest și aceeași cheie checkpoint.

Acum ``collect_events`` păstrează registrul populației (``stats["population"]``: segmentele TRAIN excluse, cu
motivul, duplicatele DSR-29 și numărătorile din afara populației), luat numai din metadate. Registrul intră în
digestul setului de date (reutilizarea tabelului de evenimente) și în digestul evenimentelor (cheia checkpoint).
``analyze`` raportează populația înainte de aliniere, pe fonem și pe unitate (eligibile = măsurate + excluse), și
o exportă (``population_*.csv``). Acoperirea după aliniere rămâne raportată distinct.

Testele nu importă nume noi la nivelul modulului: pe codul anterior fiecare test eșuează la aserțiunea lui.
Toate datele sunt sintetice (tonuri și zgomot generate aici); un vorbitor TEST are WAV-uri invalide, iar etapa D
nu are voie să le deschidă (regula L02).
"""

import csv
import json
import random
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab import stage_d as stage_d_module
from phonolab.context import ContextCorpus, load_context
from phonolab.measurement import MeasureConfig
from phonolab.stage_d import analyze, collect_events, dataset_identity, eventset_digest, eventset_provenance, write_report

from test_remediere_l02 import Probe, _segment

RATE = 16000
FREQ = {"a": 500.0, "e": 900.0, "s": 2500.0, "m": 250.0, "o": 700.0}
TRAIN_SPEAKERS = 6
#: unitățile (vorbitorii) celor 10 segmente „o”; cele cu indice >= numărul excluderilor sunt măsurabile
O_SPEAKERS = (0, 0, 1, 1, 2, 2, 3, 3, 4, 5)
CONFIG = MeasureConfig(resolutions_s=(0.016,))
ANALYSIS = dict(bootstrap=4, test_bootstrap=4, min_units=2, synthetic_audits=False, cancel=False, profiles=False)


# ------------------------------------------------------------------------------------------------ corpus sintetic

def population_root(tmp_path, *, excluded=9, order="natural", drop=(), reason="not_found", repeat=False):
    """10 segmente TRAIN eligibile ale fonemului ``o``: ``10 - excluded`` sunt tăiate exact din sursa lor
    (măsurabile), celelalte au un WAV care nu se găsește în sursă (``not_found_in_source``, excluse la aliniere)
    sau -- ``reason="source_missing"`` -- o sursă declarată care nu există. ``drop``: indici ai segmentelor ``o``
    excluse care lipsesc din tabel (aceleași segmente măsurabile, altă listă de excluderi). ``order="reversed"``:
    aceleași excluderi în ordine inversă. ``repeat``: primul rând măsurabil apare de două ori, identic (duplicat
    DSR-29). Rândurile excluse stau după cele măsurabile: proveniența unui segment măsurabil conține numărul
    rândului lui, care rămâne astfel același oricare ar fi lista excluderilor. Un vorbitor TEST (6) are WAV-uri
    invalide."""
    rng = np.random.default_rng(0)
    root = Path(tmp_path) / "corpus"
    (root / "wav").mkdir(parents=True)
    header = "file|source|word|word_index|phone_index|xpf|prev|next|start_sec|end_sec|duration_ms|transcript"
    measured_rows, excluded_rows, text = [], [], ["file|speaker|phoneme|emotion|condition|split"]
    paths: dict[int, list[Path]] = {}
    n = int(0.06 * RATE)
    o_index = {speaker: [k for k, s in enumerate(O_SPEAKERS) if s == speaker] for speaker in range(TRAIN_SPEAKERS)}
    for speaker in [*range(TRAIN_SPEAKERS), 6]:
        split = "train" if speaker < TRAIN_SPEAKERS else "test"
        source = f"rec{speaker}.wav"
        folder = root / "_work" / "corpus" / f"s{speaker}"
        folder.mkdir(parents=True)
        sequence = ["a", "e", "s", "m", "a", "e"]
        sequence += ["o"] * len([k for k in o_index.get(speaker, []) if k >= excluded])
        pieces, position, rows = [np.zeros(int(0.1 * RATE))], int(0.1 * RATE), []
        for label in sequence:
            t = np.arange(n) / RATE
            pieces.append((0.1 + 0.03 * speaker) * np.cos(2 * np.pi * FREQ[label] * (1 + 0.01 * speaker) * t)
                          + 0.002 * rng.standard_normal(n))
            rows.append((label, position, position + n))
            position += n
        pieces.append(np.zeros(int(0.1 * RATE)))
        pcm = np.round(np.concatenate(pieces) * 32767).astype(np.int16)
        wavfile.write(folder / source, RATE, pcm)
        paths.setdefault(speaker, []).append(folder / source)
        for k, (label, start, stop) in enumerate(rows):
            name = f"s{speaker}_{k}.wav"
            wavfile.write(root / "wav" / name, RATE, pcm[start:stop].copy())
            paths[speaker].append(root / "wav" / name)
            measured_rows.append(f"{name}|{source}|w|0|{k}|{label}|||{start / RATE:.6f}|{stop / RATE:.6f}|"
                                 f"{n / RATE * 1000:.1f}|t")
            text.append(f"{name}|speaker{speaker}|{label}|||{split}")
    for k in range(excluded):
        if k in drop:
            continue
        speaker = O_SPEAKERS[k]
        name = f"o{k}.wav"
        noise = np.round(0.2 * rng.standard_normal(n) * 32767).astype(np.int16)
        wavfile.write(root / "wav" / name, RATE, noise)
        source = f"rec{speaker}.wav" if reason == "not_found" else f"lipsa{speaker}.wav"
        start = int(0.1 * RATE) + k * 7
        excluded_rows.append(f"{name}|{source}|w|0|{k}|o|||{start / RATE:.6f}|{(start + n) / RATE:.6f}|"
                             f"{n / RATE * 1000:.1f}|t")
        text.append(f"{name}|speaker{speaker}|o|||train")
    if order == "reversed":
        excluded_rows = excluded_rows[::-1]
    info = [header, *measured_rows, *([measured_rows[0]] if repeat else []), *excluded_rows]
    (root / "segments_info.csv").write_text("\n".join(info) + "\n", encoding="utf-8")
    (root / "transcript.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    for path in paths[6]:
        path.write_bytes(b"not a wav file")
    return root, paths


def _collect(tmp_path, monkeypatch, **kwargs):
    root, paths = population_root(tmp_path, **kwargs)
    probe = Probe(monkeypatch, forbidden=paths[6])
    corpus = load_context(root, splits=("train",))
    eventset = collect_events(corpus, tmp_path / "events.sqlite", config=CONFIG, modes=("isolated",))
    return corpus, eventset, probe


def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _expected_units(excluded: int) -> dict:
    """Numărătorii așteptați pe unitate: 6 segmente a/e/s/m pe sursă + segmentele „o” ale ei."""
    out = {}
    for speaker in range(TRAIN_SPEAKERS):
        own = [k for k, s in enumerate(O_SPEAKERS) if s == speaker]
        gone = sum(1 for k in own if k < excluded)
        out[f"rec{speaker}.wav"] = {"measured": 6 + len(own) - gone, "excluded": gone, "eligible": 6 + len(own)}
    return out


# ------------------------------------------------------------------------------------------------ 9 din 10 excluse

def test_nine_of_ten_excluded_counted_in_the_exported_report_per_label_and_unit(tmp_path, monkeypatch):
    corpus, eventset, probe = _collect(tmp_path, monkeypatch, excluded=9)
    assert Counter((e["label"], e["reason"]) for e in corpus.excluded) == {("o", "not_found_in_source"): 9}
    assert sum(m["label"] == "o" for m in eventset.meta) == 1                 # un singur segment „o” măsurat
    report = analyze(eventset, **ANALYSIS)
    out = tmp_path / "raport"
    write_report(report, out)
    assert probe.hits == []                                                  # D nu a deschis WAV-urile TEST
    # pe fonem: 10 eligibile, 1 măsurat, 9 excluse cu motivul lor
    labels = {row["label"]: row for row in _read_csv(out / "population_label.csv")}
    assert {k: labels["o"][k] for k in ("eligible", "measured", "excluded", "measurement_coverage")} == {
        "eligible": "10", "measured": "1", "excluded": "9", "measurement_coverage": "1/10"}
    assert float(labels["o"]["measurement_rate"]) == pytest.approx(0.1)
    assert json.loads(labels["o"]["excluded_by_reason"]) == {"not_found_in_source": 9}
    for label in ("a", "e", "s", "m"):
        assert labels[label]["excluded"] == "0" and labels[label]["eligible"] == labels[label]["measured"]
    # pe unitate (unitatea = înregistrarea sursă): numitorii conțin excluderile fiecărei unități
    units = {row["unit"]: row for row in _read_csv(out / "population_unit.csv")}
    assert {u: {k: int(units[u][k]) for k in ("measured", "excluded", "eligible")} for u in units} == _expected_units(9)
    # fiecare segment exclus: stare EXCLUDED, motivul păstrat, eticheta și unitatea lui
    gone = _read_csv(out / "population_excluded.csv")
    assert sorted(row["segment_id"] for row in gone) == [f"o{k}.wav" for k in range(9)]
    assert {(row["state"], row["reason"], row["label"], row["split"]) for row in gone} == {
        ("EXCLUDED", "not_found_in_source", "o", "train")}
    assert {row["segment_id"]: row["unit"] for row in gone} == {f"o{k}.wav": f"rec{O_SPEAKERS[k]}.wav" for k in range(9)}
    # totalurile în summary.json
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["population"]["status"] == "RECORDED"
    assert summary["population"]["totals"]["excluded_by_reason"] == {"not_found_in_source": 9}
    assert summary["population"]["totals"]["measurement_coverage"]["text"] == f"{len(eventset.meta)}/{len(eventset.meta) + 9}"
    # pe familie: înainte de aliniere numitorul conține cele 9 excluse, după aliniere rata printre cele măsurate
    family = [row for row in _read_csv(out / "population_family_label.csv") if row["label"] == "o"]
    assert family
    for row in family:
        features = int(row["features"])
        assert (row["eligible_segments"], row["measured_segments"], row["excluded_segments"]) == ("10", "1", "9")
        assert int(row["excluded_alignment"]) == 9 * features
        assert sum(int(row[k]) for k in ("present", "absent", "unmeasurable", "excluded_window")) == features
        assert float(row["present_rate_eligible"]) == pytest.approx(int(row["present"]) / (10 * features))
        assert float(row["present_rate_measured"]) == pytest.approx(int(row["present"]) / features)
    assert any(float(row["present_rate_measured"]) == 1.0 and float(row["present_rate_eligible"]) == pytest.approx(0.1)
               for row in family)                                            # 1/1 după, 1/10 înainte
    # după aliniere rămâne raportat distinct (populația măsurată a etapei D)
    assert report["coverage"]["segments_per_label"]["o"] == 1
    assert "after alignment" in report["coverage_rates"]["scope"]


def test_all_ten_excluded_coverage_zero_and_presence_undetermined(tmp_path, monkeypatch):
    corpus, eventset, probe = _collect(tmp_path, monkeypatch, excluded=10)
    assert sum(e["label"] == "o" for e in corpus.excluded) == 10
    assert not any(m["label"] == "o" for m in eventset.meta)
    report = analyze(eventset, **ANALYSIS)
    out = tmp_path / "raport"
    write_report(report, out)
    assert probe.hits == []
    labels = {row["label"]: row for row in _read_csv(out / "population_label.csv")}
    assert (labels["o"]["eligible"], labels["o"]["measured"], labels["o"]["excluded"],
            labels["o"]["measurement_coverage"]) == ("10", "0", "10", "0/10")
    assert float(labels["o"]["measurement_rate"]) == 0.0
    units = {row["unit"]: row for row in _read_csv(out / "population_unit.csv")}
    assert {u: {k: int(units[u][k]) for k in ("measured", "excluded", "eligible")} for u in units} == _expected_units(10)
    # proporția de prezență printre segmentele măsurate: nedeterminată (nu 0, nu 1)
    population = json.loads((out / "population.json").read_text(encoding="utf-8"))
    for fam, per in population["coverage"]["by_family"]["label"].items():
        assert per["o"]["measurement_coverage"] == "0/10"
        assert per["o"]["present_rate_measured"] is None
        assert per["o"]["present_rate_eligible"] == 0.0
        assert per["o"]["excluded_alignment"] == 10 * per["o"]["features"]
    for name, per in population["coverage"]["per_feature_label"].items():
        assert per["o"]["present_rate_measured"] is None
    family = [row for row in _read_csv(out / "population_family_label.csv") if row["label"] == "o"]
    assert family and all(row["present_rate_measured"] == "" for row in family)   # CSV: câmp gol = nedeterminat
    assert "o" not in report["coverage"]["segments_per_label"]                     # după aliniere: niciun rând


# ------------------------------------------------------------------------------------------------ amprentă

def test_population_registry_changes_the_digests_and_its_order_does_not(tmp_path, monkeypatch):
    source = tmp_path / "surse" / "r.wav"
    source.parent.mkdir(parents=True)
    tone = np.round(0.2 * np.cos(2 * np.pi * 500 * np.arange(int(0.24 * RATE)) / RATE) * 32767).astype(np.int16)
    wavfile.write(source, RATE, tone)
    n = int(0.12 * RATE)
    segments = [_segment("t1.wav", "r.wav", "train", "v", 0, n), _segment("t2.wav", "r.wav", "train", "v", n, 2 * n)]
    excluded = [{"segment_id": f"x{k}.wav", "source_record_id": "r.wav", "reason": "not_found_in_source", "label": "a",
                 "split": "train", "speaker_unit": "v"} for k in range(5)]

    def identity(items, duplicates=()):
        return dataset_identity(ContextCorpus(tmp_path, segments, {"r.wav": source}, {}, items, list(duplicates)))

    base = identity(excluded)
    shuffled = list(excluded)
    random.Random(3).shuffle(shuffled)
    assert identity(shuffled)["digest"] == base["digest"]                  # aceeași listă, altă ordine
    assert identity(excluded[:4])["digest"] != base["digest"]              # o excludere în minus
    other_reason = [dict(excluded[0], reason="source_missing"), *excluded[1:]]
    assert identity(other_reason)["digest"] != base["digest"]              # alt motiv
    duplicate = [{"segment_id": "t9.wav", "duplicate_of": "t1.wav", "kind": "same_observation"}]
    assert identity(excluded, duplicate)["digest"] != base["digest"]       # un duplicat înregistrat
    # o excludere din altă partiție nu intră în populația D, dar este numărată separat (și schimbă digestul)
    foreign = [*excluded, {"segment_id": "v1.wav", "source_record_id": "q.wav", "reason": "not_found_in_source",
                           "label": "a", "split": "test", "speaker_unit": "w"}]
    assert identity(foreign)["excluded"] == 5
    registry = stage_d_module.population_registry(
        ContextCorpus(tmp_path, segments, {"r.wav": source}, {}, foreign, []), ("train",))
    assert len(registry["excluded"]) == 5
    assert registry["outside"]["excluded_other_partitions"] == {"test": {"not_found_in_source": 1}}


def test_event_set_without_registry_is_not_taken_as_complete(tmp_path, monkeypatch):
    corpus, eventset, _ = _collect(tmp_path, monkeypatch, excluded=9)
    assert eventset_provenance(eventset)["status"] == "VERIFIED"
    assert len(eventset.stats["population"]["excluded"]) == 9
    old = stage_d_module.EventSet(eventset.names, eventset.rows, eventset.cols, eventset.values, eventset.states,
                                  eventset.meta, eventset.clusters,
                                  {k: v for k, v in eventset.stats.items() if k != "population"}, eventset.subintervals)
    provenance = eventset_provenance(old)
    assert provenance["status"] == "MISSING_KEYS" and provenance["stats_keys_missing"] == ["population"]
    report = analyze(old, **ANALYSIS)
    assert report["population"]["status"] == "REGISTRY_MISSING"
    assert report["population"]["by_label"]["o"] == {"measured": 1, "eligible": None, "excluded": None,
                                                     "excluded_by_reason": None, "measurement_coverage": None}
    assert eventset_digest(old) != eventset_digest(eventset)                # altă cheie checkpoint
    # un registru care declară exclus un rând măsurat este incoerent (rândul ar fi numărat de două ori)
    clash = {**eventset.stats["population"],
             "excluded": [*eventset.stats["population"]["excluded"],
                          {"segment_id": eventset.meta[0]["segment_id"], "source_record_id": eventset.meta[0]["source"],
                           "label": "a", "split": "train", "speaker_unit": "", "speaker_unit_kind": "",
                           "source_client_id": "", "reason": "not_found_in_source"}]}
    bad = stage_d_module.EventSet(eventset.names, eventset.rows, eventset.cols, eventset.values, eventset.states,
                                  eventset.meta, eventset.clusters, {**eventset.stats, "population": clash},
                                  eventset.subintervals)
    assert eventset_provenance(bad)["status"] == "POPULATION_INCONSISTENT"


def test_duplicates_are_recorded_not_observations(tmp_path, monkeypatch):
    corpus, eventset, probe = _collect(tmp_path, monkeypatch, excluded=9, repeat=True)
    assert len(corpus.duplicates) == 1
    assert len(eventset.meta) == len({m["segment_id"] for m in eventset.meta}) == 37
    assert eventset.stats["population"]["duplicates"] == [
        {"segment_id": "s0_0.wav", "duplicate_of": "s0_0.wav", "kind": "identical_row"}]
    report = analyze(eventset, **ANALYSIS)
    assert report["population"]["totals"]["duplicates"] == 1
    assert report["population"]["totals"]["measured"] == 37 and report["population"]["totals"]["eligible"] == 46
    assert probe.hits == []


def test_other_exclusion_reason_is_kept(tmp_path, monkeypatch):
    corpus, eventset, probe = _collect(tmp_path, monkeypatch, excluded=9, reason="source_missing")
    report = analyze(eventset, **ANALYSIS)
    assert report["population"]["by_label"]["o"]["excluded_by_reason"] == {"source_missing": 9}
    assert {e["reason"] for e in report["population"]["excluded_segments"]} == {"source_missing"}
    assert probe.hits == []


# ------------------------------------------------------------------------------------------------ checkpoint / RESUME

VOLATILE = ("phases", "total_seconds", "checkpoint", "dataset_check")   # durate, căi, starea reutilizării


def _run_cli(root, work, out, capsys):
    from phonolab.cli import main

    main(["stage-d", "--dataset", str(root), "--events", str(work / "events.npz"), "--event-cache",
          str(work / "cache.sqlite"), "--checkpoint", str(work / "ckpt"), "--output", str(out), "--mode", "isolated",
          "--config", json.dumps({"resolutions_s": [0.016]}), "--min-units", "2", "--bootstrap", "4",
          "--test-bootstrap", "4", "--no-cancellation", "--no-profiles", "--no-synthetic-audits"])
    err = capsys.readouterr().err
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    files = {p.name: p.read_bytes() for p in sorted(out.iterdir()) if p.name != "summary.json"}
    stable = {k: v for k, v in summary.items() if k not in VOLATILE}
    return summary, stable, files, err


def _swap(tmp_path, variant):
    """Înlocuiește corpusul de lucru (aceeași cale) cu o variantă generată dinainte, fără a deschide fișierele."""
    import os
    import shutil

    shutil.rmtree(tmp_path / "corpus")
    os.replace(tmp_path / variant / "corpus", tmp_path / "corpus")
    return tmp_path / "corpus"


def test_resume_after_changing_only_the_exclusions_equals_a_run_from_scratch(tmp_path, monkeypatch, capsys):
    work = tmp_path / "lucru"
    work.mkdir()
    # variantele, generate înainte de sondă: aceeași cale a corpusului pentru toate rulările
    population_root(tmp_path / "v_rev", excluded=9, order="reversed")
    population_root(tmp_path / "v_b", excluded=9, drop=(0, 1, 2, 3, 4))
    root, paths = population_root(tmp_path, excluded=9)
    probe = Probe(monkeypatch, forbidden=paths[6])
    a, a_stable, a_files, _ = _run_cli(root, work, tmp_path / "out_a", capsys)
    assert a["population"]["totals"]["excluded"] == 9
    # aceleași excluderi, altă ordine: tabelul de evenimente este reutilizat (digest identic), fazele sunt reluate
    root = _swap(tmp_path, "v_rev")
    r, r_stable, r_files, err = _run_cli(root, work, tmp_path / "out_r", capsys)
    assert "collected again" not in err
    assert r["dataset_check"]["status"] == "VERIFIED" and r["dataset_check"]["digest"] == a["dataset_check"]["digest"]
    assert r["checkpoint_key"] == a["checkpoint_key"]
    assert any(name.endswith("_resumed") for name in r["phases"])
    assert r_stable == a_stable and r_files == a_files
    # aceleași segmente măsurabile, numai 4 excluderi: digestul diferă, tabelul se recolectează (evenimentele
    # din cache, fără remăsurare), cheia checkpoint diferă
    root = _swap(tmp_path, "v_b")
    b, b_stable, b_files, err = _run_cli(root, work, tmp_path / "out_b", capsys)
    assert "dataset differs" in err and "collected again" in err
    collected = stage_d_module.EventSet.load(work / "events.npz")
    assert collected.stats.get("computed", 0) == 0 and collected.stats["reused"] == len(collected.meta)
    assert b["dataset_check"]["digest"] != a["dataset_check"]["digest"]
    assert b["checkpoint_key"] != a["checkpoint_key"]
    assert b["population"]["totals"]["excluded"] == 4
    labels = {row["label"]: row for row in _read_csv(tmp_path / "out_b" / "population_label.csv")}
    assert (labels["o"]["eligible"], labels["o"]["measured"], labels["o"]["excluded"]) == ("5", "1", "4")
    # partea măsurată este neschimbată: aceleași rezultate după aliniere
    measured_only = [k for k in a_files if not k.startswith("population")]
    assert {k: b_files[k] for k in measured_only} == {k: a_files[k] for k in measured_only}
    population_keys = ("population", "checkpoint_key", "events_provenance")
    assert {k: v for k, v in b_stable.items() if k not in population_keys} == \
        {k: v for k, v in a_stable.items() if k not in population_keys}
    assert (a["events_provenance"]["status"], a["events_provenance"]["population_excluded"]) == ("VERIFIED", 9)
    assert (b["events_provenance"]["status"], b["events_provenance"]["population_excluded"]) == ("VERIFIED", 4)
    # reluare pe aceeași populație nouă: fazele din checkpoint, același raport
    b2, b2_stable, b2_files, err = _run_cli(root, work, tmp_path / "out_b2", capsys)
    assert "collected again" not in err and b2["dataset_check"]["status"] == "VERIFIED"
    assert any(name.endswith("_resumed") for name in b2["phases"])
    # rulare de la zero pe noua populație (alt cache, alt tabel, alt checkpoint)
    fresh = tmp_path / "zero"
    fresh.mkdir()
    f, f_stable, f_files, _ = _run_cli(root, fresh, tmp_path / "out_f", capsys)
    assert not any(name.endswith("_resumed") for name in f["phases"])
    assert b_stable == f_stable and b_files == f_files
    assert b2_stable == f_stable and b2_files == f_files
    assert probe.hits == []
