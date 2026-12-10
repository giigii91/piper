"""Lotul L05 al remedierii (AUDIT_COMPLET.md, DSR-32): mulțimile discovery / held-out primite de
``cancellation.search``, ``cancellation.confirm`` și ``stage_d.cancellation`` trebuie să fie disjuncte înainte de
orice ajustare de coeficienți sau estimare, iar scorurile calculate anterior se refolosesc numai pe împărțirea pe
care au fost calculate.

Toate datele sunt sintetice (``phonolab.stage_d_audit.speaker_corpus``: frecvențe scalate de vorbitor, niveluri
deplasate de intensitate, timpi scalați de ritm). Identitățile PCM sunt SHA-256 ale unor șiruri construite aici.

Sonda (:class:`_Probe`) înlocuiește funcțiile care ajustează coeficienți sau estimează (``fit_coefficients``,
``discover``, ``evaluate`` / ``evaluate_fitted``, ``decompose``, ``paired_unit_bootstrap``) cu una care oprește
calculul: un refuz corect apare înaintea oricărui apel al lor.

Numele noi (``ScoreProvenanceError``, ``split_provenance``) sunt importate în interiorul testelor: pe revizia veche
testele eșuează individual, fără eroare de colectare.
"""

import hashlib

import numpy as np
import pytest

from phonolab import cancellation as C
from phonolab.decompose import Design
from phonolab.stage_d_audit import speaker_corpus

SEED = 1
FREQ_RATIO = "internal:res16:rank:log(f2/f1)"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _corpus(copies: tuple[str, str] | None = None, source: str = "s0"):
    """Corpusul sintetic cu identități PCM pe fiecare rând. Cu ``copies=(a, b)``, rândurile unității ``source``
    sunt redenumite ``a`` și duplicate integral sub numele ``b`` (alt nume de unitate, altă înregistrare declarată,
    alte id-uri de segment; aceleași valori și aceleași SHA-256 PCM de sursă și de segment)."""
    columns, design = speaker_corpus(seed=SEED)
    unit = design.unit.copy()
    source_pcm = np.array([_sha(f"pcm-sursa-{u}") for u in unit])
    segment_pcm = np.array([_sha(f"pcm-segment-{s}") for s in design.segment_id])
    fields = dict(unit=unit, label=design.label, duration=design.duration, position=design.position, prev=design.prev,
                  next=design.next, condition=design.condition, recording=design.recording,
                  segment_id=design.segment_id, source_pcm=source_pcm, segment_pcm=segment_pcm)
    if copies is None:
        return columns, Design(**fields)
    a, b = copies
    rows = np.flatnonzero(unit == source)
    fields["unit"] = np.where(unit == source, a, unit)
    dup = {k: v[rows] for k, v in fields.items()}
    dup["unit"] = np.full(len(rows), b)
    dup["recording"] = np.array([f"{b}-inregistrare" for _ in rows])
    dup["segment_id"] = np.array([f"{b}-seg{i}" for i in range(len(rows))])
    merged = {k: np.concatenate([fields[k], dup[k]]) for k in fields}
    columns = {name: (np.concatenate([v, v[rows]]), np.concatenate([p, p[rows]])) for name, (v, p) in columns.items()}
    return columns, Design(**merged)


class _Estimated(RuntimeError):
    """Ajustare / estimare apelată (sonda a oprit calculul)."""


class _Probe:
    """Orice ajustare de coeficienți sau estimare oprește calculul cu :class:`_Estimated`."""

    NAMES = ("fit_coefficients", "discover", "evaluate", "evaluate_fitted", "decompose")

    def __init__(self, monkeypatch):
        from phonolab import inference

        self.calls = []
        for name in self.NAMES:
            monkeypatch.setattr(C, name, self._stop(name))
        monkeypatch.setattr(inference, "paired_unit_bootstrap", self._stop("paired_unit_bootstrap"))

    def _stop(self, name):
        def stop(*args, **kwargs):
            self.calls.append(name)
            raise _Estimated(name)
        return stop


def _search(columns, design, discovery, held, **kw):
    return C.search(columns, design, C.generate(list(columns)), discovery=discovery, held_out=held, top=4,
                    bootstrap=40, test_bootstrap=99, rng=np.random.default_rng(0), **kw)


