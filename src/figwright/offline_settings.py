"""The settings a sentence asks for: error bars, significance, log axes, colours, sizes and the cut-offs of a volcano plot.

What a rule reads is marked in the request with :meth:`Request.find`, so that the
words nobody used can be named at the end (:mod:`figwright.offline_rest`).
"""

from __future__ import annotations

import math
from typing import Any

from .offline_filters import TOP_LABELS
from .offline_kinds import TOPICS, TREND_LINE, word
from .offline_sentence import AXIS, LINEAR, LOG, MARK, Request, has, refused

_USES = {
    "stats": ("bar", "box", "violin", "survival"),
    "error": ("bar", "line", "dose"),
    "fit": ("scatter", "dose", "forest"),
    "points": ("bar", "box", "violin", "line", "dose"),
    "logx": ("scatter", "line", "hist", "dose", "forest"),
    "logy": ("scatter", "line", "bar", "box", "violin", "hist", "dose"),
}
_STATS = (
    r"t[- ]?test|t\s*检验|anova|方差分析|significan\w*|statistic\w*|显著性?|p ?值|(?<!of )(?<![a-z])p[\s_-]*values?|mann|wilcoxon|kruskal|tukey|检验|组间比较|两两比较|统计(?![图表])|(?<![a-z])stats?(?![a-z])"
    r"|post[- ]?hoc|星号|星标|brackets?|compare (?:the )?groups?|group comparisons?"
)
_POINTS = r"(?:individual\s*)?(?:data\s*)?(?:points?|dots?|markers?)(?![a-z])|散点|数据点"
_ERROR_BAR = r"error\s*-?\s*bars?|误差[棒线条]?"
_ERRORS = {
    "sd": word(r"sd|s\.d\.|standard deviations?") + "|标准差",
    "ci95": r"ci\s?95|95\s*%?\s*(?:ci|置信(?:区间)?)|置信区间|(?:95\s*%?\s*)?confidence\s+(?:interval|limit)s?",
    "sem": word(r"sem|s\.e\.m\.|standard errors?") + "|标准误",
}


# --------------------------------------------------------------- which settings
def _scales(kind: str, req: Request) -> dict[str, bool]:
    out: dict[str, bool] = {}
    for clause in req.clauses:
        straight = has(LINEAR, clause)
        log = has(LOG, clause)
        scale = r"对数|arithmic|scales?|ax[ie]s|transform\w*|坐标|轴|刻度|(?<![a-z])[xy](?![a-z])|log[\s-]+log|^\s*log\s*$"
        if not straight and not (log and refused(LOG, clause)) and not (log and has(scale, clause)):
            continue
        for words in (LINEAR, LOG, scale, AXIS["x"], AXIS["y"]):
            req.find(words, clause)
        axes = [f"log{a}" for a in "xy" if has(rf"{AXIS[a]}|(?<![a-z]){a}(?![a-z])", clause)]
        if has(rf"(?:剂量|浓度|dose|concentration|{MARK})\s*(?:axis|轴)", clause) and kind == "dose":
            axes = axes or ["logx"]
        on = not straight and not refused(LOG, clause)
        if req.find(r"log[\s-]+log|双对数|两个?轴|(?<![a-z])both(?![a-z])", clause) or (not axes and not on):
            axes = ["logx", "logy"]
        for key in axes or ["logx" if kind in ("dose", "forest") else "logy"]:
            out[key] = on
    return out


def error_bars(req: Request, now: str | None) -> tuple[bool, str | None]:
    """``(asked for, error bars)``: a type that is named, or the one already drawn, or SEM as everywhere else."""
    req.wants(_ERROR_BAR)
    for name, words in _ERRORS.items():
        if any(req.find(words, c) and not refused(words, c) for c in req.clauses):
            return True, name
    shown = req.wants("|".join([_ERROR_BAR, *_ERRORS.values()]))
    return shown is not None, (now or "sem") if shown else None


