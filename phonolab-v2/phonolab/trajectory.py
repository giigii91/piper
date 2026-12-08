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
share of the plain window autocorrelation (span / interference terms); the frequency model is therefore the
mixture ``R = (1 - RHO_F) R_w' + RHO_F R_w`` with ``RHO_F = 0.10``, the smallest grid value for which every
adequate same-span configuration of the calibration gives an empirical / predicted SE ratio <= 1 / 1.06.

:func:`gls_fits` fits polynomials by generalised least squares with ``Sigma = D R D`` (``D`` = per-point
standard errors, ``R`` = that correlation) on points a quarter of a window apart (closer frames add almost no
information and make ``R`` ill-conditioned). The information actually present is the effective number of
independent observations ``n_eff = 1' R^-1 1``; a fit with ``p`` coefficients needs ``n_eff >= p`` and at
least ``p + 2`` points, otherwise it does not exist -- overlapping windows are never counted as independent
observations. The covariance is inflated by the reduced chi-square of the whitened residuals when it exceeds 1.

**Degree selection** (:func:`derivatives`): the derivative of order ``k`` is taken from the lowest degree
``m`` in ``k .. k + EXTRA_DEGREES`` whose polynomial is adequate (reduced chi-square below the
``1 - ADEQUACY_ALPHA`` quantile) or, failing that, whose derivative is stable against degree ``m + 2``
(Hausman: ``|d_{m+2} - d_m| <= 2 sqrt|var_{m+2} - var_m|``). When no degree qualifies, or the comparison
degree cannot be fitted, the derivative is UNMEASURABLE (NaN). On real speech most components last 5-10 ms,
so at 32-64 ms windows ``n_eff ~ 1``: their slopes are physically unmeasurable and are reported as such.

**Correlation of two autocorrelated series** (:func:`bartlett`): the effective sample size of Bartlett
(1946), ``n / (1 + 2 sum_k rho_x(k) rho_y(k))``, from the sample autocorrelations of both detrended series;
the correlation is measurable only with ``n_B >= 4``.

