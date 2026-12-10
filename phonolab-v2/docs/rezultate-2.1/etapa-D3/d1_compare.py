"""D1 results under the D3 rules: the 40 held-out relations (36 promising) with the paired bootstrap, the
lambda audit of the power relations, the 105 LABEL properties (discovery / held-out / contrasts / variance)."""
import csv, json, sys, time
from collections import Counter

import numpy as np

repo, d1_events, d1_out, ctx, out_path, workers = sys.argv[1:7]
sys.path.insert(0, repo)
from phonolab.cancellation import confirm, split_units  # noqa: E402
from phonolab.context import ContextTable  # noqa: E402
from phonolab.contrasts import analyze_contrasts  # noqa: E402
from phonolab.decompose import Projector, _shares  # noqa: E402
from phonolab.inference import lambda_audit, variance_profile  # noqa: E402
from phonolab.stage_d import (HELD_OUT_INDEPENDENCE, EventSet, _columns, align_context_rows, decompose_features,  # noqa: E402
                              design_for, is_evidence)

t0 = time.time()
with np.load(d1_events, allow_pickle=False) as data:
    names = [str(n) for n in data["names"]]
    es = EventSet.from_dense(names, data["values"], data["states"], json.loads(str(data["meta"])))
design, keep, evidence = design_for(es.meta, "source_recording")
rows = np.flatnonzero(keep)
discovery, held = split_units(design.unit)
in_disc = np.isin(design.unit, list(discovery))
in_held = ~in_disc
report = {"protocol": {"discovery_units": len(discovery), "held_out_units": len(held), "independence": HELD_OUT_INDEPENDENCE}}
print("loaded", es.shape, round(time.time() - t0, 1), flush=True)

# 1. the 40 relations of the D1 held-out verdict
old = json.load(open(f"{d1_out}/cancellation_held_out.json"))["evaluated"]
inputs = sorted({n for r in old for n in r["inputs"]})
columns = _columns(es, inputs, rows)
selected = [{"name": r["name"], "op": r["op"], "inputs": r["inputs"], "family": r["family"], "lambda": r.get("lambda"),
             "medians": None, "path": "CANCELLATION", **{k: (r.get("discovery") or {}).get(k) for k in ("unit_share", "label_share", "gain")}}
            for r in old]
new = confirm(columns, design, selected, held_out=held, bootstrap=200, test_bootstrap=199, rng=np.random.default_rng(0),
              independence=HELD_OUT_INDEPENDENCE)
rows_out = []
for o, e in zip(old, new["evaluated"]):
    paired = e.get("paired") or {}
    raw, rank = paired.get("raw") or {}, paired.get("rank") or {}
    rows_out.append({"relation": e["name"], "op": e["op"], "lambda": e.get("lambda"), "d1_status": o["status"],
                     "d3_status": e["status"], "reduction_type": e.get("reduction_type"), "reason": e.get("reason"),
                     "units": paired.get("units"), "rows": paired.get("rows"),
                     "valid_replicates": paired.get("valid_replicates"), "invalid_replicates": paired.get("invalid_replicates"),
                     "delta": raw.get("delta"), "delta_ci95": raw.get("delta_ci95"), "relative_reduction": raw.get("relative_reduction"),
                     "p_iut_raw": raw.get("p_iut"), "p_iut_rank": rank.get("p_iut"), "phi_p_raw": raw.get("phi_p_iut"),
                     "phi_p_rank": rank.get("phi_p_iut"), "relation_unit": raw.get("relation_unit_share"),
                     "relation_unit_ci95": raw.get("relation_unit_share_ci95"), "relation_label": raw.get("relation_label_share"),
                     "inputs": [{k: i.get(k) for k in ("input", "unit_share", "unit_share_ci95", "difference", "difference_ci95",
                                                       "p_value", "phi_difference", "phi_p_value", "label_loss", "residual_increase",
                                                       "residual_increase_p_value")} for i in raw.get("per_input", [])],
                     "within_label_ci95": e["held_out"].get("within_unit_label_ci95"), "within_label_p": e["held_out"].get("within_unit_label_p"),
                     "label_coverage_biased": e["held_out"].get("label_coverage_biased"),
                     "marginal_rule": paired.get("marginal_rule_diagnostic"), "confirmation_p": e.get("confirmation_p"),
                     "confirmation_bh": e.get("confirmation_bh"), "rank_agreement": e.get("rank_agreement"),
                     "variance_relation": (paired.get("variance") or [None])[0],
                     "variance_inputs": (paired.get("variance") or [None])[1:]})
report["relations"] = {"summary": new["summary"], "transitions": dict(Counter(f"{r['d1_status']}->{r['d3_status']}" for r in rows_out)),
                       "reduction_types": dict(Counter(r["reduction_type"] for r in rows_out)), "items": rows_out}
print("relations", report["relations"]["transitions"], round(time.time() - t0, 1), flush=True)

