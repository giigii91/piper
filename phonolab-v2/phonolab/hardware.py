"""FFT backends, hardware inventory and measurements for batch selection."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import os
import platform
import subprocess
import time
from typing import Callable, TypeVar

import numpy as np
import psutil
import scipy
from scipy import fft


Result = TypeVar("Result")
MIB = 1024 * 1024


def _cuda() -> tuple[object | None, str | None]:
    try:
        import cupy

        if cupy.cuda.runtime.getDeviceCount() < 1:
            return None, "No CUDA device is visible to CuPy"
    except (ImportError, OSError, RuntimeError) as error:
        return None, f"{type(error).__name__}: {error}"
    return cupy, None


def _cpu_memory() -> int:
    available = int(psutil.virtual_memory().available)
    try:
        with open("/sys/fs/cgroup/memory.max", encoding="ascii") as handle:
            limit = handle.read().strip()
        if limit != "max":
            with open("/sys/fs/cgroup/memory.current", encoding="ascii") as handle:
                used = int(handle.read())
            available = min(available, max(0, int(limit) - used))
    except (OSError, ValueError):
        pass
    return available


def default_memory_limit() -> int:
    """Set a conservative default rather than consuming all available host RAM."""
    return min(512 * MIB, max(16 * MIB, _cpu_memory() // 4))


def _gpu_details(cupy: object, identifier: int) -> dict:
    with cupy.cuda.Device(identifier):
        props = cupy.cuda.runtime.getDeviceProperties(identifier)
        free, total = cupy.cuda.runtime.memGetInfo()
    name = props.get("name", "NVIDIA GPU")
    if isinstance(name, bytes):
        name = name.decode(errors="replace")
    major, minor = int(props.get("major", 0)), int(props.get("minor", 0))
    clock_khz, width_bits = props.get("memoryClockRate"), props.get("memoryBusWidth")
    bandwidth = 2 * clock_khz * 1000 * width_bits / 8 if clock_khz and width_bits else None
    architecture = {3: "Kepler", 5: "Maxwell", 6: "Pascal", 7: "Volta/Turing", 8: "Ampere/Ada", 9: "Hopper", 10: "Blackwell", 12: "Blackwell"}
    return {
        "id": identifier,
        "name": name,
        "compute_capability": [major, minor],
        "architecture": architecture.get(major),
        "vram_available_bytes": int(free),
        "vram_total_bytes": int(total),
        "fp32_supported_by_architecture": major >= 1,
        "fp64_supported_by_architecture": (major, minor) >= (1, 3),
        "tensor_cores_supported_by_architecture": major >= 7,
        "theoretical_memory_bandwidth_bytes_per_second": bandwidth,
        "multiprocessors": props.get("multiProcessorCount"),
    }


def _nvidia_smi() -> list[dict]:
    """Report visible adapters even if the Python CUDA runtime cannot use them."""
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,name,memory.free,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3, check=True,
        )
        rows = [line.split(", ") for line in result.stdout.splitlines() if line.strip()]
        return [
            {"id": int(index), "name": name, "vram_available_bytes": int(free) * MIB, "vram_total_bytes": int(total) * MIB}
            for index, name, free, total in rows
        ]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def inventory() -> dict:
    cupy, reason = _cuda()
    affinities = getattr(os, "sched_getaffinity", None)
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "logical_cpus": os.cpu_count(),
        "physical_cpus": psutil.cpu_count(logical=False),
        "available_cpus": len(affinities(0)) if affinities else os.cpu_count(),
        "ram_available_bytes": _cpu_memory(),
        "ram_total_bytes": int(psutil.virtual_memory().total),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "cupy": cupy.__version__ if cupy is not None else None,
        "cuda_runtime": cupy.cuda.runtime.runtimeGetVersion() if cupy is not None else None,
        "cuda_driver": cupy.cuda.runtime.driverGetVersion() if cupy is not None else None,
        "cuda_unavailable_reason": reason,
        "gpus": [_gpu_details(cupy, index) for index in range(cupy.cuda.runtime.getDeviceCount())] if cupy is not None else _nvidia_smi(),
    }


def retry_batches(
    total: int,
    batch_size: int,
    compute: Callable[[int, int], Result],
    commit: Callable[[int, int, Result], None],
    *,
    oom_types: tuple[type[BaseException], ...] = (MemoryError,),
    release: Callable[[], None] | None = None,
) -> int:
    """Only a completed range is committed, so shrinking a batch does not skip rows."""
    if total < 0 or batch_size < 1:
        raise ValueError("Invalid batch range")
    cursor = retries = 0
    while cursor < total:
        stop = min(total, cursor + batch_size)
        try:
            values = compute(cursor, stop)
        except oom_types:
            if stop - cursor == 1:
                raise
            batch_size = max(1, (stop - cursor) // 2)
            retries += 1
            if release is not None:
                release()
            continue
        commit(cursor, stop, values)
        del values
        cursor = stop
    return retries


class FFTBackend:
    """SciPy pocketfft and optional CuPy cuFFT with bounded independent device jobs."""

    def __init__(self, device: str = "auto", *, workers: int = 1, gpu_count: int | None = None):
        device = device.lower()
        if workers < 1 or (gpu_count is not None and gpu_count < 1):
            raise ValueError("workers and gpu_count must be positive")
        if device not in ("auto", "cpu", "gpu", "cuda") and not device.startswith("cuda:"):
            raise ValueError("Use auto, cpu, gpu, cuda or cuda:<id>")
        self.workers = workers
        self.cupy = None
        self.devices: tuple[int, ...] = ()
        self.gpu_memory_bytes: tuple[int, ...] = ()
        if device == "cpu":
            return
        self.cupy, error = _cuda()
        if self.cupy is None:
            if device != "auto":
                raise RuntimeError(f"CUDA backend is unavailable. {error}")
            return
        available = self.cupy.cuda.runtime.getDeviceCount()
        start = int(device.split(":", 1)[1]) if ":" in device else 0
        count = gpu_count if gpu_count is not None else 1
        if start < 0 or start + count > available:
            raise ValueError(f"Requested CUDA devices {start} through {start + count - 1}, found {available}")
        self.devices = tuple(range(start, start + count))
        self.gpu_memory_bytes = tuple(_gpu_details(self.cupy, identifier)["vram_available_bytes"] for identifier in self.devices)

    @property
    def name(self) -> str:
        return "cuda" if self.devices else "cpu"

    def array_module(self, *, device_resident: bool = False):
        return self.cupy if device_resident and self.devices else np

    def resolve_device(self, device_id: int | None = None) -> int | None:
        if not self.devices:
            if device_id is not None:
                raise ValueError("A CUDA device was requested on a CPU backend")
            return None
        selected = self.devices[0] if device_id is None else device_id
        if selected not in self.devices:
            raise ValueError(f"CUDA device {selected} is outside the configured device list")
        return selected

    def context(self, device_id: int | None = None):
        selected = self.resolve_device(device_id)
        return nullcontext() if selected is None else self.cupy.cuda.Device(selected)

    @property
    def oom_types(self) -> tuple[type[BaseException], ...]:
        if self.cupy is not None:
            return MemoryError, self.cupy.cuda.memory.OutOfMemoryError
        return (MemoryError,)

    def release(self) -> None:
        if self.cupy is not None:
            for identifier in self.devices:
                with self.cupy.cuda.Device(identifier):
                    self.cupy.fft.config.get_plan_cache().clear()
                    self.cupy.get_default_memory_pool().free_all_blocks()

    def bounded_rows(self, batch_size: int, bytes_per_row: int, device_id: int | None = None) -> int:
        if not self.devices:
            return batch_size
        if device_id is not None:
            budget = self.gpu_memory_bytes[self.devices.index(self.resolve_device(device_id))] // 3
            return max(1, min(batch_size, budget // max(bytes_per_row, 1)))
        budget = min(self.gpu_memory_bytes) // 3
        return max(1, min(batch_size, (budget // max(bytes_per_row, 1)) * len(self.devices)))

    def rfft_resident(self, frames):
        """Evaluate a real transform on its existing CUDA device or CPU array."""
        if not self.devices or not isinstance(frames, self.cupy.ndarray):
            return fft.rfft(frames, axis=1, workers=self.workers)
        try:
            return self.cupy.fft.rfft(frames, axis=1)
        except RuntimeError as error:
            message = str(error)
            if "CUFFT_ALLOC_FAILED" in message or "CUDA_ERROR_OUT_OF_MEMORY" in message:
                raise MemoryError(message) from error
            raise

    def _forward_gpu(self, identifier: int, frames: np.ndarray) -> np.ndarray:
        with self.cupy.cuda.Device(identifier):
            try:
                values = self.cupy.asarray(frames)
                result = self.rfft_resident(values)
                return self.cupy.asnumpy(result)
            except RuntimeError as error:
                message = str(error)
                if "CUFFT_ALLOC_FAILED" in message or "CUDA_ERROR_OUT_OF_MEMORY" in message:
                    raise MemoryError(message) from error
                raise

    def rfft(self, frames: np.ndarray) -> np.ndarray:
        if not self.devices:
            return fft.rfft(frames, axis=1, workers=self.workers)
        count = min(frames.shape[0], len(self.devices))
        if count <= 1:
            return self._forward_gpu(self.devices[0], frames)
        chunks = np.array_split(frames, count, axis=0)
        with ThreadPoolExecutor(max_workers=count) as executor:
            results = list(executor.map(self._forward_gpu, self.devices[:count], chunks))
        return np.concatenate(results, axis=0)


def benchmark(
    device: str = "auto",
    *,
    size: int = 512,
    precision: str = "float64",
    max_memory: int | None = None,
    gpu_count: int | None = None,
    workers: int = 1,
    repeats: int = 3,
) -> dict:
    """Measure transform and host transfer time, including windowed FFT-sized batches."""
    if size < 2 or repeats < 1 or precision not in ("float32", "float64"):
        raise ValueError("Invalid FFT benchmark configuration")
    budget = default_memory_limit() if max_memory is None else max_memory
    if budget <= 0:
        raise ValueError("max_memory must be positive")
    backend = FFTBackend(device, workers=workers, gpu_count=gpu_count)
    generator = np.random.default_rng(126)
    element_size = np.dtype(precision).itemsize
    bytes_per_row = 5 * size * element_size
    rows_limit = backend.bounded_rows(budget // bytes_per_row, bytes_per_row)
    if budget < bytes_per_row:
        rows_limit = 0
    candidates = [count for count in (1, 8, 32, 128, 512, 2048) if count <= rows_limit]
    measurements = []
    for count in candidates:
        try:
            frames = generator.standard_normal((count, size, 1)).astype(precision)
            actual = backend.rfft(frames)
            timings = []
            for _ in range(repeats):
                start = time.perf_counter()
                actual = backend.rfft(frames)
                timings.append(time.perf_counter() - start)
            reference = fft.rfft(frames.astype(np.float64), axis=1, workers=workers)
            elapsed = float(np.median(timings))
            row = {
                "frames": count,
                "seconds": elapsed,
                "frames_per_second": count / elapsed,
                "max_abs_error_against_cpu_fp64": float(np.max(np.abs(actual - reference))),
                "estimated_working_bytes": count * bytes_per_row,
            }
            if backend.devices:
                row.update(estimated_host_to_device_bytes=frames.nbytes,
                           estimated_device_to_host_bytes=actual.nbytes)
                if count <= backend.bounded_rows(count, bytes_per_row, backend.devices[0]):
                    with backend.context(backend.devices[0]):
                        xp = backend.array_module(device_resident=True)
                        device_values = xp.asarray(frames)
                        backend.rfft_resident(device_values)
                        timings = []
                        for _ in range(repeats):
                            start, stop = xp.cuda.Event(), xp.cuda.Event()
                            start.record()
                            backend.rfft_resident(device_values)
                            stop.record()
                            stop.synchronize()
                            timings.append(xp.cuda.get_elapsed_time(start, stop) / 1000)
                        device_seconds = float(np.median(timings))
                        row.update(resident_device_id=backend.devices[0], resident_cuda_seconds=device_seconds,
                                   resident_cuda_frames_per_second=count / device_seconds if device_seconds else None)
            measurements.append(row)
        except backend.oom_types:
            backend.release()
            break
    recommended = max(measurements, key=lambda row: row["frames_per_second"], default=None)
    resident_recommended = max((row for row in measurements if row.get("resident_cuda_frames_per_second")),
                               key=lambda row: row["resident_cuda_frames_per_second"], default=None)
    return {
        "hardware": inventory(),
        "device": backend.name,
        "device_ids": list(backend.devices),
        "workers": workers,
        "size": size,
        "precision": precision,
        "memory_budget_bytes": budget,
        "recommended_batch_rows": recommended["frames"] if recommended else None,
        "recommended_resident_batch_rows": resident_recommended["frames"] if resident_recommended else None,
        "recommended_cache_bytes": budget // 4,
        "measurements": measurements,
    }
