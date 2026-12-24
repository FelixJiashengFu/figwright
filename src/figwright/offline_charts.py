"""Choosing and changing a chart from a sentence, with text rules instead of a model.

:mod:`figwright.offline_sentence` separates titles, quotes and column names from
the request, so only the request itself is matched here. A chart that exists
changes its kind only when a chart is asked for: "make the curve thicker" is not
a line chart, and "Cell survival" on an axis is not a survival curve.
"""

from __future__ import annotations

import re
from typing import Any

from .offline_filters import parse_filters
from .offline_kinds import AMOUNT, BIO, FLAT, TOPICS, TREND_LINE, kind_of, number_columns, word
from .offline_sentence import AXIS, LINEAR, LOG, MARK, Request, has, read, refused

_USES = {
    "stats": ("bar", "box", "violin", "survival"),
    "error": ("bar", "line", "dose"),
    "fit": ("scatter", "dose", "forest"),
    "points": ("bar", "box", "violin", "line", "dose"),
    "logx": ("scatter", "line", "hist", "dose", "forest"),
    "logy": ("scatter", "line", "bar", "box", "violin", "hist", "dose"),
}
_STATS = (
    r"t[- ]?test|t\s*检验|anova|方差分析|significan|statistic|显著|p ?值|p-?value|mann|wilcoxon|kruskal|tukey|检验|组间比较|两两比较|统计"
    r"|post[- ]?hoc|星号|星标|brackets?|compare (?:the )?groups?|group comparison"
)
_POINTS = r"(?:data\s*|individual\s*)?(?:points?|dots?)(?![a-z])|散点|数据点"
_ERROR_BAR = r"error\s*-?\s*bars?|误差"
_ERRORS = {
    "sd": word(r"sd|s\.d\.|standard deviations?") + "|标准差",
    "ci95": r"ci\s?95|95\s*%?\s*(?:ci|置信)|置信区间|confidence\s+(?:interval|limit)s?",
    "sem": word(r"sem|s\.e\.m\.|standard errors?") + "|标准误",
}


# ---------------------------------------------------------------- which columns
def _roles(req: Request, kind: str) -> tuple[dict[str, Any], list[str]]:
    """Columns the sentence puts somewhere (x, y, group), and those it only mentions."""
    roles: dict[str, Any] = {}
    listed = rf"{MARK}(?:\s*(?:[,，、]|和|与|and)\s*{MARK})*"
    by_colour = r"(?:分色|着色|上色|染色)|(?<![a-z])(?:colou?r(?:ed)?|hue)(?![a-z])"
    group = "x" if kind in FLAT else "group"
    over = {"line": "(?:over|against)", "scatter": "against"}.get(kind, "(?!)")
    text = req.said
    for role, pattern in (
        *((a, rf"(?:{AXIS[a]})\s*(?:的?列)?\s*(?:用|是|为|选|取|设为|改成|改为|换成|改用|换用|显示|[:：=]|(?:to|is|as|shows?|with|use|from)(?![a-z]))?\s*(?:the\s+)?(?P<c>{listed})") for a in "xy"),
        *((a, rf"(?:(?:用|以|把|将|拿)\s*)?(?P<c>{listed})\s*(?:列)?\s*(?:作为?|做|当作?|放[在到]|来?画)\s*(?:{AXIS[a]})") for a in "xy"),
        *((a, rf"(?P<c>{listed})\s+(?:on|as|for|to)\s+(?:the\s+)?(?:{AXIS[a]}|{a}(?![a-z]))") for a in "xy"),
        ("group", rf"(?:{by_colour}|颜色)\s*(?:by|with|=|:|：|用|按|为)?\s*(?:the\s+)?(?P<c>{MARK})"),
        ("group", rf"(?:按照?|以|用|根据)\s*(?P<c>{MARK})\s*(?:来|进行)?\s*(?:{by_colour})"),
        (group, rf"(?<![a-z])(?:group(?:ed|ing)?|split|stratif\w+|separated?)\s*(?:by|=|:|on|with)?\s*(?:the\s+)?(?P<c>{MARK})"),
        (group, rf"(?:按照?|以|用|根据)\s*(?P<c>{MARK})\s*(?:来|进行)?\s*(?:分组|分层|分开|区分|拆分|分类)"),
        (group, rf"(?:分组|分层)\s*(?:用|按|为|是|改成|改为|设为|换成|[:：=])\s*(?P<c>{MARK})"),
        ("group", rf"(?P<c>{MARK})\s+as\s+(?:the\s+)?group"),
        ("off", rf"(?:去掉|不要|删除|移除|隐藏|(?<![a-z])(?:remove|drop|hide|without))\s*(?:the\s+)?(?P<c>{MARK})"),
        ("x", rf"(?:(?<![a-z]){over}\s+(?:the\s+)?|随着?\s*)(?P<c>{MARK})" if kind in ("line", "scatter") else "(?P<c>(?!))"),
    ):
        m = has(pattern, text)
        if m and role not in roles:
            named = req.columns(m.group("c"))
            roles[role] = named if role in ("y", "off") else named[0]
            text = f"{text[:m.start()]}\n{text[m.end():]}"
    return roles, req.columns(text)