# 2. lambda audit of the power relations
audits = []
for r in selected:
    if r["op"] != "power":
        continue
    a, b = r["inputs"]
    both = columns[a][1] & columns[b][1]
    item = {"relation": r["name"], "lambda_d1": r["lambda"]}
    for part, mask in (("discovery", in_disc), ("held_out", in_held), ("all_train", np.ones(len(in_disc), bool))):
        item[part] = lambda_audit(columns[a][0], columns[b][0], both & mask, design, reference=1000.0, bootstrap=400,
                                  rng=np.random.default_rng(25))
    audits.append(item)
report["lambda_audit"] = audits
print("lambda", [(x["relation"], x["lambda_d1"], x["all_train"].get("point", {}).get("ols")) for x in audits], flush=True)

# 3. the 105 LABEL properties of D1
label_events = [r["feature"] for r in csv.DictReader(open(f"{d1_out}/features_events.csv")) if r["class"] == "LABEL"]
label_agg = [r["feature"] for r in csv.DictReader(open(f"{d1_out}/features_aggregated.csv")) if r["class"] == "LABEL"]
d1_rows = {r["feature"]: r for f in ("features_events.csv", "features_aggregated.csv") for r in csv.DictReader(open(f"{d1_out}/{f}"))}
cols = _columns(es, label_events, rows)
table = ContextTable.load(ctx)
# DSR-29 / AR-09: the join on the segment id is used only when it is injective
take, alignment = align_context_rows(table, design.segment_id)
if take is None:
    raise SystemExit(f"stage C table not aligned with the event rows: {alignment}")
pos = {n: j for j, n in enumerate(table.names)}
for n in label_agg:
    cols[f"aggregated:{n}"] = (table.values[take, pos[n]], table.states[take, pos[n]] == 1)
names_all = label_events + [f"aggregated:{n}" for n in label_agg]
disc = decompose_features(cols, design, names_all, unit_mode="source_recording", bootstrap=100, test_bootstrap=199,
                          min_units=12, workers=int(workers), seed=0, mask=in_disc)
hold = decompose_features(cols, design, names_all, unit_mode="source_recording", bootstrap=100, test_bootstrap=199,
                          min_units=12, workers=int(workers), seed=1, mask=in_held)
contr = analyze_contrasts(cols, names_all, design, in_disc)
items = []
for n in names_all:
    base = n.split("aggregated:", 1)[-1]
    values, present = cols[n]
    rr = present & in_disc & np.isfinite(values)
    prof = None
    if rr.sum() > 30:
        sub = design.subset(np.flatnonzero(rr))
        share = _shares(Projector(sub, nested=False), values[rr])
        prof = variance_profile(values[rr], sub, share)
    d, h = disc[n], hold[n]
    items.append({"feature": n, "d1_class": "LABEL", "d1_unit_total": float(d1_rows[base]["unit_total"] or "nan"),
                  "d1_label": float(d1_rows[base]["label"] or "nan"), "discovery_class": d["class"],
                  "discovery_unit_total": d.get("unit_total"), "discovery_unit_ci95": d.get("unit_total_ci95"),
                  "discovery_unit_adjusted_ci95": (d.get("blocks", {}).get("unit") or {}).get("ci95"),
                  "discovery_label": (d.get("blocks", {}).get("label") or {}).get("omega2"),
                  "discovery_within_label_ci95": (d.get("within_unit_label_test") or {}).get("effect_ci95"),
                  "discovery_labels_covered": d.get("labels_covered"), "discovery_coverage_biased": d.get("coverage_biased"),
                  "held_out_class": h["class"], "held_out_unit_ci95": h.get("unit_total_ci95"),
                  "held_out_within_label_ci95": (h.get("within_unit_label_test") or {}).get("effect_ci95"),
                  "variance": prof, "separated_pairs": contr.get("separated_by_feature", {}).get(n)})
report["label_properties"] = {
    "count": len(items), "events": len(label_events), "aggregated": len(label_agg),
    "discovery_classes": dict(Counter(i["discovery_class"] for i in items)),
    "held_out_classes": dict(Counter(i["held_out_class"] for i in items)),
    "transitions": dict(Counter(f"{i['discovery_class']}->{i['held_out_class']}" for i in items)),
    "label_on_both": [i["feature"] for i in items if i["discovery_class"] == "LABEL" and i["held_out_class"] == "LABEL"],
    "contrasts": {k: contr.get(k) for k in ("properties", "pairs", "pairs_tested", "separated_pairs_any", "never_separated",
                                            "groups_not_separated", "hardest_pairs", "complementary", "one_vs_rest",
                                            "labels_without_one_vs_rest_property", "counterexamples")},
    "items": items}
print("label", report["label_properties"]["discovery_classes"], report["label_properties"]["held_out_classes"], flush=True)
report["seconds"] = round(time.time() - t0, 1)
json.dump(report, open(out_path, "w"), indent=1, default=lambda x: None if isinstance(x, float) and x != x else (sorted(x) if isinstance(x, set) else str(x)))
print("done", report["seconds"], flush=True)
