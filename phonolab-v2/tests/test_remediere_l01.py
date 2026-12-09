"""Lotul L01 al remedierii (AUDIT_COMPLET.md, DSR-23): aceeași înregistrare fizică nu poate apărea în discovery
și în held-out.

Toate datele sunt sintetice: identitățile PCM sunt SHA-256 ale unor șiruri construite aici, nu ale unui audio
real. Testele trec prin traseul real al etapei D: ``EventSet`` -> ``stage_d.analyze`` -> ``design_for`` ->
împărțirea discovery / held-out (``report["protocol"]``).

Numele unităților sunt alese astfel încât vechea regulă (``sha256("stage-d:" + unitate) < 1/3`` -> held-out,
numai după nume) să trimită cele două copii în părți opuse: cazul defect este reprodus pe revizia veche.
"""

import hashlib

import numpy as np
import pytest

from phonolab.stage_d import EventSet, analyze

SALT = "stage-d"


def _name_rule_held(unit: str) -> bool:
    """Vechea regulă, recalculată independent de implementare: held-out dacă hash-ul numelui < 1/3."""
    return int(hashlib.sha256(f"{SALT}:{unit}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < 1 / 3


def _first(prefix: str, held: bool, skip: tuple = ()) -> str:
    return next(f"{prefix}{k}" for k in range(1000)
                if _name_rule_held(f"{prefix}{k}") == held and f"{prefix}{k}" not in skip)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# două copii redenumite ale aceluiași semnal: vechea regulă le pune în părți opuse
ORIGINAL = _first("sursa-originala-", True)
COPY = _first("copie-redenumita-", False)
INDEPENDENT = [f"independenta-{k}" for k in range(10)]


def _rows(unit: str, count: int, *, source_pcm: str, segment_pcm=None, client: str = "", kind: str = "unverified",
          recording: str | None = None) -> list[dict]:
    out = []
    for j in range(count):
        out.append({"segment_id": f"{unit}-{j}", "label": "aa" if j % 2 else "bb", "split": "train",
                    "speaker_unit": client or unit, "speaker_unit_kind": kind, "source_client_id": client,
                    "source_record_id": recording if recording is not None else unit,
                    "source": recording if recording is not None else unit,
                    "source_pcm_sha256": source_pcm,
                    "segment_pcm_sha256": segment_pcm(j) if callable(segment_pcm) else
                    (_sha(f"{source_pcm}:{j}") if segment_pcm is None else segment_pcm),
                    "start": j * 1600, "stop": (j + 1) * 1600, "sample_rate": 16000, "duration_s": 0.1,
                    "prev": "", "next": "", "condition": ""})
    return out


def _eventset(meta: list[dict], seed: int = 0) -> EventSet:
    rng = np.random.default_rng(seed)
    n = len(meta)
    rows = np.repeat(np.arange(n), 2)
    cols = np.tile([0, 1], n)
    return EventSet(["T:rank1:f", "T:rank1:L"], rows, cols, rng.normal(size=2 * n), np.ones(2 * n, np.int8), meta,
                    stats={"window": "hann"})


def _analyze(meta: list[dict], unit_mode: str = "source_recording") -> dict:
    return analyze(_eventset(meta), unit_mode=unit_mode, cancel=False, profiles=False, synthetic_audits=False,
                   bootstrap=20, test_bootstrap=19, min_units=3)


def _independent_rows(count: int = 6) -> list[dict]:
    return [row for unit in INDEPENDENT for row in _rows(unit, count, source_pcm=_sha(f"PCM-{unit}"))]


# ------------------------------------------------------------------------------------------- cazul defect

def test_premise_old_rule_separates_the_two_copies():
    """Premisa demonstrației: după nume, cele două copii cad în părți opuse."""
    assert _name_rule_held(ORIGINAL) and not _name_rule_held(COPY)


def _copies_meta(original_rows=5, copy_rows=7) -> list[dict]:
    pcm = _sha("PCM-semnal-comun")
    return (_rows(ORIGINAL, original_rows, source_pcm=pcm) + _rows(COPY, copy_rows, source_pcm=pcm)
            + _independent_rows())


def test_renamed_copies_stay_on_one_side_in_stage_d():
    """DSR-23: două surse cu nume diferite și același PCM (aceleași intervale) rămân în aceeași parte."""
    meta = _copies_meta()
    report = _analyze(meta)
    independent_held = 6 * sum(_name_rule_held(u) for u in INDEPENDENT)
    copies_held = report["protocol"]["held_out_rows"] - independent_held
    # 5 rânduri ale originalului și 7 ale copiei: 0 sau 12 în held-out înseamnă aceeași parte; 5 sau 7, părți opuse
    assert copies_held in (0, 12), f"copiile sunt în părți opuse: {copies_held} rânduri ale lor în held-out"
    identity = report["protocol"]["physical_identity"]
    assert identity["components_merged"] == 1
    merged = identity["merged"][0]
    assert merged["units"] == sorted([ORIGINAL, COPY])
    assert "source_pcm" in merged["by"] and "segment_pcm" in merged["by"]
    assert merged["separated_by_name_rule"] is True
    assert identity["pairs_separated_by_name_rule"] == 1
    assert identity["overlap_after_split"] == 0
    held = set(report["protocol"]["held_out_unit_ids"])
    assert (ORIGINAL in held) == (COPY in held)


def test_renamed_copies_confirmed_speaker_mode():
    """Același semnal atribuit la doi contribuitori diferiți (``confirmed_speaker``): aceeași parte."""
    pcm = _sha("PCM-semnal-comun-2")
    a = _first("client-", True)
    b = _first("contribuitor-", False)
    meta = (_rows(a, 5, source_pcm=pcm, client=a, kind="client", recording="inregistrare-a")
            + _rows(b, 7, source_pcm=pcm, client=b, kind="client", recording="inregistrare-b")
            + [row for unit in INDEPENDENT for row in
               _rows(unit, 6, source_pcm=_sha(f"PCM-{unit}"), client=unit, kind="client", recording=f"rec-{unit}")])
    report = _analyze(meta, "confirmed_speaker")
    independent_held = 6 * sum(_name_rule_held(u) for u in INDEPENDENT)
    copies_held = report["protocol"]["held_out_rows"] - independent_held
    assert copies_held in (0, 12), f"copiile sunt în părți opuse: {copies_held} rânduri ale lor în held-out"
    assert report["protocol"]["physical_identity"]["components_merged"] == 1


def test_duplicated_interval_from_another_source_file():
    """Același interval (``segment_pcm_sha256`` identic) copiat într-un alt fișier sursă: aceeași parte."""
    shared = _sha("interval-comun")
    meta = (_rows(ORIGINAL, 5, source_pcm=_sha("PCM-A"), segment_pcm=lambda j: shared if j == 0 else _sha(f"A{j}"))
            + _rows(COPY, 7, source_pcm=_sha("PCM-B"), segment_pcm=lambda j: shared if j == 0 else _sha(f"B{j}"))
            + _independent_rows())
    report = _analyze(meta)
    independent_held = 6 * sum(_name_rule_held(u) for u in INDEPENDENT)
    assert report["protocol"]["held_out_rows"] - independent_held in (0, 12)
    merged = report["protocol"]["physical_identity"]["merged"][0]
    assert merged["by"] == ["segment_pcm"]


def test_external_split_that_separates_a_physical_copy_is_refused():
    """L01 în ``stage_d.cancellation``: un split furnizat care separă o componentă fizică este refuzat înainte
    de orice calcul (restul criteriilor DSR-32 rămân deschise)."""
    from phonolab.stage_d import StageDError, cancellation, design_for
    design, _, _ = design_for(_copies_meta(), "source_recording")
    with pytest.raises(StageDError, match="physical identity"):
        cancellation({}, design, [], unit_mode="source_recording", top=1, bootstrap=1, test_bootstrap=1,
                     min_units=1, workers=1, discovery={COPY, *INDEPENDENT}, held_out={ORIGINAL})


# ------------------------------------------------------------------------------------------- controlul pozitiv

def test_independent_records_keep_the_name_rule_and_reach_both_sides():
    """Înregistrări independente: partiția este exact cea a regulii pe nume și ambele părți sunt populate."""
    meta = _independent_rows()
    report = _analyze(meta)
    held = set(report["protocol"]["held_out_unit_ids"])
    assert held == {u for u in INDEPENDENT if _name_rule_held(u)}
    assert 0 < len(held) < len(INDEPENDENT)
    identity = report["protocol"]["physical_identity"]
    assert identity["components_merged"] == 0 and identity["pairs_separated_by_name_rule"] == 0
    assert identity["rows_without_pcm_identity"] == 0


def test_split_is_deterministic_under_row_reordering():
    meta = _copies_meta()
    first = _analyze(meta)
    shuffled = [meta[i] for i in np.random.default_rng(7).permutation(len(meta))]
    second = _analyze(shuffled)
    assert first["protocol"] == second["protocol"]


def test_empty_hashes_do_not_join_records_without_identity_evidence():
    """Două înregistrări fără identitate PCM (hash gol) și una cu hash invalid nu sunt unite; rândurile rămân
    în analiză și sunt raportate ca identitate neverificată."""
    a = _first("fara-hash-", True)
    b = _first("fara-hash-", False)
    c = _first("hash-invalid-", False)
    meta = (_rows(a, 5, source_pcm="", segment_pcm="") + _rows(b, 7, source_pcm="", segment_pcm="")
            + _rows(c, 3, source_pcm="abc", segment_pcm="ABC")
            + _independent_rows())
    report = _analyze(meta)
    held = set(report["protocol"]["held_out_unit_ids"])
    assert a in held and b not in held                      # regula pe nume, nicio unire
    identity = report["protocol"]["physical_identity"]
    assert identity["components_merged"] == 0
    assert identity["rows_without_pcm_identity"] == 15
    assert identity["invalid_values"]["source_pcm"] == 3 and identity["invalid_values"]["segment_pcm"] == 3
    assert identity["missing_values"]["source_pcm"] == 12
    assert report["protocol"]["discovery_rows"] + report["protocol"]["held_out_rows"] == len(meta)
