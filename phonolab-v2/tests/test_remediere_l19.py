"""L19 — AC-01, AC-03, INT-06 (numai stimuli sintetici).

* **AC-01:** borna erorii de format a unui coeficient folosește norma L1 a ferestrei efective, ``(Delta/2) sum |w|``.
  Pentru flat-top (ponderi negative), eroarea admisă ``e[n] = (Delta/2) sign(w[n])`` (DC) și
  ``(Delta/2) sign(w[n] (-1)^n)`` (Nyquist) dă exact ``(Delta/2) sum |w|``, cu 16,6 % peste vechea bornă
  ``(Delta/2) sum w`` în amplitudine (36,0 % în putere). Martor: Hann, unde cele două sunt egale.
* **AC-03:** grila observată în eșantioanele decodate justifică pragul prudent (marcajul ``BELOW_FLOOR``), dar
  cauza fizică ``format`` cere un certificat al cuantizării originale, legat de eșantioane prin SHA-256; fără el
  cauza este ``format_grid`` (limită de interpretare). Aceleași valori decodate din containere diferite.
* **INT-06:** o bandă este PRESENT numai peste cea mai mare energie pe care erorile admise o pot pune în ea
  (Parseval: ``b^2``; pe bin: ``(b sum |w|)^2 C_B / (N sum w^2)``), nu peste cota uniformă ``F m / K``. Două
  perturbații admise (``|p| <= b``) cu aceeași energie totală, concentrată în bandă sau dispersată, un ton în altă
  bandă care ține cadrele eligibile și un control pozitiv clar măsurabil.

Numele noi (``QuantizationCertificate``, ``band_floor_energy``...) se importă în interiorul testelor: pe codul
vechi fiecare test eșuează la propria aserțiune. Toleranțele sunt fixate înainte de rulare.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
import pytest

from phonolab import events as events_module
from phonolab import measurement as M
from phonolab.measurement import MeasureConfig, analyze
from phonolab.surfaces import energy_spectrum, floor_energy, select_frames
from phonolab.tracking import describe

RATE = 16000
DELTA = 2.0 ** -15
RELATIVE = 1e-12            # bounds: exact up to the float64 rounding of the sums
TOLERANCE_DB = 0.01
FLAT_TOP = (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368)
HANN = (0.5, 0.5)


def _window(coefficients, size):
    n = np.arange(size)
    return sum((-1) ** j * c * np.cos(2 * np.pi * j * n / size) for j, c in enumerate(coefficients))


def _grid_record(window: str):
    """A record on the 2^-15 grid (fixed point, Delta = 2^-15 in every frame)."""
    t = np.arange(4000) / RATE
    x = DELTA * np.round(300 * np.sin(2 * np.pi * 450 * t + 0.3))
    return analyze(x, RATE, MeasureConfig(resolutions_s=(0.032,), window=window)).resolutions[0]


# --------------------------------------------------------------------------------------------- AC-01

@pytest.mark.parametrize("where", ["DC", "Nyquist"])
def test_ac01_flat_top_worst_case_coefficient_is_covered(where):
    """Eroarea admisă de semn ales după ponderi (DC: ``sign(w)``; Nyquist: ``sign(w (-1)^n)``), coeficientul DFT
    calculat independent și borna publicată de cod pentru un cadru cu Delta = 2^-15: borna îl acoperă, separat în
    amplitudine și în putere, și este atinsă (nu umflată). Raportul față de vechea bornă: 1,16634 în amplitudine
    (+16,6 %; deficitul vechii borne 14,3 %) și 1,36034 în putere (+36,0 %; deficit 26,5 %)."""
    res = _grid_record("flat-top")
    size = res.spec.size
    w = _window(FLAT_TOP, size)
    assert np.max(np.abs(w - res.window)) < 1e-14 and w.min() < 0
    frame = len(res.starts) // 2
    assert res.sample_format["step"][frame] == DELTA
    b = DELTA / 2
    sign = np.sign(w) if where == "DC" else np.sign(w * (-1.0) ** np.arange(size))
    e = b * sign
    assert np.max(np.abs(e)) <= b                                         # admissible
    k = 0 if where == "DC" else size // 2
    amplitude = float(abs(np.fft.rfft(w * e)[k]))
    assert amplitude == pytest.approx(b * float(np.abs(w).sum()), rel=RELATIVE)
    published_power = float(res.format_floor[frame])
    published_amplitude = math.sqrt(published_power)
    assert amplitude <= published_amplitude * (1 + RELATIVE)              # amplitude covered
    assert amplitude ** 2 <= published_power * (1 + RELATIVE)             # power covered
    assert amplitude >= published_amplitude * (1 - RELATIVE)              # attained: the bound is not inflated
    old_amplitude = b * float(w.sum())
    ratio = published_amplitude / old_amplitude
    assert ratio == pytest.approx(1.166335205868369, rel=1e-9)
    assert 100 * (ratio - 1) == pytest.approx(16.6335, abs=1e-3)
    assert 100 * (1 - 1 / ratio) == pytest.approx(14.2614, abs=1e-3)
    assert ratio ** 2 == pytest.approx(1.3603378124480103, rel=1e-9)
    assert 100 * (ratio ** 2 - 1) == pytest.approx(36.0338, abs=1e-3)
    assert 100 * (1 - 1 / ratio ** 2) == pytest.approx(26.4888, abs=1e-3)


@pytest.mark.parametrize("where", ["DC", "Nyquist"])
def test_ac01_hann_control_bound_is_unchanged_and_attained(where):
    """Martor: Hann are ponderi nenegative, deci ``sum |w| = sum w``; borna este ``(Delta/2) sum w`` și eroarea de
    semn ales o atinge exact."""
    res = _grid_record("hann")
    size = res.spec.size
    w = _window(HANN, size)
    assert w.min() >= 0
    frame = len(res.starts) // 2
    b = DELTA / 2
    sign = np.sign(w) if where == "DC" else np.sign(w * (-1.0) ** np.arange(size))
    amplitude = float(abs(np.fft.rfft(w * b * sign)[0 if where == "DC" else size // 2]))
    published = math.sqrt(float(res.format_floor[frame]))
    assert published == pytest.approx(b * float(w.sum()), rel=RELATIVE)
    assert amplitude == pytest.approx(published, rel=RELATIVE)


@pytest.mark.parametrize("window", ["flat-top", "hann"])
def test_ac01_coefficient_between_the_two_bounds(window):
    """Capăt la capăt: un cadru al cărui coeficient DC (calculat independent: ``Delta sum_S w``) este 1,08 x vechea
    bornă de amplitudine. La flat-top el este sub borna corectată, deci explicabil prin eroarea admisă: marcajul
    ``BELOW_FLOOR`` și cauza de format (grila decodată, fără certificat). La Hann (borna neschimbată) același raport
    este peste bornă: nemarcat de format."""
    coefficients = FLAT_TOP if window == "flat-top" else HANN
    config = MeasureConfig(resolutions_s=(0.032,), window=window)
    probe = analyze(np.zeros(4000) + DELTA, RATE, config).resolutions[0]
    size, frame = probe.spec.size, len(probe.starts) // 2
    w = _window(coefficients, size)
    chosen, total = [], 0.0
    for j in sorted(range(size), key=lambda j: abs(j - size // 2)):
        if total + w[j] > 0.54 * w.sum() and total > 0:
            break
        chosen.append(j)
        total += w[j]
    x = np.zeros(4000)
    x[int(probe.starts[frame]) + np.array(chosen)] = DELTA
    res = analyze(x, RATE, config).resolutions[0]
    dc = DELTA * float(w[chosen].sum())
    assert float(abs(res.X[frame, 0])) == pytest.approx(dc, rel=1e-12)
    old_bound, new_bound = DELTA / 2 * float(w.sum()), DELTA / 2 * float(np.abs(w).sum())
    assert dc / old_bound == pytest.approx(1.08, abs=0.01)
    flagged = bool(res.flags[frame, 0] & M.BELOW_FLOOR)
    format_bits = int(res.causes[frame, 0]) & ~(M.CAUSE_IMAGE | M.CAUSE_NOISE | M.CAUSE_PRECISION)
    if window == "flat-top":
        assert old_bound < dc <= new_bound
        assert flagged
        assert format_bits != 0
        assert "format_grid" in M.cause_names(int(res.causes[frame, 0]))
    else:
        assert dc > new_bound == pytest.approx(old_bound, rel=RELATIVE)
        assert not flagged and format_bits == 0


# --------------------------------------------------------------------------------------------- AC-03

@lru_cache(maxsize=1)
def _decoded():
    """The same decoded values from a PCM 16-bit container (int16 / 32768) and from a float32 container."""
    t = np.arange(8000) / RATE
    pcm16 = np.round(300 * np.sin(2 * np.pi * 450 * t + 0.3) + 2 * np.sin(2 * np.pi * 3000 * t)).astype(np.int16)
    from_pcm16 = pcm16.astype(np.float64) / 32768.0
    from_float32 = (pcm16.astype(np.float32) / np.float32(32768)).astype(np.float64)
    return from_pcm16, from_float32


CONFIG_AC03 = MeasureConfig(resolutions_s=(0.032,))


def test_ac03_decoded_grid_alone_is_not_a_physical_cause():
    """Fără certificat: aceleași valori decodate din două containere dau aceleași marcaje și aceleași cauze; sub
    borna grilei, coeficienții sunt marcați ``BELOW_FLOOR`` (pragul prudent), dar nu primesc cauza fizică
    ``format`` și nu sunt numărați ca limită fizică; interpretarea spune formatul original neconfirmat."""
    from_pcm16, from_float32 = _decoded()
    assert np.array_equal(from_pcm16, from_float32)
    results = [analyze(x, RATE, CONFIG_AC03).resolutions[0] for x in (from_pcm16, from_float32)]
    assert np.array_equal(results[0].flags, results[1].flags)
    assert np.array_equal(results[0].causes, results[1].causes)
    res = results[0]
    under_grid = ~(res.power > res.format_floor[:, None])
    assert under_grid.sum() > 1000
    assert np.all(res.flags[under_grid] & M.BELOW_FLOOR)                       # the prudent threshold is kept
    assert not np.any(res.causes & M.CAUSE_FORMAT)                             # no physical format cause
    only_grid = res.causes == getattr(M, "CAUSE_GRID", -1)
    assert only_grid.sum() > 0
    assert not np.any(res.causes[only_grid] & M.PHYSICAL_CAUSES)
    interpretation = res.format_interpretation
    assert interpretation["original_format"] == "NOT_CONFIRMED"
    assert interpretation["original_quantization"]["state"] == "NOT_PROVIDED"


def test_ac03_certified_quantization_makes_the_same_coefficients_physical():
    """Cu certificat (pas 2^-15, legat de valorile decodate prin SHA-256, fără prelucrare după cuantizor): aceleași
    marcaje ``BELOW_FLOOR``; aceiași coeficienți primesc cauza fizică ``format`` și nu ``format_grid``. Certificatul
    privește valorile, nu containerul: aceleași valori din containerul float32 sunt certificate la fel. Raportul
    precizează ce atestă metadatele."""
    from phonolab.measurement import QUANTIZATION_ATTESTATION, QuantizationCertificate, samples_digest

    from_pcm16, from_float32 = _decoded()
    certificate = QuantizationCertificate(step=DELTA, samples_sha256=samples_digest(from_pcm16),
                                          issuer="înregistrator sintetic (test)")
    plain = analyze(from_pcm16, RATE, CONFIG_AC03).resolutions[0]
    certified = analyze(from_pcm16, RATE, CONFIG_AC03, quantization=certificate).resolutions[0]
    again = analyze(from_float32, RATE, CONFIG_AC03, quantization=certificate).resolutions[0]
    assert np.array_equal(certified.causes, again.causes)
    assert np.array_equal(plain.flags, certified.flags)                         # the mark is the same
    grid = (plain.causes & M.CAUSE_GRID) != 0
    assert grid.sum() > 1000
    assert np.array_equal(grid, (certified.causes & M.CAUSE_FORMAT) != 0)      # the same coefficients, physical
    assert not np.any(certified.causes & M.CAUSE_GRID)
    assert np.array_equal(plain.causes & ~M.CAUSE_GRID, certified.causes & ~M.CAUSE_FORMAT)
    report = certified.format_interpretation
    assert report["original_format"] == "CERTIFIED"
    quantization = report["original_quantization"]
    assert quantization["state"] == "CERTIFIED" and quantization["step"] == DELTA
    assert quantization["attests"] == QUANTIZATION_ATTESTATION
    assert "direct output of a uniform quantizer" in quantization["attests"]
    assert "no operation" in quantization["attests"]
    assert quantization["samples_sha256"] == samples_digest(from_pcm16)
    # a finer certified step: only the coefficients under its own bound are physical, the rest of the grid's
    finer = QuantizationCertificate(step=DELTA / 2, samples_sha256=samples_digest(from_pcm16), issuer="test")
    mixed = analyze(from_pcm16, RATE, CONFIG_AC03, quantization=finer).resolutions[0]
    physical = (mixed.causes & M.CAUSE_FORMAT) != 0
    interpretation = (mixed.causes & M.CAUSE_GRID) != 0
    assert physical.sum() > 0 and interpretation.sum() > 0
    assert not np.any(physical & interpretation)
    assert np.array_equal(physical | interpretation, grid)
    assert np.all((mixed.power <= mixed.certified_format_floor[:, None])[physical])
    assert np.all((mixed.power > mixed.certified_format_floor[:, None])[interpretation])


@pytest.mark.parametrize("defect", ["digest", "step_not_power_of_two", "coarser_step", "processing", "statement"])
def test_ac03_rejected_certificate_counts_as_absent(defect):
    """Un certificat legat de alte eșantioane, cu pas invalid, cu un pas pe care eșantioanele nu îl respectă, cu o
    prelucrare declarată după cuantizor sau cu altă declarație este respins, cu motivul exportat; cauzele sunt cele
    fără certificat."""
    from phonolab.measurement import QuantizationCertificate, samples_digest

    x, _ = _decoded()
    fields = {"step": DELTA, "samples_sha256": samples_digest(x), "issuer": "test"}
    if defect == "digest":
        fields["samples_sha256"] = samples_digest(x[::-1])
    elif defect == "step_not_power_of_two":
        fields["step"] = 3 * DELTA
    elif defect == "coarser_step":
        fields["step"] = 2 * DELTA
    elif defect == "processing":
        fields["processing_after_quantization"] = ("gain 0.5",)
    else:
        fields["attests"] = "the file is a 16-bit WAV"
    expected = {"digest": "DIGEST_MISMATCH", "step_not_power_of_two": "STEP_INVALID", "coarser_step": "OFF_GRID",
                "processing": "PROCESSING_AFTER_QUANTIZATION", "statement": "STATEMENT_DIFFERS"}[defect]
    res = analyze(x, RATE, CONFIG_AC03, quantization=QuantizationCertificate(**fields)).resolutions[0]
    state = res.format_interpretation["original_quantization"]
    assert state["state"] == "REJECTED" and state["reason"].startswith(expected)
    assert res.format_interpretation["original_format"] == "NOT_CONFIRMED"
    plain = analyze(x, RATE, CONFIG_AC03).resolutions[0]
    assert np.array_equal(res.causes, plain.causes) and np.array_equal(res.flags, plain.flags)


def test_ac03_exported_classification():
    """Exportul: ``format_grid`` este o cauză de interpretare, nu fizică și nu de estimator; rezumatul vârfurilor
    respinse are contorul propriu."""
    assert M.cause_names(M.CAUSE_GRID) == ["format_grid"]
    assert M.INTERPRETATION_CAUSES == M.CAUSE_GRID
    assert not (M.PHYSICAL_CAUSES & M.CAUSE_GRID) and not (M.ESTIMATOR_CAUSES & M.CAUSE_GRID)
    assert M.PHYSICAL_CAUSES & M.CAUSE_FORMAT
    x, _ = _decoded()
    summary = describe(analyze(x, RATE, CONFIG_AC03))["resolutions"][0]["rejected_peaks"]
    assert {"physical", "estimator_only", "interpretation_only"} <= set(summary)
    assert "format_grid" in summary["by_cause"]


# --------------------------------------------------------------------------------------------- INT-06

BAND = 12                                      # [1000, 1259.9) Hz, m / K = 9 / 257 at 32 ms
DURATION = 1.0
CONFIG_INT06 = MeasureConfig(resolutions_s=(0.032,), window="hann")


@lru_cache(maxsize=1)
def _signals():
    n = np.arange(int(RATE * DURATION))
    g = DELTA * np.resize(np.array([66.0, 33.0, -33.0, -66.0, -33.0, 33.0]), len(n))  # 2666.7 Hz, exact on the grid
    c = np.cos(2 * np.pi * n / 14 + 0.1)                                                 # 1142.9 Hz, in band 12
    p = DELTA / 2 * np.where(c > 0.5, 1.0, np.where(c < -0.5, -1.0, 0.0))
    dispersed = np.random.default_rng(19).permutation(p)
    control = DELTA * np.round(8 * np.cos(2 * np.pi * n / 14 + 0.4))
    return g, p, dispersed, control


def _stereo(extra, common=0.0):
    """Two channels on the 2^-15 grid: the analysed mean is ``g + common + extra``; the code's per-sample bound
    for the mean is ``sum Delta_c / 2 / C = Delta / 2``, so ``|extra| <= Delta / 2`` is an admissible error."""
    g = _signals()[0]
    return np.stack([g + common, g + common + 2 * extra], axis=1)


@lru_cache(maxsize=None)
def _case(name):
    g, p, dispersed, control = _signals()
    x = {"none": _stereo(0.0), "concentrated": _stereo(p), "dispersed": _stereo(dispersed),
         "control": _stereo(0.0, control)}[name]
    piece = analyze(x, RATE, CONFIG_INT06)
    res = piece.resolutions[0]
    frames = select_frames(res, 0.0, DURATION, "isolated")
    alive = energy_spectrum(res, frames).sum(axis=1) > floor_energy(res, frames)
    events = events_module.segment_events(piece, describe(piece), 0.0, DURATION, "isolated")
    return {"x": x, "piece": piece, "res": res, "frames": frames, "alive": alive, "events": events,
            "features": events_module.segment_features(events)}


def _own_band_energy(case):
    """Independent: own Hann, own rfft, own one-sided weights, the same (alive) frames, mean over frames."""
    res, x = case["res"], case["x"]
    size = res.spec.size
    w = _window(HANN, size)
    weights = np.full(size // 2 + 1, 2.0)
    weights[0] = weights[-1] = 1.0
    freqs = np.arange(size // 2 + 1) * RATE / size
    mask = (freqs >= events_module.BAND_EDGES[BAND]) & (freqs < events_module.BAND_EDGES[BAND + 1])
    mono = x.mean(axis=1)
    values = []
    for f in case["frames"][case["alive"]]:
        start = int(res.starts[f])
        segment = np.zeros(size)
        lo, hi = max(0, start), min(len(mono), start + size)
        segment[lo - start:hi - start] = mono[lo:hi]
        spectrum = np.fft.rfft(w * segment)
        values.append(float(np.sum((weights * np.abs(spectrum) ** 2)[mask]) / (size * np.sum(w ** 2))))
    return float(np.mean(values)), int(mask.sum()), size // 2 + 1


@pytest.mark.parametrize("name", ["concentrated", "dispersed"])
def test_int06_admissible_error_energy_in_the_band_is_not_present(name):
    """Două perturbații admise (``|p| <= Delta/2``) cu exact aceeași energie totală, una concentrată în banda 12,
    una dispersată (aceleași valori, permutate). Energia benzii (calculată independent) nu depășește borna
    Parseval ``b^2``: este explicabilă integral prin eroarea admisă, deci banda nu este PRESENT (nici trăsătura D).
    Perturbația concentrată depășește cota uniformă ``F m / K`` a regulii vechi."""
    g, p, dispersed, _ = _signals()
    assert np.max(np.abs(p)) <= DELTA / 2 and np.mean(p ** 2) == np.mean(dispersed ** 2)
    case = _case(name)
    assert case["alive"].all()
    energy, m, k = _own_band_energy(case)
    b2 = (DELTA / 2) ** 2
    assert energy <= b2                                                       # within the admissible error
    uniform_share = 2 * b2 * m / k                                            # F m / K, F = 2 b^2 (Hann)
    if name == "concentrated":
        assert energy > 5 * uniform_share
    entry = case["events"]["resolutions"][0]
    assert entry["band_states"][BAND] != events_module.PRESENT
    assert case["features"][f"isolated:res32:band{BAND}_db"][0] != events_module.PRESENT


def test_int06_positive_control_band_is_present_and_l18_results_kept(monkeypatch):
    """Control pozitiv: un ton real în banda 12, cu energia de peste 100 de ori borna: banda este PRESENT, nivelul
    relativ egal cu cel independent, iar ``Lb`` al componentei este cel calculat cu pragul vechi (L18 păstrat)."""
    case = _case("control")
    energy, m, k = _own_band_energy(case)
    b2 = (DELTA / 2) ** 2
    assert energy > 100 * b2
    entry = case["events"]["resolutions"][0]
    assert entry["band_states"][BAND] == events_module.PRESENT
    res, frames, alive = case["res"], case["frames"], case["alive"]
    total = float(energy_spectrum(res, frames[alive]).sum(axis=1).mean())
    assert entry["bands"][BAND] == pytest.approx(10 * math.log10(energy / total), abs=TOLERANCE_DB)
    table = entry["components"]
    row = int(np.argmin(np.abs(table[:, events_module.CF["frequency_hz"]] - 1142.857)))
    lb = float(table[row, events_module.CF["band_dominance_db"]])
    assert abs(lb) < TOLERANCE_DB

    def uniform_share(resolution, frames_, band):
        return floor_energy(resolution, frames_) / len(resolution.frequencies) * float(np.sum(band))

    monkeypatch.setattr(events_module, "band_floor_energy", uniform_share, raising=False)
    legacy = events_module.segment_events(case["piece"], describe(case["piece"]), 0.0, DURATION, "isolated")
    legacy_table = legacy["resolutions"][0]["components"]
    assert legacy["resolutions"][0]["band_states"][BAND] == events_module.PRESENT
    assert float(legacy_table[row, events_module.CF["band_dominance_db"]]) == lb


def test_int06_band_floor_matches_the_derived_bound():
    """Borna pe energia benzii, recalculată independent din unitățile, fereastra și normalizarea efective: Parseval
    ``b^2`` pentru banda 12 (unde este cea mai mică) și ``(b sum |w|)^2 c_0 / (N sum w^2) = (2/3) b^2`` pentru binul DC
    singur (pondere 1, singurul caz Hann în care ramura pe bin este mai mică); termenul de precizie mărește borna cu mai puțin de 1e-9 relativ (date în virgulă fixă)."""
    from phonolab.surfaces import band_floor_energy

    case = _case("concentrated")
    res, frames = case["res"], case["frames"]
    size = res.spec.size
    w = _window(HANN, size)
    norm = size * float(np.sum(w ** 2))
    b = DELTA / 2
    mask = events_module._band_masks(res)[BAND]
    bound = band_floor_energy(res, frames, mask)
    assert np.all(bound >= b ** 2) and np.all(bound <= b ** 2 * (1 + 1e-9))
    one = np.zeros_like(mask)
    one[0] = True
    narrow = band_floor_energy(res, frames, one)
    per_bin = (b * float(np.abs(w).sum())) ** 2 * 1 / norm
    assert per_bin == pytest.approx(2 / 3 * b ** 2, rel=RELATIVE)
    assert np.all(narrow >= per_bin) and np.all(narrow <= per_bin * (1 + 1e-9))


def test_int06_reaches_band_dominance():
    """Până la ``Lb``: coloana de prag a energiilor pe cadre este borna derivată; pe perturbația concentrată, o
    componentă ipotetică pe toate cadrele (amplitudinea fundamentalei lui p) nu are ``Lb`` măsurabil, deși energia
    benzii depășește cota uniformă a regulii vechi."""
    case = _case("concentrated")
    res, frames, alive = case["res"], case["frames"], case["alive"]
    bands = events_module.band_frame_energies(res, frames)
    energy, m, k = _own_band_energy(case)
    b2 = (DELTA / 2) ** 2
    assert float(np.mean(bands["energy"][:, BAND])) == pytest.approx(energy, rel=1e-9)
    assert np.all(bands["floor"][:, BAND] >= b2)
    amplitude = np.full(len(frames), 1.1 * DELTA / 2)
    value, count = events_module.band_dominance(frames, amplitude, BAND, bands, alive)
    assert count == len(frames)
    assert energy > 2 * b2 * m / k
    assert math.isnan(value)


def test_int06_events_cached_before_l19_are_not_reused(tmp_path, monkeypatch):
    """Un cache de evenimente scris înainte de L19 (revizia anterioară, cota uniformă): pentru perturbația
    concentrată, intrarea veche are banda 12 PRESENT; sub codul curent cheia este alta, intrarea veche nu este
    găsită, evenimentele se recalculează și banda nu este PRESENT."""
    case = _case("concentrated")
    identity = {"pcm_sha256": "0" * 64, "sample_rate": RATE, "length": len(case["x"]), "channels": 2,
                "channel_used": "mean"}
    stop = len(case["x"])

    def uniform_share(resolution, frames_, band):
        return floor_energy(resolution, frames_) / len(resolution.frequencies) * float(np.sum(band))

    current = events_module.events_key(CONFIG_INT06, identity, "isolated", 0, stop)
    with monkeypatch.context() as legacy:
        legacy.setattr(events_module, "band_floor_energy", uniform_share)
        legacy.setattr(events_module, "EVENTS_REVISION", "D9-L18")
        legacy.setattr(events_module, "MEASUREMENT_REVISION", "C8")
        old_key = events_module.events_key(CONFIG_INT06, identity, "isolated", 0, stop)
        old = events_module.segment_events(case["piece"], describe(case["piece"]), 0.0, DURATION, "isolated")
        cache = events_module.EventCache(tmp_path / "events.sqlite")
        cache.put(old_key, old)
    assert old["resolutions"][0]["band_states"][BAND] == events_module.PRESENT
    assert old_key != current
    assert cache.get(current) is None                                         # the old entry is not found
    cache.verify_producer()
    renewed = events_module.segment_events(case["piece"], describe(case["piece"]), 0.0, DURATION, "isolated")
    cache.put(current, renewed)
    assert cache.get(current)["resolutions"][0]["band_states"][BAND] != events_module.PRESENT
    assert cache.get(old_key)["resolutions"][0]["band_states"][BAND] == events_module.PRESENT
    cache.close()


def test_int06_band_bound_on_the_streaming_view_equals_offline():
    """Calea în flux: evenimentele citite din vederea unui ``StreamAnalyzer`` (``analysis_view``) folosesc aceeași
    bornă pe bandă ca analiza offline cauzală (borna pe eșantion și pragul de precizie pe cadru vin din aceleași
    rezoluții); stările benzilor și coloana de prag pe cadre sunt egale."""
    from phonolab.causal import StreamAnalyzer

    n = np.arange(int(0.5 * RATE))
    x = np.round((0.3 * np.sin(2 * np.pi * 450 * n / RATE) + 0.2 * np.sin(2 * np.pi * 1100 * n / RATE)) / DELTA) * DELTA
    config = MeasureConfig(alignment="causal")
    offline = analyze(x, RATE, config)
    stream = StreamAnalyzer(RATE, config)
    for start in range(0, len(x), 400):
        stream.push(x[start:start + 400])
    stream.finish()
    view = stream.analysis_view()
    a = events_module.segment_events(offline, describe(offline), 0.1, 0.4, "context")
    b = events_module.segment_events(view, stream.describe(), 0.1, 0.4, "context")
    compared = 0
    for ra, rb, res_a, res_b in zip(a["resolutions"], b["resolutions"], offline.resolutions, view.resolutions):
        assert np.array_equal(ra["band_states"], rb["band_states"])
        compared += int(np.sum(ra["band_states"] == events_module.PRESENT))
        fa = select_frames(res_a, 0.1, 0.4, "context")
        fb = select_frames(res_b, 0.1, 0.4, "context")
        assert np.array_equal(fa, fb) and len(fa) > 0
        ba = events_module.band_frame_energies(res_a, fa)["floor"]
        bb = events_module.band_frame_energies(res_b, fb)["floor"]
        assert np.array_equal(np.isnan(ba), np.isnan(bb))
        assert np.allclose(ba[~np.isnan(ba)], bb[~np.isnan(bb)], rtol=1e-12, atol=0)
    assert compared > 0
