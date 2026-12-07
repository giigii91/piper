"""Remedierile etapei C: context audio, descriptori de suprafață cu stări, relații între rezoluții,
ferestre/rezoluții noi și separarea parametrilor de cercetare de pragurile de fiabilitate."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab.measurement import (COSINE_WINDOWS, NUMERIC_SETTINGS, RELIABILITY_THRESHOLDS, RESEARCH_PARAMETERS,
                                  RESOLUTION_PRESETS, MeasureConfig, analyze, window_response)
from phonolab.surfaces import (ABSENT, PRESENT, UNMEASURABLE, frame_centres, interval_descriptors, select_frames,
                               surface_descriptors)
from phonolab.tracking import describe

RATE = 16000


def _tones(seconds, *parts, noise=0.0, seed=0):
    t = np.arange(int(seconds * RATE)) / RATE
    x = sum(amplitude * np.cos(2 * np.pi * frequency * t) for frequency, amplitude in parts)
    return x + noise * np.random.default_rng(seed).standard_normal(len(t))


def _state(names, states, values, name):
    index = names.index(name)
    return int(states[index]), float(values[index])


# ------------------------------------------------------------------------------------------ parameters

def test_parameter_roles_cover_every_field_and_reliability_only_tightens():
    fields = set(MeasureConfig.__dataclass_fields__)
    assert set(RELIABILITY_THRESHOLDS) | set(NUMERIC_SETTINGS) | set(RESEARCH_PARAMETERS) == fields
    assert not set(RELIABILITY_THRESHOLDS) & set(RESEARCH_PARAMETERS)
    MeasureConfig(snr_db=20, if_tolerance_bins=0.02, nonstationary_fraction=0.1)       # stricter: accepted
    for relaxed in ({"snr_db": 10}, {"if_tolerance_bins": 0.1}, {"nonstationary_fraction": 0.3},
                    {"interference_tolerance": 0.01}, {"absolute_floor_dbfs": -120}, {"min_chirp_spread": 0.01}):
        with pytest.raises(ValueError, match="relaxes"):
            MeasureConfig(**relaxed)
    roles = MeasureConfig().parameter_roles()
    assert roles["reliability_thresholds"]["snr_db"] == 15.0 and "window" in roles["research_parameters"]


def test_resolutions_up_to_240_ms_and_very_short():
    config = MeasureConfig(resolutions_s=RESOLUTION_PRESETS["extended"])
    sizes = [spec.size for spec in config.specs(RATE)]
    assert sizes[-1] == 3840 and sizes[0] == 32
    assert [spec.size for spec in MeasureConfig(resolutions_s=RESOLUTION_PRESETS["short"]).specs(RATE)][0] == 16
    with pytest.raises(ValueError):
        MeasureConfig(resolutions_s=(0.016, 0.3))
    x = _tones(1.0, (1234.5, 0.3))
    analysis = analyze(x, RATE, config)
    longest = analysis.resolutions[-1]
    peaks = longest.peaks()
    clean = peaks.flags == 0
    assert clean.sum() > 100
    assert np.max(np.abs(peaks.frequency[clean] - 1234.5)) < 1e-3


@pytest.mark.parametrize("window", ["nuttall", "flat-top"])
def test_new_cosine_windows_measure_a_tone(window):
    x = _tones(0.5, (1000.0, 0.3), (2500.0, 0.1))
    analysis = analyze(x, RATE, MeasureConfig(window=window, resolutions_s=(0.016, 0.032)))
    for resolution in analysis.resolutions:
        peaks = resolution.peaks()
        near = (peaks.flags == 0) & (np.abs(peaks.frequency - 1000) < 100)
        assert near.sum() > 50
        assert np.max(np.abs(peaks.frequency[near] - 1000)) < 0.05
        assert np.max(np.abs(peaks.amplitude[near] - 0.3)) < 1e-3


@pytest.mark.parametrize("window", sorted(COSINE_WINDOWS))
def test_closed_form_window_response_equals_direct_sum(window):
    from phonolab.fourier import WindowSpec, window_values

    rng = np.random.default_rng(1)
    for size in (8, 64, 250, 1024):
        values = window_values(WindowSpec(size, 1, window))
        offsets = np.concatenate([rng.uniform(-10, 10, 500) * RATE / size, np.arange(-10, 11) * RATE / size, [0.0, 1e-9]])
        chirps = rng.uniform(-5e4, 5e4, len(offsets))
        chirps[::2] = 0.0
        direct = window_response(values, RATE, offsets, chirps)
        closed = window_response(values, RATE, offsets, chirps, cosine=window)
        assert np.max(np.abs(direct - closed)) <= 1e-12 * np.sum(values)


# ------------------------------------------------------------------------------------------ surfaces

def _measure(x, start_s, end_s, mode, config=None):
    from phonolab.surfaces import measure_interval

    measured = measure_interval(x, RATE, int(round(start_s * RATE)), int(round(end_s * RATE)), mode,
                                config or MeasureConfig())
    return measured.names, measured.values, measured.states


def test_energy_is_parseval_normalised_and_stable_across_resolutions():
    x = _tones(0.6, (440.0, 0.3), (1320.0, 0.2))
    names, values, states = _measure(x, 0.2, 0.4, "internal")
    expected = 10 * np.log10(0.3 ** 2 / 2 + 0.2 ** 2 / 2)
    for size in (8, 16, 32, 64):
        state, value = _state(names, states, values, f"internal:res{size}:energy_db")
        assert state == PRESENT and abs(value - expected) < 1e-3
    for pair in ("8-16", "16-32", "32-64"):
        state, value = _state(names, states, values, f"internal:x{pair}:energy_change_db")
        assert state == PRESENT and abs(value) < 1e-3
        assert _state(names, states, values, f"internal:x{pair}:peak_persistence") == (PRESENT, 1.0)


def test_record_analysis_is_refused_for_internal_descriptors():
    analysis = analyze(_tones(0.6, (440.0, 0.3)), RATE, MeasureConfig())
    with pytest.raises(ValueError, match="analyze_interior"):
        interval_descriptors(analysis, 0.2, 0.4, "internal")


def test_unmeasurable_is_not_absent():
    x = _tones(0.6, (440.0, 0.3))
    x[int(0.3 * RATE):int(0.45 * RATE)] = 0.0
    # 20 ms interval: a 64 ms window cannot lie inside -> UNMEASURABLE, never ABSENT
    names, values, states = _measure(x, 0.10, 0.12, "internal")
    assert all(state == UNMEASURABLE for name, state in zip(names, states) if name.startswith("internal:res64:"))
    # a 16 ms track inside 20 ms: no longer resolution fits inside, the mixture check cannot run, so the
    # track count is not verified (UNMEASURABLE, not ABSENT); 100 ms: verified
    assert _state(names, states, values, "internal:res16:tracks")[0] == UNMEASURABLE
    names_long, values_long, states_long = _measure(x, 0.10, 0.20, "internal")
    assert _state(names_long, states_long, values_long, "internal:res16:tracks") == (PRESENT, 1.0)
    # the same interval in context mode is measured (the window reads the neighbouring audio)
    names, values, states = _measure(x, 0.10, 0.12, "context")
    assert _state(names, states, values, "context:res64:energy_db")[0] == PRESENT
    # digital silence: shape descriptors unmeasurable (no energy above the floor), not absent
    names, values, states = _measure(x, 0.34, 0.40, "internal")
    assert _state(names, states, values, "internal:res16:centroid_hz")[0] == UNMEASURABLE
    assert _state(names, states, values, "internal:res16:tracks")[0] == UNMEASURABLE
    # white noise: no spectral peak 15 dB above the frame median at all -> no track is evidenced ABSENT
    names, values, states = _measure(_tones(0.5, noise=0.1, seed=3), 0.05, 0.45, "internal")
    assert _state(names, states, values, "internal:res16:excluded_peak_fraction")[0] == UNMEASURABLE
    assert _state(names, states, values, "internal:res16:long_tracks")[0] == ABSENT
    assert _state(names, states, values, "internal:res16:track_ratio")[0] == ABSENT
    # bands at least one main lobe wide are measured; narrower bands are at the resolution limit
    assert all(_state(names, states, values, f"internal:res16:band{band}_rel_db")[0] == PRESENT for band in range(3, 7))
    assert all(_state(names, states, values, f"internal:res16:band{band}_rel_db")[0] == UNMEASURABLE for band in range(0, 3))
    assert all(_state(names, states, values, f"internal:res64:band{band}_rel_db")[0] == PRESENT for band in range(0, 7))
    # an empty octave band: ABSENT when below the floor, never a clamped floor value
    names, values, states = _measure(_tones(0.5, (440.0, 0.01)), 0.1, 0.4, "internal")
    assert _state(names, states, values, "internal:res32:band6_rel_db")[0] == ABSENT
    names, values, states = _measure(_tones(0.5, (440.0, 0.3)), 0.1, 0.4, "internal")
    assert _state(names, states, values, "internal:res32:band6_rel_db")[0] != PRESENT


def test_gradients_and_displacement_follow_a_chirp():
    t = np.arange(int(0.6 * RATE)) / RATE
    x = 0.3 * np.cos(2 * np.pi * (500 * t + 1000 * t * t)) * np.exp(2 * t)   # 2000 Hz/s, +17.4 dB/s
    names, values, states = _measure(x, 0.1, 0.5, "internal", MeasureConfig(resolutions_s=(0.016, 0.032)))
    state, slope = _state(names, states, values, "internal:res16:centroid_slope_hz_per_s")
    assert state == PRESENT and abs(slope - 2000) < 60
    state, energy = _state(names, states, values, "internal:res16:energy_slope_db_per_s")
    assert state == PRESENT and abs(energy - 20 * 2 / np.log(10)) < 0.3
    state, drift = _state(names, states, values, "internal:res16:centroid_drift_hz_per_ms")
    assert state == PRESENT and abs(drift - 2.0) < 0.1
    state, displacement = _state(names, states, values, "internal:res16:energy_displacement_hz_per_ms")
    assert state == PRESENT and abs(displacement - 2.0) < 0.2
    state, track_slope = _state(names, states, values, "internal:res16:track_slope_abs_hz_per_s")
    assert state == PRESENT and abs(track_slope - 2000) < 100


def test_causal_cross_resolution_alignment_by_physical_time():
    """A click: the energy maximum of every causal resolution is at the same window centre, while the
    anchors (window ends) of those frames differ by half the window difference."""
    x = _tones(0.5, noise=1e-4, seed=1)
    click = int(0.25 * RATE)
    x[click] += 1.0
    analysis = analyze(x, RATE, MeasureConfig(alignment="causal", resolutions_s=(0.004, 0.016, 0.064)))
    centres, anchors = [], []
    for resolution in analysis.resolutions:
        energy = resolution.power.sum(axis=1)
        frame = int(np.argmax(energy))
        centres.append(frame_centres(resolution)[frame])
        anchors.append(resolution.anchors[frame] / RATE)
    hop = analysis.resolutions[0].spec.hop / RATE
    assert max(centres) - min(centres) <= hop + 1e-9
    assert anchors[-1] - anchors[0] > 0.02
    # selections in physical time: a context interval around the click picks frames centred on it
    for resolution in analysis.resolutions:
        frames = select_frames(resolution, 0.245, 0.255, "context")
        assert np.all(np.abs(frame_centres(resolution)[frames] - 0.25) <= 0.005 + 1e-9)


def test_transient_states():
    x = _tones(0.6, (300.0, 0.05), noise=1e-3, seed=2)
    x[int(0.3 * RATE):] += _tones(0.3, (1200.0, 0.4), (3000.0, 0.3))
    analysis = analyze(x, RATE, MeasureConfig(resolutions_s=(0.004, 0.008)))
    description = describe(analysis)
    names, values, states, *_ = vars(interval_descriptors(analysis, 0.25, 0.35, "context", description=description)).values()
    assert _state(names, states, values, "context:res4:transients")[0] == PRESENT
    names, values, states, *_ = vars(interval_descriptors(analysis, 0.05, 0.2, "context", description=description)).values()
    assert _state(names, states, values, "context:res4:transients")[0] == ABSENT
    item = surface_descriptors(analysis.resolutions[0], np.arange(0), tracks=[], transients=[])
    assert np.all(item.states == UNMEASURABLE)


# ------------------------------------------------------------------------------------------ context corpus

LABELS = {"a": 500.0, "e": 900.0, "s": 2500.0, "m": 250.0}


def _corpus(tmp_path, *, speakers=4, words=6, seed=0, tamper=None, shift=None, splits=None):
    """Synthetic sources: each a sequence of labelled tones (label frequency, speaker gain); segments cut
    exactly from the sources; segments_info like the real corpus."""
    rng = np.random.default_rng(seed)
    root = tmp_path / "corpus"
    (root / "wav").mkdir(parents=True)
    info = ["file|source|word|word_index|phone_index|xpf|prev|next|start_sec|end_sec|duration_ms|transcript"]
    text = ["file|speaker|phoneme|emotion|condition|split"]
    index = 0
    for speaker in range(speakers):
        source = f"rec{speaker}.wav"
        folder = root / "_work" / "corpus" / f"s{speaker}"
        folder.mkdir(parents=True)
        gain = 0.1 + 0.05 * speaker
        sequence = [str(rng.choice(list(LABELS))) for _ in range(words)]
        durations = rng.integers(30, 160, size=words) / 1000
        pieces, position, rows = [np.zeros(int(0.1 * RATE))], int(0.1 * RATE), []
        for label, duration in zip(sequence, durations):
            n = int(duration * RATE)
            t = np.arange(n) / RATE
            pieces.append(gain * np.cos(2 * np.pi * LABELS[label] * t) + 0.002 * rng.standard_normal(n))
            rows.append((label, position, position + n))
            position += n
        pieces.append(np.zeros(int(0.1 * RATE)))
        signal = np.concatenate(pieces)
        pcm = np.round(signal * 32767).astype(np.int16)
        wavfile.write(folder / source, RATE, pcm)
        for k, (label, start, stop) in enumerate(rows):
            index += 1
            name = f"{index}.wav"
            piece = pcm[start:stop].copy()
            if tamper == index:
                piece[len(piece) // 2] += 1000
            wavfile.write(root / "wav" / name, RATE, piece)
            declared = start + (shift if shift and k == 0 else 0)
            prev = rows[k - 1][0] if k else ""
            nxt = rows[k + 1][0] if k + 1 < len(rows) else ""
            info.append(f"{name}|{source}|w|0|{k}|{label}|{prev}|{nxt}|{declared / RATE:.6f}|{stop / RATE:.6f}|"
                        f"{(stop - start) / RATE * 1000:.1f}|t")
            split = (splits or {}).get(index, "")
            text.append(f"{name}|speaker{speaker}|{label}|||{split}")
    (root / "segments_info.csv").write_text("\n".join(info) + "\n", encoding="utf-8")
    (root / "transcript.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    return root


def test_load_context_verifies_every_position(tmp_path):
    from phonolab.context import load_context

    corpus = load_context(_corpus(tmp_path))
    assert corpus.report["verification"] == {"exact": 24} and not corpus.report["excluded"]
    assert corpus.report["units_per_source_max"] == 1


def test_load_context_searches_moved_and_excludes_altered_segments(tmp_path):
    from phonolab.context import load_context

    corpus = load_context(_corpus(tmp_path, tamper=3, shift=37))
    assert corpus.report["excluded"] == {"not_found_in_source": 1}
    assert corpus.report["verification"]["searched"] == 4         # the first segment of each source
    assert all(segment.file != "3.wav" for segment in corpus.segments)


def test_source_in_two_partitions_is_refused(tmp_path):
    from phonolab.context import ContextLeakError, load_context

    with pytest.raises(Exception) as error:
        load_context(_corpus(tmp_path, splits={1: "train", 2: "test"}))
    # the dataset loader itself refuses the conflicting split, or the context loader does
    assert isinstance(error.value, ContextLeakError) or "split" in str(error.value).lower()


def test_measure_context_modes_cache_and_test_guard(tmp_path, monkeypatch):
    from phonolab import context as module

    corpus = module.load_context(_corpus(tmp_path))
    config = MeasureConfig(resolutions_s=(0.004, 0.016, 0.064))
    splits = tuple(sorted({segment.split for segment in corpus.segments} - {"test"}))
    table = module.measure_context(corpus, tmp_path / "cache", config=config, splits=splits)
    assert len(table.meta) == sum(1 for segment in corpus.segments if segment.split in splits)
    assert all(not any(key in name.split(":")[-1] for key in ("prev", "next", "speaker")) for name in table.names)
    durations = np.asarray([item["duration_s"] for item in table.meta])
    state = table.column("internal:res64:energy_db")[1]
    assert np.all(state[np.round(durations * RATE) < 1025] == UNMEASURABLE)     # window + lag sample
    assert np.all(table.column("context:res64:energy_db")[1] == PRESENT)
    # isolated: the 4 ms window inside a tone measures the tone in every mode
    iso, ctx = table.column("isolated:res16:centroid_hz")[0], table.column("context:res16:centroid_hz")[0]
    labels = np.asarray([LABELS[item["label"]] for item in table.meta])
    assert np.median(np.abs(ctx - labels)) < 60
    assert np.isfinite(iso).all()
    # RESUME: everything comes from the cache
    monkeypatch.setattr(module, "_measure_source", lambda task: (_ for _ in ()).throw(AssertionError("recomputed")))
    again = module.measure_context(corpus, tmp_path / "cache", config=config, splits=splits)
    assert np.array_equal(again.values, table.values, equal_nan=True)
    with pytest.raises(module.ContextError):
        module.measure_context(corpus, tmp_path / "cache", config=config, splits=("train", "test"))
    report = module.compare_modes(again, splits=splits)
    assert report["coverage"]["res64:energy_db"]["internal"]["unmeasurable"] > 0
    assert report["coverage"]["res64:energy_db"]["context"]["unmeasurable"] == 0


def _table(rng, n=600, dependent=True):
    from phonolab.context import ContextTable

    labels = rng.choice(["a", "e", "s"], n)
    prev = rng.choice(["p", "t", "k"], n)
    nxt = rng.choice(["p", "t", "k"], n)
    base = np.asarray([{"a": 1.0, "e": 2.0, "s": 3.0}[label] for label in labels])
    shift = np.asarray([{"p": 0.0, "t": 0.4, "k": 0.8}[item] for item in prev])
    names = ["context:res16:depends", "internal:res16:invariant"]
    values = np.stack([base + (shift if dependent else 0) + 0.1 * rng.standard_normal(n),
                       base + 0.1 * rng.standard_normal(n)], axis=1)
    states = np.full(values.shape, PRESENT, dtype=np.int8)
    meta = [{"label": str(a), "prev": str(b), "next": str(c), "split": "train", "source": f"r{i % 20}"}
            for i, (a, b, c) in enumerate(zip(labels, prev, nxt))]
    return ContextTable(names, values, states, meta)


def test_context_dependence_finds_neighbour_effects_without_using_them_as_inputs():
    from phonolab.context import ContextError, context_dependence

    table = _table(np.random.default_rng(0))
    result = context_dependence(table, bootstrap=99, effect_bootstrap=0, min_clusters=12,
                                formulas={"difference": lambda view: view["context:res16:depends"] - view["internal:res16:invariant"]})
    summary = result["by_descriptor"]
    assert summary["context:res16:depends"]["fraction_dependent"] > 0.3          # prev side for every label
    assert summary["internal:res16:invariant"]["dependent"] == 0
    assert summary["formula:difference"]["fraction_dependent"] > 0.3
    prev_tests = [test for test in result["tests"] if test["descriptor"] == "context:res16:depends" and test["side"] == "prev"]
    assert all(test["verdict"] == "DEPENDENT" for test in prev_tests)
    with pytest.raises(ContextError):
        context_dependence(table, splits=("test",))
    # a formula cannot reach the neighbours or the identity of the recording
    with pytest.raises(KeyError):
        context_dependence(table, formulas={"cheat": lambda view: view["prev"]}, bootstrap=9)


def test_forbidden_inputs_are_refused():
    from phonolab.context import ContextError, FeatureView, check_inputs

    check_inputs(["internal:res16:centroid_hz", "context:x4-8:peak_persistence"])
    for bad in ("speaker_gain", "context:res16:prev_centroid", "source_id", "split_flag", "next_label"):
        with pytest.raises(ContextError):
            check_inputs([bad])
    with pytest.raises(ContextError):
        FeatureView(["speaker_mean"], np.zeros(1), np.ones(1, dtype=np.int8))


def test_parameter_exploration_uses_train_only(tmp_path):
    from phonolab.context import ContextError, explore_parameters, load_context

    corpus = load_context(_corpus(tmp_path))
    configs = {"blackman-harris": MeasureConfig(resolutions_s=(0.004, 0.032)),
               "nuttall-240": MeasureConfig(window="nuttall", resolutions_s=(0.008, 0.24))}
    splits = tuple(sorted({segment.split for segment in corpus.segments} - {"test", "val"}))
    rows = explore_parameters(corpus, tmp_path / "cache", configs, splits=splits, max_sources=2)
    assert {row["config"] for row in rows} == set(configs)
    long = [row for row in rows if row["descriptor"] == "internal:res240:energy_db"]
    assert long and long[0]["unmeasurable"] == 1.0                              # no segment lasts 240 ms
    assert [row for row in rows if row["descriptor"] == "context:res240:energy_db"][0]["present"] == 1.0
    with pytest.raises(ContextError):
        explore_parameters(corpus, tmp_path / "cache", configs, splits=("test",))


def test_context_cli(tmp_path, capsys):
    import json

    from phonolab.cli import main

    root = _corpus(tmp_path)
    table = tmp_path / "table.npz"
    assert main(["context", "--dataset", str(root), "--cache", str(tmp_path / "cache"), "--output", str(table),
                 "--config", '{"resolutions_s": [0.004, 0.016]}', "--split", "train", "--mode", "internal",
                 "--mode", "context"]) == 0
    printed = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert printed["segments"] > 0 and printed["load"]["verification"]["exact"] == 24
    assert main(["context-report", "--table", str(table), "--output", str(tmp_path / "r.json"),
                 "--match", "energy_db", "--permutations", "19", "--min-group", "2"]) == 0
    report = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert "coverage" in report["modes"] and "by_mode" in report["context"]
    refused = (["context-report", "--table", str(table), "--output", str(tmp_path / "t.json"), "--split", "test"],
               ["context", "--dataset", str(root), "--cache", str(tmp_path / "cache"), "--output", str(table),
                "--split", "test"],
               ["context-explore", "--dataset", str(root), "--cache", str(tmp_path / "cache"),
                "--output", str(tmp_path / "e.json"), "--configs", '{"relaxed": {"snr_db": 5}}'])
    for arguments in refused:
        with pytest.raises(SystemExit) as exit_info:
            main(arguments)
        assert exit_info.value.code != 0


def test_mapping_file_with_bom(tmp_path):
    from phonolab.textmap import parse_mapping

    path = tmp_path / "config.json"
    path.write_bytes(b"\xef\xbb\xbf" + '{"alignment": "causal", "window": "nuttall"}'.encode())
    assert parse_mapping(f"@{path}") == {"alignment": "causal", "window": "nuttall"}
