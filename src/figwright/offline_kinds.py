"""Which kind of chart a sentence asks for.

The name of a chart ("box plot", "森林图") counts first, then a method that
belongs to one chart ("log-rank test"), and a bare word such as "survival" or
"IC50" last, and only when the table has the columns for that chart. A chart
that exists changes its kind only when a chart is asked for.
"""

from __future__ import annotations

import re

from .offline_sentence import MARK, Request, has, refused

BIO = ("survival", "dose", "forest")
FLAT = ("bar", "box", "violin", "pie")
_DOSE = r"(?:dose|concentration)[\s‐-―-]*(?:response|effect)|(?:剂量|浓度)[\s‐-―-]*(?:反应|响应|效应)|量效"


def word(words: str) -> str:
    """Whole English words only: "bar" is not in "error-bearing" or "bar_id"."""
    return rf"(?<![a-z0-9_])(?:{words})(?![a-z0-9_])"


_NOUN = r"\s*-?\s*(?:plots?|charts?|graphs?|diagrams?)"
# The names of charts. When a sentence holds several, the first one counts.
_NAMES = {
    "survival": r"kaplan|(?<![a-z0-9])km\s*(?:survival\s*)?(?:curves?|plots?|estimat\w+|曲线|图|分析)|" + word(r"(?:survival|pfs|dfs|rfs|efs|os)\s+(?:curves?|plots?|functions?)")
    + r"|(?:生存|存活|无进展|无病|无复发)期?(?:曲线|函数|图)|(?<![a-z0-9])(?:pfs|dfs|rfs|efs|os)\s*曲线",
    "dose": rf"(?:{_DOSE})(?:\s|的|关系)*(?:curves?|plots?|曲线|图)|(?<![a-z0-9])(?:ic|ec)50\s*(?:curves?|曲线)",
    "forest": rf"forest{_NOUN}|森林图",
    "volcano": word("volcanos?|volcanoes") + "|火山",
    "heatmap": word(r"heat[\s-]?maps?|correlation\s+matrix") + "|热图|热力图|相关(?:性|系数)?矩阵",
    "violin": word("violins?|violin-?plots?") + "|小提琴",
    "box": word(rf"box{_NOUN}|box[\s-]*(?:and|&)[\s-]*whiskers?(?:{_NOUN})?|boxplots?") + "|箱线|箱形|箱型|箱式|箱图|盒须",
    "hist": word("hist(?:ograms?)?") + "|直方",
    "scatter": word(rf"scatter{_NOUN}|scatterplots?") + "|散点图",
    "line": word(rf"lines?{_NOUN}") + "|折线图",
    "pie": word(rf"pies?(?:{_NOUN})?|dou?gh?nuts?|donuts?") + "|饼|环形图|圆环",
    "bar": word(rf"(?:bars?|columns?){_NOUN}|barplots?|barcharts?") + "|柱状|柱形|条形|柱图",
}
# Methods that belong to one chart; a chart named beside them wins ("dose-response bar chart").
TOPICS = {
    "survival": r"log[\s‐-―-]?rank|对数秩|(?:生存|存活)分析|survival\s+analys[ie]s|time[\s-]to[\s-]event",
    "dose": rf"{_DOSE}|(?<![a-z0-9])4\s*-?pl(?![a-z])|四参数|(?:fit|estimat|calculat|comput|determin|拟合|计算|估计|求).{{0,16}}(?:ic|ec)50|(?:ic|ec)50.{{0,6}}(?:fit|拟合)",
    "forest": r"meta[\s‐-―-]?analy[sz]\w*|meta\s*分析|荟萃",
}
# The same for words that may be column names as well. A column called IC50 holds fitted values already, so it is no request to fit them.
_PHRASES = {"dose": _DOSE}
# Words that only mean one of these charts when the table has the columns for it.
_BARE = {
    "survival": word("survival|pfs|dfs|rfs") + "|生存|存活|无进展|删失",
    "dose": r"(?<![a-z0-9])(?:ic|ec)50(?![0-9])",
}
# Shapes that are as often a part of a chart as its kind.
_SHAPES = {
    "box": word("box(?:es)?"),
    "scatter": word("scatter") + "|散点",
    "line": word("lines?") + "|折线|曲线",
    "bar": word("bars?") + "|柱子?",
}
_PERIODS = r"(?:time|days?|weeks?|hours?|months?|years?|minutes?)(?![a-z])"
_COURSE = r"(?<![a-z])time[\s-]*(?:course|series)(?![a-z])|(?:时间|天数|日期|周数|月份|年份)(?:进程|序列|历程|趋势|变化)|时程|(?:随着?|对)\s*(?:时间|天数|日期|周数|月份|年份|小时)"
_OVER_TIME = rf"{_COURSE}|(?<![a-z])(?:over|through|against|vs\.?|versus)\s+(?:the\s+)?(?:{_PERIODS}|时间|天数|日期|周数|月份|年份|小时)"
_TIME_NAME = r"(?<![a-z])(?:time(?:[\s_-]?points?)?|days?|dates?|weeks?|hours?|hrs?|months?|years?|minutes?)(?![a-z])|时间|天数|日期|周数|月份|年份|小时"
# The same period in a column name and in the sentence, in either language.
_PERIOD_WORDS = ("days?|天|日", "weeks?|周", "months?|月", "years?|年", "hours?|hrs?|h(?![a-z])|小时", "minutes?|mins?|分钟")
# What somebody wants to see, rather than a shape.
_AIMS = {
    "hist": word("distributions?") + "|分布",
    "scatter": r"(?<![a-z])(?:correlat|regress)\w*|相关|回归",
    "line": word("trends?") + f"|趋势|{_OVER_TIME}",
}
_NOT_A_KIND = rf"error\s*-?\s*bars?|(?:colou?r|scale)\s*-?bars?(?!{_NOUN})|误差(?:棒|线|条|柱)|line\s*-?\s*(?:widths?|styles?|types?|weights?|thickness)|线(?:条|宽|型)"
TREND_LINE = r"(?:trend|fit(?:ted|ting)?)\s*-?lines?|趋势线|拟合(?:曲|直)?线"
_CHANGE = r"改成|改为|改用|改画|换成|换为|换用|换做|变成|变为|转成|转为|转换[成为]|做成|画成|绘成|切换[到成为]|(?<![a-z])(?:change|switch|convert|turn|transform)\b[^,]*?\b(?:to|into)\b"
_ASK = (
    rf"(?:{_CHANGE}|画|绘制|用|使用|显示[为成]|(?<![a-z])(?:to|into|as|use|draw|plot|show|display|try|prefer|make\s+(?:it|this|that|the\s+(?:chart|plot|graph|figure)))(?![a-z]))"
    r"\s*(?:一?[个张幅]|简单的?|普通的?|(?:an?|some|simple)(?![a-z]))?\s*"
)
_END = rf"(?=\s*(?:{MARK}|图|表示|显示|呈现|展示|来|并|加|和|吧|的?形式|(?:with|by|of|for|and|plus|instead|only|showing|please)\b|[,.:!?，。：、！？]|$))"
EVENT = r"event|status|dead|death|died|cens|relaps|recur|progress|事件|状态|结局|死亡|删失|复发|进展"
AMOUNT = r"dose|conc|剂量|浓度"
# A column of survival times by its whole name. A box plot of it would take the censored times for deaths.
_SURVIVAL_TIME = r"^\s*(?:(?:overall|progression[\s_-]?free|disease[\s_-]?free|event[\s_-]?free)[\s_-]*)?(?:survival|os|pfs|dfs|rfs|efs)(?:[\s_-]*(?:time|days?|weeks?|months?|years?))?\s*(?:[(（\[].*)?$|^\s*(?:总|无进展|无病)?(?:生存|存活)(?:时间|期|天数|月数|年数)?\s*(?:[(（\[].*)?$"


