"""Etapa D4: analiza traiectoriilor complete ale componentelor și a relațiilor lor dinamice.

Everything here works on the *measured* points of a trajectory (frame, time, frequency, level, phase, SNR,
group delay) stored by :mod:`phonolab.events`; nothing is interpolated and no value is produced where the
resolution or the duration does not allow the measurement (NaN = UNMEASURABLE).

**Noise covariance of overlapping windows** (requirement 8). Consecutive frames of one resolution overlap,
so their measurement errors are correlated. For white noise the correlation is known exactly:

* level and phase errors of frames ``lag`` seconds apart correlate as the normalised autocorrelation of
  the analysis window, ``r_w(lag / window)``;
* the reassigned-frequency error correlates as the autocorrelation of the window *derivative*,
  ``r_w'(lag / window)`` (it becomes negative half a window apart).

Both were checked against the real measurement chain (``stage-d-audit`` / ``test_stage_d4``: empirical
0.951 / 0.430 vs model 0.953 / 0.460 for the level at 1 / 4 ms with a 16 ms window, 0.869 / -0.238 vs
0.868 / -0.243 for the frequency). On real trajectories the reassigned-frequency error also carries a
share of the plain window autocorrelation (span / interference terms) whose size is *not known*: D5 fixed it
at ``RHO_F = 0.10`` (``R = 0.9 R_w' + 0.1 R_w``), a value calibrated on blackman-harris that underestimated
the slope SE with the Hann window (up to 3.2x at 8 ms / 40 dB, 11.6x at 8 ms / 15 dB on the nonlinear
trajectory, ``docs/rezultate-2.1/etapa-C5/rho_f.json``). D9 removes the constant:

* **the admissible frequency-error correlations** are the whole convex family
  ``R(rho) = (1 - rho) R_w' + rho R_w``, ``rho`` in [0, 1] (:func:`correlation_family`), computed from the
  *effective* window of the measurement; the level / phase correlation is ``R_w`` alone (verified exact);
* the variance of every *linear* estimator (GLS coefficients, means, steps, divided differences) is affine
  in ``rho``, so its maximum over the family is reached at an extreme: the reported variance is the
  maximum over ``{R_w', R_w}`` (sandwich ``A Sigma_k A'``) -- exact worst case, no calibrated value;
* **the selection of the points** (which frames are clean changes with the noise; on a moving trajectory it
  moves the span and therefore the derivative at its centre -- the 11.6x case, where the frame selection
  changed the identity of the points) is a variance the noise model does not contain: the GLS standard
  errors are at least the delete-one jackknife over the GLS points, each deletion re-centring the span
  (exact leave-one-out GLS, :func:`_jackknife`). The jackknife only raises an SE (it underestimates under
  positive correlation, so it is a floor, never a replacement).

:func:`gls_fits` fits polynomials by generalised least squares with the working covariance ``D R_w D``
(``D`` = per-point standard errors; positive definite and never exploiting the negative lobe of ``R_w'``) on
points a quarter of a window apart (closer frames add almost no information and make ``R`` ill-conditioned).
The information actually present is the effective number of independent observations ``n_eff = 1' R_w^-1 1``;
a fit with ``p`` coefficients needs ``n_eff >= p`` and at least ``p + 2`` points, otherwise it does not exist --
overlapping windows are never counted as independent observations. The residual scale is the reduced
chi-square against the *largest* residual variance any admissible model predicts (``tr((I - H) M_k)``); the
covariance is inflated by it when it exceeds 1.

**Degree selection** (:func:`derivatives`): the derivative of order ``k`` is taken from the lowest degree
``m`` in ``k .. k + EXTRA_DEGREES`` whose polynomial is adequate (reduced chi-square below the
``1 - ADEQUACY_ALPHA`` quantile) or, failing that, whose derivative is stable against degree ``m + 2``
(Hausman: ``|d_{m+2} - d_m| <= 2 sqrt|var_{m+2} - var_m|``). When no degree qualifies, or the comparison
degree cannot be fitted, the derivative is UNMEASURABLE (NaN) *by this estimator*, with the reason
(``d{k}_lim``: 1 = information -- ``n_eff`` or the points of this resolution and span are not enough for the
polynomial or its comparison degree; 2 = model -- every admissible degree is rejected and moves the
derivative: the motion is more complex than a low polynomial over the whole span). Neither is a physical
impossibility: a shorter window, another estimator or a subinterval may measure what this fit cannot. On
real speech most components last 5-10 ms, so at 32-64 ms windows ``n_eff ~ 1``: their slopes are not
measurable by the GLS estimator at those resolutions and are reported as such.

**Measurable segments** (:func:`measurable_segments`, D6). Derivatives never span an interval that no
measured window covers (:func:`pieces`). *Every* piece is researched, not only the longest; a piece whose
slope fails for the *model* reason is halved in time, recursively, down to the subintervals where it is
measurable (or that cannot hold a fit): each segment carries its start, duration, ``n_eff``, the
derivatives of order 1-3 with standard errors and reasons, and its stability state.

**Stability** (D6). Demonstrated stability and undetectable variation are kept apart: ``stab = 1`` the
variation is demonstrated (``|d1| > 2 SE``), ``stab = 0`` stability is demonstrated *down to the bound*
``|d1| + 2 SE`` (``*_ub``), ``stab`` missing = not decidable (the slope is not measurable: a variation may
exist and stay undetected). In the shape events, ``stable`` intervals are those that consecutive small steps
*decide* (:func:`_decided_runs`), and ``undec`` measures the steps that show neither a significant change
nor demonstrated stability.

**Correlation of two autocorrelated series** (:func:`bartlett`): the effective sample size of Bartlett
(1946), ``n / (1 + 2 sum_k rho_x(k) rho_y(k))``, from the sample autocorrelations of both detrended series;
the correlation is measurable only with ``n_B >= 4``.

**Shape events** (:func:`shape_events`, :func:`shape_event_list`): computed separately on every
continuously measured piece (no step, run, extremum or inflection spans an unmeasured interval). Steps
between *independent* windows (one window apart) count only beyond twice their standard deviation (the
overlap covariance of the two windows included); runs of equal direction give the rising / falling
intervals; a maximum (minimum) is a rising (falling) run followed by a falling (rising) one, located at the
turning window; an inflection is a sign change of significant *second divided differences* on the real
window times, ``2 [(v2 - v1) / (t2 - t1) - (v1 - v0) / (t1 - t0)] / (t2 - t0)`` (the second derivative of
the parabola through three windows; D5 used ``v2 - 2 v1 + v0``, which on a non-uniform grid -- a dropped
window -- changes sign without any curvature), with the exact standard error under the overlap covariance.
Each located event carries the time uncertainty of half a window.
"""

from __future__ import annotations

import math
import re
from functools import lru_cache

import numpy as np

#: D9-L22: the exported time of a derivative is the centre its fit evaluates it at (AC-27); the ratio of two
#: frequency slopes is formed on their common frames only, with the cross-covariance bound (AC-06). D9-L23: the
#: Hausman test of the degree compares the two estimators on one covariance and the same jackknife replicates
#: (AC-25), a missing higher degree no longer hides an adequate lower one (AC-26), every indexed segment exports
#: the bound of its stability (AC-32). D9-L24: Bartlett's effective size from autocorrelations at physical lags
#: (AC-30); the time derivatives of the level tilt keep the octave in their unit (AC-11)
TRAJECTORY_REVISION = "D9-L24"
#: points used by the GLS fits: a quarter of a window apart
GLS_STRIDE = 0.25
#: grid of the window autocorrelations (lag as a fraction of the window)
_GRID = 2048
#: minimum Bartlett effective sample size of a correlation between two series
MIN_BARTLETT = 4.0
#: level of the chi-square test of a polynomial description of a trajectory
ADEQUACY_ALPHA = 0.001
#: highest extra polynomial degree tried for a derivative whose own-degree polynomial is rejected
EXTRA_DEGREES = 2
#: reasons a derivative is not measured by the GLS estimator (``d{k}_lim``; 0 = measured)
LIMIT_INFORMATION, LIMIT_MODEL = 1, 2
#: a subinterval is split further only if both halves keep at least this many points (a slope needs
#: ``p + 2 = 4`` GLS points; fewer cannot hold a fit, so splitting stops there)
MIN_SPLIT_POINTS = 4


@lru_cache(maxsize=None)
def _autocorrelations(window: str) -> tuple[np.ndarray, np.ndarray]:
    """Normalised autocorrelation of the window and of its derivative on a grid of lags (fractions of the
    window length; generalized-cosine windows of :mod:`phonolab.measurement`)."""
    from .measurement import COSINE_WINDOWS

    coefficients = COSINE_WINDOWS[window]
    n = np.arange(_GRID)
    w = sum((-1) ** k * a * np.cos(2 * np.pi * k * n / _GRID) for k, a in enumerate(coefficients))
    dw = sum(-(-1) ** k * a * k * np.sin(2 * np.pi * k * n / _GRID) for k, a in enumerate(coefficients))
    out = []
    for x in (w, dw):
        full = np.correlate(x, x, mode="full")[_GRID - 1:]
        out.append(full / full[0])
    return out[0], out[1]


def pair_noise_correlation(separation_hz: float, window_s: float, window: str = "blackman-harris", *,
                           kind: str = "level") -> float:
    """Bound on the correlation of the measurement errors of two components ``separation_hz`` apart in the
    same frame (D5; D4 assumed them independent). White noise gives the coefficients of one frame at two
    frequencies the correlation ``|sum w^2 e^(-i 2 pi d t)| / sum w^2`` (``w'`` for the frequency, which is
    measured through the derivative window): 1 for coincident lines, about 0 beyond the main lobe. The sign
    of the correlation of the derived errors is not known, so relations use it as a worst case."""
    from .measurement import COSINE_WINDOWS

    coefficients = COSINE_WINDOWS[window]
    n = np.arange(_GRID)
    if kind == "frequency":
        x = sum(-(-1) ** k * a * k * np.sin(2 * np.pi * k * n / _GRID) for k, a in enumerate(coefficients))
    else:
        x = sum((-1) ** k * a * np.cos(2 * np.pi * k * n / _GRID) for k, a in enumerate(coefficients))
    phase = np.exp(-2j * np.pi * float(separation_hz) * window_s * n / _GRID)
    return float(min(1.0, abs(np.sum(x ** 2 * phase)) / np.sum(x ** 2)))


def correlation_family(lag_s: np.ndarray, window_s: float, window: str, kind: str) -> list[np.ndarray]:
    """Admissible error correlations of measurements ``lag_s`` apart (D9, module docstring): ``[R_w]`` for the
    level / phase, the two extremes ``[R_w', R_w]`` of the convex family for the reassigned frequency (the
    worst case of any linear estimator over the family is at one of them)."""
    level = noise_correlation(lag_s, window_s, window, kind="level")
    if kind != "frequency":
        return [level]
    return [noise_correlation(lag_s, window_s, window, kind="frequency"), level]


def worst_quadratic(c: np.ndarray, family: list[np.ndarray]) -> float:
    """``max_k c' R_k c`` (the variance of a linear combination under the worst admissible correlation)."""
    return max(float(c @ R @ c) for R in family)


