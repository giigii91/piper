import sys, json, numpy as np, importlib.util
def load(path):
    spec = importlib.util.spec_from_file_location("inv"+str(abs(hash(path))), path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
old, new = load(sys.argv[1]), load(sys.argv[2])
rng = np.random.default_rng(1)
same = True
for trial in range(200):
    n = int(rng.integers(6, 80)); d = int(rng.integers(1, 4)); k = int(rng.integers(2, 5)); s = int(rng.integers(2, 6))
    speakers = rng.integers(0, s, n)
    labels = np.where(rng.random(n) < 0.5, speakers % k, rng.integers(0, k, n)).astype(str)  # classes tied to speakers
    values = np.round(rng.standard_normal((n, d)), 1)  # ties in distances
    a = old.invariance_report(values, labels, speakers.astype(str), permutations=9)
    b = new.invariance_report(values, labels, speakers.astype(str), permutations=9)
    if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
        same = False; print(trial, a, b); break
print("edge cases identical:", same)
