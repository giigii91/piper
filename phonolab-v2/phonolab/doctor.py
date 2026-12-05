"""On-target verification of the CUDA paths (``phonolab doctor``).

The development environment has no GPU, so nothing CUDA-specific can be
measured there. This command runs on the user's machine (for example a
laptop with a Quadro M1000M, Maxwell, compute capability 5.0) and records,
in one JSON file:

* the inventory and the documented profile of every device;
* whether the installed PyTorch and CuPy builds have kernels for the device
  (and the exact reason when they do not);
* numerical parity with the CPU Float64 reference: RFFT in Float64 and
  Float32 (PyTorch and CuPy), an NVRTC-compiled CuPy kernel, the pinned
  double-buffered host->device row store against NumPy indexing (catches the
  staging race fixed in 2.3.0), and a small joint fit CPU vs CUDA in Float64;
* measurements: FP32 and FP64 matrix throughput (the measured FP64/FP32
  ratio), RFFT throughput, pageable and pinned host->device bandwidth, peak
  VRAM, and the precision selected by the hardware profile;
* the complete research path (``discover`` formula and joint with gradient
  verification) on the CPU and on the device: zero software errors, verified
  gradients, optimizer steps run, identical formula statuses (2.6.2).

Every check is independent: a failure is recorded with its error and the
other checks continue. ``passed`` is true only if every executed check passed,
and null when no CUDA check could run.
"""

from __future__ import annotations

import json
import platform
import time
import traceback
from pathlib import Path

import numpy as np
from scipy import fft as scipy_fft

from . import __version__
from .hardware import arch_list_supports, cuda_profile, inventory, toolkit_supports

RFFT_TOLERANCE = {"float64": 1e-12, "float32": 2e-5}


def _check(report, name, function):
    started = time.perf_counter()
    try:
        result = function()
        result.setdefault("passed", True)
    except Exception as error:  # every failure is a finding, never a crash
        result = {"passed": False, "error": f"{type(error).__name__}: {error}",
                  "traceback": traceback.format_exc(limit=4)[-1500:]}
    result["seconds"] = time.perf_counter() - started
    report["checks"][name] = result
    return result


def _relative(actual, expected):
    actual, expected = np.asarray(actual), np.asarray(expected)
    return float(np.max(np.abs(actual - expected)) / max(float(np.max(np.abs(expected))), 1e-300))


def _frames(rows, size, seed=5):
    return np.random.default_rng(seed).standard_normal((rows, size))


def _torch_rfft(torch, device):
    frames = _frames(512, 1024)
    reference = scipy_fft.rfft(frames, axis=1)
    result = {}
    for precision in ("float64", "float32"):
        dtype = getattr(torch, precision)
        values = torch.as_tensor(frames, dtype=dtype, device=device)
        actual = torch.fft.rfft(values, dim=1)
        torch.cuda.synchronize(device)
        error = _relative(actual.cpu().numpy().astype(np.complex128), reference)
        start, stop = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        start.record()
        for _ in range(10):
            torch.fft.rfft(values, dim=1)
        stop.record()
        stop.synchronize()
        seconds = start.elapsed_time(stop) / 1000 / 10
        result[precision] = {"max_relative_error": error, "tolerance": RFFT_TOLERANCE[precision],
                             "passed": error <= RFFT_TOLERANCE[precision],
                             "frames_per_second": 512 / seconds if seconds else None}
    started = time.perf_counter()
    for _ in range(3):
        scipy_fft.rfft(frames, axis=1)
    result["cpu_float64_frames_per_second"] = 3 * 512 / (time.perf_counter() - started)
    result["passed"] = all(item["passed"] for item in result.values() if isinstance(item, dict))
    return result


