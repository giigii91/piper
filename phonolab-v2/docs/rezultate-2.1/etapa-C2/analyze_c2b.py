import sys, json
import numpy as np
from collections import defaultdict, Counter
sys.path.insert(0, sys.argv[3])
from phonolab.context import ContextTable, context_dependence, jsonable
from phonolab.table_match import match_rows
new = ContextTable.load(sys.argv[1])
with np.load(sys.argv[2], allow_pickle=False) as z:
    old_names = [str(n) for n in z["names"]]; old_states = z["states"]; old_meta = json.loads(str(z["meta"]))
oi = {n: i for i, n in enumerate(old_names)}
# AR-09: unique associations only (a repeated file name is ambiguous and reported, not matched to its last row)
match = match_rows(new.meta, old_meta, new_rows=new.rows(["train"]),
                   old_rows=[i for i, m in enumerate(old_meta) if m["split"] == "train"])
nr = np.asarray([p[0] for p in match.pairs], dtype=np.int64); orr = np.asarray([p[1] for p in match.pairs], dtype=np.int64)
lab = {0: "A", 1: "P", 2: "U"}
trans = defaultdict(Counter)
for j, n in enumerate(new.names):
    if n not in oi: continue
    mode, res, desc = n.split(":", 2)
    a = old_states[orr, oi[n]]; b = new.states[nr, j]
    for x in range(3):
        for y in range(3):
            c = int(np.sum((a == x) & (b == y)))
            if c and x != y: trans[(mode, desc)][f"{lab[x]}->{lab[y]}"] += c
out = {"row_match": match.summary(), "transitions_by_descriptor": {f"{m}:{d}": dict(c) for (m, d), c in sorted(trans.items(), key=lambda kv: -sum(kv[1].values()))}}
# per resolution of selected descriptors, per mode
sel = {}
for j, n in enumerate(new.names):
    if n not in oi: continue
    mode, res, desc = n.split(":", 2)
    if desc in ("tracks", "long_tracks", "transients", "track_ratio", "band0_rel_db", "band1_rel_db", "band2_rel_db", "band6_rel_db",
                "energy_slope_db_per_s", "energy_curvature_db_per_s2", "regions_per_frame", "peak_persistence", "energy_change_db", "flux_db"):
        a = old_states[orr, oi[n]]; b = new.states[nr, j]
        sel[n] = {"old": [round(float(np.mean(a == k)), 4) for k in (1, 0, 2)], "new": [round(float(np.mean(b == k)), 4) for k in (1, 0, 2)]}
out["selected_PAU"] = sel
cols = [n for n in new.names if any(n.endswith(":" + k) for k in (
    "energy_db", "centroid_hz", "spread_hz", "spectral_slope_db_per_octave", "band3_rel_db", "band5_rel_db",
    "energy_slope_db_per_s", "flux_db", "energy_displacement_hz_per_ms", "regions_per_frame", "peak_energy_fraction",
    "long_tracks", "track_ratio", "energy_change_db", "peak_persistence", "flux_ratio_log"))]
dep = context_dependence(new, cols, splits=("train",), permutations=999, bootstrap=200, min_group=10, seed=0)
tests = dep["tests"]
tested = [t for t in tests if t["verdict"] != "INSUFFICIENT"]
out["null_eta_mean_median"] = float(np.median([t["null_eta_squared_mean"] for t in tested]))
out["partial_eta_median_dependent"] = float(np.median([t["partial_eta_squared"] for t in tested if t["verdict"] == "DEPENDENT"]))
out["partial_eta_median_not_detected"] = float(np.median([t["partial_eta_squared"] for t in tested if t["verdict"] == "NOT_DETECTED"]))
out["excess_eta_median_dependent"] = float(np.median([t["partial_eta_squared"] - t["null_eta_squared_mean"] for t in tested if t["verdict"] == "DEPENDENT"]))
out["ci_upper_median_not_detected"] = float(np.median([t["eta_squared_ci95"][1] for t in tested if t["verdict"] == "NOT_DETECTED"]))
out["excess_ci_upper_median_not_detected"] = float(np.median([t["eta_squared_excess_ci95"][1] for t in tested if t["verdict"] == "NOT_DETECTED"]))
out["excess_ci_lower_median_dependent"] = float(np.median([t["eta_squared_excess_ci95"][0] for t in tested if t["verdict"] == "DEPENDENT"]))
out["material"] = sum(t["material"] for t in tested); out["dependent"] = sum(t["verdict"] == "DEPENDENT" for t in tested)
out["bounded_below_effect"] = sum(t.get("bounded_below_effect", False) for t in tested)
out["old_style_material_raw_eta"] = sum(1 for t in tested if t["verdict"] == "DEPENDENT" and t["partial_eta_squared"] >= 0.06)
out["values_per_test_median"] = float(np.median([t["values"] for t in tested]))
out["sources_per_test_median"] = float(np.median([t["sources"] for t in tested]))
out["informative_sources_median"] = float(np.median([t["informative_sources"] for t in tested]))
bm = defaultdict(Counter)
for t in tests:
    bm[f"{t['descriptor'].split(':')[0]}:{t['side']}"][t["verdict"]] += 1
out["mode_side"] = {k: dict(v) for k, v in bm.items()}
# per target label (internal), compare with old internal_by_target
bt = defaultdict(Counter)
for t in tests:
    if t["descriptor"].startswith("internal:"):
        bt[t["target"]][t["verdict"]] += 1
out["internal_by_target"] = {k: dict(v) for k, v in sorted(bt.items())}
# naive per mode
from phonolab.context import _benjamini_hochberg
naive = [t for t in tests if np.isfinite(t.get("naive_p_f", np.nan))]
passed = _benjamini_hochberg(np.asarray([t["naive_p_f"] for t in naive]), 0.05)
nm = Counter(); both = Counter()
for t, f in zip(naive, passed):
    m = t["descriptor"].split(":")[0]
    if f: nm[m] += 1
    if f and t["verdict"] == "DEPENDENT": both[m] += 1
out["naive_passed_by_mode"] = dict(nm); out["naive_and_new_dependent_by_mode"] = dict(both)
out["new_dependent_not_naive"] = sum(1 for t, f in zip(naive, passed) if not f and t["verdict"] == "DEPENDENT")
json.dump(jsonable(out), open(sys.argv[4], "w"), indent=1, ensure_ascii=False)
