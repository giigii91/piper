"""Quadro M1000M (Maxwell, compute capability 5.0) support, verified without the device.

No GPU is available in the development environment. These tests check the
decisions taken from the documented capabilities (profile, build support,
fallbacks), and the host-side logic of the pinned double buffer with
simulated CUDA streams and events. The measurements on the device itself are
made by ``phonolab doctor`` on the target machine.
"""

import contextlib
import sys
import types

import numpy as np
import pytest

from phonolab import hardware
from phonolab.hardware import FFTBackend, arch_list_supports, cuda_profile, toolkit_supports

torch = pytest.importorskip("torch")

GIB = 1024 ** 3
# Kernel images of typical PyTorch builds (``torch.cuda.get_arch_list()``).
CU126 = ["sm_50", "sm_60", "sm_70", "sm_75", "sm_80", "sm_86", "sm_90"]
CU128 = ["sm_75", "sm_80", "sm_86", "sm_90", "sm_100", "sm_120", "compute_120"]


def test_m1000m_profile_follows_the_maxwell_capabilities():
    profile = cuda_profile((5, 0), name="Quadro M1000M", total_memory=2 * GIB, runtime_version=12060,
                           torch_arch_list=CU126)
    assert profile["architecture"] == "Maxwell"
    assert profile["fp64_to_fp32_throughput"] == pytest.approx(1 / 32)
    assert profile["slow_fp64"] and profile["joint_precision"] == "auto"
    assert not profile["fast_fp16"] and not profile["bfloat16"] and not profile["tensor_cores"]
    assert not profile["torch_compile_backend"] and profile["small_vram"]
    assert profile["torch_build_supports_device"] and profile["torch_kernel_image"] == "sm_50"
    assert profile["cuda_runtime_supports_device"] is True
    # Data-centre GPUs with full FP64 keep Float64 training.
    assert cuda_profile((8, 0), total_memory=80 * GIB)["joint_precision"] == "float64"
    assert cuda_profile((6, 0))["joint_precision"] == "float64"
    # Unknown capability: nothing is assumed.
    unknown = cuda_profile((11, 0))
    assert unknown["fp64_to_fp32_throughput"] is None and unknown["joint_precision"] == "float64"


def test_kernel_images_and_toolkits_that_cannot_run_on_maxwell_are_detected():
    assert arch_list_supports(CU126, (5, 0)) == (True, "sm_50")
    assert arch_list_supports(CU128, (5, 0)) == (False, None)
    # A cubin runs on the same major with a higher minor; PTX is JIT-compiled forward.
    assert arch_list_supports(["sm_50"], (5, 2))[0] is True
    assert arch_list_supports(["sm_52"], (5, 0))[0] is False
    assert arch_list_supports(["sm_75", "compute_50"], (5, 0)) == (True, "compute_50")
    assert arch_list_supports(["sm_90a", "sm_50"], (5, 0)) == (True, "sm_50")
    assert arch_list_supports([], (5, 0)) == (None, None)
    assert toolkit_supports((5, 0), 12060) == (True, None)
    supported, reason = toolkit_supports((5, 0), 13000)
    assert supported is False and "7.5" in reason
    assert toolkit_supports((5, 0), 11080)[0] is True
    assert toolkit_supports((5, 0), None) == (None, None)


def _fake_torch_cuda(monkeypatch, capability, arch_list, total=2 * GIB):
    properties = types.SimpleNamespace(name="Quadro M1000M", total_memory=total)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "device_count", lambda: 1)
    monkeypatch.setattr(torch.cuda, "get_device_capability", lambda device=None: capability)
    monkeypatch.setattr(torch.cuda, "get_arch_list", lambda: list(arch_list))
    monkeypatch.setattr(torch.cuda, "get_device_name", lambda device=None: properties.name)
    monkeypatch.setattr(torch.cuda, "get_device_properties", lambda device=None: properties)
    monkeypatch.setattr(torch.version, "cuda", "12.6")


def test_pytorch_build_without_maxwell_kernels_falls_back_or_fails_clearly(monkeypatch):
    from phonolab.end_to_end import _torch_devices

    _fake_torch_cuda(monkeypatch, (5, 0), CU128)
    _, devices, report = _torch_devices("auto", 1)
    assert [item.type for item in devices] == ["cpu"]
    assert "Quadro M1000M" in report["fallback_reason"] and "cu126" in report["fallback_reason"]
    with pytest.raises(RuntimeError, match="no kernels for Quadro M1000M"):
        _torch_devices("cuda", 1)


def test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile(monkeypatch):
    from phonolab.end_to_end import JointConfig, _apply_hardware_profile, _torch_devices

    _fake_torch_cuda(monkeypatch, (5, 0), CU126)
    _, devices, report = _torch_devices("auto", 1)
    assert [str(item) for item in devices] == ["cuda:0"]
    assert report["profiles"][0]["slow_fp64"] and report["profiles"][0]["cuda_runtime_supports_device"]
    adjusted = _apply_hardware_profile(JointConfig(), report)
    assert adjusted.precision == "auto" and report["applied"] == {"precision": "auto"}
    # Explicit reduced precision is kept; "off" keeps the configuration as given.
    assert _apply_hardware_profile(JointConfig(precision="float32"), dict(report)).precision == "float32"
    assert _apply_hardware_profile(JointConfig(hardware_profile="off"), dict(report)).precision == "float64"
    # CPU runs are never changed.
    cpu = {"devices": ["cpu"]}
    assert _apply_hardware_profile(JointConfig(), cpu).precision == "float64" and cpu["applied"] == {}