def _matmul_throughput(torch, device):
    result = {}
    size = 1024
    for precision in ("float32", "float64"):
        dtype = getattr(torch, precision)
        a = torch.randn(size, size, dtype=dtype, device=device)
        b = torch.randn(size, size, dtype=dtype, device=device)
        torch.matmul(a, b)
        torch.cuda.synchronize(device)
        start, stop = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        repeats = 10
        start.record()
        for _ in range(repeats):
            torch.matmul(a, b)
        stop.record()
        stop.synchronize()
        seconds = start.elapsed_time(stop) / 1000 / repeats
        result[precision] = {"gflops": 2 * size ** 3 / seconds / 1e9 if seconds else None}
        expected = a[:64].double().cpu().numpy() @ b.double().cpu().numpy()
        result[precision]["max_relative_error_first_rows"] = _relative(
            torch.matmul(a[:64], b).double().cpu().numpy(), expected)
    if result["float32"]["gflops"] and result["float64"]["gflops"]:
        result["measured_fp64_to_fp32"] = result["float64"]["gflops"] / result["float32"]["gflops"]
    return result


def _bandwidth(torch, device):
    count = 16 * 1024 * 1024 // 4  # 64 MiB of float32
    pageable = torch.empty(count, dtype=torch.float32)
    pinned = torch.empty(count, dtype=torch.float32).pin_memory()
    target = torch.empty(count, dtype=torch.float32, device=device)
    result = {}
    for name, host in (("pageable", pageable), ("pinned", pinned)):
        target.copy_(host, non_blocking=name == "pinned")
        torch.cuda.synchronize(device)
        start = time.perf_counter()
        for _ in range(5):
            target.copy_(host, non_blocking=name == "pinned")
        torch.cuda.synchronize(device)
        seconds = (time.perf_counter() - start) / 5
        result[f"host_to_device_{name}_gb_per_second"] = host.numel() * 4 / seconds / 1e9
    start = time.perf_counter()
    for _ in range(5):
        pinned.copy_(target, non_blocking=True)
    torch.cuda.synchronize(device)
    result["device_to_host_pinned_gb_per_second"] = count * 4 * 5 / (time.perf_counter() - start) / 1e9
    return result


def _row_store(torch, device):
    """Many back-to-back host-resident fetches compared with NumPy indexing (exact)."""
    from .end_to_end import _RowStore

    rng = np.random.default_rng(3)
    arrays = {"spectral": rng.standard_normal((2048, 3, 33)) + 1j * rng.standard_normal((2048, 3, 33)),
              "pcm": rng.standard_normal((2048, 3, 64))}
    stats = {"host_to_device_bytes": 0}
    store = _RowStore(torch, arrays, (device,), "float64", "host", stats)
    mismatches, fetched = 0, []
    for step in range(64):
        indices = np.sort(rng.choice(2048, 256 + 17 * (step % 5), replace=False))
        tensors = {name: store.fetch(name, indices, device) for name in arrays}
        fetched.append((indices, tensors))
    torch.cuda.synchronize(device)
    for indices, tensors in fetched:
        for name, tensor in tensors.items():
            if not np.array_equal(tensor.cpu().numpy(), arrays[name][indices]):
                mismatches += 1
    return {"mode": store.mode, "fetches": 128, "mismatched_fetches": mismatches,
            "staging_waits": stats.get("staging_waits", 0), "passed": mismatches == 0}


def _specimens(seed=12):
    rng = np.random.default_rng(seed)
    length, streams, labels, speakers, records, conditions = 32, [], [], [], [], []
    index = np.arange(length)
    for number, (shift, loudness) in enumerate(((-0.15, 0.65), (0.25, 1.15), (0.05, 0.9))):
        for label, carrier in (("a", 6), ("e", 10)):
            for condition, multiplier in (("clean", 1.0), ("perturbed", 1.65)):
                for repeat in range(2):
                    phase = rng.normal(0.0, 0.1, size=(3, 1)) + repeat * 0.13
                    pcm = (np.sin(2 * np.pi * index * (carrier + shift) / length + phase)
                           + 0.42 * np.sin(2 * np.pi * index * (3 + 0.25 * shift) / length + phase * 0.3))
                    pcm = pcm * loudness * multiplier * np.array([0.75, 1.0, 0.8])[:, None]
                    streams.append(pcm + rng.normal(0, 0.015 * loudness, pcm.shape))
                    labels.append(label)
                    speakers.append(f"s{number}")
                    records.append(f"{number}:{label}:{condition}")
                    conditions.append(condition)
    pcm = np.asarray(streams)
    return pcm, np.fft.rfft(pcm, axis=-1), labels, speakers, records, conditions