# --------------------------------------------------------------------------- suprapuneri refuzate înainte de calcul

def test_one_common_unit_is_refused_before_any_fit(monkeypatch):
    columns, design = _corpus()
    discovery, held, _ = C.split_design(design)
    common = sorted(discovery)[0]
    probe = _Probe(monkeypatch)
    with pytest.raises(C.SplitIdentityError, match="1 unit"):
        _search(columns, design, discovery, held | {common})
    with pytest.raises(C.SplitIdentityError, match="1 unit"):
        C.confirm(columns, design, [], held_out=held | {common}, discovery=discovery)
    assert probe.calls == []


def test_identical_sets_are_refused_before_any_fit(monkeypatch):
    columns, design = _corpus()
    units = set(design.unit.tolist())
    probe = _Probe(monkeypatch)
    with pytest.raises(C.SplitIdentityError, match="identical"):
        _search(columns, design, units, set(units))
    with pytest.raises(C.SplitIdentityError, match="identical"):
        C.confirm(columns, design, [], held_out=set(units), discovery=units)
    assert probe.calls == []


def test_renamed_copies_on_opposite_sides_are_refused_before_any_fit(monkeypatch):
    a, b = "copie-redenumita-a", "copie-redenumita-b"
    columns, design = _corpus(copies=(a, b))
    base, held_base, _ = C.split_design(_corpus()[1])
    discovery = (base - {"s0"}) | {a} if "s0" in base else base | {a}
    held = (held_base - {"s0"}) | {b}
    assert not discovery & held                                   # numele sunt disjuncte; identitatea fizică nu
    # scoruri calculate corect (pe discovery) înainte de sondă: confirm trebuie să le refuze, nu să le estimeze
    scored = C.discover(columns, design, C.generate(list(columns)), discovery=discovery)
    selected = C.select(scored, 4)
    assert selected
    probe = _Probe(monkeypatch)
    with pytest.raises(C.SplitIdentityError, match="physical identity"):
        _search(columns, design, discovery, held)
    with pytest.raises(C.SplitIdentityError, match="physical identity"):
        C.confirm(columns, design, selected, held_out=held, discovery=discovery)
    from phonolab.cancellation import ScoreProvenanceError
    with pytest.raises(ScoreProvenanceError, match="SPLIT_NOT_GIVEN"):
        C.confirm(columns, design, selected, held_out=held)
    assert probe.calls == []


def test_stage_d_cancellation_refuses_overlaps_before_any_fit(monkeypatch):
    from phonolab import stage_d

    columns, design = _corpus()
    discovery, held, _ = C.split_design(design)
    calls = []
    monkeypatch.setattr(stage_d, "_discover_chunk", lambda *a, **k: calls.append("discover") or [])
    monkeypatch.setattr(stage_d, "_effects_chunk", lambda *a, **k: calls.append("effects") or [])
    kw = dict(unit_mode="source_recording", top=4, bootstrap=20, test_bootstrap=49, min_units=12, workers=1, budget=40)
    outside = "unitate-fara-randuri"                              # comună, dar fără rânduri în design
    # primele două erau refuzate deja de garda L01 (componentă fizică pe ambele părți); a treia nu are rânduri,
    # deci nicio componentă: numai intersecția numelor o refuză
    for disc, hold, pattern in ((discovery, held | {sorted(discovery)[0]}, "physical identity split"),
                                (discovery, set(discovery), "physical identity split"),
                                (discovery | {outside}, held | {outside}, "1 unit")):
        with pytest.raises(stage_d.StageDError, match=pattern):
            stage_d.cancellation(columns, design, list(columns), discovery=disc, held_out=hold, **kw)
    assert calls == []


# --------------------------------------------------------------------------- controlul: split valid și disjunct

def test_valid_disjoint_split_proceeds_with_expected_denominators():
    columns, design = _corpus()
    discovery, held, _ = C.split_design(design)
    assert discovery and held and not discovery & held
    out = _search(columns, design, discovery, held)
    assert out["summary"]["discovery_units"] == len(discovery)
    assert out["summary"]["held_out_units"] == len(held)
    # fiecare relație e prezentă pe toate rândurile: numitorii sunt toate unitățile fiecărei părți
    assert all(s["units"] == len(discovery) for s in out["discovery"] if s["status"] != "CONSTANT")
    assert out["evaluated"] and all(e["paired"]["units"] == len(held) for e in out["evaluated"])
    status = {e["name"]: e["status"] for e in out["evaluated"]}
    assert status.get(FREQ_RATIO) == "REDUCES_UNIT_EFFECT_HELD_OUT", status


