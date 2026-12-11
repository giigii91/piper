"""Etapa D4: rezoluțiile, hop-ul, tipul ferestrei și acoperirea în funcție de durată (cerința 8).

**Analytic limits** (:func:`analytic_limits`). Under the overlap covariance of :mod:`phonolab.trajectory`
the information a component of clean span ``T`` carries at window ``W`` (type ``w``) and hop ``h`` is the
effective number of independent observations ``n_eff(T; W, w, h) = 1' R^-1 1`` of its GLS points (a quarter
of a window apart). A polynomial description with ``p`` coefficients -- the level (``p = 1``), the slope
(``p = 2``), the curvature (``p = 3``), the third derivative (``p = 4``) -- exists only with
``n_eff >= p`` and ``p + 2`` points; the shortest such span is ``T_min(k; W, w, h)``. Because ``R`` depends
only on ``lag / W``, ``T_min = c_k(w) W`` (up to the hop grid): the limit scales with the window. Two
components ``Delta f`` apart are separated only beyond the main-lobe half width ``b(w) / W``. Both together:
a quantity of order ``k`` of a component that lasts ``T`` next to another one ``Delta f`` away is measurable
*by this estimator* (GLS polynomials on STFT points of one window type, overlap covariance) at some window
length only if ``T Delta f >= c_k(w) b(w)``. Below that product the estimator has not the information it
needs at any window length of that type, and the engine reports the quantity as UNMEASURABLE *by this
estimator*. This is an estimator limit, not a universal physical impossibility: ``c_k`` comes from the
polynomial order, the window autocorrelation and the quarter-window spacing of the GLS points; another
window type, a parametric model of the signal, or the measurable subintervals of a trajectory
(:func:`phonolab.trajectory.measurable_segments`) are not bound by it.

**Empirical check** (:func:`empirical_coverage`). Gliding tone bursts of several durations are measured
through the whole chain at windows from 2 to 240 ms and two window types; per burst and resolution: whether
the slope was measured, whether it is correct (within three of its standard errors of the true slope), and
whether the analytic limit predicted it measurable from the measured clean span.

**Coverage of real components** (:func:`coverage_by_duration`). On the event set: per resolution and
duration band, the share of components whose slope / curvature were measured and the share below the
analytic limit of the GLS estimator (not measurable by it at that resolution).
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from functools import lru_cache

import numpy as np

from .measurement import COSINE_WINDOWS, LOBE_HALF_WIDTH, MeasureConfig
from .reslabels import RES_VALUE, resolution_ms
from .trajectory import GLS_STRIDE, noise_correlation, stride_points

WINDOWS_S = (0.002, 0.004, 0.008, 0.016, 0.032, 0.064, 0.128, 0.24)
ORDERS = {0: "level", 1: "slope", 2: "curvature", 3: "third derivative"}
#: DSR-22 (L13): integer and decimal labels (``res8.5``, ``res7.98186``; :mod:`phonolab.reslabels`)
_RES = re.compile(rf"^(?P<mode>[^:]+):res(?P<ms>{RES_VALUE}):crank(?P<k>\d+):(?P<prop>\w+)$")


def _correlation(lag: np.ndarray, window_s: float, window: str) -> np.ndarray:
    """Correlation that defines ``n_eff`` -- the window autocorrelation for every kind, as in
    :func:`phonolab.trajectory._design` (D9: no calibrated frequency mixture)."""
    return noise_correlation(lag, window_s, window, kind="level")


#: kinds of quantity of :func:`minimum_span` (the limit is the same for all: ``n_eff`` is defined by the window
#: autocorrelation for every kind, as in :func:`phonolab.trajectory._design`)
KINDS = ("level", "frequency", "phase")


def n_eff_span(span_s: float, window_s: float, hop_s: float, window: str = "blackman-harris") -> tuple[float, int]:
    """(n_eff, GLS points) of a component whose clean points cover ``span_s`` at hop ``hop_s``."""
    frames = np.arange(int(math.floor(span_s / hop_s + 1e-9)) + 1)
    picked = frames[stride_points(frames, max(1, int(round(GLS_STRIDE * window_s / hop_s))))]
    lag = (picked[:, None] - picked[None, :]) * hop_s
    R = _correlation(lag, window_s, window)
    try:
        return float(np.sum(np.linalg.solve(R, np.ones(len(picked))))), len(picked)
    except np.linalg.LinAlgError:
        return 1.0, len(picked)


@lru_cache(maxsize=None)
def minimum_span(order: int, window_s: float, hop_s: float, window: str = "blackman-harris",
                 kind: str = "level") -> float:
    """Shortest clean span (s) for which a quantity of ``order`` (0 = level, 1 = slope, ...) exists. ``kind``
    (:data:`KINDS`) names the quantity in the tables; it does not change the limit (see :data:`KINDS`) and an
    unknown kind is refused."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r} (one of {KINDS})")
    p = order + 1
    step = max(1, int(round(GLS_STRIDE * window_s / hop_s)))
    for m in range(1, 400):
        span = (m - 1) * step * hop_s
        n_eff, points = n_eff_span(span, window_s, hop_s, window)
        if n_eff >= p and points >= (p + 2 if order > 0 else 1):
            return span
    return math.inf


