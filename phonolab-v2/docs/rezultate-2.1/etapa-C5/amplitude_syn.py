"""Absolute floor study, synthetic: true-frequency clean peaks vs spurious clean peaks, with a tone
(and a tone in white noise) at levels x formats, floor -100 dBFS vs inactive. usage: <repo> <out.json>"""
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1])
from phonolab.measurement import MeasureConfig, analyze
RATE, F0 = 16000, 1000.3
SIZES = (0.004, 0.016, 0.064)
t = np.arange(int(0.5 * RATE)) / RATE
def quantize(x, bits):
    return x if bits is None else np.round(x / 2.0 ** (1 - bits)) * 2.0 ** (1 - bits)
def run(x, floor):
    config = MeasureConfig(resolutions_s=SIZES)
    object.__setattr__(config, "absolute_floor_dbfs", floor)     # study only (production refuses relaxing)
    out = {}
    for r in analyze(x, RATE, config).resolutions:
        p = r.peaks(); clean = np.asarray(p.flags) == 0; f = np.asarray(p.frequency); a = np.asarray(p.amplitude)
        true = clean & (np.abs(f - F0) <= 2 * r.bin_hz)
        frames = len(r.times)
        out[r.spec.size] = {"true_frames_fraction": float(len(np.unique(np.asarray(p.frame)[true])) / frames),
                            "spurious_clean": int(np.sum(clean & ~true)),
                            "amp_err_db": float(np.median(np.abs(20 * np.log10(a[true] / amp)))) if true.any() else None}
    return out
report = {}
rng = np.random.default_rng(5)
for level in (-60, -80, -85, -90, -95, -100, -110, -120, -130, -140):
    amp = 10 ** (level / 20)
    tone = amp * np.cos(2 * np.pi * F0 * t + 0.4)
    for fmt, bits in (("float", None), ("pcm24", 24), ("pcm16", 16)):
        for noise_db in (None, level - 20):
            x = tone if noise_db is None else tone + 10 ** (noise_db / 20) * rng.standard_normal(len(t))
            x = quantize(x, bits)
            key = f"{level}dBFS/{fmt}/" + ("silence" if noise_db is None else "noise-20dB")
            report[key] = {str(fl): run(x, fl) for fl in (-100.0, -300.0)}
            r = report[key]
            print(key, {fl: {s: (round(v["true_frames_fraction"], 2), v["spurious_clean"]) for s, v in rr.items()} for fl, rr in r.items()}, flush=True)
json.dump(report, open(sys.argv[2], "w"), indent=1)
