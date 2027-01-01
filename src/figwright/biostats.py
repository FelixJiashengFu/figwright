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


_SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def number(value: float, *, zeros: bool = False) -> str:
    """Three significant figures, with a power of ten only for unusual sizes.

    ``zeros`` keeps the zeros at the end, so that a value and its limits show the same precision.
    """
    if value == 0:
        return "0"
    if not 1e-3 <= abs(value) < 1e5:
        digits, power = f"{value:.2e}".split("e")
        return f"{digits}×10{str(int(power)).translate(_SUPERSCRIPT)}"
    if abs(value) >= 100:
        return f"{value:.0f}"
    rounded = float(f"{value:.3g}")
    return f"{rounded:.{2 - math.floor(math.log10(abs(rounded)))}f}" if zeros and abs(rounded) < 100 else f"{rounded:g}"


def decimals(values, lows, highs, *, ratio: bool = False) -> int:
    """How many decimals a column of estimates with limits needs.

    Two, or as many as it takes for the closest limit to stand at least two steps from its
    estimate and for no limit of a ratio to read zero. Fewer when even the narrowest interval is wide.
    """
    rows = [(abs(end - v), end) for v, *ends in zip(values, lows, highs, strict=True) for end in ends if end != v]
    narrowest = min((high - low for low, high in zip(lows, highs, strict=True) if high > low), default=0)
    for places in range(0 if narrowest >= 200 else 1 if narrowest >= 20 else 2, 5):
        if all(gap * 10**places > 1.95 and (not ratio or round(end, places) > 0) for gap, end in rows):
            return places
    return 5


def fixed(value: float, places: int) -> str:
    """A number with that many decimals and no minus sign on a zero."""
    return f"{round(value, places) + 0.0:.{places}f}"


# ------------------------------------------------------------------------ survival
def _risk(time, event, at):
    """Numbers at risk just before, and numbers of events at, each of the times ``at``."""
    import numpy as np

    time, event = np.sort(time), np.sort(time[event])
    seen = np.searchsorted(event, at, side="right") - np.searchsorted(event, at, side="left")
    return (time.size - np.searchsorted(time, at, side="left")).astype(float), seen.astype(float)


def _arrays(time, event):
    import numpy as np

    return np.asarray(time, dtype=float), np.asarray(event, dtype=bool)


def kaplan_meier(time, event) -> dict:
    """Product-limit estimate with Greenwood variance and log-log 95% limits.

    ``time`` is follow-up, ``event`` is true where the event happened and false
    where follow-up was censored. The arrays returned hold one value per
    distinct event time. The median is where the curve crosses 50%; when it runs
    level at exactly 50%, the middle of that stretch, as in R and Prism.
    """
    import numpy as np

    time, event = _arrays(time, event)
    at = np.unique(time[event])
    n, d = _risk(time, event, at)
    surv = np.cumprod(1 - d / n) if at.size else np.array([])
    with np.errstate(divide="ignore", invalid="ignore"):
        spread = Z95 * np.sqrt(np.cumsum(d / (n * (n - d)))) / np.abs(np.log(surv))
        low, high = surv ** np.exp(spread), surv ** np.exp(-spread)
    known = (surv > 0) & (surv < 1)
    low, high = np.where(known, low, np.nan), np.where(known, high, np.nan)

    def crossing(curve) -> float | None:
        reached = np.nonzero(curve <= 0.5 + 1e-9)[0]
        if not reached.size:
            return None
        start, below = float(at[reached[0]]), np.nonzero(curve < 0.5 - 1e-9)[0]
        if below.size and below[0] == reached[0]:
            return start
        return (start + float(at[below[0]] if below.size else time.max())) / 2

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
    """Mantel-Cox log-rank test for two or more ``(time, event)`` groups.

    A group nobody was left in at the first event says nothing about the others.
    Like R's ``survdiff``, the test leaves it out, and ``left_out`` holds its index.
    """
    import numpy as np
    from scipy import stats as st

    groups = [_arrays(t, e) for t, e in groups]
    if len(groups) < 2:
        return None
    at = np.unique(np.concatenate([t[e] for t, e in groups]))
    if not at.size:
        return None
    risk, seen = (np.array(rows) for rows in zip(*(_risk(t, e, at) for t, e in groups), strict=True))
    total, died = risk.sum(axis=0), seen.sum(axis=0)
    kept = risk.sum(axis=1) > 0
    risk, seen = risk[kept], seen[kept]
    k = len(risk)
    diff = (seen - risk * died / total).sum(axis=1)
    share = died * (total - died) / np.maximum(total - 1, 1) / total**2
    cov = np.diag((share * total * risk).sum(axis=1)) - (share * risk) @ risk.T
    if k < 2 or np.linalg.matrix_rank(cov[:-1, :-1]) < k - 1:
        return None
    chi2 = float(diff[:-1] @ np.linalg.solve(cov[:-1, :-1], diff[:-1]))
    return {"chi2": chi2, "df": k - 1, "p": float(st.chi2.sf(chi2, k - 1)), "left_out": np.nonzero(~kept)[0].tolist()}


