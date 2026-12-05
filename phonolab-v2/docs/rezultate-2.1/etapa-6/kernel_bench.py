"""kernel_bench.py <old phonolab-v2 root> <new phonolab-v2 root>: fused vs unfused kernels, timing and equality.

Each kernel is run from both source trees in separate module namespaces; the
results must be equal (bytes or JSON) and the medians are printed.
"""
import importlib, json, sys, time

import numpy as np


def load(root):
    for name in [m for m in sys.modules if m == "phonolab" or m.startswith("phonolab.")]:
        del sys.modules[name]
    sys.path.insert(0, root)
    try:
        modules = {name: importlib.import_module(f"phonolab.{name}") for name in ("recognize", "validation", "invariance", "fourier")}
    finally:
        sys.path.pop(0)
    return modules


def median(function, repeat=7):
    function()
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        function()
        times.append(time.perf_counter() - start)
    return float(np.median(times))


def decision(m, rng):
    labels = tuple(f"c{i}" for i in range(12))
    rule = m["recognize"].DecisionRule(labels, [0.0], [1.0], np.zeros((1, 12)), np.zeros(12), np.full(12, 0.4),
                                       min_margin=0.1, background_labels=labels[-2:])
    scores = rng.integers(0, 101, (200000, 12)) / 100.0
    valid = rng.random(200000) > 0.05
    return lambda: rule.decide_status(scores, valid)


def summary(m, rng):
    v = m["validation"]
    rows = []
    for index in range(3000):
        obs = v.Observation(f"r{index}", f"s{index % 40}", "src", "clean", ("x",), False, f"o{index}")
        truth = rng.random(12) < 0.2
        rows.append((obs, v._count(rng.random((40, 12)), None, truth, rng.random(12), record=False,
                                   abstained=rng.random(40) < 0.1)))
    labels = tuple(f"c{i}" for i in range(12))
    return lambda: v._summary(rows, labels)


def invariance(m, rng):
    n = 3000
    speakers = rng.integers(0, 24, n).astype(str)
    labels = rng.integers(0, 8, n).astype(str)
    values = rng.standard_normal((n, 6))
    return lambda: m["invariance"].invariance_report(values, labels, speakers, permutations=19)


def stft(m, rng, dtype, size, hop):
    f = m["fourier"]
    audio = rng.standard_normal(64000)
    audio = (audio * 3000).astype(np.int16) if dtype == "int16" else audio
    engine = f.SpectralEngine("cpu", cache_bytes=0, pipeline="off")
    spec = f.WindowSpec(size, hop, "hann", "causal")
    return lambda: engine.stft(audio, 16000, spec).coefficients


def fingerprint(value):
    if isinstance(value, np.ndarray):
        return value.tobytes()
    return json.dumps(value, sort_keys=True, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x))


cases = [("decide_status 200000x12", decision), ("_summary 3000 inregistrari x 12 clase", summary),
         ("invariance_report 3000 randuri, 19 permutari", invariance)]
cases += [(f"STFT 4 s {d} N={n} salt={h} (Hann)", lambda m, r, d=d, n=n, h=h: stft(m, r, d, n, h))
          for d in ("float64", "int16") for n, h in ((512, 1), (2048, 16))]
trees = {"vechi": load(sys.argv[1]), "nou": load(sys.argv[2])}
for name, build in cases:
    times, outputs = {}, {}
    for tree, modules in trees.items():
        function = build(modules, np.random.default_rng(0))
        outputs[tree] = fingerprint(function())
        times[tree] = median(function)
    same = outputs["vechi"] == outputs["nou"]
    print(f"{name:44s} vechi {times['vechi']:.4f} s  nou {times['nou']:.4f} s  "
          f"x{times['vechi'] / times['nou']:.2f}  identic {same}", flush=True)