def _joint(device, **options):
    from .ast import Node, Spec, leaf, parameter
    from .end_to_end import JointConfig, fit_joint

    pcm, coefficients, labels, speakers, records, conditions = _specimens()
    expression = Node("abs", (Node("mul", (parameter(0), leaf("spectral"))),))
    config = JointConfig(**{"steps": 6, "gradient_check": False, "rank": 1, "seed": 19, **options})
    started = time.perf_counter()
    fit = fit_joint(expression, {"spectral": coefficients}, labels, speakers,
                    specs={"spectral": Spec((3, 17), "complex")}, layouts={"spectral": "time-frequency"},
                    fft_sizes={"spectral": 32}, time_frames={"spectral": pcm}, conditions=conditions,
                    owners=records, record_ids=records, config=config, device=device)
    elapsed = time.perf_counter() - started
    features = fit.transform.apply({"spectral": coefficients})["spectral"]
    return fit, features, elapsed


def _joint_parity(device):
    cpu, cpu_features, cpu_seconds = _joint("cpu", hardware_profile="off")
    result = {"precision": "float64", "loss_cpu": cpu.diagnostics["loss"], "cpu_seconds": cpu_seconds,
              "tolerance": 1e-6}
    passed = True
    # Device-resident inputs, then host inputs streamed through the pinned double buffer.
    for resident in ("device", "host"):
        cuda, cuda_features, cuda_seconds = _joint(str(device), hardware_profile="off", resident=resident)
        loss_difference = abs(cpu.diagnostics["loss"] - cuda.diagnostics["loss"])
        feature_error = _relative(cuda_features, cpu_features)
        ok = loss_difference <= 1e-6 * max(1.0, abs(cpu.diagnostics["loss"])) and feature_error <= 1e-6
        result[resident] = {"loss_cuda": cuda.diagnostics["loss"], "loss_absolute_difference": loss_difference,
                            "transform_max_relative_difference": feature_error, "cuda_seconds": cuda_seconds,
                            "data_residency": cuda.diagnostics.get("data_residency"), "passed": ok}
        passed = passed and ok
    result["passed"] = passed
    return result


def _joint_profile(device):
    fit, _, seconds = _joint(str(device), hardware_profile="auto")
    hardware = fit.diagnostics.get("hardware") or {}
    return {"applied": hardware.get("applied"), "precision": fit.diagnostics["precision"], "seconds": seconds,
            "cuda_peak_memory_bytes": fit.diagnostics.get("cuda_peak_memory_bytes"),
            "loss": fit.diagnostics["loss"]}


RESEARCH_RUNS = {
    "formula": ["--windows", "32", "--properties", "amplitude,phase", "--flows", "fast", "--depth", "1",
                "--experiments", "12", "--batch-size", "6"],
    "joint": ["--training-mode", "joint", "--windows", "32", "--flows", "fast", "--properties", "complex",
              "--histories", "2", "--full-spectra-only", "--operators", "abs,abslog,mean", "--depth", "1",
              "--experiments", "13", "--batch-size", "13", "--joint", '{"steps": 3, "gradient_check": true}'],
}


