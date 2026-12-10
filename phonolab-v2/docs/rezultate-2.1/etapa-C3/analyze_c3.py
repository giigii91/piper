"""C3 on the real corpus. argv: c6.npz c5.npz repo_new repo_c5 out.json
1. which columns changed between the C5 and C6 tables (unaffected columns must be bit-identical);
2. state transitions / coverage of the affected and new descriptors (TRAIN);
3. the C5 dependence verdicts per test (old code, old table, same arguments as C5 -> 967) vs the C3 method
   on the C6 table, per test, without treating NOT_DETECTED as independence."""
import sys, json, time, subprocess, math
from collections import Counter, defaultdict
import numpy as np

new_path, old_path, repo_new, repo_old, out_path = sys.argv[1:6]
COLS = ("energy_db", "centroid_hz", "spread_hz", "spectral_slope_db_per_octave", "band3_rel_db", "band5_rel_db",
        "energy_slope_db_per_s", "flux_db", "energy_displacement_hz_per_ms", "regions_per_frame", "peak_energy_fraction",
        "long_tracks", "track_ratio", "energy_change_db", "peak_persistence", "flux_ratio_log")

if len(sys.argv) > 6 and sys.argv[6] == "--old-verdicts":
    # run inside the C5 code: per-test verdicts with the C5 arguments
    sys.path.insert(0, repo_old)
    from phonolab.context import ContextTable, context_dependence
    table = ContextTable.load(old_path)
    cols = [n for n in table.names if any(n.endswith(":" + k) for k in COLS)]
    dep = context_dependence(table, cols, splits=("train",), permutations=999, bootstrap=200, min_group=10, seed=0)
    keep = ("descriptor", "side", "target", "verdict", "reason", "partial_eta_squared", "p_used", "material")
    json.dump({"by_mode": dep["by_mode"], "tests": [{k: t.get(k) for k in keep} for t in dep["tests"]]},
              open(out_path, "w"), default=float)
    sys.exit(0)

sys.path.insert(0, repo_new)
from phonolab.context import ContextTable, context_dependence, jsonable
from phonolab.surfaces import PRESENT, ABSENT, UNMEASURABLE
from phonolab.table_match import match_rows, metadata_identical

out = {}
new = ContextTable.load(new_path)
with np.load(old_path, allow_pickle=False) as z:
    old_names = [str(n) for n in z["names"]]; old_values = z["values"]; old_states = z["states"]
    old_meta = json.loads(str(z["meta"]))
# AR-09: unique associations only (segment id, partition, interval, PCM identity); ambiguity is reported
match = match_rows(new.meta, old_meta)
pairs = match.pairs
out["row_match"] = match.summary()
nr = np.asarray([p[0] for p in pairs], dtype=np.int64); orr = np.asarray([p[1] for p in pairs], dtype=np.int64)
out["rows"] = {"new": len(new.meta), "old": len(old_meta), "matched": len(pairs)}
# None when nothing was associated: no comparison is never "identical"
out["meta_identical"] = metadata_identical(new.meta, old_meta, match)
ni = {n: i for i, n in enumerate(new.names)}; oi = {n: i for i, n in enumerate(old_names)}
common = [n for n in new.names if n in oi]
out["columns"] = {"new": len(new.names), "old": len(old_names), "common": len(common),
                  "new_only": sorted({n.split(":", 2)[2] for n in new.names if n not in oi}),
                  "old_only": sorted({n.split(":", 2)[2] for n in old_names if n not in ni})}
changed = defaultdict(lambda: [0, 0])
for n in common:
    a_s, b_s = old_states[orr, oi[n]], new.states[nr, ni[n]]
    a_v, b_v = old_values[orr, oi[n]], new.values[nr, ni[n]]
    same = (a_s == b_s) & ((a_s != PRESENT) | (a_v == b_v))
    desc = n.split(":", 2)[2]
    changed[desc][0] += int((~same).sum()); changed[desc][1] += len(same)