def analytic_limits(windows_s=WINDOWS_S, window_types=tuple(COSINE_WINDOWS), hops=("1ms", "W/8", "W/4", "W/2"),
                    orders=(0, 1, 2, 3)) -> dict:
    """``T_min`` per window type, window length, hop, order and kind; the constants ``c_k = T_min / W`` and
    ``b`` (lobe half width x W) and the impossibility products ``c_k b`` (module docstring)."""
    table = []
    constants = defaultdict(dict)
    for wt in window_types:
        b = LOBE_HALF_WIDTH[wt]
        for W in windows_s:
            for hop_name in hops:
                hop = {"1ms": 0.001, "W/8": W / 8, "W/4": W / 4, "W/2": W / 2}[hop_name]
                if hop > W:
                    continue
                for kind in ("level", "frequency"):
                    for k in orders:
                        t = minimum_span(k, W, hop, wt, kind)
                        table.append({"window": wt, "window_ms": W * 1000, "hop": hop_name, "hop_ms": hop * 1000,
                                      "kind": kind, "order": ORDERS[k], "minimum_span_ms": t * 1000,
                                      "minimum_span_windows": t / W, "lobe_half_width_hz": b / W})
        for kind in ("level", "frequency"):
            for k in orders:
                # the constant on the finest hop of the longest window (closest to the continuum limit)
                c = minimum_span(k, max(windows_s), 0.001, wt, kind) / max(windows_s)
                constants[wt][f"{kind}:{ORDERS[k]}"] = {"c_windows": c, "b_bins": b, "estimator_limit_T_df": c * b}
    return {"windows_ms": [w * 1000 for w in windows_s], "window_types": list(window_types), "hops": list(hops),
            "table": table, "constants": dict(constants)}


def _burst(duration: float, slope: float, sr: int, seconds: float, rng) -> tuple[np.ndarray, float, float]:
    t = np.arange(int(seconds * sr)) / sr
    start = (seconds - duration) / 2
    inside = (t >= start) & (t < start + duration)
    f = 700 + slope * (t - start)
    phase = 2 * np.pi * np.cumsum(f) / sr
    x = np.where(inside, 0.3 * np.sin(phase), 0.0) + rng.normal(0, 1e-3, len(t))
    return x, start, start + duration


