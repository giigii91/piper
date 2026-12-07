"""D3 vs D4 TRAIN comparison: global counts, per family, per phoneme (exploratory, UNVERIFIED corpus)."""
import csv, gzip, io, json, sys
from collections import Counter, defaultdict

repo, d3, d4, out = sys.argv[1:5]
sys.path.insert(0, repo)
from phonolab.uncertainty import family  # noqa: E402


def _open(folder, name):
    for candidate in (f"{folder}/{name}", f"{folder}/{name}.gz"):
        try:
            if candidate.endswith(".gz"):
                return io.TextIOWrapper(gzip.open(candidate), encoding="utf-8")
            return open(candidate, encoding="utf-8")
        except FileNotFoundError:
            continue
    return None


def _json(folder, name):
    handle = _open(folder, name)
    return json.load(handle) if handle else None


def _features(folder):
    handle = _open(folder, "features_events.csv")
    return list(csv.DictReader(handle)) if handle else []


def _per_family(rows):
    table = defaultdict(Counter)
    for r in rows:
        name = r["feature"]
        try:
            fam = family(name)
        except Exception:                      # noqa: BLE001 -- a D3 name the D4 parser no longer knows
            fam = "unparsed"
        table[fam]["eligible"] += 1
        table[fam][r["class"]] += 1
    return table


def _summary(folder):
    s = _json(folder, "summary.json") or {}
    ledger = s.get("ledger") or {}
    canc = s.get("cancellation") or {}
    cl = s.get("cancellation_ledger") or {}
    paths = s.get("paths") or {}
    contr = s.get("contrasts") or {}
    held = _json(folder, "cancellation_held_out.json") or {}
    statuses = Counter(e.get("status") for e in held.get("evaluated", []))
    return {"features_stored": ledger.get("features_stored"), "entries_stored": ledger.get("entries_stored"),
            "eligible_discovery": ledger.get("eligible_discovery"),
            "event_classes": (s.get("events") or {}).get("summary", {}).get("classes"),
            "aggregated_classes": (s.get("aggregated") or {}).get("summary", {}).get("classes"),
            "relations_generated": sum((cl.get("generated_by_family") or {}).values()) or cl.get("generated"),
            "relations_evaluated": canc.get("relations_evaluated"),
            "candidates": (canc.get("by_status_discovery") or {}).get("CANDIDATE"),
            "discovery_statuses": canc.get("by_status_discovery"), "chains_extended": canc.get("chains_extended"),
            "evaluated_by_family": cl.get("evaluated_by_family"), "generated_by_family": cl.get("generated_by_family"),
            "held_out_selected": canc.get("selected"), "held_out_statuses": dict(statuses),
            "paths": {k: v for k, v in paths.items() if not k.endswith("_detail")},
            "native_held_out_classes": (paths.get("NATIVE_STABILITY_detail") or {}).get("held_out_classes"),
            "contrasts": {k: contr.get(k) for k in ("properties", "pairs_tested", "separated_pairs_any", "never_separated",
                                                    "groups_not_separated")},
            "complementary": contr.get("complementary"), "recording_sensitive_properties": s.get("recording_sensitive_properties"),
            "total_seconds": s.get("total_seconds")}


def _labels(folder):
    data = _json(folder, "labels.json") or {}
    return {k: {"segments": v.get("segments"), "units": v.get("units"), "features_tested": v.get("features_tested"),
                "features_bh": v.get("features_bh"), "top": (v.get("top") or [{}])[0].get("feature")} for k, v in data.items()}


rows3, rows4 = _features(d3), _features(d4)
fam3, fam4 = _per_family(rows3), _per_family(rows4)
families = sorted(set(fam3) | set(fam4))
per_family = {f: {"D3": dict(fam3.get(f, {})), "D4": dict(fam4.get(f, {}))} for f in families}
new_families = [f for f in families if f not in fam3]
lab3, lab4 = _labels(d3), _labels(d4)
contrasts4 = _json(d4, "contrasts.json") or {}
excl = (contrasts4.get("exclusivity") or {}).get("per_label", {})
per_label = {}
for k in sorted(set(lab3) | set(lab4)):
    e = excl.get(k) or {}
    best = (e.get("best") or [{}])[0]
    per_label[k] = {"D3": lab3.get(k), "D4": lab4.get(k),
                    "D4_exclusivity": {"best_feature": best.get("feature"), "auc": best.get("auc"), "ovl": best.get("ovl"),
                                       "rival": best.get("rival"), "auc_ci95": best.get("auc_ci95"),
                                       "max_potential": e.get("max_potential"), "rare": e.get("rare"),
                                       "unmeasurable_here_measurable_elsewhere": len(e.get("unmeasurable_here_measurable_elsewhere") or [])}}
label_class = {"D3": Counter(), "D4": Counter()}
for tag, rows in (("D3", rows3), ("D4", rows4)):
    for r in rows:
        label_class[tag][r["class"]] += 1
order_families = {f: v for f, v in per_family.items() if ":o_" in f}
report = {"D3": _summary(d3), "D4": _summary(d4), "event_classes": {k: dict(v) for k, v in label_class.items()},
          "new_families": new_families, "families_d3": len(fam3), "families_d4": len(fam4),
          "per_family": per_family, "order_families": order_families, "per_label": per_label}
json.dump(report, open(out, "w"), indent=1, ensure_ascii=False, default=str)
print(json.dumps({k: report[k] for k in ("D3", "D4", "event_classes", "families_d3", "families_d4")}, indent=1,
                 ensure_ascii=False, default=str)[:6000])
print("new families", len(new_families), new_families[:60])
