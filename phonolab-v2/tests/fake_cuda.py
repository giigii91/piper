"""A deferred-execution CuPy stand-in for testing stream, event and pinned-buffer logic without a GPU.

Copies and kernels are queued on their stream and run only when the code
waits for them (``Event.synchronize``, ``Stream.synchronize``). Host->device
copies read the host buffer when they run, not when they are issued, and
device->host copies write the host buffer when they run. Code that reuses a
pinned buffer, or reads a result, before waiting for the corresponding event
therefore produces wrong numbers here, as it could on a real device.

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
    def __init__(self, *args, **kwargs):
        self.stream, self.mark = None, 0

    def record(self, stream=None):
        self.stream = stream or current_stream()
        self.mark = self.stream.enqueued

    def query(self):
        return self.stream is None or self.stream.executed >= self.mark

    def synchronize(self):
        if self.stream is not None:
            self.stream.run_until(self.mark)


class ndarray:
    def __init__(self, data):
        self.data = data
        self.shape, self.dtype = data.shape, data.dtype

    def set(self, host, stream=None):
        (stream or current_stream()).enqueue(lambda: np.copyto(self.data, host))

    def get(self, stream=None, out=None):
        stream = stream or current_stream()
        if out is None:
            stream.synchronize()
            return self.data.copy()
        stream.enqueue(lambda: np.copyto(out, self.data))
        return out


def make(device_count=1, *, capability=(5, 0), runtime=12060, memory=2 * 1024 ** 3, fail_rows=None):
    """A module object shaped like ``cupy``; ``fail_rows``: rfft of more rows raises out of memory."""
    state = {"rfft_calls": 0, "pinned_bytes": 0, "launched_rows": []}

    def empty(shape, dtype=np.float64):
        return ndarray(np.empty(shape, dtype=dtype))

    def rfft(array, axis=-1):
        if fail_rows is not None and array.shape[0] > fail_rows:
            raise OutOfMemoryError("simulated cuFFT allocation failure")
        shape = list(array.shape)
        shape[axis] = shape[axis] // 2 + 1
        dtype = np.complex64 if array.dtype == np.float32 else np.complex128
        out = ndarray(np.empty(shape, dtype=dtype))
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
        asarray=lambda values: ndarray(np.array(values)),
        asnumpy=lambda values: values.get() if isinstance(values, ndarray) else np.asarray(values),
        state=state)
    return module