def _research_end_to_end(device, runs=None):
    """``discover`` end to end on a synthetic corpus, on the CPU and on ``device``.

    The complete research path (records, STFT, resident terminals, joint fits
    with gradient verification, journal and statistics), not only components:
    no formula may end in a software error, every fitted joint formula must
    pass its gradient verification and run optimizer steps, and the formula
    search must give the same statuses on both devices (scores within 1e-6).
    """
    import contextlib
    import io
    import tempfile

    from . import cli
    from .state import Journal

    runs = runs or RESEARCH_RUNS
    result = {"device": str(device), "runs": {}}
    passed = True
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        with contextlib.redirect_stdout(io.StringIO()):
            cli.main(["synth", "--output", str(root / "corpus"), "--speakers", "8", "--repeats", "1",
                      "--sample-rate", "8000"])
        for name, options in runs.items():
            outcome = {}
            for target in ("cpu", str(device)):
                results = root / f"{name}-{target.replace(':', '_')}"
                started = time.perf_counter()
                errors = io.StringIO()
                try:
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
                        code = cli.main(["discover", "--dataset", str(root / "corpus"), "--results", str(results),
                                         "--device", target, *options, "--quiet"])
                except SystemExit as stop:  # for example a systematic software error (exit code 2)
                    code = stop.code
                with Journal(results / "research.sqlite3") as journal:
                    trials = list(journal.trials())
                    summary = journal.summary()
                fitted = [item for item in trials if "optimizer" in item and name == "joint"]
                outcome[target] = {
                    "exit_code": code, "stderr": errors.getvalue()[-1500:],
                    "seconds": time.perf_counter() - started, "trials": len(trials), "statuses": summary["statuses"],
                    "software_errors": summary["software_errors"]["current"],
                    "software_error_examples": [item["software_error"]["traceback"][-1200:]
                                                for item in trials if item["status"] == "software_error"][:2],
                    "joint_fitted": len(fitted),
                    "gradient_verification_passed": all(item["optimizer"]["gradient_verification"]["passed"]
                                                        for item in fitted),
                    "optimizer_steps": sum(int(item["optimizer"].get("steps_run") or 0) for item in fitted),
                    "device_counters": {key: summary["totals"].get(key) for key in
                                        ("stream_launches", "stream_slot_waits", "pinned_upload_bytes",
                                         "resident_fft_frames", "gpu_audio_upload_bytes")},
                    "hardware": summary["hardware_last_run"]["device"],
                    "_rows": [(item["finite_index"], item["status"], item.get("score")) for item in trials]}
            cpu, gpu = outcome["cpu"], outcome[str(device)]
            ok = all(item["exit_code"] == 0 and item["software_errors"] == 0 and item["gradient_verification_passed"]
                     for item in (cpu, gpu))
            if name == "joint":
                ok = ok and gpu["joint_fitted"] > 0 and gpu["optimizer_steps"] > 0
                same = [row[0] for row in cpu["_rows"]] == [row[0] for row in gpu["_rows"]]
            else:
                same = len(cpu["_rows"]) == len(gpu["_rows"]) and all(
                    left[:2] == right[:2] and (left[2] is None) == (right[2] is None)
                    and (left[2] is None or abs(left[2] - right[2]) <= 1e-6 * max(1.0, abs(left[2])))
                    for left, right in zip(cpu["_rows"], gpu["_rows"]))
            for item in (cpu, gpu):
                item.pop("_rows", None)  # the same dict twice when device is the CPU
            outcome.update(cpu_device_agree=same, passed=bool(ok and same))
            result["runs"][name] = outcome
            passed = passed and outcome["passed"]
    result["passed"] = passed
    return result


def _fft_pipeline(device, seconds_of_audio=8, repeats=3):
    """Sequential vs pipelined STFT (pinned double buffers and streams on CUDA, a worker thread on CPU)."""
    from .fourier import SpectralEngine, WindowSpec

    samples = np.random.default_rng(8).standard_normal((16000 * seconds_of_audio, 1))
    spec = WindowSpec(512, 1, "hann", alignment="causal")
    anchors = np.arange(0, len(samples), 4)
    result, values = {}, {}
    for mode in ("off", "auto") * repeats:
        engine = SpectralEngine(device, cache_bytes=0, pipeline=mode, max_memory=1024 ** 3)
        started = time.perf_counter()
        values[mode] = engine.at(samples, 16000, spec, anchors).coefficients
        elapsed = time.perf_counter() - started
        result.setdefault(f"{mode}_seconds", []).append(elapsed)
        if mode == "auto":
            result["pipelined_batches"] = engine.stats.get("pipelined_batches", 0)
            result["stream_slot_waits"] = engine.stats.get("stream_slot_waits", 0)
            # Device->host copies issued without blocking the host (CuPy ``blocking=False``)
            # versus blocking ones (CuPy without that argument): both give identical values.
            result["async_downloads"] = engine.stats.get("async_downloads", 0)
            result["blocking_downloads"] = engine.stats.get("blocking_downloads", 0)
    best = {mode: min(result[f"{mode}_seconds"]) for mode in ("off", "auto")}
    result.update(frames=len(anchors), sequential_best_seconds=best["off"], pipelined_best_seconds=best["auto"],
                  speedup=best["off"] / best["auto"] if best["auto"] else None,
                  identical=bool(np.array_equal(values["off"], values["auto"])))
    result["passed"] = result["identical"]
    return result


