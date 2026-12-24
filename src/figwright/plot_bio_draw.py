"""Drawing for :mod:`figwright.plot_bio`: Kaplan-Meier curves with a risk table and fitted dose-response curves.

The statistics come from :mod:`figwright.biostats`, the choice of columns from
the ``*_columns`` modules, and forest plots are in :mod:`figwright.plot_forest`.
"""

from __future__ import annotations

import math
import re
from typing import Any

from . import biostats
from .biostats import decimals, finite, fixed, number, p_text
from .plot_bio_columns import MAX_GROUPS, coding_note, matched_note, tag, without_na
from .plot_bio_layout import Pen, Room, legend_below, legend_inside, text_free
from .plot_bio_time import events, follow_up, one_state_note, patients_note, time_label, time_notes
from .plot_effect_columns import curve_names, dose_notes, headings, one_dose_each
from .plot_filters import PlotError, is_number
from .plot_units import refuse_mixed_units

_MERGED = "if its cells were merged over several rows, write the entry in each row"


def draw(ax, df, spec: dict, theme: dict, colors, info: dict) -> None:
    from .plot_forest import draw_forest

    pen = Pen(ax, spec, theme, colors, info)
    matched = matched_note(spec)
    if matched:
        pen.note(matched)
    group = spec["group"]
    if group:
        named = without_na(df[group])
        unnamed = df[group][df[group].notna() & named.isna()]
        if len(unnamed):
            pen.note(f"{len(unnamed)} row(s) with {tag(unnamed.iloc[0])} in {tag(group)} were read as having no entry there; if it is the name of a group, write it in full")
            df = df.assign(**{group: named})
        if 2 * int(named.isna().sum()) > len(df):
            pen.note(f"most rows have no entry in {tag(group)}; {_MERGED}")
    {"survival": _survival, "dose": _dose, "forest": draw_forest}[spec["kind"]](pen, df)


def _split(sub, group: str | None) -> list[tuple[str | None, Any]]:
    """The rows of each group in table order. A group that is only a number is named after its column."""
    from .plot import _levels

    if not group:
        return [(None, sub)]
    names = sub[group].map(lambda v: f"{group} {v:g}") if is_number(sub[group]) else sub[group].astype(str)
    return [(name, sub[names == name]) for name in _levels(names, MAX_GROUPS)]


