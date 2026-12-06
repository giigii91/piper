"""Remedierile etapei C: cauzalitate propagată, RESUME cu metadate, streaming cu memorie limitată."""

from __future__ import annotations

import sqlite3

import numpy as np
import pytest

from phonolab.causal import StreamAnalyzer, assemble, available_before, compare_descriptions
from phonolab.measurement import TRUNCATED, MeasureConfig, analyze
from phonolab.tracking import describe

RATE = 16000
CAUSAL = MeasureConfig(alignment="causal")
SMALL = MeasureConfig(alignment="causal", resolutions_s=(0.004, 0.008, 0.016))


def _signal(seconds: float, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * RATE)) / RATE
    f0 = 300 + 80 * np.sin(2 * np.pi * 0.5 * t)
    x = 0.3 * np.cos(2 * np.pi * np.cumsum(f0) / RATE) + 0.15 * np.cos(2 * np.pi * np.cumsum(3.1 * f0) / RATE)
    x *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.9 * t) ** 2
    x += 0.004 * rng.standard_normal(len(t))
    x[::int(0.7 * RATE)] += 0.4
    return x


def _run_stream(x, config, history, chunks=(1, 900), seed=0, starts=None):
    rng = np.random.default_rng(seed)
    stream = StreamAnalyzer(RATE, config, history=history)
    records, position = [], 0
    while position < len(x):
        size = int(rng.integers(*chunks))
        stream.push(x[position:position + size])
        position += size
        records += stream.drain()
    stream.finish()
    records += stream.drain()
    return stream, records


# ----------------------------------------------------------------------------------------- causality

def test_describe_follows_the_alignment():
    x = _signal(0.4)
    causal = describe(analyze(x, RATE, CAUSAL))
    assert causal["causal"] is True
    assert any(track["clean_points"] for result in causal["resolutions"] for track in result["tracks"])
    for result in causal["resolutions"]:
        for track in result["tracks"]:
            # nothing is available before the newest sample of its own frame
            arrays = track["arrays"]
            assert np.all(arrays["available_s"] >= arrays["frame_time"] - 1e-12)
    with pytest.raises(ValueError):
        describe(analyze(x, RATE, CAUSAL), causal=False)     # no centred (future) fits on a causal analysis
    with pytest.raises(ValueError):
        describe(analyze(x, RATE, MeasureConfig()), causal=True)


