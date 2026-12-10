"""Lotul L03 al remedierii (AUDIT_COMPLET.md: DSR-29, AR-09).

DSR-29: o observație (un interval al unei înregistrări sursă, cu adnotarea lui) trebuie numărată o singură dată.
Înainte, ``segments_info.csv`` era parcurs ca listă: o linie repetată identic dădea două segmente cu același
``segment_id``, două rânduri în tabelul de evenimente D și două rânduri în designul analizei; îmbinarea cu
tabelul C (``{segment_id: i}``) lua tacit ultimul rând. Acum:

* o linie repetată identic este un singur rând (diagnostic ``identical_row``);
* același ``segment_id`` cu declarații diferite este o coliziune: segmentul este exclus, cu rândurile și
  coloanele care diferă, fără a alege una dintre declarații;
* același interval, cu aceeași etichetă, sub alt nume este aceeași observație (se păstrează un nume);
* controale: două intervale distincte ale aceleiași înregistrări rămân două observații; adnotări diferite ale
  aceluiași interval rămân rânduri separate, fiecare cu eticheta ei, identificabile prin interval;
* API-ul D (``collect_events``, ``dataset_identity``, ``analyze``) și C (``measure_context``) refuză un corpus /
  tabel cu observații repetate înainte de orice citire; alinierea C/D se face numai printr-o cheie injectivă.

AR-09: comparatorul de tabele (``phonolab.table_match``) asociază rânduri numai când asocierea este unică;
altfel raportează ambiguitatea; tabelele disjuncte dau zero comparații, nu egalitate.

Regula L02 rămâne: etapa D citește numai audio TRAIN (o partiție TEST cu WAV-uri invalide este prezentă și
nu este deschisă). Toate datele sunt sintetice.
"""

import itertools
import shutil

import numpy as np
import pytest

from phonolab.context import ContextCorpus, ContextError, ContextTable, load_context
from phonolab.measurement import MeasureConfig
from phonolab.stage_d import StageDError, collect_events, dataset_identity, design_for
from test_remediere_l02 import Probe, _context_root, _segment

CONFIG = MeasureConfig(resolutions_s=(0.016,))


# ------------------------------------------------------------------------------------------------ utilitare

def _corpus_root(tmp_path):
    """Două surse TRAIN (rec0, rec1) cu câte 4 segmente distincte și o sursă TEST cu fișiere invalide (L02:
    nu trebuie deschisă de încărcătorul D)."""
    root, paths = _context_root(tmp_path, {0: "train", 1: "train", 2: "test"}, broken=(2,))
    return root, paths[2]


def _info_rows(root):
    lines = (root / "segments_info.csv").read_text(encoding="utf-8").splitlines()
    return lines[0], lines[1:]


def _append_info(root, *lines):
    with (root / "segments_info.csv").open("a", encoding="utf-8") as handle:
        for line in lines:
            handle.write(line + "\n")


def _label_of(root, name):
    for line in (root / "transcript.txt").read_text(encoding="utf-8").splitlines()[1:]:
        fields = line.split("|")
        if fields[0] == name:
            return fields[2]
    raise KeyError(name)


def _add_name(root, name, copy_of, label):
    """Un fișier segment nou, copie a lui ``copy_of`` (același interval al aceleiași surse), cu eticheta dată."""
    shutil.copy(root / "wav" / copy_of, root / "wav" / name)
    _, rows = _info_rows(root)
    row = next(line for line in rows if line.split("|")[0] == copy_of).split("|")
    row[0], row[5] = name, label
    _append_info(root, "|".join(row))
    speaker = next(line.split("|")[1] for line in (root / "transcript.txt").read_text(encoding="utf-8").splitlines()[1:]
                   if line.split("|")[0] == copy_of)
    with (root / "transcript.txt").open("a", encoding="utf-8") as handle:
        handle.write(f"{name}|{speaker}|{label}|||train\n")


def _load_train(root, monkeypatch, forbidden):
    probe = Probe(monkeypatch, forbidden=forbidden)
    corpus = load_context(root, splits=("train",))
    assert probe.hits == []                                       # L02: nimic din TEST nu a fost deschis
    return corpus