# ------------------------------------------------------------------------------ survival
def _survival(pen: Pen, df) -> None:
    import numpy as np

    ax, spec, info = pen.ax, pen.spec, pen.info
    x, y, group, coding = spec["x"], spec["y"][0], spec["group"], spec["coding"]
    # The coding was settled on the whole table: a filter may leave rows of one state only.
    event = events(df, y, coding)
    sub = df[[c for c in (x, group) if c]].assign(**{x: follow_up(df, x, spec["time_rest"]), "\0event": event}).dropna()
    if sub.empty:
        raise PlotError("No row has a follow-up time and an event status.")
    refuse_mixed_units(df.loc[sub.index], "survival")
    if (sub[x] < 0).any():
        raise PlotError("Follow-up times must be zero or more.")
    if "x" not in spec["guessed"] and not spec["time_rest"]:
        pen.note(f"the follow-up time was read from {tag(x)}")
    pen.note(coding_note(y, coding, spec["event_value"]))
    if spec["crowded"]:
        pen.note(f"{tag(spec['crowded'])} has more than the {MAX_GROUPS} groups this chart can show, so all rows were drawn as one curve")
    if spec.get("sparse"):
        pen.note(f"{tag(spec['sparse'])} is empty for (nearly) all censored rows, so all rows were drawn as one curve; {_MERGED}")
    for note in time_notes(df, spec, event, [c for c in df.columns if is_number(df[c])]):
        pen.note(note)
    if len(sub) < len(df):
        pen.note(f"{len(df) - len(sub)} row(s) without a time, an event status or a group were left out")
    for remark in (one_state_note(y, event.dropna(), int(event.isna().sum())), patients_note(df.loc[sub.index], (x, y, group, spec["time_rest"]), sub[x], sub["\0event"], group)):
        if remark:
            pen.note(remark)
    arms = [(name, part[x].to_numpy(dtype=float), part["\0event"].to_numpy(dtype=bool)) for name, part in _split(sub, group)]
    colors = pen.colors([name or y for name, _, _ in arms])
    everyone = pen.say("All", "全部")
    end = float(sub[x].max()) or 1.0
    rows, bands, marks = [], False, False
    for i, (name, time, event) in enumerate(arms):
        km = biostats.kaplan_meier(time, event)
        last = km["survival"][-1:] if km["time"].size else [1.0]
        steps, surv = np.concatenate([[0.0], km["time"], [time.max()]]), np.concatenate([[1.0], km["survival"], last])
        ax.step(steps, surv, where="post", color=colors[i], linewidth=pen.lw or 1.8, linestyle=pen.dash(i), label=f"{name or everyone} (n = {km['n']})", zorder=3)
        known = np.isfinite(km["low"])
        if spec["error"] and known.any():
            # A curve at zero has no limits. The step before it keeps its own up to the last event.
            low, high = (np.concatenate([[1.0], km[k][known], km[k][known][-1:]]) for k in ("low", "high"))
            at = np.concatenate([[0.0], km["time"][known], [time.max()]])
            ax.fill_between(at, low, high, step="post", color=colors[i], alpha=0.15, linewidth=0, zorder=2)
            bands = True
        if spec["points"] and (~event).any():
            lost = np.unique(time[~event])
            ax.plot(lost, biostats.survival_at(km, lost), linestyle="none", marker="|", markersize=pen.ms or 7, markeredgewidth=1.2, color=colors[i], zorder=4)
            marks = True
        rows.append({"name": name or everyone, "n": km["n"], "events": km["n_events"], "median": finite(km["median"]), "low": finite(km["median_low"]), "high": finite(km["median_high"])})
    analysis: dict[str, Any] = {"kind": "survival", "groups": rows, "logrank": None, "hr": None, "band": bands, "marks": marks,
                                "time": [c for c in (x, spec["time_rest"]) if c], "event": y, "event_values": coding["event"]}
    info["analysis"] = analysis
    ax.set_xlim(0, end * 1.03)
    ax.set_ylim(0, 1.04)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xlabel(spec["xlabel"] or time_label(pen, x, spec["time_rest"]))
    ax.set_ylabel(spec["ylabel"] or pen.say("Survival probability", "生存率"))
    names = pen.shorten([str(name or everyone) for name, _, _ in arms], 0.3 * pen.across, pen.fs - 1)
    lines = _tests(pen, arms, names, analysis) if spec["stats"] and len(arms) > 1 else []
    ticks = [float(t) for t in ax.get_xticks() if 0 <= t <= end * 1.03]
    written = [text for text, t in zip(ax.xaxis.get_major_formatter().format_ticks(ax.get_xticks()), ax.get_xticks(), strict=True) if 0 <= t <= end * 1.03]
    pen.settle()
    if spec["at_risk"]:
        counts = [[str(int((time >= t).sum())) for t in ticks] for _, time, _ in arms]
        arm_names = _risk_table(pen, ticks, written, counts, names, colors)
        pen.settle()
    else:
        pen.thin_ticks(ticks, written)
    room = Room(pen)
    if len(arms) > 1:
        handles = ax.get_legend_handles_labels()[0]
        labels = [f"{name} (n = {row['n']})" for name, row in zip(names, rows, strict=True)]
        inside = legend_inside(pen, room, handles, labels)
        # The table under the axis names the arms in their colours, so it can stand in for a legend.
        if not inside:
            if not spec["at_risk"]:
                legend_below(pen, handles, labels)
            elif any(pen.dash(i) != "-" for i in range(len(arms))):
                _line_samples(pen, arm_names, handles)
            room = Room(pen)
    if lines:
        text_free(pen, room, lines)
    pen.check_height()


