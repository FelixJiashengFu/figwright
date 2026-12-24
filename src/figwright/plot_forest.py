"""Forest plots: one row per study with its interval, and the columns of names, numbers and weights beside it."""

from __future__ import annotations

import math
import re
from statistics import NormalDist
from typing import Any

from . import biostats
from .biostats import decimals, finite, fixed, number, p_text
from .plot_bio_columns import tag
from .plot_bio_layout import Pen
from .plot_filters import PlotError
from .plot_forest_columns import confidence
from .plot_forest_sums import find_sums, rounding

MAX_STUDIES = 60
_SMALLEST = 5.0  # points; below this most journals refuse the figure
_SHARE = 0.3  # of the width, kept for the plot itself


def _heading(column: str) -> str:
    plain = column.replace("_", " ").strip()
    return plain[:1].upper() + plain[1:]


def _read(pen: Pen, df) -> tuple:
    """The rows that can be drawn: ``(rows, names, estimate, lower, upper, reference)``."""
    import numpy as np

    spec = pen.spec
    study, (est, low, high), group, ratio = spec["x"], spec["y"], spec["group"], spec["logx"]
    sub = df.dropna(subset=[c for c in (est, low, high, group) if c])
    if len(sub) < len(df):
        pen.note(f"{len(df) - len(sub)} row(s) without an estimate, both limits or a group were left out")
    if sub.empty or len(sub) > MAX_STUDIES:
        raise PlotError("No row has an estimate and both limits." if sub.empty else f"This chart supports up to {MAX_STUDIES} studies. Found {len(sub)}. Filter or aggregate the table first.")
    names = [str(i + 1) for i in range(len(sub))]
    if study:
        nameless = sub[study].isna().tolist()
        names = [pen.say(f"Row {row + 1}", f"第 {row + 1} 行") if missing else " ".join(str(v).split()) for row, v, missing in zip(sub.index, sub[study], nameless, strict=True)]
        if any(nameless):
            pen.note(f"{sum(nameless)} row(s) without a name in {tag(study)} are called after their place in the table")
    e, lo, hi = (sub[c].to_numpy(dtype=float) for c in (est, low, high))
    null = 1.0 if ratio else 0.0
    reference = (e == null) & (lo == null) & (hi == null)
    wrong = np.nonzero((e < lo) | (e > hi) | (hi < lo))[0]
    if wrong.size:
        raise PlotError(f"The estimate for {tag(names[wrong[0]])} is not inside its own limits. The estimate was read from {tag(est)} and the limits from {tag(low)} and {tag(high)}: check these columns.")
    flat = np.nonzero((lo == hi) & ~reference)[0]
    if flat.size:
        raise PlotError(f"The limits of {tag(names[flat[0]])} are equal, so its interval has no width. Give the limits with more decimals.")
    if ratio and (lo <= 0).any():
        raise PlotError("A ratio scale needs estimates and limits above zero. Turn off the log axis for differences.")
    if reference.all():
        raise PlotError("Every row is a reference without an interval.")
    return sub, names, e, lo, hi, reference


def _check_scale(pen: Pen, e, lo, hi) -> None:
    """Intervals of ratios are even on a log axis and those of differences on a linear one. Say so when these are not."""
    import numpy as np

    def uneven(scale):
        return np.abs((scale(e) - scale(lo)) / (scale(hi) - scale(lo)) - 0.5)

    ratio = pen.spec["logx"]
    here = uneven(np.log if ratio else np.asarray)
    if (here > 0.15).any():
        pen.note(f"{int((here > 0.15).sum())} interval(s) are lopsided on this scale; ratios need a log axis and differences a linear one")
    elif (lo > 0).all():
        there = float(np.mean(uneven(np.asarray if ratio else np.log)))
        if float(np.mean(here)) > max(0.02, 3 * there):
            column = tag(pen.spec["y"][0])
            pen.note(f"the intervals of {column} are even on a linear scale, as those of differences are; if these are not ratios, turn off the log axis" if ratio
                     else f"the intervals of {column} are even on a log scale, as those of ratios are; if these are ratios (RR, OR, HR), turn on the log axis")