def look(req: Request, current: dict) -> dict[str, Any]:
    """Colours and sizes."""
    out: dict[str, Any] = {}
    find = req.find
    if find(r"色盲(?:友好|安全)?(?:的?(?:配色|颜色|色板))?|colou?r-?\s?blind(?:ness)?(?:[\s-]*(?:friendly|safe))?|okabe(?:[\s-]*ito)?"):
        out["palette"] = "okabe"
    elif find("viridis"):
        out["palette"] = "viridis"
    elif find(r"灰度图?|黑白|gr[ae]y-?\s?scale|" + word("mono(?:chrome)?|black and white")):
        out["palette"] = "mono"
    if out:
        find(r"配色|颜色|色板|色调|(?<![a-z])(?:palettes?|colou?rs?|colou?r\s+schemes?)(?![a-z])")
    size = r"(?<![a-z\d.])(\d+(?:\.\d+)?)\s*((?:mm|cm|in(?:ch(?:es)?)?)(?![a-z])|毫米|厘米|英寸)"
    inches = {"m": 25.4, "毫": 25.4, "c": 2.54, "厘": 2.54}
    for key, words, behind in (("width", r"(?:[单双]栏)?宽度?|(?<![a-z])(?:(?:single|double)[\s-]+column\s+)?width", "wide"), ("height", r"高度?|(?<![a-z])height", "high|tall")):
        m = find(rf"(?:{words})(?:(?!(?<![a-z])(?:and|by)(?![a-z])|[和与])[^\d,，]){{0,12}}{size}") or find(rf"{size}[\s-]*(?:{words}|(?:{behind})(?![\s-]+(?!and|by|with|x)[a-z]))")  # not "on day 5 in high dose groups"
        if m:
            out[key] = round(float(m.group(1)) / inches.get(m.group(2)[0].lower(), 1.0), 3)
    font = r"(?:坐标)?轴?(?:标签|标题)?的?字[体号]?(?:大小)?|(?<![a-z])(?:(?:title|axis|tick|legend)\s+)?(?:text|fonts?|letter(?:s|ing)|labels?)(?![a-z])(?:\s*size)?"
    if m := find(r"(?:(?<![a-z])(?:increas|decreas|reduc|rais|lower)\w*\s+(?:the\s+)?)?(?:(?<![a-z])(?:title|axis|tick|legend|label)\s+)?(?:字号|字体大小|字体|font\s*size|text\s*size)[^\d,，]{0,6}(\d+(?:\.\d+)?)(?:\s*(?:pt|px|磅|号))?"):
        out["font_size"] = float(m.group(1))
    elif find(rf"(?:{font}).{{0,8}}?(?:大一?[点些]?|bigger|larger)|(?:bigger|larger|enlarge)\s+(?:the\s+)?(?:axis\s+)?(?:{font})"):
        out["font_size"] = round((current.get("font_size") or 10) * 1.15, 1)
    elif find(rf"(?:{font}).{{0,8}}?(?:小一?[点些]?|smaller)|smaller\s+(?:the\s+)?(?:axis\s+)?(?:{font})"):
        out["font_size"] = round((current.get("font_size") or 10) / 1.15, 1)
    lines = r"(?:lines?|curves?|bars?)(?![a-z])"
    before, line = rf"(?:{lines}\s*)?(?:is\s+|are\s+|be\s+|a\s+(?:bit|little)\s+)*", rf"(?:\s*(?:the\s+)?{lines})?"
    if m := find(r"(?:线宽|line\s*-?width)[^\d,，]{0,6}(\d+(?:\.\d+)?)(?:\s*(?:pt|px|磅))?"):
        out["line_width"] = float(m.group(1))
    elif find(rf"(?:拟合)?(?:[曲折]线|线条?|柱子?).{{0,4}}粗一?[点些]?|(?<![题字体签] )(?<![题字体签])加粗|(?<![a-z]){before}(?:thicker|bolder){line}"):
        out["line_width"] = round((current.get("line_width") or 1.8) * 1.4, 2)
    elif find(rf"(?:拟合)?(?:[曲折]线|线条?|柱子?).{{0,4}}细一?[点些]?|(?<![a-z]){before}thinner{line}"):
        out["line_width"] = round((current.get("line_width") or 1.8) / 1.4, 2)
    return out