def test_valid_split_with_copies_on_one_side_proceeds_and_reports_the_guard():
    a, b = "copie-redenumita-a", "copie-redenumita-b"
    columns, design = _corpus(copies=(a, b))
    discovery, held, audit = C.split_design(design)
    assert {a, b} <= discovery or {a, b} <= held                  # o singură componentă, o singură parte
    out = _search(columns, design, discovery, held)
    guard = out["split_guard"]
    assert guard["discovery_units"] == len(discovery) and guard["held_out_units"] == len(held)
    assert set(guard["identities_checked"]) == {"recording", "source_pcm", "segment_pcm"}
    assert guard["components"] == len(set(design.unit.tolist())) - 1
    assert out["summary"]["discovery_units"] == len(discovery)


# --------------------------------------------------------------------------- scoruri calculate anterior

def _two_splits(design):
    """Două împărțiri valide ale aceluiași corpus (regula L01, alt salt) și unitățile pe care a doua le mută din
    discovery-ul primei în held-out."""
    first = C.split_design(design)[:2]
    for k in range(50):
        second = C.split_design(design, salt=f"a-doua-impartire-{k}")[:2]
        moved = first[0] & second[1]
        if moved and second[0] != first[0]:
            return first, second, sorted(moved)
    raise AssertionError("nicio a doua împărțire nu mută o unitate")


def test_scores_are_reused_on_the_split_they_were_computed_on(monkeypatch):
    columns, design = _corpus()
    (d1, h1), _, _ = _two_splits(design)
    fresh = _search(columns, design, d1, h1)
    scored = C.discover(columns, design, C.generate(list(columns)), discovery=d1)
    calls = []
    real = C.discover
    monkeypatch.setattr(C, "discover", lambda *a, **k: calls.append(1) or real(*a, **k))
    reused = _search(columns, design, d1, h1, scored=scored)
    assert calls == []                                            # nimic recalculat
    assert reused["score_provenance"]["reused"] == len(scored) and reused["score_provenance"]["recomputed"] == 0
    assert [(e["name"], e["status"]) for e in reused["evaluated"]] == [(e["name"], e["status"]) for e in fresh["evaluated"]]
    assert ([e["paired"]["raw"].get("delta") for e in reused["evaluated"]]
            == [e["paired"]["raw"].get("delta") for e in fresh["evaluated"]])
    # confirm direct: aceleași scoruri, aceeași împărțire -> acceptate
    out = C.confirm(columns, design, C.select(scored, 4), held_out=h1, discovery=d1, bootstrap=20, test_bootstrap=49)
    assert len(out["evaluated"]) == 4 and out["split_guard"]["held_out_units"] == len(h1)


def test_scores_of_another_split_moving_a_contributing_unit_are_refused_or_recomputed():
    from phonolab.cancellation import ScoreProvenanceError, split_provenance

    columns, design = _corpus()
    (d1, h1), (d2, h2), moved = _two_splits(design)
    scored = C.discover(columns, design, C.generate(list(columns)), discovery=d1)
    selected = C.select(scored, 4)
    # unitățile mutate au contribuit la scoruri: rândurile lor sunt în discovery-ul primei împărțiri
    in_d1 = set(design.unit[np.isin(design.unit, list(d1))].tolist())
    assert set(moved) <= in_d1 and all(s["units"] == len(d1) for s in selected)
    with pytest.raises(ScoreProvenanceError, match="OTHER_SPLIT"):
        C.confirm(columns, design, selected, held_out=h2, discovery=d2, bootstrap=20, test_bootstrap=49)
    with pytest.raises(ScoreProvenanceError, match="SPLIT_NOT_GIVEN"):
        C.confirm(columns, design, selected, held_out=h2, bootstrap=20, test_bootstrap=49)
    out = _search(columns, design, d2, h2, scored=scored)
    report = out["score_provenance"]
    assert report["reused"] == 0 and report["recomputed"] == len(scored)
    assert report["recomputed_by_reason"] == {"OTHER_SPLIT": len(scored)}
    expected = split_provenance(design, d2)
    assert all(s["split_provenance"] == expected for s in out["discovery"])
    reference = C.discover(columns, design, C.generate(list(columns)), discovery=d2)
    assert [(s["name"], s["status"], s.get("lambda")) for s in out["discovery"]] == \
           [(s["name"], s["status"], s.get("lambda")) for s in reference]
    assert [s.get("lambda") for s in out["discovery"]] != [s.get("lambda") for s in scored]