class _Columns:
    """The texts beside the plot, and the type size at which they leave it enough room."""

    def __init__(self, pen: Pen, names: list[str], titles: list[str], heads: tuple[str, str, str], numbers: list[str], weights: list[str], largest: float):
        unit = 10.0  # widths grow almost in proportion to the type size, so they are measured once
        first = 1.03 * max([pen.measure(n, unit) for n in names] + [pen.measure(n, unit, "bold") for n in titles]) / unit
        bold = [1.03 * pen.measure(h, unit, "bold") / unit for h in heads]
        folded = max(pen.measure(part, unit, "bold") for part in heads[1].rsplit(" [", 1)) / unit
        middle = max(pen.measure(n, unit) for n in numbers) / unit * 1.06  # the pooled row is bold
        last = max((pen.measure(w, unit, "bold") for w in weights), default=0) / unit

        def fits(size: float, wrap: bool, weigh: bool) -> bool:
            wanted, most = max(first, bold[0]), 0.36 * pen.across / size
            self.name_width = min(wanted, most)
            self.name_limit = most * size if wanted > most else math.inf  # points; nothing is shortened that fits
            self.middle = max(middle, folded if wrap else bold[1])
            self.last = max(last, bold[2]) if weigh else 0
            columns = (self.name_width + 1.2 + self.middle + 1.0 + (self.last + 1.4 if weigh else 0)) * size
            return pen.across - 24 - columns >= _SHARE * pen.across

        sizes = [largest, *(s / 4 for s in range(int(largest * 4 - 0.01), int(_SMALLEST * 4) - 1, -1))]
        for weigh in ((True, False) if weights else (False,)):
            for size in sizes:
                for wrap in (False, True):
                    if fits(size, wrap, weigh):
                        self.size, self.wrapped, self.weigh = size, wrap, weigh
                        if weights and not weigh:
                            pen.note("the weights were left out because the chart is narrow; make it wider to show them")
                        return
        self.size, self.wrapped, self.weigh = sizes[-1], True, False
        room = (1 - _SHARE) * pen.across - 24 - (self.middle + 2.2) * self.size
        self.name_width = min(self.name_width, max(4.0, room / self.size))
        self.name_limit = self.name_width * self.size
        pen.note("the chart is too narrow for its names and numbers; make it wider")


def _listed(names: list[str]) -> str:
    return ", ".join(tag(name) for name in names[:6]) + (", ..." if len(names) > 6 else "")


def _pooled_rows(pen: Pen, names: list[str], e, se, off: tuple, groups: list) -> Any:
    """Which rows take part in the pooling: none that sums up others. What was left out, or could have been, is said."""
    import numpy as np

    used = np.ones(len(names), dtype=bool)
    if pen.spec["x"]:
        sums = find_sums(names, e, se, off, groups)
        if sums.named:
            pen.note(f"not pooled, because the name says that the row sums up others: {_listed([names[i] for i in sums.named])}")
        if sums.counted:
            pen.note(f"not pooled, because the numbers are the result of pooling other rows: {_listed([names[i] for i in sums.counted])}")
        if sums.doubtful:
            pen.note(f"pooled like any other row, although it may sum up others: {_listed([names[i] for i in sums.doubtful])}; if it does, take it out of the table")
        used[[*sums.named, *sums.counted]] = False
        counted = [name for name, counts in zip(names, used, strict=True) if counts]
        again = [name for name in dict.fromkeys(counted) if counted.count(name) > 1]
        if again:
            pen.note(f"{_listed(again)}: more than one row has this name, and each row was pooled as a study of its own; if the rows are different outcomes, filter the table to one of them")
    return used