def _analysis_rows(corpus, tmp_path):
    """Observațiile care ajung efectiv în analiza D: rândurile tabelului de evenimente și ale designului."""
    (tmp_path / "cache").mkdir(exist_ok=True)
    eventset = collect_events(corpus, tmp_path / "cache" / "events.sqlite", config=CONFIG, modes=("isolated",))
    design, keep, _ = design_for(eventset.meta, "source_recording")
    return eventset, design, keep


# ------------------------------------------------------------------------------------------------ DSR-29

def test_an_identical_repeated_row_is_one_observation_from_the_loader_to_the_analysis(tmp_path, monkeypatch):
    root, test_paths = _corpus_root(tmp_path)
    _, rows = _info_rows(root)
    _append_info(root, rows[0])                                   # 1.wav, linie repetată identic
    corpus = _load_train(root, monkeypatch, test_paths)
    ids = [s.segment_id for s in corpus.segments]
    assert len(ids) == 8, f"{len(ids)} segmente încărcate pentru 8 observații: {sorted(ids)}"
    assert len(set(ids)) == len(ids)
    assert corpus.report["identity"]["exact_duplicate_rows"] == 1
    assert corpus.duplicates == [{"segment_id": "1.wav", "duplicate_of": "1.wav", "kind": "identical_row",
                                  "rows": [2, len(rows) + 2]}]
    assert corpus.report["identity"]["observations"] == 8
    eventset, design, keep = _analysis_rows(corpus, tmp_path)
    event_ids = [m["segment_id"] for m in eventset.meta]
    assert len(event_ids) == 8 and len(set(event_ids)) == 8, f"rânduri de evenimente: {event_ids}"
    assert int(keep.sum()) == 8 and len(design.segment_id) == 8
    label = _label_of(root, "1.wav")
    assert sum(1 for m in eventset.meta if m["label"] == label) == sum(
        1 for s in corpus.segments if s.label == label)


def test_one_segment_id_with_another_interval_is_a_collision_and_is_not_used(tmp_path, monkeypatch):
    root, test_paths = _corpus_root(tmp_path)
    _, rows = _info_rows(root)
    row = rows[0].split("|")
    shift = 0.02                                                  # în fereastra de căutare a alinierii (50 ms)
    row[8], row[9] = f"{float(row[8]) + shift:.6f}", f"{float(row[9]) + shift:.6f}"
    _append_info(root, "|".join(row))
    corpus = _load_train(root, monkeypatch, test_paths)
    ids = [s.segment_id for s in corpus.segments]
    assert "1.wav" not in ids, f"1.wav folosit de {ids.count('1.wav')} ori, deși declarațiile lui se contrazic"
    assert len(ids) == 7 and len(set(ids)) == 7
    collision = [item for item in corpus.excluded if item["segment_id"] == "1.wav"]
    assert len(collision) == 1 and collision[0]["reason"] == "segment_id_collision"
    report = corpus.report["identity"]
    assert report["segment_id_collisions"] == 1
    assert report["collisions"] == [{"segment_id": "1.wav", "rows": [2, len(rows) + 2],
                                     "columns": ["end_sec", "start_sec"]}]
    eventset, design, keep = _analysis_rows(corpus, tmp_path)
    assert len(eventset.meta) == 7 and int(keep.sum()) == 7


def test_the_same_interval_and_label_under_another_name_is_one_observation(tmp_path, monkeypatch):
    root, test_paths = _corpus_root(tmp_path)
    _add_name(root, "copie.wav", "1.wav", _label_of(root, "1.wav"))
    corpus = _load_train(root, monkeypatch, test_paths)
    ids = [s.segment_id for s in corpus.segments]
    assert len(ids) == 8, f"{len(ids)} segmente pentru 8 observații: {sorted(ids)}"
    assert "1.wav" in ids and "copie.wav" not in ids
    assert {"segment_id": "copie.wav", "duplicate_of": "1.wav", "kind": "same_observation",
            "observation_id": next(s.observation_id for s in corpus.segments if s.segment_id == "1.wav")} \
        in corpus.duplicates
    eventset, design, keep = _analysis_rows(corpus, tmp_path)
    assert len(eventset.meta) == 8 and int(keep.sum()) == 8