def test_old_scores_of_unknown_origin_are_refused_or_recomputed():
    from phonolab.cancellation import ScoreProvenanceError

    columns, design = _corpus()
    d1, h1, _ = C.split_design(design)
    scored = C.discover(columns, design, C.generate(list(columns)), discovery=d1)
    legacy = [{k: v for k, v in s.items() if k != "split_provenance"} for s in scored]
    with pytest.raises(ScoreProvenanceError, match="UNKNOWN_ORIGIN"):
        C.confirm(columns, design, C.select(legacy, 4), held_out=h1, discovery=d1, bootstrap=20, test_bootstrap=49)
    # un scor vechi purtând doar coeficientul (fără niciun alt câmp) are tot origine necunoscută
    power = next(s for s in scored if s["op"] == "power")
    bare = {k: power[k] for k in ("name", "op", "inputs", "family", "lambda", "lambda_se")}
    with pytest.raises(ScoreProvenanceError, match="UNKNOWN_ORIGIN"):
        C.confirm(columns, design, [{**bare, "path": "CANCELLATION"}], held_out=h1, discovery=d1)
    out = _search(columns, design, d1, h1, scored=legacy)
    assert out["score_provenance"]["recomputed_by_reason"] == {"UNKNOWN_ORIGIN": len(legacy)}
    assert [(s["name"], s["status"], s.get("lambda")) for s in out["discovery"]] == \
           [(s["name"], s["status"], s.get("lambda")) for s in scored]
    # o definiție de relație fără nimic ajustat rămâne acceptată (compatibil cu test_stage_d3)
    diff = next(r for r in C.generate(list(columns)) if r["op"] == "diff")
    entry = C.confirm(columns, design, [{**diff, "path": "CANCELLATION"}], held_out=h1, bootstrap=20,
                      test_bootstrap=49)["evaluated"][0]
    assert entry["name"] == diff["name"] and entry["status"]


def test_stage_d_ledger_scores_of_another_split_are_recomputed(tmp_path):
    from phonolab.cancellation import split_provenance
    from phonolab.stage_d import RelationLedger, cancellation

    columns, design = _corpus()
    (d1, h1), (d2, h2), _ = _two_splits(design)
    kw = dict(unit_mode="source_recording", top=4, bootstrap=20, test_bootstrap=49, min_units=12, workers=1,
              exploration=0.1, budget=40, schedule_block=40, chain_budget=0, lazy_budget=0)
    ledger = RelationLedger(tmp_path / "rel.sqlite", "code")
    first = cancellation(columns, design, list(columns), discovery=d1, held_out=h1, ledger=ledger, **kw)
    assert first["summary"]["resumed_from_ledger"] == 0
    again = cancellation(columns, design, list(columns), discovery=d1, held_out=h1, ledger=ledger, **kw)
    assert again["summary"]["resumed_from_ledger"] == len(again["discovery"]) > 0    # aceeași împărțire: refolosit
    second = cancellation(columns, design, list(columns), discovery=d2, held_out=h2, ledger=ledger, **kw)
    summary = second["summary"]
    assert summary["resumed_from_ledger"] == 0
    assert summary["score_provenance"]["ledger_recomputed"] == {"OTHER_SPLIT": len(second["discovery"])}
    expected = split_provenance(design, d2)
    assert all(s["split_provenance"] == expected for s in second["discovery"])
    reference = cancellation(columns, design, list(columns), discovery=d2, held_out=h2, **kw)
    assert [(s["name"], s["status"], s.get("lambda")) for s in second["discovery"]] == \
           [(s["name"], s["status"], s.get("lambda")) for s in reference["discovery"]]
    assert [(e["name"], e["status"]) for e in second["evaluated"]] == \
           [(e["name"], e["status"]) for e in reference["evaluated"]]
    ledger.close()