def test_causal_cross_resolution_alignment_uses_window_centres():
    """A short and a long causal window ending at the same sample describe different instants; the
    UNRESOLVED evidence must be looked up at the same window centre."""
    from phonolab.tracking import centre_shift

    specs = CAUSAL.specs(RATE)
    shifts = [centre_shift(spec) for spec in specs]
    assert shifts[0] != shifts[-1]
    assert all(shift == -(spec.size // 2 - 1) for shift, spec in zip(shifts, specs))
    centred = MeasureConfig().specs(RATE)
    assert all(centre_shift(spec) == 0 for spec in centred)


def test_stationary_tone_is_not_nonstationary_in_causal_mode():
    """Regression: the reassigned time of causal frames was shifted twice (every causal peak flagged)."""
    t = np.arange(int(0.3 * RATE)) / RATE
    analysis = analyze(0.4 * np.cos(2 * np.pi * 1000 * t), RATE, CAUSAL)
    for resolution in analysis.resolutions:
        peaks = resolution.peaks()
        interior = (peaks.flags & TRUNCATED) == 0
        assert np.mean(peaks.flags[interior] == 0) > 0.95, resolution.spec.size
        # the reassigned time at the tone bin sits at the window centre, not twice shifted
        tone = int(round(1000 / resolution.bin_hz))
        frames = np.flatnonzero(resolution.starts >= resolution.record_start + 1)
        frames = frames[resolution.starts[frames] + resolution.spec.size <= resolution.length]
        shift = resolution.time_shift[frames, tone]
        assert np.max(np.abs(shift - resolution.centre_offset)) < 0.05 * resolution.spec.size / RATE


def test_causal_descriptors_regenerate_exactly(tmp_path):
    from phonolab.dataset import load_dataset, make_synthetic_dataset
    from phonolab.measure_run import load_measurement, measure_dataset

    root = make_synthetic_dataset(tmp_path / "data", speakers=3, repeats=1)
    report = measure_dataset(root, tmp_path / "m", config=CAUSAL, limit=2)
    assert report["causal"] is True and report["measured_now"] == 2
    record = load_dataset(root).records[0]
    audio = record.load()
    fresh = describe(analyze(np.asarray(audio.samples, dtype=np.float64), audio.sample_rate, CAUSAL))
    stored = load_measurement(tmp_path / "m", record.id)
    compared = 0
    for a, b in zip(fresh["resolutions"], stored["resolutions"]):
        assert len(a["tracks"]) == len(b["tracks"])
        for track_a, track_b in zip(a["tracks"], b["tracks"]):
            for key in ("slope_hz_per_s", "slope_se", "curvature_hz_per_s2", "curvature_se"):
                assert np.array_equal(track_a["frequency"][key], track_b["frequency"][key], equal_nan=True), key
            for key in ("slope_db_per_s", "curvature_db_per_s2"):
                assert np.array_equal(track_a["amplitude"][key], track_b["amplitude"][key], equal_nan=True), key
            assert np.array_equal(track_a["phase_deviation"], track_b["phase_deviation"], equal_nan=True)
            assert np.array_equal(track_a["arrays"]["available_s"], track_b["arrays"]["available_s"])
            compared += int(np.isfinite(track_a["frequency"]["slope_hz_per_s"]).sum())
    assert compared > 0


def test_prefix_on_every_quantity():
    x = _signal(0.6, 1)
    y = x.copy()
    cut = int(0.35 * RATE)
    y[cut:] = _signal(0.6, 9)[cut:]
    a = available_before(describe(analyze(x, RATE, CAUSAL)), cut / RATE)
    b = available_before(describe(analyze(y, RATE, CAUSAL)), cut / RATE)
    comparison = compare_descriptions(a, b)
    assert comparison["identical_structure"], comparison["mismatches"][:5]
    assert comparison["max_abs_difference"] == 0.0
    points = sum(len(track["arrays"]["frame"]) for result in a["resolutions"] for track in result["tracks"].values())
    assert points > 200
    # and the results after the difference do differ (the test is not vacuous)
    later_a = describe(analyze(x, RATE, CAUSAL))
    later_b = describe(analyze(y, RATE, CAUSAL))
    assert not compare_descriptions(later_a, later_b)["identical_structure"] or \
        compare_descriptions(later_a, later_b)["max_abs_difference"] > 0


# ----------------------------------------------------------------------------------------- bounded streaming

def test_bounded_stream_equals_offline_and_full_history():
    x = _signal(0.8, 2)
    offline = describe(analyze(x, RATE, CAUSAL))
    full, _ = _run_stream(x, CAUSAL, "full", seed=3)
    bounded, records = _run_stream(x, CAUSAL, "bounded", seed=4)
    for described in (full.describe(), assemble(records, bounded.causal)):
        comparison = compare_descriptions(offline, described)
        assert comparison["identical_structure"], comparison["mismatches"][:5]
        assert comparison["max_abs_difference"] < 1e-9
    with pytest.raises(ValueError):
        bounded.describe()


def test_long_stream_memory_is_bounded():
    """20 s pushed in blocks: what the bounded analyzer retains does not grow with the stream."""
    x = _signal(20.0, 5)
    stream = StreamAnalyzer(RATE, SMALL, history="bounded")
    sizes, emitted = [], 0
    for start in range(0, len(x), 1600):
        stream.push(x[start:start + 1600])
        emitted += len(stream.drain())
        retained = stream.retained()
        sizes.append(retained["buffer_samples"] + sum(sum(value for key, value in row.items())
                                                       for row in retained["resolutions"]))
    stream.finish()
    emitted += len(stream.drain())
    assert emitted > 1000
    early, late = max(sizes[10:40]), max(sizes[-40:])
    assert late <= 1.5 * early + 200, (early, late)
    assert retained["history_records"] == 0


def test_lost_block_restarts_without_interpolation():
    """A lost block (start_sample jumps ahead): the first segment is completed with the audio received,
    the second equals the offline analysis of the audio after the gap (absolute times)."""
    x = _signal(0.9, 6)
    gap_start, gap_end = int(0.4 * RATE), int(0.5 * RATE)
    stream = StreamAnalyzer(RATE, SMALL, history="full")
    first = stream.causal
    for start in range(0, gap_start, 700):
        stream.push(x[start:min(start + 700, gap_start)])
    stream.push(x[gap_end:gap_end + 500], start_sample=gap_end)
    for start in range(gap_end + 500, len(x), 700):
        stream.push(x[start:start + 700])
    stream.finish()
    assert first.finished and stream.causal is not first
    head = first.describe()
    tail = stream.describe()
    offline_head = describe(analyze(x[:gap_start], RATE, SMALL))
    assert compare_descriptions(offline_head, head)["max_abs_difference"] < 1e-9
    offline_tail = describe(analyze(x[gap_end:], RATE, SMALL))
    shift = gap_end / RATE
    for a, b in zip(offline_tail["resolutions"], tail["resolutions"]):
        assert len(a["tracks"]) == len(b["tracks"]) > 0
        for track_a, track_b in zip(a["tracks"], b["tracks"]):
            assert np.allclose(track_a["arrays"]["frame_time"] + shift, track_b["arrays"]["frame_time"], atol=1e-12)
            assert np.allclose(track_a["arrays"]["frequency"], track_b["arrays"]["frequency"], atol=1e-9)
            assert np.array_equal(track_a["arrays"]["flags"], track_b["arrays"]["flags"])
    # no frame of the new segment uses audio from before the gap: the first windows are TRUNCATED
    peaks = stream.all_peaks(2)
    early = peaks.frame_time < shift + SMALL.resolutions_s[2] - 1e-9
    assert early.any() and np.all((peaks.flags[early] & TRUNCATED) != 0)
    with pytest.raises(ValueError):
        stream.push(x[:10], start_sample=0)     # audio in the past


def test_explicit_restart_and_discontinuity():
    """A waveform discontinuity does not break the analysis (flagged frames, equal to offline); an
    explicit restart behaves like a new stream at the same absolute times."""
    x = _signal(0.6, 7)
    x[int(0.3 * RATE):] += 0.3          # step in the waveform
    offline = describe(analyze(x, RATE, SMALL))
    stream, records = _run_stream(x, SMALL, "bounded", seed=8)
    assert compare_descriptions(offline, assemble(records, stream.causal))["max_abs_difference"] < 1e-9
    restarted = StreamAnalyzer(RATE, SMALL)
    restarted.push(x[:4800])
    restarted.restart()
    restarted.push(x[4800:])
    restarted.finish()
    tail = restarted.describe()
    alone = describe(analyze(x[4800:], RATE, SMALL))
    for a, b in zip(alone["resolutions"], tail["resolutions"]):
        assert [len(track["arrays"]["frame"]) for track in a["tracks"]] == [len(track["arrays"]["frame"]) for track in b["tracks"]]


# ----------------------------------------------------------------------------------------- RESUME

def _rewrite(root, change, drop_last=False):
    """Edit transcript.txt and keep the detail CSV consistent (same files, same shared fields)."""
    import csv

    path = root / "transcript.txt"
    lines = path.read_text(encoding="utf-8").splitlines()
    header = lines[0].split("|")
    rows = [dict(zip(header, line.split("|"))) for line in lines[1:]]
    for row in rows:
        change(row)
    if drop_last:
        rows = rows[:-1]
    path.write_text("\n".join(["|".join(header)] + ["|".join(row[key] for key in header) for row in rows]) + "\n",
                    encoding="utf-8")
    details = root / "transcript.csv"
    with details.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fields, detail_rows = reader.fieldnames, {row["file"]: row for row in reader}
    with details.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            detail = detail_rows[row["file"]]
            detail.update({key: row[key] for key in fields if key in row})
            writer.writerow(detail)
    return rows


def test_resume_updates_metadata_without_recomputing(tmp_path):
    from phonolab.dataset import make_synthetic_dataset
    from phonolab.measure_run import DATABASE, measure_dataset, stored_metadata

    root = make_synthetic_dataset(tmp_path / "data", speakers=5, repeats=1)
    results = tmp_path / "m"
    first = measure_dataset(root, results, config=SMALL.__class__(resolutions_s=(0.008,)), limit=6)
    assert first["measured_now"] == 6 and first["partition_integrity"]["clean"]
    with sqlite3.connect(results / DATABASE) as connection:
        payload_before = dict(connection.execute("SELECT id, payload FROM records").fetchall())
    # change labels, conditions and the speaker of one file: the audio is identical
    _rewrite(root, lambda row: row.update(condition="relabelled", phoneme=row["phoneme"] + "x" if row["file"] == "1.wav" else row["phoneme"]))
    second = measure_dataset(root, results, config=SMALL.__class__(resolutions_s=(0.008,)), limit=6)
    assert second["measured_now"] == 0 and second["resumed_skipped"] == 6
    assert second["metadata_updated"] == 6
    assert second["metadata_updated_fields"]["condition"] == 6 and second["metadata_updated_fields"]["labels"] == 1
    metadata = stored_metadata(results)
    assert all(item["condition"] == "relabelled" for item in metadata.values())
    with sqlite3.connect(results / DATABASE) as connection:
        assert dict(connection.execute("SELECT id, payload FROM records").fetchall()) == payload_before
        labels = dict(connection.execute("SELECT id, label FROM records").fetchall())
    assert any(label.endswith("x") for label in labels.values())


def test_resume_follows_partition_changes_and_removes_stale_rows(tmp_path):
    from phonolab.dataset import make_synthetic_dataset
    from phonolab.measure_run import DATABASE, measure_dataset

    root = make_synthetic_dataset(tmp_path / "data", speakers=5, repeats=1)
    results = tmp_path / "m"
    config = MeasureConfig(resolutions_s=(0.008,))
    measure_dataset(root, results, config=config)
    with sqlite3.connect(results / DATABASE) as connection:
        before = dict(connection.execute("SELECT id, split FROM records").fetchall())
    # one speaker moves to another partition, one file disappears from the corpus
    moved = {"synthetic-0-000": "test"}
    rows = _rewrite(root, lambda row: row.update(split=moved.get(row["speaker"], row["split"])), drop_last=True)
    kept = {row["file"] for row in rows}
    report = measure_dataset(root, results, config=config)
    assert report["removed_records_no_longer_in_dataset"] == 1 and report["measured_now"] == 0
    with sqlite3.connect(results / DATABASE) as connection:
        after = dict(connection.execute("SELECT id, split FROM records").fetchall())
    assert len(after) == len(before) - 1 and all(key.split("/")[-1] in kept for key in after)
    changed = [key for key in after if after[key] != before[key]]
    assert changed and all(after[key] == "test" for key in changed)
    assert report["partition_integrity"]["clean"]


def test_identical_audio_reuses_the_computation_and_is_reported(tmp_path):
    """Identical PCM under a second id (same speaker, same partition): computed once, reused, and the
    partition audit stays clean. Identical audio across partitions is refused by the loader itself."""
    import shutil

    from phonolab.dataset import DatasetError, make_synthetic_dataset
    from phonolab.measure_run import measure_dataset

    root = make_synthetic_dataset(tmp_path / "data", speakers=5, repeats=1)
    shutil.copy(root / "wav" / "1.wav", root / "wav" / "copy.wav")
    rows = _rewrite(root, lambda row: None)
    copy = dict(rows[0], file="copy.wav")
    _rewrite(root, lambda row: None)
    path = root / "transcript.txt"
    header = path.read_text(encoding="utf-8").splitlines()[0].split("|")
    with path.open("a", encoding="utf-8") as handle:
        handle.write("|".join(copy[key] for key in header) + "\n")
    details = root / "transcript.csv"
    lines = details.read_text(encoding="utf-8").splitlines()
    first = next(line for line in lines[1:] if line.split(",")[0] == rows[0]["file"])
    details.write_text("\n".join(lines + ["copy.wav" + first[len(rows[0]["file"]):]]) + "\n", encoding="utf-8")
    report = measure_dataset(root, tmp_path / "m", config=MeasureConfig(resolutions_s=(0.008,)))
    assert report["reused_identical_audio"] == 1
    assert report["partition_integrity"]["clean"]
    # the same copy declared in another partition is a leak: refused before any measurement
    test_speaker = next(row["speaker"] for row in rows if row["split"] == "test")
    _rewrite(root, lambda row: row.update(speaker=test_speaker, split="test") if row["file"] == "copy.wav" else None)
    with pytest.raises(DatasetError):
        measure_dataset(root, tmp_path / "m2", config=MeasureConfig(resolutions_s=(0.008,)))


def test_partition_integrity_flags_stored_leaks():
    from phonolab.measure_run import partition_integrity

    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE records (id TEXT, pcm_hash TEXT, split TEXT, metadata TEXT)")
    rows = [("a", "h1", "train", '{"speaker": "s1", "speaker_unit": "client_id", "group": "g1"}'),
            ("b", "h1", "test", '{"speaker": "s2", "speaker_unit": "client_id", "group": "g2"}'),
            ("c", "h2", "val", '{"speaker": "s1", "speaker_unit": "client_id", "group": "g3"}')]
    connection.executemany("INSERT INTO records VALUES (?, ?, ?, ?)", rows)
    report = partition_integrity(connection)
    assert report["identical_audio_in_several_partitions"] == 1
    assert report["speaker_units_in_several_partitions"] == 1
    assert report["source_groups_in_several_partitions"] == 0 and not report["clean"]


def test_declared_latency_covers_measured_availability():
    """``available_s`` of every causal point is never later than its frame centre plus the declared latency."""
    from phonolab.tracking import latency_report

    x = _signal(0.5, 11)
    description = describe(analyze(x, RATE, CAUSAL))
    rows = {(row["resolution_samples"], row["quantity"]): row for row in latency_report(CAUSAL, RATE)}
    checked = 0
    for spec, result in zip(CAUSAL.specs(RATE), description["resolutions"]):
        declared = max(rows[(spec.size, quantity)]["future_samples"]
                       for quantity in ("clean_point", "slope_curvature_causal_fit", "phase_deviation_after_gap"))
        for track in result["tracks"]:
            arrays = track["arrays"]
            centre = arrays["frame_time"] - (spec.size - 1 - spec.size // 2) / RATE
            assert np.all(arrays["available_s"] <= centre + declared / RATE + 1e-12)
            checked += len(centre)
    assert checked > 100
