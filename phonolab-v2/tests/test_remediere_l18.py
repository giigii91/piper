"""Lotul L18 al remedierii (AUDIT_COMPLET.md: TS-07).

TS-07: dominanța unei componente în banda proprie (``Lb``) împărțea mediana puterii componentei, luată numai pe
punctele ei valide, la energia medie a benzii pe toate cadrele eligibile ale intervalului. O componentă singură în
banda ei, prezentă pe jumătate sau pe un sfert din interval (un ton din altă bandă ține toate cadrele eligibile),
primea +3,01 dB, respectiv +6,02 dB, în loc de aproximativ 0 dB; chiar pe tot intervalul, cadrele de la margini intrau
numai în numitor. Acum ambele puteri sunt medii pe același suport (cadrele cu punct valid ale componentei, eligibile),
cu ponderi egale, fără plafonare la 0 dB; suportul insuficient sau banda neseparabilă rămân UNMEASURABLE. Revizia
evenimentelor se schimbă, deci evenimentele și seturile de evenimente vechi nu sunt reutilizate.

Referința fiecărui caz este calculată independent din semnalul sintetic: STFT proprie (fereastra Blackman-Harris
periodică scrisă din coeficienți, zerouri în afara înregistrării, normalizare Parseval proprie), puterea reală a
componentei în fereastră (semnalul componentei singure) și energia care ajunge efectiv în bandă (semnalul complet).
Toleranța, 0,01 dB, este fixată dinainte: mult sub efectul defectului (3,01 dB la 50 %) și sub incertitudinea
nivelului unui punct.

Toate datele sunt sintetice. Testele nu importă nume noi la nivelul modulului: pe codul anterior fiecare test eșuează
la aserțiunea lui (sau la numele nou, pentru verificarea directă a funcției).
"""
from __future__ import annotations

import contextlib
import io
import json
import math

import numpy as np
import pytest

from phonolab import cli
from phonolab import events as events_module
from phonolab.context import load_context
from phonolab.measurement import MeasureConfig, analyze
from phonolab.stage_d import EventSet, collect_events, eventset_provenance
from phonolab.surfaces import energy_spectrum, floor_energy, select_frames
from phonolab.tracking import describe

from test_remediere_l04 import population_root

RATE, DUR = 16000, 1.0
BH = (0.35875, 0.48829, 0.14128, 0.01168)
BAND_1K = (62.5 * 2 ** 4, 62.5 * 2 ** (13 / 3))          # [1000, 1259.9) Hz
TOLERANCE_DB = 0.01
OTHER = (450.0, 0.30, (0.0, DUR), 0.3)                  # band [396.9, 500) Hz: keeps every frame eligible


def _tone(freq, amp, span=(0.0, DUR), phase=0.0):
    t = np.arange(int(DUR * RATE)) / RATE
    return amp * np.sin(2 * np.pi * freq * t + phase) * ((t >= span[0]) & (t < span[1]))


def _pcm(x):
    return np.round(np.asarray(x) * 32767) / 32767


def _own_energies(signal, first, size, band):
    """Independent STFT: per frame, the windowed mean square and the energy of the band bins."""
    n = np.arange(size)
    window = sum((-1) ** k * a * np.cos(2 * np.pi * k * n / size) for k, a in enumerate(BH))
    padded = np.concatenate([np.zeros(size), signal, np.zeros(size)])
    framed = padded[first[:, None] + size + n[None, :]] * window[None, :]
    spectrum = np.abs(np.fft.rfft(framed, axis=1)) ** 2
    weights = np.full(spectrum.shape[1], 2.0)
    weights[0] = 1.0
    if size % 2 == 0:
        weights[-1] = 1.0
    freqs = np.fft.rfftfreq(size, 1 / RATE)
    inside = (freqs >= band[0]) & (freqs < band[1])
    total = np.sum(framed ** 2, axis=1) / float(np.sum(window ** 2))
    in_band = (spectrum[:, inside] * weights[inside]).sum(axis=1) / (size * float(np.sum(window ** 2)))
    return total, in_band


def _measure(parts, resolution, other=OTHER):
    """Measure the sum of ``parts`` (+ ``other``) through the real path; returns everything the references need."""
    signal = _pcm(sum(_tone(*p) for p in parts) + (_tone(*other) if other else 0.0))
    piece = analyze(signal, RATE, MeasureConfig(resolutions_s=(resolution,)))
    events = events_module.segment_events(piece, describe(piece), 0.0, DUR, "isolated")
    res = piece.resolutions[0]
    frames = select_frames(res, 0.0, DUR, "isolated")
    alive = energy_spectrum(res, frames).sum(axis=1) > floor_energy(res, frames)
    return {"signal": signal, "events": events, "entry": events["resolutions"][0], "res": res, "frames": frames,
            "alive": alive, "first": (res.anchors - res.spec.offset)[frames], "size": res.spec.size}