def number_columns(columns: list[dict]) -> list[str]:
    return [c["name"] for c in columns if c.get("type") == "number"]


def _fits(kind: str, columns: list[dict]) -> bool:
    """Whether the table has the columns a survival or dose-response chart needs, going by their names."""
    numbers = number_columns(columns)
    if kind == "survival":
        event = next((c["name"] for c in columns if int(c.get("unique") or 0) == 2 and has(EVENT, c["name"])), None)
        return bool(event) and any(c != event for c in numbers)
    return len(numbers) > 1 and any(has(AMOUNT, c) for c in numbers)


def _named(text: str) -> str | None:
    hits = [(m.start(), -len(m.group()), kind) for kind, words in _NAMES.items() if (m := has(words, text))]
    return min(hits)[2] if hits else None


def _says(req: Request, words: str, clause: str, ask: str = "") -> bool:
    """Whether ``clause`` holds ``words`` (after ``ask``) and does not refuse them.

    The column names are written out for this, because "dose response" may be two
    columns. Words that lie within a single column name are only that name.
    """
    text, spans = req.spelled(clause)
    found = re.finditer(rf"{ask}(?P<words>{words})", text, re.IGNORECASE)
    return any(not any(a <= m.start("words") and m.end() <= b for a, b, _ in spans) for m in found) and not refused(words, text)


