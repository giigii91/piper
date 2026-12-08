"""Fragmentation study (TRAIN only): per resolution, clean runs of the tracks inside phonetic segments,
what ends each run, durations; the same segments under any repository revision (old C4 vs new C5).

usage: fragment.py <repo> <dataset> <out.json> <segments> <seed> [resolutions_s comma list]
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
from phonolab.tracking import describe  # noqa: E402

resolutions = tuple(float(v) for v in sys.argv[6].split(",")) if len(sys.argv) > 6 else MeasureConfig().resolutions_s
config = MeasureConfig(resolutions_s=resolutions)
corpus = load_context(dataset)
train = [s for s in corpus.segments if s.split == "train"]
rng = np.random.default_rng(seed)
by_label = defaultdict(list)
for s in train:
    by_label[s.label].append(s)
# stratified by phoneme label: round-robin over labels, random order inside each label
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
stats = {}
t0 = time.time()
for n, (source, segments) in enumerate(sorted(by_source.items())):
    audio = read_audio(corpus.sources[source])
    x = np.asarray(audio.samples, dtype=np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    analysis = analyze(x, audio.sample_rate, config)
    description = describe(analysis)
    hop_s = config.hop_s
    for result in description["resolutions"]:
        size = result["size"]
        st = stats.setdefault(size, {"points": 0, "clean": 0, "flag_points": Counter(), "only_cross": 0,
                                     "runs_ms": [], "local_runs_ms": [], "run_end": Counter(), "tracks_ms": [],
                                     "tracks": 0, "finite_slope": 0, "finite_curvature": 0, "segments": 0})
        st["segments"] += len(segments)
        for track in result["tracks"]:
            a = track["arrays"]
            slope = np.asarray(track["frequency"]["slope_hz_per_s"])
            curv = np.asarray(track["frequency"]["curvature_hz_per_s2"])
            for seg in segments:
                lo, hi = seg.start / audio.sample_rate, seg.stop / audio.sample_rate
                inside = (a["frame_time"] >= lo) & (a["frame_time"] < hi)
                if not inside.any():
                    continue
                idx = np.flatnonzero(inside)
                flags = a["flags"][idx]
                frames = a["frame"][idx]
                st["tracks"] += 1
                st["tracks_ms"].append(len(idx) * hop_s * 1000)
                st["points"] += len(idx)
                clean = flags == 0
                st["clean"] += int(clean.sum())
                st["finite_slope"] += int(np.isfinite(slope[idx]).sum())
                st["finite_curvature"] += int(np.isfinite(curv[idx]).sum())
                cross = 32 | 128
                st["only_cross"] += int(np.sum((flags != 0) & ((flags & ~cross) == 0)))
                for bit, name in bits.items():
                    st["flag_points"][name] += int(np.sum((flags & bit) != 0))
                for local, key in ((clean, "runs_ms"), ((flags & ~cross) == 0, "local_runs_ms")):
                    run = 0
                    for j in range(len(idx)):
                        step_ok = j > 0 and frames[j] == frames[j - 1] + 1
                        if local[j] and (run == 0 or step_ok):
                            run += 1
                        elif local[j]:
                            st[key].append(run * hop_s * 1000)
                            if key == "runs_ms":
                                st["run_end"]["frame_gap"] += 1
                            run = 1
                        else:
                            if run:
                                st[key].append(run * hop_s * 1000)
                                if key == "runs_ms":
                                    if not step_ok:
                                        st["run_end"]["frame_gap"] += 1
                                    else:
                                        names = [bits[b] for b in bits if flags[j] & b]
                                        st["run_end"]["+".join(names)] += 1
                                        for name in names:
                                            st["run_end"]["any:" + name] += 1
                            run = 0
                    if run:
                        st[key].append(run * hop_s * 1000)
                        if key == "runs_ms":
                            ended_inside = idx[-1] == len(a["frame"]) - 1
                            st["run_end"]["track_end" if ended_inside else "segment_end"] += 1
    if n % 20 == 0:
        print(n, len(by_source), f"{time.time() - t0:.0f}s", flush=True)


def summary(values):
    v = np.asarray(values, dtype=np.float64)
    if not len(v):
        return {"n": 0}
    # point-weighted: the run containing a typical point (a run of L ms holds L / hop points)
    weighted = np.repeat(v, np.maximum(1, np.rint(v / (config.hop_s * 1000)).astype(np.int64)))
    return {"point_weighted_median": float(np.median(weighted)), "point_weighted_p25": float(np.percentile(weighted, 25)),
            "point_weighted_p75": float(np.percentile(weighted, 75)),
            "runs_of_1_point": int(np.sum(v <= config.hop_s * 1000 + 1e-9)),"n": int(len(v)), "median": float(np.median(v)), "p25": float(np.percentile(v, 25)),
            "p75": float(np.percentile(v, 75)), "p90": float(np.percentile(v, 90)), "mean": float(v.mean()),
            "total_ms": float(v.sum())}


report = {"repo": repo, "resolutions_s": resolutions, "segments": len(chosen), "sources": len(by_source),
          "labels": len(set(s.label for s in chosen)), "seconds": time.time() - t0, "per_resolution": {}}
for size, st in sorted(stats.items()):
    report["per_resolution"][size] = {
        "points": st["points"], "clean": st["clean"], "clean_fraction": st["clean"] / max(1, st["points"]),
        "flag_points": dict(st["flag_points"]), "points_flagged_only_by_cross_resolution": st["only_cross"],
        "finite_slope": st["finite_slope"], "finite_curvature": st["finite_curvature"],
        "clean_runs_ms": summary(st["runs_ms"]), "runs_without_cross_flags_ms": summary(st["local_runs_ms"]),
        "track_pieces_in_segments_ms": summary(st["tracks_ms"]), "run_end": dict(st["run_end"].most_common())}
json.dump(report, open(out, "w"), indent=1)
print(json.dumps({k: {kk: (vv if not isinstance(vv, dict) or kk in ("clean_runs_ms",) else None)
                      for kk, vv in v.items() if kk in ("points", "clean_fraction", "clean_runs_ms")}
                  for k, v in report["per_resolution"].items()}, indent=0))
