import sys, time, json, numpy as np, importlib.util
def load(path):
    spec = importlib.util.spec_from_file_location("inv"+str(abs(hash(path))), path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
old, new = load(sys.argv[1]), load(sys.argv[2])
rng = np.random.default_rng(0)
same = True; to = tn = 0.0
for trial in range(30):
    n = int(rng.integers(300, 3000)); d = int(rng.integers(1, 12)); k = int(rng.integers(2, 8)); s = int(rng.integers(3, 20))
    labels = rng.integers(0, k, n).astype(str); speakers = rng.integers(0, s, n).astype(str)
    values = rng.standard_normal((n, d)) + labels.astype(int)[:, None] * 0.3
    records = (speakers.astype(object) + "-" + rng.integers(0, 30, n).astype(str)).astype(str)
    t = time.perf_counter(); a = old.invariance_report(values, labels, speakers, records=records); to += time.perf_counter() - t
    t = time.perf_counter(); b = new.invariance_report(values, labels, speakers, records=records); tn += time.perf_counter() - t
    same &= json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
print(f"identical reports: {same}; old {to:.2f}s new {tn:.2f}s speedup {to/tn:.2f}x")
