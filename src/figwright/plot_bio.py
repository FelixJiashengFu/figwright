"""Survival, dose-response and forest plots.

The chart kinds a clinical or pharmacology paper needs on top of the general
ones in :mod:`figwright.plot`, which calls :func:`resolve` to match a spec to
the table, :func:`draw` (in :mod:`figwright.plot_bio_draw`) to put it on the axes
and :func:`caption` for the methods sentence.
"""

from __future__ import annotations

from typing import Any

from .biostats import fixed, number, p_text
from .plot_bio_columns import survival_columns, tag
from .plot_bio_draw import draw
from .plot_bio_time import other_time
from .plot_effect_columns import dose_columns
from .plot_filters import PlotError
from .plot_forest_columns import forest_columns, is_ratio

__all__ = ["ALIASES", "KINDS", "caption", "draw", "resolve"]

KINDS = ("survival", "dose", "forest")
ALIASES = {
    "kaplan-meier": "survival", "kaplan_meier": "survival", "km": "survival",
    "dose-response": "dose", "dose_response": "dose", "ec50": "dose", "ic50": "dose", "meta": "forest",
}


# ---------------------------------------------------------------------------- the spec
def _switch(spec: dict, key: str, default: bool = True) -> bool:
    """An on/off setting that may arrive as text or as a number from a script or a model."""
    value = spec.get(key)
    if value is None or value == "":
        return default
    word = str(value).strip().lower()
    if word in ("true", "1", "1.0", "yes", "on"):
        return True
    if word in ("false", "0", "0.0", "no", "off", "none"):
        return False
    raise PlotError(f"'{key}' must be true or false.")


def resolve(kind: str, spec: dict, df, chosen: tuple, numeric: list[str]) -> tuple:
    """Fit a spec to the table: ``(x, y, group, options)``. ``chosen`` holds the columns it named.

    ``options["guessed"]`` holds the parts nobody chose. A part guessed for an earlier drawing
    of the same chart is open again, so it follows what the user has chosen since.
    """
    x, ys, group = chosen
    before = spec.get("guessed") if isinstance(spec.get("guessed"), dict) else {}
    wanted = spec.get("event_value") if kind == "survival" and spec.get("event_value") != "" else None
    open_x = not x or before.get("x") == x
    open_y = not ys or before.get("y") == ys
    open_group = (group is None and "group" not in spec) or ("group" in before and before["group"] == group)
    # A chosen event value belongs to the event column it was chosen for.
    x, ys, group = None if open_x else x, [] if open_y and wanted is None else ys, None if open_group else group
    named = [c for c in (x, *ys, group) if c]
    twice = next((c for c in named if named.count(c) > 1), None)
    if twice:
        raise PlotError(f"{tag(twice)} is chosen for two different parts of this chart. Choose another column for one of them.")
    options: dict[str, Any] = {"error": None, "stats": False, "fit": False, "logx": False, "logy": False, "points": _switch(spec, "points")}
    error = str(spec.get("error") or "none").strip().lower()
    guessed: dict[str, Any] = {}
    if kind == "survival":
        x, y, group, found = survival_columns(df, x, ys, group, open_group, numeric, wanted)
        ys = [y]
        found["time_rest"] = other_time(df, x, y, group, found["coding"], numeric)
        no_band = "error" in spec and error in ("none", "false", "0", "no", "off")
        options.update(found, stats=_switch(spec, "stats"), at_risk=_switch(spec, "at_risk"), error=None if no_band else "ci95")
    elif kind == "dose":
        x, ys, group = dose_columns(df, x, ys, group, open_group, numeric)
        options.update(fit=_switch(spec, "fit"), logx=_switch(spec, "logx"), logy=_switch(spec, "logy", False), error=error if error in ("sd", "sem", "ci95") else None)
    else:
        x, ys = forest_columns(df, x, ys, numeric, [c for c in df.columns if c not in numeric])
        # The scale goes with the estimate: it is read off the column name until the user sets it.
        options.update(fit=_switch(spec, "fit", False), logx=is_ratio(ys[0]))
        if spec.get("logx") is None or before.get("logx") == spec["logx"]:
            guessed["logx"] = options["logx"]
        else:
            options["logx"] = _switch(spec, "logx")
    guessed |= {key: value for key, value, is_open in (("x", x, open_x), ("y", ys, open_y), ("group", group, open_group)) if is_open}
    return x, ys, group, {**options, "guessed": guessed}


# ---------------------------------------------------------------------------- captions
def caption(info: dict, lang: str = "en") -> list[str]:
    """Methods sentences for the analysis actually drawn."""
    out, zh = info.get("analysis") or {}, lang == "zh"
    writer = {"survival": _survival, "dose": _dose, "forest": _forest}.get(out.get("kind"))
    return writer(out, zh) if writer else []


