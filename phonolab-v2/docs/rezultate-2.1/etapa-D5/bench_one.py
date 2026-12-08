"""One-thread CPU / peak memory benchmark of one code tree on a 3 s synthetic source (subprocess per tree).
usage: bench_one.py <repo> <out.json>"""
import json, resource, sys, time
sys.path.insert(0, sys.argv[1])
import numpy as np
from phonolab.measurement import MeasureConfig, analyze
from phonolab.tracking import describe

R = 16000
rng = np.random.default_rng(0)
t = np.arange(3 * R) / R
x = (0.2 * np.cos(2 * np.pi * (300 * t + 40 * t * t)) + 0.1 * np.cos(2 * np.pi * (1700 * t + 0.3 * np.sin(2 * np.pi * 5 * t)))
     + 0.05 * np.cos(2 * np.pi * 1780 * t) + 0.01 * rng.standard_normal(len(t)))
cfg = MeasureConfig()


def timed(f, repeat=2):
    best, out = 1e9, None
    for _ in range(repeat):
        t0 = time.process_time(); out = f(); best = min(best, time.process_time() - t0)
    return best, out


res = {"audio_s": 3.0, "resolutions_s": list(cfg.resolutions_s)}
res["analyze_describe_s"], d = timed(lambda: describe(analyze(x, R, cfg)))
res["clean_points"] = int(sum(int(np.sum(tr["arrays"]["flags"] == 0)) for r in d["resolutions"] for tr in r["tracks"]))
try:
    from phonolab.causal import StreamAnalyzer

    def stream():
        s = StreamAnalyzer(R, MeasureConfig(alignment="causal"))
        for k in range(0, len(x), 160):          # 10 ms chunks
            s.push(x[k:k + 160])
        s.finish()
        return s.retained()
    res["stream_10ms_chunks_s"], retained = timed(stream, 1)
    res["stream_realtime_factor"] = res["stream_10ms_chunks_s"] / 3.0
    res["stream_retained"] = {k: (v if not isinstance(v, (list, dict)) else str(v)[:200]) for k, v in retained.items()}
except Exception as e:  # noqa: BLE001
    res["stream_error"] = repr(e)
try:
    from phonolab.tracking import latency_report
    res["latency"] = [r for r in latency_report(MeasureConfig(alignment="causal"), R)
                      if r.get("quantity") in ("local_measurement_final", "multiresolution_confirmation")]
except Exception as e:  # noqa: BLE001
    res["latency_error"] = repr(e)
try:
    from phonolab.events import measure_events, segment_features
    a, b = int(0.5 * R), int(0.8 * R)            # a 300 ms segment
    res["events_segment_300ms_s"], feats = timed(lambda: segment_features(measure_events(x, R, a, b, "isolated", cfg)))
    res["events_features"] = len(feats)
except Exception as e:  # noqa: BLE001
    res["events_error"] = repr(e)
res["max_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
json.dump(res, open(sys.argv[2], "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k not in ("latency", "stream_retained")}, default=str))