def _columns(kind: str, req: Request, columns: list[dict], current: dict, skip: str | None) -> dict[str, Any]:
    """The x, y and group columns the sentence names for this kind of chart."""
    roles, mentioned = _roles(req, kind)
    numbers = number_columns(columns)
    unique = {c["name"]: int(c.get("unique") or 0) for c in columns}
    off = roles.pop("off", [])
    out = dict(roles)
    num = [c for c in mentioned if c in numbers and c != skip]
    cat = [c for c in mentioned if c not in numbers and c != skip]
    if kind in FLAT:
        if cat and "x" not in roles:
            out["x"] = cat.pop(0)
        if cat and "group" not in roles and kind != "pie":
            out["group"] = cat[0]
        if num:
            out.setdefault("y", num[:6] if kind == "bar" else num[:1])
    elif kind in ("line", "heatmap"):
        if cat:
            across = out.get("x") or current.get("x")
            out.setdefault("group" if kind == "line" and across in numbers else "x", cat[0])
        if num:
            out.setdefault("y", [c for c in num if c != out.get("x")][:40 if kind == "heatmap" else 6])
    elif kind == "scatter":
        if len(num) > 1 and "x" not in out and "y" not in out:
            out["x"], out["y"] = num[0], num[1:2]
        elif num and num[0] != (out.get("x") or current.get("x")):
            out.setdefault("y", num[:1])
        if cat:
            out.setdefault("group", cat[0])
    elif kind == "hist":
        if num or out.get("y"):
            out.setdefault("x", (num or out["y"])[0])
        out.pop("y", None)
        if cat:
            out.setdefault("group", cat[0])
    elif kind == "forest":
        if num:
            out.setdefault("y", num[:3] if len(num) > 2 else num[:1])
        if cat:
            out.setdefault("x", cat[0])
    elif kind in BIO:
        for c in num:
            if has(AMOUNT, c) if kind == "dose" else unique.get(c) != 2:
                out.setdefault("x", c)
            else:
                out.setdefault("y", [c])
        if cat:
            out.setdefault("group", cat[0])
    if off and current:
        left = [c for c in current.get("y") or [] if c not in off]
        if left and left != current.get("y"):
            out.setdefault("y", left)
    if current.get("group") and (current["group"] in off or any(refused(r"group(?:ing)?(?![a-z])|分组|分层", c) and not has(MARK, c) for c in req.clauses)):
        out.setdefault("group", None)
    return out


# --------------------------------------------------------------- which settings
def _scales(kind: str, clauses: list[str]) -> dict[str, bool]:
    out: dict[str, bool] = {}
    for clause in clauses:
        straight = has(LINEAR, clause)
        log = has(LOG, clause)
        if not straight and not (log and refused(LOG, clause)) and not (log and has(r"对数|arithmic|scale|ax[ie]s|transform|坐标|轴|刻度|(?<![a-z])[xy](?![a-z])|log[\s-]+log|^\s*log\s*$", clause)):
            continue
        axes = [f"log{a}" for a in "xy" if has(rf"{AXIS[a]}|(?<![a-z]){a}(?![a-z])", clause)]
        if has(rf"(?:剂量|浓度|dose|concentration|{MARK})\s*(?:axis|轴)", clause) and kind == "dose":
            axes = axes or ["logx"]
        on = not straight and not refused(LOG, clause)
        if has(r"log[\s-]+log|双对数|两个?轴|(?<![a-z])both(?![a-z])", clause) or (not axes and not on):
            axes = ["logx", "logy"]
        for key in axes or ["logx" if kind in ("dose", "forest") else "logy"]:
            out[key] = on
    return out


