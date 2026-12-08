import sys; sys.path.insert(0, sys.argv[1])
import numpy as np
from phonolab.causal import StreamAnalyzer
from phonolab.measurement import MeasureConfig, analyze
from phonolab.tracking import describe
R = 16000; t = np.arange(int(0.6 * R)) / R
x = 0.3*np.cos(2*np.pi*1000*t) + 0.25*np.cos(2*np.pi*1080*t)
h = len(t)//2
x[:h] += 0.3*np.cos(2*np.pi*1200*t[:h] + 80/6*np.sin(2*np.pi*6*t[:h]))
config = MeasureConfig(alignment="causal", resolutions_s=(0.008, 0.016, 0.064))
off = describe(analyze(x, R, config))
s = StreamAnalyzer(R, config, history="full"); rng = np.random.default_rng(3); p = 0
while p < len(x):
    n = int(rng.integers(1, 700)); s.push(x[p:p+n]); p += n; s.drain()
s.finish(); on = s.describe()
def walk(a, b, path):
    if isinstance(a, dict):
        for k in a: yield from walk(a[k], b[k], path + "/" + str(k))
    elif isinstance(a, list):
        for i, (u, v) in enumerate(zip(a, b)): yield from walk(u, v, path + f"[{i}]")
    elif isinstance(a, np.ndarray) and a.dtype.kind in "fiu":
        if a.shape == b.shape and a.size:
            d = np.nanmax(np.abs(a.astype(float) - b.astype(float))) if np.isfinite(a.astype(float)).any() else 0
            if d > 1e-9: yield path, d, int(np.sum(np.abs(a.astype(float)-b.astype(float)) > 1e-9))
    elif isinstance(a, (float, int)) and not isinstance(a, bool) and a is not None and b is not None:
        if abs(a - b) > 1e-9: yield path, abs(a - b), 1
out = list(walk(off, on, ""))
print(len(out)); import collections
print(collections.Counter(p.split("/")[-1] for p, _, _ in out).most_common(10)); print(out[:8])