def noise_correlation(lag_s: np.ndarray, window_s: float, window: str = "blackman-harris", *,
                      kind: str = "level") -> np.ndarray:
    """Correlation of the measurement errors of two frames ``lag_s`` apart (``kind``: ``level`` / ``phase``
    -> window autocorrelation, ``frequency`` -> autocorrelation of the window derivative)."""
    r_w, r_dw = _autocorrelations(window)
    table = r_dw if kind == "frequency" else r_w
    u = np.abs(np.asarray(lag_s, dtype=float)) / max(window_s, 1e-300)
    index = np.minimum(np.rint(u * _GRID).astype(np.int64), _GRID - 1)
    return np.where(u < 1.0, table[index], 0.0)


def stride_points(frames: np.ndarray, step: int) -> np.ndarray:
    """Positions of points at least ``step`` frames apart (greedy from the first)."""
    chosen, last = [], None
    for i, frame in enumerate(np.asarray(frames)):
        if last is None or frame - last >= step:
            chosen.append(i)
            last = frame
    return np.asarray(chosen, dtype=np.int64)


def _design(times, sd, frames, *, hop_s, window_s, window, kind):
    """Points of a GLS fit (a quarter of a window apart), the Cholesky factor ``L`` of the working error
    covariance ``D R_w D``, the whitened covariances ``M_k = L^-1 D R_k D L^-T`` of every admissible model
    (:func:`correlation_family`), the working precision ``P`` and the effective number of independent
    observations (window autocorrelation)."""
    from scipy.linalg import cholesky

    times, sd, frames = (np.asarray(x, dtype=float) for x in (times, sd, frames))
    if hop_s <= 0 or window_s <= 0 or len(times) < 3:
        return None
    step = max(1, int(round(GLS_STRIDE * window_s / hop_s)))
    pick = stride_points(frames, step)
    t, s, fr = times[pick], sd[pick], frames[pick]
    if len(t) < 3 or np.ptp(t) <= 0 or not np.all(np.isfinite(s)) or not np.all(s > 0):
        return None
    lag = (fr[:, None] - fr[None, :]) * hop_s
    family = correlation_family(lag, window_s, window, kind)
    R_window = family[-1]
    try:
        chol_w = cholesky(R_window, lower=True)
    except np.linalg.LinAlgError:
        return None
    from scipy.linalg import solve_triangular

    ones = solve_triangular(chol_w, np.ones(len(t)), lower=True)
    L = chol_w * s[:, None]
    Linv = solve_triangular(L, np.eye(len(t)), lower=True)
    D = np.diag(s)
    whitened = [Linv @ (D @ R @ D) @ Linv.T for R in family]
    return {"pick": pick, "t": t, "L": L, "M": whitened, "P": Linv.T @ Linv, "n_eff": float(ones @ ones)}


def _jackknife_variance(replicates: np.ndarray) -> np.ndarray:
    """Delete-one jackknife variance ``(n - 1) / n * sum_i (x_i - mean)^2`` of the replicates (rows)."""
    n = len(replicates)
    return (n - 1) / n * np.sum((replicates - replicates.mean(axis=0)) ** 2, axis=0)


def _jackknife(t: np.ndarray, X: np.ndarray, y: np.ndarray, P: np.ndarray, beta: np.ndarray, C: np.ndarray,
               centre: float, half: float, p: int) -> np.ndarray | None:
    """Delete-one jackknife *replicates* (n x p: row i = the value and the derivatives 1 ... p - 1 with point i
    left out) at the centre of the span (D9): exact leave-one-out GLS (dummy-variable identity ``beta_-i = beta
    - C X'P e_i (e_i'P r) / (e_i'P e_i - e_i'P X C X'P e_i)``), each derivative of the refitted polynomial taken
    at the centre of the *remaining* points (a different selection of frames moves the span). None when a
    deletion leaves no fit. AC-25 (L23): the replicates are kept (not only their variance) so that two degrees
    fitted on the same points are compared on the *same* deletions (:func:`hausman_contrast`)."""
    n = len(t)
    PX = P @ X
    A = C @ PX.T                                         # column i: C X'P e_i
    r = y - X @ beta
    Pr = P @ r
    denom = np.diag(P) - np.einsum("ij,ji->i", PX, A)
    if not np.all(np.isfinite(denom)) or np.any(denom <= 0):
        return None
    betas = beta[None, :] - (A * (Pr / denom)[None, :]).T  # n x p
    centres = (t.sum() - t) / (n - 1)
    tau = (centres - centre) / half
    out = np.zeros((n, p))
    for k in range(p):
        scale = math.factorial(k) / half ** k if k else 1.0
        acc = np.zeros(n)
        for j in range(k, p):
            acc += betas[:, j] * (math.factorial(j) / math.factorial(j - k) / math.factorial(k)) * tau ** (j - k)
        out[:, k] = acc * scale
    return out


def gls_fits(times, values, sd, frames, *, hop_s: float, window_s: float, window: str = "blackman-harris",
             kind: str = "level", degrees=(1, 2, 3)) -> dict:
    """Generalised least-squares polynomials of every ``degree`` with the overlap covariance (see the module
    docstring), sharing one covariance factorisation. Returns ``{"n_eff", "points", degree: fit}`` where a
    fit holds the value at the centre (``level``, ``level_se``), the derivatives ``d1`` ... ``d{degree}`` with
    standard errors and the reduced chi-square; a degree whose information is not there is missing. ``centre``:
    the time at which the value and the derivatives are evaluated (mean time of the GLS points)."""
    from scipy.linalg import solve_triangular

    base = _design(times, sd, frames, hop_s=hop_s, window_s=window_s, window=window, kind=kind)
    if base is None:
        return {"n_eff": math.nan, "points": 0}
    y = np.asarray(values, dtype=float)[base["pick"]]
    t, L = base["t"], base["L"]
    centre, half = float(np.mean(t)), float(np.ptp(t) / 2)
    # AC-27 (L22): the derivatives of every degree are evaluated at ``centre`` (the mean time of the GLS points,
    # not the midpoint of the span); it is returned so a reported value carries the time it refers to
    out = {"n_eff": base["n_eff"], "points": int(len(y)), "centre": centre}
    if not np.all(np.isfinite(y)):
        return out
    # AC-25 (L23): the whitened admissible covariances, shared by every degree (internal: underscore keys are
    # never features; they let :func:`hausman_contrast` compare two degrees under one covariance)
    out["_M"] = base["M"]
    tau = (t - centre) / half
    yw = solve_triangular(L, y, lower=True)
    n = len(t)
    for degree in degrees:
        p = degree + 1
        # p coefficients need p *independent* observations (overlapping windows are never counted as
        # independent: n_eff of the window autocorrelation) and one residual degree of freedom for the test
        # of the polynomial and the scale of the residuals
        if base["n_eff"] < p or len(t) < p + 2:
            continue
        X = np.vander(tau, p, increasing=True)
        Xw = solve_triangular(L, X, lower=True)
        beta, _, rank, _ = np.linalg.lstsq(Xw, yw, rcond=None)
        if rank < p:
            continue
        cov0 = np.linalg.inv(Xw.T @ Xw)
        resid = yw - Xw @ beta
        df = n - p
        # D9: sandwich variance under every admissible noise model, the worst one kept per coefficient;
        # residual scale against the largest residual variance an admissible model predicts
        Q = np.eye(n) - Xw @ cov0 @ Xw.T
        expected = max(float(np.trace(Q @ M)) for M in base["M"])
        chi2 = float(resid @ resid) / expected if expected > 0 else math.inf
        var = np.max([np.diag(cov0 @ Xw.T @ M @ Xw @ cov0) for M in base["M"]], axis=0) * max(1.0, chi2)
        replicates = _jackknife(t, X, y, base["P"], beta, cov0, centre, half, p) if n >= p + 3 else None
        jack = _jackknife_variance(replicates) if replicates is not None else None
        scales = np.array([1.0] + [math.factorial(k) / half ** k for k in range(1, p)])
        model = np.maximum(var, 0.0) * scales ** 2
        total = model if jack is None else np.maximum(model, jack)
        fit_adequate = chi2 <= chi2_limit(df)
        fit = {"chi2": chi2, "df": df, "degree": degree, "adequate": bool(fit_adequate), "level": float(beta[0]),
               "level_se": float(math.sqrt(total[0])),
               "selection_dominant": bool(jack is not None and np.any(jack > model)),
               "jackknife": jack is not None,
               # AC-25 (L23): row k = the weights of the k-th derivative on the whitened data (value k = 0), so
               # d_k = _w[k] @ L^-1 y; and the jackknife replicates (n x p) or None
               "_w": (cov0 @ Xw.T) * scales[:, None], "_reps": replicates}
        for k in range(1, p):
            fit[f"d{k}"] = float(beta[k] * scales[k])
            fit[f"d{k}_se"] = float(math.sqrt(total[k]))
        out[degree] = fit
    return out


def gls(times, values, sd, frames, *, hop_s: float, window_s: float, window: str = "blackman-harris",
        kind: str = "level", degree: int = 1) -> dict | None:
    """One GLS polynomial (:func:`gls_fits`): the fit of ``degree`` with ``n_eff`` / ``points``, or None."""
    fits = gls_fits(times, values, sd, frames, hop_s=hop_s, window_s=window_s, window=window, kind=kind,
                    degrees=(degree,))
    if degree not in fits:
        return None
    return {"n_eff": fits["n_eff"], "points": fits["points"],
            **{key: value for key, value in fits[degree].items() if not key.startswith("_")}}


@lru_cache(maxsize=4096)
def chi2_limit(df: int) -> float:
    """Upper ``1 - ADEQUACY_ALPHA`` quantile of the reduced chi-square with ``df`` degrees of freedom."""
    from scipy.stats import chi2

    return float(chi2.ppf(1 - ADEQUACY_ALPHA, df) / df) if df >= 1 else math.inf


@lru_cache(maxsize=4096)
def f_limit(q: int, df: int) -> float:
    """Upper ``1 - ADEQUACY_ALPHA`` quantile of F(q, df): q more polynomial coefficients are significant."""
    from scipy.stats import f

    return float(f.ppf(1 - ADEQUACY_ALPHA, q, df)) if df >= 1 else math.inf


