"""CPU benchmark (one thread): old vs new interval measurement on a 3 s synthetic source with 30 segments."""
import sys, time, json, os
sys.path.insert(0, sys.argv[1])
import numpy as np
from phonolab import surfaces
from phonolab.measurement import MeasureConfig, analyze
from phonolab.tracking import describe
NEW = hasattr(surfaces, "measure_interval")
R = 16000
rng = np.random.default_rng(0)
t = np.arange(3 * R) / R
x = 0.2 * np.cos(2 * np.pi * (300 * t + 40 * t * t)) + 0.1 * np.cos(2 * np.pi * 1700 * t) + 0.01 * rng.standard_normal(len(t))
bounds = np.linspace(0, len(t), 31).astype(int)
segs = list(zip(bounds[:-1], bounds[1:]))
cfg = MeasureConfig()
res = {}
def timed(f, repeat=2):
    best = 1e9
    for _ in range(repeat):
        t0 = time.process_time(); f(); best = min(best, time.process_time() - t0)
    return best
if NEW:
    from phonolab.measurement import analyze_interior
    res["internal_30_segments_s"] = timed(lambda: [surfaces.measure_interval(x, R, a, b, "internal", cfg) for a, b in segs])
    res["isolated_30_segments_s"] = timed(lambda: [surfaces.measure_interval(x, R, a, b, "isolated", cfg) for a, b in segs])
    def ctx():
        an = analyze(x, R, cfg); d = describe(an)
        [surfaces.interval_descriptors(an, a / R, b / R, "context", description=d) for a, b in segs]
    res["context_30_segments_s"] = timed(ctx)
    def stream():
        from phonolab.causal import StreamAnalyzer
        c = MeasureConfig(alignment="causal")
        s = StreamAnalyzer(R, c)
        for i in range(0, len(x), 1600):
            s.push(x[i:i + 1600])
        v = s.analysis_view()
    try:
        res["stream_3s_s"] = timed(stream, 1)
    except Exception as e:
        res["stream_error"] = repr(e)
else:
    def one(mode):
        if mode == "isolated":
            for a, b in segs:
                an = analyze(x[a:b], R, cfg); surfaces.interval_descriptors(an, 0, (b - a) / R, "isolated", description=describe(an))
        else:
            an = analyze(x, R, cfg); d = describe(an)
            [surfaces.interval_descriptors(an, a / R, b / R, mode, description=d) for a, b in segs]
    res["internal_30_segments_s"] = timed(lambda: one("internal"))
    res["isolated_30_segments_s"] = timed(lambda: one("isolated"))
    res["context_30_segments_s"] = timed(lambda: one("context"))
print(json.dumps(res))
