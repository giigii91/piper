"""D1 / D3 / D4 / D5 TRAIN comparison: global counts (the D4 reference figures), per family, per phoneme.
usage: compare.py <repo> <out.json> <tag=folder> ..."""
import csv, gzip, io, json, sys
from collections import Counter, defaultdict

repo, out = sys.argv[1:3]
runs = dict(a.split("=", 1) for a in sys.argv[3:])
sys.path.insert(0, repo)
from phonolab.uncertainty import family  # noqa: E402


def _open(folder, name):
    for c in (f"{folder}/{name}", f"{folder}/{name}.gz"):
        try:
            return io.TextIOWrapper(gzip.open(c), encoding="utf-8") if c.endswith(".gz") else open(c, encoding="utf-8")
        except FileNotFoundError:
            continue
    return None


def _json(folder, name):
    h = _open(folder, name)
    return json.load(h) if h else {}


def _fam(name):
    try:
        return family(name)
    except Exception:  # noqa: BLE001
        return "unparsed"


def per_family(folder):
    h = _open(folder, "features_events.csv")
    table = defaultdict(Counter)
    for r in (csv.DictReader(h) if h else []):
        f = _fam(r["feature"])
        table[f]["eligible"] += 1
        table[f][r.get("class", "?")] += 1
    return table


def summary(folder):
    s = _json(folder, "summary.json")
    ledger, canc, cl = s.get("ledger") or {}, s.get("cancellation") or {}, s.get("cancellation_ledger") or {}
    paths, contr = s.get("paths") or {}, s.get("contrasts") or {}
    held = _json(folder, "cancellation_held_out.json")
    st = Counter(e.get("status") for e in held.get("evaluated", []))
    gen = cl.get("generated_by_family") or {}
    native = (paths.get("NATIVE_STABILITY_detail") or {}).get("held_out_classes") or {}
    comp = contr.get("complementary") or {}
    return {
        "revision": s.get("revision"), "properties": ledger.get("features_stored"), "eligible": ledger.get("eligible_discovery"),
        "generated": canc.get("relations_generated") or (sum(gen.values()) if gen else None),
        "evaluated": canc.get("relations_evaluated"),
        "unevaluated": sum((cl.get("not_evaluated_by_family") or {}).values()) if cl.get("not_evaluated_by_family") else None,
        "relation_families": len(gen) or None,
        "cancellation_candidates": (canc.get("by_status_discovery") or {}).get("CANDIDATE"),
        "discovery_statuses": canc.get("by_status_discovery"),
        "native_stable": paths.get("NATIVE_STABILITY"), "native_held_out_LABEL": native.get("LABEL"),
        "native_held_out_classes": native,
        "cancellation_confirmed": sum(v for k, v in st.items() if k in ("CONFIRMED", "CONFIRMED_REDUCTION", "CANCELLATION_CONFIRMED")),
        "native_confirmed_exploratory": st.get("NATIVELY_STABLE_HELD_OUT"), "held_out_statuses": dict(st),
        "pairs_separated": contr.get("separated_pairs_any"), "pairs_tested": contr.get("pairs_tested"), "pairs": contr.get("pairs"),
        "complementary": paths.get("COMPLEMENTARY"), "pairs_covered": comp.get("pairs_covered"), "pairs_total": comp.get("pairs_total"),
        "chains_extended": canc.get("chains_extended"), "total_seconds": s.get("total_seconds"),
        "evidence_of_confirmed": canc.get("evidence_of_confirmed"),
        "aggregated_provenance": (s.get("aggregated_provenance") or {}).get("status"),
    }


def labels(folder):
    data = _json(folder, "labels.json")
    return {k: {"segments": v.get("segments"), "units": v.get("units"), "features_tested": v.get("features_tested"),
                "features_bh": v.get("features_bh"), "top": (v.get("top") or [{}])[0].get("feature")} for k, v in data.items()}


report = {"summaries": {t: summary(f) for t, f in runs.items()}}
fams = {t: per_family(f) for t, f in runs.items()}
report["families"] = {t: len(v) for t, v in fams.items()}
names = sorted(set().union(*[set(v) for v in fams.values()]))
report["per_family"] = {n: {t: dict(fams[t].get(n, {})) for t in runs} for n in names}
last = list(runs)[-1]
report["new_families_" + last] = [n for n in names if n in fams[last] and all(n not in fams[t] for t in runs if t != last)]
report["dropped_families_" + last] = [n for n in names if n not in fams[last] and any(n in fams[t] for t in runs if t != last)]
labs = {t: labels(f) for t, f in runs.items()}
report["per_label"] = {k: {t: labs[t].get(k) for t in runs} for k in sorted(set().union(*[set(v) for v in labs.values()]))}
json.dump(report, open(out, "w"), indent=1, ensure_ascii=False, default=str)
keys = ("properties", "eligible", "generated", "evaluated", "unevaluated", "relation_families", "cancellation_candidates",
        "native_stable", "native_held_out_LABEL", "cancellation_confirmed", "native_confirmed_exploratory", "pairs_separated",
        "pairs_tested", "complementary", "pairs_covered", "pairs_total", "chains_extended", "total_seconds")
print("metric".ljust(30), *(t.rjust(10) for t in runs))
print("families (events)".ljust(30), *(str(report["families"][t]).rjust(10) for t in runs))
for k in keys:
    print(k.ljust(30), *(str(report["summaries"][t].get(k)).rjust(10) for t in runs))
