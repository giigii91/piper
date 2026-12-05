import time, sys, numpy as np
from phonolab.fourier import SpectralEngine, WindowSpec
rng = np.random.default_rng(0)
samples = rng.standard_normal((16000 * 4, 1))
for size, hop in ((512, 16), (512, 1), (2048, 16)):
    spec = WindowSpec(size, 1, "hann", alignment="causal")
    anchors = np.arange(0, len(samples), hop)
    out = {}
    for mode in ("off", "auto", "off", "auto"):
        eng = SpectralEngine("cpu", cache_bytes=0, pipeline=mode)
        t = time.perf_counter(); c = eng.at(samples, 16000, spec, anchors).coefficients; el = time.perf_counter() - t
        out.setdefault(mode, []).append(el); out[mode + "_c"] = c; out[mode+"_p"] = eng.stats["pipelined_batches"]
    print(f"size {size} hop {hop}: off {min(out['off']):.3f}s auto {min(out['auto']):.3f}s  identical={np.array_equal(out['off_c'], out['auto_c'])} pipelined={out['auto_p']}/{out['off_p']}")
