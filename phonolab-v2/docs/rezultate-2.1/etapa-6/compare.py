"""compare.py <journal A> <journal B>: trials equal after dropping timing/profile fields."""
import json, sys
from phonolab.state import Journal

VOLATILE = {"seconds", "elapsed", "timings", "created_at", "updated_at", "profile", "wall_seconds", "duration_seconds"}

def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items() if k not in VOLATILE and not k.endswith("_seconds") and not k.endswith("_per_second")}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value

def load(path):
    with Journal(path) as journal:
        return [clean(trial) for trial in journal.trials()]

a, b = load(sys.argv[1]), load(sys.argv[2])
same = json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)
print("trials", len(a), len(b), "identical", same)
if not same:
    for x, y in zip(a, b):
        if json.dumps(x, sort_keys=True, default=str) != json.dumps(y, sort_keys=True, default=str):
            for key in sorted(set(x) | set(y)):
                if json.dumps(x.get(key), sort_keys=True, default=str) != json.dumps(y.get(key), sort_keys=True, default=str):
                    print("differs:", x.get("finite_index"), key, str(x.get(key))[:200], "|", str(y.get(key))[:200])
            break
sys.exit(0 if same else 1)