def _error(req: Request, now: str | None) -> tuple[bool, str | None]:
    """``(asked for, error bars)``: a type that is named, or the one already drawn, or SEM as everywhere else."""
    for name, words in _ERRORS.items():
        if any(has(words, c) and not refused(words, c) for c in req.clauses):
            return True, name
    shown = req.wants("|".join([_ERROR_BAR, *_ERRORS.values()]))
    return shown is not None, (now or "sem") if shown else None


def _look(req: Request, current: dict) -> dict[str, Any]:
    """Colours and sizes."""
    out: dict[str, Any] = {}
    said = req.said
    if has(r"色盲|colou?r-?blind|okabe", said):
        out["palette"] = "okabe"
    elif has("viridis", said):
        out["palette"] = "viridis"
    elif has(r"灰度|黑白|gr[ae]y-?scale|" + word("mono(?:chrome)?|black and white"), said):
        out["palette"] = "mono"
    size = r"(\d+(?:\.\d+)?)\s*(mm|毫米|cm|厘米|in(?:ch(?:es)?)?|英寸)"
    inches = {"m": 25.4, "毫": 25.4, "c": 2.54, "厘": 2.54}
    for key, words in (("width", r"宽度?|width|wide"), ("height", r"高度?|height|high|tall")):
        m = has(rf"(?:{words})[^\d,，]{{0,12}}{size}", said) or has(rf"{size}\s*(?:{words})", said)
        if m:
            out[key] = round(float(m.group(1)) / inches.get(m.group(2)[0].lower(), 1.0), 3)
    font = r"字[体号]?(?:大小)?|(?<![a-z])(?:text|fonts?|letter(?:s|ing)|labels?)(?![a-z])(?:\s*size)?"
    if m := has(r"(?:字号|字体大小|font\s*size)[^\d,，]{0,6}(\d+(?:\.\d+)?)", said):
        out["font_size"] = float(m.group(1))
    elif has(rf"(?:{font}).{{0,8}}?(?:大|bigger|larger)|(?:bigger|larger|enlarge)\s+(?:the\s+)?(?:axis\s+)?(?:{font})", said):
        out["font_size"] = round((current.get("font_size") or 10) * 1.15, 1)
    elif has(rf"(?:{font}).{{0,8}}?(?:小|smaller)|smaller\s+(?:the\s+)?(?:axis\s+)?(?:{font})", said):
        out["font_size"] = round((current.get("font_size") or 10) / 1.15, 1)
    if m := has(r"(?:线宽|line\s*-?width)[^\d,，]{0,6}(\d+(?:\.\d+)?)", said):
        out["line_width"] = float(m.group(1))
    elif has(r"[线柱].{0,4}粗|加粗|thicker|bolder", said):
        out["line_width"] = round((current.get("line_width") or 1.8) * 1.4, 2)
    elif has(r"[线柱].{0,4}细|thinner", said):
        out["line_width"] = round((current.get("line_width") or 1.8) / 1.4, 2)
    return out


def _settings(kind: str, req: Request, current: dict) -> dict[str, Any]:
    """What the sentence switches on or off, kept to what this kind of chart can draw."""
    out: dict[str, Any] = {}
    if kind == "survival":
        band = req.wants(rf"(?<![a-z])band|confidence|置信|阴影|{_ERROR_BAR}")
        if band is not None:
            out["error"] = "ci95" if band else None
        out["points"] = req.wants("censor|删失")
        out["stats"] = req.wants(rf"log[\s‐-―-]?rank|hazard|风险比|{_STATS}")
        out["at_risk"] = req.wants(r"(?:at|人数)[\s-]*risk|risk\s*table|风险(?:人数)?表|风险人数|在险")
    else:
        asked, error = _error(req, current.get("error"))
        if asked:
            out["error"] = error
        out["stats"] = req.wants(_STATS)
        out["points"] = req.wants(_POINTS, r"(?:(?<![a-z])(?:show|add|with|display|overlay)(?![a-z])|显示|加上?|添加|叠加|画出).{0,10}?")
        if has(r"non-?param|mann|wilcoxon|kruskal|非参数|秩和", req.said):
            out["test"], out["stats"] = "nonparametric", True
        elif has(r"t[- ]?test|t\s*检验|anova|方差分析|tukey", req.said) and out["stats"]:
            out["test"] = "parametric"
        out.update(_scales(kind, req.clauses))
    if kind == "dose":
        curve = r"(?<![a-z])(?:fit|curve)|拟合|曲线"
        out["fit"] = req.wants(curve, r"(?:(?<![a-z])(?:show|add|with|fit)(?![a-z])|显示|加上|添加|拟合).{0,8}?") if has(curve, req.said) else None
    elif kind == "forest":
        out["fit"] = req.wants(rf"pool|diamond|合并|汇总|菱形|随机效应|random[\s-]effect|{TOPICS['forest']}")
    elif kind == "scatter":
        out["fit"] = req.wants(rf"regress|回归|拟合|(?<![a-z])fit|{TREND_LINE}")
    params = _parameters(req.plain)
    if kind == "volcano":
        out.update({k: v for k, v in params.items() if k != "bins"})
    elif kind == "hist" and "bins" in params:
        out["bins"] = params["bins"]
    return {k: v for k, v in out.items() if (v is not None or k == "error") and (k not in _USES or kind in _USES[k] or kind == "survival")}