def wanted(kind: str, req: Request, current: dict) -> dict[str, Any]:
    """What the sentence switches on or off, whether or not this kind of chart can draw it."""
    out: dict[str, Any] = {}
    if kind == "survival":
        band = req.wants(rf"(?<![a-z])bands?|(?:95\s*%?\s*)?confidence(?:\s+(?:bands?|intervals?))?|置信(?:区间|带)?|阴影|{_ERROR_BAR}")
        if band is not None:
            out["error"] = "ci95" if band else None
        out["points"] = req.wants("censor(?:ed|ing)?(?:\\s+(?:marks?|ticks?|points?))?|删失(?:标记|点)?")
        out["stats"] = req.wants(rf"log[\s‐-―-]?rank|hazard(?:\s+ratios?)?|风险比|{_STATS}")
        out["at_risk"] = req.wants(r"(?:numbers?\s+)?(?:at|人数)[\s-]*risk(?:\s+table)?|risk\s*table|风险(?:人数)?表|风险人数|在险(?:人数)?")
    else:
        asked, error = error_bars(req, current.get("error"))
        if asked:
            out["error"] = error
        out["stats"] = req.wants(_STATS)
        ask = r"(?:(?<![a-z])(?:show|add|with|and|plus|display|overlay|as|include)(?![a-z])|显示|加上?|添加|叠加|画[出上]|标[出上注明]).{0,10}?"
        if kind in _USES["points"]:
            out["points"] = req.wants(_POINTS, ask)
        if req.wants(r"non-?\s?param\w*|mann(?:[\s-]*whitney)?|wilcoxon|kruskal(?:[\s-]*wallis)?|非参数|秩和"):
            out["test"], out["stats"] = "nonparametric", True
        elif req.find(r"t[- ]?tests?|t\s*检验|(?:one|two)-?\s?way\s+anova|anova|(?:单|双)因素方差分析|方差分析|tukey") and out["stats"]:
            out["test"] = "parametric"
        out.update(_scales(kind, req))
    if out.get("stats") is not None:
        req.find(r"(?<![a-z])(?:tests?|marks?|stars?|analys[ie]s)(?![a-z])|标记|检验")
    if kind == "dose":
        curve = r"(?<![a-z])(?:fit(?:ted|ting)?|curves?)|拟合|曲线"
        out["fit"] = req.wants(curve, r"(?:(?<![a-z])(?:show|add|with|fit)(?![a-z])|显示|加上|添加|拟合).{0,8}?") if has(curve, req.said) else None
    elif kind == "forest":
        out["fit"] = req.wants(rf"pool\w*(?:\s+(?:estimates?|effects?))?|(?:summary\s+|overall\s+)?diamonds?|合并(?:效应|结果)?|汇总|菱形|随机效应|random[\s-]effects?|{TOPICS['forest']}")
    elif kind == "scatter":
        out["fit"] = req.wants(rf"(?:线性)?(?:{TREND_LINE}|回归(?:直?线)?|拟合)|(?<![a-z])(?:linear\s+)?(?:regress\w*(?:\s+lines?)?|fit(?:ted|ting)?(?:\s+(?:an?|the)\s+(?:(?:straight|linear)\s+)?(?:line|curve))?)")
    if kind in ("volcano", "hist"):
        out.update(_parameters(req, kind))
    return {k: v for k, v in out.items() if v is not None or k == "error"}


def settings(kind: str, req: Request, current: dict) -> dict[str, Any]:
    """The wishes this kind of chart can draw."""
    return {k: v for k, v in wanted(kind, req, current).items() if k not in _USES or kind in _USES[k] or kind == "survival"}


def left_out_notes(kind: str, asked: dict) -> list[str]:
    """What was asked for and this kind of chart does not have. A volcano plot has log axes already, and p values are what it draws."""
    notes = []
    if asked.get("error") and kind not in (*_USES["error"], "survival", "forest"):
        notes.append("offline demo: this kind of chart has no error bars, so none were added. Choose a bar, line or dose-response chart to show them.")
    if asked.get("stats") and kind in ("line", "hist", "pie", "dose"):
        notes.append("offline demo: this kind of chart has no significance marks, so none were added. Choose a bar, box or violin chart to compare groups.")
    if kind not in ("volcano", "survival") and any(asked.get(k) and kind not in _USES[k] for k in ("logx", "logy")):
        notes.append("offline demo: this kind of chart cannot draw the logarithmic axis that was asked for, so that axis was left as it is.")
    return notes


# ------------------------------------------------------- volcano and histogram
_LIMIT = r"(?:\s*(?:threshold|cut-?\s?off|阈值|界值))?\s*(?:(?:of\s+)?at\s+least|>=|≥|>|=|:|：|(?:above|over|to|at|of|is)(?![a-z])|大于(?:等于)?|超过|高于|设为|改为|改成|为|是)?\s*"
_FOLD = (
    rf"(?:(?<![a-z])(?:fold[- ]?changes?|fc)(?![a-z_])|差异倍数|变化倍数|倍数){_LIMIT}(?P<a>\d+(?:\.\d+)?)(?:\s*(?:[- ]?fold(?![a-z])|x(?![a-z])|倍))?"
    r"|(?<![a-z\d.])(?P<b>\d+(?:\.\d+)?)\s*(?:[- ]?fold(?:[- ]change)?(?![a-z])|倍(?:差异|变化)?)"
)


