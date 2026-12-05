"""A deferred-execution CuPy stand-in for testing stream, event and pinned-buffer logic without a GPU.

Copies and kernels are queued on their stream and run only when the code
waits for them (``Event.synchronize``, ``Stream.synchronize``). Host->device
copies read the host buffer when they run, not when they are issued, and
device->host copies write the host buffer when they run. Code that reuses a
pinned buffer, or reads a result, before waiting for the corresponding event
therefore produces wrong numbers here, as it could on a real device.

The API follows CuPy where it differs from PyTorch: ``Event`` exposes
completion as the ``done`` property and has no ``query()`` (a call to it
raises ``AttributeError``, as on the Quadro M1000M run reported by the user),
and ``ndarray.get(stream=..., out=...)`` blocks the host until the copy has
run unless ``blocking=False`` is passed. ``make(legacy_get=True)`` models a
CuPy without the ``blocking`` argument. ``TorchEvent`` is the PyTorch-shaped
event (``query()``) for code paths that use ``torch.cuda.Event``.

Nothing here measures performance or exercises a real driver.
"""

from collections import deque
import contextlib
import threading
import types

import numpy as np
from scipy import fft as scipy_fft


class OutOfMemoryError(MemoryError):
    pass


class Stream:
    def __init__(self, non_blocking=False, null=False):
        self.queue = deque()
        self.enqueued = self.executed = 0
        self.non_blocking, self.null = non_blocking, null

    def enqueue(self, operation):
        self.queue.append(operation)
        self.enqueued += 1

    def run_until(self, mark):
        while self.executed < mark:
            self.queue.popleft()()
            self.executed += 1

    def synchronize(self):
        self.run_until(self.enqueued)

    def __enter__(self):
        current_stream()  # creates this thread's stream stack
        _current.stack.append(self)
        return self

    def __exit__(self, *exc):
        _current.stack.pop()

    def wait_event(self, event):
        event.synchronize()


_current = threading.local()
NULL = Stream(null=True)


def current_stream():
    stack = getattr(_current, "stack", None)
    if stack is None:
        stack = _current.stack = []
    return stack[-1] if stack else NULL


class Event:
    """CuPy-shaped event: ``done`` property, ``record``, ``synchronize``; no ``query``."""

    def __init__(self, *args, **kwargs):
        self.stream, self.mark = None, 0

    def record(self, stream=None):
        self.stream = stream or current_stream()
        self.mark = self.stream.enqueued

    @property
    def done(self):
        return self.stream is None or self.stream.executed >= self.mark

    def synchronize(self):
        if self.stream is not None:
            self.stream.run_until(self.mark)


class TorchEvent(Event):
    """PyTorch-shaped event: ``query()`` instead of the ``done`` property."""

    done = None

    def query(self):
        return self.stream is None or self.stream.executed >= self.mark


class ndarray:
    def __init__(self, data):
        self.data = data
        self.shape, self.dtype = data.shape, data.dtype

    def set(self, host, stream=None):
        (stream or current_stream()).enqueue(lambda: np.copyto(self.data, host))

    def get(self, stream=None, order="C", out=None, blocking=True):
        """Like CuPy: blocks the host until the copy ran, unless ``blocking=False`` with ``out``."""
        stream = stream or current_stream()
        if out is None:
            stream.synchronize()
            return self.data.copy()
        stream.enqueue(lambda: np.copyto(out, self.data))
        if blocking:
            stream.synchronize()
        return out


class legacy_ndarray(ndarray):
    """A CuPy without the ``blocking`` argument: every copy into ``out`` blocks."""

    def get(self, stream=None, order="C", out=None):
        return super().get(stream=stream, order=order, out=out, blocking=True)


