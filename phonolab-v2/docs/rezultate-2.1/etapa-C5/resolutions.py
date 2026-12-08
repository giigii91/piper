"""Every resolution 0.5-240 ms, two windows, alone vs inside the multiresolution: coverage and errors
against analytic truth; STFT reconstruction. usage: <repo> <out.json>"""
import json, sys, time
import numpy as np
sys.path.insert(0, sys.argv[1])
from phonolab.measurement import LOBE_HALF_WIDTH, MeasureConfig, analyze, reconstruction_error
from phonolab.tracking import describe
RATE = 16000
SIZES = (0.0005, 0.001, 0.002, 0.004, 0.008, 0.016, 0.032, 0.064, 0.128, 0.24)
t = np.arange(int(0.6 * RATE)) / RATE
SIGNALS = {
    "tone 4000 Hz": (0.3 * np.cos(2 * np.pi * 4000.3 * t + 0.4), lambda tt: 4000.3 + 0 * tt, None),
    "tone 1000 Hz": (0.3 * np.cos(2 * np.pi * 1000.3 * t + 0.4), lambda tt: 1000.3 + 0 * tt, None),
    "chirp 2000->5000 Hz": (0.3 * np.cos(2 * np.pi * (2000 * t + 0.5 * 5000 * t ** 2)), lambda tt: 2000 + 5000 * tt, None),
    "two tones 1000+1080 Hz": (0.3 * np.cos(2 * np.pi * 1000 * t) + 0.25 * np.cos(2 * np.pi * 1080 * t), None, "mixture"),
}
def stats(description, analysis, truth, kind, size):
    for result in description["resolutions"]:
        if result["size"] != size:
            continue
        times, freqs, flags, amps = [], [], [], []
        for track in result["tracks"]:
            a = track["arrays"]
            inside = (a["frame_time"] > 0.13) & (a["frame_time"] < 0.47)
            times.append(a["time"][inside]); freqs.append(a["frequency"][inside]); flags.append(a["flags"][inside])
        times, freqs, flags = (np.concatenate(v) if v else np.zeros(0) for v in (times, freqs, flags))
        flags = flags.astype(np.int64)
        res = [r for r in analysis.resolutions if r.spec.size == size][0]
        frames = np.sum((res.times > 0.13) & (res.times < 0.47))
        out = {"points": int(len(flags)), "clean": int(np.sum(flags == 0)), "frames": int(frames)}
        if kind == "mixture":
            out["flagged_unresolved_or_ambiguous"] = int(np.sum((flags & (32 | 128)) != 0))
        elif truth is not None and len(flags):
            ok = (flags == 0)
            err = np.abs(freqs[ok] - truth(times[ok]))
            near = err < 2 * RATE / size
            out["clean_on_truth_frames_fraction"] = float(np.sum(near) / max(1, frames))
            out["freq_err_median_hz"] = float(np.median(err[near])) if near.any() else None
            out["clean_off_truth"] = int(np.sum(~near))
        return out
    return None
report = {"sizes_s": SIZES, "rows": []}
for window in ("hann", "blackman-harris"):
    multi = MeasureConfig(resolutions_s=SIZES, window=window)
    for name, (x, truth, kind) in SIGNALS.items():
        t0 = time.time()
        a_multi = analyze(x, RATE, multi); d_multi = describe(a_multi)
        for s in SIZES:
            a_alone = analyze(x, RATE, MeasureConfig(resolutions_s=(s,), window=window)); d_alone = describe(a_alone)
            size = a_alone.resolutions[0].spec.size
            L = LOBE_HALF_WIDTH[window] * RATE / size
            row = {"window": window, "signal": name, "size_s": s, "samples": size, "hop": a_alone.resolutions[0].spec.hop,
                   "measurable_band_hz": [L, RATE / 2 - L] if RATE / 2 - L > L else None,
                   "alone": stats(d_alone, a_alone, truth, kind, size), "multi": stats(d_multi, a_multi, truth, kind, size)}
            report["rows"].append(row)
            print(window, name, s, row["measurable_band_hz"], row["alone"], row["multi"], flush=True)
        print("time", time.time() - t0, flush=True)
    rng = np.random.default_rng(5)
    noise = rng.standard_normal(RATE // 2) * 0.3
    report.setdefault("reconstruction", {})[window] = reconstruction_error(analyze(noise, RATE, multi), noise)
json.dump(report, open(sys.argv[2], "w"), indent=1, default=float)
print(report["reconstruction"])
