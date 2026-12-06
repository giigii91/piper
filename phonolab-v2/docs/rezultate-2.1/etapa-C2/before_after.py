"""Defects of 1ff62f1 reproduced on the old and the new code (path given as argv[1])."""
import sys, json
sys.path.insert(0, sys.argv[1])
import numpy as np
from phonolab import surfaces
from phonolab.measurement import MeasureConfig, analyze
from phonolab.tracking import describe
NEW = hasattr(surfaces, "measure_interval")
R = 16000

def measure(x, start, stop, mode, config):
    if NEW:
        m = surfaces.measure_interval(x, R, start, stop, mode, config)
        return dict(zip(m.names, zip(m.states.tolist(), m.values.tolist())))
    a = analyze(x, R, config)
    names, values, states = surfaces.interval_descriptors(a, start / R, stop / R, mode, description=describe(a))
    return dict(zip(names, zip(states.tolist(), values.tolist())))

out = {}
t = np.arange(int(0.5 * R)) / R
# 3a. energy with DC + Nyquist content (exact = time-domain windowed mean square)
x = 0.3 * np.cos(2 * np.pi * 1234.5 * t + 0.4) + 0.05 + 0.04 * np.cos(np.pi * R * t)
cfg = MeasureConfig(resolutions_s=(0.004, 0.016, 0.064))
m = measure(x, 1600, 6400, "internal", cfg)
exact = 10 * np.log10(0.045 + 0.05 ** 2 + 0.04 ** 2)
out["energy_dc_nyquist_error_db"] = {ms: abs(m[f"internal:res{ms}:energy_db"][1] - exact) for ms in (4, 16, 64)}
# 3b. white noise below the raw floor: distributed regions
rng = np.random.default_rng(3)
from phonolab.measurement import analyze as an
probe = an(rng.standard_normal(4000), R, MeasureConfig(resolutions_s=(0.016,))).resolutions[0]
sigma = np.sqrt(0.1 * probe.absolute_floor / np.sum(probe.window ** 2))
noise = sigma * rng.standard_normal(8000)
m = measure(noise, 1000, 7000, "internal", MeasureConfig(resolutions_s=(0.016,)))
out["noise_below_floor_regions_per_frame"] = m["internal:res16:regions_per_frame"]
# 4. energy slope with a 30 ms gap (truth without gap: 17.37 dB/s)
y = 0.3 * np.exp(2.0 * t) * np.cos(2 * np.pi * 900 * t)
y[int(0.24 * R):int(0.27 * R)] = 0
m = measure(y, 1600, 6400, "internal", MeasureConfig(resolutions_s=(0.004, 0.016)))
out["gap_energy_slope_res4 (truth 17.37 without gap)"] = m["internal:res4:energy_slope_db_per_s"]
out["gap_centroid_slope_res4"] = m["internal:res4:centroid_slope_hz_per_s"]
# 5. cross-resolution energy change on exponential AM (exact: window smoothing term)
alpha = 8.0
z = 0.2 * np.exp(alpha * t[:int(0.3 * R)]) * np.cos(2 * np.pi * 900 * t[:int(0.3 * R)])
cfg2 = MeasureConfig(resolutions_s=(0.004, 0.064))
from phonolab.fourier import WindowSpec, window_values
ex = []
for size in (64, 1024):
    w2 = window_values(WindowSpec(size, 1, "blackman-harris")) ** 2
    tau = (np.arange(size) - size // 2) / R
    ex.append(10 * np.log10(np.sum(w2 * np.exp(2 * alpha * tau)) / np.sum(w2)))
m = measure(z, 800, 2400, "internal", cfg2)
out["am_energy_change_x4-64"] = {"exact": ex[1] - ex[0], "measured": m["internal:x4-64:energy_change_db"]}
# 5b. peak persistence of a stationary tone in an 81 ms interval
tone = 0.3 * np.cos(2 * np.pi * 1000 * t + 0.3)
m = measure(tone, 800, 2100, "internal", cfg2)
out["stationary_tone_peak_persistence_x4-64"] = m["internal:x4-64:peak_persistence"]
# 6. states: -110 dBFS, two tones inside one 8 ms lobe
quiet = 10 ** (-110 / 20) * np.cos(2 * np.pi * 1000 * t)
m = measure(quiet, 800, 5600, "internal", MeasureConfig())
out["minus110dB_states"] = {k: sum(1 for s, _ in m.values() if s == k) for k in (0, 1, 2)}
close = 0.3 * np.cos(2 * np.pi * 1000 * t + 0.3) + 0.2 * np.cos(2 * np.pi * 1140 * t + 0.3)
m = measure(close, 1600, 6400, "internal", MeasureConfig(resolutions_s=(0.008, 0.064)))
out["close_tones_res8_track_ratio"] = m["internal:res8:track_ratio"]
out["close_tones_res64_track_ratio"] = m["internal:res64:track_ratio"]
# 7. pseudo-replication: the table of tests/test_stage_c2.py::_stat_table (seed 1)
from phonolab.context import ContextTable, context_dependence
rng = np.random.default_rng(1)
meta, vals = [], []
groups = np.array(["p", "t", "k"])
for source in range(24):
    offset = rng.normal(0, 1.0)
    mix = np.array([0.8, 0.1, 0.1]) if source % 3 == 0 else np.array([0.1, 0.1, 0.8]) if source % 3 == 1 else np.array([1 / 3] * 3)
    for _ in range(30):
        neighbour = rng.choice(groups, p=mix)
        level = offset + 0.8 * (mix[0] - mix[2])
        duration = rng.uniform(0.05, 0.15)
        vals.append(level + 0.3 * rng.standard_normal())
        meta.append({"label": "a", "prev": str(neighbour), "next": "#", "split": "train", "source": f"rec{source}",
                     "source_record_id": f"rec{source}", "duration_s": duration})
vals = np.asarray(vals)[:, None]
table = ContextTable(["internal:res16:value"], vals, np.ones(vals.shape, dtype=np.int8), meta)
r = context_dependence(table, side=("prev",), permutations=199)
test = r["tests"][0]
out["pseudo_replication"] = {k: test.get(k) for k in ("p_value", "permutation_p", "context_dependent", "verdict", "p_used",
                                                      "naive_p_f", "partial_eta_squared", "eta_squared_ci95", "eta_squared")}
print(json.dumps(out, indent=1, default=float))
