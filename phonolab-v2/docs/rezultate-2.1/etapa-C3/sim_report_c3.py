"""Calibration and power of the C3 neighbour test on simulated nulls/alternatives. argv: repo out.json"""
import sys, json
sys.path.insert(0, sys.argv[1])
import numpy as np
from phonolab.context import neighbour_effect, _one_way_p
rng = np.random.default_rng(20261206)
def ar1(n, rho):
    x = np.empty(n); x[0] = rng.standard_normal(); e = rng.standard_normal(n)
    for i in range(1, n): x[i] = rho * x[i - 1] + np.sqrt(1 - rho ** 2) * e[i]
    return x
def user(rho, effect=0.0, sources=20, per=40):
    y = np.concatenate([ar1(per, rho) for _ in range(sources)])
    g = np.tile(np.array(["A"] * (per // 2) + ["B"] * (per // 2)), sources)
    return y + effect * (g == "B"), g, np.repeat(np.arange(sources), per), {"duration": np.full(len(y), 0.07)}, None
def rate(gen, trials):
    rej = naive = tested = 0
    for _ in range(trials):
        y, g, s, cov, cl = gen()
        r = neighbour_effect(y, g, s, cov, clusters=cl, bootstrap=199, effect_bootstrap=0, rng=rng)
        naive += _one_way_p(y, g) <= 0.05
        if r["status"] == "TESTED":
            tested += 1; rej += r["p_value"] <= 0.05
    return {"trials": trials, "tested": tested, "rejections": rej, "rate": rej / max(tested, 1), "naive_F_rate": naive / trials}
out = {"design": "20 recordings x 40 obs, A = first 20 / B = last 20, 70 ms constant, AR(1); 199 bootstrap; alpha 0.05"}
out["null_user_design"] = {str(rho): rate(lambda: user(rho), 200) for rho in (0.0, 0.5, 0.9, 0.95)}
out["power_user_design"] = {f"rho{rho}_delta{d}": rate(lambda: user(rho, d), 100) for rho in (0.0, 0.9) for d in (0.25, 0.5, 1.0)}
def unbalanced():
    ys, gs, ss, ps = [], [], [], []
    for k in range(25):
        lab = np.sort(rng.choice(["a", "b", "c"], 40, p=[0.8, 0.15, 0.05]))[::1 if k % 2 else -1]
        ys.append(ar1(40, 0.9)); gs.append(lab); ss.append(np.full(40, k)); ps.append(np.arange(40) * 0.1)
    return np.concatenate(ys), np.concatenate(gs), np.concatenate(ss), {"position": np.concatenate(ps)}, None
out["null_unbalanced_time_ordered_ar0.9"] = rate(unbalanced, 200)
def session(by):
    ys, gs, ss, cs = [], [], [], []
    for se in range(14):
        drift = ar1(40, 0.95)
        for m in range(4):
            ys.append(drift + 0.5 * rng.standard_normal(40) + rng.normal()); gs.append(np.array(["A"] * 20 + ["B"] * 20))
            ss.append(np.full(40, se * 4 + m)); cs.append(np.full(40, se))
    return np.concatenate(ys), np.concatenate(gs), np.concatenate(ss), {}, np.concatenate(cs) if by else None
out["null_session_drift_cluster_by_recording"] = rate(lambda: session(False), 200)
out["null_session_drift_cluster_by_session"] = rate(lambda: session(True), 200)
def duration(adjust):
    ys, gs, ss, ds = [], [], [], []
    for k in range(25):
        lab = rng.choice(["A", "B"], 30); d = np.where(lab == "B", 0.12, 0.07) + rng.uniform(-0.03, 0.03, 30)
        ys.append(20 * d + rng.standard_normal(30)); gs.append(lab); ss.append(np.full(30, k)); ds.append(d)
    return np.concatenate(ys), np.concatenate(gs), np.concatenate(ss), {"duration": np.concatenate(ds)} if adjust else {}, None
out["null_duration_confound_adjusted"] = rate(lambda: duration(True), 200)
out["null_duration_confound_unadjusted"] = rate(lambda: duration(False), 200)
def heavy():
    ys, gs, ss = [], [], []
    for k in range(20):
        ys.append(rng.standard_t(3, 30) * rng.uniform(0.2, 3.0)); gs.append(rng.choice(["A", "B", "C"], 30)); ss.append(np.full(30, k))
    return np.concatenate(ys), np.concatenate(gs), np.concatenate(ss), {}, None
out["null_heavy_tails_heteroscedastic"] = rate(heavy, 200)
# CI coverage of the effect
cov = {}
for rho in (0.0, 0.8):
    n = 30; lags = np.abs(np.subtract.outer(np.arange(n), np.arange(n)))
    within = 1 - (np.sum(rho ** lags) - n) / (n * (n - 1)) if rho else 1.0
    truth = 0.25 / (0.25 + within); hit = 0; est = []
    for _ in range(200):
        ys, gs, ss = [], [], []
        for k in range(30):
            lab = rng.choice(["A", "B"], n); noise = rng.standard_normal(n) if rho == 0 else ar1(n, rho)
            ys.append(rng.normal() + (lab == "B") + noise); gs.append(lab); ss.append(np.full(n, k))
        r = neighbour_effect(np.concatenate(ys), np.concatenate(gs), np.concatenate(ss), bootstrap=0, effect_bootstrap=400, rng=rng)
        hit += r["effect_ci95"][0] <= truth <= r["effect_ci95"][1]; est.append(r["effect"])
    cov[str(rho)] = {"truth": truth, "coverage": hit / 200, "mean_estimate": float(np.mean(est))}
out["effect_ci_coverage"] = cov
json.dump(out, open(sys.argv[2], "w"), indent=1, default=float)
print(json.dumps(out, indent=1, default=float))
