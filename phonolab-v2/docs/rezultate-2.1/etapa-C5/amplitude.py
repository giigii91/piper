"""Study of the absolute floor (absolute_floor_dbfs = -100): synthetic levels x formats, real TRAIN
segments under attenuation, with the floor active vs inactive (-300 dBFS). No signal is amplified.

usage: amplitude.py <repo> <dataset> <out.json> <segments> <seed>
"""
import json
import sys
from collections import defaultdict

import numpy as np

repo, dataset, out, count, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
sys.path.insert(0, repo)
from phonolab.context import load_context  # noqa: E402
from phonolab.dataset import read_audio  # noqa: E402
from phonolab.measurement import MeasureConfig, analyze  # noqa: E402

RATE = 16000
SIZES = (0.004, 0.016, 0.064)


def quantize(x, bits):
    if bits is None:
        return x
    step = 2.0 ** (1 - bits)
    return np.round(x / step) * step


def clean_peaks(x, floor_dbfs, rate=RATE):
    config = MeasureConfig(resolutions_s=SIZES)
    # study only: the production config refuses a relaxed floor; set it after validation to compare
    object.__setattr__(config, "absolute_floor_dbfs", floor_dbfs)
    a = analyze(x, rate, config)
    out = {}
    for r in a.resolutions:
        p = r.peaks()
        out[r.spec.size] = {"peaks": int(len(p.flags)), "clean": int(np.sum(np.asarray(p.flags) == 0)),
                            "abs_floor_active_frames": float(np.mean(r.floor <= r.absolute_floor * (1 + 1e-12))),
                            "amplitude_median": float(np.median(np.asarray(p.amplitude)[np.asarray(p.flags) == 0]))
                            if np.any(np.asarray(p.flags) == 0) else None}
    return out


report = {"synthetic": {}, "real": {}}
t = np.arange(int(0.5 * RATE)) / RATE
rng = np.random.default_rng(seed)
for level in (-40, -60, -80, -85, -90, -95, -100, -105, -110, -120, -130, -140):
    amplitude = 10 ** (level / 20)
    tone = amplitude * np.cos(2 * np.pi * 1000.3 * t + 0.4)
    for fmt, bits in (("float", None), ("pcm24", 24), ("pcm16", 16)):
        x = quantize(tone, bits)
        row = {}
        for floor in (-100.0, -300.0):
            row[str(floor)] = clean_peaks(x, floor)
        # detection = clean peaks within 2 bins of 1000.3 Hz at 16 ms (analytic truth)
        report["synthetic"][f"{level}dBFS/{fmt}"] = row
        print(level, fmt, {f: {s: v["clean"] for s, v in r.items()} for f, r in row.items()}, flush=True)

# real TRAIN segments: attenuation by 0, -20, -40, -60 dB (gain < 1 only), floor active vs inactive
corpus = load_context(dataset)
train = [s for s in corpus.segments if s.split == "train"]
chosen = [train[i] for i in rng.choice(len(train), size=min(count, len(train)), replace=False)]
totals = defaultdict(lambda: defaultdict(int))
for n, seg in enumerate(chosen):
    audio = read_audio(corpus.sources[seg.source])
    x = np.asarray(audio.samples, dtype=np.float64)
    x = x.mean(axis=1) if x.ndim > 1 else x
    lo, hi = max(0, seg.start - 2048), min(len(x), seg.stop + 2048)
    piece = x[lo:hi]
    for gain_db in (0, -20, -40, -60):
        for floor in (-100.0, -300.0):
            result = clean_peaks(piece * 10 ** (gain_db / 20), floor, audio.sample_rate)
            for size, v in result.items():
                key = f"gain{gain_db}/floor{floor}/{size}"
                totals[key]["clean"] += v["clean"]
                totals[key]["peaks"] += v["peaks"]
                totals[key]["abs_floor_active_frames_sum"] += v["abs_floor_active_frames"]
                totals[key]["segments"] += 1
    if n % 10 == 0:
        print("real", n, flush=True)
report["real"] = {k: dict(v) for k, v in totals.items()}
json.dump(report, open(out, "w"), indent=1)
for k, v in sorted(report["real"].items()):
    print(k, v["clean"], v["peaks"], round(v["abs_floor_active_frames_sum"] / v["segments"], 3))