def _tests(pen: Pen, arms: list, names: list[str], analysis: dict) -> list[str]:
    """The log-rank test and, for two arms, the hazard ratio, as the lines the figure prints."""
    test = analysis["logrank"] = biostats.logrank([(t, e) for _, t, e in arms])
    lines = [f"Log-rank {p_text(test['p'])}"] if test else []
    if not test:
        pen.note("the log-rank test needs events in groups that were followed at the same time")
    elif test["left_out"]:
        pen.note(f"left out of the log-rank test, because nobody in it was still followed at the first event: {', '.join(tag(arms[i][0]) for i in test['left_out'])}")
    if len(arms) == 2:
        ratio = biostats.hazard_ratio(arms[0][1:], arms[1][1:])
        if ratio:
            places = decimals([ratio["hr"]], [ratio["low"]], [ratio["high"]], ratio=True)
            analysis["hr"] = {**ratio, "of": arms[1][0], "to": arms[0][0], "decimals": places}
            hr, low, high = (fixed(ratio[k], places) for k in ("hr", "low", "high"))
            lines += [pen.say(f"HR {hr} (95% CI {low} to {high})", f"HR {hr}（95% CI {low} 至 {high}）"), f"{names[1]} vs {names[0]}"]
        elif test:
            pen.note("no hazard ratio: one group has no events, or every event in one group came first")
    return lines


def _risk_table(pen: Pen, ticks: list[float], written: list[str], counts: list[list[str]], names: list[str], colors) -> list:
    """Numbers at risk under the time axis, at as many of its ticks as have room for them. Returns the names it wrote."""
    widest = [max([label, *column], key=len) for label, column in zip(written, zip(*counts, strict=True), strict=True)]
    shown = [ticks.index(t) for t in pen.thin_ticks(ticks, widest, keep=ticks[0])]
    pen.ax.set_xticks([ticks[i] for i in shown], [written[i] for i in shown])
    top, line = -(pen.below() + 0.6 * pen.fs), pen.fs * 1.4
    written_names = []
    pen.beside(pen.say("Number at risk", "风险人数"), (0, 0), "axes fraction", (0, top), ha="left", va="top", fontweight="bold")
    for i, name in enumerate(names):
        drop = top - line * (i + 1)
        written_names.append(pen.beside(name, (0, 0), "axes fraction", (-12, drop), ha="right", va="top", color=colors[i]))
        for k in shown:
            pen.beside(counts[i][k], (ticks[k], 0), ("data", "axes fraction"), (0, drop), ha="center", va="top")
    return written_names


def _line_samples(pen: Pen, names: list, handles: list) -> None:
    """Show the line of each arm beside its name in the table, where colour alone does not tell the arms apart."""
    from matplotlib.lines import Line2D
    from matplotlib.transforms import ScaledTranslation

    ax, wide = pen.ax, 2.6 * pen.fs
    inches = ax.figure.dpi_scale_trans + ScaledTranslation(0, 0, ax.transAxes)  # from the lower left corner of the axes
    for name, handle in zip(names, handles, strict=True):
        right, drop = name.get_position()
        at = (drop - 0.5 * pen.fs) / 72
        ax.add_artist(Line2D([(right - wide) / 72, right / 72], [at, at], transform=inches, clip_on=False, color=handle.get_color(), linewidth=handle.get_linewidth(), linestyle=handle.get_linestyle()))
        name.set(position=(right - wide - 5, drop), color=pen.ink)
    pen.settle()


# ------------------------------------------------------------------------- dose-response
def _long(df, x: str, ys: list[str], group: str | None, stems: list[str]):
    """One row per measurement: ``(dose, value, curve)``. Replicate columns of a wide table are stacked."""
    import pandas as pd

    one = len(set(stems)) == 1
    parts = [df[[c for c in (x, group) if c]].assign(**{"\0y": df[y], "\0curve": None if one else stem}) for y, stem in zip(ys, stems, strict=True)]
    return pd.concat(parts, ignore_index=True) if len(parts) > 1 else parts[0], None if one else "\0curve"


def _unit(name: str) -> str:
    """The unit a dose axis names in brackets, as in 'Dose (µM)' or '剂量（mg/kg）'."""
    found = re.search(r"[(（\[]\s*([^()（）\[\]]{1,12}?)\s*[)）\]]\s*$", name)
    return found[1] if found and not re.search("log|ln|对数", found[1], re.IGNORECASE) else ""


def _no_dose(df, x: str, ys: list[str], group: str | None) -> str:
    """Why no dose above zero is left. Those that the table has were left out for what is missing beside them."""
    dosed = df[df[x] > 0]
    measured = int(dosed[ys].notna().any(axis=1).sum())
    if measured:
        return f"A dose-response plot needs at least one dose above zero, but the {measured} row(s) with such a dose and a response have no entry in {tag(group)}; {_MERGED}."
    if len(dosed):
        return f"A dose-response plot needs a response beside the doses above zero, and none of these {len(dosed)} row(s) has one."
    return "A dose-response plot needs at least one dose above zero."


