"""Drawing for :mod:`figwright.plot_bio`: Kaplan-Meier curves with a risk table,
fitted dose-response curves, and forest plots with their columns of numbers.

The statistics come from :mod:`figwright.biostats`; everything here is layout.
"""

from __future__ import annotations

import math
import re
from typing import Any

from . import biostats
from .biostats import finite, p_text

MAX_STUDIES = 60
_EVENT = {"1", "yes", "y", "true", "event", "dead", "death", "died", "deceased", "relapse", "relapsed", "progressed", "progression", "failed", "failure", "死亡", "复发", "进展", "事件", "发生", "是"}
_CENSORED = {"0", "no", "n", "false", "censored", "censor", "alive", "living", "lost", "none", "存活", "生存", "删失", "截尾", "失访", "未发生", "否", "无"}


def event_flags(series, chosen: str | None = None):
    """Read an event column as booleans: ``(flags, note)``, or None when it is not one."""
    values = series.dropna()
    labels = [f"{v:g}" if isinstance(v, float) else str(v).strip() for v in values]
    found = set(labels)
    if chosen:
        return [v == chosen for v in labels], None
    low = {v.lower() for v in found}
    if low and low <= {"1", "2"} and "2" in low:
        return [v == "2" for v in labels], f"'{series.name}' is coded 1 and 2; 2 was read as the event and 1 as censored"
    if low and low <= _EVENT | _CENSORED:
        note = None
        if re.search("cens|删失|截尾", str(series.name), re.IGNORECASE) and low <= {"0", "1"}:
            note = f"in '{series.name}', 1 was read as the event; if 1 means censored there, choose 0 as the event value"
        return [v.lower() in _EVENT for v in labels], note
    return None


# --------------------------------------------------------------------------- drawing
class Pen:
    """What every routine needs to match the rest of the figure."""

    def __init__(self, ax, spec: dict, theme: dict, colors, info: dict):
        self.ax, self.spec, self.theme, self.colors, self.info = ax, spec, theme, colors, info
        self.ink, self.fs = theme["ink"], spec["font_size"] or 10
        self.lw, self.ms = spec["line_width"], spec["marker_size"]

    def note(self, text: str) -> None:
        self.info.setdefault("notes", []).append(text)

    def beside(self, text: str, xy, coords, offset, **style):
        """Text hung a fixed number of points from an anchor, inside or outside the axes."""
        style = {"fontsize": self.fs - 1, "color": self.ink, **style}
        return self.ax.annotate(text, xy=xy, xycoords=coords, xytext=offset, textcoords="offset points", annotation_clip=False, **style)

    def width(self, artists) -> float:
        """The widest of some texts, in points."""
        fig = self.ax.figure
        renderer = fig.canvas.get_renderer()
        return max((a.get_window_extent(renderer).width for a in artists), default=0) * 72 / fig.dpi


def _split(sub, group: str | None, limit: int):
    from .plot import _levels

    if not group:
        return [(None, sub)]
    return [(g, sub[sub[group].astype(str) == g]) for g in _levels(sub[group], limit)]


def draw(ax, df, spec: dict, theme: dict, colors, info: dict) -> None:
    {"survival": _survival, "dose": _dose, "forest": _forest}[spec["kind"]](Pen(ax, spec, theme, colors, info), df)


def number(value: float) -> str:
    """Three significant figures, without an exponent for everyday sizes."""
    if value == 0 or 1e-3 <= abs(value) < 1e5:
        return f"{value:.0f}" if abs(value) >= 100 else f"{float(f'{value:.3g}'):g}"
    return f"{value:.2e}"


