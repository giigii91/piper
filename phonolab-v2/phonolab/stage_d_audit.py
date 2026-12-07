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
    summary = {key: {"n": len(v), "mean_error": float(np.mean(v)), "mean_abs_error": float(np.mean(np.abs(v))),
                     "max_abs_error": float(np.max(np.abs(v)))} for key, v in sorted(errors.items())}
    failed = [c for c in checks if not c["passed"]]
    return {"seeds": seeds, "bootstrap": bootstrap, "test_bootstrap": test_bootstrap, "estimation_errors": summary,
            "checks": checks, "checked": len(checks), "failed": len(failed), "failures": failed,
            "seconds": round(time.time() - clock, 1)}


def write_audit(output: str | Path, **kwargs) -> dict:
    result = run_audit(**kwargs)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=1, default=lambda x: None if isinstance(x, float) and math.isnan(x) else str(x)),
                      encoding="utf-8")
    return result


__all__ = ["synthetic_design", "speaker_corpus", "run_audit", "write_audit"]