def _incremental_fourier(seconds_of_audio=2, size=512, hops=(1, 4)):
    """Incremental (sliding) DFT against the direct FFT on this CPU: error, speed and the ``auto`` decision."""
    from .fourier import WINDOWS, SpectralEngine, WindowSpec
    from .incremental import window_kernel
    from .fourier import window_values

    samples = np.random.default_rng(9).standard_normal((16000 * seconds_of_audio, 1))
    rows, passed = [], True
    for window in WINDOWS:
        for hop in hops:
            spec = WindowSpec(size, hop, window, alignment="causal")
            row = {"window": window, "hop": hop,
                   "spectral_kernel_taps": getattr(window_kernel(window_values(spec)), "taps", None)}
            values, seconds = {}, {}
            for algorithm in ("batched", "sliding", "auto"):
                engine = SpectralEngine("cpu", cache_bytes=0, algorithm=algorithm, max_memory=1024 ** 3)
                started = time.perf_counter()
                values[algorithm] = engine.stft(samples, 16000, spec).coefficients
                seconds[algorithm] = time.perf_counter() - started
                if algorithm == "sliding":
                    row["incremental_frames"] = engine.stats["incremental_frames"]
                    row["fallbacks"] = engine.stats["incremental_fallbacks"]
                if algorithm == "auto":
                    row["auto_decisions"] = [dict(key=list(key), **value)
                                             for key, value in engine.incremental_decisions.items()]
            scale = float(np.max(np.abs(values["batched"]))) or 1.0
            row["max_relative_error"] = max(float(np.max(np.abs(values[name] - values["batched"]))) / scale
                                            for name in ("sliding", "auto"))
            row["seconds"] = seconds
            row["passed"] = row["max_relative_error"] <= 1e-12
            passed &= row["passed"]
            rows.append(row)
    return {"size": size, "rows": rows, "tolerance": 1e-12, "passed": passed}


def _cupy_checks(report, cupy):
    from .hardware import FFTBackend

    runtime = cupy.cuda.runtime.runtimeGetVersion()
    section = {"version": cupy.__version__, "cuda_runtime": runtime, "devices": []}
    for identifier in range(cupy.cuda.runtime.getDeviceCount()):
        props = cupy.cuda.runtime.getDeviceProperties(identifier)
        capability = (int(props["major"]), int(props["minor"]))
        supported, reason = toolkit_supports(capability, runtime)
        section["devices"].append({"id": identifier, "compute_capability": list(capability),
                                   "runtime_supports_device": supported, "reason": reason})
    report["cupy"] = section
    if not any(item["runtime_supports_device"] is not False for item in section["devices"]):
        return

    def fft_check():
        backend = FFTBackend(f"cuda:{next(item['id'] for item in section['devices'] if item['runtime_supports_device'] is not False)}")
        frames = _frames(256, 1024)[:, :, None]
        reference = scipy_fft.rfft(frames, axis=1)
        result = {}
        for precision in ("float64", "float32"):
            error = _relative(backend.rfft(frames.astype(precision)).astype(np.complex128), reference)
            result[precision] = {"max_relative_error": error, "tolerance": RFFT_TOLERANCE[precision],
                                 "passed": error <= RFFT_TOLERANCE[precision]}
        result["passed"] = all(item["passed"] for item in result.values())
        return result

    def kernel_check():
        kernel = cupy.ElementwiseKernel("float64 x, float64 y", "float64 z", "z = x * y + sin(x)", "phonolab_doctor")
        x = cupy.linspace(0, 1, 4097)
        y = cupy.linspace(1, 2, 4097)
        expected = cupy.asnumpy(x) * cupy.asnumpy(y) + np.sin(cupy.asnumpy(x))
        error = _relative(cupy.asnumpy(kernel(x, y)), expected)
        return {"nvrtc_compiled": True, "max_relative_error": error, "passed": error <= 1e-14}

    def pipeline_check():
        identifier = next(item['id'] for item in section['devices'] if item['runtime_supports_device'] is not False)
        return _fft_pipeline(f"cuda:{identifier}")

    _check(report, "cupy_rfft_vs_cpu_float64", fft_check)
    _check(report, "cupy_nvrtc_kernel", kernel_check)
    _check(report, "cupy_streamed_fft_pipeline", pipeline_check)