out["changed_descriptors"] = {d: {"changed_cells": c, "cells": t} for d, (c, t) in sorted(changed.items()) if c}
out["unchanged_descriptors"] = sorted(d for d, (c, t) in changed.items() if not c)

lab = {0: "A", 1: "P", 2: "U", 3: "E"}
train_new = np.asarray([new.meta[i]["split"] == "train" and not new.meta[i].get("excluded_reason") for i in nr])
trans = {}
for desc in out["changed_descriptors"]:
    for mode in ("internal", "isolated", "context"):
        names = [n for n in common if n.startswith(mode + ":") and n.split(":", 2)[2] == desc]
        a = old_states[np.ix_(orr[train_new], [oi[n] for n in names])].ravel()
        b = new.states[np.ix_(nr[train_new], [ni[n] for n in names])].ravel()
        trans[f"{mode}:{desc}"] = {f"{lab[x]}->{lab[y]}": int(np.sum((a == x) & (b == y))) for x in range(4) for y in range(4)
                                    if np.sum((a == x) & (b == y))}
out["state_transitions_train"] = trans
train_rows = new.rows(["train"])
cov = {}
for desc in out["columns"]["new_only"] + list(out["changed_descriptors"]):
    for mode in ("internal", "isolated", "context"):
        names = [n for n in new.names if n.startswith(mode + ":") and n.split(":", 2)[2] == desc]
        if not names:
            continue
        s = new.states[np.ix_(train_rows, [ni[n] for n in names])]
        v = new.values[np.ix_(train_rows, [ni[n] for n in names])]
        cov[f"{mode}:{desc}"] = {"present": round(float(np.mean(s == PRESENT)), 4), "absent": round(float(np.mean(s == ABSENT)), 4),
                                 "unmeasurable": round(float(np.mean(s == UNMEASURABLE)), 4),
                                 "median_present": float(np.median(v[s == PRESENT])) if np.any(s == PRESENT) else None}
out["coverage_train"] = cov

# old verdicts (C5 code, C5 table)
old_json = out_path + ".c5_tests.json"
t = time.time()
subprocess.run([sys.executable, "-I", __file__, new_path, old_path, repo_new, repo_old, old_json, "--old-verdicts"], check=True)
out["c5_seconds"] = time.time() - t
c5 = json.load(open(old_json))
out["c5_by_mode"] = c5["by_mode"]
cols = [n for n in new.names if any(n.endswith(":" + k) for k in COLS)]
t = time.time()
dep = context_dependence(new, cols, splits=("train",), min_group=10, bootstrap=999, effect_bootstrap=400, seed=0)
out["c3_seconds"] = time.time() - t
for k in ("by_mode", "by_side", "overall", "naive_one_way", "holm_passed", "cluster_by", "clusters", "inference_status",
          "inference_note", "covariates", "method", "min_clusters", "min_group_clusters", "bootstrap", "effect_bootstrap"):
    out["c3_" + k] = dep[k]
out["c3_insufficient_reasons"] = dict(Counter((t.get("reason") or "").split(" (")[0] for t in dep["tests"] if t["verdict"] == "INSUFFICIENT"))
lag = [t.get("residual_lag1_autocorrelation") for t in dep["tests"] if t["verdict"] != "INSUFFICIENT"]
lag = [x for x in lag if x is not None and np.isfinite(x)]
out["c3_residual_lag1"] = {"median": float(np.median(lag)), "p90": float(np.percentile(lag, 90)), "share_above_0.2": float(np.mean(np.asarray(lag) > 0.2))} if lag else None
k = lambda t: (t["descriptor"], t["side"], t.get("target"))
old_by = {k(t): t for t in c5["tests"]}
new_by = {k(t): t for t in dep["tests"]}
both = sorted(set(old_by) & set(new_by), key=str)
cross = Counter((old_by[x]["verdict"], new_by[x]["verdict"]) for x in both)
out["verdict_crosstab"] = {f"{a}->{b}": n for (a, b), n in sorted(cross.items())}
out["tests_only_c5"] = len(set(old_by) - set(new_by)); out["tests_only_c3"] = len(set(new_by) - set(old_by))
changed_desc = set(out["changed_descriptors"])
for label, sel in (("unchanged_descriptor", lambda x: x[0].split(":", 2)[2] not in changed_desc),
                   ("changed_descriptor", lambda x: x[0].split(":", 2)[2] in changed_desc)):
    c = Counter((old_by[x]["verdict"], new_by[x]["verdict"]) for x in both if sel(x))
    out[f"verdict_crosstab_{label}"] = {f"{a}->{b}": n for (a, b), n in sorted(c.items())}
