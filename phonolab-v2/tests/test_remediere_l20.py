"""L20 — AC-05, AC-13, AC-15 (numai stimuli sintetici).

* **AC-05:** un interval care are cadre, dar niciun cadru peste pragul de măsurare, nu are energie: ``energy_db`` este
  NaN și UNMEASURABLE cu motivul lui (DIGITAL_SILENCE / BELOW_FLOOR; NO_FRAMES fără nicio fereastră), nu −3000 dB
  PRESENT (``max(0, 1e-300)``). Starea este urmărită până în setul de evenimente D, în relațiile gramaticii care
  folosesc ``energy_db``, în raport și în export. Controale: un ton măsurabil și un interval cu cadre eligibile și
  neeligibile (energia este media cadrelor eligibile).
* **AC-13:** toleranța localizării în sursă este în unitatea formatului fișierelor decodate (LSB-ul containerului PCM,
  distanța float32 a unui container float), nu ``2/32768`` pentru orice format. Aceeași configurație (2 unități,
  50 ms) pentru PCM16, PCM24 și float32 (plus PCM8): două copii ale aceluiași fragment, una la poziția declarată cu o
  diferență acceptată de toleranța fixă PCM16 (100 LSB24), una identică; două poziții plauzibile; o potrivire exactă.
* **AC-15:** predicția multirezoluție păstrează semnul ponderilor ferestrei (lobii negativi ai flat-top); comparată cu
  o sumă complexă directă pe eșantioanele ferestrei reale, în amplitudine și în fază, cu un martor Hann. Bornele și
  SD-urile predicției folosesc ``|w|`` (ca borna AC-01), predicția folosește ``w``.

Numele noi (``format_unit``, ``interval_energy``, ``energy_unmeasurable_summary``...) se importă în interiorul
testelor: pe codul vechi fiecare test eșuează la propria aserțiune. Toleranțele sunt fixate înainte de rulare.
"""
from __future__ import annotations

import csv
import json
import math
import wave
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab import events as events_module
from phonolab.context import load_context
from phonolab.events import _long_window_prediction, _trajectory_test, measure_events, segment_features
from phonolab.fourier import WindowSpec, window_values
from phonolab.measurement import MeasureConfig, analyze_interior
from phonolab.surfaces import PRESENT, UNMEASURABLE, energy_spectrum, floor_energy, select_frames

RATE = 16000
RELATIVE = 1e-12            # sums over the same samples: equal up to the float64 rounding
TOLERANCE_DB = 0.01


# ============================================================================================ AC-05

def _ac05_record():
    """Tone 0–0.3 s, digital silence, sparse 1-LSB clicks (below the floor) 0.42–0.58 s, tone 0.7–1 s (PCM16 grid)."""
    t = np.arange(RATE) / RATE
    x = np.zeros(RATE)
    x[: int(0.3 * RATE)] = 0.3 * np.sin(2 * np.pi * 440 * t[: int(0.3 * RATE)])
    x[int(0.7 * RATE):] = 0.3 * np.sin(2 * np.pi * 660 * t[int(0.7 * RATE):])
    x[int(0.42 * RATE):int(0.58 * RATE):37] = 1.0 / 32768
    return np.round(x * 32767) / 32768


AC05 = {"silence": (0.31, 0.41, "DIGITAL_SILENCE"), "below_floor": (0.43, 0.57, "BELOW_FLOOR")}


@pytest.mark.parametrize("case", sorted(AC05))
def test_ac05_frames_without_measurable_energy_are_unmeasurable(case):
    """Intervalul are cadre la fiecare rezoluție, dar niciunul peste prag: ``energy_db`` este NaN, trăsătura D este
    UNMEASURABLE (nu −3000 dB PRESENT), cu motivul propriu."""
    a, b, reason = AC05[case]
    x = _ac05_record()
    ev = measure_events(x, RATE, int(a * RATE), int(b * RATE), "internal")
    feats = segment_features(ev)
    for entry in ev["resolutions"]:
        assert entry["frames"] > 0 and entry["alive_fraction"] == 0.0
        assert math.isnan(entry["energy_db"]), (entry["label"], entry["energy_db"])
        state, value = feats[f"internal:res{entry['label']}:energy_db"]
        assert state == UNMEASURABLE and math.isnan(value)
        assert entry.get("energy_reason") == reason


