"""Before/after on the real corpus (TRAIN for statistics; VAL only counted). argv: new.npz old.npz repo out.json"""
import sys, json, time, math
import numpy as np
sys.path.insert(0, sys.argv[3])
from collections import Counter, defaultdict
from phonolab.context import ContextTable, compare_modes, context_dependence, jsonable
from phonolab.surfaces import PRESENT, ABSENT, UNMEASURABLE, EXCLUDED
from phonolab.table_match import match_rows
new = ContextTable.load(sys.argv[1])
with np.load(sys.argv[2], allow_pickle=False) as z:
    old_names = [str(n) for n in z["names"]]; old_values = z["values"]; old_states = z["states"]; old_meta = json.loads(str(z["meta"]))
out = {"rows_new": {s: int(len(new.rows([s]))) for s in ("train", "val")},
       "excluded_new": {s: int(len(new.rows([s], include_excluded=True)) - len(new.rows([s]))) for s in ("train", "val")},
       "rows_old": dict(Counter(m["split"] for m in old_meta)), "columns_new": len(new.names), "columns_old": len(old_names)}
reasons = Counter(m.get("excluded_reason") for m in new.meta if m.get("excluded_reason"))
out["excluded_reasons"] = dict(reasons)
# AR-09: rows associated only when the association is unique (segment id, interval, partition, PCM identity);
# a repeated file name is reported as ambiguous, never matched with "the last row of that name"
train = new.rows(["train"])
match = match_rows(new.meta, old_meta, new_rows=train,
                   old_rows=[i for i, m in enumerate(old_meta) if m["split"] == "train"])
out["row_match"] = match.summary()
pairs = match.pairs
nr = np.asarray([p[0] for p in pairs], dtype=np.int64); orr = np.asarray([p[1] for p in pairs], dtype=np.int64)
out["matched_train_rows"] = len(pairs)
common = [n for n in new.names if n in set(old_names)]
out["common_columns"] = len(common); out["new_only_columns"] = [n for n in new.names if n not in set(old_names)]
out["old_only_columns"] = [n for n in old_names if n not in set(new.names)]
ni = {n: i for i, n in enumerate(new.names)}; oi = {n: i for i, n in enumerate(old_names)}
def group(name):
    mode, res, desc = name.split(":", 2)
    return mode, res, desc
def cov(states):
    return {"present": round(float(np.mean(states == PRESENT)), 4), "absent": round(float(np.mean(states == ABSENT)), 4),
            "unmeasurable": round(float(np.mean(states == UNMEASURABLE)), 4)}
# coverage per mode x resolution over the common columns, on matched train rows
by_mr = defaultdict(list)
for n in common:
    mode, res, _ = group(n); by_mr[(mode, res)].append(n)
out["coverage_mode_resolution"] = {}
for (mode, res), names in sorted(by_mr.items()):
    a = old_states[np.ix_(orr, [oi[n] for n in names])]; b = new.states[np.ix_(nr, [ni[n] for n in names])]
    out["coverage_mode_resolution"][f"{mode}:{res}"] = {"columns": len(names), "old": cov(a), "new": cov(b)}
# state transitions per mode
out["state_transitions"] = {}
for mode in ("internal", "isolated", "context"):
    names = [n for n in common if n.startswith(mode + ":")]
    a = old_states[np.ix_(orr, [oi[n] for n in names])].ravel(); b = new.states[np.ix_(nr, [ni[n] for n in names])].ravel()
    lab = {0: "A", 1: "P", 2: "U", 3: "E"}
    out["state_transitions"][mode] = {f"{lab[x]}->{lab[y]}": int(np.sum((a == x) & (b == y))) for x in range(3) for y in range(4) if np.sum((a == x) & (b == y))}
# key descriptors: coverage and per-label PRESENT fraction
keys = ["tracks", "long_tracks", "transients", "regions_per_frame", "energy_db", "track_ratio", "peak_persistence",
        "band0_rel_db", "band3_rel_db", "band6_rel_db", "energy_slope_db_per_s", "energy_change_db", "spectral_slope_db_per_octave"]
labels_new = np.asarray([new.meta[r]["label"] for r in nr])
out["key_coverage"] = {}; out["key_by_label"] = {}
for n in common:
    if group(n)[2] in keys:
        a = old_states[orr, oi[n]]; b = new.states[nr, ni[n]]
        out["key_coverage"][n] = {"old": cov(a), "new": cov(b)}
        per = {}
        for lab in np.unique(labels_new):
            m = labels_new == lab
            if m.sum() >= 10:
                per[str(lab)] = [round(float(np.mean(a[m] == PRESENT)), 3), round(float(np.mean(b[m] == PRESENT)), 3), int(m.sum())]
        out["key_by_label"][n] = per