def _component(m, freq):
    table = m["entry"]["components"]
    row = int(np.argmin(np.abs(table[:, events_module.CF["frequency_hz"]] - freq)))
    assert abs(table[row, events_module.CF["frequency_hz"]] - freq) < 5
    points = m["entry"]["trajectories"]
    return row, table[row], points[points[:, 0] == row]


def _reference(m, part, band=BAND_1K):
    """Independent reference of Lb on the code's common support (frames with a valid point, eligible) and on the
    frames whose whole window lies inside the component's active span; plus the old definition's value."""
    row, table, trajectory = _component(m, part[0])
    position = np.searchsorted(m["frames"], trajectory[:, 1].astype(int))
    support = position[m["alive"][position]]
    power, _ = _own_energies(_pcm(_tone(*part)), m["first"], m["size"], band)
    _, own_band = _own_energies(_pcm(_tone(*part)), m["first"], m["size"], band)
    _, band_energy = _own_energies(m["signal"], m["first"], m["size"], band)
    start = m["first"] / RATE
    span = part[2] if len(part) > 2 else (0.0, DUR)
    covered = (start >= span[0]) & (start + m["size"] / RATE <= span[1])
    amp = part[1]
    return {
        "Lb": float(table[events_module.CF["band_dominance_db"]]),
        "support": len(support), "valid_points": len(trajectory), "eligible": int(m["alive"].sum()),
        "on_support": 10 * math.log10(power[support].mean() / band_energy[support].mean()),
        "on_covered_frames": 10 * math.log10(power[covered].mean() / band_energy[covered].mean()),
        "old_definition": 10 * math.log10((amp ** 2 / 2) / band_energy[m["alive"]].mean()),
        "reach": float(own_band[support].mean() / power[support].mean()),
    }


@pytest.mark.parametrize("fraction", [1.0, 0.5, 0.25], ids=["whole", "half", "quarter"])
def test_ts07_component_alone_in_its_band_is_measured_on_its_own_frames(fraction):
    """O componentă (1100 Hz) singură în banda ei [1000, 1260) Hz, activă pe tot segmentul, pe jumătate și pe un
    sfert; un ton de 450 Hz ține toate cadrele eligibile. ``Lb`` este egal cu referința independentă pe același suport
    (aproximativ 0 dB, deoarece toată energia componentei ajunge în bandă), oricât din interval ar ocupa componenta;
    nu mai urmează definiția veche (+3,01 dB / +6,02 dB)."""
    on = (DUR - fraction * DUR) / 2
    part = (1100.0, 0.25, (on, on + fraction * DUR))
    m = _measure([part], 0.032)
    ref = _reference(m, part)
    assert ref["eligible"] == len(m["frames"]) and ref["support"] == ref["valid_points"]
    assert ref["reach"] > 0.9999                                       # the component's energy is in its band
    assert abs(ref["on_support"] - ref["on_covered_frames"]) < TOLERANCE_DB
    assert abs(ref["Lb"] - ref["on_support"]) < TOLERANCE_DB, ref
    if fraction < 1:
        assert ref["old_definition"] > 2.9                             # the defect's size on this stimulus


def test_ts07_value_is_not_capped_at_zero_db():
    """Componentă la 1015 Hz, singură în bandă: lobul principal al ferestrei de 32 ms iese parțial sub 1000 Hz, deci
    o parte din energia ei nu ajunge în bandă. Valoarea corectă este pozitivă și egală cu referința; o plafonare la
    0 dB ar ascunde-o."""
    part = (1015.0, 0.25, (0.25, 0.75))
    m = _measure([part], 0.032)
    ref = _reference(m, part)
    assert ref["reach"] < 0.99 and ref["on_support"] > 0.05
    assert abs(ref["Lb"] - ref["on_support"]) < TOLERANCE_DB, ref
    assert ref["Lb"] > 0.05