def run(device="auto", *, output=None, quick=False):
    """Run every applicable check and return (and optionally write) the report."""
    report = {"phonolab": __version__, "platform": platform.platform(), "python": platform.python_version(),
              "requested_device": device, "checks": {}}
    report["inventory"] = inventory()
    try:
        import torch
    except ImportError:
        torch = None
    if torch is None:
        report["torch"] = {"installed": False}
    else:
        section = {"installed": True, "version": torch.__version__, "cuda": torch.version.cuda,
                   "cuda_available": torch.cuda.is_available(),
                   "device_count": torch.cuda.device_count() if torch.cuda.is_available() else 0,
                   "arch_list": torch.cuda.get_arch_list() if torch.cuda.is_available() else [], "devices": []}
        report["torch"] = section
        if section["cuda_available"]:
            runtime = None
            if torch.version.cuda:
                major, _, minor = torch.version.cuda.partition(".")
                runtime = 1000 * int(major) + 10 * int((minor or "0").split(".")[0])
            for identifier in range(section["device_count"]):
                props = torch.cuda.get_device_properties(identifier)
                capability = torch.cuda.get_device_capability(identifier)
                supported, image = arch_list_supports(section["arch_list"], capability)
                section["devices"].append({
                    "id": identifier, "name": props.name, "compute_capability": list(capability),
                    "torch_build_supports_device": supported, "kernel_image": image,
                    "profile": cuda_profile(capability, name=props.name, total_memory=int(props.total_memory),
                                            runtime_version=runtime, torch_arch_list=section["arch_list"])})
            usable = [item["id"] for item in section["devices"] if item["torch_build_supports_device"] is not False]
            chosen = None
            if device in {"auto", "cuda", "gpu"}:
                chosen = usable[0] if usable else None
            elif str(device).startswith("cuda:"):
                chosen = int(str(device).split(":", 1)[1])
            if chosen is None:
                report["checks"]["torch_cuda_kernels"] = {
                    "passed": False, "error": "the installed PyTorch has no kernels for any visible device; "
                                              "install the CUDA 12.6 build: pip install torch --index-url "
                                              "https://download.pytorch.org/whl/cu126"}
            else:
                target = torch.device(f"cuda:{chosen}")
                section["tested_device"] = str(target)
                torch.cuda.reset_peak_memory_stats(target)
                _check(report, "torch_rfft_vs_cpu_float64", lambda: _torch_rfft(torch, target))
                _check(report, "torch_matmul_throughput", lambda: _matmul_throughput(torch, target))
                _check(report, "host_device_bandwidth", lambda: _bandwidth(torch, target))
                _check(report, "pinned_row_store_exact", lambda: _row_store(torch, target))
                if not quick:
                    _check(report, "joint_fit_cpu_vs_cuda_float64", lambda: _joint_parity(target))
                    _check(report, "joint_fit_hardware_profile", lambda: _joint_profile(target))
                    _check(report, "research_end_to_end_cpu_vs_cuda", lambda: _research_end_to_end(target))
                section["peak_memory_bytes"] = int(torch.cuda.max_memory_allocated(target))
    try:
        import cupy
    except ImportError:
        report["cupy"] = {"installed": False}
    else:
        try:
            _cupy_checks(report, cupy)
        except Exception as error:
            report["cupy"] = {"installed": True, "error": f"{type(error).__name__}: {error}"}
    if not report["checks"]:
        report["note"] = "no CUDA device usable by PyTorch or CuPy: only the inventory was recorded"
    # CPU reference for the same pipeline (always measured; not a CUDA verdict).
    try:
        report["cpu_fft_pipeline"] = _fft_pipeline("cpu")
    except Exception as error:
        report["cpu_fft_pipeline"] = {"error": f"{type(error).__name__}: {error}"}
    try:
        report["cpu_incremental_fourier"] = _incremental_fourier(seconds_of_audio=1 if quick else 2)
    except Exception as error:
        report["cpu_incremental_fourier"] = {"error": f"{type(error).__name__}: {error}"}
    # No executed check means nothing was verified: the verdict is null, not true.
    report["passed"] = (all(item.get("passed", True) for item in report["checks"].values())
                        if report["checks"] else None)
    if output is not None:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return report