def test_control_two_distinct_intervals_of_one_recording_remain_two_observations(tmp_path, monkeypatch):
    """Control: un interval care se suprapune parțial cu altul al aceleiași înregistrări nu este un duplicat."""
    root, test_paths = _corpus_root(tmp_path)
    _, rows = _info_rows(root)
    first, second = rows[0].split("|"), rows[1].split("|")
    middle = (float(first[8]) + float(first[9])) / 2
    end = (float(second[8]) + float(second[9])) / 2
    source = next(p for p in (root / "_work" / "corpus").rglob(first[1]))
    from scipy.io import wavfile

    rate, pcm = wavfile.read(source)
    start, stop = int(round(middle * rate)), int(round(end * rate))
    wavfile.write(root / "wav" / "peste.wav", rate, pcm[start:stop].copy())
    label = _label_of(root, "1.wav")
    _append_info(root, "|".join(["peste.wav", first[1], "w", "0", "9", label, "", "", f"{start / rate:.6f}",
                                 f"{stop / rate:.6f}", f"{(stop - start) / rate * 1000:.1f}", "t"]))
    with (root / "transcript.txt").open("a", encoding="utf-8") as handle:
        handle.write(f"peste.wav|speaker0|{label}|||train\n")
    corpus = _load_train(root, monkeypatch, test_paths)
    by_id = {s.segment_id: s for s in corpus.segments}
    assert {"1.wav", "2.wav", "peste.wav"} <= set(by_id) and len(by_id) == 9
    assert len({by_id[n].observation_id for n in ("1.wav", "2.wav", "peste.wav")}) == 3
    assert by_id["1.wav"].start < by_id["peste.wav"].start < by_id["1.wav"].stop       # suprapunere reală
    assert corpus.duplicates == [] and corpus.report["identity"]["multiple_annotation_groups"] == 0
    eventset, design, keep = _analysis_rows(corpus, tmp_path)
    assert len(eventset.meta) == 9 and int(keep.sum()) == 9


def test_control_distinct_annotations_of_one_interval_stay_identifiable_and_unmixed(tmp_path, monkeypatch):
    """Control: aceeași porțiune adnotată cu două etichete diferite = două rânduri, fiecare cu eticheta lui,
    legate prin intervalul comun (``observation_id``); nimic nu este contopit sau înlocuit."""
    root, test_paths = _corpus_root(tmp_path)
    label = _label_of(root, "1.wav")
    other = next(name for name in ("a", "e", "s", "m") if name != label)
    _add_name(root, "alt.wav", "1.wav", other)
    corpus = _load_train(root, monkeypatch, test_paths)
    by_id = {s.segment_id: s for s in corpus.segments}
    assert len(by_id) == 9
    assert by_id["1.wav"].label == label and by_id["alt.wav"].label == other
    assert by_id["1.wav"].observation_id == by_id["alt.wav"].observation_id
    report = corpus.report["identity"]
    assert report["multiple_annotation_groups"] == 1
    assert report["multiple_annotations"] == [{"observation_id": by_id["1.wav"].observation_id,
                                               "segment_ids": ["1.wav", "alt.wav"]}]
    assert corpus.duplicates == [] and report["observations"] == 8
    eventset, design, keep = _analysis_rows(corpus, tmp_path)
    labels = {m["segment_id"]: m["label"] for m in eventset.meta}
    assert labels["1.wav"] == label and labels["alt.wav"] == other     # fiecare rând își păstrează eticheta
    assert len(eventset.meta) == 9 and int(keep.sum()) == 9


def _in_memory_corpus(tmp_path, *, duplicate):
    rate = 16000
    t = np.arange(int(0.3 * rate)) / rate
    from test_remediere_l02 import _write_wav

    source = _write_wav(tmp_path / "src" / "rec.wav", np.round(0.2 * np.cos(2 * np.pi * 500 * t) * 32767).astype(np.int16))
    n = int(0.06 * rate)
    segments = [_segment("a.wav", "rec.wav", "train", "v1", 0, n), _segment("b.wav", "rec.wav", "train", "v1", n, 2 * n)]
    if duplicate == "same_id":
        segments.append(segments[0])
    elif duplicate == "same_interval":
        from dataclasses import replace

        segments.append(replace(segments[0], file="c.wav"))
    return ContextCorpus(tmp_path, segments, {"rec.wav": source}), source