def hausman_contrast(fits: dict, m: int, k: int) -> dict | None:
    """AC-25 (L23): the contrast ``d_k(m + 2) - d_k(m)`` of two GLS polynomials fitted on the *same* points
    (:func:`gls_fits`) and its variance, computed from the contrast itself, never from the two separate standard
    errors. Both estimators are linear in the same whitened data, ``d_k = w @ L^-1 y``, so the contrast has the
    weights ``g = w(m + 2) - w(m)`` and, under every admissible covariance ``M_j`` (:func:`correlation_family`),
    the variance ``g' M_j g`` -- the cross term ``-2 Cov`` included, and the same covariance for both estimators
    (``per_model``). The largest is kept (the worst admissible model, as for every GLS standard error) and is
    inflated by the reduced chi-square of the *higher* degree only: under the hypothesis tested (the excess
    scatter does not move the derivative) the residual scale of degree m + 2 estimates the unmodelled noise for
    both estimators, whereas that of degree m also contains the motion being tested, so inflating by it would
    widen the test as much as the motion is large (the decision would not depend on the size of the motion).
    ``variance`` (the one the decision uses) is this variance under the tested hypothesis. When both degrees have
    jackknife replicates, the contrast of the replicates on the *same* deletions gives the jackknife variance of
    the contrast (``jackknife``), reported as evidence but **not** used as a floor: the lower degree is
    inadequate whenever this test is reached, and under the alternative its deletion replicates move with the
    bias of the lower polynomial, so the jackknife grows in proportion to the motion being tested (a floor would
    again make the verdict independent of the size of the motion, and accept a biased derivative whose standard
    error does not cover the truth). An error of the test without the floor rejects a stable derivative -- the
    conservative direction: a higher degree with its own standard error, or no derivative -- never a biased one
    accepted. None when either degree is missing or the scale is not finite. The identity ``Var = Var(m + 2) -
    Var(m)`` of nested GLS holds only for the working covariance with no inflation and no jackknife; there this
    variance equals it."""
    fit, higher = fits.get(m), fits.get(m + 2)
    if fit is None or higher is None or f"d{k}" not in higher or f"d{k}" not in fit:
        return None
    if "_w" not in fit or "_w" not in higher or "_M" not in fits:
        return None
    g = higher["_w"][k] - fit["_w"][k]
    per_model = [float(g @ M @ g) for M in fits["_M"]]
    inflation = max(1.0, float(higher["chi2"]))
    if not math.isfinite(inflation):
        return None
    model = max(per_model) * inflation
    jack = None
    if fit["_reps"] is not None and higher["_reps"] is not None:
        jack = float(_jackknife_variance(higher["_reps"][:, k] - fit["_reps"][:, k]))
    return {"diff": float(higher[f"d{k}"] - fit[f"d{k}"]), "per_model": per_model, "inflation": inflation,
            "model": model, "jackknife": jack, "variance": model}


def _stable_derivative(fits: dict, m: int, k: int) -> bool | None:
    """Whether the k-th derivative of the degree-m polynomial is unchanged by the residual structure: it agrees
    with the derivative of the degree m + 2 polynomial (two more coefficients, so odd and even shapes are both
    seen) within twice the standard deviation of their difference (Hausman; AC-25, L23: the variance of the
    contrast itself under a common covariance and on common jackknife replicates, :func:`hausman_contrast`).
    None when the higher degree cannot be fitted (not decidable)."""
    contrast = hausman_contrast(fits, m, k)
    if contrast is None:
        return None
    return bool(abs(contrast["diff"]) <= 2 * math.sqrt(contrast["variance"]))


#: AC-26 (L23): why a degree was chosen for a derivative (``d{k}_rule``): its polynomial describes the trajectory
#: (chi-square test), or the excess scatter does not move the derivative (:func:`_stable_derivative`)
RULE_ADEQUATE, RULE_STABLE = 1, 2


def _polynomial_degree(fits: dict, k: int) -> tuple[int | None, int, int, int]:
    """Degree whose polynomial gives the k-th derivative (see :func:`derivatives`): ``(m, 0, rule, open)``,
    or ``(None, reason, 0, open)`` with the reason :data:`LIMIT_INFORMATION` / :data:`LIMIT_MODEL`. ``rule``:
    :data:`RULE_ADEQUATE` / :data:`RULE_STABLE`; ``open``: the number of lower degrees passed over because their
    comparison with degree m + 2 was not decidable (that degree missing). AC-26 (L23): an undecidable comparison
    no longer ends the search -- the next degree, which may be fitted and adequate, is examined; only when no
    examined degree is chosen and some comparison was undecidable is the information insufficient
    (:data:`LIMIT_INFORMATION`), otherwise no low polynomial follows the motion (:data:`LIMIT_MODEL`)."""
    undecided = 0
    for m in range(k, k + EXTRA_DEGREES + 1):
        fit = fits.get(m)
        if fit is None:
            return None, LIMIT_INFORMATION, 0, undecided   # not enough independent information for this degree
        if fit["adequate"]:
            return m, 0, RULE_ADEQUATE, undecided
        stable = _stable_derivative(fits, m, k)
        if stable is None:
            undecided += 1                             # cannot tell motion from extra noise at this degree
            continue
        if stable:
            return m, 0, RULE_STABLE, undecided        # the excess scatter does not move the derivative
    # no low polynomial follows the motion over this span, unless a comparison could not be made
    return None, (LIMIT_INFORMATION if undecided else LIMIT_MODEL), 0, undecided


def derivatives(times, values, sd, frames, *, hop_s: float, window_s: float, window: str, kind: str,
                max_order: int = 3) -> dict:
    """k-th derivative at the centre for k = 1 ... ``max_order`` from the polynomial of the lowest degree
    m = k ... k + :data:`EXTRA_DEGREES` that either describes the trajectory (chi-square test at
    :data:`ADEQUACY_ALPHA`) or whose derivative the excess scatter does not move (:func:`_stable_derivative`:
    the scatter is then noise the per-point model does not see -- interference between components, irregular
    motion -- and the standard error is inflated by the reduced chi-square). When
    the derivative changes with every degree up to k + EXTRA_DEGREES (a vibrato, a fast glide that no low
    polynomial follows) or the information for the higher degree is missing, the derivative is NaN
    (UNMEASURABLE by this estimator): no derivative is estimable from these points over this span. Also
    ``n_eff``, ``d{k}_deg`` (the degree used), ``d{k}_lim`` (0 measured, :data:`LIMIT_INFORMATION`,
    :data:`LIMIT_MODEL`) and ``centre`` (the time every derivative refers to, see :func:`gls_fits`). AC-26
    (L23): a comparison with degree m + 2 that cannot be made (that degree missing) no longer hides a higher
    degree that is fitted and adequate (:func:`_polynomial_degree`); the reason of the decision is kept in
    ``d{k}_rule`` (:data:`RULE_ADEQUATE` / :data:`RULE_STABLE`, NaN when not measured) and ``d{k}_open`` (the
    number of lower degrees passed over undecided) -- evidence of this function, not exported features."""
    fits = gls_fits(times, values, sd, frames, hop_s=hop_s, window_s=window_s, window=window, kind=kind,
                    degrees=tuple(range(1, max_order + EXTRA_DEGREES + 3)))
    out = {"n_eff": fits["n_eff"], "centre": fits.get("centre", math.nan)}
    for k in range(1, max_order + 1):
        m, reason, rule, undecided = _polynomial_degree(fits, k)
        fit = fits.get(m) if m is not None else None
        out[f"d{k}"] = fit[f"d{k}"] if fit else math.nan
        out[f"d{k}_se"] = fit[f"d{k}_se"] if fit else math.nan
        out[f"d{k}_deg"] = float(m) if fit else math.nan
        out[f"d{k}_lim"] = 0.0 if fit else float(reason or LIMIT_INFORMATION)
        # AC-26 (L23): the reason of the decision (internal evidence, not exported as a feature)
        out[f"d{k}_rule"] = float(rule) if fit else math.nan
        out[f"d{k}_open"] = float(undecided)
    return out


def mean_se(values, sd, frames, *, hop_s: float, window_s: float, window: str = "blackman-harris",
            kind: str = "level", spread: bool = False) -> tuple[float, float]:
    """Plain mean of every point and its exact standard error under the overlap covariance,
    ``sqrt(s' R s) / n`` (consecutive frames are not independent).

    ``spread``: the mean of a *moving* series also depends on which frames are measured (the clean points
    change with the noise), an uncertainty the noise model does not contain; the standard error is then at
    least the spread of the series over the number of independent windows, ``sd(values) / sqrt(n_eff)``
    (``n_eff = 1' R^-1 1`` on points a quarter of a window apart) -- the conservative bound found necessary by
    the perturbation study (:mod:`phonolab.uncertainty`: the noise-only SE of a vibrato pair difference was
    up to 9 times too small)."""
    values, sd, frames = (np.asarray(x, dtype=float) for x in (values, sd, frames))
    if not len(values) or hop_s <= 0 or window_s <= 0:
        return math.nan, math.nan
    lag = (frames[:, None] - frames[None, :]) * hop_s
    # D9: worst admissible correlation (frequency: the extremes of the family, no calibrated mixture)
    se = math.sqrt(max(worst_quadratic(sd, correlation_family(lag, window_s, window, kind)), 0.0)) / len(values)
    if spread and len(values) >= 2:
        picked = stride_points(frames, max(1, int(round(GLS_STRIDE * window_s / hop_s))))
        lp = (frames[picked][:, None] - frames[picked][None, :]) * hop_s
        try:
            n_eff = float(np.sum(np.linalg.solve(noise_correlation(lp, window_s, window, kind="level"),
                                                 np.ones(len(picked)))))
        except np.linalg.LinAlgError:
            n_eff = 1.0
        se = max(se, float(np.std(values, ddof=1)) / math.sqrt(max(n_eff, 1.0)))
    return float(np.mean(values)), float(se)