# value changes where both PRESENT
vc = {}
for n in common:
    a_s = old_states[orr, oi[n]]; b_s = new.states[nr, ni[n]]
    both = (a_s == PRESENT) & (b_s == PRESENT)
    if both.sum() < 10:
        continue
    x = old_values[orr[both], oi[n]]; y = new.values[nr[both], ni[n]]
    iqr = float(np.subtract(*np.percentile(x, [75, 25]))) or float(np.std(x)) or 1.0
    d = np.abs(x - y)
    rx = np.argsort(np.argsort(x)); ry = np.argsort(np.argsort(y))
    rho = float(np.corrcoef(rx, ry)[0, 1]) if np.std(rx) > 0 and np.std(ry) > 0 else math.nan
    vc[n] = {"both_present": int(both.sum()), "median_abs_diff": float(np.median(d)), "relative_to_iqr": float(np.median(d) / iqr),
             "identical_fraction": float(np.mean(d <= 1e-9 * (1 + np.abs(x)))), "rank_correlation": rho}
out["value_changes"] = vc
fam = defaultdict(list)
for n, item in vc.items():
    fam[(group(n)[0], group(n)[2])].append(item["relative_to_iqr"])
out["value_change_by_descriptor"] = {f"{m}:{d}": round(float(np.median(v)), 4) for (m, d), v in sorted(fam.items())}
# mode agreement (new)
modes = compare_modes(new, splits=("train",))
out["agreement_new"] = {k: v for k, v in modes["agreement"].items() if any(s in k for s in ("energy_db", "centroid_hz", "tracks", "transients", "band3"))}
# context dependence on the same columns as the old analysis
cols = [n for n in new.names if any(n.endswith(":" + k) for k in (
    "energy_db", "centroid_hz", "spread_hz", "spectral_slope_db_per_octave", "band3_rel_db", "band5_rel_db",
    "energy_slope_db_per_s", "flux_db", "energy_displacement_hz_per_ms", "regions_per_frame", "peak_energy_fraction",
    "long_tracks", "track_ratio", "energy_change_db", "peak_persistence", "flux_ratio_log"))]
t = time.time()
dep = context_dependence(new, cols, splits=("train",), permutations=999, bootstrap=200, min_group=10, seed=0)
out["context_dependence_seconds"] = time.time() - t
for k in ("by_mode", "by_side", "naive_one_way", "holm_passed", "assumptions_ok_fraction", "f_vs_permutation", "method", "permutations", "bootstrap", "min_group", "min_sources"):
    out["dep_" + k] = dep[k]
byres = defaultdict(list)
for test in dep["tests"]:
    mode, res, _ = test["descriptor"].split(":", 2); byres[f"{mode}:{res}"].append(test)
def summ(items):
    v = Counter(t["verdict"] for t in items); tested = [t for t in items if t["verdict"] != "INSUFFICIENT"]
    return {"tests": len(items), "dependent": v["DEPENDENT"], "not_detected": v["NOT_DETECTED"], "insufficient": v["INSUFFICIENT"],
            "fraction_dependent": round(v["DEPENDENT"] / len(tested), 4) if tested else None,
            "median_partial_eta": round(float(np.median([t["partial_eta_squared"] for t in tested])), 4) if tested else None}
out["dep_by_resolution"] = {k: summ(v) for k, v in sorted(byres.items())}
reasons = Counter(t.get("reason") for t in dep["tests"] if t["verdict"] == "INSUFFICIENT")
out["dep_insufficient_reasons"] = dict(reasons)
out["dep_p_source"] = dict(Counter(t.get("p_source") for t in dep["tests"] if t["verdict"] != "INSUFFICIENT"))
out["dep_bounded_below_effect"] = sum(t.get("bounded_below_effect", False) for t in dep["tests"])
bytarget = defaultdict(list)
for test in dep["tests"]:
    if test["descriptor"].startswith("internal:"):
        bytarget[test["target"]].append(test)
out["dep_internal_by_target"] = {k: summ(v) for k, v in sorted(bytarget.items())}
bydesc = defaultdict(dict)
for name, item in dep["by_descriptor"].items():
    mode, rest = name.split(":", 1)
    bydesc[rest][mode] = [item["dependent"], item["tests"] - item["insufficient"], item["insufficient"], item["median_partial_eta_squared"]]
out["dep_by_descriptor_modes"] = bydesc
top = sorted([t for t in dep["tests"] if t["verdict"] == "DEPENDENT"], key=lambda t: -t["partial_eta_squared"])[:15]
out["dep_top"] = [{k: t.get(k) for k in ("descriptor", "side", "target", "partial_eta_squared", "eta_squared_ci95", "p_used", "p_source", "sources", "informative_sources", "values", "group_sizes")} for t in top]
json.dump(jsonable(out), open(sys.argv[4], "w"), indent=1, ensure_ascii=False)
print(json.dumps(jsonable({k: out[k] for k in ("rows_new", "excluded_new", "matched_train_rows", "dep_by_mode", "naive_one_way" if False else "dep_naive_one_way", "dep_holm_passed")}), ensure_ascii=False))