def _between(low: str, high: str, zh: bool, level: float = 95) -> str:
    return f"{level:g}% CI {low} {'至' if zh else 'to'} {high}"


def _survival(out: dict, zh: bool) -> list[str]:
    band, ticks = "", ""  # only what is in the picture
    if out["band"]:
        band = "，阴影为 log-log 法 95% 置信区间" if zh else " with log-log 95% confidence bands"
    if out["marks"]:
        ticks = "，竖线为删失" if zh else "; tick marks show censored observations"
    parts = [f"Kaplan–Meier 生存曲线{band}{ticks}。" if zh else f"Kaplan–Meier estimates{band}{ticks}."]
    time, event, states = ([" ".join(str(v).split()) for v in names] for names in (out["time"], [out["event"]], out["event_values"]))
    if zh:
        parts.append(f"随访时间取自{'、'.join(f'「{c}」' for c in time)}" + (f"，「{event[0]}」中的 {'、'.join(states)} 计为事件。" if states else f"，「{event[0]}」中没有事件。"))
    else:
        parts.append(f"Time is {' and '.join(time)}; " + (f"the event is {event[0]} = {' or '.join(states)}." if states else f"{event[0]} holds no event."))
    reach = "未达到" if zh else "not reached"
    rows = []
    for g in out["groups"]:
        median = reach if g["median"] is None else number(g["median"])
        limits = "" if g["low"] is None else _between(number(g["low"]), reach if g["high"] is None else number(g["high"]), zh)
        rows.append(f"{g['name']} {median}" + (f"（{limits}）" if zh and limits else f" ({limits})" if limits else ""))
    parts.append(f"中位时间：{'；'.join(rows)}。" if zh else f"Median: {'; '.join(rows)}.")
    test, hr = out["logrank"], out["hr"]
    if test:
        numbers = f"χ² = {test['chi2']:.2f}", p_text(test["p"])
        parts.append(f"Log-rank 检验：{numbers[0]}，自由度 {test['df']}，{numbers[1]}。" if zh else f"Log-rank test: {numbers[0]}, {test['df']} df, {numbers[1]}.")
    if hr:
        ratio, low, high = (fixed(hr[key], hr["decimals"]) for key in ("hr", "low", "high"))
        parts.append(f"Cox 模型（Efron 法处理结点）：{hr['of']} 相对 {hr['to']} 的风险比为 {ratio}（{_between(low, high, zh)}）。" if zh
                     else f"Cox model (Efron ties): hazard ratio of {hr['of']} to {hr['to']} {ratio} ({_between(low, high, zh)}).")
    return parts


def _dose(out: dict, zh: bool) -> list[str]:
    parts = []
    if not out["replicates"]:
        parts.append("各点为均值。" if zh else "Points are means.")
    if not out["curves"]:
        return parts
    parts.append("曲线为四参数 logistic 最小二乘拟合。" if zh else "Curves are least-squares four-parameter logistic fits.")
    rows = []
    for c in out["curves"]:
        if c["trusted"]:
            middle, low, high = (number(c[key], zeros=True) for key in ("ec50", "ec50_low", "ec50_high"))
            unit = f" {out['unit']}" if out["unit"] else ""
            limits = _between(low, high, zh)
            rows.append(f"{c['name']} {c['word']} = {middle}{unit}（{limits}），Hill 斜率 {c['hill']:.2f}，n = {c['n']}" if zh
                        else f"{c['name']} {c['word']} = {middle}{unit} ({limits}), Hill slope {c['hill']:.2f}, n = {c['n']}")
    if rows:
        parts.append("；".join(rows) + "。" if zh else "; ".join(rows) + ".")
    return parts


def _forest(out: dict, zh: bool) -> list[str]:
    level, pooled = out["level"], out["pooled"]
    parts = [f"方块为各研究估计值，横线为 {level:g}% CI，方块面积随权重增大。" if zh else f"Squares are study estimates and lines {level:g}% CIs; larger squares carry more weight."]
    if pooled:
        middle, low, high = (fixed(pooled[key], out["decimals"]) for key in ("effect", "low", "high"))
        scale = ("对数尺度" if zh else "the log scale") if out["ratio"] else ("原始尺度" if zh else "the original scale")
        spread = f"I² = {pooled['i2']:.0f}%", f"τ² = {number(pooled['tau2'])}"
        parts.append(f"菱形为随机效应合并值（DerSimonian–Laird 法，在{scale}上合并 {out['k']} 项研究）：{middle}（{_between(low, high, zh, level)}，{p_text(pooled['p'])}）；{spread[0]}，{spread[1]}。" if zh
                     else f"The diamond is the random-effects estimate (DerSimonian–Laird, {out['k']} studies pooled on {scale}): {middle} ({_between(low, high, zh, level)}, {p_text(pooled['p'])}); {spread[0]}, {spread[1]}.")
    return parts