def bartlett(x: np.ndarray, y: np.ndarray, times: np.ndarray | None = None, *,
             hop_s: float | None = None) -> tuple[float, float]:
    """Correlation of two (linearly detrended) series and Bartlett's effective sample size; (NaN, n_B) when
    ``n_B < MIN_BARTLETT`` or a series is constant.

    AC-30 (L24): the autocorrelations are taken at *physical* lags. Each point sits on the frame grid at
    ``round((t - t_0) / hop_s)`` (``hop_s`` the frame hop; without it the smallest positive spacing of
    ``times``), and the autocorrelation at lag ``L`` sums only the pairs exactly ``L`` grid steps apart
    (``sum z_i z_j / sum z^2``). An interruption therefore adds no pair to a short lag: before, the points were
    compacted and two points across a gap of 98 hops counted as neighbours. On a grid without gaps (and
    without ``times``) the value is exactly the previous one. The lags summed are ``1 ... n // 4`` grid steps."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    n = len(x)
    if n < 5:
        return math.nan, 0.0
    t = np.arange(n, dtype=float) if times is None else np.asarray(times, dtype=float) - float(np.mean(times))
    if np.ptp(t) <= 0:
        return math.nan, 0.0
    x = x - np.polyval(np.polyfit(t, x, 1), t)
    y = y - np.polyval(np.polyfit(t, y, 1), t)
    if np.std(x) <= 0 or np.std(y) <= 0:
        return math.nan, 0.0
    r = float(np.corrcoef(x, y)[0, 1])
    if times is None:
        grid = np.arange(n, dtype=np.int64)
    else:
        spacing = np.diff(np.sort(t))
        step = float(hop_s) if hop_s is not None and hop_s > 0 else float(np.min(spacing[spacing > 0]))
        grid = np.round((t - t.min()) / step).astype(np.int64)
        if len(np.unique(grid)) != n:
            raise ValueError("bartlett: two points on the same frame of the grid")
    span = int(grid.max()) + 1

    def acf(z):
        z = z - z.mean()
        dense = np.zeros(span)
        dense[grid] = z                                    # gaps stay empty: no pair across them at short lags
        full = np.correlate(dense, dense, mode="full")[span - 1:]
        return full / full[0]

    ax, ay = acf(x), acf(y)
    lags = max(1, n // 4)
    denominator = 1 + 2 * float(np.sum(ax[1:lags + 1] * ay[1:lags + 1]))
    n_b = float(min(n, n / denominator)) if denominator > 0 else float(n)
    if n_b < MIN_BARTLETT:
        return math.nan, n_b
    return r, n_b


def _runs(sign: np.ndarray) -> list[tuple[int, int, int]]:
    """Maximal runs (sign, first step, last step) of a sequence of step signs."""
    runs, start = [], 0
    for i in range(1, len(sign) + 1):
        if i == len(sign) or sign[i] != sign[start]:
            runs.append((int(sign[start]), start, i - 1))
            start = i
    return runs


def piece_ids(frames: np.ndarray, window_frames: int) -> np.ndarray:
    """Index of the continuously measurable piece (:func:`pieces`) of every point."""
    frames = np.asarray(frames)
    if not len(frames):
        return np.zeros(0, dtype=np.int64)
    return np.concatenate(([0], np.cumsum(np.diff(frames) > max(1, window_frames)))).astype(np.int64)


def window_correlation(times: np.ndarray, window_s: float, window: str = "blackman-harris",
                       kind: str = "level") -> np.ndarray:
    """Admissible error correlations of the measurements at ``times``, stacked ``(K, n, n)`` (D9,
    :func:`correlation_family`: K = 1 for the level / phase, the two extremes for the frequency). Every
    variance below is the maximum over the stack. Identity without a window length."""
    times = np.asarray(times, dtype=float)
    if window_s <= 0:
        return np.eye(len(times))[None]
    lag = times[:, None] - times[None, :]
    return np.stack(correlation_family(lag, window_s, window, kind))


def _sub(R: np.ndarray, seg: np.ndarray) -> np.ndarray:
    """The correlations of the points ``seg`` (every member of the stack)."""
    R = R if R.ndim == 3 else R[None]
    return R[:, seg][:, :, seg]


def step_sd(s: np.ndarray, R: np.ndarray) -> np.ndarray:
    """Standard deviation of the differences of consecutive values (worst admissible correlation of ``R``,
    a matrix or a stack)."""
    if len(s) < 2:
        return np.zeros(0)
    stack = R if R.ndim == 3 else R[None]
    r = np.min([np.diagonal(m, 1) for m in stack], axis=0)  # a difference is worst at the smallest correlation
    return np.sqrt(np.maximum(s[1:] ** 2 + s[:-1] ** 2 - 2 * r * s[1:] * s[:-1], 0.0))


def divided_second(t: np.ndarray, v: np.ndarray, s: np.ndarray, R: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Second divided differences of consecutive windows on their *real* times,
    ``2 [(v2 - v1) / (t2 - t1) - (v1 - v0) / (t1 - t0)] / (t2 - t0)`` (the second derivative of the
    parabola through the three windows; exact on any grid, uniform or not), and their standard errors
    ``sqrt(c' D R D c)`` under the error correlation ``R``."""
    t, v, s = (np.asarray(x, dtype=float) for x in (t, v, s))
    if len(t) < 3:
        return np.zeros(0), np.zeros(0)
    h0, h1, H = t[1:-1] - t[:-2], t[2:] - t[1:-1], t[2:] - t[:-2]
    c = np.stack([2 / (h0 * H), -2 / (h0 * h1), 2 / (h1 * H)], axis=1)
    m = len(t) - 2
    index = np.arange(m)
    value = np.zeros(m)
    for a in range(3):
        value += c[:, a] * v[index + a]
    worst = np.zeros(m)
    for Rk in (R if R.ndim == 3 else R[None]):
        var = np.zeros(m)
        for a in range(3):
            for b in range(3):
                var += c[:, a] * c[:, b] * s[index + a] * s[index + b] * Rk[index + a, index + b]
        worst = np.maximum(worst, var)                   # worst admissible correlation (D9)
    return value, np.sqrt(np.maximum(worst, 0.0))


def _prepared(times, values, sd, picked, piece, window_s, window, kind):
    """Independent windows ``picked`` with their correlation, split into continuously measured pieces
    (positions into ``picked``), and half the window spacing inside the pieces."""
    picked = np.asarray(picked, dtype=np.int64)
    t, v, s = (np.asarray(x, dtype=float)[picked] for x in (times, values, sd))
    R = window_correlation(t, window_s, window, kind)
    if piece is None:
        segments = [np.arange(len(picked))]
    else:
        ids = np.asarray(piece)[picked]
        segments = np.split(np.arange(len(picked)), np.flatnonzero(np.diff(ids) != 0) + 1)
    spacing = [d for seg in segments if len(seg) >= 2 for d in np.diff(t[seg])]
    half = float(np.median(spacing)) / 2 if spacing else window_s / 2
    return t, v, s, R, segments, half


def shape_events(times: np.ndarray, values: np.ndarray, sd: np.ndarray, picked: np.ndarray, *, piece=None,
                 window_s: float = 0.0, window: str = "blackman-harris", kind: str = "level") -> dict:
    """Located events of one trajectory on its independent windows ``picked`` (see the module docstring),
    computed inside every continuously measured piece (``piece``: :func:`piece_ids` of every point; nothing
    spans an unmeasured interval). Keys: ``nmax``, ``nmin``, ``ninf`` (counts over all pieces), ``tmax``,
    ``tmin`` (times of the significant global extremes: a comparison of values, not a derivative), ``tinf``
    (first inflection), ``dir1``, ``dirN`` (first / last significant direction), ``up``, ``down`` (longest
    significant rising / falling runs, s), ``stable`` (longest *demonstrated* stable interval, s),
    ``undec`` (longest stretch of steps with neither a significant change nor demonstrated stability, s),
    ``sub`` (number of direction runs), ``first_turn`` (time of the first extremum), ``tmax_b`` / ``tmin_b``
    (bounds of the extreme times: the plateau of windows not distinguishable from the extreme plus half a
    window spacing). NaN = not measurable."""
    nan = math.nan
    out = {k: nan for k in ("nmax", "nmin", "ninf", "tmax", "tmin", "tinf", "dir1", "dirN", "up", "down", "stable",
                            "undec", "sub", "first_turn", "tmax_b", "tmin_b")}
    if len(np.asarray(picked)) < 2:
        return out
    t, v, s, R, segments, half = _prepared(times, values, sd, picked, piece, window_s, window, kind)
    longest = {"up": 0.0, "down": 0.0, "stable": 0.0, "undec": 0.0}
    sub, directions, maxima, minima, inflections = 0, [], [], [], []
    measured_steps, turns_possible, curvature_possible = False, False, False
    for seg in segments:
        if len(seg) < 2:
            continue
        measured_steps = True
        ts, vs, ss, Rs = t[seg], v[seg], s[seg], _sub(R, seg)
        step = np.diff(vs)
        sigma = step_sd(ss, Rs)
        sign = np.where(step > 2 * sigma, 1, np.where(step < -2 * sigma, -1, 0))
        widths = np.diff(ts)
        for sg, a, b in _runs(sign):
            key = {1: "up", -1: "down"}.get(sg)
            if key:
                longest[key] = max(longest[key], float(widths[a:b + 1].sum()))
        decided = _decided_steps(vs, ss, step, sigma)
        for cls, a, b in _runs(decided):
            if cls == 0:
                longest["stable"] = max(longest["stable"], float(widths[a:b + 1].sum()))
        for flag, a, b in _runs(((sign == 0) & (decided != 0)).astype(int)):
            if flag == 1:
                longest["undec"] = max(longest["undec"], float(widths[a:b + 1].sum()))
        nonzero = [(sg, a, b) for sg, a, b in _runs(sign) if sg != 0]
        sub += len(nonzero)
        directions += [sg for sg, _, _ in nonzero]
        if len(seg) >= 3:
            turns_possible = True
            for (s1, _, b1), (s2, _, _) in zip(nonzero[:-1], nonzero[1:]):
                if s1 == 1 and s2 == -1:
                    maxima.append(float(ts[b1 + 1]))       # the window between the rising and the falling step
                elif s1 == -1 and s2 == 1:
                    minima.append(float(ts[b1 + 1]))
        if len(seg) >= 4:
            curvature_possible = True
            inflections += [item["t"] for item in _inflections(ts, vs, ss, Rs, half)]
    if not measured_steps:
        return out
    out.update(longest)
    out["sub"] = float(sub)
    if directions:
        out["dir1"], out["dirN"] = float(directions[0]), float(directions[-1])
    if turns_possible:
        out["nmax"], out["nmin"] = float(len(maxima)), float(len(minima))
        turns = sorted(maxima + minima)
        if turns:
            out["first_turn"] = turns[0]
    # significant global extremes: the extreme window must differ from the other extreme beyond its uncertainty
    i_max, i_min = int(np.argmax(v)), int(np.argmin(v))
    if v[i_max] - v[i_min] > 2 * math.hypot(s[i_max], s[i_min]):
        out["tmax"], out["tmin"] = float(t[i_max]), float(t[i_min])
        # time bound of an extreme: every window not distinguishable from it (a flat top is located only to
        # within its plateau), plus half the window spacing of the measurement itself
        for key, i, near in (("tmax_b", i_max, v >= v[i_max] - 2 * np.hypot(s, s[i_max])),
                             ("tmin_b", i_min, v <= v[i_min] + 2 * np.hypot(s, s[i_min]))):
            out[key] = float(np.max(np.abs(t[near] - t[i]))) + half
    if curvature_possible:
        out["ninf"] = float(len(inflections))
        if inflections:
            out["tinf"] = float(min(inflections))
    return out


def _inflections(t: np.ndarray, v: np.ndarray, s: np.ndarray, R: np.ndarray, half: float) -> list[dict]:
    """Inflections of one continuously measured piece: sign changes of significant second divided
    differences (:func:`divided_second`). Located between the centre window of the last difference of one
    sign and that of the first of the other (time bound: half that interval plus half a window spacing); the
    rate there is the divided difference between those two windows, with its standard error."""
    out = []
    d2, se2 = divided_second(t, v, s, R)
    curv = np.where(d2 > 2 * se2, 1, np.where(d2 < -2 * se2, -1, 0))
    signed = [(i, c) for i, c in enumerate(curv) if c != 0]
    for k in range(1, len(signed)):
        if signed[k][1] != signed[k - 1][1]:
            ia, ib = signed[k - 1][0] + 1, signed[k][0] + 1      # centre windows of the two differences
            a, b = float(t[ia]), float(t[ib])
            dt = b - a
            rate = float((v[ib] - v[ia]) / dt) if dt > 0 else math.nan
            r = min(float(Rk[ia, ib]) for Rk in (R if R.ndim == 3 else R[None]))
            var = s[ia] ** 2 + s[ib] ** 2 - 2 * r * s[ia] * s[ib]
            out.append({"t": (a + b) / 2, "t_se": (b - a) / 2 + half, "rate": rate,
                        "rate_se": float(math.sqrt(max(var, 0.0)) / dt) if dt > 0 else math.nan})
    return out