def hazard_ratio(reference: tuple, other: tuple) -> dict | None:
    """Cox model with one two-level factor (Efron ties): hazard of ``other`` over ``reference``."""
    import numpy as np

    reference, other = _arrays(*reference), _arrays(*other)
    if not reference[1].any() or not other[1].any():
        return None
    at = np.unique(np.concatenate([reference[0][reference[1]], other[0][other[1]]]))
    (n0, d0), (n1, d1) = _risk(*reference, at), _risk(*other, at)
    # Efron: tied events leave the risk set a fraction at a time, one step for each of them.
    ties = (d0 + d1).astype(int)
    row = np.repeat(np.arange(at.size), ties)
    gone = (np.arange(row.size) - np.repeat(np.cumsum(ties) - ties, ties)) / ties[row]
    left0, left1 = n0[row] - gone * d0[row], n1[row] - gone * d1[row]
    beta = 0.0
    for _ in range(60):
        weight = left1 * math.exp(beta)
        mean = weight / (left0 + weight)
        info = float((mean * (1 - mean)).sum())
        if info < 1e-9:
            return None
        change = float(d1.sum() - mean.sum()) / info
        beta += max(-2.0, min(2.0, change))
        if abs(beta) > 12:
            return None  # the likelihood keeps rising: the ratio has no finite estimate
        if abs(change) < 1e-9:
            se = 1 / math.sqrt(info)
            return {"hr": math.exp(beta), "low": math.exp(beta - Z95 * se), "high": math.exp(beta + Z95 * se), "p": math.erfc(abs(beta / se) / math.sqrt(2)), "log_hr": beta, "se": se}
    return None


# ------------------------------------------------------------------- dose-response
# An EC50 is stated only when the tested doses cover this much of the way between
# the fitted plateaus, the 95% limits are no further apart than this ratio, and an
# EC50 at or beyond either end of those doses fits significantly worse.
EC50_COVERED = 0.7
EC50_WIDEST = 100.0


def logistic4(dose, bottom: float, top: float, log_ec50: float, hill: float):
    """Four-parameter logistic on log10 dose; a dose of zero gives the curve's own limit."""
    import numpy as np

    with np.errstate(divide="ignore", over="ignore"):
        exponent = np.clip((log_ec50 - np.log10(np.asarray(dose, dtype=float))) * hill, -300, 300)
    return bottom + (top - bottom) / (1 + 10**exponent)


def _best_sse(dose, y, log_ec50s) -> float:
    """The smallest sum of squares of any curve whose EC50 is one of those given."""
    import numpy as np

    # For a fixed EC50 and slope the curve is a straight line in its two plateaus.
    shapes = np.array([logistic4(dose, 0, 1, c, hill) for c in log_ec50s for hill in np.geomspace(0.1, 15, 60)])
    shapes = shapes - shapes.mean(axis=1, keepdims=True)
    centred = y - y.mean()
    size = (shapes**2).sum(axis=1)
    explained = np.where(size > 1e-12, (shapes @ centred) ** 2 / np.maximum(size, 1e-12), 0.0)
    return float((centred**2).sum() - explained.max())


def fit_logistic4(dose, response) -> dict | None:
    """Least-squares four-parameter logistic fit with t-based 95% limits.

    ``None`` when the table cannot support four parameters. ``determined`` says
    whether the data pin the EC50 down (see ``EC50_COVERED``), and ``covered``
    how much of the way between the plateaus the tested doses reach.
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
    if best is None:
        return None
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
    narrow = bool(np.isfinite(half[2]) and 2 * half[2] <= math.log10(EC50_WIDEST))
    ends = logistic4([dose.min(), dose.max()], 0, 1, log_ec50, hill)
    covered = abs(float(ends[1] - ends[0]))
    # The usual limits trust the fitted plateaus too much when a dose range stops
    # short of one, so the ends of that range are tested directly (F test, 95%).
    outside = [lo - far for far in (0, 0.5, 1, 2, 3)] + [hi + far for far in (0, 0.5, 1, 2, 3)]
    ruled_out = _best_sse(dose, scaled, outside) - sse > float(st.f.ppf(0.95, 1, df)) * sse / df
    determined = bool(narrow and ruled_out and covered >= EC50_COVERED)
    total = float(((scaled - scaled.mean()) ** 2).sum())
    return {
        "bottom": base + unit * bottom, "top": base + unit * top, "log_ec50": float(log_ec50), "hill": float(hill),
        "ec50": 10**float(log_ec50),
        "ec50_low": 10 ** float(log_ec50 - half[2]) if narrow else None,
        "ec50_high": 10 ** float(log_ec50 + half[2]) if narrow else None,
        "se": {"bottom": finite(se[0] * unit), "top": finite(se[1] * unit), "log_ec50": finite(se[2]), "hill": finite(se[3])},
        "r2": 1 - sse / total, "rse": math.sqrt(sse / df) * unit, "n": int(y.size), "df": int(df),
        "determined": determined, "covered": covered, "inside": bool(lo <= log_ec50 <= hi),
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
    others = np.array([np.delete(w, i).sum() for i in range(w.size)])  # w.sum() - w loses the small weights beside a huge one
    tau2 = max(0.0, (q - df) / float((w * others).sum() / w.sum())) if df else 0.0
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