**Shape events** (:func:`shape_events`): steps between *independent* windows (one window apart) count only
beyond twice their combined uncertainty; runs of equal direction give the rising / falling / stable
intervals (durations, order, number of sub-events); a maximum (minimum) is a rising (falling) run followed by
a falling (rising) one, located at the turning window; an inflection is a sign change of significant second
differences. Each located event carries the time uncertainty of half a window.
"""

from __future__ import annotations

import math
import re
from functools import lru_cache

import numpy as np

TRAJECTORY_REVISION = "D5"
#: points used by the GLS fits: a quarter of a window apart
GLS_STRIDE = 0.25
#: grid of the window autocorrelations (lag as a fraction of the window)
_GRID = 2048
#: minimum Bartlett effective sample size of a correlation between two series
MIN_BARTLETT = 4.0
#: share of the reassigned-frequency error with the window (not the window-derivative) autocorrelation
RHO_F = 0.10
#: level of the chi-square test of a polynomial description of a trajectory
ADEQUACY_ALPHA = 0.001
#: highest extra polynomial degree tried for a derivative whose own-degree polynomial is rejected
EXTRA_DEGREES = 2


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
    """Points of a GLS fit (a quarter of a window apart), the Cholesky factor of their error covariance
    ``D R D`` and the effective number of independent observations (window autocorrelation)."""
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
    R_window = noise_correlation(lag, window_s, window, kind="level")
    R = R_window
    if kind == "frequency":
        R = (1 - RHO_F) * noise_correlation(lag, window_s, window, kind="frequency") + RHO_F * R_window
    try:
        chol_w = cholesky(R_window, lower=True)
        chol_r = chol_w if R is R_window else cholesky(R, lower=True)
    except np.linalg.LinAlgError:
        return None
    from scipy.linalg import solve_triangular

    ones = solve_triangular(chol_w, np.ones(len(t)), lower=True)
    return {"pick": pick, "t": t, "L": chol_r * s[:, None], "n_eff": float(ones @ ones)}


def gls_fits(times, values, sd, frames, *, hop_s: float, window_s: float, window: str = "blackman-harris",
             kind: str = "level", degrees=(1, 2, 3)) -> dict:
    """Generalised least-squares polynomials of every ``degree`` with the overlap covariance (see the module
    docstring), sharing one covariance factorisation. Returns ``{"n_eff", "points", degree: fit}`` where a
    fit holds the value at the centre (``level``, ``level_se``), the derivatives ``d1`` ... ``d{degree}`` with
    standard errors and the reduced chi-square; a degree whose information is not there is missing."""
    from scipy.linalg import solve_triangular

    base = _design(times, sd, frames, hop_s=hop_s, window_s=window_s, window=window, kind=kind)
    if base is None:
        return {"n_eff": math.nan, "points": 0}
    y = np.asarray(values, dtype=float)[base["pick"]]
    out = {"n_eff": base["n_eff"], "points": int(len(y))}
    if not np.all(np.isfinite(y)):
        return out
    t, L = base["t"], base["L"]
    centre, half = float(np.mean(t)), float(np.ptp(t) / 2)
    tau = (t - centre) / half
    yw = solve_triangular(L, y, lower=True)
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
        cov = np.linalg.inv(Xw.T @ Xw)
        resid = yw - Xw @ beta
        chi2 = float(resid @ resid) / (len(t) - p)
        cov = cov * max(1.0, chi2)
        df = len(t) - p
        fit_adequate = chi2 <= chi2_limit(df)
        fit = {"chi2": chi2, "df": df, "degree": degree, "adequate": bool(fit_adequate), "level": float(beta[0]),
               "level_se": float(math.sqrt(max(cov[0, 0], 0.0)))}
        for k in range(1, p):
            scale = math.factorial(k) / half ** k
            fit[f"d{k}"] = float(beta[k] * scale)
            fit[f"d{k}_se"] = float(math.sqrt(max(cov[k, k], 0.0)) * scale)
        out[degree] = fit
    return out


def gls(times, values, sd, frames, *, hop_s: float, window_s: float, window: str = "blackman-harris",
        kind: str = "level", degree: int = 1) -> dict | None:
    """One GLS polynomial (:func:`gls_fits`): the fit of ``degree`` with ``n_eff`` / ``points``, or None."""
    fits = gls_fits(times, values, sd, frames, hop_s=hop_s, window_s=window_s, window=window, kind=kind,
                    degrees=(degree,))
    if degree not in fits:
        return None
    return {"n_eff": fits["n_eff"], "points": fits["points"], **fits[degree]}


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


def _stable_derivative(fits: dict, m: int, k: int) -> bool | None:
    """Whether the k-th derivative of the degree-m polynomial is unchanged by the residual structure: it agrees
    with the derivative of the degree m + 2 polynomial (two more coefficients, so odd and even shapes are both
    seen) within twice the standard deviation of their difference (Hausman: nested GLS estimates, var(diff) =
    var(m + 2) - var(m)). None when the higher degree cannot be fitted (not decidable)."""
    fit = fits.get(m)
    higher = fits.get(m + 2)
    if fit is None or higher is None or f"d{k}" not in higher:
        return None
    spread = math.sqrt(abs(higher[f"d{k}_se"] ** 2 - fit[f"d{k}_se"] ** 2))
    return bool(abs(higher[f"d{k}"] - fit[f"d{k}"]) <= 2 * spread)


def _polynomial_degree(fits: dict, k: int) -> int | None:
    """Degree whose polynomial gives the k-th derivative (see :func:`derivatives`), or None."""
    for m in range(k, k + EXTRA_DEGREES + 1):
        fit = fits.get(m)
        if fit is None:
            return None
        if fit["adequate"]:
            return m
        stable = _stable_derivative(fits, m, k)
        if stable is None:
            return None                                # cannot tell motion from extra noise: not decidable
        if stable:
            return m                                   # the excess scatter does not move the derivative
    return None


def derivatives(times, values, sd, frames, *, hop_s: float, window_s: float, window: str, kind: str,
                max_order: int = 3) -> dict:
    """k-th derivative at the centre for k = 1 ... ``max_order`` from the polynomial of the lowest degree
    m = k ... k + :data:`EXTRA_DEGREES` that either describes the trajectory (chi-square test at
    :data:`ADEQUACY_ALPHA`) or whose derivative the excess scatter does not move (:func:`_stable_derivative`:
    the scatter is then noise the per-point model does not see -- interference between components, irregular
    motion -- and the standard error is inflated by the reduced chi-square). When
    the derivative changes with every degree up to k + EXTRA_DEGREES (a vibrato, a fast glide that no low
    polynomial follows) or the information for the higher degree is missing, the derivative is NaN
    (UNMEASURABLE): there is no local derivative estimable from these points. Also ``n_eff`` and
    ``d{k}_deg`` (the degree used)."""
    fits = gls_fits(times, values, sd, frames, hop_s=hop_s, window_s=window_s, window=window, kind=kind,
                    degrees=tuple(range(1, max_order + EXTRA_DEGREES + 3)))
    out = {"n_eff": fits["n_eff"]}
    for k in range(1, max_order + 1):
        m = _polynomial_degree(fits, k)
        fit = fits.get(m) if m is not None else None
        out[f"d{k}"] = fit[f"d{k}"] if fit else math.nan
        out[f"d{k}_se"] = fit[f"d{k}_se"] if fit else math.nan
        out[f"d{k}_deg"] = float(m) if fit else math.nan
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
    R = noise_correlation(lag, window_s, window, kind="level")
    if kind == "frequency":
        R = (1 - RHO_F) * noise_correlation(lag, window_s, window, kind="frequency") + RHO_F * R
    se = math.sqrt(max(float(sd @ R @ sd), 0.0)) / len(values)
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


def bartlett(x: np.ndarray, y: np.ndarray, times: np.ndarray | None = None) -> tuple[float, float]:
    """Correlation of two (linearly detrended) series and Bartlett's effective sample size; (NaN, n_B) when
    ``n_B < MIN_BARTLETT`` or a series is constant."""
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

    def acf(z):
        z = z - z.mean()
        full = np.correlate(z, z, mode="full")[n - 1:]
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


def shape_events(times: np.ndarray, values: np.ndarray, sd: np.ndarray, picked: np.ndarray) -> dict:
    """Located events of one trajectory on its independent windows ``picked`` (see the module docstring).
    Keys: ``nmax``, ``nmin``, ``ninf`` (counts), ``tmax``, ``tmin`` (times of the significant global
    extremes), ``tinf`` (first inflection), ``dir1``, ``dirN`` (first / last significant direction),
    ``up``, ``down``, ``stable`` (longest durations, s), ``sub`` (number of direction runs), ``first_turn``
    (time of the first extremum), ``tmax_b`` / ``tmin_b`` (bounds of the extreme times: the plateau of
    windows not distinguishable from the extreme plus half a window spacing). NaN = not measurable."""
    nan = math.nan
    out = {k: nan for k in ("nmax", "nmin", "ninf", "tmax", "tmin", "tinf", "dir1", "dirN", "up", "down", "stable",
                            "sub", "first_turn", "tmax_b", "tmin_b")}
    picked = np.asarray(picked, dtype=np.int64)
    if len(picked) < 2:
        return out
    t, v, s = np.asarray(times)[picked], np.asarray(values)[picked], np.asarray(sd)[picked]
    step = np.diff(v)
    limit = 2 * np.sqrt(s[1:] ** 2 + s[:-1] ** 2)
    sign = np.where(step > limit, 1, np.where(step < -limit, -1, 0))
    widths = np.diff(t)
    runs = _runs(sign)
    for key, target in (("up", 1), ("down", -1), ("stable", 0)):
        lengths = [float(widths[a:b + 1].sum()) for sg, a, b in runs if sg == target]
        out[key] = max(lengths) if lengths else 0.0
    nonzero = [(sg, a, b) for sg, a, b in runs if sg != 0]
    out["sub"] = float(len(nonzero))
    if nonzero:
        out["dir1"], out["dirN"] = float(nonzero[0][0]), float(nonzero[-1][0])
    maxima, minima = [], []
    for (s1, _, b1), (s2, a2, _) in zip(nonzero[:-1], nonzero[1:]):
        if s1 == 1 and s2 == -1:
            maxima.append(t[b1 + 1])               # the window between the rising and the falling step
        elif s1 == -1 and s2 == 1:
            minima.append(t[b1 + 1])
    if len(picked) >= 3:
        out["nmax"], out["nmin"] = float(len(maxima)), float(len(minima))
        turns = sorted(maxima + minima)
        if turns:
            out["first_turn"] = float(turns[0])
    # significant global extremes: the extreme window must differ from both ends beyond its uncertainty
    i_max, i_min = int(np.argmax(v)), int(np.argmin(v))
    if v[i_max] - v[i_min] > 2 * math.hypot(s[i_max], s[i_min]):
        out["tmax"], out["tmin"] = float(t[i_max]), float(t[i_min])
        # time bound of an extreme: every window not distinguishable from it (a flat top is located only to
        # within its plateau), plus the half window of the measurement itself
        for key, i, near in (("tmax_b", i_max, v >= v[i_max] - 2 * np.hypot(s, s[i_max])),
                             ("tmin_b", i_min, v <= v[i_min] + 2 * np.hypot(s, s[i_min]))):
            spread = float(np.max(np.abs(t[near] - t[i])))
            out[key] = spread + (float(np.median(widths)) if len(widths) else 0.0) / 2
    if len(picked) >= 4:
        d2 = v[2:] - 2 * v[1:-1] + v[:-2]
        lim2 = 2 * np.sqrt(s[2:] ** 2 + 4 * s[1:-1] ** 2 + s[:-2] ** 2)
        curv = np.where(d2 > lim2, 1, np.where(d2 < -lim2, -1, 0))
        signed = [(i, c) for i, c in enumerate(curv) if c != 0]
        flips = [k for k in range(1, len(signed)) if signed[k][1] != signed[k - 1][1]]
        out["ninf"] = float(len(flips))
        if flips:
            # D5: the change happens between the last window of the old sign and the first of the new one
            k = flips[0]
            out["tinf"] = float((t[signed[k - 1][0] + 1] + t[signed[k][0] + 1]) / 2)
    return out


#: indexed shape properties (D5): ``<q><kind><k>_<field>`` with q a trajectory (``f``, ``L``, or a pair
#: relation ``lr_`` / ``dL_`` / ``df_``), k = 1, 2, ... (every event present, no cap)
SHAPE_INDEXED = re.compile(r"^(f|L|lr_|dL_|df_)(max|min|inf|run)(\d+)_(t|t_se|v|v_se|dir|dur|dur_se|rate|rate_se)$")
_VALUE_UNITS = {"f": ("Hz", "Hz/s"), "L": ("dB", "dB/s"), "lr_": ("1", "1/s"), "dL_": ("dB", "dB/s"),
                "df_": ("Hz", "Hz/s")}


def shape_unit(prop: str) -> str | None:
    """Unit of an indexed shape property (:data:`SHAPE_INDEXED`), None if ``prop`` is not one."""
    match = SHAPE_INDEXED.match(prop)
    if not match:
        return None
    q, _, _, field = match.groups()
    if field in ("t", "t_se", "dur", "dur_se"):
        return "s"
    if field == "dir":
        return "order"
    value, rate = _VALUE_UNITS[q]
    return value if field in ("v", "v_se") else rate


#: a step decides its direction beyond this many standard deviations, and "stable" below RUN_STABLE_Z; in
#: between it is ambiguous (noise alone can move it to either side)
RUN_DECISIVE_Z, RUN_STABLE_Z = 3.0, 1.0
#: identity margin: an interval exists (and gets an index) only where a step is decided with this many more
#: standard deviations, so that another noise realisation still decides it (P(z drops below RUN_DECISIVE_Z)
#: ~ 2 %); the steps between RUN_STABLE_Z and that level only locate boundaries
RUN_IDENTITY_MARGIN = 2.0
#: consecutive small steps that decide a stable interval
RUN_STABLE_STEPS = 3


def _decided_runs(t: np.ndarray, v: np.ndarray, s: np.ndarray, step: np.ndarray, half: float) -> list[dict]:
    """Rising / falling / stable intervals whose identity does not depend on the noise: an interval exists
    only where at least one step decides its class (|z| > RUN_DECISIVE_Z + RUN_IDENTITY_MARGIN; stable: RUN_STABLE_STEPS
    consecutive steps with |z| < RUN_STABLE_Z and a total change below it);
    ambiguous steps never create or split an interval (decided cores of the same class around them are one
    interval), they locate its boundaries: a boundary lies anywhere between the last decided step of one
    interval and the first decided step of the next (time = middle, bound = half that zone + half a window).
    The rate is the end-point slope of the decided core; its SE adds the largest change of that slope when
    the ends move anywhere inside their zones or by half a window (the location of a window's value)."""
    sigma = np.sqrt(s[1:] ** 2 + s[:-1] ** 2)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(sigma > 0, step / sigma, np.sign(step) * np.inf)
    level = RUN_DECISIVE_Z + RUN_IDENTITY_MARGIN
    decided = np.where(z > level, 1, np.where(z < -level, -1, 9))
    # the first / last step involves a window at the edge of the trajectory (partly outside what was measured,
    # its SE the least reliable): it never decides an interval alone, only together with its neighbour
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
    cores = []                                       # [class, first decided step, last decided step]
    for j in np.flatnonzero(decided != 9):
        if cores and cores[-1][0] == decided[j]:
            cores[-1][2] = int(j)
        else:
            cores.append([int(decided[j]), int(j), int(j)])
    out = []
    for k, (cls, j0, j1) in enumerate(cores):
        # boundary zones: from the previous core's last decided step (or the trajectory start) to this core
        lo_start = float(t[cores[k - 1][2] + 1]) if k else float(t[0])
        hi_start = float(t[j0])
        lo_end = float(t[j1 + 1])
        hi_end = float(t[cores[k + 1][1]]) if k + 1 < len(cores) else float(t[-1])
        start, end = (lo_start + hi_start) / 2, (lo_end + hi_end) / 2
        start_se, end_se = (hi_start - lo_start) / 2 + half, (hi_end - lo_end) / 2 + half
        dt = float(t[j1 + 1] - t[j0])
        rate = float((v[j1 + 1] - v[j0]) / dt) if dt > 0 else math.nan
        rate_se = float(math.hypot(s[j1 + 1], s[j0]) / dt) if dt > 0 else math.nan
        index = {float(x): i for i, x in enumerate(t)}
        moved = []
        for a in (lo_start, hi_start):
            for b in (lo_end, hi_end):
                ia, ib = index[a], index[b]
                if t[ib] > t[ia]:
                    moved.append(abs((v[ib] - v[ia]) / (t[ib] - t[ia]) - rate))
        # each end is a window, located only to half a window: on a curved trajectory the slope changes when
        # the ends move inside it (interpolated between the independent windows)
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


def shape_event_list(times: np.ndarray, values: np.ndarray, sd: np.ndarray, picked: np.ndarray) -> dict:
    """Every located event of one trajectory on its independent windows ``picked`` (the same significance
    rules as :func:`shape_events`, without keeping only the first / global ones): all maxima and minima
    (time, value, time bound), all inflections, and every rising / falling / stable interval with its
    start, end, duration and local rate (:func:`_decided_runs`: only intervals whose class a step decides,
    boundaries located over their ambiguous zones). Searchable: nothing is summarised away."""
    out = {"max": [], "min": [], "inf": [], "run": []}
    picked = np.asarray(picked, dtype=np.int64)
    if len(picked) < 2:
        return out
    t, v, s = np.asarray(times)[picked], np.asarray(values)[picked], np.asarray(sd)[picked]
    step = np.diff(v)
    limit = 2 * np.sqrt(s[1:] ** 2 + s[:-1] ** 2)
    sign = np.where(step > limit, 1, np.where(step < -limit, -1, 0))
    half = float(np.median(np.diff(t))) / 2
    out["run"] = _decided_runs(t, v, s, step, half)
    nonzero = [(sg, a, b) for sg, a, b in _runs(sign) if sg != 0]
    if len(picked) >= 3:
        for (s1, _, b1), (s2, _, _) in zip(nonzero[:-1], nonzero[1:]):
            i = b1 + 1
            kind = "max" if (s1, s2) == (1, -1) else "min" if (s1, s2) == (-1, 1) else None
            if kind:
                near = (v >= v[i] - 2 * np.hypot(s, s[i])) if kind == "max" else (v <= v[i] + 2 * np.hypot(s, s[i]))
                # contiguous plateau of windows not distinguishable from the extreme (another extremum of
                # the same height further away is a separate event, not part of this one's bound)
                lo = hi = i
                while lo > 0 and near[lo - 1]:
                    lo -= 1
                while hi < len(v) - 1 and near[hi + 1]:
                    hi += 1
                out[kind].append({"t": float(t[i]), "v": float(v[i]), "v_se": float(s[i]),
                                  "t_se": float(max(t[i] - t[lo], t[hi] - t[i])) + half})
    if len(picked) >= 4:
        d2 = v[2:] - 2 * v[1:-1] + v[:-2]
        lim2 = 2 * np.sqrt(s[2:] ** 2 + 4 * s[1:-1] ** 2 + s[:-2] ** 2)
        curv = np.where(d2 > lim2, 1, np.where(d2 < -lim2, -1, 0))
        signed = [(i, c) for i, c in enumerate(curv) if c != 0]
        for k in range(1, len(signed)):
            if signed[k][1] != signed[k - 1][1]:
                # the change of curvature happens between the last window of one sign and the first of the
                # other (curvature of window j is centred on window j + 1): located only to that interval
                a, b = float(t[signed[k - 1][0] + 1]), float(t[signed[k][0] + 1])
                out["inf"].append({"t": (a + b) / 2, "t_se": (b - a) / 2 + half})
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
            out["apc"] = bartlett(residuals, dlevel, times[position])[0]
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
    "fdir1": "order", "fdirN": "order", "fup": "s", "fdown": "s", "fstable": "s", "fsub": "count",
    "Lnmax": "count", "Lnmin": "count", "Lninf": "count", "tLmax": "s", "tLmin": "s", "tLinf": "s", "tLturn": "s",
    "Ldir1": "order", "LdirN": "order", "Lup": "s", "Ldown": "s", "Lstable": "s", "Lsub": "count",
    "tfmax_se": "s", "tfmin_se": "s", "tLmax_se": "s", "tLmin_se": "s", "tmax_se": "s",
    "ton_se": "s", "toff_se": "s",
    "gaps": "count", "gapmax": "s", "cover": "1",
    "pieces_count": "count", "fs_t": "s", "Ls_t": "s", "fs_ub": "Hz/s", "Ls_ub": "dB/s",
    "phv": "1", "phj": "count", "tphj": "s", "apc": "1", "gd": "s", "gd_on": "s", "gd_off": "s", "gd_sd": "s",
}
_SHAPE_KEYS = {"nmax": "nmax", "nmin": "nmin", "ninf": "ninf", "tmax": "t{q}max", "tmin": "t{q}min",
               "tinf": "t{q}inf", "first_turn": "t{q}turn", "dir1": "dir1", "dirN": "dirN", "up": "up", "down": "down",
               "stable": "stable", "sub": "sub", "tmax_b": "t{q}max_se", "tmin_b": "t{q}min_se"}