def _survival(pen: Pen, df) -> None:
    import numpy as np

    from .plot import PlotError, series_dash

    ax, spec, info = pen.ax, pen.spec, pen.info
    x, y, group = spec["x"], spec["y"][0], spec["group"]
    sub = df[[c for c in (x, y, group) if c]].dropna()
    if sub.empty:
        raise PlotError("No row has a follow-up time and an event status.")
    if (sub[x] < 0).any():
        raise PlotError("Follow-up times must be zero or more.")
    read = event_flags(sub[y], spec["event_value"])
    if read is None:
        raise PlotError(f"The event column '{y}' must hold two states, such as 1 and 0 or 'dead' and 'alive'.")
    flags, note = read
    if note:
        pen.note(note)
    if len(sub) < len(df):
        pen.note(f"{len(df) - len(sub)} row(s) without a time, an event status or a group were left out")
    sub = sub.assign(_event=flags)
    arms = [(name, part[x].to_numpy(dtype=float), part["_event"].to_numpy(dtype=bool)) for name, part in _split(sub, group, 8)]
    colors = pen.colors([name or y for name, _, _ in arms])
    end = float(sub[x].max()) or 1.0
    rows = []
    for i, (name, time, event) in enumerate(arms):
        km = biostats.kaplan_meier(time, event)
        steps, surv = np.concatenate([[0.0], km["time"], [time.max()]]), np.concatenate([[1.0], km["survival"], [km["survival"][-1] if km["time"].size else 1.0]])
        ax.step(steps, surv, where="post", color=colors[i], linewidth=pen.lw or 1.8, linestyle=series_dash(i, None, spec["palette"], spec["line_style"]),
                label=f"{name or 'All'} (n = {km['n']})", zorder=3)
        if spec["error"]:
            low, high = (np.concatenate([[1.0], km[k], km[k][-1:]]) for k in ("low", "high"))
            ax.fill_between(steps[: low.size], low, high, step="post", color=colors[i], alpha=0.15, linewidth=0, zorder=2)
        if spec["points"] and (~event).any():
            lost = np.unique(time[~event])
            ax.plot(lost, biostats.survival_at(km, lost), linestyle="none", marker="|", markersize=pen.ms or 7, markeredgewidth=1.2, color=colors[i], zorder=4)
        rows.append({"name": name or "All", "n": km["n"], "events": km["n_events"], "median": finite(km["median"]), "low": finite(km["median_low"]), "high": finite(km["median_high"])})
    analysis: dict[str, Any] = {"kind": "survival", "groups": rows, "logrank": None, "hr": None}
    if spec["stats"] and len(arms) > 1:
        test = analysis["logrank"] = biostats.logrank([(t, e) for _, t, e in arms])
        lines = [f"Log-rank {p_text(test['p'])}"] if test else []
        if not test:
            pen.note("the log-rank test needs events in groups that were followed at the same time")
        if len(arms) == 2:
            ratio = biostats.hazard_ratio(arms[0][1:], arms[1][1:])
            if ratio:
                analysis["hr"] = {**ratio, "of": arms[1][0], "to": arms[0][0]}
                lines.append(f"HR {ratio['hr']:.2f} (95% CI {ratio['low']:.2f} to {ratio['high']:.2f})")
            elif test:
                pen.note("no hazard ratio: one group has no events, or every event in one group came first")
        ax.text(0.03, 0.05, "\n".join(lines), transform=ax.transAxes, ha="left", va="bottom", fontsize=pen.fs - 1, color=pen.ink, zorder=5,
                bbox={"facecolor": pen.theme["bg"], "edgecolor": "none", "alpha": 0.72, "pad": 1.5})
    ax.set_xlim(0, end * 1.03)
    ax.set_ylim(0, 1.04)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ticks = [t for t in ax.get_xticks() if 0 <= t <= end * 1.03]
    ax.set_xticks(ticks)
    ax.set_xlabel(spec["xlabel"] or x)
    ax.set_ylabel(spec["ylabel"] or "Survival probability")
    if len(arms) > 1:
        ax.legend(frameon=False, fontsize=pen.fs - 1, loc="upper right")
    if spec["at_risk"]:
        top, line = -(pen.fs * 3.1 + 13), pen.fs * 1.4
        pen.beside("Number at risk", (0, 0), "axes fraction", (0, top), ha="left", va="top", fontweight="bold")
        for i, (name, time, _) in enumerate(arms):
            drop = top - line * (i + 1)
            pen.beside(str(name or "All")[:28], (0, 0), "axes fraction", (-12, drop), ha="right", va="top", color=colors[i])
            for t in ticks:
                pen.beside(str(int((time >= t).sum())), (t, 0), ("data", "axes fraction"), (0, drop), ha="center", va="top")
    info["analysis"] = analysis