#: indexed shape properties (D5): ``<q><kind><k>_<field>`` with q a trajectory (``f``, ``L``, or a pair
#: relation ``lr_`` / ``dL_`` / ``df_``), k = 1, 2, ... (every event present, no cap). D6 adds ``seg``: the
#: measurable segments (:func:`measurable_segments`) with their derivatives ``d1`` ... ``d3``, stability
#: ``stab`` and the reason ``lim`` of an unmeasured slope (evidence)
#: D8 adds the relation trajectories of groups of k >= 3 components (:func:`phonolab.events.group_relations`):
#: the spacing ratios ``sr<m>_``, the level tilt across the members ``Ltilt_`` and their total level ``gL_``
SHAPE_INDEXED = re.compile(r"^(f|L|lr_|dL_|df_|sr\d+_|Ltilt_|gL_)(max|min|inf|run|seg)(\d+)_"
                           r"(t|t_se|v|v_se|dir|dur|dur_se|rate|rate_se|d1|d1_se|d2|d2_se|d3|d3_se|stab|ub|lim)$")
_VALUE_UNITS = {"f": ("Hz", "Hz/s"), "L": ("dB", "dB/s"), "lr_": ("1", "1/s"), "dL_": ("dB", "dB/s"),
                "df_": ("Hz", "Hz/s"), "sr_": ("1", "1/s"), "Ltilt_": ("dB/oct", "dB/(oct s)"), "gL_": ("dB", "dB/s")}


def shape_unit(prop: str) -> str | None:
    """Unit of an indexed shape property (:data:`SHAPE_INDEXED`), None if ``prop`` is not one."""
    match = SHAPE_INDEXED.match(prop)
    if not match:
        return None
    q, _, _, field = match.groups()
    if field in ("t", "t_se", "dur", "dur_se"):
        return "s"
    if field in ("dir", "stab", "lim"):
        return "order"
    value, rate = _VALUE_UNITS["sr_" if re.match(r"^sr\d+_$", q) else q]
    if field in ("v", "v_se"):
        return value
    if field in ("d2", "d2_se", "d3", "d3_se"):
        power = field[1]
        if value == "dB/oct":                                 # AC-11 (L24): the octave is kept
            return f"dB/(oct s^{power})"
        return f"1/s^{power}" if value == "1" else f"{value}/s^{power}"
    return rate


#: a step decides its direction beyond this many standard deviations, and "stable" below RUN_STABLE_Z; in
#: between it is ambiguous (noise alone can move it to either side)
RUN_DECISIVE_Z, RUN_STABLE_Z = 3.0, 1.0
#: identity margin: an interval exists (and gets an index) only where a step is decided with this many more
#: standard deviations, so that another noise realisation still decides it (P(z drops below RUN_DECISIVE_Z)
#: ~ 2 %); the steps between RUN_STABLE_Z and that level only locate boundaries
RUN_IDENTITY_MARGIN = 2.0
#: consecutive small steps that decide a stable interval
RUN_STABLE_STEPS = 3