@pytest.mark.parametrize("duplicate", ["same_id", "same_interval"])
def test_stage_d_api_refuses_a_repeated_observation_before_reading(tmp_path, monkeypatch, duplicate):
    corpus, source = _in_memory_corpus(tmp_path, duplicate=duplicate)
    (tmp_path / "cache").mkdir()
    probe = Probe(monkeypatch, forbidden=[source])
    with pytest.raises(StageDError, match="DSR-29"):
        collect_events(corpus, tmp_path / "cache" / "events.sqlite", config=CONFIG, modes=("isolated",))
    with pytest.raises(StageDError, match="DSR-29"):
        dataset_identity(corpus)
    assert probe.hits == [] and list((tmp_path / "cache").iterdir()) == []


def test_stage_c_measurement_refuses_a_repeated_observation_before_reading(tmp_path, monkeypatch):
    from phonolab.context import measure_context

    corpus, source = _in_memory_corpus(tmp_path, duplicate="same_id")
    (tmp_path / "cache").mkdir()
    probe = Probe(monkeypatch, forbidden=[source])
    with pytest.raises(ContextError, match="DSR-29"):
        measure_context(corpus, tmp_path / "cache" / "c.sqlite", config=CONFIG, splits=("train",))
    assert probe.hits == [] and list((tmp_path / "cache").iterdir()) == []


def test_analysis_refuses_an_event_table_with_a_repeated_row(tmp_path):
    from phonolab.stage_d import analyze

    corpus, _ = _in_memory_corpus(tmp_path, duplicate=None)
    (tmp_path / "cache").mkdir()
    eventset = collect_events(corpus, tmp_path / "cache" / "events.sqlite", config=CONFIG, modes=("isolated",))
    assert len(eventset.meta) == 2
    eventset.meta[1] = dict(eventset.meta[0])                    # al doilea rând repetă primul
    with pytest.raises(StageDError, match="DSR-29"):
        analyze(eventset, bootstrap=2, test_bootstrap=2, synthetic_audits=False, profiles=False, cancel=False)


def test_rows_without_a_known_interval_are_checked_on_their_id_only():
    """Un rând fără ``stop`` (tabel de evenimente construit în memorie) nu primește un interval inventat din durată:
    se verifică numai id-ul. Regresie găsită în L03 pe ``test_stage_d.py`` (``KeyError: 'stop'``)."""
    from phonolab.context import check_observation_identity, observation_identity

    rows = [{"segment_id": "a", "source_record_id": "u1", "start": 0, "duration_s": 0.06, "label": "x"},
            {"segment_id": "b", "source_record_id": "u1", "start": 0, "duration_s": 0.06, "label": "x"}]
    identity = check_observation_identity(rows, error=StageDError)
    assert identity["rows_without_interval"] == 2 and identity["observations"] == 0
    assert identity["duplicate_observations"] == []
    repeated = rows + [dict(rows[0])]
    assert observation_identity(repeated)["duplicate_segment_ids"] == {"a": 2}
    with pytest.raises(StageDError, match="DSR-29"):
        check_observation_identity(repeated, error=StageDError)


def _table(ids):
    meta = [{"segment_id": name, "label": "a", "split": "train", "source": "rec.wav", "start": 100 * k,
             "stop": 100 * k + 50} for k, name in enumerate(ids)]
    values = np.arange(len(ids), dtype=float).reshape(-1, 1)
    return ContextTable(["isolated:res16:x"], values, np.ones((len(ids), 1), dtype=np.int8), meta)


def test_stage_c_d_alignment_uses_only_an_injective_segment_id():
    from phonolab.stage_d import align_context_rows

    take, alignment = align_context_rows(_table(["a.wav", "b.wav", "a.wav"]), ["a.wav", "b.wav"])
    assert take is None and alignment["status"] == "AMBIGUOUS_SEGMENT_ID"
    assert alignment["examples"] == {"a.wav": 2}
    take, alignment = align_context_rows(_table(["b.wav", "a.wav"]), ["a.wav", "b.wav"])
    assert alignment["status"] == "ALIGNED" and take.tolist() == [1, 0]
    take, alignment = align_context_rows(_table(["b.wav"]), ["a.wav", "b.wav"])
    assert take is None and alignment == {"status": "NOT_ALIGNED", "missing_segments": 1}


# ------------------------------------------------------------------------------------------------ AR-09

def _meta(rows):
    return [dict(zip(("file", "split", "start", "stop", "segment_pcm_sha256"), row)) for row in rows]