def _dose(pen: Pen, df) -> None:
    import numpy as np

    from .plot import _jitter, spread

    ax, spec = pen.ax, pen.spec
    x, ys, group = spec["x"], spec["y"], spec["group"]
    stems = curve_names(ys, headings(df, x))
    table, curve = _long(df, x, ys, group, stems)
    sub = table.dropna(subset=[c for c in (x, "\0y", group) if c])
    unusable = df[x].isna() | df[ys].isna().all(axis=1) | (df[group].isna() if group else False)
    if unusable.any():
        pen.note(f"{int(unusable.sum())} row(s) without a dose, a response or a compound were left out")
    if (sub[x] < 0).any():
        raise PlotError("Doses must be zero or more. Log-transformed doses should be converted back first.")
    positive = np.unique(sub[x][sub[x] > 0].to_numpy(dtype=float))
    if not positive.size:
        raise PlotError(_no_dose(df, x, ys, group))
    refuse_mixed_units(df[~unusable], "dose")
    for note in dose_notes(df, spec):
        pen.note(note)
    unfit = bool(group) and spec["fit"] and one_dose_each(sub, x, group)
    if unfit:
        message = f"{tag(group)} has only one dose for each of its labels, so no curve can be fitted; put the compound in a column of its own, or choose no compound column if every row is the same compound"
        if sub[group].nunique() > MAX_GROUPS:
            raise PlotError(message + ".")
        pen.note(message)
    log, has_zero = spec["logx"], bool((sub[x] == 0).any())
    # A log axis has no zero, so untreated controls stand one step left of the lowest dose.
    step = max(2.0, min(10.0, float(np.median(positive[1:] / positive[:-1])))) if positive.size > 1 else 3.0
    zero = positive[0] / step if log else 0.0
    parts, unit = _split(sub, group or curve), _unit(spec["xlabel"] or x)
    measured = ys[0] if len(ys) == 1 else (stems[0] if not curve else "") or pen.say("Response", "反应")
    colors = pen.colors([name or measured for name, _ in parts])
    curves, drops, entries = [], [], []
    for i, (name, part) in enumerate(parts):
        dose, resp = part[x].to_numpy(dtype=float), part["\0y"].to_numpy(dtype=float)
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
        fit = biostats.fit_logistic4(dose, resp) if spec["fit"] else None
        who, short, limits = f" of {name}" if name else "", "", ""
        if fit:
            word = "EC50" if fit["hill"] > 0 else "IC50"
            grid = np.logspace(math.log10(positive[0]), math.log10(positive[-1]), 240) if log else np.linspace(dose.min(), dose.max(), 240)
            ax.plot(grid, biostats.logistic4(grid, fit["bottom"], fit["top"], fit["log_ec50"], fit["hill"]), color=colors[i], linewidth=pen.lw or 1.8, linestyle=pen.dash(i), zorder=2)
            trusted = fit["determined"] and fit["inside"]
            if trusted:
                ec50, low, high = (number(fit[k], zeros=True) for k in ("ec50", "ec50_low", "ec50_high"))
                short, limits = f"{word} {ec50}{unit and ' ' + unit}", pen.say(f" ({low} to {high})", f"（{low} 至 {high}）")
                drops.append((fit["ec50"], (fit["bottom"] + fit["top"]) / 2, colors[i]))
            elif not fit["determined"]:
                pen.note(f"the data do not determine the {word}{who}: the curve needs doses that reach both plateaus")
            else:
                pen.note(f"the fitted {word}{who} ({number(fit['ec50'])}) lies outside the tested doses, so it is not marked")
            curves.append({"name": str(name or measured), "word": word, "trusted": trusted, **{k: finite(fit[k]) for k in ("ec50", "ec50_low", "ec50_high", "hill", "bottom", "top", "r2")}, "n": fit["n"]})
        elif spec["fit"] and not unfit:
            pen.note(f"no curve was fitted{' to ' + str(name) if name else ''}: a four-parameter fit needs at least four doses and five varying values")
        if name or short:
            handle = ax.plot([], [], color=colors[i], marker=marker, markersize=5, linewidth=1.8 if fit else 0, linestyle=pen.dash(i))[0]
            entries.append((handle, str(name or ""), short, limits))
    if spec["logy"]:
        ax.set_yscale("log")
    ax.set_xlabel(spec["xlabel"] or x)
    ax.set_ylabel(spec["ylabel"] or measured)
    ticks, names = _dose_axis(ax, positive, zero if has_zero else None) if log else ([], [])
    floor, ceiling = ax.get_ylim()
    for ec50, half, color in drops:
        ax.plot([ec50, ec50], [floor, half], color=color, linewidth=1.0, linestyle=":", zorder=1)
    ax.set_ylim(floor, ceiling)
    pen.settle()
    if ticks:
        pen.thin_ticks(ticks, names)
    if entries:
        _dose_legend(pen, entries, group)
    pen.check_height()
    pen.info["analysis"] = {"kind": "dose", "curves": curves, "unit": unit, "replicates": spec["points"]}