def fold_change(req: Request) -> tuple[float, float] | None:
    """``(the number as it was written, the cut-off on the log2 axis)``. "Fold change 2" is 1 there; "log2FC 2" and the setting "FC threshold 2" are 2."""
    log2 = rf"(?:(?:阈值|界值|(?<![a-z])(?:threshold|cut-?\s?off))\s*(?:of\s+)?)?\|?\s*(?<![a-z])log2?\s*\(?(?:fc|fold[\s-]?changes?|倍数)\)?\s*\|?{_LIMIT}(\d+(?:\.\d+)?)|(?<![a-z])fc_threshold{_LIMIT}(\d+(?:\.\d+)?)|(?<![a-z])fc\s*(?:threshold|阈值)\s*{_LIMIT}(\d+(?:\.\d+)?)"
    if m := req.find(log2, req.plain):
        value = float(next(g for g in m.groups() if g))
        return (value, value) if value <= 20.0 else None
    m = req.find(_FOLD, req.plain)
    fold = float(m["a"] or m["b"]) if m else 0.0
    return (fold, round(abs(math.log2(fold)), 3)) if 0 < fold <= 2**20 and fold != 1 else None


def _parameters(req: Request, kind: str) -> dict[str, Any]:
    """Volcano thresholds and the number of labelled points, or the bins of a histogram."""
    params: dict[str, Any] = {}
    text = req.plain
    if kind == "hist":
        verb = r"(?:=|:|：|to|设为|改为|改成|为|是)?"
        if req.find(
            r"(?:auto(?:matic)?|default|自动|默认)\s*(?:bins?|分箱(?:数)?)"
            rf"|(?:bins?|分箱(?:数)?)\s*{verb}\s*(?:auto(?:matic)?|自动|默认)", text,
        ):
            params["bins"] = 0
        elif m := req.find(rf"(?:bins?|bin\s*count|分箱数?|柱数)\s*{verb}\s*(\d+)", text) or req.find(r"(?:分成?)?\s*(\d+)\s*(?:bins?|个?分箱|个?柱子?|组(?=$|[,，。]))", text):
            params["bins"] = min(200, int(m.group(1)))
        return params
    if fold := fold_change(req):
        params["fc_threshold"] = fold[1]
    m_p = req.find(
        r"(?:(?<![a-z])(?:p_threshold|p[- ]?val(?:ue)?s?|padj|p\.adj|fdr|q[- ]?val(?:ue)?|p)(?![a-z])|p\s*值|显著性)"
        r"(?:\s*(?:threshold|cutoff|cut-?off|阈值|界值))?\s*(?:<=|≤|<|=|:|：|(?:below|under|to|at|of|is)(?![a-z])|小于(?:等于)?|低于|设为|改为|改成|为|是)?\s*(\d+(?:\.\d+)?(?:e[+-]?\d+)?)", text)
    if m_p and 0.0 < float(m_p.group(1)) <= 1.0:
        params["p_threshold"] = float(m_p.group(1))
    if not has(r"(?:x|y|axis|横轴|纵轴)[- ]?(?:label|标签)", text) and req.find(
        r"(?:no|hide|remove|without|clear|不要|不显示|隐藏|去掉|取消|关闭)\s*(?:point\s+|top\s+)?(?:labels?|annotations?|点?标签|点?标注|基因名)"
        r"(?!\s*(?:on\s+)?(?:x|y)\b)", text,
    ):
        params["top_labels"] = 0
    elif m := req.find(TOP_LABELS, text):
        params["top_labels"] = min(40, int(next(g for g in m.groups() if g)))
    return params


def label_column(req: Request) -> str | None:
    """The column that names the points: "label by symbol", "用 symbol 作为标签"."""
    for pattern in (
        rf"(?<!axis\s)(?<![xy]\s)(?<![xy]-)(?<![a-z])labels?\s*(?:column|col)?\s*(?:by|with|from|using|as|to|=|:)?\s*({MARK})",
        rf"(?<![a-z])use\s+({MARK})\s+(?:as|for)\s+(?:the\s+)?(?:point\s+)?labels?(?![a-z])",
        rf"(?<!横轴)(?<!纵轴)(?:点?标签列?|点?标注列?)\s*(?:改成|改为|设为|换成|用|使用|为|是|:|：|=)\s*({MARK})",
        rf"(?:用|按|以)\s*({MARK})\s*(?:作为|做|当|来)?\s*(?:点?标签|点?标注|标记)",
    ):
        if m := req.find(pattern):
            return req.columns(m.group(1))[0]
    return None