def component_dynamics(points: np.ndarray, *, lobe_hz: float, hop_s: float, window_s: float,
                       window: str = "blackman-harris") -> dict[str, float]:
    """Trajectory features of one component from its measured points (columns of
    :data:`phonolab.events.TRAJECTORY_FIELDS`): GLS derivatives of order 1-3 of f(t) and L(t) with standard
    errors (overlap covariance), the located shape events of both trajectories on independent windows, the
    interruptions and the phase properties. NaN = UNMEASURABLE (never interpolated)."""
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
    # derivatives only inside a continuously measurable piece (no fit across an unmeasured interval): the
    # piece with the most information; its centre time is reported (non-uniform grid: real times)
    parts = pieces(frames, step)
    main = max(parts, key=len) if parts else np.arange(len(frames))
    out["pieces_count"] = float(len(parts))
    for q, values, sd, kind in (("f", f, sd_f, "frequency"), ("L", level, sd_l, "level")):
        d = derivatives(times[main], values[main], sd[main], frames[main], hop_s=hop_s, window_s=window_s,
                        window=window, kind=kind)
        for k, suffix in ((1, "s"), (2, "c"), (3, "3")):
            out[f"{q}{suffix}"], out[f"{q}{suffix}_se"] = d[f"d{k}"], d[f"d{k}_se"]
        if math.isfinite(d["d1"]):
            out[f"{q}s_t"] = float(np.mean(times[main]) - times[0])
            # demonstrated bound of the rate: |d1| + 2 SE (stability is shown only down to this bound;
            # NaN = change not detectable because the slope is not measurable)
            out[f"{q}s_ub"] = abs(d["d1"]) + 2 * d["d1_se"]
        if q == "L":
            out["neff_count"] = d["n_eff"]
        shape = shape_events(times, values, sd, picked)
        for key, pattern in _SHAPE_KEYS.items():
            name = pattern.format(q=q) if "{q}" in pattern else f"{q}{pattern}"
            out[name] = shape[key]
        out.update(indexed_shape_features(q, shape_event_list(times, values, sd, picked), float(times[0])))
    # time of the level maximum of the table (``tmax``): located only to within the plateau of points not
    # distinguishable from the maximum, plus the half window of the measurement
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
    "fcor": "1", "fcof": "1", "fopp": "1", "Lcor": "1", "Lcof": "1", "Lopp": "1", "flag": "s", "ovl": "1",
    "rho_f": "1", "rho_L": "1",
}