def empirical_coverage(durations_s=(0.01, 0.02, 0.04, 0.08, 0.16), windows_s=(0.002, 0.004, 0.008, 0.016, 0.032, 0.064,
                       0.128, 0.24), window_types=("blackman-harris", "hann"), slope_hz_per_s=1500.0, sr: int = 16000,
                       seconds: float = 0.5, seed: int = 0, run_windows_s=(0.004, 0.008, 0.016, 0.032, 0.064)) -> dict:
    """Gliding bursts through the whole chain (module docstring)."""
    from .events import CF, entry_dynamics, measure_events

    rng = np.random.default_rng(seed)
    rows = []
    joint_found, run_spans = {}, {}
    bursts = {d: _burst(d, slope_hz_per_s, sr, seconds, rng) for d in durations_s}
    mid_of = {d: 700 + slope_hz_per_s * d / 2 for d in durations_s}

    def located(entry, duration):
        comps, _, dyn = entry_dynamics(entry)
        if not len(comps):
            return None
        i = int(np.argmin(np.abs(comps[:, CF["frequency_hz"]] - mid_of[duration])))
        lobe = float(entry["lobe_hz"])
        if abs(comps[i, CF["frequency_hz"]] - mid_of[duration]) > lobe + slope_hz_per_s * duration / 2:
            return None
        return comps[i], dyn[i]

    for wt in window_types:
        for duration, (x, _, _) in bursts.items():
            # every window in its own configuration (the per-window limit) ...
            for W in windows_s:
                config = MeasureConfig(resolutions_s=(W,), window=wt)
                entry = measure_events(x, sr, 0, len(x), "isolated", config)["resolutions"][0]
                row = {"window": wt, "window_ms": W * 1000, "burst_ms": duration * 1000}
                hit = located(entry, duration)
                if hit is None:
                    rows.append({**row, "found": False})
                    continue
                comp, d = hit
                span = float(comp[CF["last_s"]] - comp[CF["first_s"]])
                fs, se = d.get("fs", math.nan), d.get("fs_se", math.nan)
                predicted = span >= minimum_span(1, W, config.hop_s, wt, "frequency")
                rows.append({**row, "found": True, "span_ms": span * 1000, "slope_measured": bool(math.isfinite(fs)),
                             "slope_correct": bool(math.isfinite(fs) and abs(fs - slope_hz_per_s) <= 3 * se),
                             "predicted_measurable": bool(predicted),
                             "slope_hz_per_s": fs if math.isfinite(fs) else None, "slope_se": se if math.isfinite(se) else None})
            # ... and all windows in one configuration: the cross-resolution UNRESOLVED check of stage C uses the
            # longer windows, whose FM sidebands of a fast glide can remove the shorter windows' points
            ev = measure_events(x, sr, 0, len(x), "isolated", MeasureConfig(resolutions_s=tuple(windows_s), window=wt))
            for entry in ev["resolutions"]:
                joint_found[f"{wt}:{duration * 1000:g}:{float(entry['window_s']) * 1000:g}"] = located(entry, duration) is not None
            if run_windows_s:
                ev = measure_events(x, sr, 0, len(x), "isolated", MeasureConfig(resolutions_s=tuple(run_windows_s), window=wt))
                for entry in ev["resolutions"]:
                    hit = located(entry, duration)
                    run_spans[f"{wt}:{duration * 1000:g}:{float(entry['window_s']) * 1000:g}"] = (
                        float(hit[0][CF["last_s"]] - hit[0][CF["first_s"]]) if hit is not None else 0.0)
    found = [r for r in rows if r["found"]]
    measured = [r for r in found if r["slope_measured"]]
    alone = {f"{r['window']}:{r['burst_ms']:g}:{r['window_ms']:g}": r["found"] for r in rows}
    lost = sorted(k for k, v in alone.items() if v and not joint_found.get(k, False))
    return {"rows": rows, "slope_true_hz_per_s": slope_hz_per_s,
            "measured_below_estimator_limit": sum(1 for r in measured if not r["predicted_measurable"]),
            "predicted_possible": sum(1 for r in found if r["predicted_measurable"]),
            "predicted_possible_but_not_measured": sum(1 for r in found if r["predicted_measurable"] and not r["slope_measured"]),
            "measured": len(measured), "correct_among_measured": sum(1 for r in measured if r["slope_correct"]),
            "found": len(found), "bursts": len(rows),
            "run_configuration": _run_comparison(rows, run_spans),
            "lost_in_joint_configuration": lost,
            "joint_configuration_note": "components found with the window alone but not when the longest windows "
                                        "share the configuration (stage C cross-resolution UNRESOLVED check)"}


def _run_comparison(rows: list[dict], run_spans: dict) -> dict:
    """Clean span with the window alone vs inside the run configuration (shorter spans = points removed by
    the cross-resolution UNRESOLVED check)."""
    ratios, lost = [], []
    for r in rows:
        key = f"{r['window']}:{r['burst_ms']:g}:{r['window_ms']:g}"
        if key in run_spans and r.get("found") and r.get("span_ms"):
            ratios.append(run_spans[key] * 1000 / r["span_ms"])
            if run_spans[key] == 0.0:
                lost.append(key)
    return {"compared": len(ratios), "span_ratio_median": float(np.median(ratios)) if ratios else None,
            "span_ratio_min": float(np.min(ratios)) if ratios else None, "lost": sorted(lost)}


