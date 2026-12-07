import sys, json
sys.path.insert(0, sys.argv[2])
from collections import Counter
from phonolab.context import ContextTable, context_dependence, jsonable
COLS = ("energy_db", "centroid_hz", "spread_hz", "spectral_slope_db_per_octave", "band3_rel_db", "band5_rel_db",
        "energy_slope_db_per_s", "flux_db", "energy_displacement_hz_per_ms", "regions_per_frame", "peak_energy_fraction",
        "long_tracks", "track_ratio", "energy_change_db", "peak_persistence", "flux_ratio_log")
t = ContextTable.load(sys.argv[1])
cols = [n for n in t.names if any(n.endswith(":" + k) for k in COLS)]
out = {}
for label, kw in (("cluster_recording", {"cluster_by": "source_record_id"}),
                  ("speaker_unit_duration_only", {"covariates": ("duration",)})):
    d = context_dependence(t, cols, splits=("train",), min_group=10, bootstrap=999, effect_bootstrap=0, seed=0, **kw)
    out[label] = {"overall": d["overall"], "clusters": d["clusters"], "cluster_by": d["cluster_by"], "by_mode": d["by_mode"]}
# recordings per speaker unit
rows = t.rows(["train"])
rec = {}
for r in rows:
    m = t.meta[r]; rec.setdefault(m.get("speaker_unit"), set()).add(m.get("source_record_id"))
out["train_recordings"] = len({m for s in rec.values() for m in s}); out["train_speaker_units"] = len(rec)
out["recordings_per_unit"] = dict(Counter(len(v) for v in rec.values()))
json.dump(jsonable(out), open(sys.argv[3], "w"), indent=1)
print(json.dumps(jsonable({k: (v["overall"] if isinstance(v, dict) and "overall" in v else v) for k, v in out.items()})))