def _steps(values, sd, picked):
    step = np.diff(values[picked])
    limit = 2 * np.sqrt(sd[picked][1:] ** 2 + sd[picked][:-1] ** 2)
    return np.where(step > limit, 1, np.where(step < -limit, -1, 0))


def pair_dynamics(a: np.ndarray, b: np.ndarray, *, lobe_hz: float, hop_s: float, window_s: float,
                  window: str = "blackman-harris") -> dict[str, float]:
    """Dynamic relations of two components on their *common* frames (``a``, ``b``: the points of both at the
    same frames, columns of :data:`phonolab.events.TRAJECTORY_FIELDS`): standard errors of the mean relations
    (exact under the overlap covariance), GLS slopes / curvatures of ``log(f_b / f_a)``, ``f_b - f_a`` and
    ``L_b - L_a``, the located extremes and stable / rising / falling durations of the relations
    (approach / separation), co-rising / co-falling / opposite steps between independent windows and the
    frequency lag. The two components' errors are correlated with each other through the window spectrum
    at their separation (:func:`pair_noise_correlation`, worst-case sign; D4 assumed independence); each is
    correlated across overlapping frames (same covariance model as one component)."""
    from .events import _sd_points

    out = {name: math.nan for name in PAIR_DYNAMIC_FEATURES}
    if len(a) < 3 or hop_s <= 0 or window_s <= 0:
        return out
    frames, times = a[:, 1], a[:, 2]
    sfa, sla = _sd_points(a[:, 6], lobe_hz)
    sfb, slb = _sd_points(b[:, 6], lobe_hz)
    # D5: errors of two components in the same frame are correlated through the window spectrum at their
    # separation; the sign is unknown, so the variance of a difference takes the worst case +2|rho| sa sb
    separation = float(np.median(np.abs(b[:, 3] - a[:, 3])))
    rho_f = pair_noise_correlation(separation, window_s, window, kind="frequency")
    rho_l = pair_noise_correlation(separation, window_s, window, kind="level")
    out["rho_f"], out["rho_L"] = rho_f, rho_l

    def worst(x, y, rho):
        return np.sqrt(x ** 2 + y ** 2 + 2 * rho * np.abs(x * y))

    series = {
        "lr": (np.log(b[:, 3] / a[:, 3]), worst(sfa / a[:, 3], sfb / b[:, 3], rho_f), "frequency"),
        "df": (b[:, 3] - a[:, 3], worst(sfa, sfb, rho_f), "frequency"),
        "dL": (b[:, 4] - a[:, 4], worst(sla, slb, rho_l), "level"),
    }
    step = max(1, int(round(window_s / hop_s)))
    picked = stride_points(frames, step)
    for name, (values, sd, kind) in series.items():
        mean, se = mean_se(values, sd, frames, hop_s=hop_s, window_s=window_s, window=window, kind=kind, spread=True)
        if name == "df":
            out["df"] = mean
        out[f"{name}_se"] = se
        d = derivatives(times, values, sd, frames, hop_s=hop_s, window_s=window_s, window=window, kind=kind,
                        max_order=2)
        out[f"{name}_s"], out[f"{name}_s_se"] = d["d1"], d["d1_se"]
        if name in ("lr", "dL"):
            out[f"{name}_c"], out[f"{name}_c_se"] = d["d2"], d["d2_se"]
        if name in ("lr", "dL"):
            shape = shape_events(times, values, sd, picked)
            for key in ("nmax", "nmin", "tmax", "tmin", "stable", "up", "down") + (("ninf",) if name == "lr" else ()):
                out[f"{name}_{key}"] = shape[key]
        # the relation as a searchable trajectory of its own: every event, interval and local rate
        out.update(indexed_shape_features(f"{name}_", shape_event_list(times, values, sd, picked), float(times[0])))
    # approach (-1) / separation (+1) of the two frequencies: the slope of |log(f_b / f_a)| beyond twice its SE
    if math.isfinite(out["lr_s_se"]):
        slope = out["lr_s"] if np.mean(series["lr"][0]) >= 0 else -out["lr_s"]
        if abs(slope) > 2 * out["lr_s_se"]:
            out["appr"] = 1.0 if slope > 0 else -1.0
    # co-rising / co-falling / opposite significant steps between independent windows
    if len(picked) >= 4:
        for q, col, sa, sb in (("f", 3, sfa, sfb), ("L", 4, sla, slb)):
            ga, gb = _steps(a[:, col], sa, picked), _steps(b[:, col], sb, picked)
            out[f"{q}cor"] = float(np.mean((ga == 1) & (gb == 1)))
            out[f"{q}cof"] = float(np.mean((ga == -1) & (gb == -1)))
            out[f"{q}opp"] = float(np.mean(ga * gb == -1))
    # frequency lag: maximum cross-correlation of the detrended frequencies (consecutive frames only), when
    # the correlation itself is measurable (Bartlett n_B >= MIN_BARTLETT)
    if np.all(np.diff(frames) == 1) and len(frames) >= 9:
        r, _ = bartlett(a[:, 3], b[:, 3], times)
        if math.isfinite(r) and np.var(a[:, 3]) > np.mean(sfa ** 2) and np.var(b[:, 3]) > np.mean(sfb ** 2):
            fa = a[:, 3] - np.polyval(np.polyfit(times - times.mean(), a[:, 3], 1), times - times.mean())
            fb = b[:, 3] - np.polyval(np.polyfit(times - times.mean(), b[:, 3], 1), times - times.mean())
            lags = list(range(-(len(fa) // 3), len(fa) // 3 + 1))
            scores = [np.corrcoef(fa[max(0, -k):len(fa) - max(0, k)], fb[max(0, k):len(fb) - max(0, -k)])[0, 1]
                      for k in lags]
            if np.any(np.isfinite(scores)):
                out["flag"] = float(lags[int(np.nanargmax(scores))] * hop_s)
    return out


__all__ = ["TRAJECTORY_REVISION", "RHO_F", "DYNAMIC_FEATURES", "PAIR_DYNAMIC_FEATURES", "noise_correlation", "gls",
           "gls_fits", "derivatives", "mean_se", "bartlett", "shape_events", "interruptions", "phase_properties",
           "stride_points", "component_dynamics", "pair_dynamics", "phase_steps", "shape_event_list",
           "indexed_shape_features", "shape_unit", "SHAPE_INDEXED", "pieces", "pair_noise_correlation"]
