"""The statistics behind survival, dose-response and forest plots.

Plain functions on arrays: nothing here draws, reads a table or knows about a
chart. Each one follows a published method and is tested against published
results (``tests/test_biostats.py``), because a figure states these numbers as
facts. A quantity the data cannot support is ``None``, never a guess.
"""

from __future__ import annotations

import math
from typing import Any

Z95 = 1.959963984540054


def finite(value: Any) -> float | None:
    """A plain float, or None for anything JSON and a reader cannot use."""
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def p_text(p: float | None) -> str:
    """A p-value the way a figure prints it."""
    if p is None or math.isnan(p):
        return "p n/a"
    return "p < 0.0001" if p < 1e-4 else f"p = {p:.4f}" if p < 0.01 else f"p = {p:.3f}"


# ------------------------------------------------------------------------ survival
def kaplan_meier(time, event) -> dict:
    """Product-limit estimate with Greenwood variance and log-log 95% limits.

    ``time`` is follow-up, ``event`` is true where the event happened and false
    where follow-up was censored. The arrays returned hold one value per
    distinct event time.
    """
    import numpy as np

    time = np.asarray(time, dtype=float)
    event = np.asarray(event, dtype=bool)
    at = np.unique(time[event])
    n = np.array([(time >= t).sum() for t in at], dtype=float)
    d = np.array([((time == t) & event).sum() for t in at], dtype=float)
    surv = np.cumprod(1 - d / n) if at.size else np.array([])
    with np.errstate(divide="ignore", invalid="ignore"):
        spread = Z95 * np.sqrt(np.cumsum(d / (n * (n - d)))) / np.abs(np.log(surv))
        low, high = surv ** np.exp(spread), surv ** np.exp(-spread)
    known = (surv > 0) & (surv < 1)
    low, high = np.where(known, low, np.nan), np.where(known, high, np.nan)

    def crossing(curve) -> float | None:
        below = np.nonzero(curve <= 0.5 + 1e-12)[0]
        return float(at[below[0]]) if below.size else None

    return {
        "time": at, "at_risk": n, "events": d, "survival": surv, "low": low, "high": high,
        "n": int(time.size), "n_events": int(event.sum()),
        "median": crossing(surv), "median_low": crossing(low), "median_high": crossing(high),
    }


def survival_at(curve: dict, times):
    """The estimate just after each time, for placing censoring marks on the curve."""
    import numpy as np

    steps = np.concatenate([[1.0], curve["survival"]])
    return steps[np.searchsorted(curve["time"], np.asarray(times, dtype=float), side="right")]


def logrank(groups: list[tuple]) -> dict | None:
    """Mantel-Cox log-rank test for two or more ``(time, event)`` groups."""
    import numpy as np
    from scipy import stats as st

    k = len(groups)
    if k < 2:
        return None
    pooled = np.unique(np.concatenate([np.asarray(t, dtype=float)[np.asarray(e, dtype=bool)] for t, e in groups]))
    diff = np.zeros(k)
    cov = np.zeros((k, k))
    for t in pooled:
        n = np.array([(np.asarray(g, dtype=float) >= t).sum() for g, _ in groups], dtype=float)
        d = sum(int(((np.asarray(g, dtype=float) == t) & np.asarray(e, dtype=bool)).sum()) for g, e in groups)
        observed = np.array([((np.asarray(g, dtype=float) == t) & np.asarray(e, dtype=bool)).sum() for g, e in groups])
        total = n.sum()
        diff += observed - d * n / total
        if total > 1:
            share = n / total
            cov += d * (total - d) / (total - 1) * (np.diag(share) - np.outer(share, share))
    if not pooled.size or np.linalg.matrix_rank(cov[:-1, :-1]) < k - 1:
        return None
    chi2 = float(diff[:-1] @ np.linalg.solve(cov[:-1, :-1], diff[:-1]))
    return {"chi2": chi2, "df": k - 1, "p": float(st.chi2.sf(chi2, k - 1))}


def hazard_ratio(reference: tuple, other: tuple) -> dict | None:
    """Cox model with one two-level factor (Efron ties): hazard of ``other`` over ``reference``."""
    import numpy as np

    time = np.concatenate([np.asarray(reference[0], dtype=float), np.asarray(other[0], dtype=float)])
    event = np.concatenate([np.asarray(reference[1], dtype=bool), np.asarray(other[1], dtype=bool)])
    z = np.concatenate([np.zeros(len(reference[0])), np.ones(len(other[0]))])
    if not (event & (z == 0)).any() or not (event & (z == 1)).any():
        return None
    beta = 0.0
    for _ in range(60):
        risk = np.exp(beta * z)
        score = info = 0.0
        for t in np.unique(time[event]):
            alive, dying = time >= t, (time == t) & event
            m = int(dying.sum())
            score += z[dying].sum()
            for step in range(m):
                # Efron: tied events leave the risk set a fraction at a time.
                w = risk * (alive - step / m * dying)
                mean = (w * z).sum() / w.sum()
                score -= mean
                info += mean * (1 - mean)
        if info < 1e-9:
            return None
        change = score / info
        beta += max(-2.0, min(2.0, change))
        if abs(beta) > 12:
            return None  # the likelihood keeps rising: the ratio has no finite estimate
        if abs(change) < 1e-9:
            se = 1 / math.sqrt(info)
            return {"hr": math.exp(beta), "low": math.exp(beta - Z95 * se), "high": math.exp(beta + Z95 * se), "p": math.erfc(abs(beta / se) / math.sqrt(2)), "log_hr": beta, "se": se}
    return None


