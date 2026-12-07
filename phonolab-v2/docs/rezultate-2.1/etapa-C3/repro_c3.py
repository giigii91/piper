"""Reproduce the three defects reported on 88ded3a. argv[1] = repo path."""
import sys, json
sys.path.insert(0, sys.argv[1])
import numpy as np
from phonolab import surfaces
from phonolab.measurement import MeasureConfig, analyze, UNRESOLVED
from phonolab.context import neighbour_effect
out = {}
# 1. AR(1) null, 20 sources x 40, A = first 20, B = last 20, duration constant 70 ms
def ar1(n, rho, rng):
    e = rng.standard_normal(n); x = np.empty(n); x[0] = e[0] / np.sqrt(1 - rho ** 2) if rho < 1 else e[0]
    x[0] = rng.standard_normal()
    for i in range(1, n):
        x[i] = rho * x[i - 1] + np.sqrt(1 - rho ** 2) * e[i]
    return x
rng = np.random.default_rng(20261206)
for rho in ((0.0, 0.9, 0.95) if len(sys.argv) < 3 else ()):
    fp_main, fp_f, ok = 0, 0, 0
    for _ in range(100):
        y = np.concatenate([ar1(40, rho, rng) for _ in range(20)])
        groups = np.tile(np.array(["A"] * 20 + ["B"] * 20), 20)
        sources = np.repeat([f"s{i}" for i in range(20)], 40)
        import inspect
        if "covariates" in inspect.signature(neighbour_effect).parameters:
            r = neighbour_effect(y, groups, sources, {"duration": np.full(800, 0.07)}, bootstrap=199, effect_bootstrap=0, rng=rng)
        else:
            r = neighbour_effect(y, groups, sources, np.full(800, 0.07), permutations=199, bootstrap=0, rng=rng)
        p_main = r.get("p_value", r.get("p_permutation"))
        fp_main += p_main <= 0.05
        fp_f += r.get("p_f", 1) <= 0.05
        ok += bool(r.get("assumptions_ok", False))
    out[f"ar1_rho{rho}"] = {"false_positives_main": int(fp_main), "false_positives_F": int(fp_f), "assumptions_ok": ok}
# 2. long track with clean points at frames [2,3,7,8,12]
R = 16000
t = np.arange(R // 2) / R
x = 0.3 * np.cos(2 * np.pi * 1000 * t)
an = analyze(x, R, MeasureConfig(resolutions_s=(0.016,)))
res = an.resolutions[0]
frames = np.arange(20, 40)
pts = np.arange(20, 33)
clean_at = {22, 23, 27, 28, 32}
flags = np.array([0 if f in clean_at else UNRESOLVED for f in pts])
track = {"arrays": {"frame": pts, "flags": flags, "frequency": np.full(len(pts), 1000.0), "amplitude": np.full(len(pts), 0.3)},
         "frequency": {"slope_hz_per_s": np.zeros(len(pts))}}
m = surfaces.surface_descriptors(res, frames, tracks=[track], peaks=res.peaks(), frame_count=len(res.anchors))
d = m.as_dict()
out["long_tracks_clean_frames_2_3_7_8_12"] = d["long_tracks"]
out["continuity_2_3_7_8_12"] = {k: d[k] for k in ("clean_track_points", "max_consecutive_clean_points", "clean_track_duration_ms",
    "max_continuous_duration_ms", "track_interruptions", "interruption_duration_ms", "track_coverage") if k in d}
# 3. peak persistence 16 vs 64 ms, long peaks all UNRESOLVED
an = analyze(np.cos(2 * np.pi * 1000 * np.arange(R) / R) * 0.3, R, MeasureConfig(resolutions_s=(0.016, 0.064)))
s, l = an.resolutions
fs = surfaces.select_frames(s, 0.2, 0.8, "context"); fl = surfaces.select_frames(l, 0.2, 0.8, "context")
ps, pl = s.peaks(), l.peaks()
m1 = surfaces.cross_resolution(s, l, fs, fl, peaks_short=ps, peaks_long=pl).as_dict()
import copy
pl2 = copy.copy(pl)
try:
    pl2 = type(pl)(**{k: getattr(pl, k) for k in pl.__dataclass_fields__})
except Exception:
    pass
pl2.flags = np.asarray(pl.flags) | UNRESOLVED
m2 = surfaces.cross_resolution(s, l, fs, fl, peaks_short=ps, peaks_long=pl2).as_dict()
out["peak_persistence_clean"] = m1["peak_persistence"]
out["peak_persistence_long_unresolved"] = m2["peak_persistence"]
keys = ("peak_persistence_coverage", "peak_persistence_excluded", "peak_persist_confirmed", "peak_absence_confirmed", "clean_peak_persistence")
out["persistence_clean_details"] = {k: m1[k] for k in keys if k in m1}
out["persistence_unresolved_details"] = {k: m2[k] for k in keys if k in m2}
print(json.dumps(out, indent=1, default=str))
