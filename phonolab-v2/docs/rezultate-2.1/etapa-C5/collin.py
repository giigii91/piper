"""INTERFERENCE (reassignment collinearity > tolerance) on ONE stationary tone in white noise: share of peaks
flagged vs peak SNR and resolution -- the flag's false-alarm rate when there is no second component."""
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1])
from phonolab.measurement import MeasureConfig, analyze, INTERFERENCE
rate = 16000
rng = np.random.default_rng(3)
t = np.arange(int(1.0 * rate)) / rate
out = {}
for snr in (10, 15, 20, 25, 30, 40, 50, 60, 80):
    x = 0.1 * np.cos(2 * np.pi * 1000.37 * t + 0.3)
    sigma = 0.1 / np.sqrt(2) / 10 ** (snr / 20)
    x = x + rng.normal(0, sigma, len(t))
    a = analyze(x, rate, MeasureConfig())
    row = {}
    for r in a.resolutions:
        p = r.peaks()
        on = np.abs(p.frequency - 1000.37) < 2 * r.bin_hz
        f = p.flags[on]
        row[r.spec.size] = {"peaks": int(on.sum()), "interference": float(np.mean((f & INTERFERENCE) != 0)) if on.any() else None,
                            "collinearity_median": float(np.median(p.collinearity[on])) if on.any() else None,
                            "peak_snr_median": float(np.median(p.snr_db[on])) if on.any() else None}
    out[snr] = row
    print(snr, {k: (v["interference"] and round(v["interference"], 3), v["collinearity_median"] and round(v["collinearity_median"], 5), v["peak_snr_median"] and round(v["peak_snr_median"],1)) for k, v in row.items()}, flush=True)
json.dump(out, open(sys.argv[2], "w"), indent=1)
