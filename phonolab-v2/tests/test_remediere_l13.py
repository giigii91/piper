"""L13 (DSR-22 including AC-33, AC-18, AC-14): fractional resolutions, many-resolution statuses, internal
admissibility.

* DSR-22 / AC-33: a resolution is identified by its window ``(samples, sample_rate)``. The name label is
  ``size * 1000 / rate`` (``:g``), and one parser (:mod:`phonolab.reslabels`) serves every consumer. Control pair:
  128 / 136 samples at 16 kHz (``res8`` / ``res8.5``), and the same request at 44.1 kHz (352 / 374 samples,
  ``res7.98186`` / ``res8.48073``). Each of the three consumers keeps the resolution:
  - the harmonic analysis of the pairs (the ``lr`` pair features and the co-evolution);
  - the coverage by duration (``ton`` / ``toff`` -> components, exact window, GLS slope limit);
  - the perturbation analysis (stability mask of the component count).
  Each consumer is checked against the window it belongs to. Integer labels are unchanged.
* AC-18: the packed statuses of the longer resolutions are stored exactly for any count: one ``int64`` word per point
  up to 15 longer resolutions (as before), and rows of 60-bit words beyond. Tested just below the limit, at it and
  above it (15 / 16 / 17 longer resolutions), with distinct first and last statuses, including a nonzero status at
  the highest position. Statuses are checked after packing and unpacking and, on the paths that keep them, after
  saving and reloading (offline, causal, bounded streaming, SQLite store of ``measure_dataset``).
* AC-14: internal admissibility counts the interior anchors of each segment (window and lag sample inside the
  interval, on the hop grid of the interval's own timeline), with the windows of the segment's own sample rate.
  The expected counts come from an independent enumeration of the anchors in samples and from the frames
  ``analyze_interior`` actually measures.

Synthetic data only.
"""

from __future__ import annotations

import io
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

import phonolab.harmonics as harmonics
import phonolab.stage_d as sd
import phonolab.uncertainty as uncertainty
from phonolab import crossres
from phonolab.context import Segment, admissibility, load_context
from phonolab.measurement import MeasureConfig, analyze, analyze_interior
from phonolab.resolution_study import minimum_span

try:
    from phonolab.reslabels import COMPONENT_NAME, resolution_label, resolution_ms, resolution_windows
    COMMON_PARSER = True
except ImportError:                                   # the code before L13 (run on the old version): test-local
    COMMON_PARSER = False                             # helpers, so that the failures there are behavioural
    import re
    COMPONENT_NAME = re.compile(r"^(?P<mode>[^:]+):(?P<res>res\d+(?:\.\d+)?):crank(?P<sel>\d+(?:~\d+)*):(?P<prop>\w+)$")
    resolution_windows = None

    def resolution_label(size, rate):
        return f"{size * 1000 / rate:g}"

    def resolution_ms(token):
        value = float(token[3:] if token.startswith("res") else token)
        return int(value) if value.is_integer() else value

PAIR = (0.008, 0.0085)
ANALYSIS = dict(bootstrap=4, test_bootstrap=4, min_units=2, synthetic_audits=False, cancel=False, profiles=False,
                harmonic_rounds=2)
#: fundamentals well above the main lobe of an 8 ms Blackman-Harris window (+-500 Hz): three resolved harmonics
F0 = {"a": 1000.0, "e": 1200.0, "s": 1100.0, "m": 1300.0}