H = {k: format(k, "064x") for k in range(1, 6)}
OLD = _meta([("1.wav", "train", 0, 960, H[1]), ("1.wav", "train", 960, 1920, H[2]), ("2.wav", "train", 0, 800, H[3]),
             ("3.wav", "train", 0, 700, H[4])])


def _associations(new, old, match):
    """Asocierile ca perechi de observații (nume, interval), independente de poziția rândurilor."""
    return sorted(((new[i]["file"], new[i]["start"]), (old[j]["file"], old[j]["start"])) for i, j in match.pairs)


def test_repeated_file_names_in_any_order_are_associated_with_the_same_observations():
    from phonolab.table_match import match_rows

    expected = None
    for permutation_new in itertools.permutations(range(4)):
        new = [dict(OLD[k]) for k in permutation_new]
        old = list(reversed(OLD))
        match = match_rows(new, old)
        assert match.status == "MATCHED" and not match.ambiguous and not match.conflicts
        pairs = _associations(new, old, match)
        assert all(a == b for a, b in pairs)                      # fiecare interval cu același interval
        expected = expected or pairs
        assert pairs == expected


def test_repeated_file_names_without_distinguishing_information_are_reported_ambiguous():
    from phonolab.table_match import match_rows

    old = [{"file": m["file"], "split": m["split"]} for m in OLD]   # tabel vechi fără interval și fără PCM
    new = [dict(OLD[k]) for k in (1, 0, 3, 2)]
    match = match_rows(new, old)
    assert match.status == "AMBIGUOUS"
    assert match.ambiguous == [{"segment_id": "1.wav", "new": [0, 1], "old": [0, 1]}]
    paired = {new[i]["file"] for i, _ in match.pairs}
    assert paired == {"2.wav", "3.wav"}                         # numai asocierile unice
    assert match.unverified_fields["start"] == 2 and match.unverified_fields["segment_pcm_sha256"] == 2


def test_identical_repeated_rows_are_ambiguous_not_paired_twice():
    from phonolab.table_match import match_rows

    old = OLD + [dict(OLD[2])]                                   # 2.wav repetat identic în tabelul vechi
    match = match_rows([dict(m) for m in OLD], old)
    assert match.status == "AMBIGUOUS"
    assert match.ambiguous == [{"segment_id": "2.wav", "new": [2], "old": [2, 4]}]
    assert sorted(i for i, _ in match.pairs) == [0, 1, 3]


def test_a_new_interval_under_an_old_name_is_a_conflict_not_a_pair():
    from phonolab.table_match import match_rows

    new = [dict(m) for m in OLD]
    new[0] = {**new[0], "start": 480, "stop": 1440, "segment_pcm_sha256": H[5]}
    match = match_rows(new, OLD)
    assert match.status == "PARTIAL"
    assert match.conflicts == [{"segment_id": "1.wav", "new": 0, "old": [0, 1]}]
    assert sorted(match.pairs) == [(1, 1), (2, 2), (3, 3)] and match.old_only == [0]


def test_disjoint_tables_give_zero_comparisons_and_no_identity_verdict():
    from phonolab.table_match import match_rows, metadata_identical

    new = _meta([("7.wav", "train", 0, 100, H[1]), ("8.wav", "train", 0, 100, H[2])])
    match = match_rows(new, OLD)
    assert match.status == "NO_OVERLAP" and match.pairs == []
    assert match.summary()["pairs"] == 0
    assert metadata_identical(new, OLD, match) is None            # nu „identic” prin adevăr vid
    same = match_rows([dict(m) for m in OLD], OLD)
    assert metadata_identical(OLD, OLD, same) is True


def test_the_revision_comparison_scripts_use_the_univocal_comparator():
    """Scripturile de comparație din docs nu mai construiesc un index pe numele fișierului."""
    from pathlib import Path

    docs = Path(__file__).resolve().parent.parent / "docs" / "rezultate-2.1"
    scripts = {"etapa-C2/analyze_c2.py": "match_rows", "etapa-C2/analyze_c2b.py": "match_rows",
               "etapa-C3/analyze_c3.py": "match_rows", "etapa-D3/d1_compare.py": "align_context_rows"}
    for name, helper in scripts.items():
        text = (docs / name).read_text(encoding="utf-8")
        assert helper in text, name
        assert "old_index" not in text and 'index = {item.get("segment_id")' not in text, name