def test_ac05_interval_without_frames_and_silent_frames_have_their_own_reasons():
    """10 ms de tăcere: ferestrele de 4 și 8 ms au cadre (DIGITAL_SILENCE), cele de 16–64 ms nu au niciun cadru
    (NO_FRAMES). Ambele sunt UNMEASURABLE, cu motive diferite."""
    x = _ac05_record()
    ev = measure_events(x, RATE, int(0.40 * RATE), int(0.41 * RATE), "internal")
    reasons = {entry["label"]: (entry["frames"], entry.get("energy_reason")) for entry in ev["resolutions"]}
    feats = segment_features(ev)
    for label, (frames, reason) in reasons.items():
        assert feats[f"internal:res{label}:energy_db"][0] == UNMEASURABLE
        assert reason == ("DIGITAL_SILENCE" if frames else "NO_FRAMES"), (label, frames, reason)
    assert {r for _, r in reasons.values()} == {"DIGITAL_SILENCE", "NO_FRAMES"}


def test_ac05_measurable_tone_control():
    """Control: tonul de amplitudine 0,3 are energia ``10 log10(0,3²/2)`` = −13,468 dB, PRESENT la orice rezoluție,
    fără motiv de nemăsurabilitate."""
    x = _ac05_record()
    ev = measure_events(x, RATE, int(0.05 * RATE), int(0.25 * RATE), "internal")
    feats = segment_features(ev)
    expected = 10 * math.log10(0.3 ** 2 / 2)
    for entry in ev["resolutions"]:
        state, value = feats[f"internal:res{entry['label']}:energy_db"]
        assert state == PRESENT and abs(value - expected) < TOLERANCE_DB
        assert not entry.get("energy_reason")


def test_ac05_mixed_interval_energy_is_the_mean_of_the_eligible_frames():
    """Interval 0,20–0,40 s: ton, apoi tăcere. Energia raportată este media cadrelor eligibile, recalculată independent
    din analiza intervalului (nu media tuturor cadrelor, cu ~3 dB mai mică); ``alive_fraction`` spune ce fracție a
    contribuit."""
    x = _ac05_record()
    a, b = int(0.20 * RATE), int(0.40 * RATE)
    ev = measure_events(x, RATE, a, b, "internal")
    piece = analyze_interior(x[a:b], RATE)
    for resolution, entry in zip(piece.resolutions, ev["resolutions"]):
        frames = select_frames(resolution, 0.0, (b - a) / RATE, "internal")
        e = energy_spectrum(resolution, frames).sum(axis=1)
        alive = e > floor_energy(resolution, frames)
        assert 0 < alive.sum() < len(frames)
        assert entry["alive_fraction"] == pytest.approx(alive.mean(), rel=RELATIVE)
        eligible = 10 * math.log10(e[alive].mean())
        assert entry["energy_db"] == pytest.approx(eligible, rel=RELATIVE)
        assert eligible - 10 * math.log10(e.mean()) > 1.0


def _write_pcm16(path, x):
    wavfile.write(path, RATE, np.round(x * 32767).astype(np.int16))