def draw_forest(pen: Pen, df) -> None:
    import numpy as np

    from .plot import _levels

    ax, spec = pen.ax, pen.spec
    study, est, group, ratio = spec["x"], spec["y"][0], spec["group"], spec["logx"]
    level = confidence(*spec["y"][1:])
    z = NormalDist().inv_cdf(0.5 + level / 200)
    sub, names, e, lo, hi, reference = _read(pen, df)
    real = ~reference
    scale, back = (np.log, np.exp) if ratio else (np.asarray, np.asarray)
    used = real.copy()  # by the pooling
    if spec["fit"]:
        groups = sub[group][real].astype(str).tolist() if group else [None] * int(real.sum())
        used[real] = _pooled_rows(pen, [name for name, counts in zip(names, real, strict=True) if counts], scale(e[real]), (scale(hi[real]) - scale(lo[real])) / (2 * z),
                                  rounding(e[real], lo[real], hi[real], z, ratio), groups)
    _check_scale(pen, e[real], lo[real], hi[real])
    se = (scale(hi[used]) - scale(lo[used])) / (2 * z)
    pooled = biostats.pool_random(scale(e[used]), se) if spec["fit"] and used.sum() > 1 else None
    if spec["fit"] and not pooled:
        pen.note("pooling needs at least two studies")
    weight = np.zeros(len(e))
    weight[used] = pooled["weights"] if pooled else 1 / se**2 / (1 / se**2).sum() * 100
    # The pooled interval stands below the others and has their level.
    m, a, b = (float(back(pooled["effect"] + way * z * pooled["se"])) for way in (0, -1, 1)) if pooled else (None, None, None)
    places = decimals([*e[real], *([m] if pooled else [])], [*lo[real], *([a] if pooled else [])], [*hi[real], *([b] if pooled else [])], ratio=ratio)

    def value(mid: float, below: float, above: float) -> str:
        return f"{fixed(mid, places)} [{fixed(below, places)}, {fixed(above, places)}]"

    order: list[tuple[str, Any]] = []
    for g in _levels(sub[group], 20) if group else [None]:
        if g is not None:
            order.append(("head", g))
        order += [("row", i) for i in range(len(sub)) if g is None or str(sub[group].iloc[i]) == g]
    total = len(order) + (2.4 if pooled else 0)
    height = max(60.0, spec["height"] * 72 - pen.fs * (8.5 if spec["title"] else 6))
    model = pen.say("Random-effects model", "随机效应模型")
    heads = _heading(study or pen.say("study", "研究")), f"{_heading(est)} [{level:g}% CI]", pen.say("Weight", "权重")
    numbers = [f"{'1' if ratio else '0'} {pen.say('(reference)', '（参照）')}" if reference[i] else value(e[i], lo[i], hi[i]) for i in range(len(sub))]
    weights = [f"{w:.1f}%" if known else "" for w, known in zip(weight, used, strict=True)] if pooled else []
    indent = "   " if group else ""
    left_texts = [str(i) if what == "head" else indent + names[i] for what, i in order]
    titles = [str(i) for what, i in order if what == "head"] + [model] * bool(pooled)
    columns = _Columns(pen, [indent + n for n in names], titles, heads, [*numbers, *([value(m, a, b)] if pooled else [])], [*weights, "100%"] if pooled else [],
                       min(pen.fs, height / (total + 1.6) / 1.3))
    fs = columns.size
    if fs < _SMALLEST:
        pen.note(f"the rows are set at {fs:.1f} pt to fit; make the chart taller")
    short = pen.shorten([text.strip() for text in left_texts], columns.name_limit - (fs if group else 0), fs)

    color, diamond = pen.colors([est, "Pooled"])[:2] if pooled else (*pen.colors([est]), None)
    null = 1.0 if ratio else 0.0
    left, right = float(min(lo.min(), null)), float(max(hi.max(), null))
    if ratio:  # one huge interval must not flatten every other one
        left, right = max(left, min(1.0, float(e.min())) / 8), min(right, max(1.0, float(e.max())) * 8)
        pad = (right / left) ** 0.05
        ax.set_xscale("log")
        ax.set_xlim(left / pad, right * pad)
    else:
        pad = (right - left) * 0.05
        ax.set_xlim(left - pad, right + pad)
    folded = columns.wrapped
    ax.set_ylim(total - 0.4, -2.1 if folded else -1.4)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)

    first, middle, last = [], [], []
    side, top = ("axes fraction", "data"), -1.25 if folded else -0.9
    first.append(pen.beside(pen.shorten([heads[0]], columns.name_limit, fs, "bold")[0], (0, top), side, (0, 0), va="center", fontsize=fs, fontweight="bold"))
    middle.append(pen.beside(re.sub(r" (\[[^\[]*)$", r"\n\1", heads[1]) if folded else heads[1], (1, top), side, (fs, 0), va="center", fontsize=fs, fontweight="bold"))
    if columns.weigh:
        last.append(pen.beside(heads[2], (1, top), side, (0, 0), va="center", ha="right", fontsize=fs, fontweight="bold"))
    # The squares grow with the row, not with the markers of a line chart, which are far smaller.
    row = fs * 1.3
    square = min((pen.ms or 4.5) * 2, 0.95 * row) if pen.ms else min(9.0, 0.95 * row)
    for at, (what, i) in enumerate(order):
        if what == "head":
            first.append(pen.beside(short[at], (0, at), side, (0, 0), va="center", fontsize=fs, fontweight="bold"))
            continue
        if real[i]:
            ends = max(lo[i], left), min(hi[i], right)
            ax.plot(ends, [at, at], color=pen.ink, linewidth=pen.lw or 1.2, solid_capstyle="butt", zorder=2)
            for end, cut, mark in ((ends[0], lo[i] < left, "<"), (ends[1], hi[i] > right, ">")):
                if cut:
                    ax.plot([end], [at], marker=mark, color=pen.ink, markersize=5, zorder=2)
        size = square * (0.5 + 0.5 * math.sqrt(weight[i] / weight.max() if used[i] else 1.0)) if real[i] else 0.6 * square
        ax.plot([e[i]], [at], marker="s", color=color, markeredgewidth=0, markersize=size, zorder=3)
        first.append(pen.beside(indent + short[at], (0, at), side, (0, 0), va="center", fontsize=fs))
        middle.append(pen.beside(numbers[i], (1, at), side, (fs, 0), va="center", fontsize=fs))
        if columns.weigh:
            last.append(pen.beside(weights[i], (1, at), side, (0, 0), va="center", ha="right", fontsize=fs))
    bottom = len(order) - 0.5
    analysis: dict[str, Any] = {"kind": "forest", "ratio": ratio, "k": int(used.sum()), "decimals": places, "level": level, "pooled": None}
    if pooled:
        at = len(order) + 0.4
        ax.fill([a, m, b, m], [at, at - 0.32, at, at + 0.32], color=diamond, linewidth=0, zorder=3)
        ax.plot([m, m], [-0.4, at - 0.32], color=diamond, linewidth=1.0, linestyle=":", zorder=1)
        first.append(pen.beside(pen.shorten([model], columns.name_limit, fs, "bold")[0], (0, at), side, (0, 0), va="center", fontsize=fs, fontweight="bold"))
        middle.append(pen.beside(value(m, a, b), (1, at), side, (fs, 0), va="center", fontsize=fs, fontweight="bold"))
        if columns.weigh:
            last.append(pen.beside("100%", (1, at), side, (0, 0), va="center", ha="right", fontsize=fs, fontweight="bold"))
        het = f"I² = {pooled['i2']:.0f}%, τ² = {number(pooled['tau2'])}, Q = {pooled['q']:.1f} ({p_text(pooled['q_p'])})"
        first.append(pen.beside(het, (0, at + 1), side, (0, 0), va="center", fontsize=min(fs, max(_SMALLEST, fs - 1))))
        bottom = at + 0.45
        analysis["pooled"] = {k: finite(pooled[k]) for k in ("p", "q", "df", "q_p", "tau2", "i2")} | {"effect": m, "low": a, "high": b}
    ax.plot([null] * 2, [-0.4, bottom], color=pen.ink, linewidth=1.0, zorder=1)
    # The columns either side are as wide as their longest entry.
    names_width = pen.width(first[:-1] if pooled else first) + 1.2 * fs
    for text in first:
        text.set_position((-names_width, 0))
    for text in last:
        text.set_position((fs + pen.width(middle) + 1.4 * fs + pen.width(last), 0))
    ax.set_xlabel(spec["xlabel"] or _heading(est) + (pen.say(" (log scale)", "（对数轴）") if ratio else ""))
    ax.set_ylabel(spec["ylabel"])
    ticks = ratio_ticks(left, right) if ratio else [float(t) for t in ax.get_xticks() if left - pad <= t <= right + pad]
    pen.settle()
    if ratio:
        from matplotlib.ticker import NullFormatter, NullLocator

        ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_minor_formatter(NullFormatter())
    pen.thin_ticks(ticks, [f"{t:g}" for t in ticks], keep=null)
    pen.info["analysis"] = analysis


def ratio_ticks(left: float, right: float) -> list[float]:
    """Three to seven round numbers on a log axis, with 1 among them."""
    span = math.log10(right / left)
    step = math.ceil(span / 7)
    tens = range(math.floor(math.log10(left)), math.ceil(math.log10(right)) + 1)
    for marks in ((1,), (1, 3), (1, 2, 5), (1, 1.5, 2, 3, 5, 7)):
        ticks = [t for k in tens if k % step == 0 for t in (float(f"{mark}e{k}") for mark in marks) if left <= t <= right]
        if len(ticks) >= 3:
            return ticks
    # A range this narrow around 1 reads best in even steps.
    size = next(s for s in (f * 10.0**k for k in range(-9, 2) for f in (1, 2, 5)) if (right - left) / s <= 5)
    return [round(1 + i * size, 10) for i in range(math.ceil((left - 1) / size - 1e-9), math.floor((right - 1) / size + 1e-9) + 1)]