def _decided_steps(v: np.ndarray, s: np.ndarray, step: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    """Class each step of one continuously measured piece decides: +1 / -1 (a change beyond
    RUN_DECISIVE_Z + RUN_IDENTITY_MARGIN standard deviations), 0 (demonstrated stability: RUN_STABLE_STEPS
    consecutive steps below RUN_STABLE_Z whose total change is also below it -- stable down to that bound),
    9 (not decided: neither a change nor stability is demonstrated)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(sigma > 0, step / sigma, np.sign(step) * np.inf)
    level = RUN_DECISIVE_Z + RUN_IDENTITY_MARGIN
    decided = np.where(z > level, 1, np.where(z < -level, -1, 9))
    # the first / last step involves a window at the edge of the piece (partly outside what was measured, its
    # SE the least reliable): it never decides an interval alone, only together with its neighbour
    if len(decided) > 1:
        for edge, inner in ((0, 1), (len(decided) - 1, len(decided) - 2)):
            if decided[edge] != 9 and decided[inner] != decided[edge]:
                decided[edge] = 9
    elif len(decided) == 1:
        decided[0] = 9
    # stability is decided only by RUN_STABLE_STEPS consecutive steps below RUN_STABLE_Z whose total change is
    # also below it (one small step is what any turning point shows: never a stable interval by itself)
    small = np.abs(z) < RUN_STABLE_Z
    for a, b in ((a, b) for c, a, b in _runs(small.astype(int)) if c == 1 and b - a + 1 >= RUN_STABLE_STEPS):
        total = abs(v[b + 1] - v[a]) / max(math.hypot(s[b + 1], s[a]), 1e-300)
        if total < RUN_STABLE_Z:
            decided[a:b + 1] = 0
    return decided


def _decided_runs(t: np.ndarray, v: np.ndarray, s: np.ndarray, step: np.ndarray, half: float,
                  sigma: np.ndarray | None = None) -> list[dict]:
    """Rising / falling / stable intervals of one continuously measured piece whose identity does not depend
    on the noise (:func:`_decided_steps`); ambiguous steps never create or split an interval (decided cores of
    the same class around them are one interval), they locate its boundaries: a boundary lies anywhere
    between the last decided step of one interval and the first decided step of the next (time = middle,
    bound = half that zone + half a window); at the edge of the piece the interval is censored there.
    The rate is the end-point slope of the decided core; its SE adds the largest change of that slope when
    the ends move anywhere inside their zones or by half a window (the location of a window's value)."""
    if sigma is None:
        sigma = np.sqrt(s[1:] ** 2 + s[:-1] ** 2)
    decided = _decided_steps(v, s, step, sigma)
    cores = []                                       # [class, first decided step, last decided step]
    for j in np.flatnonzero(decided != 9):
        if cores and cores[-1][0] == decided[j]:
            cores[-1][2] = int(j)
        else:
            cores.append([int(decided[j]), int(j), int(j)])
    out = []
    index = {float(x): i for i, x in enumerate(t)}
    for k, (cls, j0, j1) in enumerate(cores):
        # boundary zones: from the previous core's last decided step (or the piece start) to this core
        lo_start = float(t[cores[k - 1][2] + 1]) if k else float(t[0])
        hi_start = float(t[j0])
        lo_end = float(t[j1 + 1])
        hi_end = float(t[cores[k + 1][1]]) if k + 1 < len(cores) else float(t[-1])
        start, end = (lo_start + hi_start) / 2, (lo_end + hi_end) / 2
        start_se, end_se = (hi_start - lo_start) / 2 + half, (hi_end - lo_end) / 2 + half
        dt = float(t[j1 + 1] - t[j0])
        rate = float((v[j1 + 1] - v[j0]) / dt) if dt > 0 else math.nan
        rate_se = float(math.hypot(s[j1 + 1], s[j0]) / dt) if dt > 0 else math.nan
        moved = []
        for a in (lo_start, hi_start):
            for b in (lo_end, hi_end):
                ia, ib = index[a], index[b]
                if t[ib] > t[ia]:
                    moved.append(abs((v[ib] - v[ia]) / (t[ib] - t[ia]) - rate))
        # each end is a window, located only to half a window: on a curved trajectory the slope changes when
        # the ends move inside it (interpolated between the independent windows of this piece only)
        ta, tb = float(t[j0]), float(t[j1 + 1])
        for da in (-half, half):
            for db in (-half, half):
                a2, b2 = min(max(ta + da, float(t[0])), float(t[-1])), min(max(tb + db, float(t[0])), float(t[-1]))
                if b2 > a2:
                    moved.append(abs((np.interp(b2, t, v) - np.interp(a2, t, v)) / (b2 - a2) - rate))
        if moved and math.isfinite(rate_se):
            rate_se = float(math.hypot(rate_se, max(moved)))
        out.append({"dir": float(cls), "t": start, "t_se": start_se, "dur": end - start,
                    "dur_se": float(math.hypot(start_se, end_se)), "rate": rate, "rate_se": rate_se})
    return out


def shape_event_list(times: np.ndarray, values: np.ndarray, sd: np.ndarray, picked: np.ndarray, *, piece=None,
                     window_s: float = 0.0, window: str = "blackman-harris", kind: str = "level") -> dict:
    """Every located event of one trajectory on its independent windows ``picked`` (the same rules as
    :func:`shape_events`, without keeping only the first / global ones), piece by piece (``piece``: nothing
    spans an unmeasured interval): all maxima and minima (time, value, time bound), all inflections (time,
    rate at the inflection), and every rising / falling / stable interval with its start, end, duration and
    local rate (:func:`_decided_runs`). Repeated events are all kept, in time order. Searchable: nothing is
    summarised away."""
    out = {"max": [], "min": [], "inf": [], "run": []}
    if len(np.asarray(picked)) < 2:
        return out
    t, v, s, R, segments, half = _prepared(times, values, sd, picked, piece, window_s, window, kind)
    for seg in segments:
        if len(seg) < 2:
            continue
        ts, vs, ss, Rs = t[seg], v[seg], s[seg], _sub(R, seg)
        step = np.diff(vs)
        sigma = step_sd(ss, Rs)
        out["run"] += _decided_runs(ts, vs, ss, step, half, sigma)
        sign = np.where(step > 2 * sigma, 1, np.where(step < -2 * sigma, -1, 0))
        nonzero = [(sg, a, b) for sg, a, b in _runs(sign) if sg != 0]
        if len(seg) >= 3:
            for (s1, _, b1), (s2, _, _) in zip(nonzero[:-1], nonzero[1:]):
                i = b1 + 1
                kind_ = "max" if (s1, s2) == (1, -1) else "min" if (s1, s2) == (-1, 1) else None
                if kind_:
                    near = (vs >= vs[i] - 2 * np.hypot(ss, ss[i])) if kind_ == "max" else (vs <= vs[i] + 2 * np.hypot(ss, ss[i]))
                    # contiguous plateau of windows not distinguishable from the extreme (another extremum of
                    # the same height further away is a separate event, not part of this one's bound)
                    lo = hi = i
                    while lo > 0 and near[lo - 1]:
                        lo -= 1
                    while hi < len(vs) - 1 and near[hi + 1]:
                        hi += 1
                    out[kind_].append({"t": float(ts[i]), "v": float(vs[i]), "v_se": float(ss[i]),
                                       "t_se": float(max(ts[i] - ts[lo], ts[hi] - ts[i])) + half})
        if len(seg) >= 4:
            out["inf"] += _inflections(ts, vs, ss, Rs, half)
    for kind_ in out:
        out[kind_].sort(key=lambda item: item["t"])
    return out


def indexed_shape_features(q: str, listing: dict, origin: float = 0.0) -> dict[str, float]:
    """Scalar features of :func:`shape_event_list` (names :data:`SHAPE_INDEXED`; times relative to ``origin``)."""
    out = {}
    for kind, items in listing.items():
        for k, item in enumerate(items, 1):
            for field, value in item.items():
                if field == "t":
                    value = value - origin
                out[f"{q}{kind}{k}_{field}"] = float(value)
    return out


def pieces(frames: np.ndarray, window_frames: int) -> list[np.ndarray]:
    """Positions of the continuously measurable pieces of one trajectory: a jump of more than one window
    between consecutive measured frames leaves an interval that no measured window covers -- nothing is
    known there, so no derivative or fit spans it."""
    frames = np.asarray(frames)
    if not len(frames):
        return []
    cut = np.flatnonzero(np.diff(frames) > max(1, window_frames)) + 1
    return [np.asarray(piece, dtype=np.int64) for piece in np.split(np.arange(len(frames)), cut)]


def measurable_segments(times, values, sd, frames, *, hop_s: float, window_s: float,
                        window: str = "blackman-harris", kind: str = "level", max_order: int = 3,
                        piece=None) -> list[dict]:
    """Every continuously measured piece of one trajectory (:func:`pieces`; nothing spans an unmeasured
    interval) and, inside a piece whose slope no admissible polynomial describes as a whole
    (:data:`LIMIT_MODEL`: the motion is more complex than a low polynomial over that span -- a limit of the
    estimator, not of the information), its halves in time, recursively, down to the subintervals where the
    slope is measurable or that cannot hold a fit (fewer than :data:`MIN_SPLIT_POINTS` points per half).
    Every leaf is reported, measured or not, in time order: ``t``, ``t_end``, ``points``, ``n_eff``,
    ``d1`` ... ``d{max_order}`` with ``_se`` / ``_deg`` / ``_lim`` (:func:`derivatives`) and ``stab``
    (1 = variation demonstrated, ``|d1| > 2 SE``; 0 = stable down to the bound ``ub = |d1| + 2 SE``;
    NaN = not decidable: the slope is not measured, so a variation may exist undetected)."""
    times, values, sd, frames = (np.asarray(x, dtype=float) for x in (times, values, sd, frames))
    if not len(times) or hop_s <= 0 or window_s <= 0:
        return []
    ids = piece if piece is not None else piece_ids(frames, max(1, int(round(window_s / hop_s))))
    ids = np.asarray(ids)
    out = []

    def visit(idx: np.ndarray) -> None:
        d = derivatives(times[idx], values[idx], sd[idx], frames[idx], hop_s=hop_s, window_s=window_s,
                        window=window, kind=kind, max_order=max_order)
        if d["d1_lim"] == LIMIT_MODEL and len(idx) >= 2 * MIN_SPLIT_POINTS:
            middle = 0.5 * (times[idx[0]] + times[idx[-1]])
            left, right = idx[times[idx] < middle], idx[times[idx] >= middle]
            if len(left) >= MIN_SPLIT_POINTS and len(right) >= MIN_SPLIT_POINTS:
                visit(left)
                visit(right)
                return
        entry = {"t": float(times[idx[0]]), "t_end": float(times[idx[-1]]), "points": int(len(idx)), **d}
        d1, se = d["d1"], d["d1_se"]
        if math.isfinite(d1) and math.isfinite(se):
            entry["stab"] = 1.0 if abs(d1) > 2 * se else 0.0
            entry["ub"] = abs(d1) + 2 * se
        else:
            entry["stab"], entry["ub"] = math.nan, math.nan
        out.append(entry)

    for value in np.unique(ids):
        visit(np.flatnonzero(ids == value))
    out.sort(key=lambda item: item["t"])
    return out


def most_informative(segments: list[dict]) -> dict | None:
    """The segment whose slope is measured with the most independent information (largest ``n_eff``); when
    none is measured, the most informative one (its reasons explain why)."""
    if not segments:
        return None
    measured = [item for item in segments if math.isfinite(item["d1"])]
    pool = measured or segments
    return max(pool, key=lambda item: (item["n_eff"] if math.isfinite(item["n_eff"]) else -1.0, item["points"]))


def indexed_segment_features(q: str, segments: list[dict], origin: float, half: float,
                             max_order: int = 3) -> dict[str, float]:
    """Scalar features of :func:`measurable_segments` (names :data:`SHAPE_INDEXED`, kind ``seg``): start
    (relative to ``origin``) and duration located to half a window, derivatives with standard errors,
    stability with its bound (``ub``, AC-32: the unit of the slope) and the reason of an unmeasured slope
    (``lim``: evidence). The derivatives are those of the GLS
    fit of the segment, evaluated at its centre (mean time of the GLS points, :func:`gls_fits`), which is not
    exported here; ``t`` / ``dur`` locate the span only (the grammar never treats them as the time of the
    derivatives)."""
    out = {}
    for k, item in enumerate(segments, 1):
        base = f"{q}seg{k}_"
        out[base + "t"] = item["t"] - origin
        out[base + "t_se"] = half
        out[base + "dur"] = item["t_end"] - item["t"]
        out[base + "dur_se"] = math.hypot(half, half)
        for order in range(1, max_order + 1):
            out[base + f"d{order}"] = item.get(f"d{order}", math.nan)
            out[base + f"d{order}_se"] = item.get(f"d{order}_se", math.nan)
        out[base + "stab"] = item["stab"]
        # AC-32 (L23): the bound of each segment's stability (``stab`` = 0: the slope is compatible with zero up
        # to ``ub = |d1| + 2 SE``, in the unit of the slope, :func:`shape_unit`); NaN with ``stab`` NaN
        out[base + "ub"] = item["ub"]
        out[base + "lim"] = item["d1_lim"]
    return out


def interruptions(frames: np.ndarray, times: np.ndarray, hop_s: float) -> dict:
    """Gaps between clean points of one component: count, longest gap (s) and the covered fraction of its span."""
    frames = np.asarray(frames)
    if len(frames) < 2:
        return {"gaps": math.nan, "gapmax": math.nan, "cover": math.nan}
    jumps = np.diff(frames)
    gaps = jumps[jumps > 1]
    span = float(frames[-1] - frames[0] + 1)
    return {"gaps": float(len(gaps)), "gapmax": float((gaps.max() - 1) * hop_s) if len(gaps) else 0.0,
            "cover": float(len(frames) / span) if span > 0 else math.nan}


def phase_steps(frames, times, frequencies, phases, sd_phase, sd_frequency, *, hop_s: float,
                max_gap: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Phase advance between successive points (also across an interruption of at most ``max_gap`` frames)
    minus 2 pi x the trapezoid of the measured frequency: (position of the later point, residual, its
    standard deviation). Across a gap the frequency uncertainty adds ``2 pi sd_f dt`` (the wrap is unambiguous
    while that stays far below one cycle). Absolute phase never enters: time-shift invariant."""
    frames, times = np.asarray(frames), np.asarray(times, dtype=float)
    frequencies, phases = np.asarray(frequencies, dtype=float), np.asarray(phases, dtype=float)
    step = np.diff(frames)
    take = np.flatnonzero((step >= 1) & (step <= max_gap))
    dt = times[take + 1] - times[take]
    advance = 2 * np.pi * 0.5 * (frequencies[take] + frequencies[take + 1]) * dt
    residual = (phases[take + 1] - phases[take] - advance + np.pi) % (2 * np.pi) - np.pi
    sd = np.sqrt(sd_phase[take] ** 2 + sd_phase[take + 1] ** 2
                 + (2 * np.pi * dt * 0.5 * np.hypot(sd_frequency[take], sd_frequency[take + 1])) ** 2)
    keep = 2 * np.pi * dt * np.hypot(sd_frequency[take], sd_frequency[take + 1]) < 0.25   # far from a cycle
    return take[keep] + 1, residual[keep], sd[keep]


def phase_properties(frames, times, frequencies, phases, levels, sd_level_db, group_delay, *, hop_s: float,
                     window_s: float = 0.0, sd_frequency=None) -> dict:
    """Phase properties of one component that do not depend on the time origin:

    * ``phv``: variance of the phase residuals (phase advance minus the integrated measured frequency, on
      consecutive frames) over the variance the measurement noise explains (1 = noise only; > 1 = phase
      irregularity);
    * ``phj``: phase jumps -- a residual beyond 3 sd, also across an interruption of at most one window, where
      events (onsets of a new excitation, a discontinuity) usually make the frames themselves unclean -- and
      ``tphj``, the time of the first one after the onset;
    * ``apc``: correlation of the phase residuals with the level increments (amplitude-phase coupling;
      Bartlett-corrected, NaN when ``n_B < 4``);
    * ``gd``, ``gd_on``, ``gd_off``, ``gd_sd``: group delay ``-d phi / d omega`` of the point (its reassigned
      time minus the window centre), median, first / last point and spread (s).
    """
    from .events import DB, _phase_residuals

    out = {k: math.nan for k in ("phv", "phj", "tphj", "apc", "gd", "gd_on", "gd_off", "gd_sd")}
    frames, times = np.asarray(frames), np.asarray(times, dtype=float)
    sd_phase = np.asarray(sd_level_db, dtype=float) / DB
    position, residuals = _phase_residuals(frames, times, np.asarray(frequencies, dtype=float), np.asarray(phases, dtype=float))
    if len(residuals) >= 3:
        noise = sd_phase[position] ** 2 + sd_phase[position - 1] ** 2
        out["phv"] = float(np.mean(residuals ** 2) / np.mean(noise))
        dlevel = np.asarray(levels, dtype=float)[position] - np.asarray(levels, dtype=float)[position - 1]
        if np.std(residuals) > 0 and np.std(dlevel) > 0:
            out["apc"] = bartlett(residuals, dlevel, times[position], hop_s=hop_s)[0]
    max_gap = max(1, int(round(window_s / hop_s))) if hop_s > 0 and window_s > 0 else 1
    sd_f = np.zeros(len(frames)) if sd_frequency is None else np.asarray(sd_frequency, dtype=float)
    later, steps, sd = phase_steps(frames, times, frequencies, phases, sd_phase, sd_f, hop_s=hop_s, max_gap=max_gap)
    if len(steps) >= 3:
        jumps = np.flatnonzero(np.abs(steps) > 3 * sd)
        out["phj"] = float(len(jumps))
        if len(jumps):
            out["tphj"] = float(times[later[jumps[0]]])
    gd = np.asarray(group_delay, dtype=float) if group_delay is not None else np.zeros(0)
    gd = gd[np.isfinite(gd)]
    if len(gd):
        out["gd"], out["gd_on"], out["gd_off"] = float(np.median(gd)), float(gd[0]), float(gd[-1])
        out["gd_sd"] = float(np.std(gd)) if len(gd) >= 3 else math.nan
    return out


#: per-component trajectory feature suffix -> unit (computed by :func:`component_dynamics`)
DYNAMIC_FEATURES = {
    "fs": "Hz/s", "fs_se": "Hz/s", "fc": "Hz/s^2", "fc_se": "Hz/s^2", "f3": "Hz/s^3", "f3_se": "Hz/s^3",
    "Ls": "dB/s", "Ls_se": "dB/s", "Lc": "dB/s^2", "Lc_se": "dB/s^2", "L3": "dB/s^3", "L3_se": "dB/s^3",
    "neff_count": "count",
    "fnmax": "count", "fnmin": "count", "fninf": "count", "tfmax": "s", "tfmin": "s", "tfinf": "s", "tfturn": "s",
    "fdir1": "order", "fdirN": "order", "fup": "s", "fdown": "s", "fstable": "s", "fundec": "s", "fsub": "count",
    "Lnmax": "count", "Lnmin": "count", "Lninf": "count", "tLmax": "s", "tLmin": "s", "tLinf": "s", "tLturn": "s",
    "Ldir1": "order", "LdirN": "order", "Lup": "s", "Ldown": "s", "Lstable": "s", "Lundec": "s", "Lsub": "count",
    "tfmax_se": "s", "tfmin_se": "s", "tLmax_se": "s", "tLmin_se": "s", "tmax_se": "s",
    "ton_se": "s", "toff_se": "s",
    # D8: an onset at the first frame / an offset at the last frame of the interval (censored: the true time may
    # be earlier / later), evidence for the order of events (``_lim``)
    "ton_lim": "order", "toff_lim": "order",
    "gaps": "count", "gapmax": "s", "cover": "1",
    "pieces_count": "count", "fs_t": "s", "Ls_t": "s", "fs_ub": "Hz/s", "Ls_ub": "dB/s",
    # D6: stability state of the most informative segment (1 variation shown, 0 stable down to *_ub, absent =
    # not decidable), reason of an unmeasured slope (evidence: 1 information, 2 model), measured segments
    "fstab": "order", "Lstab": "order", "fs_lim": "order", "Ls_lim": "order", "fnseg": "count", "Lnseg": "count",
    "phv": "1", "phj": "count", "tphj": "s", "apc": "1", "gd": "s", "gd_on": "s", "gd_off": "s", "gd_sd": "s",
}
_SHAPE_KEYS = {"nmax": "nmax", "nmin": "nmin", "ninf": "ninf", "tmax": "t{q}max", "tmin": "t{q}min",
               "tinf": "t{q}inf", "first_turn": "t{q}turn", "dir1": "dir1", "dirN": "dirN", "up": "up", "down": "down",
               "stable": "stable", "undec": "undec", "sub": "sub", "tmax_b": "t{q}max_se", "tmin_b": "t{q}min_se"}


def _segment_summary(out: dict, q: str, slope: str, segments: list[dict], origin: float,
                     extra: tuple = ()) -> None:
    """Top-level derivatives of one trajectory from its most informative segment (:func:`most_informative`):
    ``{slope}`` / ``_se`` and the ``extra`` orders, the centre time ``{slope}_t``, the bound ``{slope}_ub``,
    the stability ``{q}stab``, the reason ``{slope}_lim`` and the number of measured segments ``{q}nseg``.
    AC-27 (L22): ``{slope}_t`` is the centre of the GLS fit (relative to ``origin``), the time at which the
    exported derivatives are evaluated -- not the midpoint of the segment's ends, which differs on an
    asymmetric grid."""
    best = most_informative(segments)
    out[f"{q}nseg"] = float(sum(1 for item in segments if math.isfinite(item["d1"])))
    if best is None:
        return
    out[slope], out[f"{slope}_se"] = best["d1"], best["d1_se"]
    for name, order in extra:
        out[name], out[f"{name}_se"] = best.get(f"d{order}", math.nan), best.get(f"d{order}_se", math.nan)
    out[f"{slope}_lim"] = best["d1_lim"]
    if math.isfinite(best["d1"]):
        out[f"{slope}_t"] = best["centre"] - origin
        out[f"{slope}_ub"] = best["ub"]
        out[f"{q}stab"] = best["stab"]


def component_dynamics(points: np.ndarray, *, lobe_hz: float, hop_s: float, window_s: float,
                       window: str = "blackman-harris") -> dict[str, float]:
    """Trajectory features of one component from its measured points (columns of
    :data:`phonolab.events.TRAJECTORY_FIELDS`): GLS derivatives of order 1-3 of f(t) and L(t) on *every*
    measurable segment (:func:`measurable_segments`: every piece, and the measurable subintervals of a piece
    no low polynomial describes; indexed ``fseg<k>_*`` / ``Lseg<k>_*``), the top-level values from the most
    informative segment, the stability states, the located shape events of both trajectories piece by piece
    (repeated events all kept), the interruptions and the phase properties. NaN = UNMEASURABLE (never
    interpolated, never across an unmeasured interval)."""
    from .events import _sd_points

    points = np.asarray(points, dtype=float)
    out = {name: math.nan for name in DYNAMIC_FEATURES}
    if len(points) < 2 or hop_s <= 0 or window_s <= 0:
        return out
    frames, times, f, level, phase, snr = (points[:, k] for k in range(1, 7))
    group_delay = points[:, 7] if points.shape[1] > 7 else None
    sd_f, sd_l = _sd_points(snr, lobe_hz)
    step = max(1, int(round(window_s / hop_s)))
    picked = stride_points(frames, step)
    ids = piece_ids(frames, step)
    out["pieces_count"] = float(ids[-1] + 1)
    origin = float(times[0])
    for q, values, sd, kind in (("f", f, sd_f, "frequency"), ("L", level, sd_l, "level")):
        segments = measurable_segments(times, values, sd, frames, hop_s=hop_s, window_s=window_s, window=window,
                                       kind=kind, piece=ids)
        _segment_summary(out, q, f"{q}s", segments, origin, ((f"{q}c", 2), (f"{q}3", 3)))
        if q == "L":
            best = most_informative(segments)
            out["neff_count"] = best["n_eff"] if best is not None else math.nan
        out.update(indexed_segment_features(q, segments, origin, window_s / 2))
        shape = shape_events(times, values, sd, picked, piece=ids, window_s=window_s, window=window, kind=kind)
        for key, pattern in _SHAPE_KEYS.items():
            name = pattern.format(q=q) if "{q}" in pattern else f"{q}{pattern}"
            out[name] = shape[key]
        out.update(indexed_shape_features(q, shape_event_list(times, values, sd, picked, piece=ids,
                                                               window_s=window_s, window=window, kind=kind), origin))
    # time of the level maximum of the table (``tmax``): located only to within the plateau of points not
    # distinguishable from the maximum, plus the half window of the measurement (a comparison of values)
    i = int(np.argmax(level))
    near = level >= level[i] - 2 * np.hypot(sd_l, sd_l[i])
    out["tmax_se"] = float(np.max(np.abs(times[near] - times[i]))) + window_s / 2
    out.update(interruptions(frames, times, hop_s))
    out.update(phase_properties(frames, times, f, phase, level, sd_l, group_delay, hop_s=hop_s, window_s=window_s,
                                sd_frequency=sd_f))
    return out


#: dynamic pair relation suffix -> unit added in revision D4 (see :func:`pair_dynamics`)
PAIR_DYNAMIC_FEATURES = {
    "lr_se": "1", "lr_s_se": "1/s", "lr_c_se": "1/s^2", "df": "Hz", "df_se": "Hz", "df_s": "Hz/s", "df_s_se": "Hz/s",
    "dL_se": "dB", "dL_s_se": "dB/s", "dL_c": "dB/s^2", "dL_c_se": "dB/s^2",
    "rsr": "1", "rsr_se": "1", "appr": "order",
    "lr_nmax": "count", "lr_nmin": "count", "lr_ninf": "count", "lr_tmax": "s", "lr_tmin": "s", "lr_stable": "s",
    "lr_up": "s", "lr_down": "s", "dL_nmax": "count", "dL_nmin": "count", "dL_tmax": "s", "dL_tmin": "s",
    "dL_stable": "s", "dL_up": "s", "dL_down": "s",
    # D6: undecided stretches, stability states, reasons (evidence), measured segments of the relations
    "lr_undec": "s", "dL_undec": "s", "lr_stab": "order", "df_stab": "order", "dL_stab": "order",
    "lr_s_lim": "order", "df_s_lim": "order", "dL_s_lim": "order", "lr_s_ub": "1/s", "df_s_ub": "Hz/s",
    "dL_s_ub": "dB/s", "lr_nseg": "count", "df_nseg": "count", "dL_nseg": "count",
    "fcor": "1", "fcof": "1", "fopp": "1", "Lcor": "1", "Lcof": "1", "Lopp": "1", "flag": "s", "ovl": "1",
    "rho_f": "1", "rho_L": "1",
}


def pair_series(a: np.ndarray, b: np.ndarray, *, lobe_hz: float, window_s: float,
                window: str = "blackman-harris") -> tuple[dict, float, float]:
    """The relation trajectories of two components on their common frames (``a``, ``b``: the points of both
    at the same frames): name -> (values, per-point SD, noise kind) for ``lr`` = log(f_b / f_a), ``df`` =
    f_b - f_a and ``dL`` = L_b - L_a, and the worst-case noise correlations (frequency, level) of the two
    components through the window spectrum at their separation (:func:`pair_noise_correlation`). Kept
    whole (D8): every later statistic is a function of these trajectories, never a substitute for them."""
    from .events import _sd_points

    sfa, sla = _sd_points(a[:, 6], lobe_hz)
    sfb, slb = _sd_points(b[:, 6], lobe_hz)
    separation = float(np.median(np.abs(b[:, 3] - a[:, 3]))) if len(a) else 0.0
    rho_f = pair_noise_correlation(separation, window_s, window, kind="frequency")
    rho_l = pair_noise_correlation(separation, window_s, window, kind="level")

    def worst(x, y, rho):
        return np.sqrt(x ** 2 + y ** 2 + 2 * rho * np.abs(x * y))

    series = {
        "lr": (np.log(b[:, 3] / a[:, 3]), worst(sfa / a[:, 3], sfb / b[:, 3], rho_f), "frequency"),
        "df": (b[:, 3] - a[:, 3], worst(sfa, sfb, rho_f), "frequency"),
        "dL": (b[:, 4] - a[:, 4], worst(sla, slb, rho_l), "level"),
    }
    return series, rho_f, rho_l


def relation_trajectory(q: str, times, values, sd, frames, *, hop_s: float, window_s: float,
                        window: str = "blackman-harris", kind: str = "level", origin: float = 0.0) -> dict[str, float]:
    """Features of one relation trajectory (D8, the rules of one component): the mean over every point with
    its exact standard error (``{q}`` without the trailing underscore, ``{q}se``); GLS slope / curvature on
    every measurable segment (indexed ``{q}seg<k>_*``; top level ``{q}s``, ``{q}c`` from the most informative
    one, with ``{q}stab``, ``{q}s_lim``, ``{q}s_ub``, ``{q}nseg``); the located shape events piece by piece
    (``{q}nmax`` ... and every event indexed ``{q}max<k>_*`` ...). Points with a non-finite value or SD are
    not measured there (the pieces are recomputed without them: nothing spans them)."""
    times, values, sd, frames = (np.asarray(x, dtype=float) for x in (times, values, sd, frames))
    keep = np.isfinite(values) & np.isfinite(sd) & (sd > 0)
    out: dict[str, float] = {}
    if int(keep.sum()) < 3 or hop_s <= 0 or window_s <= 0:
        return out
    times, values, sd, frames = times[keep], values[keep], sd[keep], frames[keep]
    step = max(1, int(round(window_s / hop_s)))
    ids = piece_ids(frames, step)
    picked = stride_points(frames, step)
    mean, se = mean_se(values, sd, frames, hop_s=hop_s, window_s=window_s, window=window, kind=kind, spread=True)
    out[q.rstrip("_")], out[f"{q}se"] = mean, se
    segments = measurable_segments(times, values, sd, frames, hop_s=hop_s, window_s=window_s, window=window,
                                   kind=kind, max_order=2, piece=ids)
    _segment_summary(out, q, f"{q}s", segments, origin, ((f"{q}c", 2),))
    out.pop(f"{q}s_t", None)
    out.update(indexed_segment_features(q, segments, origin, window_s / 2, max_order=2))
    shape = shape_events(times, values, sd, picked, piece=ids, window_s=window_s, window=window, kind=kind)
    for key in ("nmax", "nmin", "ninf", "tmax", "tmin", "stable", "undec", "up", "down"):
        out[f"{q}{key}"] = shape[key]
    out.update(indexed_shape_features(q, shape_event_list(times, values, sd, picked, piece=ids, window_s=window_s,
                                                          window=window, kind=kind), origin))
    return out


def common_slope_ratio(times, fa, sfa, fb, sfb, frames, *, hop_s: float, window_s: float, rho: float,
                       window: str = "blackman-harris", piece=None) -> tuple[float, float]:
    """AC-06 (L22): ratio ``rsr = f_b' / f_a'`` of the frequency slopes of two components measured on the *same*
    common frames (``times`` ... : the points of both at those frames) and evaluated at the same time.

    Candidate spans: the measurable segments (:func:`measurable_segments`, order 1) of either component on the
    common frames; on each span both slopes are re-estimated from exactly the same points (same GLS points, so
    the same centre). A span counts only when both slopes are demonstrated (``|d1| > 2 SE``, the rule of the
    whole-component ratio it replaces); the one with the most independent information (``n_eff``, the same for
    both: it depends on the frames only) is kept. Standard error by the delta method with the cross-covariance
    of the two slope estimates bounded by ``|rho| SE_a SE_b`` (``rho``: the worst-case correlation of the two
    components' per-point errors through the window spectrum, :func:`pair_noise_correlation`; for one common
    overlap correlation ``R`` of both, ``|w_a' D_a R D_b w_b| <= sqrt(w_a' D_a R D_a w_a) sqrt(w_b' D_b R D_b w_b)``
    by Cauchy-Schwarz, and the reported SEs are at least the model SEs), sign unknown, so the term is added.
    (NaN, NaN) when no common span carries both demonstrated slopes: no simultaneous relation is measured."""
    times, fa, sfa, fb, sfb, frames = (np.asarray(x, dtype=float) for x in (times, fa, sfa, fb, sfb, frames))
    if len(times) < 3 or hop_s <= 0 or window_s <= 0:
        return math.nan, math.nan
    ids = piece if piece is not None else piece_ids(frames, max(1, int(round(window_s / hop_s))))
    spans = set()
    for values, sd in ((fa, sfa), (fb, sfb)):
        for item in measurable_segments(times, values, sd, frames, hop_s=hop_s, window_s=window_s, window=window,
                                        kind="frequency", max_order=1, piece=ids):
            spans.add((item["t"], item["t_end"]))
    best = None
    for start, end in sorted(spans):
        idx = np.flatnonzero((times >= start) & (times <= end))
        da = derivatives(times[idx], fa[idx], sfa[idx], frames[idx], hop_s=hop_s, window_s=window_s, window=window,
                         kind="frequency", max_order=1)
        db = derivatives(times[idx], fb[idx], sfb[idx], frames[idx], hop_s=hop_s, window_s=window_s, window=window,
                         kind="frequency", max_order=1)
        sa, ea, sb, eb = da["d1"], da["d1_se"], db["d1"], db["d1_se"]
        if not all(math.isfinite(v) for v in (sa, ea, sb, eb)) or abs(sa) <= 2 * ea or abs(sb) <= 2 * eb:
            continue
        key = (da["n_eff"] if math.isfinite(da["n_eff"]) else -1.0, len(idx))
        if best is None or key > best[0]:
            best = (key, sa, ea, sb, eb)
    if best is None:
        return math.nan, math.nan
    _, sa, ea, sb, eb = best
    ratio = sb / sa
    relative = (ea / sa) ** 2 + (eb / sb) ** 2 + 2 * abs(rho) * abs(ea * eb / (sa * sb))
    return float(ratio), float(abs(ratio) * math.sqrt(relative))


def _steps(values, sd, picked):
    step = np.diff(values[picked])
    limit = 2 * np.sqrt(sd[picked][1:] ** 2 + sd[picked][:-1] ** 2)
    return np.where(step > limit, 1, np.where(step < -limit, -1, 0))


def pair_dynamics(a: np.ndarray, b: np.ndarray, *, lobe_hz: float, hop_s: float, window_s: float,
                  window: str = "blackman-harris") -> dict[str, float]:
    """Dynamic relations of two components on their *common* frames (``a``, ``b``: the points of both at the
    same frames, columns of :data:`phonolab.events.TRAJECTORY_FIELDS`), with the rules of one component
    (D6): the common frames are split into continuously measured pieces (nothing spans an interval where
    either component is not measured); standard errors of the mean relations (exact under the overlap
    covariance); GLS slopes / curvatures of ``log(f_b / f_a)``, ``f_b - f_a`` and ``L_b - L_a`` on every
    measurable segment (indexed ``lr_seg<k>_*`` ...; top-level from the most informative one, with its
    stability state); the located extremes and stable / undecided / rising / falling durations of the
    relations (approach / separation) piece by piece; the ratio of the two frequency slopes on one common span
    (:func:`common_slope_ratio`); co-rising / co-falling / opposite steps between
    independent windows of the same piece and the frequency lag. The two components' errors are correlated
    with each other through the window spectrum at their separation (:func:`pair_noise_correlation`,
    worst-case sign); each is correlated across overlapping frames (same covariance model as one component)."""
    from .events import _sd_points

    out = {name: math.nan for name in PAIR_DYNAMIC_FEATURES}
    if len(a) < 3 or hop_s <= 0 or window_s <= 0:
        return out
    frames, times = a[:, 1], a[:, 2]
    sfa, sla = _sd_points(a[:, 6], lobe_hz)
    sfb, slb = _sd_points(b[:, 6], lobe_hz)
    # D5: errors of two components in the same frame are correlated through the window spectrum at their
    # separation; the sign is unknown, so the variance of a difference takes the worst case +2|rho| sa sb
    # (D8: the relation trajectories themselves come from :func:`pair_series`)
    series, rho_f, rho_l = pair_series(a, b, lobe_hz=lobe_hz, window_s=window_s, window=window)
    out["rho_f"], out["rho_L"] = rho_f, rho_l
    step = max(1, int(round(window_s / hop_s)))
    picked = stride_points(frames, step)
    ids = piece_ids(frames, step)
    origin = float(times[0])
    for name, (values, sd, kind) in series.items():
        # the mean is a comparison of measured values, not a derivative: every common point enters
        mean, se = mean_se(values, sd, frames, hop_s=hop_s, window_s=window_s, window=window, kind=kind, spread=True)
        if name == "df":
            out["df"] = mean
        out[f"{name}_se"] = se
        segments = measurable_segments(times, values, sd, frames, hop_s=hop_s, window_s=window_s, window=window,
                                       kind=kind, max_order=2, piece=ids)
        extra = ((f"{name}_c", 2),) if name in ("lr", "dL") else ()
        _segment_summary(out, f"{name}_", f"{name}_s", segments, origin, extra)
        out.pop(f"{name}_s_t", None)
        out.update(indexed_segment_features(f"{name}_", segments, origin, window_s / 2, max_order=2))
        if name in ("lr", "dL"):
            shape = shape_events(times, values, sd, picked, piece=ids, window_s=window_s, window=window, kind=kind)
            for key in ("nmax", "nmin", "tmax", "tmin", "stable", "undec", "up", "down") + (("ninf",) if name == "lr" else ()):
                out[f"{name}_{key}"] = shape[key]
        # the relation as a searchable trajectory of its own: every event, interval and local rate
        out.update(indexed_shape_features(f"{name}_", shape_event_list(times, values, sd, picked, piece=ids,
                                                                       window_s=window_s, window=window, kind=kind),
                                          origin))
    # AC-06 (L22): ratio of the two frequency slopes on the same common span (never on different intervals)
    out["rsr"], out["rsr_se"] = common_slope_ratio(times, a[:, 3], sfa, b[:, 3], sfb, frames, hop_s=hop_s,
                                                   window_s=window_s, rho=rho_f, window=window, piece=ids)
    # approach (-1) / separation (+1) of the two frequencies: the slope of |log(f_b / f_a)| beyond twice its SE
    if math.isfinite(out["lr_s_se"]):
        slope = out["lr_s"] if np.mean(series["lr"][0]) >= 0 else -out["lr_s"]
        if abs(slope) > 2 * out["lr_s_se"]:
            out["appr"] = 1.0 if slope > 0 else -1.0
    # co-rising / co-falling / opposite significant steps between independent windows of the same piece
    inside = ids[picked][1:] == ids[picked][:-1] if len(picked) >= 2 else np.zeros(0, dtype=bool)
    if int(inside.sum()) >= 3:
        for q, col, sa, sb in (("f", 3, sfa, sfb), ("L", 4, sla, slb)):
            ga, gb = _steps(a[:, col], sa, picked)[inside], _steps(b[:, col], sb, picked)[inside]
            out[f"{q}cor"] = float(np.mean((ga == 1) & (gb == 1)))
            out[f"{q}cof"] = float(np.mean((ga == -1) & (gb == -1)))
            out[f"{q}opp"] = float(np.mean(ga * gb == -1))
    # frequency lag: maximum cross-correlation of the detrended frequencies (consecutive frames only), when
    # the correlation itself is measurable (Bartlett n_B >= MIN_BARTLETT)
    if np.all(np.diff(frames) == 1) and len(frames) >= 9:
        r, _ = bartlett(a[:, 3], b[:, 3], times, hop_s=hop_s)
        if math.isfinite(r) and np.var(a[:, 3]) > np.mean(sfa ** 2) and np.var(b[:, 3]) > np.mean(sfb ** 2):
            fa = a[:, 3] - np.polyval(np.polyfit(times - times.mean(), a[:, 3], 1), times - times.mean())
            fb = b[:, 3] - np.polyval(np.polyfit(times - times.mean(), b[:, 3], 1), times - times.mean())
            lags = list(range(-(len(fa) // 3), len(fa) // 3 + 1))
            scores = [np.corrcoef(fa[max(0, -k):len(fa) - max(0, k)], fb[max(0, k):len(fb) - max(0, -k)])[0, 1]
                      for k in lags]
            if np.any(np.isfinite(scores)):
                out["flag"] = float(lags[int(np.nanargmax(scores))] * hop_s)
    return out


__all__ = ["TRAJECTORY_REVISION", "common_slope_ratio", "correlation_family", "worst_quadratic", "DYNAMIC_FEATURES", "PAIR_DYNAMIC_FEATURES", "noise_correlation", "gls",
           "gls_fits", "derivatives", "mean_se", "bartlett", "shape_events", "interruptions", "phase_properties",
           "stride_points", "component_dynamics", "pair_dynamics", "phase_steps", "shape_event_list",
           "indexed_shape_features", "shape_unit", "SHAPE_INDEXED", "pieces", "pair_noise_correlation",
           "piece_ids", "window_correlation", "step_sd", "divided_second", "measurable_segments", "most_informative",
           "pair_series", "relation_trajectory",
           "indexed_segment_features", "LIMIT_INFORMATION", "LIMIT_MODEL"]
