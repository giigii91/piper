"""Why do tracks break or end inside phonetic segments (TRAIN only)? For every break (a missing frame inside
a track) and every end of a track, the first frame without a point is examined around the track's own
prediction (linear fit of its last clean points, the tracker's rule) inside the tracker gate:

  TAKEN_BY_OTHER      a usable peak in the gate went to another track (association competition)
  MERGED              a usable peak in the gate lay between two tracks closer than a main lobe (unresolvable)
  NOT_ASSOCIATED      a usable peak in the gate stayed unassigned (cost / assignment)
  EXCLUDED:<flags>    a peak in the gate exists but carries an excluding flag (BELOW_FLOOR/OUTSIDE_LOBE/
                      IF_INCONSISTENT/INTERFERENCE)
  BELOW_SNR           a local maximum of the power in the gate below the SNR threshold (relative floor)
  BELOW_ABSOLUTE      a local maximum in the gate at or below the absolute floor (-100 dBFS)
  OUTSIDE_GATE        no maximum in the gate, a usable peak within 4 gates (prediction / fast glide)
  NO_MAXIMUM          no local maximum at all within 4 gates (component gone or merged into a shoulder)
  RECORD_END          the track ends with the record

usage: track_ends.py <repo> <dataset> <out.json> <segments> <seed>
"""
import json
import sys
import time
from collections import Counter, defaultdict

import numpy as np

repo, dataset, out, count, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
sys.path.insert(0, repo)
from phonolab.context import load_context  # noqa: E402
from phonolab.dataset import read_audio  # noqa: E402
from phonolab.measurement import FLAG_NAMES, MeasureConfig, analyze  # noqa: E402
from phonolab.tracking import EXCLUDED, make_tracker  # noqa: E402

config = MeasureConfig()
corpus = load_context(dataset)
train = [s for s in corpus.segments if s.split == "train"]
rng = np.random.default_rng(seed)
by_label = defaultdict(list)
for s in train:
    by_label[s.label].append(s)
for items in by_label.values():
    rng.shuffle(items)
chosen, k = [], 0
labels = sorted(by_label)
while len(chosen) < count and any(by_label.values()):
    label = labels[k % len(labels)]
    if by_label[label]:
        chosen.append(by_label[label].pop())
    k += 1
by_source = defaultdict(list)
for s in chosen:
    by_source[s.source].append(s)
bits = {1 << i: name for i, name in enumerate(FLAG_NAMES)} if isinstance(FLAG_NAMES, (list, tuple)) else dict(FLAG_NAMES)


def predict(frame_times, freqs, flags, at):
    clean = [i for i in range(len(freqs)) if flags[i] == 0][-8:]
    if len(clean) < 3:
        return freqs[-1]
    t, f = np.asarray(frame_times)[clean], np.asarray(freqs)[clean]
    slope, icpt = np.polyfit(t - t.mean(), f, 1)
    return icpt + slope * (at - t.mean())


stats = {}
t0 = time.time()
for n, (source, segments) in enumerate(sorted(by_source.items())):
    audio = read_audio(corpus.sources[source])
    x = np.asarray(audio.samples, dtype=np.float64)
    x = x.mean(axis=1) if x.ndim > 1 else x
    analysis = analyze(x, audio.sample_rate, config)
    spans = [(s.start / audio.sample_rate, s.stop / audio.sample_rate) for s in segments]
    for res in analysis.resolutions:
        peaks = res.peaks()
        tracker = make_tracker(res.bin_hz, res.spec.hop / res.sample_rate, res.config, res.spec.window)
        tracker.run(peaks, len(res.times))
        owner = {}
        for track in tracker.tracks:
            for fr, f in zip(track.frames, track.frequencies):
                owner[(fr, round(f, 6))] = track.id
        merged = Counter((round(t, 9), round(f, 6)) for t, f in tracker.merged_points)
        by_frame = defaultdict(list)
        for i in range(len(peaks)):
            by_frame[int(peaks.frame[i])].append(i)
        power, snr = res.power, res.snr_db
        gate = res.config.gate_bins * res.bin_hz
        st = stats.setdefault(res.spec.size, {"break": Counter(), "end": Counter(), "track_points": [], "tracks": 0})
        frames_total = len(res.times)
        for track in tracker.tracks:
            ft = np.asarray(track.frame_times)
            inside = np.zeros(len(ft), bool)
            for lo, hi in spans:
                inside |= (ft >= lo) & (ft < hi)
            if not inside.any():
                continue
            st["tracks"] += 1
            st["track_points"].append(int(len(ft)))
            fr = track.frames
            events = [(j, "break") for j in range(len(fr) - 1) if fr[j + 1] > fr[j] + 1 and inside[j]]
            if inside[-1]:
                events.append((len(fr) - 1, "end"))
            for j, kind in events:
                e = fr[j] + 1
                if e >= frames_total:
                    st[kind]["RECORD_END"] += 1
                    continue
                at = float(res.times[e]) if hasattr(res, "times") else ft[j]
                fp = predict(track.frame_times[: j + 1], track.frequencies[: j + 1], track.flags[: j + 1], at)
                rows = by_frame.get(e, [])
                near = [i for i in rows if abs(peaks.frequency[i] - fp) <= gate]
                usable = [i for i in near if (peaks.flags[i] & EXCLUDED) == 0]
                if usable:
                    i = min(usable, key=lambda r: abs(peaks.frequency[r] - fp))
                    key = (round(float(peaks.frame_time[i]), 9), round(float(peaks.frequency[i]), 6))
                    who = owner.get((e, round(float(peaks.frequency[i]), 6)))
                    cause = "MERGED" if merged.get(key) else ("TAKEN_BY_OTHER" if who is not None and who != track.id
                                                             else "NOT_ASSOCIATED")
                elif near:
                    i = near[0]
                    cause = "EXCLUDED:" + "+".join(bits[b] for b in bits if (peaks.flags[i] & EXCLUDED) & b)
                else:
                    lo_b = max(1, int(np.floor((fp - gate) / res.bin_hz)))
                    hi_b = min(power.shape[1] - 2, int(np.ceil((fp + gate) / res.bin_hz)))
                    p = power[e]
                    maxima = [b for b in range(lo_b, hi_b + 1) if p[b] > p[b - 1] and p[b] >= p[b + 1]]
                    if maxima:
                        b = max(maxima, key=lambda q: p[q])
                        cause = "BELOW_ABSOLUTE" if p[b] <= res.absolute_floor else "BELOW_SNR"
                    elif any(abs(peaks.frequency[i] - fp) <= 4 * gate and (peaks.flags[i] & EXCLUDED) == 0 for i in rows):
                        cause = "OUTSIDE_GATE"
                    else:
                        cause = "NO_MAXIMUM"
                st[kind][cause] += 1
    if n % 10 == 0:
        print(n, len(by_source), f"{time.time() - t0:.0f}s", flush=True)

report = {"segments": len(chosen), "sources": len(by_source), "seconds": time.time() - t0, "per_resolution": {}}
for size, st in sorted(stats.items()):
    pts = np.asarray(st["track_points"])
    report["per_resolution"][size] = {
        "tracks_touching_segments": st["tracks"],
        "track_points_median": float(np.median(pts)) if len(pts) else None,
        "track_points_point_weighted_median": float(np.median(np.repeat(pts, pts))) if len(pts) else None,
        "breaks": dict(st["break"].most_common()), "ends": dict(st["end"].most_common())}
json.dump(report, open(out, "w"), indent=1)
print(json.dumps(report, indent=1))