def _parameters(text: str) -> dict[str, Any]:
    """Volcano thresholds, the number of labelled points, and histogram bins."""
    params: dict[str, Any] = {}
    verb = r"(?:=|:|：|to|设为|改为|改成|为|是)?"
    m_fc = has(
        r"(?:(?<![a-z])(?:fc_threshold|fold[- ]?change|fc)(?![a-z])|\|?\s*log2?\s*fc\s*\|?|差异倍数|倍数)"
        r"(?:\s*(?:threshold|cutoff|cut-?off|阈值|界值))?\s*(?:>=|≥|>|=|:|：|to|at|of|设为|改为|改成|为|是)?\s*(\d+(?:\.\d+)?)", text)
    if m_fc and float(m_fc.group(1)) <= 20.0:
        params["fc_threshold"] = float(m_fc.group(1))
    m_p = has(
        r"(?:(?<![a-z])(?:p_threshold|p[- ]?val(?:ue)?|padj|p\.adj|fdr|q[- ]?val(?:ue)?|p)(?![a-z])|p\s*值|显著性)"
        r"(?:\s*(?:threshold|cutoff|cut-?off|阈值|界值))?\s*(?:<=|≤|<|=|:|：|to|at|of|设为|改为|改成|为|是)?\s*(\d+(?:\.\d+)?(?:e[+-]?\d+)?)", text)
    if m_p and 0.0 < float(m_p.group(1)) <= 1.0:
        params["p_threshold"] = float(m_p.group(1))
    if has(
        r"(?:no|hide|remove|without|clear|不要|不显示|隐藏|去掉|取消|关闭)\s*(?:point\s+|top\s+)?(?:labels?|annotations?|点?标签|点?标注|基因名)"
        r"(?!\s*(?:on\s+)?(?:x|y)\b)", text,
    ) and not has(r"(?:x|y|axis|横轴|纵轴)[- ]?(?:label|标签)", text):
        params["top_labels"] = 0
    elif m := has(TOP_LABELS, text):
        params["top_labels"] = min(40, int(next(g for g in m.groups() if g)))
    if has(
        r"(?:auto(?:matic)?|default|自动|默认)\s*(?:bins?|分箱(?:数)?)"
        rf"|(?:bins?|分箱(?:数)?)\s*{verb}\s*(?:auto(?:matic)?|自动|默认)", text,
    ):
        params["bins"] = 0
    elif m := has(rf"(?:bins?|bin\s*count|分箱数?|柱数)\s*{verb}\s*(\d+)", text) or has(r"(\d+)\s*(?:bins?|个?分箱|个?柱子?)", text):
        params["bins"] = min(200, int(m.group(1)))
    return params


TOP_LABELS = (
    r"(?:top_labels|top\s+labels?)\s*(?:=|:|：|to|设为|改为|改成|为|是)?\s*(\d+)"
    r"|(?:label|annotate|show)\s+(?:the\s+)?top\s+(\d+)"
    r"|\btop\s+(\d+)\s*(?:labels?|genes?|hits?|points?|annotations?)"
    r"|(?:label|annotate)\s+(\d+)\s+(?:genes?|hits?|points?)"
    r"|(?:标注|标记|显示)\s*前\s*(\d+)\s*(?:个|项)?"
    r"|前\s*(\d+)\s*个?\s*(?:标签|标注|基因|显著点|点)"
    r"|(?:标注数(?:量)?|标签数(?:量)?|标注点数)\s*(?:=|:|：|设为|改为|改成|为|是)?\s*(\d+)"
)


