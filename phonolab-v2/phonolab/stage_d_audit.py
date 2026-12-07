"""Etapa D: auditul matematic pe efecte sintetice cunoscute (eroarea de estimare, recuperarea relațiilor).

Every case is generated with known variance components or a known cancellation relation, over several
seeds; the audit reports the estimation error of each effect (estimated share minus the realised share of
the generated component), the class found against the class expected, and the recovery of the known
relations on held-out units. Checks are fixed in advance and never relaxed by this module.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np

from .cancellation import discover, fit_lambda, generate, search, split_units
from .decompose import Design, classify, decompose
from .profiles import recurrent_frequencies

F = "internal:res16"


def synthetic_design(units=36, labels=6, reps=3, seed=0, recordings=1, durations=None, single_label=False):
    rng = np.random.default_rng(seed)
    rows = [(u, l, r) for u in range(units) for l in range(labels) for r in range(reps)]
    if single_label:
        rows = [(u, u % labels, r) for u in range(units) for r in range(reps * 2)]
    ui = np.array([u for u, _, _ in rows])
    li = np.array([l for _, l, _ in rows])
    ri = np.array([r for _, _, r in rows]) % recordings
    n = len(rows)
    position = np.zeros(n)
    for u in range(units):
        idx = np.flatnonzero(ui == u)
        position[idx] = rng.permutation(len(idx)) * 0.1
    duration = rng.uniform(0.05, 0.15, n) if durations is None else durations(li, rng)
    order = np.argsort(position + ui * 1000)
    labels_arr = np.array([f"p{l}" for l in li])
    prev, nxt = np.empty(n, dtype=object), np.empty(n, dtype=object)
    for u in range(units):
        idx = order[ui[order] == u]
        prev[idx] = ["#"] + list(labels_arr[idx[:-1]])
        nxt[idx] = list(labels_arr[idx[1:]]) + ["#"]
    design = Design(np.array([f"s{u}" for u in ui]), labels_arr, duration, position, prev.astype(str), nxt.astype(str),
                    np.array([""] * n), np.array([f"s{u}r{r}" for u, r in zip(ui, ri)]), np.array([f"seg{i}" for i in range(n)]))
    return design, ui, li, ri, rng


def speaker_corpus(seed=1, units=45, labels=8, reps=3, power=1.0):
    """Speaker-scaled frequencies, intensity-shifted levels, rate-scaled times (known cancellations)."""
    design, ui, li, _, rng = synthetic_design(units=units, labels=labels, reps=reps, seed=seed)
    n = len(ui)
    scale = np.exp(rng.normal(0, 0.12, units))[ui]
    g1, g2 = rng.uniform(300, 800, labels)[li], rng.uniform(1000, 2400, labels)[li]
    f1 = scale * g1 * np.exp(rng.normal(0, 0.01, n))
    f2 = scale ** power * g2 * np.exp(rng.normal(0, 0.01, n))
    intensity = rng.normal(0, 6, units)[ui] + rng.normal(0, 3, n)
    l1 = intensity + rng.normal(0, 4, labels)[li] + rng.normal(0, 0.5, n)
    l2 = intensity + rng.normal(0, 4, labels)[li] + rng.normal(0, 0.5, n)
    rate = np.exp(rng.normal(0, 0.2, units))[ui] * np.exp(rng.normal(0, 0.05, n))
    duration = rate * rng.uniform(0.06, 0.14, labels)[li]
    t1, t2 = duration * rng.uniform(0.1, 0.4, labels)[li], duration * rng.uniform(0.5, 0.9, labels)[li]
    design.duration = duration
    present = np.ones(n, bool)
    columns = {f"{F}:rank1:f": (f1, present), f"{F}:rank2:f": (f2, present), f"{F}:rank1:L": (l1, present),
               f"{F}:rank2:L": (l2, present), f"{F}:rank1:tmax": (t1, present), f"{F}:rank2:tmax": (t2, present)}
    return columns, design


def _check(rows, case, name, passed, **values):
    rows.append({"case": case, "check": name, "passed": bool(passed), **values})


def run_audit(seeds: int = 5, bootstrap: int = 60, test_bootstrap: int = 199) -> dict:
    checks, errors = [], {}
    clock = time.time()

    def err(key, value):
        errors.setdefault(key, []).append(float(value))

    for seed in range(seeds):
        design, ui, li, _, rng = synthetic_design(units=40, labels=8, seed=100 + seed)
        n = len(ui)
        ue, le, noise = rng.normal(0, 1, 40)[ui], rng.normal(0, 1, 8)[li], rng.normal(0, 0.5, n)
        for name, (parts, expected) in {"speaker_only": ((ue,), "UNIT"), "phoneme_only": ((le,), "LABEL"),
                                        "speaker_and_phoneme": ((ue, le), "UNIT_AND_LABEL"), "noise_only": ((), "BOUNDED_SMALL")}.items():
            y = sum(parts, noise)
            r = decompose(y, np.ones(n, bool), design, bootstrap=bootstrap, within_test=True, test_bootstrap=test_bootstrap,
                          rng=np.random.default_rng(seed))
            total = np.var(y)
            true_u = np.var(ue) / total if any(p is ue for p in parts) else 0.0
            true_l = np.var(le) / total if any(p is le for p in parts) else 0.0
            err(f"{name}:unit", r["blocks"]["unit"]["omega2"] - true_u)
            err(f"{name}:label", r["blocks"]["label"]["omega2"] - true_l)
            _check(checks, name, f"class seed {seed}", classify(r) == expected, found=classify(r), expected=expected)
        # interaction
        inter = rng.normal(0, 1, (40, 8))[ui, li]
        y = ue + le + inter + noise
        r = decompose(y, np.ones(n, bool), design)
        err("interaction:interaction", r["blocks"]["interaction"]["omega2"] - np.var(inter) / np.var(y))
        # channel vs speaker (confirmed_speaker, 2 recordings per speaker)
        d2, ui2, li2, ri2, rng2 = synthetic_design(units=40, labels=5, reps=4, recordings=2, seed=200 + seed)
        channel = rng2.normal(0, 1, (40, 2))[ui2, ri2]
        speaker = rng2.normal(0, 1, 40)[ui2]
        noise2 = rng2.normal(0, 0.3, len(ui2))
        for name, part in (("channel", channel), ("speaker", speaker)):
            y = part + noise2
            r = decompose(y, np.ones(len(ui2), bool), d2, mode="confirmed_speaker")
            share = np.var(part) / np.var(y)
            err(f"{name}:recording_component", r["blocks"]["recording"]["component_share"] - (share if name == "channel" else 0.0))
            err(f"{name}:speaker_component", r["blocks"]["unit"]["component_share"] - (share if name == "speaker" else 0.0))
        # duration-driven and context-driven pseudo-phonetic properties
        d3, ui3, li3, _, rng3 = synthetic_design(units=30, labels=6, seed=300 + seed,
                                                 durations=lambda li, rng: (0.04 + 0.03 * li) * rng.uniform(0.6, 1.4, len(li)))
        r = decompose(50 * d3.duration + rng3.normal(0, 0.1, len(ui3)), np.ones(len(ui3), bool), d3, bootstrap=bootstrap,
                      within_test=True, test_bootstrap=test_bootstrap, rng=np.random.default_rng(seed))
        _check(checks, "duration_driven", f"class seed {seed}", classify(r) == "DURATION_OR_CONTEXT", found=classify(r))
        effect = {f"p{k}": v for k, v in enumerate(rng3.normal(0, 1.5, 6))} | {"#": 0.0}
        y = np.array([effect[x] for x in d3.next]) + rng3.normal(0, 0.3, len(ui3))
        r = decompose(y, np.ones(len(ui3), bool), d3)
        _check(checks, "context_driven", f"next share > label share, seed {seed}",
               r["blocks"]["next"]["omega2"] > 0.5 and r["blocks"]["label"]["omega2"] < 0.06,
               next_share=r["blocks"]["next"]["omega2"], label_share=r["blocks"]["label"]["omega2"])
        # cancellation relations
        columns, cdesign = speaker_corpus(seed=400 + seed)
        relations = generate(list(columns))
        discovery, held = split_units(cdesign.unit, salt=f"audit{seed}")
        out = search(columns, cdesign, relations, discovery=discovery, held_out=held, top=10, bootstrap=bootstrap * 2,
                     test_bootstrap=test_bootstrap, rng=np.random.default_rng(seed))
        status = {e["name"]: e["status"] for e in out["evaluated"]}
        scored = {s["name"]: s for s in out["discovery"]}
        for name, label in ((f"{F}:rank:log(f2/f1)", "frequency_ratio"), (f"{F}:rank:L2-L1", "level_difference"),
                            (f"{F}:rank:(tmax2-tmax1)/duration", "rate_normalised_time")):
            _check(checks, f"cancellation:{label}", f"recovered on held-out units, seed {seed}",
                   status.get(name) == "REDUCES_UNIT_EFFECT_HELD_OUT", status=status.get(name))
        _check(checks, "cancellation:raw_time_difference", f"not a reduction, seed {seed}",
               scored[f"{F}:rank:tmax2-tmax1"]["status"] != "CANDIDATE" or status.get(f"{F}:rank:tmax2-tmax1") != "REDUCES_UNIT_EFFECT_HELD_OUT",
               status=scored[f"{F}:rank:tmax2-tmax1"]["status"])
        columns, cdesign = speaker_corpus(seed=500 + seed, power=0.5)
        relation = next(r for r in generate(list(columns)) if r["op"] == "power")
        discovery, _ = split_units(cdesign.unit)
        err("power_relation:lambda", fit_lambda(columns, relation, cdesign, np.isin(cdesign.unit, list(discovery))) - 0.5)
        # constant formula and collapse
        d4, ui4, li4, _, rng4 = synthetic_design(units=36, labels=6, seed=600 + seed)
        f1 = np.exp(rng4.normal(0, 0.12, 36))[ui4] * rng4.uniform(300, 800, 6)[li4]
        present = np.ones(len(ui4), bool)
        for name, f2, expected in (("exact", 2 * f1, "CONSTANT"),
                                   ("noise_only", 2 * f1 * np.exp(rng4.normal(0, 0.01, len(ui4))), "COLLAPSE")):
            cols = {f"{F}:rank1:f": (f1, present), f"{F}:rank2:f": (f2, present)}
            found = {s["name"]: s for s in discover(cols, d4, generate(list(cols)), discovery=set(d4.unit))}
            _check(checks, f"constant_formula:{name}", f"seed {seed}", found[f"{F}:rank:log(f2/f1)"]["status"] == expected,
                   found=found[f"{F}:rank:log(f2/f1)"]["status"], expected=expected)
    # deterministic structural cases
    design, ui, li, _, rng = synthetic_design(units=8, labels=4)
    r = decompose(rng.normal(size=len(ui)), np.ones(len(ui), bool), design, min_units=12)
    _check(checks, "insufficient_units", "INSUFFICIENT", r["status"] == "INSUFFICIENT", status=r["status"])
    design, ui, li, _, rng = synthetic_design(units=24, labels=4, single_label=True)
    r = decompose(rng.normal(0, 1, 4)[li] + rng.normal(0, 0.3, len(ui)), np.ones(len(ui), bool), design)
    _check(checks, "unit_label_confounded", "label NON_IDENTIFIABLE, no LABEL/UNIT class",
           r["blocks"]["label"]["identifiable"] == "NON_IDENTIFIABLE" and classify(r) not in ("LABEL", "UNIT", "UNIT_AND_LABEL"),
           found=classify(r))
    design, ui, li, _, rng = synthetic_design(units=30, labels=6)
    present = (li != 0) & ~((li == 1) & (rng.random(len(ui)) < 0.8))
    r = decompose(rng.normal(0, 1, 6)[li] + rng.normal(0, 0.3, len(ui)), present, design)
    _check(checks, "systematically_missing", "coverage bias and missing label reported",
           r["coverage_biased"] and r["missing_labels"] == ["p0"], missing=r["missing_labels"])
    design, ui, li, _, rng = synthetic_design(units=30, labels=6)
    common = 900 * np.exp(rng.normal(0, 0.08, 30))[ui]
    segments = [{"label": f"p{li[i]}", "id": f"seg{i}", "clusters": np.array([[common[i], 5, 0, -20], [2000 + 300 * li[i], 5, 0, -25]]),
                 "lobe_hz": 60.0, "alive": True} for i in np.flatnonzero(ui == 0)]
    found = recurrent_frequencies(segments)
    shared = [f for f in found if f["shared_fraction"] == 1.0]
    _check(checks, "common_to_all_phonemes", "one recurrent frequency shared by every label",
           len(shared) == 1 and abs(shared[0]["median_hz"] - common[ui == 0][0]) < 60,
           shared=[f["median_hz"] for f in shared])
    d2_checks(checks, errors, seeds=seeds, bootstrap=bootstrap, test_bootstrap=test_bootstrap)
    summary = {key: {"n": len(v), "mean_error": float(np.mean(v)), "mean_abs_error": float(np.mean(np.abs(v))),
                     "max_abs_error": float(np.max(np.abs(v)))} for key, v in sorted(errors.items())}
    failed = [c for c in checks if not c["passed"]]
    return {"seeds": seeds, "bootstrap": bootstrap, "test_bootstrap": test_bootstrap, "estimation_errors": summary,
            "checks": checks, "checked": len(checks), "failed": len(failed), "failures": failed,
            "seconds": round(time.time() - clock, 1)}


G = "internal:res64"


def ranked_corpus(seed, *, shared, ranks=9, units=45, labels=8, reps=3):
    """crank1..ranks frequencies; only the ranks in ``shared`` share one unit scale."""
    design, ui, li, _, rng = synthetic_design(units=units, labels=labels, reps=reps, seed=seed)
    n = len(ui)
    common = np.exp(rng.normal(0, 0.12, units))[ui]
    present = np.ones(n, bool)
    columns = {}
    for k in range(1, ranks + 1):
        scale = common if k in shared else np.exp(rng.normal(0, 0.12, units))[ui]
        columns[f"{G}:crank{k}:f"] = (scale * rng.uniform(400 * k - 200, 400 * k, labels)[li] * np.exp(rng.normal(0, 0.01, n)),
                                      present)
    return columns, design


def _confirmed(columns, design, bootstrap, test_bootstrap):
    relations = [r for r in generate(list(columns)) if r["op"] == "logratio"]
    discovery, held = split_units(design.unit)
    out = search(columns, design, relations, discovery=discovery, held_out=held, top=len(relations), bootstrap=bootstrap,
                 test_bootstrap=test_bootstrap)
    return sorted(e["name"] for e in out["evaluated"] if e["status"] == "REDUCES_UNIT_EFFECT_HELD_OUT")


def uncertainty_calibration(resolutions=(0.016, 0.032, 0.064), snr_db=(10, 20, 30), seeds=8) -> list[dict]:
    """Empirical sd of frequency / level of a sinusoid in white noise (independent windows) against the
    per-point model of :mod:`phonolab.events` (KAPPA_F, KAPPA_L)."""
    from .events import KAPPA_F, KAPPA_L
    from .measurement import LOBE_HALF_WIDTH, MeasureConfig, analyze

    sr, rows = 16000, []
    for resolution in resolutions:
        config = MeasureConfig(resolutions_s=(resolution,))
        for snr in snr_db:
            f_err, l_err, peak_snr = [], [], []
            for seed in range(seeds):
                rng = np.random.default_rng(seed)
                t = np.arange(int(0.4 * sr)) / sr
                f0, amplitude = 1000 + rng.uniform(-30, 30), 0.1
                sigma = amplitude / np.sqrt(2) / 10 ** (snr / 20)
                x = amplitude * np.cos(2 * np.pi * f0 * t + rng.uniform(0, 6)) + sigma * rng.standard_normal(len(t))
                res = analyze(x, sr, config).resolutions[0]
                peaks = res.peaks()
                keep = (peaks.flags == 0) & (np.abs(peaks.frequency - f0) < 50)
                frames = np.unique(peaks.frame[keep])[::res.spec.size // res.spec.hop]
                keep &= np.isin(peaks.frame, frames)
                f_err += list(peaks.frequency[keep] - f0)
                l_err += list(20 * np.log10(peaks.amplitude[keep] / amplitude))
                peak_snr += list(peaks.snr_db[keep])
            root = np.sqrt(2 * 10 ** (np.median(peak_snr) / 10))
            lobe = LOBE_HALF_WIDTH[config.window] * sr / res.spec.size
            rows.append({"resolution_s": resolution, "snr_db": snr, "points": len(f_err),
                         "peak_snr_db": float(np.median(peak_snr)),
                         "sd_f_hz": float(np.std(f_err)), "model_sd_f_hz": float(KAPPA_F * lobe / root),
                         "sd_level_db": float(np.std(l_err)), "model_sd_level_db": float(KAPPA_L * 8.686 / root)})
    return rows


def d2_checks(checks: list, errors: dict, *, seeds: int, bootstrap: int, test_bootstrap: int) -> None:
    """Checks of the D2 families (high-rank / distant invariants, no invariant, fitted linear coefficient,
    uncertainty calibration, relative phase, reliability, denominator test)."""
    from .events import measure_events, segment_features
    from .grammar import evaluate as evaluate_typed, stability
    from .measurement import MeasureConfig

    for seed in range(seeds):
        found = _confirmed(*ranked_corpus(100 + seed, shared=(7, 8)), bootstrap, test_bootstrap)
        _check(checks, "high_rank_invariant", f"seed {seed}", found == [f"{G}:crank:log(f8/f7)"], found=found)
        found = _confirmed(*ranked_corpus(200 + seed, shared=(1, 9)), bootstrap, test_bootstrap)
        _check(checks, "distant_frequency_invariant", f"seed {seed}", f"{G}:crank:log(f9/f1)" in found, found=found)
        found = _confirmed(*ranked_corpus(300 + seed, shared=()), bootstrap, test_bootstrap)
        _check(checks, "no_invariant_no_confirmation", f"seed {seed}", found == [], found=found)
        design, ui, li, _, rng = synthetic_design(units=45, labels=8, seed=400 + seed)
        n = len(ui)
        intensity = rng.normal(0, 6, 45)[ui]
        present = np.ones(n, bool)
        cols = {f"{G}:crank1:L": (intensity + rng.normal(0, 4, 8)[li] + rng.normal(0, 0.4, n), present),
                f"{G}:crank2:L": (0.5 * intensity + rng.normal(0, 4, 8)[li] + rng.normal(0, 0.4, n), present)}
        relation = next(r for r in generate(list(cols)) if r["op"] == "lin")
        discovery, _ = split_units(design.unit)
        lam = fit_lambda(cols, relation, design, np.isin(design.unit, list(discovery)))
        errors.setdefault("linear_lambda", []).append(lam - 0.5)
        _check(checks, "linear_coefficient", f"seed {seed}", abs(lam - 0.5) < 0.1, found=lam, expected=0.5)
    for row in uncertainty_calibration():
        ok = row["sd_f_hz"] <= row["model_sd_f_hz"] and row["sd_level_db"] <= row["model_sd_level_db"]
        _check(checks, "uncertainty_model_conservative", f"{row['resolution_s']} s, {row['snr_db']} dB", ok, **row)
    sr = 16000
    for psi in (0.0, np.pi / 2):
        values = []
        for shift in (0, 37, 211):
            t = (np.arange(int(0.35 * sr)) + shift) / sr
            phase = 2 * np.pi * np.cumsum(180 * (1 + 0.03 * np.sin(2 * np.pi * 4 * t))) / sr
            x = 0.1 * np.cos(phase) + 0.05 * np.cos(2 * phase + psi)
            features = segment_features(measure_events(x, sr, 0, len(x), "isolated", MeasureConfig(resolutions_s=(0.032,))))
            values.append(math.atan2(features["isolated:res32:crank1~2:rph_s"][1], features["isolated:res32:crank1~2:rph_c"][1]))
        _check(checks, "relative_phase_time_shift_invariant", f"psi {psi:.2f}",
               max(abs((v - psi + math.pi) % (2 * math.pi) - math.pi) for v in values) < 0.02, found=values)
    rng = np.random.default_rng(1)
    n, present = 200, np.ones(200, bool)
    f1 = 500 + rng.normal(0, 1.0, n)
    cols = {f"{G}:crank1:f": (f1, present), f"{G}:crank2:f": (f1 + 300 + rng.normal(0, 1.0, n), present),
            f"{G}:crank1:f_se": (np.full(n, 5.0), present), f"{G}:crank2:f_se": (np.full(n, 5.0), present)}
    relation = next(r for r in generate([f"{G}:crank1:f", f"{G}:crank2:f"]) if r["op"] == "diff")
    values, ok, extra = evaluate_typed(relation, cols, np.ones(n), with_uncertainty=True)
    result = stability(values, ok, extra, present)
    _check(checks, "noise_dominated_relation_unmeasurable", "UNMEASURABLE", result["status"] == "UNMEASURABLE",
           status=result["status"], reliability=result.get("reliability"))
    cols[f"{G}:crank2:f"] = (np.where(np.arange(n) == 3, f1 + 1.0, f1 + 300), present)
    cols[f"{G}:crank3:f"] = (f1 + 900, present)
    cols[f"{G}:crank3:f_se"] = (np.full(n, 5.0), present)
    relation = next(r for r in generate([f"{G}:crank{k}:f" for k in (1, 2, 3)]) if r["op"] == "distratio")
    values, ok, extra = evaluate_typed(relation, cols, np.ones(n), with_uncertainty=True)
    _check(checks, "denominator_not_distinguishable_from_zero", "row refused, never clipped",
           not ok[3] and extra["reasons"].get("DENOMINATOR_NOT_DISTINGUISHABLE_FROM_ZERO") == 1, reasons=extra["reasons"])


def write_audit(output: str | Path, **kwargs) -> dict:
    result = run_audit(**kwargs)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=1, default=lambda x: None if isinstance(x, float) and math.isnan(x) else str(x)),
                      encoding="utf-8")
    return result


__all__ = ["synthetic_design", "speaker_corpus", "ranked_corpus", "uncertainty_calibration", "d2_checks", "run_audit",
           "write_audit"]
