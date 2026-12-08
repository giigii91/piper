"""Validity of RHO_F (frequency error correlation mixture) outside its calibration: empirical spread of the
GLS frequency slope / curvature of one component over independent noise realisations vs the predicted SE,
for signals, windows and SNRs not used to choose RHO_F; and with RHO_F = 0 / 0.2 for sensitivity.
usage: rho_f.py <repo> <out.json>"""
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1])
import phonolab.trajectory as tj
from phonolab.events import measure_events, segment_features
from phonolab.measurement import MeasureConfig
SR = 16000
t = np.arange(int(0.4 * SR)) / SR
SIGNALS = {
    "glide 900->1300": 900 + 1000 * t,
    "vibrato 6 Hz +-40": 1100 + 40 * np.sin(2 * np.pi * 6 * t),
    "nonlinear": 1000 + 300 * t ** 2 / 0.16,
    "steady 2300": np.full(len(t), 2300.0),
}
rows = []
for rho in (0.0, 0.10, 0.20):
    tj.RHO_F = rho
    for window in ("blackman-harris", "hann"):
        for res in (0.008, 0.032, 0.128):
            for snr in (15, 25, 40):
                for name, path in SIGNALS.items():
                    clean = 0.3 * np.sin(2 * np.pi * np.cumsum(path) / SR)
                    sigma = np.std(clean) * 10 ** (-snr / 20)
                    rng = np.random.default_rng(hash((name, res, snr, window)) % 2 ** 32)
                    vals = {"fs": [], "fs_se": [], "fc": [], "fc_se": []}
                    for r in range(16):
                        x = clean + rng.normal(0, sigma, len(t))
                        cfg = MeasureConfig(resolutions_s=(res,), window=window)
                        f = segment_features(measure_events(x, SR, 0, len(x), "isolated", cfg))
                        key = f"isolated:res{res * 1000:g}:crank1:"
                        for k in vals:
                            v = f.get(key + k)
                            vals[k].append(v[1] if v else np.nan)
                    row = {"rho_f": rho, "window": window, "res": res, "snr": snr, "signal": name}
                    for q in ("fs", "fc"):
                        v, s = np.array(vals[q]), np.array(vals[q + "_se"])
                        ok = np.isfinite(v) & np.isfinite(s)
                        if ok.sum() >= 8:
                            row[q] = {"n": int(ok.sum()), "sd": float(np.std(v[ok], ddof=1)),
                                      "se_rms": float(np.sqrt(np.mean(s[ok] ** 2))),
                                      "ratio": float(np.std(v[ok], ddof=1) / np.sqrt(np.mean(s[ok] ** 2)))}
                    rows.append(row)
                    print(rho, window, res, snr, name, {q: round(row[q]["ratio"], 2) for q in ("fs", "fc") if q in row}, flush=True)
json.dump(rows, open(sys.argv[2], "w"), indent=1)
