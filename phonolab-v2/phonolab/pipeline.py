"""Overlapped data movement: prefetching, double buffering, CUDA streams and pinned memory.

Every construct here changes *when* work happens, never *what* is computed:
the same batches, in the same order, go through the same transforms, so the
results are bit-identical to the sequential path (verified in
``tests/test_pipeline_overlap.py`` with a CUDA simulator whose copies and
kernels run only when the code waits for them, which turns any missing
synchronization into wrong numbers).

* ``Prefetcher`` - ordered background production (decode and resample the
  next recordings while the current one is analysed).
* ``pipelined_batches`` - three-stage batch loop: the host prepares batch
  k+1 while batch k is in flight, results are committed in order, and an
  out-of-memory error drains the pipeline and halves the batch exactly like
  ``hardware.retry_batches``.
* ``ThreadOverlap`` - CPU in-flight stage: the FFT of batch k runs on a
  worker thread (pocketfft releases the GIL) while the main thread builds the
  frames of batch k+1.
* ``StreamedRFFT`` - CUDA in-flight stage: per device, two slots, each with a
  pinned input buffer, a pinned output buffer, a non-blocking stream and a
  completion event. Host->device copy, cuFFT and device->host copy of one
  slot run on its stream while the host fills the other slot. A slot is
  rewritten only after its event has completed. The device->host copy is
  issued with ``blocking=False`` where CuPy accepts it: ``ndarray.get`` blocks
  the host by default, which would serialize ``launch`` with the transfer.
* ``event_done`` - non-blocking completion test for both event APIs: CuPy
  events expose a ``done`` property, PyTorch events a ``query()`` method.
"""

from __future__ import annotations

from collections import deque
from concurrent.futures import ThreadPoolExecutor
import os
import threading
import weakref

import numpy as np


_MODE = os.environ.get("PHONOLAB_PIPELINE", "auto")


def mode():
    """Process-wide pipeline mode: ``auto`` (overlap where available) or ``off`` (sequential)."""
    return _MODE


def set_mode(value):
    global _MODE
    if value not in ("auto", "off"):
        raise ValueError("pipeline must be auto or off")
    _MODE = value


class Prefetcher:
    """Iterate ``function(item)`` in order, computing up to ``depth`` items ahead on one thread.

    Exceptions are raised at the position of the item that produced them.
    Closing the iterator early cancels the work that has not started.
    """

    def __init__(self, function, items, depth=2):
        if depth < 1:
            raise ValueError("depth must be positive")
        self.function, self.items, self.depth = function, items, depth

    def __iter__(self):
        items = iter(self.items)
        pending = deque()
        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="phonolab-prefetch")
        try:
            for item in items:
                pending.append(executor.submit(self.function, item))
                if len(pending) >= self.depth:
                    break
            while pending:
                result = pending.popleft().result()
                for item in items:
                    pending.append(executor.submit(self.function, item))
                    break
                yield result
        finally:
            for future in pending:
                future.cancel()
            executor.shutdown(wait=True, cancel_futures=True)


def pipelined_batches(total, batch_size, prepare, launch, finish, commit, *, depth=2,
                      oom_types=(MemoryError,), release=None, drain=None):
    """Process ``[0, total)`` in batches with ``depth`` batches in flight; return the number of OOM retries.

    ``prepare(start, stop)`` runs on the host and returns the batch input;
    ``launch(start, stop, prepared)`` starts the transform and returns a token;
    ``finish(token)`` waits for it and returns the values; ``commit(start, stop,
    values)`` stores them. Batches are committed strictly in order and only
    when complete. On an out-of-memory error, ``drain()`` waits for or
    abandons the batches in flight, ``release()`` frees caches, the batch
    size is halved and processing restarts at the first uncommitted row.
    """
    if total < 0 or batch_size < 1 or depth < 1:
        raise ValueError("Invalid batch range")
    cursor = retries = 0
    while cursor < total:
        in_flight = deque()
        position = cursor
        try:
            while cursor < total:
                while position < total and len(in_flight) < depth:
                    stop = min(total, position + batch_size)
                    in_flight.append((position, stop, launch(position, stop, prepare(position, stop))))
                    position = stop
                start, stop, token = in_flight.popleft()
                values = finish(token)
                commit(start, stop, values)
                del values
                cursor = stop
        except oom_types:
            if drain is not None:
                drain()
            if min(batch_size, total - cursor) == 1:
                raise
            batch_size = max(1, min(batch_size, total - cursor) // 2)
            retries += 1
            if release is not None:
                release()
    return retries


class ThreadOverlap:
    """CPU in-flight stage: ``launch`` submits ``transform(frames)`` to one worker thread."""

    def __init__(self, transform):
        self.transform = transform
        self._executor = None
        self._lock = threading.Lock()

    def _pool(self):
        with self._lock:
            if self._executor is None:
                self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="phonolab-fft")
                weakref.finalize(self, self._executor.shutdown, wait=False)
            return self._executor

    def launch(self, frames):
        return self._pool().submit(self.transform, frames)

    @staticmethod
    def finish(token):
        return token.result()

    @staticmethod
    def drain(tokens=()):
        for token in tokens:
            try:
                token.result()
            except BaseException:
                pass