def _label_column(req: Request) -> str | None:
    """The column that names the points: "label by symbol", "用 symbol 作为标签"."""
    for pattern in (
        rf"(?<!axis\s)(?<![xy]\s)(?<![xy]-)(?<![a-z])labels?\s*(?:column|col)?\s*(?:by|with|from|using|as|to|=|:)?\s*({MARK})",
        rf"(?<![a-z])use\s+({MARK})\s+(?:as|for)\s+(?:the\s+)?(?:point\s+)?labels?(?![a-z])",
        rf"(?<!横轴)(?<!纵轴)(?:点?标签列?|点?标注列?)\s*(?:改成|改为|设为|换成|用|使用|为|是|:|：|=)\s*({MARK})",
        rf"(?:用|按|以)\s*({MARK})\s*(?:作为|做|当|来)?\s*(?:点?标签|点?标注|标记)",
    ):
        if m := has(pattern, req.said):
            return req.columns(m.group(1))[0]
    return None


# --------------------------------------------------------------- the two entries
def _new_spec(req: Request, columns: list[dict], kind: str | None) -> dict[str, Any]:
    """A chart for the table from scratch, with the columns that were named and sensible ones for the rest."""
    label = _label_column(req)
    if kind in BIO:
        # The table decides the rest, so nothing is filled in here.
        return {"kind": kind, **_columns(kind, req, columns, {}, label), **_settings(kind, req, {}), **req.labels}
    names = [c["name"] for c in columns]
    numeric = number_columns(columns)
    categorical = [n for n in names if n not in numeric]
    # A numeric column holding one repeated value is a label ("dose = 1 everywhere"),
    # not the thing measured, so it is the last choice when nothing was named.
    uniq = {c["name"]: int(c.get("unique") or 0) for c in columns}
    measured = sorted(numeric, key=lambda n: -uniq[n])
    varying = [c for c in measured if uniq[c] > 1] or measured
    lowmap = {n.lower(): n for n in names}
    change = next((lowmap[k] for k in ("log2fc", "log2foldchange", "logfc") if k in lowmap), None)
    p = next((lowmap[k] for k in ("padj", "p.adj", "fdr", "pvalue", "p_value", "p.value", "p") if k in lowmap), None)
    if kind is None and change and p:
        kind = "volcano"
    if kind is None:
        if categorical and numeric:
            first = next(c for c in columns if c["name"] == categorical[0])
            repeated = first.get("unique", 0) and first.get("rows", 0) and first["unique"] < first["rows"]
            kind = "box" if repeated else "bar"
        else:
            kind = "scatter" if len(numeric) >= 2 else "hist" if numeric else "bar"
    asked = _columns(kind, req, columns, {}, label)
    first_name = names[0] if names else None
    spec: dict[str, Any] = {"title": "", "kind": kind}
    x = asked.get("x")
    if kind == "volcano":
        p = p or (numeric[1] if len(numeric) > 1 else None)
        spec.update(x=x or change or (numeric[0] if numeric else None), y=asked.get("y") or ([p] if p else []), label=label or (categorical[0] if categorical else None))
    elif kind in FLAT:
        x = x or (categorical or [first_name])[0]
        ys = [c for c in varying if c != x]
        spec.update(x=x, y=ys[:6] if kind == "bar" else ys[:1])
    elif kind == "line":
        spec.update(x=x or first_name)
        spec["y"] = [c for c in varying if c != spec["x"]][:6]
    elif kind == "scatter":
        pool = varying if len(varying) > 1 else measured
        y = (asked.get("y") or [None])[0]
        x = x or next((c for c in pool if c != y), None)
        spec.update(x=x, y=[y] if y else [c for c in pool if c != x][:1])
        if categorical:
            spec["group"] = categorical[0]
    elif kind == "hist":
        spec.update(x=x or (varying or [None])[0], y=[])
    elif kind == "heatmap":
        spec.update(x=x or (categorical[0] if categorical else None), y=numeric)
    spec.update(asked | _settings(kind, req, {}) | req.labels)
    return spec


def plot_spec(prompt: str, columns: list[dict]) -> dict:
    """Choose a chart for a table. ``columns`` is ``[{"name", "type", "unique"}]``."""
    req = read(prompt, columns)
    return _new_spec(req, columns, kind_of(req, columns))


