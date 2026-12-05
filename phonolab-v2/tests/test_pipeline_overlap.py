"""Pipelined execution: prefetching, double buffering, CUDA streams and pinned memory.

The CUDA tests use ``fake_cuda``: copies and FFTs run only when the code
waits for their events, so a missing or misplaced synchronization yields
wrong coefficients. They verify the logic, not a device.
"""

import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import fake_cuda  # noqa: E402

from phonolab import pipeline  # noqa: E402
from phonolab.fourier import SpectralEngine, WindowSpec  # noqa: E402
from phonolab.hardware import retry_batches  # noqa: E402
from phonolab.pipeline import Prefetcher, StreamedRFFT, event_done, pipelined_batches  # noqa: E402


def test_prefetcher_keeps_order_works_ahead_and_raises_in_place():
    started = []

    def work(item):
        started.append(item)
        if item == 4:
            raise ValueError("bad item 4")
        time.sleep(0.01)
        return item * item

    iterator = iter(Prefetcher(work, range(7), depth=2))
    assert next(iterator) == 0
    time.sleep(0.05)
    assert 1 in started  # the next item was produced while the consumer held item 0
    assert [next(iterator) for _ in range(3)] == [1, 4, 9]
    with pytest.raises(ValueError, match="bad item 4"):
        next(iterator)
    assert max(started) <= 6


def test_prefetcher_closed_early_stops_producing():
    produced = []
    lock = threading.Lock()

    def work(item):
        with lock:
            produced.append(item)
        return item

    for value in Prefetcher(work, range(1000), depth=2):
        if value == 3:
            break
    time.sleep(0.05)
    assert len(produced) <= 6


def test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop():
    def compute(start, stop):
        if stop - start > 5:
            raise MemoryError("simulated")
        return list(range(start, stop))

    sequential, pipelined, launched = [], [], []
    retries = retry_batches(23, 32, compute, lambda start, stop, rows: sequential.extend(rows))
    drained = []
    pipelined_retries = pipelined_batches(
        23, 32, lambda start, stop: (start, stop),
        lambda start, stop, prepared: launched.append(prepared) or compute(*prepared),
        lambda token: token, lambda start, stop, rows: pipelined.extend(rows), drain=lambda: drained.append(1))
    assert pipelined == sequential == list(range(23))
    assert pipelined_retries == retries and drained
    # Without failures the ranges are exactly the sequential ones.
    ranges = []
    pipelined_batches(10, 4, lambda a, b: (a, b), lambda a, b, p: p, lambda t: t, lambda a, b, v: ranges.append(v))
    assert ranges == [(0, 4), (4, 8), (8, 10)]
    with pytest.raises(MemoryError):
        pipelined_batches(3, 1, lambda a, b: None, lambda a, b, p: compute(0, 9), lambda t: t, lambda *a: None)


def _samples():
    rng = np.random.default_rng(4)
    return rng.standard_normal((6000, 2))


def _engine(monkeypatch, cupy, mode, device="cuda", gpu_count=None, batch_rows=37):
    monkeypatch.setitem(sys.modules, "cupy", cupy)
    return SpectralEngine(device, cache_bytes=0, pipeline=mode, gpu_count=gpu_count, batch_rows=batch_rows)


@pytest.mark.parametrize("precision", ["float64", "float32"])
def test_cuda_streamed_fft_equals_the_sequential_and_cpu_results(monkeypatch, precision):
    samples, spec = _samples(), WindowSpec(128, 1, "hann", alignment="causal")
    anchors = np.arange(0, 6000, 7)
    cpu = SpectralEngine("cpu", cache_bytes=0, precision=precision, pipeline="off").at(samples, 16000, spec, anchors)
    results = {}
    for mode in ("off", "auto"):
        cupy = fake_cuda.make()
        monkeypatch.setitem(sys.modules, "cupy", cupy)
        engine = SpectralEngine("cuda", cache_bytes=0, precision=precision, pipeline=mode, batch_rows=37)
        results[mode] = engine.at(samples, 16000, spec, anchors).coefficients
        if mode == "auto":
            assert engine.stats["pipelined_batches"] == engine.stats["stream_launches"] > 2
            assert engine.stats["pinned_upload_bytes"] > 0 and cupy.state["pinned_bytes"] > 0
    np.testing.assert_array_equal(results["auto"], results["off"])
    np.testing.assert_array_equal(results["auto"], cpu.coefficients)