# ------------------------------------------------------------------- dose-response
def logistic4(dose, bottom: float, top: float, log_ec50: float, hill: float):
    """Four-parameter logistic on log10 dose; a dose of zero gives the curve's own limit."""
    import numpy as np

    with np.errstate(divide="ignore", over="ignore"):
        exponent = np.clip((log_ec50 - np.log10(np.asarray(dose, dtype=float))) * hill, -300, 300)
    return bottom + (top - bottom) / (1 + 10**exponent)


def fit_logistic4(dose, response) -> dict | None:
    """Least-squares four-parameter logistic fit with t-based 95% limits.

    ``None`` when the table cannot support four parameters. ``determined`` is
    false when a curve was found but the data do not pin its EC50 down.
    """
    import numpy as np
    from scipy import optimize
    from scipy import stats as st

    dose, y = np.asarray(dose, dtype=float), np.asarray(response, dtype=float)
    positive = np.unique(dose[dose > 0])
    if y.size < 5 or np.unique(dose).size < 4 or positive.size < 3 or np.ptp(y) <= 0:
        return None
    unit, base = float(np.ptp(y)), float(y.min())
    scaled = (y - base) / unit
    lo, hi = math.log10(positive[0]), math.log10(positive[-1])
    bounds = ([-5, -5, lo - 3, -15], [6, 6, hi + 3, 15])

    def residual(p):
        return logistic4(dose, *p) - scaled

    best = None
    for center in np.linspace(lo, hi, 5):
        for hill in (-3.0, -1.0, 1.0, 3.0):
            fit = optimize.least_squares(residual, [0.0, 1.0, center, hill], bounds=bounds, x_scale=[1, 1, 1, 1], xtol=1e-12, ftol=1e-12, gtol=1e-12)
            if best is None or fit.cost < best.cost - 1e-14:
                best = fit
    bottom, top, log_ec50, hill = best.x
    df = y.size - 4
    sse = 2 * float(best.cost)
    at_bound = any(abs(v - b) < 1e-6 for v, pair in zip(best.x, zip(*bounds, strict=True), strict=True) for b in pair)
    jac = best.jac
    se = np.full(4, np.nan)
    if not at_bound and np.linalg.cond(jac) < 1e7:
        se = np.sqrt(np.diag(np.linalg.inv(jac.T @ jac)) * sse / df)
    if bottom > top:  # the same curve written the other way round
        bottom, top, hill = top, bottom, -hill
        se = se[[1, 0, 2, 3]]
    half = float(st.t.ppf(0.975, df)) * se
    # Limits further apart than a millionfold say only that the EC50 is unknown.
    determined = bool(np.isfinite(half[2]) and half[2] < 3)
    total = float(((scaled - scaled.mean()) ** 2).sum())
    return {
        "bottom": base + unit * bottom, "top": base + unit * top, "log_ec50": float(log_ec50), "hill": float(hill),
        "ec50": 10**float(log_ec50),
        "ec50_low": 10 ** float(log_ec50 - half[2]) if determined else None,
        "ec50_high": 10 ** float(log_ec50 + half[2]) if determined else None,
        "se": {"bottom": finite(se[0] * unit), "top": finite(se[1] * unit), "log_ec50": finite(se[2]), "hill": finite(se[3])},
        "r2": 1 - sse / total, "rse": math.sqrt(sse / df) * unit, "n": int(y.size), "df": int(df),
        "determined": determined, "inside": bool(lo <= log_ec50 <= hi),
    }


# -------------------------------------------------------------------- meta-analysis
def pool_random(effect, se) -> dict:
    """DerSimonian-Laird random-effects pooling with Cochran's Q, tau squared and I squared."""
    import numpy as np
    from scipy import stats as st

    y, v = np.asarray(effect, dtype=float), np.asarray(se, dtype=float) ** 2
    w = 1 / v
    fixed = float((w * y).sum() / w.sum())
    q = float((w * (y - fixed) ** 2).sum())
    df = y.size - 1
    tau2 = max(0.0, (q - df) / float(w.sum() - (w**2).sum() / w.sum())) if df else 0.0
    wr = 1 / (v + tau2)
    mean = float((wr * y).sum() / wr.sum())
    err = float(math.sqrt(1 / wr.sum()))
    return {
        "effect": mean, "se": err, "low": mean - Z95 * err, "high": mean + Z95 * err,
        "p": math.erfc(abs(mean / err) / math.sqrt(2)),
        "q": q, "df": int(df), "q_p": float(st.chi2.sf(q, df)) if df else None,
        "tau2": tau2, "i2": max(0.0, (q - df) / q) * 100 if q > 0 else 0.0,
        "weights": (wr / wr.sum() * 100).tolist(), "k": int(y.size),
    }