def _dose(pen: Pen, df) -> None:
    import numpy as np

    from .plot import PlotError, _jitter, series_dash, spread

    ax, spec = pen.ax, pen.spec
    x, y, group = spec["x"], spec["y"][0], spec["group"]
    sub = df[[c for c in (x, y, group) if c]].dropna()
    if (sub[x] < 0).any():
        raise PlotError("Doses must be zero or more. Log-transformed doses should be converted back first.")
    positive = np.unique(sub[x][sub[x] > 0].to_numpy(dtype=float))
    if not positive.size:
        raise PlotError("A dose-response plot needs at least one dose above zero.")
    log, has_zero = spec["logx"], bool((sub[x] == 0).any())
    # A log axis has no zero, so untreated controls stand one step left of the lowest dose.
    step = max(2.0, min(10.0, float(np.median(positive[1:] / positive[:-1])))) if positive.size > 1 else 3.0
    zero = positive[0] / step if log else 0.0
    parts = _split(sub, group, 8)
    colors = pen.colors([name or y for name, _ in parts])
    curves, drops = [], []
    for i, (name, part) in enumerate(parts):
        dose, resp = part[x].to_numpy(dtype=float), part[y].to_numpy(dtype=float)
        levels = np.unique(dose)
        shown = np.where(levels > 0, levels, zero)
        means = np.array([resp[dose == d].mean() for d in levels])
        marker = ("o", "s", "^", "D", "v", "P", "X", "*")[i % 8]
        if spec["points"]:
            for d, at in zip(levels, shown, strict=True):
                v = resp[dose == d]
                shift = _jitter(v.size, 0.05, i) if v.size > 1 else np.zeros(v.size)
                ax.scatter(at * 10**shift if log else np.full(v.size, at), v, s=(pen.ms or 4.5) ** 2, marker=marker, color=colors[i], alpha=0.45 if spec["error"] else 0.75, linewidths=0, zorder=3)
        if spec["error"] or not spec["points"]:
            err = [spread(resp[dose == d], spec["error"]) for d in levels]
            ax.errorbar(shown, means, yerr=err if any(err) else None, fmt=marker, markersize=pen.ms or 5.5, color=colors[i], ecolor=colors[i], capsize=3, linewidth=1.1, zorder=4)
            if any(err):
                pen.info["error"] = spec["error"]
        label, fit = str(name or ""), biostats.fit_logistic4(dose, resp) if spec["fit"] else None
        who = f" of {name}" if name else ""
        if fit:
            word = "EC50" if fit["hill"] > 0 else "IC50"
            grid = np.logspace(math.log10(positive[0]), math.log10(positive[-1]), 240)
            ax.plot(grid, biostats.logistic4(grid, fit["bottom"], fit["top"], fit["log_ec50"], fit["hill"]), color=colors[i], linewidth=pen.lw or 1.8, linestyle=series_dash(i, None, spec["palette"], spec["line_style"]), zorder=2)
            trusted = fit["determined"] and fit["inside"]
            if trusted:
                label = f"{label + ', ' if label else ''}{word} {number(fit['ec50'])} ({number(fit['ec50_low'])} to {number(fit['ec50_high'])})"
                drops.append((fit["ec50"], (fit["bottom"] + fit["top"]) / 2, colors[i]))
            elif not fit["determined"]:
                pen.note(f"the data do not determine the {word}{who}: the curve needs doses that reach both plateaus")
            else:
                pen.note(f"the fitted {word}{who} ({number(fit['ec50'])}) lies outside the tested doses, so it is not marked")
            curves.append({"name": str(name or y), "word": word, "trusted": trusted, **{k: finite(fit[k]) for k in ("ec50", "ec50_low", "ec50_high", "hill", "bottom", "top", "r2")}, "n": fit["n"]})
        elif spec["fit"]:
            pen.note(f"no curve was fitted{' to ' + str(name) if name else ''}: a four-parameter fit needs at least four doses and five varying values")
        if label:
            ax.plot([], [], color=colors[i], marker=marker, markersize=5, linewidth=1.8 if fit else 0, label=label)
    if spec["logy"]:
        ax.set_yscale("log")
    if log:
        _dose_axis(ax, positive, zero if has_zero else None)
    floor, ceiling = ax.get_ylim()
    for ec50, half, color in drops:
        ax.plot([ec50, ec50], [floor, half], color=color, linewidth=1.0, linestyle=":", zorder=1)
    ax.set_ylim(floor, ceiling)
    ax.set_xlabel(spec["xlabel"] or x)
    ax.set_ylabel(spec["ylabel"] or y)
    if ax.get_legend_handles_labels()[0]:
        ax.legend(frameon=False, fontsize=pen.fs - 1, title=group, title_fontsize=pen.fs - 1, alignment="left")
    pen.info["analysis"] = {"kind": "dose", "curves": curves}