by_mode = defaultdict(Counter)
for x in both:
    by_mode[x[0].split(":")[0]][(old_by[x]["verdict"], new_by[x]["verdict"])] += 1
out["verdict_crosstab_by_mode"] = {m: {f"{a}->{b}": n for (a, b), n in sorted(c.items())} for m, c in by_mode.items()}
by_desc = defaultdict(lambda: Counter())
for x in both:
    d = x[0].split(":", 2)[2]
    by_desc[d]["c5_dep"] += old_by[x]["verdict"] == "DEPENDENT"
    by_desc[d]["c3_dep"] += new_by[x]["verdict"] == "DEPENDENT"
    by_desc[d]["kept"] += old_by[x]["verdict"] == "DEPENDENT" and new_by[x]["verdict"] == "DEPENDENT"
    by_desc[d]["c3_insufficient"] += new_by[x]["verdict"] == "INSUFFICIENT"
out["by_descriptor"] = {d: dict(c) for d, c in sorted(by_desc.items())}
kept = [new_by[x] for x in both if old_by[x]["verdict"] == "DEPENDENT" and new_by[x]["verdict"] == "DEPENDENT"]
top = sorted([t for t in dep["tests"] if t["verdict"] == "DEPENDENT"], key=lambda t: -t["effect"])[:15]
out["c3_top"] = [{f: t.get(f) for f in ("descriptor", "side", "target", "effect", "effect_ci95", "p_value", "q_value",
                                        "informative_clusters", "values_used", "residual_lag1_autocorrelation", "covariate_neighbour_r2")} for t in top]
out["c3_effect_dependent"] = {"median": float(np.median([t["effect"] for t in dep["tests"] if t["verdict"] == "DEPENDENT"])) if any(t["verdict"] == "DEPENDENT" for t in dep["tests"]) else None,
                              "material": sum(bool(t.get("material")) for t in dep["tests"]),
                              "bounded_below_effect": sum(bool(t.get("bounded_below_effect")) for t in dep["tests"])}
import csv
with open(out_path.replace(".json", "-teste.csv"), "w", newline="", encoding="utf-8") as handle:
    writer = csv.writer(handle)
    writer.writerow(["descriptor", "side", "target", "verdict_c5", "eta2_partial_c5", "verdict_c3", "p_value_c3", "q_value_c3",
                     "effect_c3", "effect_ci95_low", "effect_ci95_high", "informative_clusters", "values_used",
                     "covariate_neighbour_r2", "residual_lag1", "reason_c3"])
    for x in sorted(set(old_by) | set(new_by), key=str):
        o, t = old_by.get(x, {}), new_by.get(x, {})
        ci = t.get("effect_ci95") or [None, None]
        writer.writerow([x[0], x[1], x[2], o.get("verdict", "ABSENT_TEST"), o.get("partial_eta_squared"), t.get("verdict", "NO_TEST"),
                         t.get("p_value"), t.get("q_value"), t.get("effect"), ci[0], ci[1], t.get("informative_clusters"),
                         t.get("values_used"), t.get("covariate_neighbour_r2"), t.get("residual_lag1_autocorrelation"), t.get("reason")])
json.dump(jsonable(out), open(out_path, "w"), indent=1, ensure_ascii=False)
print(json.dumps(jsonable({k: out[k] for k in ("rows", "meta_identical", "c5_by_mode", "c3_by_mode", "verdict_crosstab",
                                                 "c3_inference_status", "c3_cluster_by", "c3_clusters")}), ensure_ascii=False)[:3000])
