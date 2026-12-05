"""stft_bench.py <label>: batched STFT median of 7 (cache off), overlap auto and off, plus a checksum."""
import sys, time, hashlib
import numpy as np
import phonolab
from phonolab.fourier import SpectralEngine, WindowSpec
x = np.random.default_rng(3).standard_normal(16000 * 4)
pcm = (x * 3000).astype(np.int16)
print(sys.argv[1], phonolab.__file__)
for name, audio in (("float64", x), ("int16", pcm)):
    for size, hop in ((256, 1), (512, 1), (512, 16), (2048, 4), (2048, 16)):
        for mode in ("auto", "off"):
            spec = WindowSpec(size, hop, "hann", "causal")
            engine = SpectralEngine("cpu", cache_bytes=0, pipeline=mode, max_memory=2 << 30)
            engine.stft(audio[:4000], 16000, spec)
            times = []
            for _ in range(7):
                engine.clear_cache()
                t = time.perf_counter()
                values = engine.stft(audio, 16000, spec).coefficients
                times.append(time.perf_counter() - t)
            digest = hashlib.sha1(values.tobytes()).hexdigest()[:12]
            print(f"{name:7s} N={size:4d} hop={hop:2d} {mode:4s} {np.median(times):.4f} s  sha1 {digest}", flush=True)