def time_column(req: Request, columns: list[dict]) -> str | None:
    """The column a "time course" or "over the weeks" runs along: the one in those words, or else the first with such a name. One that holds a single time is none."""
    usable = [c["name"] for c in columns if c.get("unique") != 1]
    for clause in req.clauses:
        text, spans = req.spelled(clause)
        if m := has(_OVER_TIME, text):
            inside = [req.names[i] for a, b, i in spans if a < m.end() and b > m.start()]
            same = "|".join(rf"(?<![a-z])(?:{words})(?![a-z])" for words in _PERIOD_WORDS if has(rf"(?<![a-z])(?:{words})(?![a-z])", m.group())) or "(?!)"  # "over the months"
            named = [c for c in usable if has(_TIME_NAME, c)]
            return next((c for c in (*inside, *(c for c in named if has(same, c)), *named) if c in usable), None)
    return None


def timeless(req: Request, columns: list[dict]) -> bool:
    """Whether the sentence asks for a chart over time and the table has no column for it."""
    return any(has(_OVER_TIME, req.spelled(c)[0]) and not refused(_OVER_TIME, req.spelled(c)[0]) for c in req.clauses) and not time_column(req, columns)


def is_time(name: str | None) -> bool:
    return bool(name and has(_TIME_NAME, name))


def kind_of(req: Request, columns: list[dict], current: str | None = None) -> str | None:
    """The kind of chart the sentence asks for. With a ``current`` chart, a passing mention is not enough."""
    clauses = req.clauses
    # A column called "survival" followed by "curve" is still a survival curve.
    if has(rf"{MARK}\s*(?:curve|chart|plot|graph|图|曲线)", req.said):
        clauses = [re.sub(MARK, lambda m: req.columns(m.group())[0], c) for c in clauses]
    clauses = [re.sub(_NOT_A_KIND, " ", c, flags=re.IGNORECASE) for c in clauses]
    chart = "|".join([*_NAMES.values(), *_SHAPES.values()])
    # Without different times a line would only join the groups.
    aims = _AIMS if time_column(req, columns) else _AIMS | {"line": _AIMS["line"].replace(_OVER_TIME, "(?!)")}
    clauses = [re.sub(rf"(?:不要|不用|别用|不是|(?<![a-z])(?:not?|without|don['’]?t\s+use))\s*(?:用|画|an?\s+|the\s+)?(?:{chart})", " ", c, flags=re.IGNORECASE) for c in clauses]
    for clause in clauses:
        parts = re.split(_CHANGE, clause, maxsplit=1, flags=re.IGNORECASE)
        kind = _named(parts[-1]) or (None if current and len(parts) > 1 else _named(clause))
        if kind:
            return kind
    kind = next((k for k, words in TOPICS.items() if any((has(words, c) and not refused(words, c)) or _says(req, _PHRASES.get(k, words), c) for c in clauses)), None)
    if kind:
        return kind
    if not current:
        bare = next((k for k, words in _BARE.items() if _fits(k, columns) and any(_says(req, words, c) for c in clauses)), None)
        times = [c for c in req.columns(req.said) if c in number_columns(columns)]
        if not bare and len(times) == 1 and has(_SURVIVAL_TIME, times[0]) and "%" not in times[0] and _fits("survival", columns):
            bare = "survival"
        shapes = {k: "|".join(w for w in (_SHAPES.get(k), aims.get(k)) if w) for k in ("box", "hist", "scatter", "line", "bar")}
        return bare or next((k for k, words in shapes.items() if any(_says(req, words, c) for c in clauses)), None)
    clauses = [re.sub(TREND_LINE, " ", c, flags=re.IGNORECASE) for c in clauses]
    for kind, words in [*_SHAPES.items(), *_BARE.items()]:
        if kind == "line" and current in BIO:
            words = words.replace("|曲线", "")  # a survival chart already is a curve
        asked = rf"(?:^\s*(?:请|please\s+)?(?:an?\s+)?|{_ASK})(?:{words}){_END}"
        if any(has(asked, c) for c in clauses) and (kind not in _BARE or _fits(kind, columns)):
            return kind
    see = r"(?:画|看|显示|展示|绘制|(?<![a-z])(?:show|plot|draw|see|display)(?![a-z])).{0,16}?" if current in BIO else ""
    aims = aims | {"line": aims["line"].replace(_OVER_TIME, _COURSE)} if current in BIO else aims  # survival is always over time
    return next((k for k, words in aims.items() if any(_says(req, words, c, see) for c in clauses)), None)