def _silence_corpus(root: Path):
    """4 vorbitori TRAIN; fiecare sursă: tonuri ``a`` și ``e`` (60 ms) și un segment ``z`` de tăcere digitală."""
    rng = np.random.default_rng(5)
    (root / "wav").mkdir(parents=True)
    info = ["file|source|word|word_index|phone_index|xpf|prev|next|start_sec|end_sec|duration_ms|transcript"]
    text = ["file|speaker|phoneme|emotion|condition|split"]
    n = int(0.06 * RATE)
    freq = {"a": 500.0, "e": 900.0}
    for speaker in range(4):
        folder = root / "_work" / "corpus" / f"s{speaker}"
        folder.mkdir(parents=True)
        pieces, rows, position = [np.zeros(int(0.1 * RATE))], [], int(0.1 * RATE)
        for label in ("a", "e", "z", "a", "e", "z"):
            t = np.arange(n) / RATE
            piece = (np.zeros(n) if label == "z" else
                     (0.1 + 0.03 * speaker) * np.cos(2 * np.pi * freq[label] * t) + 0.002 * rng.standard_normal(n))
            pieces.append(piece)
            rows.append((label, position, position + n))
            position += n
        pieces.append(np.zeros(int(0.1 * RATE)))
        pcm = np.round(np.concatenate(pieces) * 32767).astype(np.int16)
        wavfile.write(folder / f"rec{speaker}.wav", RATE, pcm)
        for k, (label, start, stop) in enumerate(rows):
            name = f"s{speaker}_{k}.wav"
            wavfile.write(root / "wav" / name, RATE, pcm[start:stop].copy())
            info.append(f"{name}|rec{speaker}.wav|w|0|{k}|{label}|||{start / RATE:.6f}|{stop / RATE:.6f}|60.0|t")
            text.append(f"{name}|speaker{speaker}|{label}|||train")
    (root / "segments_info.csv").write_text("\n".join(info) + "\n", encoding="utf-8")
    (root / "transcript.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    return root


def test_ac05_state_reaches_the_event_set_relations_report_and_export(tmp_path):
    """Calea D completă: în ``EventSet`` rândurile de tăcere nu au ``energy_db`` (UNMEASURABLE), rândurile de ton îl au
    PRESENT; relațiile gramaticii cu ``energy_db`` (``res16~res32:energy_db``) sunt UNMEASURABLE pe rândurile de
    tăcere; motivul ajunge în ``stats``, în raport (numărători pe trăsătură și motiv) și în ``energy_unmeasurable.csv``."""
    from phonolab.grammar import generate, relation_states
    from phonolab.stage_d import analyze, collect_events, energy_unmeasurable_summary, write_report

    corpus = load_context(_silence_corpus(tmp_path / "date"), splits=("train",))
    eventset = collect_events(corpus, tmp_path / "events.sqlite", config=MeasureConfig(resolutions_s=(0.016, 0.032)),
                              modes=("isolated",))
    labels = np.array([item["label"] for item in eventset.meta])
    silent = labels == "z"
    assert silent.sum() == 8 and (~silent).sum() == 16
    for res in ("res16", "res32"):
        name = f"isolated:{res}:energy_db"
        values, states = eventset.column(name)
        assert np.all(states[silent] == UNMEASURABLE) and np.all(np.isnan(values[silent]))
        assert np.all(states[~silent] == PRESENT) and np.all(np.isfinite(values[~silent]))
    relation = next(r for r in generate(eventset.names) if r["name"] == "isolated:res16~res32:energy_db")
    columns = {}
    for name in relation["inputs"]:
        values, states = eventset.column(name)
        columns[name] = (values, states == PRESENT)
    present = np.all([columns[n][1] for n in relation["inputs"]], axis=0)
    rel_states = relation_states(relation, columns, present)
    assert np.all(rel_states[silent] == UNMEASURABLE) and np.all(rel_states[~silent] == PRESENT)
    summary = energy_unmeasurable_summary(eventset)
    assert summary["status"] == "RECORDED"
    assert summary["counts"] == {"isolated:res16:energy_db": {"DIGITAL_SILENCE": 8},
                                 "isolated:res32:energy_db": {"DIGITAL_SILENCE": 8}}
    report = analyze(eventset, bootstrap=4, test_bootstrap=4, min_units=2, synthetic_audits=False, cancel=False,
                     profiles=False)
    assert report["energy_unmeasurable"]["counts"] == summary["counts"]
    paths = write_report(report, tmp_path / "raport")
    with open(paths["energy_unmeasurable.csv"], encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 16 and {r["label"] for r in rows} == {"z"} and {r["reason"] for r in rows} == {"DIGITAL_SILENCE"}
    exported = json.loads(Path(tmp_path / "raport" / "summary.json").read_text(encoding="utf-8"))
    assert exported["energy_unmeasurable"]["counts"] == summary["counts"]


def test_ac05_events_cached_before_l20_are_not_reused(tmp_path, monkeypatch):
    """Un cache de evenimente scris înainte de L20 (revizia D9-L19, valoarea de rezervă −3000 dB PRESENT): sub codul
    curent cheia este alta, intrarea veche nu este găsită, evenimentele se recalculează și energia este UNMEASURABLE."""
    x = _ac05_record()
    a, b = int(0.31 * RATE), int(0.41 * RATE)
    config = MeasureConfig()
    identity = {"pcm_sha256": "1" * 64, "sample_rate": RATE, "length": len(x), "channels": 1, "channel_used": 0}
    current = events_module.events_key(config, identity, "internal", a, b)

    def fallback(energy, alive):
        energy, alive = np.asarray(energy, dtype=float), np.asarray(alive, dtype=bool)
        return 10 * math.log10(max(float(energy[alive].mean()) if alive.any() else 0.0, 1e-300)), ""

    with monkeypatch.context() as legacy:
        legacy.setattr(events_module, "interval_energy", fallback)
        legacy.setattr(events_module, "EVENTS_REVISION", "D9-L19")
        old_key = events_module.events_key(config, identity, "internal", a, b)
        old = measure_events(x, RATE, a, b, "internal", config)
        cache = events_module.EventCache(tmp_path / "events.sqlite")
        cache.put(old_key, old)
    assert old["resolutions"][0]["energy_db"] == -3000.0
    assert old_key != current
    assert cache.get(current) is None
    cache.verify_producer()
    renewed = measure_events(x, RATE, a, b, "internal", config)
    cache.put(current, renewed)
    assert math.isnan(cache.get(current)["resolutions"][0]["energy_db"])
    assert cache.get(old_key)["resolutions"][0]["energy_db"] == -3000.0
    cache.close()


# ============================================================================================ AC-13

LENGTH = 640                # 40 ms fragment
GAP = 700                   # the second copy, 700 samples after the declared one (inside the 50 ms search window)
DECLARED = int(0.1 * RATE)
LSB = {"pcm8": 2.0 ** -7, "pcm16": 2.0 ** -15, "pcm24": 2.0 ** -23}
LSB24 = 2.0 ** -23


def _on_grid(x, fmt):
    if fmt in LSB:
        return np.clip(np.round(x / LSB[fmt]), -1 / LSB[fmt], 1 / LSB[fmt] - 1) * LSB[fmt]
    return x.astype(np.float32).astype(np.float64)


def _write(path, x, fmt):
    if fmt == "pcm16":
        wavfile.write(path, RATE, np.round(x * 32768).astype(np.int16))
    elif fmt == "pcm8":
        wavfile.write(path, RATE, (np.round(x * 128) + 128).astype(np.uint8))
    elif fmt == "float32":
        wavfile.write(path, RATE, x.astype(np.float32))
    else:
        pcm = np.round(x * 2 ** 23).astype(np.int32)
        packed = np.zeros((len(pcm), 3), dtype=np.uint8)
        for k in range(3):
            packed[:, k] = (pcm >> (8 * k)) & 0xFF
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(3)
            handle.setframerate(RATE)
            handle.writeframes(packed.tobytes())


def _unit(fmt, x):
    if fmt in LSB:
        return np.full_like(x, LSB[fmt])
    return np.spacing(np.abs(x).astype(np.float32)).astype(np.float64)


def _locate_case(tmp_path, fmt, at_a, at_b, *, segment_fmt=None):
    """Sursa (format ``fmt``) conține fragmentul la poziția declarată (plus ``at_a(frag)``) și, opțional, a doua copie
    la ``DECLARED + GAP`` (plus ``at_b(frag)``); segmentul este fragmentul (format ``segment_fmt``)."""
    rng = np.random.default_rng(1)
    root = tmp_path / f"c_{fmt}"
    (root / "wav").mkdir(parents=True)
    folder = root / "_work" / "corpus" / "s0"
    folder.mkdir(parents=True)
    source = _on_grid(0.05 * rng.standard_normal(int(0.4 * RATE)), fmt)
    frag = _on_grid(0.2 * rng.standard_normal(LENGTH), fmt)
    segment = frag if segment_fmt is None else _on_grid(frag, segment_fmt)
    source[DECLARED:DECLARED + LENGTH] = frag + (0 if at_a is None else at_a(frag))
    if at_b is not None:
        source[DECLARED + GAP:DECLARED + GAP + LENGTH] = frag + at_b(frag)
    _write(folder / "rec0.wav", source, fmt)
    _write(root / "wav" / "0.wav", segment, segment_fmt or fmt)
    (root / "segments_info.csv").write_text(
        "file|source|word|word_index|phone_index|xpf|prev|next|start_sec|end_sec|duration_ms|transcript\n"
        f"0.wav|rec0.wav|w|0|0|a|||{DECLARED / RATE:.6f}|{(DECLARED + LENGTH) / RATE:.6f}|40.0|t\n", encoding="utf-8")
    (root / "transcript.txt").write_text("file|speaker|phoneme|emotion|condition|split\n0.wav|speaker0|a|||\n",
                                         encoding="utf-8")
    corpus = load_context(root)
    if corpus.segments:
        segment_row = corpus.segments[0]
        return segment_row.start, segment_row.verification, json.loads(segment_row.provenance)
    return None, corpus.excluded[0]["reason"], corpus.excluded[0]


def _near(fmt):
    """The difference at the declared copy: 1 LSB for PCM16 / PCM8, 100 LSB24 (0.39 LSB16) otherwise."""
    value = {"pcm16": LSB["pcm16"], "pcm8": LSB["pcm8"]}.get(fmt, 100 * LSB24)
    return lambda x: np.full_like(x, value)


def test_ac13_format_unit_follows_the_container():
    """Unitatea este cea a containerului decodat: LSB-ul ``2^-(b-1)`` (PCM8/16/24) și distanța float32 la fiecare
    eșantion. Control PCM16: 2 unități = 2/32768, aceeași toleranță absolută ca înainte."""
    from phonolab.context import format_unit
    from phonolab.dataset import Audio

    x = np.array([0.0, 0.25, -0.5, 0.75])
    for bits, lsb in ((8, 2.0 ** -7), (16, 2.0 ** -15), (24, 2.0 ** -23)):
        unit, info = format_unit(Audio(x[:, None], RATE, "pcm", bits))
        assert np.all(unit == lsb) and info["bits"] == bits and info["unit"] == "lsb"
    unit, info = format_unit(Audio(x[:, None], RATE, "float", 32))
    assert np.array_equal(unit, np.spacing(np.abs(x).astype(np.float32)).astype(float))
    assert info["unit"] == "float32_spacing"
    assert 2 * format_unit(Audio(x[:, None], RATE, "pcm", 16))[0][0] == 2 / 32768


@pytest.mark.parametrize("fmt", ["pcm16", "pcm24", "float32"])
def test_ac13_identical_copy_is_chosen_over_a_near_copy_at_the_declared_position(tmp_path, fmt):
    """Copia declarată diferă cu ``_near(fmt)`` (acceptată de toleranța fixă PCM16), a doua copie este identică: se
    alege copia identică (``searched``, potrivire ``identical``), nu copia declarată ca ``exact``."""
    start, state, provenance = _locate_case(tmp_path, fmt, _near(fmt), lambda x: 0 * x)
    assert (start, state) == (DECLARED + GAP, "searched")
    assert provenance["match"] == "identical"


@pytest.mark.parametrize("fmt", ["pcm16", "pcm24", "float32"])
def test_ac13_two_plausible_positions_are_ambiguous(tmp_path, fmt):
    """Copia declarată +1 unitate, a doua copie −1 unitate (ambele în toleranța de 2 unități, niciuna identică): sunetul
    nu decide, segmentul este exclus (``location_ambiguous``) cu cele două poziții candidate."""
    if fmt == "float32":
        up = lambda x: np.nextafter(x.astype(np.float32), np.float32(np.inf)).astype(float) - x          # noqa: E731
        down = lambda x: np.nextafter(x.astype(np.float32), np.float32(-np.inf)).astype(float) - x       # noqa: E731
    else:
        up, down = (lambda x: _unit(fmt, x)), (lambda x: -_unit(fmt, x))
    start, reason, excluded = _locate_case(tmp_path, fmt, up, down)
    assert start is None and reason == "location_ambiguous"
    assert excluded["location"]["candidates"] == [DECLARED, DECLARED + GAP]


@pytest.mark.parametrize("fmt", ["pcm8", "pcm16", "pcm24", "float32"])
def test_ac13_exact_match_control(tmp_path, fmt):
    """Control: segmentul este identic cu sursa la poziția declarată -> ``exact`` la aceeași poziție (și pe vechiul
    cod)."""
    start, state, _ = _locate_case(tmp_path, fmt, None, None)
    assert (start, state) == (DECLARED, "exact")


@pytest.mark.parametrize("fmt", ["pcm24", "float32"])
def test_ac13_a_difference_of_100_lsb24_is_not_exact(tmp_path, fmt):
    """O singură copie, cu 100 LSB24 diferență în fiecare punct (0,39 LSB16, în toleranța fixă PCM16): nu este
    ``exact``; în unitatea formatului (2 LSB24, 2 unități float32) nu este în toleranță -> negăsit."""
    start, reason, _ = _locate_case(tmp_path, fmt, _near(fmt), None)
    assert start is None and reason == "not_found_in_source"


def test_ac13_pcm8_one_lsb_is_approximate(tmp_path):
    """PCM8: o diferență de 1 LSB8 este în toleranța de 2 LSB8 -> ``approximate`` la poziția declarată (toleranța fixă
    2/32768 era 1/64 dintr-un LSB8 și respingea segmentul)."""
    start, state, provenance = _locate_case(tmp_path, "pcm8", _near("pcm8"), None)
    assert (start, state) == (DECLARED, "approximate")
    assert provenance["match"] == "within_tolerance" and provenance["tolerance"]["largest_difference_units"] == 1.0


def test_ac13_mixed_formats_use_the_coarser_unit(tmp_path):
    """Sursa PCM24, segmentul recodat PCM16 (diferență ≤ 0,5 LSB16 = 128 LSB24): unitatea este cea mai grosieră a celor
    două (LSB16), potrivirea este ``approximate``, nu ``exact``."""
    start, state, provenance = _locate_case(tmp_path, "pcm24", None, None, segment_fmt="pcm16")
    assert (start, state) == (DECLARED, "approximate")
    assert provenance["tolerance"]["segment_format"]["bits"] == 16
    assert provenance["tolerance"]["largest_difference_units"] <= 0.5


def test_ac13_location_state_is_part_of_the_table_provenance(tmp_path):
    """Un rând al tabelului C cu altă stare de localizare decât rândul setului de evenimente (de exemplu ``exact``
    sub vechea toleranță, ``approximate`` acum) nu este VERIFIED: ``verification`` este comparat."""
    from phonolab.context import measure_context, verify_provenance

    corpus = load_context(_silence_corpus(tmp_path / "date"), splits=("train",))
    table = measure_context(corpus, tmp_path / "c_cache", config=MeasureConfig(resolutions_s=(0.016,)),
                            splits=("train",), modes=("isolated",))
    rows = {str(item["segment_id"]): dict(item) for item in table.meta}
    assert verify_provenance(table, rows)["status"] == "VERIFIED"
    changed = {k: dict(v) for k, v in rows.items()}
    first = sorted(changed)[0]
    changed[first]["verification"] = "approximate"
    result = verify_provenance(table, changed)
    assert result["status"] != "VERIFIED" and result["segment_mismatch"] == 1


# ============================================================================================ AC-15

N = 1024                    # A window: 64 ms
F = 1000.0
T_A = 0.5
A0 = 0.2
FLAT = np.asarray(window_values(WindowSpec(N, N // 4, "flat-top")), dtype=float)
NEGATIVE = FLAT < 0         # positions of the flat-top negative lobes (used for every window: Hann is a control)


def _lobes(t):
    k = np.round((t - T_A) * RATE + N // 2).astype(int)
    return NEGATIVE[np.clip(k, 0, N - 1)] & (k > 0) & (k < N)


SIGNALS = {
    "amplitude": (lambda t: A0 * (1 + 0.8 * _lobes(t)), lambda t: 2 * np.pi * F * t + 0.3),
    "phase": (lambda t: A0 + 0 * t, lambda t: 2 * np.pi * F * t + 0.3 + 0.5 * _lobes(t)),
    "both": (lambda t: A0 * (1 + 0.8 * _lobes(t)), lambda t: 2 * np.pi * F * t + 0.3 + 0.5 * _lobes(t)),
}


def _direct(window, amp, phase):
    """Suma complexă directă pe cele N eșantioane ale ferestrei reale (periodică, ca în STFT), normată ca estimarea
    amplitudinii: ``sum w a exp(i (phi - 2 pi F (t - t_A))) / sum w``; și ``sum w a / sum w``."""
    w = np.asarray(window_values(WindowSpec(N, N // 4, window)), dtype=float)
    t = T_A + (np.arange(N) - N // 2) / RATE
    coefficient = complex(np.sum(w * amp(t) * np.exp(1j * (phase(t) - 2 * np.pi * F * (t - T_A)))) / w.sum())
    return coefficient, float(np.sum(w * amp(t)) / w.sum()), w


def _points(amp, phase, snr_db):
    """Traiectoria B ideală la fiecare eșantion (amplitudinea și faza exacte) și punctul A din centrul ferestrei."""
    m = 4000
    times = T_A + (np.arange(m) - m // 2) / RATE
    pb = np.zeros((m, 8))
    pb[:, 1], pb[:, 2], pb[:, 3] = np.arange(m), times, F
    pb[:, 4], pb[:, 5], pb[:, 6] = 20 * np.log10(amp(times)), phase(times), snr_db
    pa = np.array([[0, 0, T_A, F, 20 * np.log10(A0), phase(np.array([T_A]))[0], snr_db, 0.0]])
    return pa, pb


def _predict(window, amp, phase, snr_db=30.0):
    pa, pb = _points(amp, phase, snr_db)
    out = _long_window_prediction(pa, pb, window_a_s=N / RATE, hop_b=1 / RATE, window_a=window,
                                  lobe_a=5 * RATE / N, lobe_b=5 * RATE / 256)
    return out[0]


@pytest.mark.parametrize("signal", sorted(SIGNALS))
def test_ac15_flat_top_prediction_equals_the_direct_sum(signal):
    """Componenta modulată numai sub lobii negativi ai flat-top: amplitudinea prezisă este ``sum w a / sum w`` și
    coeficientul complex prezis este suma directă (pe eșantioanele ferestrei reale), până la rotunjire; faza, când
    este prezisă, este argumentul sumei directe. Înainte: amplitudinea +7,13 %, faza +0,0395 rad (modulare de fază)."""
    amp, phase = SIGNALS[signal]
    coefficient, linear, _ = _direct("flat-top", amp, phase)
    item = _predict("flat-top", amp, phase)
    assert 10 ** (item["L"] / 20) == pytest.approx(linear, rel=RELATIVE)
    assert item.get("coefficient") is not None
    assert abs(item["coefficient"] - coefficient) <= RELATIVE * abs(coefficient)
    if "phase" in item:
        assert abs(item["phase"] - np.angle(coefficient)) <= RELATIVE


def test_ac15_hann_control_is_unchanged_and_equals_the_direct_sum():
    """Martor Hann (ponderi nenegative), aceleași poziții modulate: amplitudinea și faza prezise sunt cele ale sumei
    directe (pe vechiul cod la fel)."""
    for amp, phase in SIGNALS.values():
        coefficient, linear, _ = _direct("hann", amp, phase)
        item = _predict("hann", amp, phase)
        assert 10 ** (item["L"] / 20) == pytest.approx(linear, rel=RELATIVE)
        if "phase" in item:
            assert abs(item["phase"] - np.angle(coefficient)) <= RELATIVE


def test_ac15_stimulus_is_sensitive_to_the_negative_weights(monkeypatch):
    """Sensibilitatea stimulului: cu ponderile negative puse la zero (vechiul ``np.maximum(w, 0)``) predicția flat-top
    diferă de suma directă cu 7,13 % în amplitudine (modulare de amplitudine) și 0,0395 rad în fază (modulare de fază)."""
    original = events_module._window_shape
    monkeypatch.setattr(events_module, "_window_shape", lambda window, u: np.maximum(original(window, u), 0.0))
    amp, phase = SIGNALS["amplitude"]
    _, linear, _ = _direct("flat-top", amp, phase)
    assert 10 ** (_predict("flat-top", amp, phase)["L"] / 20) / linear - 1 == pytest.approx(0.0713, abs=5e-4)
    amp, phase = SIGNALS["phase"]
    coefficient, _, _ = _direct("flat-top", amp, phase)
    item = _predict("flat-top", amp, phase)
    assert item["phase"] - np.angle(coefficient) == pytest.approx(0.0395, abs=5e-4)


def test_ac15_prediction_bounds_take_the_modulus_of_the_weights():
    """SD-ul nivelului prezis este o bornă: ``sum |w| sd_a / sum w`` (corelație completă). Pentru un semnal staționar
    raportul față de SD-ul unui punct B este ``sum |w| / sum w`` = 1,16634 pentru flat-top și 1 pentru Hann."""
    for window, ratio in (("flat-top", None), ("hann", 1.0)):
        w = np.asarray(window_values(WindowSpec(N, N // 4, window)), dtype=float)
        expected = np.abs(w).sum() / w.sum() if ratio is None else ratio
        amp, phase = (lambda t: A0 + 0 * t), (lambda t: 2 * np.pi * F * t + 0.3)
        item = _predict(window, amp, phase)
        _, slb = events_module._sd_points(np.array([30.0]), 5 * RATE / 256)
        assert item["sd_L"] / float(slb[0]) == pytest.approx(expected, rel=1e-9)
    assert np.abs(FLAT).sum() / FLAT.sum() == pytest.approx(1.16634, abs=1e-5)


def test_ac15_reaches_the_trajectory_correspondence_test():
    """Corespondența multirezoluție (``_trajectory_test``): A măsoară exact suma directă (amplitudine și fază), B are
    traiectoria ideală, SNR 60 dB. Cu ponderile cu semn chi-pătratul este ~0 (consecvent); cu ponderile pozitive ar fi
    respins (eroarea de 0,60 dB este de ordinul a 50 de SD)."""
    amp, phase = SIGNALS["amplitude"]
    coefficient, _, _ = _direct("flat-top", amp, phase)
    pa, pb = _points(amp, phase, 60.0)
    pa[0, 4], pa[0, 5] = 20 * np.log10(abs(coefficient)), np.angle(coefficient)
    chi, df = _trajectory_test(pa, pb, window_a_s=N / RATE, hop_a=N / 4 / RATE, hop_b=1 / RATE, window_a="flat-top",
                               lobe_a=5 * RATE / N, lobe_b=5 * RATE / 256)
    assert df >= 2
    assert chi / df < 1e-6
