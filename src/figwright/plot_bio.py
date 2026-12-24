"""Survival, dose-response and forest plots.

The chart kinds a clinical or pharmacology paper needs on top of the general
ones in :mod:`figwright.plot`, which calls :func:`resolve` to match a spec to
the table, :func:`draw` (in :mod:`figwright.plot_bio_draw`) to put it on the axes
and :func:`caption` for the methods sentence.
"""

from __future__ import annotations

import re
from typing import Any

from .biostats import p_text
from .plot_bio_draw import draw, event_flags, number

__all__ = ["ALIASES", "KINDS", "WORDS", "asked", "caption", "carry", "draw", "edits", "resolve"]

KINDS = ("survival", "dose", "forest")
ALIASES = {
    "kaplan-meier": "survival", "kaplan_meier": "survival", "km": "survival",
    "dose-response": "dose", "dose_response": "dose", "ec50": "dose", "ic50": "dose", "meta": "forest",
}
WORDS = [
    ("survival", ("survival", "kaplan", "log-rank", "logrank", "生存", "无进展", "删失")),
    ("dose", ("dose-response", "dose response", "ec50", "ic50", "剂量反应", "剂量效应", "量效")),
    ("forest", ("forest plot", "meta-analysis", "meta analysis", "森林图", "荟萃", "meta 分析", "meta分析")),
]
_RATIO = {"rr", "or", "hr", "irr", "ratio", "比值比", "风险比", "危险比", "相对危险度"}


# ------------------------------------------------------------------ matching columns
def _hint(names: list[str], words: str) -> str | None:
    """The first column whose name holds one of ``words`` (a regular expression)."""
    return next((c for c in names if re.search(words, c, re.IGNORECASE)), None)


def _small_group(df, names: list[str], used: list) -> str | None:
    """A text column that splits the rows into a few groups, for when the spec names none."""
    return next((c for c in names if c not in used and 2 <= df[c].nunique() <= 8 and df[c].nunique() < len(df) / 2), None)


def resolve(kind: str, spec: dict, df, chosen: tuple, numeric: list[str]) -> tuple:
    """Fit a spec to the table: ``(x, y, group, options)``. ``chosen`` holds the columns it named."""
    from .plot import PlotError

    x, ys, group = chosen
    cols = list(df.columns)
    text = [c for c in cols if c not in numeric]
    options: dict[str, Any] = {"error": None, "stats": False, "fit": False, "logx": False, "logy": False}
    if kind == "survival":
        event = str(spec.get("event_value") if spec.get("event_value") is not None else "").strip() or None
        y = next((c for c in ys if event or event_flags(df[c])), None)
        if y is None:
            coded = [c for c in cols if c not in (x, group) and event_flags(df[c])]
            y = _hint(coded, "event|status|dead|death|cens|relapse|progress|事件|状态|结局|死亡|删失") or (coded[0] if coded else None)
            event = None
        if x not in numeric or x == y:
            rest = [c for c in numeric if c != y]
            x = _hint(rest, "time|month|week|day|year|follow|surv|时间|随访|月|周|天|年") or (rest[0] if rest else None)
        if not x or not y:
            raise PlotError("A survival plot needs a follow-up time column and an event column (1 = event, 0 = censored).")
        if event and event not in {f"{v:g}" if isinstance(v, float) else str(v).strip() for v in df[y].dropna()}:
            raise PlotError(f"'{event}' does not occur in the event column '{y}'.")
        if "group" not in spec:
            group = _small_group(df, text, [x, y])
        options.update(stats=spec.get("stats") is not False, at_risk=spec.get("at_risk") is not False, event_value=event,
                       error=None if ("error" in spec and not spec["error"]) or spec.get("error") == "none" else "ci95")
        return x, [y], group, options
    if kind == "dose":
        if x not in numeric:
            x = _hint([c for c in numeric if c not in ys], "dose|conc|剂量|浓度") or next((c for c in numeric if c not in ys), None)
        rest = [c for c in numeric if c not in (x, group)]
        ys = [c for c in ys if c in rest][:1] or [_hint(rest, "resp|viab|inhib|activ|signal|percent|%|反应|活性|抑制|存活") or max(rest, key=lambda c: df[c].nunique(), default="")]
        if not x or not ys[0]:
            raise PlotError("A dose-response plot needs a numeric dose column and a numeric response column.")
        if "group" not in spec:
            group = _small_group(df, text, [x, *ys])
        error = str(spec.get("error") or "").lower()
        options.update(fit=spec.get("fit") is not False, logx=spec.get("logx") is not False, logy=bool(spec.get("logy")), error=error if error in ("sd", "sem", "ci95") else None)
        return x, ys, group, options
    ys = [c for c in ys if c in numeric]
    if len(ys) < 3:
        rest = [c for c in numeric if c not in ys]
        low = _hint(rest, r"low|lcl|\blo\b|_lo\b|lb\b|下限")
        high = _hint(rest, r"upp|high|ucl|\bhi\b|_hi\b|ub\b|上限")
        first = ys[0] if ys else next((c for c in rest if c not in (low, high)), None)
        ys = [c for c in (first, low, high) if c]
    if len(ys) < 3 or len(set(ys[:3])) < 3:
        raise PlotError("A forest plot needs three numeric columns: the estimate and its lower and upper 95% limits.")
    ys = ys[:3]
    x = x if x and x not in ys else (_hint(text, "study|trial|author|subgroup|研究|试验|亚组") or (text[0] if text else None))
    named = set(re.split(r"[^a-z\u4e00-\u9fff]+", ys[0].lower()))
    ratio = bool(named & _RATIO) if spec.get("logx") is None else bool(spec["logx"])
    options.update(fit=bool(spec.get("fit")), logx=ratio)
    return x, ys, group, options