def _dose_axis(ax, positive, zero: float | None) -> None:
    """Plain numbers on a log dose axis, with the zero dose set apart by a break."""
    from matplotlib.ticker import FixedLocator, NullFormatter

    low, high = math.log10(positive[0]), math.log10(positive[-1])
    decades = [10.0**k for k in range(math.ceil(low - 1e-9), math.floor(high + 1e-9) + 1)]
    ticks = decades if len(decades) >= 3 else [float(v) for v in positive]
    ticks = ticks[:: math.ceil(len(ticks) / 9)]
    names = [f"{t:g}" if 1e-4 <= t < 1e6 else f"$10^{{{round(math.log10(t))}}}$" for t in ticks]
    pad = 10 ** max(0.08, (high - low) * 0.05)
    ax.set_xscale("log")
    ax.set_xlim((zero or positive[0]) / pad, positive[-1] * pad)
    ax.xaxis.set_major_locator(FixedLocator(([zero] if zero else []) + ticks))
    ax.set_xticklabels((["0"] if zero else []) + names)
    ax.xaxis.set_minor_formatter(NullFormatter())
    if zero:
        ax.xaxis.set_minor_locator(FixedLocator([]))
        gap = math.sqrt(zero * positive[0])
        for shift in (-2.2, 2.2):
            ax.annotate("/", xy=(gap, 0), xycoords=("data", "axes fraction"), xytext=(shift, 0), textcoords="offset points", ha="center", va="center", fontsize=10, color=ax.spines["bottom"].get_edgecolor(), annotation_clip=False)