@pytest.mark.parametrize("weak_span", [(0.0, DUR), (0.25, 0.75)], ids=["both_whole", "weak_half"])
def test_ts07_two_resolvable_components_share_the_band_by_their_powers(weak_span):
    """Control: două componente rezolvabile în aceeași bandă (1070 Hz, A = 0,25 și 1190 Hz, A = 0,125, raport de
    putere 4), fereastra de 128 ms. Fiecare ``Lb`` este egal cu referința pe suportul ei; cu ambele pe tot segmentul,
    raportul recuperează contribuția fiecăreia: 10·log10(0,8) și 10·log10(0,2), iar fracțiile însumează 1. Cu
    componenta slabă activă pe jumătate, fracția celei puternice crește pe cadrele în care banda o conține numai pe ea."""
    strong, weak = (1070.0, 0.25, (0.0, DUR)), (1190.0, 0.125, weak_span, 1.1)
    m = _measure([strong, weak], 0.128)
    r_strong, r_weak = _reference(m, strong), _reference(m, weak)
    for ref in (r_strong, r_weak):
        assert ref["support"] >= 100
        assert abs(ref["Lb"] - ref["on_support"]) < TOLERANCE_DB, ref
    assert abs(r_weak["Lb"] - 10 * math.log10(0.2)) < TOLERANCE_DB
    if weak_span == (0.0, DUR):
        assert abs(r_strong["Lb"] - 10 * math.log10(0.8)) < TOLERANCE_DB
        assert abs(10 ** (r_strong["Lb"] / 10) + 10 ** (r_weak["Lb"] / 10) - 1) < 0.003
    else:
        assert r_strong["Lb"] > 10 * math.log10(0.8) + 0.1


def test_ts07_insufficient_common_support_stays_unmeasurable():
    """Suport comun insuficient: (1) banda proprie neseparabilă la rezoluție (450 Hz, banda [396,9, 500) Hz mai
    îngustă decât doi lobi la 32 ms): NaN în tabel, trăsătura ``Lb`` absentă în D (UNMEASURABLE), deși componenta are
    sute de puncte; (2) direct pe definiție: sub 3 cadre comune componentei și cadrelor eligibile, sau energia benzii pe
    suport sub pragul ei, valoarea este NaN, nu o valoare calculată pe alt suport."""
    m = _measure([(1100.0, 0.25, (0.25, 0.75))], 0.032)
    row, table, _ = _component(m, 450.0)
    assert table[events_module.CF["clean_points"]] > 100
    assert math.isnan(table[events_module.CF["band_dominance_db"]])
    features = events_module.segment_features(m["events"])
    assert abs(features["isolated:res32:crank1:f"][1] - 450.0) < 1               # the 450 Hz component
    assert "isolated:res32:crank1:L" in features and "isolated:res32:crank1:Lb" not in features
    band_dominance = events_module.band_dominance
    frames = np.arange(10, 30)
    bands = {"frames": frames, "energy": np.full((20, 21), np.nan), "floor": np.full((20, 21), np.nan)}
    bands["energy"][:, 5], bands["floor"][:, 5] = 1.0, 1e-6
    points, amps = frames[:8], np.full(8, math.sqrt(2.0))
    value, count = band_dominance(points, amps, 5, bands, np.ones(20, bool))
    assert count == 8 and abs(value) < 1e-12                           # 1 / 1: 0 dB
    alive = np.zeros(20, bool)
    alive[[0, 1]] = True                                               # 2 common frames
    value, count = band_dominance(points, amps, 5, bands, alive)
    assert math.isnan(value) and count == 2
    bands["floor"][:, 5] = 2.0                                         # band energy under its floor
    assert math.isnan(band_dominance(points, amps, 5, bands, np.ones(20, bool))[0])
    assert math.isnan(band_dominance(points, amps, 6, bands, np.ones(20, bool))[0])   # band not separable


def test_ts07_lb_reaches_the_stage_d_property():
    """Trasare până în D: trăsătura ``<mod>:<rezoluție>:crank<k>:Lb`` (și ``lrank``) produsă de ``segment_features``
    pentru setul de evenimente are valoarea componentei, adică aproximativ 0 dB pentru componenta prezentă pe
    jumătate din interval (pe codul vechi: +3,02 dB)."""
    part = (1100.0, 0.25, (0.25, 0.75))
    m = _measure([part], 0.032)
    _, table, _ = _component(m, 1100.0)
    features = events_module.segment_features(m["events"])
    names = [n for n in features if n.endswith(":Lb")]
    assert names and all(n.split(":")[2].startswith(("crank", "lrank", "rank", "brank")) for n in names)
    values = {features[n][1] for n in names}
    assert all(features[n][0] == 1 for n in names)
    assert values == {float(table[events_module.CF["band_dominance_db"]])}
    assert all(abs(v) < TOLERANCE_DB for v in values)