def test_cuda_streamed_fft_is_correct_only_because_it_waits(monkeypatch):
    """With an event that never waits, results are read before the device wrote them: detected."""
    class Lazy(fake_cuda.Event):
        def synchronize(self):
            pass

        @property
        def done(self):
            return True

    cupy = fake_cuda.make()
    cupy.cuda.Event = Lazy
    samples, spec = _samples(), WindowSpec(128, 1, "hann", alignment="causal")
    anchors = np.arange(0, 6000, 7)
    engine = _engine(monkeypatch, cupy, "auto")
    broken = engine.at(samples, 16000, spec, anchors).coefficients
    expected = SpectralEngine("cpu", cache_bytes=0).at(samples, 16000, spec, anchors).coefficients
    assert not np.array_equal(broken, expected)


def test_two_devices_alternate_batches_with_identical_results(monkeypatch):
    samples, spec = _samples(), WindowSpec(64, 1, "hann", alignment="causal")
    anchors = np.arange(0, 6000, 5)
    cupy = fake_cuda.make(device_count=2)
    engine = _engine(monkeypatch, cupy, "auto", gpu_count=2)
    overlap = engine.backend.overlap()
    assert overlap.depth == 4 and [member.device_id for member in overlap.members] == [0, 1]
    values = engine.at(samples, 16000, spec, anchors).coefficients
    expected = SpectralEngine("cpu", cache_bytes=0).at(samples, 16000, spec, anchors).coefficients
    np.testing.assert_array_equal(values, expected)


def test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row(monkeypatch):
    samples, spec = _samples(), WindowSpec(128, 1, "hann", alignment="causal")
    anchors = np.arange(0, 6000, 7)
    cupy = fake_cuda.make(fail_rows=10)
    engine = _engine(monkeypatch, cupy, "auto")
    values = engine.at(samples, 16000, spec, anchors).coefficients
    expected = SpectralEngine("cpu", cache_bytes=0).at(samples, 16000, spec, anchors).coefficients
    np.testing.assert_array_equal(values, expected)
    assert engine.stats["oom_retries"] > 0 and max(cupy.state["launched_rows"][-3:]) <= 10


def test_a_slot_is_rewritten_only_after_its_copy_completed():
    cupy = fake_cuda.make()
    streamed = StreamedRFFT(cupy, 0)
    first = np.ones((3, 8, 1))
    token = streamed.launch(first)
    # Nothing ran yet: launch returned without waiting for the copies (no blocking download),
    # and the host buffer of slot 0 still holds the frames to copy.
    assert token[0].done is False and event_done(token[0]) is False
    streamed.launch(np.zeros((3, 8, 1)))
    third = streamed.launch(np.full((3, 8, 1), 2.0))  # reuses slot 0: must wait for the first copy
    assert streamed.stats["stream_slot_waits"] == 1
    assert streamed.stats["async_downloads"] == 3 and "blocking_downloads" not in streamed.stats
    # Had the slot been rewritten without waiting, the first copy would have read 2.0 (DC 16).
    np.testing.assert_array_equal(streamed.finish(token)[:, 0, 0], np.full(3, 8.0))
    np.testing.assert_array_equal(streamed.finish(third)[:, 0, 0], np.full(3, 16.0))


def test_event_completion_is_read_through_both_event_apis():
    """CuPy events have only ``done``; PyTorch events only ``query()`` (M1000M regression)."""
    cupy_event, torch_event = fake_cuda.Event(), fake_cuda.TorchEvent()
    assert not hasattr(cupy_event, "query")
    stream = fake_cuda.Stream()
    for event in (cupy_event, torch_event):
        stream.enqueue(lambda: None)
        event.record(stream)
        assert event_done(event) is False
        event.synchronize()
        assert event_done(event) is True
    with pytest.raises(TypeError, match="neither"):
        event_done(object())