def _forest(pen: Pen, df) -> None:
    import numpy as np

    from .plot import PlotError, _levels

    ax, spec = pen.ax, pen.spec
    study, (est, low, high), group, ratio = spec["x"], spec["y"], spec["group"], spec["logx"]
    sub = df.dropna(subset=[c for c in (est, low, high, group) if c])
    if len(sub) < len(df):
        pen.note(f"{len(df) - len(sub)} row(s) without an estimate, both limits or a group were left out")
    if sub.empty or len(sub) > MAX_STUDIES:
        raise PlotError("No row has an estimate and both limits." if sub.empty else f"This chart supports up to {MAX_STUDIES} studies. Found {len(sub)}. Filter or aggregate the table first.")
    names = sub[study].astype(str).tolist() if study else [str(i + 1) for i in range(len(sub))]
    e, lo, hi = (sub[c].to_numpy(dtype=float) for c in (est, low, high))
    wrong = np.nonzero((e < lo) | (e > hi) | (hi <= lo))[0]
    if wrong.size:
        raise PlotError(f"The estimate for '{names[wrong[0]]}' is not inside its own limits. Check which columns hold the estimate, the lower and the upper limit.")
    if ratio and (lo <= 0).any():
        raise PlotError("A ratio scale needs estimates and limits above zero. Turn off the log axis for differences.")
    scale = np.log if ratio else np.asarray
    se = (scale(hi) - scale(lo)) / (2 * biostats.Z95)
    lopsided = np.abs((scale(e) - scale(lo)) / (scale(hi) - scale(lo)) - 0.5) > 0.15
    if lopsided.any():
        pen.note(f"{int(lopsided.sum())} interval(s) are lopsided on this scale; ratios need a log axis and differences a linear one")
    pooled = biostats.pool_random(scale(e), se) if spec["fit"] and len(sub) > 1 else None
    if spec["fit"] and not pooled:
        pen.note("pooling needs at least two studies")
    weight = np.array(pooled["weights"]) if pooled else 1 / se**2 / (1 / se**2).sum() * 100

    order: list[tuple[str, Any]] = []
    for g in _levels(sub[group], 20) if group else [None]:
        if g is not None:
            order.append(("head", g))
        order += [("row", i) for i in range(len(sub)) if g is None or str(sub[group].iloc[i]) == g]
    total = len(order) + (2.4 if pooled else 0)
    height = max(60.0, spec["height"] * 72 - pen.fs * 6)
    fs = min(pen.fs, height / (total + 1.6) / 1.3)
    if fs < 5:
        pen.note(f"the rows are set at {fs:.1f} pt to fit; make the chart taller")
    color, diamond = pen.colors([est, "Pooled"] if pooled else [est])[:2] if pooled else (*pen.colors([est]), None)
    back = np.exp if ratio else np.asarray
    left, right = float(min(lo.min(), 1 if ratio else 0)), float(max(hi.max(), 1 if ratio else 0))
    if ratio:  # one huge interval must not flatten every other one
        left, right = max(left, min(1.0, float(e.min())) / 8), min(right, max(1.0, float(e.max())) * 8)
        pad = (right / left) ** 0.05
        ax.set_xscale("log")
        ax.set_xlim(left / pad, right * pad)
        _ratio_ticks(ax, left, right)
    else:
        pad = (right - left) * 0.05
        ax.set_xlim(left - pad, right + pad)
    ax.set_ylim(total - 0.4, -1.4)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)

    def heading(column: str) -> str:
        plain = column.replace("_", " ").strip()
        return plain[:1].upper() + plain[1:]

    def value(a: float, b: float, c: float) -> str:
        return f"{a:.2f} [{b:.2f}, {c:.2f}]"

    first, middle, last = [], [], []
    side = ("axes fraction", "data")
    first.append(pen.beside(heading(study or "study"), (0, -0.9), side, (0, 0), va="center", fontsize=fs, fontweight="bold"))
    middle.append(pen.beside(f"{heading(est)} [95% CI]", (1, -0.9), side, (10, 0), va="center", fontsize=fs, fontweight="bold"))
    if pooled:
        last.append(pen.beside("Weight", (1, -0.9), side, (0, 0), va="center", ha="right", fontsize=fs, fontweight="bold"))
    for at, (what, i) in enumerate(order):
        if what == "head":
            first.append(pen.beside(str(i)[:60], (0, at), side, (0, 0), va="center", fontsize=fs, fontweight="bold"))
            continue
        a, b = max(lo[i], left), min(hi[i], right)
        ax.plot([a, b], [at, at], color=pen.ink, linewidth=pen.lw or 1.2, solid_capstyle="butt", zorder=2)
        for end, cut, mark in ((a, lo[i] < left, "<"), (b, hi[i] > right, ">")):
            if cut:
                ax.plot([end], [at], marker=mark, color=pen.ink, markersize=5, zorder=2)
        ax.plot([e[i]], [at], marker="s", color=color, markeredgewidth=0, markersize=(pen.ms or 9) * (0.45 + 0.55 * math.sqrt(weight[i] / weight.max())), zorder=3)
        first.append(pen.beside(("   " if group else "") + names[i][:60], (0, at), side, (0, 0), va="center", fontsize=fs))
        middle.append(pen.beside(value(e[i], lo[i], hi[i]), (1, at), side, (10, 0), va="center", fontsize=fs))
        if pooled:
            last.append(pen.beside(f"{weight[i]:.1f}%", (1, at), side, (0, 0), va="center", ha="right", fontsize=fs))
    bottom = len(order) - 0.5
    analysis: dict[str, Any] = {"kind": "forest", "ratio": ratio, "k": len(sub), "pooled": None}
    if pooled:
        at = len(order) + 0.4
        m, a, b = (float(back(pooled[k])) for k in ("effect", "low", "high"))
        ax.fill([a, m, b, m], [at, at - 0.32, at, at + 0.32], color=diamond, linewidth=0, zorder=3)
        ax.plot([m, m], [-0.4, at - 0.32], color=diamond, linewidth=1.0, linestyle=":", zorder=1)
        first.append(pen.beside("Random-effects model", (0, at), side, (0, 0), va="center", fontsize=fs, fontweight="bold"))
        middle.append(pen.beside(value(m, a, b), (1, at), side, (10, 0), va="center", fontsize=fs, fontweight="bold"))
        last.append(pen.beside("100%", (1, at), side, (0, 0), va="center", ha="right", fontsize=fs, fontweight="bold"))
        het = f"I² = {pooled['i2']:.0f}%, τ² = {number(pooled['tau2'])}, Q = {pooled['q']:.1f} ({p_text(pooled['q_p'])})"
        first.append(pen.beside(het, (0, at + 1), side, (0, 0), va="center", fontsize=max(4, fs - 1)))
        bottom = at + 0.45
        analysis["pooled"] = {k: finite(pooled[k]) for k in ("p", "q", "df", "q_p", "tau2", "i2")} | {"effect": m, "low": a, "high": b}
    ax.plot([1 if ratio else 0] * 2, [-0.4, bottom], color=pen.ink, linewidth=1.0, zorder=1)
    # The columns either side are as wide as their longest entry.
    names_width = pen.width(first[:-1] if pooled else first) + 12
    for text in first:
        text.set_position((-names_width, 0))
    for text in last:
        text.set_position((10 + pen.width(middle) + 14 + pen.width(last), 0))
    ax.set_xlabel(spec["xlabel"] or heading(est) + (" (log scale)" if ratio else ""))
    ax.set_ylabel(spec["ylabel"])
    pen.info["analysis"] = analysis


def _ratio_ticks(ax, left: float, right: float) -> None:
    from matplotlib.ticker import FixedLocator, NullFormatter, NullLocator

    span = right / left
    steps = (1,) if span > 1e3 else (1, 3) if span > 60 else (1, 2, 5)
    ticks = [s * 10.0**k for k in range(-6, 7) for s in steps if left <= s * 10.0**k <= right]
    if len(ticks) < 3:
        ticks = [v for v in (0.25, 0.5, 0.67, 0.75, 0.8, 0.9, 1, 1.1, 1.25, 1.5, 2, 3, 4) if left <= v <= right]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xticklabels([f"{t:g}" for t in ticks])