# ============================================================================================ DSR-22 / AC-33
def harmonic_root(tmp: Path, rate: int, speakers: int = 6, seconds: float = 0.06) -> Path:
    """6 TRAIN speakers x 8 segments of three harmonics (f0 by label, x (1 + 0.01 speaker)) at ``rate``."""
    rng = np.random.default_rng(0)
    root = Path(tmp) / f"corpus{rate}"
    (root / "wav").mkdir(parents=True)
    header = "file|source|word|word_index|phone_index|xpf|prev|next|start_sec|end_sec|duration_ms|transcript"
    rows_out, text = [], ["file|speaker|phoneme|emotion|condition|split"]
    n = int(seconds * rate)
    for speaker in range(speakers):
        source = f"rec{speaker}.wav"
        folder = root / "_work" / "corpus" / f"s{speaker}"
        folder.mkdir(parents=True)
        pieces, position, rows = [np.zeros(int(0.1 * rate))], int(0.1 * rate), []
        for label in ["a", "e", "s", "m", "a", "e", "s", "m"]:
            t = np.arange(n) / rate
            f0 = F0[label] * (1 + 0.01 * speaker)
            pieces.append(sum((0.12 / h) * np.cos(2 * np.pi * h * f0 * t + 0.3 * h) for h in (1, 2, 3))
                          + 0.001 * rng.standard_normal(n))
            rows.append((label, position, position + n))
            position += n
        pieces.append(np.zeros(int(0.1 * rate)))
        pcm = np.round(np.concatenate(pieces) * 32767).astype(np.int16)
        wavfile.write(folder / source, rate, pcm)
        for k, (label, start, stop) in enumerate(rows):
            name = f"s{speaker}_{k}.wav"
            wavfile.write(root / "wav" / name, rate, pcm[start:stop].copy())
            rows_out.append(f"{name}|{source}|w|0|{k}|{label}|||{start / rate:.6f}|{stop / rate:.6f}|"
                            f"{n / rate * 1000:.1f}|t")
            text.append(f"{name}|speaker{speaker}|{label}|||train")
    (root / "segments_info.csv").write_text("\n".join([header, *rows_out]) + "\n", encoding="utf-8")
    (root / "transcript.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    return root


def _run(tmp: Path, rate: int):
    """Event set and final report at ``rate`` for the control pair (8 / 8.5 ms requested); the pair features
    handed to the harmonic analysis and its rows are recorded."""
    config = MeasureConfig(resolutions_s=PAIR)
    events = sd.collect_events(load_context(harmonic_root(tmp, rate), splits=("train",)), tmp / f"ev{rate}.sqlite",
                               config=config, modes=("isolated",))
    seen = {}
    original = sd.harmonic_analysis

    def spy(eventset, rows, design, mask, **kwargs):
        seen.update(rows=np.asarray(rows), mask=np.asarray(mask, dtype=bool), pairs=kwargs.get("pair_features") or {})
        return original(eventset, rows, design, mask, **kwargs)

    sd.harmonic_analysis = spy
    try:
        report = sd.analyze(events, **ANALYSIS)
    finally:
        sd.harmonic_analysis = original
    return config, events, report, seen


@pytest.fixture(scope="module")
def run16(tmp_path_factory):
    return _run(tmp_path_factory.mktemp("l13r16"), 16000)


@pytest.fixture(scope="module")
def run44(tmp_path_factory):
    return _run(tmp_path_factory.mktemp("l13r44"), 44100)


#: the windows of the control pair: 16 kHz -> 128 / 136 samples, 44.1 kHz -> 352 / 374 samples
WINDOWS = {16000: (("res8", 128), ("res8.5", 136)), 44100: (("res7.98186", 352), ("res8.48073", 374))}


def test_dsr22_labels_parser_and_exact_windows():
    config = MeasureConfig(resolutions_s=PAIR)
    for rate, expected in WINDOWS.items():
        assert [(s.size, s.hop) for s in config.specs(rate)][0][0] == expected[0][1]
        assert ["res" + resolution_label(s.size, rate) for s in config.specs(rate)] == [token for token, _ in expected]
    assert resolution_ms("res8") == 8 and isinstance(resolution_ms("res8"), int)          # integer labels unchanged
    assert resolution_ms("res8.5") == 8.5 and resolution_ms("res16") == 16
    assert resolution_label(256, 16000) == "16" and resolution_label(1024, 16000) == "64"
    assert COMMON_PARSER, "no common resolution parser"
    m = COMPONENT_NAME.match("isolated:res8.5:crank1~2:lr")
    assert (m["mode"], m["res"], m["sel"], m["prop"]) == ("isolated", "res8.5", "1~2", "lr")
    assert COMPONENT_NAME.match("isolated:res7.98186:crank3:f")["res"] == "res7.98186"
    registry = resolution_windows(config, [16000, 44100])
    assert set(registry) == {token for pair in WINDOWS.values() for token, _ in pair}
    for rate, pair in WINDOWS.items():
        for token, samples in pair:
            assert registry[token]["window_s"] == samples / rate
            assert registry[token]["windows"] == [{"samples": samples, "sample_rate": rate, "hop_samples": 16 if rate == 16000 else 44}]
    # the same duration at two rates shares its label; two different durations never do
    assert resolution_windows(MeasureConfig(resolutions_s=(0.008,)), [16000, 32000])["res8"]["windows"] == [
        {"samples": 128, "sample_rate": 16000, "hop_samples": 16}, {"samples": 256, "sample_rate": 32000, "hop_samples": 32}]

    class Colliding:                                  # two windows whose rounded labels coincide
        def __init__(self, sizes):
            self.sizes = sizes

        def specs(self, rate):
            from phonolab.fourier import WindowSpec
            return [WindowSpec(self.sizes[rate], 4, "blackman-harris")]

    found = None
    for rate in range(44101, 400000):
        size = round(352 * rate / 44100)
        if resolution_label(size, rate) == "7.98186" and Fraction(size, rate) != Fraction(352, 44100):
            found = (rate, size)
            break
    assert found is not None
    with pytest.raises(ValueError, match="collide"):
        resolution_windows(Colliding({44100: 352, found[0]: found[1]}), [44100, found[0]])


def _component_columns(events, token, prop):
    return sorted(name for name in events.names
                  if name.startswith(f"isolated:{token}:crank") and name.endswith(f":{prop}") and name.count(":") == 3)


@pytest.mark.parametrize("rate", [16000, 44100])
def test_dsr22_harmonic_pairs_keep_both_resolutions(rate, run16, run44):
    """Consumer 1. Every ``lr`` pair of both windows reaches the harmonic analysis with the values of its own
    columns (discovery rows, PRESENT only). The co-evolution of each window is that of its own pairs. Each
    per-resolution entry counts the segments of its own window's components."""
    _, events, report, seen = run16 if rate == 16000 else run44
    h = report["harmonics"]
    rows, mask = seen["rows"], seen["mask"]
    for token, _ in WINDOWS[rate]:
        key = f"isolated:{token}"
        lr_names = [n for n in _component_columns(events, token, "lr") if n.split(":")[2].count("~") == 1]
        assert lr_names, f"no pair feature of {key} in the event set"
        # the traced property: the pair log-ratio, from the event set to the analysis input
        assert sorted(n for n in seen["pairs"] if n.startswith(key + ":")) == lr_names
        for name in lr_names:
            v, s = events.column(name)
            expected = np.where((s[rows] == 1) & mask, v[rows], np.nan)
            assert np.array_equal(seen["pairs"][name]["lr"], expected, equal_nan=True)
        # ... to the final report, with the window it belongs to
        own = {n: seen["pairs"][n] for n in lr_names}
        assert h["co_evolution"]["by_mode_resolution"][key] == harmonics.co_evolution(own)
        assert key in h, sorted(h)
        F = np.column_stack([np.where(events.column(n)[1][rows] == 1, events.column(n)[0][rows], np.nan)
                             for n in _component_columns(events, token, "f")])[mask]
        counts = np.isfinite(F).sum(axis=1)
        entry = h[key]
        if entry["status"] == "INSUFFICIENT":
            assert entry["segments_with_2_components"] == int((counts >= 2).sum())
        else:
            assert entry["segments_with_3_components"] == int((counts >= 3).sum())
    keys = [f"isolated:{token}" for token, _ in WINDOWS[rate]]
    assert h["co_evolution"]["by_mode_resolution"][keys[0]] != h["co_evolution"]["by_mode_resolution"][keys[1]]
    assert set(h["co_evolution"]["eligible_without_pairs"]).isdisjoint(keys)


@pytest.mark.parametrize("rate", [16000, 44100])
def test_dsr22_coverage_by_duration_keeps_both_resolutions_with_their_exact_window(rate, run16, run44):
    """Consumer 2. ``ton`` / ``toff`` of each window -> components of the coverage (counted independently on the
    discovery rows) with the exact window ``samples / rate`` and the GLS slope limit of that window. The values
    are also in the exported summary."""
    config, events, report, seen = run16 if rate == 16000 else run44
    coverage = report["resolution_study"]["coverage_by_duration"]
    assert {f"isolated:{token}" for token, _ in WINDOWS[rate]} <= set(coverage), sorted(coverage)
    take = seen["rows"][seen["mask"]]
    hop_s = float(events.stats.get("hop_s") or 0.001)
    window = events.stats["window"]
    for token, samples in WINDOWS[rate]:
        key = f"isolated:{token}"
        assert key in coverage, sorted(coverage)
        item = coverage[key]
        components = 0
        for name in _component_columns(events, token, "ton"):
            on, s_on = events.column(name)
            off, s_off = events.column(name[: -len("ton")] + "toff")
            components += int(((s_on[take] == 1) & (s_off[take] == 1)).sum())
        assert item["components"] == components > 0
        assert item["window_s"] == samples / rate
        assert item["windows"] == [{"samples": samples, "sample_rate": rate,
                                    "hop_samples": config.specs(rate)[[t for t, _ in WINDOWS[rate]].index(token)].hop}]
        assert item["slope_limit_ms"] == minimum_span(1, samples / rate, hop_s, window, "frequency") * 1000
        assert item["window_ms"] == resolution_ms(token)
    if rate == 16000:
        assert coverage["isolated:res8"]["window_ms"] == 8 and isinstance(coverage["isolated:res8"]["window_ms"], int)
    # the exported report (summary.json and resolution_study.json) carries both windows
    import json
    import tempfile
    out = Path(tempfile.mkdtemp(prefix="l13report"))
    sd.write_report(report, out)
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    for token, samples in WINDOWS[rate]:
        exported = summary["resolution_study"]["coverage_by_duration"][f"isolated:{token}"]
        assert exported["components"] == coverage[f"isolated:{token}"]["components"]
        assert exported["slope_limit_ms"] == coverage[f"isolated:{token}"]["slope_limit_ms"]


@pytest.mark.parametrize("rate", [16000, 44100])
def test_dsr22_perturbation_masks_every_resolution(rate):
    """Consumer 3. Each window has its stability mask (realizations with the modal component count), and an
    unstable set is reported. Every feature of the report comes only from the masked realizations of its own
    window."""
    captured = []
    original = uncertainty._stable_rows

    def spy(rows):
        out = original(rows)
        captured.append((rows, out[1]))
        return out

    uncertainty._stable_rows = spy
    try:
        report = uncertainty.perturbation_sensitivity(sr=rate, resolutions=PAIR, realizations=12, signals=("steady", "glide"),
                                                      relations=50, details=True)
    finally:
        uncertainty._stable_rows = original
    unstable = set()
    for kind, (rows, keep) in zip(("steady", "glide"), captured):
        for token, _ in WINDOWS[rate]:
            stem = f"isolated:{token}"
            counts = [max([int(COMPONENT_NAME.match(n)["sel"]) for n in row if n.startswith(stem + ":crank")
                           and COMPONENT_NAME.match(n) and COMPONENT_NAME.match(n)["prop"] == "f"
                           and "~" not in COMPONENT_NAME.match(n)["sel"]] or [0]) for row in rows]
            present = [r for r, c in enumerate(counts) if c > 0]
            modal = Counter(counts[r] for r in present).most_common(1)[0][0]
            assert keep.get(stem) == {r for r in present if counts[r] == modal}, (kind, stem)
            if len(keep[stem]) < 12 - 2:
                unstable.add(f"{kind}/{stem}")
    assert set(report["unstable_component_sets"]) == unstable
    assert report["resolutions_s"] == list(PAIR)


def test_dsr22_phase_audit_reads_decimal_labels():
    """The phase audit (a fourth reader of the names) uses the same parser: res8.5 is kept with its value."""
    from phonolab.phase_audit import _components, _phase_values

    features = {"isolated:res8.5:crank1:f": (1, 220.0), "isolated:res8.5:crank2:f": (1, 440.0),
                "isolated:res8.5:crank1:gd": (1, 0.001), "isolated:res8:crank1:f": (1, 221.0)}
    assert _components(features) == {("isolated", 8.5): {1: 220.0, 2: 440.0}, ("isolated", 8): {1: 221.0}}
    assert list(_phase_values(features)) == [("isolated", 8.5, (1,), "gd")]


# ==================================================================================================== AC-18
RATE = 16000
#: before L13 the stored column was ``np.asarray(words, dtype=np.int64)`` read back word by word: the same here, so
#: that the old version fails on its behaviour (overflow, wrapped or rounded words), not on a missing helper
_to_words = getattr(crossres, "to_words", lambda words, positions: np.asarray(list(words), dtype=np.int64))
_from_words = getattr(crossres, "from_words", lambda stored: [int(v) for v in np.asarray(stored).reshape(-1)])


def _statuses(positions: int, top: int) -> list[int]:
    """Distinct first and last statuses; every status value 0..9 appears."""
    middle = [(i % 10) for i in range(1, positions - 1)]
    return [crossres.SINGLE, *middle, top] if positions > 1 else [top]


@pytest.mark.parametrize("positions", [15, 16, 17])
@pytest.mark.parametrize("top", [crossres.SINGLE, crossres.OWN_LINE, crossres.UNAVAILABLE])
def test_ac18_pack_unpack_and_storage_below_at_and_above_the_limit(positions, top, tmp_path):
    statuses = _statuses(positions, top)
    assert statuses[0] != statuses[-1] or top == crossres.SINGLE
    word = crossres.pack(statuses)
    assert crossres.unpack(word, positions) == statuses
    stored = _to_words([word, crossres.pack([0] * positions), word], positions)
    assert stored.dtype == np.int64
    assert stored.ndim == (1 if positions <= 15 else 2)
    assert stored.min() >= 0 and stored.max() < 2 ** 60          # no conversion can wrap or round a word
    # through NPZ (the stored blob) and back
    buffer = io.BytesIO()
    np.savez_compressed(buffer, cross=stored)
    reloaded = np.load(io.BytesIO(buffer.getvalue()))["cross"]
    for value in _from_words(reloaded)[::2]:
        assert crossres.unpack(value, positions) == statuses
    # a status that would overwrite its neighbour, a float column (rounded low statuses) and a status beyond the
    # declared positions are refused instead of stored or decoded
    with pytest.raises(ValueError):
        crossres.pack([*statuses[:-1], 16])
    with pytest.raises(ValueError):
        crossres.from_words(stored.astype(np.float64))
    with pytest.raises(ValueError):
        crossres.to_words([word], positions - 1)                 # a status beyond the declared positions


def _mixture():
    t = np.arange(int(0.25 * RATE)) / RATE
    x = 0.3 * np.cos(2 * np.pi * 1000 * t) + 0.3 * np.cos(2 * np.pi * 1080 * t + 0.4) + 0.2 * np.cos(2 * np.pi * 2500 * t)
    return x + 1e-3 * np.random.default_rng(0).standard_normal(len(t))


def _config(count: int, **kwargs) -> MeasureConfig:
    return MeasureConfig(resolutions_s=tuple(float(v) / 1000 for v in np.linspace(4, 64, count)), **kwargs)


def _spy_pack(monkeypatch):
    seen = []
    original = crossres.pack

    def spy(statuses):
        seen.append(tuple(int(s) for s in statuses))
        return original(statuses)

    monkeypatch.setattr(crossres, "pack", spy)
    return seen


def _decoded(description, index, positions):
    words = [w for track in description["resolutions"][index]["tracks"] for w in _from_words(track["arrays"]["cross"])]
    return Counter(tuple(crossres.unpack(w, positions)) for w in words)


@pytest.mark.parametrize("count", [16, 17, 18])
def test_ac18_offline_and_causal_descriptions_keep_every_status(count, monkeypatch):
    """15 / 16 / 17 longer resolutions for the shortest window. Every status vector computed by the evidence is
    the one read back from the description (offline tracking, causal engine, bounded and full streaming), for
    every resolution that has longer ones."""
    from phonolab.causal import StreamAnalyzer, assemble, describe_causal
    from phonolab.tracking import describe

    x = _mixture()
    for alignment in ("centered", "causal"):
        config = _config(count, alignment=alignment)
        analysis = analyze(x, RATE, config)
        seen = _spy_pack(monkeypatch)
        description = describe(analysis)
        monkeypatch.undo()
        computed = Counter(v for v in seen if len(v) == count - 1)
        assert sum(computed.values()) > 0
        assert _decoded(description, 0, count - 1) == computed, alignment
        for index in range(count - 1):
            positions = count - 1 - index
            assert sum(_decoded(description, index, positions).values()) == sum(1 for v in seen if len(v) == positions)
        if alignment == "causal":
            seen = _spy_pack(monkeypatch)
            causal = describe_causal(analysis)
            monkeypatch.undo()
            computed = Counter(v for v in seen if len(v) == count - 1)
            assert _decoded(causal, 0, count - 1) == computed
            tops = Counter(v[-1] for v in computed.elements())
            assert any(top != 0 for top in tops)                  # a nonzero status at the highest position
            for history in ("full", "bounded"):
                stream = StreamAnalyzer(RATE, config, history=history)
                records = []
                for start in range(0, len(x), 700):
                    stream.push(x[start:start + 700])
                    records += stream.drain()
                stream.finish()
                records += stream.drain()
                streamed = stream.describe() if history == "full" else assemble(records, stream.causal)
                for a, b in zip(causal["resolutions"], streamed["resolutions"]):
                    for ta, tb in zip(a["tracks"], b["tracks"]):
                        assert np.array_equal(ta["arrays"]["cross"], tb["arrays"]["cross"]), history


def test_ac18_unavailable_status_at_the_highest_position_survives_storage(monkeypatch):
    """The case truncated before L13 (causal, 17 resolutions): UNAVAILABLE (9) at position 15 was read back as 8,
    and the low statuses were rounded through float64."""
    from phonolab.causal import describe_causal

    seen = _spy_pack(monkeypatch)
    causal = describe_causal(analyze(_mixture(), RATE, _config(17, alignment="causal")))
    monkeypatch.undo()
    computed = Counter(v for v in seen if len(v) == 16)
    assert any(v[-1] == crossres.UNAVAILABLE for v in computed)
    assert _decoded(causal, 0, 16) == computed


def test_ac18_measure_dataset_save_and_reload(tmp_path, monkeypatch):
    """SQLite store (``measure_dataset``) and reload (``load_measurement``) with 18 resolutions: the stored statuses
    of every resolution equal those of a fresh description of the same audio."""
    from phonolab.dataset import load_dataset, make_synthetic_dataset
    from phonolab.measure_run import compact, load_measurement, measure_dataset, pack, regenerate, unpack
    from phonolab.tracking import describe

    config = _config(18, alignment="causal")
    root = make_synthetic_dataset(tmp_path / "data", speakers=3, repeats=1)
    report = measure_dataset(root, tmp_path / "m", config=config, limit=1)
    assert report["measured_now"] == 1
    record = load_dataset(root).records[0]
    audio = record.load()
    fresh = describe(analyze(np.asarray(audio.samples, dtype=np.float64), audio.sample_rate, config))
    stored = load_measurement(tmp_path / "m", record.id)
    round_trip = regenerate(unpack(pack(compact(fresh))), config, audio.sample_rate)
    checked = 0
    for index in range(17):
        positions = 17 - index
        expected = _decoded(fresh, index, positions)
        assert _decoded(stored, index, positions) == expected
        assert _decoded(round_trip, index, positions) == expected
        checked += sum(expected.values())
    assert checked > 0
    # the representation below the limit is the one before L13 (one word per point), read back as it is
    below = describe(analyze(_mixture(), RATE, _config(16)))
    assert all(track["arrays"]["cross"].ndim == 1 for result in below["resolutions"] for track in result["tracks"])
    reread = regenerate(unpack(pack(compact(below))), _config(16), RATE)
    for index in range(15):
        assert _decoded(reread, index, 15 - index) == _decoded(below, index, 15 - index)
    # a stored column of one word per point with more than 15 longer resolutions predates L13 (it may hold wrapped
    # or rounded statuses): refused, never reinterpreted
    from phonolab.measure_run import MeasureResumeError
    old = compact(fresh)
    first = old["resolutions"][0]["points"]
    first["cross"] = np.asarray([w & (2 ** 63 - 1) for w in _from_words(first["cross"])], dtype=np.int64)
    with pytest.raises(MeasureResumeError, match="predate L13"):
        regenerate(unpack(pack(old)), config, audio.sample_rate)


# ==================================================================================================== AC-14
AC14 = MeasureConfig(resolutions_s=(0.004,), hop_s=0.0005)          # 16 kHz: N=64, hop=8; 48 kHz: N=192, hop=24


def _anchors(size: int, hop: int, length: int) -> list[int]:
    """Independent enumeration: anchors ``j * hop`` of the interval's timeline whose window
    ``[a - size/2, a + size/2)`` and lag sample ``a - size/2 - 1`` lie inside ``[0, length)`` (centred)."""
    half = size // 2
    return [a for a in range(0, length + size + hop, hop) if a - half - 1 >= 0 and a - half + size <= length]


def _segment(name: str, rate: int, start: int, length: int, split: str = "train") -> Segment:
    return Segment(file=name, source=f"src{rate}", label="a", prev="", next="", start=start, stop=start + length,
                   sample_rate=rate, split=split, unit="u0", verification="exact")


def _measured_frames(rate: int, length: int) -> int:
    """Frames ``analyze_interior`` actually measures on ``length`` samples (window and lag sample inside)."""
    x = np.random.default_rng(length).standard_normal(length) * 0.1
    resolution = analyze_interior(x, rate, AC14).resolutions[0]
    starts = np.asarray(resolution.starts)
    assert np.all(starts - 1 >= 0) and np.all(starts + resolution.spec.size <= length)
    return int(len(starts))


def test_ac14_anchor_grid_decides_admissibility():
    """N=64, hop=8 at 16 kHz: the first anchor is 40 and needs 72 samples. 65 and 71 samples pass the old test
    ``length >= N + 1`` but have no anchor. Two segments of the same duration at different positions of their
    source (aligned on the source hop grid, then offset by 3 samples) have the same anchors: the internal grid
    starts at the interval's first sample. Their positions do not decide, their sample lengths do."""
    assert [(s.size, s.hop) for s in AC14.specs(16000)] == [(64, 8)]
    segments = [_segment("len65", 16000, 1600, 65), _segment("aligned71", 16000, 1600, 71),
                _segment("offset71", 16000, 1603, 71), _segment("aligned72", 16000, 1600, 72),
                _segment("offset72", 16000, 1603, 72)]
    expected = {s.file: _anchors(64, 8, s.stop - s.start) for s in segments}
    assert expected == {"len65": [], "aligned71": [], "offset71": [], "aligned72": [40], "offset72": [40]}
    for s in segments:
        assert _measured_frames(16000, s.stop - s.start) == len(expected[s.file])
    (row,) = admissibility(segments, AC14)
    assert row["segments"] == 5
    assert row["internal_admissible"] == sum(1 for a in expected.values() if a) == 2
    assert row["context_only"] == 3
    assert row["internal_frames"] == sum(len(a) for a in expected.values()) == 2
    assert (row["window_samples"], row["hop_samples"], row["sample_rate"]) == (64, 8, 16000)


def test_ac14_mixed_rates_in_both_orders():
    """A 16 kHz source (72 samples: one anchor) and a 48 kHz source (200 samples, 4.17 ms: N=192, hop=24, no
    anchor) in both orders: one row per rate with the windows of that rate; the same report in both orders. Before
    L13 the first segment's rate chose the windows of both segments."""
    a = [_segment("s16", 16000, 1600, 72), _segment("t16", 16000, 4000, 71)]
    b = [_segment("s48", 48000, 4800, 200), _segment("t48", 48000, 9000, 241)]
    expected = {16000: [_anchors(64, 8, 72), _anchors(64, 8, 71)], 48000: [_anchors(192, 24, 200), _anchors(192, 24, 241)]}
    assert expected == {16000: [[40], []], 48000: [[], [120, 144]]}
    for rate, lengths in ((16000, (72, 71)), (48000, (200, 241))):
        assert [_measured_frames(rate, n) for n in lengths] == [len(x) for x in expected[rate]]
    first, second = admissibility(a + b, AC14), admissibility(b + a, AC14)
    assert first == second
    for split_order in (a + b, list(reversed(b + a))):
        assert admissibility(split_order, AC14) == first
    by_rate = {row["sample_rate"]: row for row in first}
    assert set(by_rate) == {16000, 48000}
    for rate, anchors in expected.items():
        row = by_rate[rate]
        spec = AC14.specs(rate)[0]
        assert (row["window_samples"], row["hop_samples"]) == (spec.size, spec.hop)
        assert row["internal_admissible"] == sum(1 for x in anchors if x) == 1
        assert row["internal_frames"] == sum(len(x) for x in anchors)
        assert math.isclose(row["window_ms"], spec.size * 1000 / rate)