def _dose_legend(pen: Pen, entries: list[tuple], group: str | None) -> None:
    """Names with their EC50, as much of it as fits: a legend must not cover the curves.

    The limits go first when space is short, since the caption and the statistics panel repeat them.
    """
    ax = pen.ax
    handles, names = [e[0] for e in entries], [e[1] for e in entries]
    short = pen.shorten(names, 0.45 * pen.across, pen.fs - 1)

    def labels(names: list[str], *, limits: bool) -> list[str]:
        return [f"{name}{pen.say(', ', '，') if name and e[2] else ''}{e[2]}{e[3] if limits else ''}" for name, e in zip(names, entries, strict=True)]

    room = Room(pen)
    for text in (labels(names, limits=True), labels(short, limits=True)):
        if legend_inside(pen, room, handles, text, group):
            return
    before = ax.get_position()
    legend = legend_below(pen, handles, labels(short, limits=True), group)
    if ax.get_position().height > 0.5 and pen.width([legend]) <= pen.across - 24:
        return
    legend.remove()
    ax.set_position(before)
    pen.settle()
    if not legend_inside(pen, Room(pen), handles, labels(short, limits=False), group):
        legend_below(pen, handles, labels(short, limits=False), group)


def dose_text(dose: float, powers: bool) -> str:
    """A dose as an axis writes it: plain, or as a power of ten with whatever stands in front of it."""
    if not powers:
        return f"{dose:.0f}" if dose >= 1000 or dose == round(dose) else f"{dose:.4g}"
    power = math.floor(math.log10(dose) + 1e-9)
    times = f"{dose / 10.0**power:.3g}"
    return f"$10^{{{power}}}$" if times == "1" else rf"${times}\times10^{{{power}}}$"


def _dose_axis(ax, positive, zero: float | None) -> tuple[list[float], list[str]]:
    """A log dose axis with the zero dose set apart by a break. Returns its ticks and their labels."""
    from matplotlib.ticker import FixedLocator, NullFormatter

    low, high = math.log10(positive[0]), math.log10(positive[-1])
    decades = [10.0**k for k in range(math.ceil(low - 1e-9), math.floor(high + 1e-9) + 1)]
    ticks = decades if len(decades) >= 3 else [float(v) for v in positive]
    ticks = ticks[:: math.ceil(len(ticks) / 9)]
    pad = 10 ** max(0.08, (high - low) * 0.05)
    ax.set_xscale("log")
    ax.set_xlim((zero or positive[0]) / pad, positive[-1] * pad)
    powers = not all(1e-4 <= t < 1e6 for t in ticks)
    ticks, names = ([zero] if zero else []) + ticks, (["0"] if zero else []) + [dose_text(t, powers) for t in ticks]
    ax.set_xticks(ticks, names)
    ax.xaxis.set_minor_formatter(NullFormatter())
    if zero:
        ax.xaxis.set_minor_locator(FixedLocator([]))
        gap = math.sqrt(zero * positive[0])
        for shift in (-2.2, 2.2):
            ax.annotate("/", xy=(gap, 0), xycoords=("data", "axes fraction"), xytext=(shift, 0), textcoords="offset points", ha="center", va="center", fontsize=10, color=ax.spines["bottom"].get_edgecolor(), annotation_clip=False)
    return ticks, names