def _fake_cupy(major, minor, runtime):
    runtime_module = types.SimpleNamespace(
        getDeviceCount=lambda: 1, runtimeGetVersion=lambda: runtime, driverGetVersion=lambda: runtime,
        getDeviceProperties=lambda identifier: {"major": major, "minor": minor, "name": b"Quadro M1000M"},
        memGetInfo=lambda: (GIB, 2 * GIB))
    device = lambda identifier: contextlib.nullcontext()
    cuda = types.SimpleNamespace(runtime=runtime_module, Device=device,
                                 memory=types.SimpleNamespace(OutOfMemoryError=MemoryError))
    return types.SimpleNamespace(cuda=cuda, __version__="fake")


def test_cupy_built_for_cuda_13_is_not_used_on_maxwell(monkeypatch):
    monkeypatch.setitem(sys.modules, "cupy", _fake_cupy(5, 0, 13000))
    backend = FFTBackend("auto")
    assert backend.devices == () and backend.name == "cpu" and "cupy-cuda12x" in backend.fallback_reason
    with pytest.raises(RuntimeError, match="cupy-cuda12x"):
        FFTBackend("cuda")
    # The same device with a CUDA 12 build is accepted and profiled in the inventory.
    monkeypatch.setitem(sys.modules, "cupy", _fake_cupy(5, 0, 12060))
    assert FFTBackend("cuda").devices == (0,)
    details = hardware._gpu_details(sys.modules["cupy"], 0)
    assert details["architecture"] == "Maxwell" and details["profile"]["joint_precision"] == "auto"


class _Event:
    def __init__(self):
        self.complete = False

    def record(self, stream=None):
        self.complete = False

    def query(self):
        return self.complete

    def synchronize(self):
        self.complete = True


class _Stream:
    def wait_stream(self, other):
        pass


def _fake_cuda_namespace(event_type):
    @contextlib.contextmanager
    def stream(value):
        yield value

    return types.SimpleNamespace(Stream=lambda device=None: _Stream(), stream=stream,
                                 current_stream=lambda device=None: _Stream(), Event=event_type)


class _TorchProxy:
    def __init__(self, cuda):
        self.cuda = cuda

    def __getattr__(self, name):
        return getattr(torch, name)


def _staging_run(event_type, fetches=7):
    """Fetch rows through the double buffer while every copy stays "in flight" until its event is waited.

    After each fetch the bytes of every slot whose copy has not been waited for
    must still be the bytes that copy was issued with; otherwise the host
    overwrote a buffer the device may still be reading.
    """
    from phonolab.end_to_end import _RowStore

    rng = np.random.default_rng(1)
    arrays = {"spectral": rng.standard_normal((64, 3, 5))}
    stats = {"host_to_device_bytes": 0}
    device = torch.device("cpu")
    store = _RowStore(_TorchProxy(_fake_cuda_namespace(event_type)), arrays, (device,), "float32", "host", stats)
    store.cuda, store.streams, store._pin = True, {device: _Stream()}, (lambda tensor: tensor)
    in_flight, corrupted = {}, 0
    for step in range(fetches):
        indices = np.sort(rng.choice(64, 9 + step, replace=False))
        result = store.fetch("spectral", indices, device)
        np.testing.assert_array_equal(result.numpy(), arrays["spectral"][indices].astype(np.float32))
        slots = store.staging[(device, "spectral")]
        slot = slots["next"] ^ 1
        for index, (event, issued) in in_flight.items():
            if not event.complete and not torch.equal(slots["buffers"][index][:issued.numel()], issued):
                corrupted += 1
        in_flight[slot] = (slots["events"][slot], slots["buffers"][slot][:indices.size * 15].clone())
    return corrupted, stats


def test_pinned_double_buffer_never_overwrites_a_slot_still_being_copied():
    corrupted, stats = _staging_run(_Event)
    assert corrupted == 0
    # Every reuse of a slot waited for its copy (simulated copies never finish on their own).
    assert stats["staging_waits"] == 7 - 2


def test_the_staging_check_detects_the_previous_unsynchronized_reuse():
    class NoWait(_Event):
        def synchronize(self):  # the 2.2.0 behaviour: the slot was rewritten without waiting
            pass

    corrupted, _ = _staging_run(NoWait)
    assert corrupted > 0


def test_doctor_without_cuda_records_no_verdict(tmp_path):
    if torch.cuda.is_available():
        pytest.skip("a CUDA device is present: the doctor runs the real checks")
    from phonolab.doctor import run

    report = run("auto", output=tmp_path / "doctor.json", quick=True)
    assert report["passed"] is None and report["checks"] == {} and "no CUDA device" in report["note"]
    assert (tmp_path / "doctor.json").exists()


def test_doctor_checks_run_end_to_end_with_a_simulated_device():
    """The check functions execute on the CPU through a CUDA-shaped namespace (logic only, no device)."""
    from phonolab import doctor

    class TimedEvent(_Event):
        def __init__(self, enable_timing=False):
            super().__init__()
            self.time = 0.0

        def record(self, stream=None):
            import time
            self.time = time.perf_counter()

        def elapsed_time(self, other):
            return (other.time - self.time) * 1000

    cuda = _fake_cuda_namespace(TimedEvent)
    cuda.synchronize = lambda device=None: None
    proxy = _TorchProxy(cuda)
    device = torch.device("cpu")
    rfft = doctor._torch_rfft(proxy, device)
    assert rfft["passed"] and rfft["float32"]["max_relative_error"] > rfft["float64"]["max_relative_error"]
    matmul = doctor._matmul_throughput(proxy, device)
    assert matmul["float32"]["gflops"] > 0 and matmul["float64"]["gflops"] > 0
    parity = doctor._joint_parity("cpu")
    assert parity["passed"] and parity["device"]["loss_absolute_difference"] == 0.0