def event_done(event):
    """True when every operation recorded before ``event`` has completed, without waiting.

    CuPy (``cupy.cuda.Event``) exposes completion as the ``done`` property and
    has no ``query`` method; PyTorch (``torch.cuda.Event``) exposes ``query()``.
    On the user's Quadro M1000M (CC 5.0) with CuPy, the earlier ``query()``
    call failed and ``done`` made the doctor pass all nine checks.
    """
    done = getattr(event, "done", None)
    if done is not None and not callable(done):
        return bool(done)
    query = getattr(event, "query", None)
    if callable(query):
        return bool(query())
    raise TypeError(f"{type(event).__name__} has neither a done property nor a query() method")


def async_download(array, stream, out, state):
    """Device->host copy of ``array`` into pinned ``out`` on ``stream``; return True if it is asynchronous.

    CuPy copies without blocking the host only with ``blocking=False``;
    versions without that argument always block (still correct, the
    stream work is then complete when ``launch`` returns). ``state`` caches the
    answer: ``{"async": None | bool}``.
    """
    if state.get("async") is not False:
        try:
            array.get(stream=stream, out=out, blocking=False)
        except TypeError as error:
            if "blocking" not in str(error):
                raise
            state["async"] = False
        else:
            state["async"] = True
            return True
    array.get(stream=stream, out=out)
    return False


def pinned_empty(cupy, count, dtype):
    """A NumPy view of page-locked host memory (owned by the returned array's base)."""
    dtype = np.dtype(dtype)
    memory = cupy.cuda.alloc_pinned_memory(max(1, count) * dtype.itemsize)
    return np.frombuffer(memory, dtype=dtype, count=count)


def _as_memory_error(error, cupy):
    message = str(error)
    if isinstance(error, getattr(cupy.cuda.memory, "OutOfMemoryError", ())) or (
            "CUFFT_ALLOC_FAILED" in message or "CUDA_ERROR_OUT_OF_MEMORY" in message or "out of memory" in message):
        return MemoryError(message)
    return None


class StreamedRFFT:
    """Double-buffered host->device->host real FFT along axis 1, one instance per CUDA device."""

    def __init__(self, cupy, device_id, stats=None):
        self.cupy, self.device_id = cupy, device_id
        self.stats = stats if stats is not None else {}
        self.slots = [{"stream": None, "host_in": None, "host_out": None, "done": None, "keep": None}
                      for _ in range(2)]
        self.next = 0
        self._download = {"async": None}

    def _buffer(self, slot, key, count, dtype):
        buffer = slot[key]
        if buffer is None or buffer.size < count or buffer.dtype != np.dtype(dtype):
            buffer = slot[key] = pinned_empty(self.cupy, count, dtype)
        return buffer

    def launch(self, frames):
        cupy = self.cupy
        slot = self.slots[self.next]
        self.next ^= 1
        frames = np.asarray(frames)
        out_shape = (frames.shape[0], frames.shape[1] // 2 + 1, *frames.shape[2:])
        out_dtype = np.complex64 if frames.dtype == np.float32 else np.complex128
        with cupy.cuda.Device(self.device_id):
            if slot["done"] is not None:
                # The previous use of this slot must have finished reading host_in and writing host_out.
                if not event_done(slot["done"]):
                    self.stats["stream_slot_waits"] = self.stats.get("stream_slot_waits", 0) + 1
                slot["done"].synchronize()
                slot["keep"] = None
            if slot["stream"] is None:
                slot["stream"] = cupy.cuda.Stream(non_blocking=True)
            host_in = self._buffer(slot, "host_in", frames.size, frames.dtype)[:frames.size].reshape(frames.shape)
            np.copyto(host_in, frames)
            host_out = self._buffer(slot, "host_out", int(np.prod(out_shape)), out_dtype)[
                :int(np.prod(out_shape))].reshape(out_shape)
            stream = slot["stream"]
            try:
                with stream:
                    device_in = cupy.empty(frames.shape, dtype=frames.dtype)
                    device_in.set(host_in, stream=stream)
                    device_out = cupy.fft.rfft(device_in, axis=1)
                    asynchronous = async_download(device_out, stream, host_out, self._download)
                    done = cupy.cuda.Event()
                    done.record(stream)
            except Exception as error:
                converted = _as_memory_error(error, cupy)
                if converted is not None:
                    raise converted from error
                raise
            slot["done"], slot["keep"] = done, (device_in, device_out)
        self.stats["stream_launches"] = self.stats.get("stream_launches", 0) + 1
        self.stats["pinned_upload_bytes"] = self.stats.get("pinned_upload_bytes", 0) + frames.nbytes
        key = "async_downloads" if asynchronous else "blocking_downloads"
        self.stats[key] = self.stats.get(key, 0) + 1
        # The token carries this launch's own event: the slot may be relaunched before finish.
        return done, host_out

    def finish(self, token):
        done, host_out = token
        with self.cupy.cuda.Device(self.device_id):
            done.synchronize()
        return host_out

    def drain(self):
        with self.cupy.cuda.Device(self.device_id):
            for slot in self.slots:
                if slot["done"] is not None:
                    slot["done"].synchronize()
                slot["keep"] = None
