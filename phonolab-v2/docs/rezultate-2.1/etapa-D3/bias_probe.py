"""Why the 40 D1 held-out relations are label_coverage_biased: per relation, the per-label present rate on
held-out units, the labels with the lowest rate, the excluded fraction (segment shorter than the window in
internal mode) and the Spearman correlation between label present rate and label median duration."""
import json, sys
from collections import Counter
import numpy as np
from scipy.stats import spearmanr
repo, ev_path, d1_out, out = sys.argv[1:5]
sys.path.insert(0, repo)
from phonolab.cancellation import split_units
from phonolab.stage_d import EventSet, _columns, design_for
with np.load(ev_path, allow_pickle=False) as d:
    es = EventSet.from_dense([str(n) for n in d["names"]], d["values"], d["states"], json.loads(str(d["meta"])))
design, keep, _ = design_for(es.meta, "source_recording")
rows = np.flatnonzero(keep)
disc, held = split_units(design.unit)
in_held = np.isin(design.unit, list(held))
old = json.load(open(f"{d1_out}/cancellation_held_out.json"))["evaluated"]
inputs = sorted({n for r in old for n in r["inputs"]})
cols = _columns(es, inputs, rows)
dur = np.asarray(design.duration, float)
labels = np.asarray(design.label)
lab = sorted(set(labels[in_held]))
med_dur = {l: float(np.median(dur[in_held & (labels == l)])) for l in lab}
res = []
for r in old:
    pres = np.ones(len(labels), bool)
    for n in r["inputs"]:
        pres &= cols[n][1]
    rate = {l: float(pres[in_held & (labels == l)].mean()) for l in lab}
    vals = list(rate.values())
    biased = min(vals) < 0.5 * max(vals) or min(vals) == 0
    mode, resn = r["name"].split(":")[:2]
    win = float(resn[3:]) / 1000
    short = {l: float((dur[in_held & (labels == l)] < win).mean()) for l in lab}
    rho = spearmanr([rate[l] for l in lab], [med_dur[l] for l in lab]).statistic
    low = sorted(rate, key=rate.get)[:5]
    res.append({"relation": r["name"], "biased": biased, "min_rate": min(vals), "max_rate": max(vals),
                "lowest": {l: round(rate[l], 3) for l in low}, "short_than_window_lowest": {l: round(short[l], 3) for l in low},
                "spearman_rate_vs_median_duration": rho, "mode": mode})
summary = {"relations": len(res), "biased": sum(x["biased"] for x in res),
           "median_rho": float(np.median([x["spearman_rate_vs_median_duration"] for x in res])),
           "by_mode_biased": dict(Counter(f"{x['mode']}:{x['relation'].split(':')[1]}:{'crank' if 'crank' in x['relation'] else 'band'}:{x['biased']}" for x in res)),
           "most_often_lowest": dict(Counter(l for x in res for l in list(x["lowest"])[:3]).most_common(10)),
           "label_median_duration_ms": {l: round(1000 * v, 1) for l, v in sorted(med_dur.items(), key=lambda t: t[1])}}
json.dump({"summary": summary, "items": res}, open(out, "w"), indent=1)
print(json.dumps(summary, indent=1, ensure_ascii=False))