def _new_kind(current: dict, fresh: dict, req: Request, columns: list[dict], asked: dict) -> dict:
    """Another kind of chart for the same data: the columns stay where they still make sense."""
    kind, was = fresh["kind"], current.get("kind")
    if {kind, was} & set(BIO):
        # Keep the look; the columns mean something else in these charts.
        keep = ("theme", "palette", "font_size", "line_width", "marker_size", "grid", "line_style", "width", "height", "filters", "title")
        out = {k: current[k] for k in keep if k in current} | {k: v for k, v in fresh.items() if v not in (None, "", [])}
        if was == "dose" and kind in ("scatter", "line"):  # doses against responses, as before
            out.update({k: current.get(k) for k in ("x", "y", "group") if k not in asked})
        return out
    out = {**current, "kind": kind}
    if kind in FLAT and was in (*FLAT, "line") and current.get("y"):
        return out | asked
    drawn = [c for c in ([current.get("x")] if was == "hist" else current.get("y") or []) if c in number_columns(columns)]
    for key in ("x", "y", "group", "label"):
        if fresh.get(key) not in (None, "", []):
            out[key] = fresh[key]
    # The measurement on show stays on show unless another column was named.
    if drawn and not {"x", "y"} & set(asked):
        if kind == "hist":
            out["x"] = drawn[0]
        elif kind == "line" or kind in FLAT:
            out["y"] = [c for c in drawn if c != out["x"]][:6 if kind in ("line", "bar") else 1] or out["y"]
        elif kind == "scatter":
            pool = [out["x"], *(out["y"] or [])]
            out["x"], out["y"] = next((c for c in pool if c != drawn[0]), out["x"]), drawn[:1]
    return out


def plot_edit(prompt: str, columns: list[dict], current: dict | None = None, *, notes: list[str] | None = None) -> dict:
    """Change an existing chart from a sentence ("改成箱线图，加显著性", "no error bars, log scale").

    Without a current chart this is :func:`plot_spec`. With one, only what the
    sentence mentions changes; everything else is kept. ``notes`` collects what
    the person should be told, such as that nothing was understood.
    """
    notes = notes if notes is not None else []
    req = read(prompt, columns)
    kind = kind_of(req, columns, (current or {}).get("kind"))
    if current:
        kind = kind or current.get("kind")
        label = _label_column(req)
        asked = _columns(kind, req, columns, current, label)
        if kind != current.get("kind"):
            out = _new_kind(current, _new_spec(req, columns, kind), req, columns, asked)
        elif parse_filters(req.plain, columns, current)[0]:
            out = dict(current)  # a column named in a filter is not a new axis
        else:
            out = current | asked
        settings = _settings(kind, req, current)
        out.update(settings | _look(req, current))
        if isinstance(out.get("guessed"), dict):  # what the sentence names is no longer a guess
            out["guessed"] = {k: v for k, v in out["guessed"].items() if k not in asked and k not in settings}
        if label:
            out["label"] = label
        # A title written for one column would be wrong on another.
        for axis in ("x", "y"):
            if current.get(f"{axis}label") and out.get(axis) != current.get(axis):
                out[f"{axis}label"] = ""
        out.update(req.labels)
    else:
        out = _new_spec(req, columns, kind)
        out.update(_look(req, {}))
    # "label the top 5" names points; it does not leave five rows.
    parsed, unparsed = parse_filters(re.sub(TOP_LABELS, " ", req.plain, flags=re.IGNORECASE), columns, out)
    if parsed is not None:
        out["filters"] = parsed
    elif unparsed:
        notes.append("offline demo: filtering in natural language could not be fully parsed; use the Filter panel or configure an AI model.")
    if not current:
        return out
    names = {c["name"] for c in columns}
    out.update({key: None for key in ("x", "group", "label") if out.get(key) and out[key] not in names})
    if isinstance(out.get("y"), list):
        out["y"] = [c for c in out["y"] if c in names]
    if not unparsed and all((out.get(k) or None) == (current.get(k) or None) for k in {*out, *current} - {"guessed"}):
        notes.append(
            "offline demo: the chart was not changed. Either it already looks like that, or the sentence was not understood. The text rules know chart types, "
            "columns for the axes and groups, titles, error bars, significance, fitted curves, log axes, greyscale and colour-blind safe colours, "
            "line width, text size, a size in mm, and filters."
        )
    return out