def test_ts07_l_minus_energy_keeps_its_own_definition():
    """``L−energy`` (gramatica, „component vs global”) păstrează definiția proprie: nivelul de vârf al componentei
    față de energia medie a intervalului pe toate cadrele eligibile. Pentru un ton pur singur (fără alt ton), el este
    +3,01 dB (vârf față de RMS), plus contribuția cadrelor de la margini, egal cu referința independentă, în timp ce
    ``Lb`` este aproximativ 0 dB: offsetul de +3,01 dB aparține lui ``L−energy``, nu dominanței."""
    part = (1100.0, 0.25, (0.0, DUR))
    m = _measure([part], 0.032, other=None)
    _, table, _ = _component(m, 1100.0)
    total, _ = _own_energies(m["signal"], m["first"], m["size"], BAND_1K)
    reference = 20 * math.log10(0.25) - 10 * math.log10(total[m["alive"]].mean())
    l_minus_energy = float(table[events_module.CF["level_db"]]) - float(m["entry"]["energy_db"])
    assert abs(l_minus_energy - reference) < TOLERANCE_DB
    assert abs(reference - 10 * math.log10(2)) < 0.05                  # peak vs RMS: +3.0103 dB, plus the edges
    assert abs(float(table[events_module.CF["band_dominance_db"]])) < TOLERANCE_DB


def test_ts07_events_written_before_l18_are_not_reused(tmp_path, monkeypatch, capsys):
    """Un cache de evenimente și un set de evenimente scrise sub definiția veche (revizia anterioară, numărătorul pe
    punctele componentei și numitorul pe tot intervalul): sub codul curent setul este REVISION_CHANGED, ``stage-d`` îl
    recolectează recalculând toate evenimentele (nicio intrare veche reutilizată), iar valorile ``Lb`` sunt cele ale
    unei colectări de la zero, diferite de cele vechi. Proba cu codul real anterior este în registru."""
    def legacy(points, amplitudes, band, bands, alive):
        alive = np.asarray(alive, dtype=bool)
        if band < 0 or not np.isfinite(bands["energy"][:, band]).any():
            return math.nan, 0
        energy = float(bands["energy"][alive, band].mean())
        if not energy > float(bands["floor"][alive, band].mean()):
            return math.nan, 0
        return 10 * math.log10(max(float(np.median(amplitudes)) ** 2 / 2, 1e-300)) - 10 * math.log10(energy), len(points)

    root, _ = population_root(tmp_path / "date", excluded=0)
    corpus = load_context(root, splits=("train",))
    config = MeasureConfig(resolutions_s=(0.032,))
    work = tmp_path / "lucru"
    work.mkdir()
    current_revision = events_module.EVENTS_REVISION
    monkeypatch.setattr(events_module, "band_dominance", legacy)
    monkeypatch.setattr(events_module, "EVENTS_REVISION", "D9")
    import phonolab.stage_d as stage_d_module
    monkeypatch.setattr(stage_d_module, "EVENTS_REVISION", "D9")
    monkeypatch.setattr(stage_d_module, "FEATURES_REVISION", "D9+" + events_module.FEATURES_REVISION.split("+", 1)[1])
    old = collect_events(corpus, work / "cache.sqlite", config=config, modes=("isolated",))
    old.save(work / "events.npz")
    monkeypatch.undo()
    assert events_module.EVENTS_REVISION == current_revision != "D9"

    def lb(eventset):
        out = {}
        for name in eventset.names:
            if name.endswith(":Lb"):
                values, states = eventset.column(name)
                out.update({(name, int(r)): float(values[r]) for r in np.flatnonzero(states == 1)})
        return out

    old_values = lb(old)
    assert old_values
    assert eventset_provenance(EventSet.load(work / "events.npz"))["status"] == "REVISION_CHANGED"
    arguments = ["stage-d", "--dataset", str(root), "--events", str(work / "events.npz"), "--event-cache",
                 str(work / "cache.sqlite"), "--checkpoint", str(work / "ckpt"), "--output", str(tmp_path / "o"),
                 "--mode", "isolated", "--config", json.dumps({"resolutions_s": [0.032]}), "--min-units", "2",
                 "--bootstrap", "4", "--test-bootstrap", "4", "--no-cancellation", "--no-profiles",
                 "--no-synthetic-audits"]
    capsys.readouterr()
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            code = cli.main(arguments)
        except SystemExit as stop:
            code = stop.code
    err = capsys.readouterr().err
    assert code in (0, None) and "REVISION_CHANGED" in err and "collected again" in err
    renewed = EventSet.load(work / "events.npz")
    assert eventset_provenance(renewed)["status"] == "VERIFIED"
    assert renewed.stats["computed"] == len(renewed.meta)               # no event of the old revision reused
    scratch = collect_events(corpus, tmp_path / "scratch.sqlite", config=config, modes=("isolated",))
    new_values = lb(renewed)
    assert new_values == lb(scratch)
    common = set(old_values) & set(new_values)
    assert common and any(abs(old_values[k] - new_values[k]) > 1e-6 for k in common)