def asked(kind: str, low: str, groups: list[str]) -> dict:
    """What a sentence says about one of these charts; :func:`resolve` finds the rest in the table."""
    out: dict[str, Any] = {"kind": kind, **edits(kind, low)}
    if groups:
        out["group"] = groups[0]
    if kind == "forest" and re.search("meta|pool|荟萃|合并|汇总|随机效应|random.effect", low):
        out["fit"] = True
    return out


def edits(kind: str | None, low: str) -> dict:
    """Parts of these charts that a sentence asks to show or hide."""
    out: dict[str, Any] = {}
    parts = {
        "survival": {"at_risk": "at.risk|risk table|风险表|风险人数|在险", "error": "band|confidence|置信", "points": "censor|删失", "stats": "log.?rank|hazard|风险比|检验"},
        "dose": {"fit": "fit|curve|拟合"},
        "forest": {"fit": "pool|diamond|合并|汇总|菱形"},
    }
    for key, words in parts.get(kind or "", {}).items():
        hidden = re.search(rf"(?:no|without|remove|hide|去掉|不要|取消|隐藏|删除).{{0,10}}(?:{words})", low)
        if hidden or re.search(words, low):
            out[key] = (None if hidden else "ci95") if key == "error" else not hidden
    return out


def carry(current: dict, fresh: dict) -> dict:
    """Move to or from one of these charts: keep the look, read the columns anew."""
    look = ("theme", "palette", "font_size", "line_width", "marker_size", "grid", "line_style", "width", "height", "filters", "title")
    return {k: current[k] for k in look if k in current} | {k: v for k, v in fresh.items() if v not in (None, "", [])}


# --------------------------------------------------------------------------- captions
def caption(info: dict, lang: str = "en") -> list[str]:
    """Methods sentences for the analysis actually drawn."""
    out, zh = info.get("analysis") or {}, lang == "zh"
    spec = info.get("spec") or {}
    parts: list[str] = []
    if out.get("kind") == "survival":
        band = (("，阴影为 log-log 法 95% 置信区间" if zh else " with log-log 95% confidence bands") if spec.get("error") else "")
        ticks = (("，竖线为删失" if zh else "; tick marks show censored observations") if spec.get("points") else "")
        parts.append(f"Kaplan–Meier 生存曲线{band}{ticks}。" if zh else f"Kaplan–Meier estimates{band}{ticks}.")
        rows = []
        for g in out["groups"]:
            reach = "未达到" if zh else "not reached"
            med = reach if g["median"] is None else number(g["median"])
            ci = "" if g["low"] is None else f"{number(g['low'])} {'至' if zh else 'to'} {reach if g['high'] is None else number(g['high'])}"
            rows.append(f"{g['name']} {med}（95% CI {ci}）" if zh and ci else f"{g['name']} {med} (95% CI {ci})" if ci else f"{g['name']} {med}")
        parts.append(f"中位时间：{'；'.join(rows)}。" if zh else f"Median: {'; '.join(rows)}.")
        test, hr = out.get("logrank"), out.get("hr")
        if test:
            parts.append(f"Log-rank 检验：χ² = {test['chi2']:.2f}，自由度 {test['df']}，{p_text(test['p'])}。" if zh else f"Log-rank test: χ² = {test['chi2']:.2f}, {test['df']} df, {p_text(test['p'])}.")
        if hr:
            num = f"{hr['hr']:.2f}", f"{hr['low']:.2f}", f"{hr['high']:.2f}"
            parts.append(f"Cox 模型（Efron 法处理结点）：{hr['of']} 相对 {hr['to']} 的风险比为 {num[0]}（95% CI {num[1]} 至 {num[2]}）。" if zh
                         else f"Cox model (Efron ties): hazard ratio of {hr['of']} to {hr['to']} {num[0]} (95% CI {num[1]} to {num[2]}).")
    elif out.get("kind") == "dose" and out["curves"]:
        parts.append("曲线为四参数 logistic 最小二乘拟合。" if zh else "Curves are least-squares four-parameter logistic fits.")
        rows = [f"{c['name']} {c['word']} = {number(c['ec50'])} (95% CI {number(c['ec50_low'])} {'至' if zh else 'to'} {number(c['ec50_high'])}), Hill {'斜率' if zh else 'slope'} {c['hill']:.2f}, n = {c['n']}" for c in out["curves"] if c["trusted"]]
        if rows:
            parts.append("；".join(rows) + "。" if zh else "; ".join(rows) + ".")
    elif out.get("kind") == "forest":
        parts.append("方块为各研究估计值，横线为 95% CI，方块面积随权重增大。" if zh else "Squares are study estimates and lines 95% CIs; larger squares carry more weight.")
        p = out.get("pooled")
        if p:
            parts.append(f"菱形为随机效应合并值（DerSimonian–Laird 法，{out['k']} 项研究）：{p['effect']:.2f}（95% CI {p['low']:.2f} 至 {p['high']:.2f}，{p_text(p['p'])}）；I² = {p['i2']:.0f}%，τ² = {number(p['tau2'])}。" if zh
                         else f"The diamond is the random-effects estimate (DerSimonian–Laird, {out['k']} studies): {p['effect']:.2f} (95% CI {p['low']:.2f} to {p['high']:.2f}, {p_text(p['p'])}); I² = {p['i2']:.0f}%, τ² = {number(p['tau2'])}.")
    return parts