def make(device_count=1, *, capability=(5, 0), runtime=12060, memory=2 * 1024 ** 3, fail_rows=None,
         legacy_get=False):
    """A module object shaped like ``cupy``; ``fail_rows``: rfft of more rows raises out of memory."""
    state = {"rfft_calls": 0, "pinned_bytes": 0, "launched_rows": []}
    array_type = legacy_ndarray if legacy_get else ndarray

    def empty(shape, dtype=np.float64):
        return array_type(np.empty(shape, dtype=dtype))

    def rfft(array, axis=-1):
        if fail_rows is not None and array.shape[0] > fail_rows:
            raise OutOfMemoryError("simulated cuFFT allocation failure")
        shape = list(array.shape)
        shape[axis] = shape[axis] // 2 + 1
        dtype = np.complex64 if array.dtype == np.float32 else np.complex128
        out = array_type(np.empty(shape, dtype=dtype))
        state["rfft_calls"] += 1
        state["launched_rows"].append(array.shape[0])

        def run():
            out.data[...] = scipy_fft.rfft(array.data, axis=axis)

        current_stream().enqueue(run)
        return out

    def alloc_pinned_memory(nbytes):
        state["pinned_bytes"] += nbytes
        return bytearray(nbytes)

    props = {"major": capability[0], "minor": capability[1], "name": b"Simulated Quadro M1000M",
             "multiProcessorCount": 4, "memoryClockRate": 2500000, "memoryBusWidth": 128}
    runtime_module = types.SimpleNamespace(
        getDeviceCount=lambda: device_count, runtimeGetVersion=lambda: runtime, driverGetVersion=lambda: runtime,
        getDeviceProperties=lambda identifier: dict(props), memGetInfo=lambda: (memory // 2, memory))
    cuda = types.SimpleNamespace(
        runtime=runtime_module, Device=lambda identifier=0: contextlib.nullcontext(), Stream=Stream, Event=Event,
        alloc_pinned_memory=alloc_pinned_memory, get_current_stream=current_stream,
        memory=types.SimpleNamespace(OutOfMemoryError=OutOfMemoryError))
    plan_cache = types.SimpleNamespace(clear=lambda: None)
    module = types.SimpleNamespace(
        __version__="simulated", cuda=cuda, ndarray=ndarray, empty=empty,
        fft=types.SimpleNamespace(rfft=rfft, config=types.SimpleNamespace(get_plan_cache=lambda: plan_cache)),
        get_default_memory_pool=lambda: types.SimpleNamespace(free_all_blocks=lambda: None),
        asarray=lambda values: array_type(np.array(values)),
        asnumpy=lambda values: values.get() if isinstance(values, ndarray) else np.asarray(values),
        state=state)
    return module


# --------------------------------------------------------------------------- #
# Whole-research simulation: a CuPy whose device arrays are a distinct NumPy subclass.
# --------------------------------------------------------------------------- #

class DeviceArray(np.ndarray):
    """A "device" array: NumPy storage, but a distinct type with CuPy's transfer methods.

    Every NumPy function applied to a device array returns a device array, so
    the research code takes its device-resident branches (``isinstance(x,
    cupy.ndarray)``) and must move results to the host explicitly with
    ``get``/``asnumpy``. Operations run immediately (no stream deferral: the
    synchronization logic is covered by the deferred simulator above).
    Limitation: unlike CuPy, ``np.asarray(device_array)`` does not raise.
    """

    __array_priority__ = 100

    def __array_finalize__(self, obj):
        self.device_id = getattr(obj, "device_id", 0)

    @property
    def device(self):
        return types.SimpleNamespace(id=self.device_id)

    def __array_function__(self, func, types_, args, kwargs):
        result = super().__array_function__(func, tuple(np.ndarray if t is DeviceArray else t for t in types_),
                                            _plain(args), _plain(kwargs))
        return _device(result)

    def __array_ufunc__(self, ufunc, method, *inputs, **kwargs):
        if "out" in kwargs:
            kwargs["out"] = tuple(np.asarray(item).view(np.ndarray) for item in kwargs["out"])
        result = getattr(ufunc, method)(*_plain(inputs), **kwargs)
        return _device(result)

    def get(self, stream=None, order="C", out=None, blocking=True):
        host = np.array(self.view(np.ndarray), order=order)
        if out is None:
            return host
        np.copyto(out, host)
        return out

    def set(self, host, stream=None):
        np.copyto(self.view(np.ndarray), host)


def _plain(value):
    if isinstance(value, DeviceArray):
        return value.view(np.ndarray)
    if isinstance(value, tuple):
        return tuple(_plain(item) for item in value)
    if isinstance(value, list):
        return [_plain(item) for item in value]
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    return value


def _device(value):
    if isinstance(value, np.ndarray) and not isinstance(value, DeviceArray):
        return value.view(DeviceArray)
    if isinstance(value, tuple):
        return tuple(_device(item) for item in value)
    if isinstance(value, list):
        return [_device(item) for item in value]
    return value


def make_device(device_count=1, *, capability=(5, 0), runtime=12060, memory=2 * 1024 ** 3):
    """A ``cupy``-shaped module over ``DeviceArray`` for end-to-end research runs without a GPU."""
    base = make(device_count, capability=capability, runtime=runtime, memory=memory)
    state = base.state
    state["uploads"] = state["downloads"] = 0

    def asarray(values, dtype=None):
        if isinstance(values, DeviceArray):
            return values if dtype is None else values.astype(dtype)
        state["uploads"] += 1
        return np.array(np.asarray(values), dtype=dtype).view(DeviceArray)

    def asnumpy(values):
        if isinstance(values, DeviceArray):
            state["downloads"] += 1
            return values.get()
        return np.asarray(values)

    def rfft(array, n=None, axis=-1):
        state["rfft_calls"] += 1
        return _device(scipy_fft.rfft(_plain(array), n=n, axis=axis))

    module = types.ModuleType("cupy")
    module.__dict__.update(
        __version__="simulated-device", ndarray=DeviceArray, asarray=asarray, asnumpy=asnumpy, state=state,
        cuda=base.cuda, get_default_memory_pool=base.get_default_memory_pool,
        fft=types.SimpleNamespace(rfft=rfft, config=base.fft.config),
        linalg=types.SimpleNamespace(**{name: (lambda f: lambda *a, **k: _device(f(*_plain(a), **_plain(k))))(
            getattr(np.linalg, name)) for name in ("svd", "solve", "norm", "matrix_rank")}),
    )

    def factory(name):
        target = getattr(np, name)
        if not callable(target):
            return target

        def wrapped(*args, **kwargs):
            return _device(target(*_plain(args), **_plain(kwargs)))
        return wrapped

    module.__getattr__ = factory
    return module