def test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download(monkeypatch):
    samples, spec = _samples(), WindowSpec(128, 1, "hann", alignment="causal")
    anchors = np.arange(0, 6000, 7)
    expected = SpectralEngine("cpu", cache_bytes=0).at(samples, 16000, spec, anchors).coefficients
    cupy = fake_cuda.make(legacy_get=True)
    engine = _engine(monkeypatch, cupy, "auto")
    np.testing.assert_array_equal(engine.at(samples, 16000, spec, anchors).coefficients, expected)
    assert engine.stats["blocking_downloads"] == engine.stats["stream_launches"] > 2
    assert "async_downloads" not in engine.stats
    # A TypeError unrelated to the argument is not swallowed.
    streamed = StreamedRFFT(fake_cuda.make(), 0)

    class Broken(fake_cuda.ndarray):
        def get(self, *args, **kwargs):
            raise TypeError("unsupported dtype")

    with pytest.raises(TypeError, match="unsupported dtype"):
        from phonolab.pipeline import async_download
        async_download(Broken(np.zeros(2)), None, np.zeros(2), streamed._download)


def test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged(tmp_path):
    samples, spec = _samples(), WindowSpec(256, 1, "hann", alignment="causal")
    anchors = np.arange(0, 6000, 3)
    off = SpectralEngine("cpu", cache_bytes=0, pipeline="off").at(samples, 16000, spec, anchors).coefficients
    auto_engine = SpectralEngine("cpu", cache_bytes=0, pipeline="auto")
    auto = auto_engine.at(samples, 16000, spec, anchors).coefficients
    np.testing.assert_array_equal(off, auto)
    if auto_engine.backend.overlap() is not None:
        assert auto_engine.stats["pipelined_batches"] > 1


@pytest.mark.parametrize("mode", ["formula", "joint"])
def test_research_results_do_not_depend_on_the_pipeline(tmp_path, mode):
    from phonolab import cli
    from phonolab.state import Journal
    import json

    corpus = tmp_path / "corpus"
    assert cli.main(["synth", "--output", str(corpus), "--speakers", "8", "--repeats", "1", "--sample-rate", "8000"]) == 0
    if mode == "joint":
        extra = ["--training-mode", "joint", "--windows", "32", "--flows", "fast", "--properties", "complex",
                 "--histories", "2", "--full-spectra-only", "--operators", "abs,abslog,mean", "--depth", "1",
                 "--experiments", "6", "--batch-size", "6", "--joint", json.dumps({"steps": 3, "gradient_check": False})]
    else:
        extra = ["--windows", "32", "--properties", "amplitude,phase", "--flows", "fast", "--depth", "1",
                 "--experiments", "12", "--batch-size", "6"]
    outcomes = {}
    try:
        for overlap in ("off", "auto"):
            results = tmp_path / overlap
            assert cli.main(["discover", "--dataset", str(corpus), "--results", str(results), "--device", "cpu",
                             "--overlap", overlap, *extra, "--quiet"]) == 0
            with Journal(results / "research.sqlite3") as journal:
                trials = list(journal.trials())
                profile = journal.get("profile_last_run")
            outcomes[overlap] = [(item["finite_index"], item["status"], item.get("score"),
                                  (item.get("optimizer") or {}).get("loss")) for item in trials]
            assert profile["pipeline"]["mode"] == overlap
            assert (profile["pipeline"]["prefetched_records"] > 0) == (overlap == "auto")
    finally:
        pipeline.set_mode("auto")
    assert outcomes["auto"] == outcomes["off"]
    # The comparison covers scored formulas (and fitted losses in joint mode), not only rejections.
    assert any(score is not None for _, _, score, _ in outcomes["auto"])
    if mode == "joint":
        assert any(loss is not None for _, _, _, loss in outcomes["auto"])


def test_doctor_measures_the_pipeline_on_a_simulated_device(monkeypatch):
    from phonolab import doctor

    monkeypatch.setitem(sys.modules, "cupy", fake_cuda.make())
    result = doctor._fft_pipeline("cuda", seconds_of_audio=1, repeats=1)
    assert result["identical"] and result["pipelined_batches"] > 1 and result["passed"]
    assert result["async_downloads"] > 0 and result["blocking_downloads"] == 0