def coverage_by_duration(eventset, rows: np.ndarray, mask: np.ndarray, *, hop_s: float = 0.001,
                         window: str = "blackman-harris", bands_ms=(1, 2, 4, 8, 16, 32, 64, 128, 256, 512),
                         windows: dict | None = None) -> dict:
    """Per mode:resolution and clean-span band: components, shares with a measured slope / curvature and the
    share below the analytic limit of the slope of the GLS estimator (not measurable by it at that
    resolution; an estimator limit, not a physical impossibility).

    DSR-22 (L13): every label, integer or decimal. ``windows`` (:func:`phonolab.reslabels.resolution_windows`)
    gives the exact window of each label (``samples / sample_rate``; the label is rounded to six digits);
    without it the duration is read from the label."""
    stems = defaultdict(set)
    for name in eventset.names:
        m = _RES.match(name)
        if m and m["prop"] == "ton":
            stems[(m["mode"], m["ms"])].add(int(m["k"]))
    out = {}
    take = rows[mask]
    for (mode, ms), ranks in sorted(stems.items(), key=lambda item: (item[0][0], resolution_ms(item[0][1]))):
        exact = (windows or {}).get(f"res{ms}")
        W = exact["window_s"] if exact else resolution_ms(ms) / 1000.0
        limit = {k: minimum_span(k, W, hop_s, window, "frequency") for k in (1, 2)}
        spans, slope, curv = [], [], []
        for k in sorted(ranks):
            p = f"{mode}:res{ms}:crank{k}:"
            ton, st_on = eventset.column(p + "ton")
            toff, st_off = eventset.column(p + "toff")
            ok = (st_on[take] == 1) & (st_off[take] == 1)
            span = (toff[take] - ton[take])[ok]
            spans.append(span)
            for suffix, sink in (("fs", slope), ("fc", curv)):
                if p + suffix in eventset._position:
                    v, s = eventset.column(p + suffix)
                    sink.append((s[take] == 1)[ok])
                else:
                    sink.append(np.zeros(ok.sum(), dtype=bool))
        if not spans:
            continue
        # edge times lie on the frame grid: the span is a whole number of hops (no floating-point residue
        # such as 0.076 - 0.052 = 0.02399... may put a span exactly at the limit below it)
        span = np.round(np.concatenate(spans) / hop_s) * hop_s
        has_s, has_c = np.concatenate(slope), np.concatenate(curv)
        edges = np.asarray(bands_ms, dtype=float) / 1000.0
        band = np.digitize(span, edges)
        table = []
        for j in range(len(edges) + 1):
            sel = band == j
            if not sel.any():
                continue
            lo = 0.0 if j == 0 else bands_ms[j - 1]
            hi = bands_ms[j] if j < len(bands_ms) else math.inf
            table.append({"span_ms": [lo, hi], "components": int(sel.sum()), "slope_measured": float(has_s[sel].mean()),
                          "curvature_measured": float(has_c[sel].mean()),
                          "below_slope_limit": float((span[sel] < limit[1]).mean())})
        out[f"{mode}:res{ms}"] = {"window_ms": resolution_ms(ms), "window_s": W,
                                  "windows": [dict(w) for w in exact["windows"]] if exact else None,
                                  "components": int(len(span)),
                                  "median_span_ms": float(np.median(span) * 1000) if len(span) else None,
                                  "slope_limit_ms": limit[1] * 1000, "curvature_limit_ms": limit[2] * 1000,
                                  "below_gls_limit_slope_share": float((span < limit[1]).mean()) if len(span) else None,
                                  "slope_measured_share": float(has_s.mean()) if len(span) else None,
                                  "slope_measured_below_limit": int((has_s & (span < limit[1])).sum()),
                                  "by_span": table}
    return out


__all__ = ["analytic_limits", "minimum_span", "n_eff_span", "empirical_coverage", "coverage_by_duration", "WINDOWS_S"]
