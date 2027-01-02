"""Which column goes where, from a sentence: the axes, the groups, and one column taking the place of another."""

from __future__ import annotations

import re
from typing import Any

from ..table_shared import time_rank
from .kinds import AMOUNT, BIO, EVENT, FLAT, is_condition, is_time, number_columns, time_column
from .sentence import AWAY, AXIS, MARK, Request, has, refused

_LISTED = rf"{MARK}(?:\s*(?:[,，、]|和|与|and)\s*{MARK})*"
# Between the two columns of an exchange there may be "的柱状图" or "column", but not another subject such as the label or the colour.
_NAMING = "标签|标题|名|单位|对数|label|title|name|unit|(?<![a-z])log"
_GAP = rf"(?:(?!{_NAMING}|颜色|分组|轴|按|colou?r|group|axis|(?<![a-z])(?:to|into|with|by|for)(?![a-z]))[^\ue000-\uf8ff,，。;；\n]){{0,16}}?"
_FROM = rf"(?:(?!{_NAMING}|(?<![a-z])(?:to|into|with|by|for)(?![a-z]))[^\ue000-\uf8ff,，。;；\n]){{0,30}}?"
_NEW = rf"{MARK}(?:\s*(?:[,，、]|和|与|and)\s*{MARK}(?!\s*(?:改|换|变|替换|切换|转)|\s+(?:with|by|for|to|into)\s))*"  # in 体重换成血糖，组别换成性别 the second comma starts another exchange
_INTO = r"(?:改成|改为|改用|改到|换成|换为|换用|换到|换做|变成|变为|替换[成为]?|切换[成为到]|转[成为]|换|→|[-=]+>)"
_EXCHANGES = (
    # (pattern with the old column a and the new column b, what stays in its place)
    (rf"(?<![a-z])(?:swap|exchange|switch)\s+(?:the\s+)?(?P<a>{MARK})\s+and\s+(?P<b>{MARK})|(?P<a2>{MARK})\s*[和与跟]\s*(?P<b2>{MARK})\s*(?:互换|对调|交换|调换|换位)|(?:交换|互换|对调|调换)\s*(?P<a3>{MARK})\s*[和与跟]\s*(?P<b3>{MARK})", None),
    (rf"(?<![a-z])substitut\w*\s+(?P<b>{_LISTED})\s+for\s+(?P<a>{_LISTED})", "b"),
    (rf"(?<![a-z])(?:replac\w*|swap|switch|substitut\w*|exchange){_FROM}(?P<a>{_LISTED}){_GAP}\s(?:with|by|for)\s(?P<mid>{_GAP})(?P<b>{_NEW})", "= b"),
    (rf"(?P<lead>(?<![a-z])(?:chang\w*(?!\s+(?:in|of)(?![a-z]))|switch|move|convert|turn|go){_FROM})(?:(?<=\s)from\s+)?(?P<a>{_LISTED}){_GAP}\s(?:in)?to\s(?P<mid>{_GAP})(?P<b>{_NEW})", "= b"),
    (rf"(?P<b>{_LISTED})\s*,?\s+(?:but\s+)?(?:instead\s+of|rather\s+than|in\s+place\s+of|not)\s+(?:the\s+)?(?P<a>{_LISTED})|(?P<b2>{_LISTED})\s*(?:而不是|而非)\s*(?P<a2>{_LISTED})", "b"),
    (rf"(?:instead\s+of|rather\s+than|(?<![a-z])not)\s+(?:(?:the|by|per)\s+)?(?P<a>{_LISTED})\s*,?\s*(?:use|show|plot|draw|but)\s+(?:(?:the|by|per)\s+)?(?P<b>{_LISTED})", "b"),
    (rf"[把将]\s*(?P<a>{_LISTED})\s*[用以]\s*(?P<b>{_LISTED})\s*来?\s*(?:代替|替代|取代|替换|替掉|换掉)", "b"),
    (rf"(?:[用以拿]\s*(?P<b>{_LISTED})\s*来?\s*(?:代替|替代|取代|替换|替掉|换掉)|(?P<b2>{_LISTED})\s*(?:代替|替代|取代))\s*(?P<a>{_LISTED})", "b"),
    (rf"按照?\s*(?P<a>{MARK})\s*(?:来)?分组\s*{_INTO}\s*按照?\s*(?P<b>{MARK})\s*(?:来)?分组", "b"),
    (rf"不[要用画]\s*(?P<a>{_LISTED})\s*[,，]?\s*(?:而?[是要用画]|改用|改画|换成?)\s*(?P<b>{_LISTED})", "b"),
    (rf"[由从]?\s*(?<!= )(?P<a>{_LISTED}){_GAP}{_INTO}(?P<mid>{_GAP})(?P<b>{_NEW})(?!\s*(?:来)?(?:分组|分色|着色|上色|分层))", "= b"),
)
# "change expression to be shown over time", "把体重改成随天数变化", "into a time course": the second column is what the first one is drawn along, not what takes its place.
_ALONG = r"(?<![a-z])(?:over|against|vs\.?|versus|along|through|across|per|each|every|both|all|at|on|in|during|function\s+of)\s+(?:the\s+|an?\s+)?$|(?:随着?|[对沿在以于每各])\s*$"
_COURSE = r"\s*(?:[\s-]*(?:course|series|curves?\s+over)(?![a-z])|进程|序列|历程|变化|趋势)"

# New names and the order of the groups are not columns to draw, and these rules cannot set them.
_NOT_COLUMNS = (
    rf"(?<![a-z])(?:rename|relabel)\s[^,，;；。\n]*|(?<![a-z])(?:chang|replac|set)\w*\s+(?:the\s+)?(?:label|name|title|unit)s?\s+(?:of|for)\s[^,，;；。\n]*"
    rf"|(?:[把将]\s*)?{MARK}\s*的?\s*(?:重命名|改名|(?:标签|名称|名字|单位)\s*{_INTO})[^,，;；。\n]*"
    rf"|(?<![a-z])(?:sort|order|rank|arrang)\w*\s+(?:(?:the|x|bars?|groups?|rows?|box(?:es)?|categories|them|it|axis|{MARK})\s+){{0,3}}by\s+(?:the\s+|mean\s+|median\s+)*{MARK}"
    rf"|按照?\s*{MARK}\s*(?:从[大小高低]到[大小高低]|的?(?:大小|高低))?(?:来|进行)?\s*(?:排[序列]|[降升]序)(?:排列)?"
)
# "Yield vs Temperature", "effect of dose on weight", "温度对得分的影响", "A和B的关系": what stands on y, and what it is drawn along.
_LEVEL = r"(?:\s*(?:levels?|values?|scores?)(?![a-z])|\s*的?(?:水平|值|成绩|数据|状况|状态|情况))?"
_PAIRS = (
    rf"(?P<y>{_LISTED}){_LEVEL}\s+(?:vs\.?|versus|against|as\s+(?:a\s+)?functions?\s+of|(?:depend|chang|var(?:y|ie)|differ|respond|increas|decreas|develop|evolv)\w*\s+(?:with|on|upon|by|across|to|between|over)|in\s+(?:relation|response)\s+to)\s+(?:the\s+)?(?P<x>{MARK})",
    rf"(?P<y>{_LISTED}){_LEVEL}\s*(?:如何|怎么|怎样|是否)?(?:随着?|依赖于?|取决于)\s*(?P<x>{MARK})",
    rf"(?<![a-z])(?:effects?|influences?|impacts?|roles?)\s+of\s+(?:the\s+)?(?P<x>{MARK}){_LEVEL}\s+(?:on|in|for|upon)\s+(?:the\s+)?(?P<y>{_LISTED})",
    rf"(?<![a-z])how\s+(?:do(?:es)?\s+)?(?:the\s+)?(?P<x>{MARK}){_LEVEL}\s+(?:affect|influenc|chang|alter|impact)\w*\s+(?:the\s+)?(?P<y>{_LISTED})",
    rf"(?P<x>{MARK}){_LEVEL}\s*(?:对于?|如何影响|怎么影响|影响)\s*(?P<y>{_LISTED}){_LEVEL}\s*的?(?:影响|作用|效应|贡献|$)",
    rf"(?<![a-z])(?:relat\w*|correlat\w*|associat\w*|link|dependenc\w*)\s+(?:between|of|for)\s+(?:the\s+)?(?P<x>{MARK}){_LEVEL}\s+(?:and|with|to|vs\.?|versus)\s+(?:the\s+)?(?P<y>{MARK})",
    rf"(?P<x>{MARK}){_LEVEL}\s+(?:is\s+|are\s+)?(?:relat\w*|correlat\w*|associat\w*|linked)\s+(?:to|with)\s+(?:the\s+)?(?P<y>{MARK})",
    rf"(?P<x>{MARK}){_LEVEL}\s*[和与跟]\s*(?P<y>{MARK}){_LEVEL}\s*(?:之间)?(?:的|是?否?有没?有?无?)?\s*(?:关系|相关性?|关联)",
)
CATEGORIES = 20  # a column of numbers with more different values than this is no axis of categories
# "Line chart of temperature by group": what a chart is of is drawn, even where a temperature is usually only a condition.
_OF = rf"(?<![a-z])(?:charts?|plots?|graphs?|curves?|lines?|bars?)\s+of\s+(?:the\s+)?({MARK})(?=\s*(?:$|[,.;，。；]|(?:by|per|over|across|for|in|with|against|along)(?![a-z])))"


def is_setting(column: dict) -> bool:
    """Whether a column holds what was set, such as a dose, and not what was measured. A measured temperature or level has more than a few values, some of them more often than others."""
    unique = int(column.get("unique") or 0)
    return is_condition(column["name"]) and unique <= CATEGORIES and (unique <= 8 or column.get("even", True))


def compared(req: Request, columns: list[dict]) -> set[str]:
    """The columns that "compare doses" can be about: what was set. "Compare the pain level between groups" is about a measured one, unless its values come equally often."""
    groups = has(r"(?<![a-z])(?:between|among|across|within|by|per|(?:of|in)\s+the)(?![a-z])", req.said)
    return {c["name"] for c in columns if is_condition(c["name"]) and int(c.get("unique") or 0) <= CATEGORIES and c.get("planned") and (c.get("even") or not groups)}


def follow_up(name: str) -> bool:
    """Whether a column can hold the times of a survival curve, by its name. An age cannot, though it is a number too."""
    return is_time(name) or time_rank(name) is not None


def related(req: Request, columns: list[dict], kind: str | None) -> tuple[list[str], str, re.Match] | None:
    """``(y, x, the words)`` when the sentence says that one column is drawn along another. ``kind`` is the chart that was asked for, if one was."""
    if kind in (*BIO, "volcano", "heatmap", "hist", "pie"):
        return None
    numbers = number_columns(columns)
    unique = {c["name"]: int(c.get("unique") or 0) for c in columns}
    planned = {c["name"] for c in columns if c.get("planned") and len(numbers) > 1}  # a time by itself is what was measured
    for pattern in _PAIRS:
        for m in filter(None, (re.compile(pattern, re.IGNORECASE).search(req.said, at) for at in (0, *(m.end() for m in re.finditer(MARK, req.said))))):
            ys, x = req.columns(m["y"]), req.columns(m["x"])[0]
            same = pattern in _PAIRS[-3:] and is_condition(ys[0]) and not is_condition(x)  # "the relation of yield and temperature" has no order
            if x in numbers and len(ys) == 1 and ((ys[0] not in numbers and not (is_time(x) and ("随" in m.group() or x in planned))) or same):  # "treatment vs viability"
                ys, x = [x], ys[0]
            if x in ys or not all(y in numbers for y in ys) or (kind in FLAT and x in numbers and unique[x] > CATEGORIES):
                continue  # bars of two measurements stand side by side
            return ys, x, m
    return None


def exchanges(req: Request, fresh: bool = False) -> list[tuple[list[str], list[str], bool]]:
    """``(old columns, new columns, whether they trade places)`` for "replace A with B"; the sentence keeps only what is new."""
    found = []
    # "replace the group axis with dose"
    req.settle(re.sub(rf"(?<![a-z])((?:replac|chang|switch|swap)\w*\s+(?:the\s+)?{MARK})\s+axis(?=\s+(?:with|to|for|by)\s+(?:the\s+)?{MARK})", r"\1", req.marked, flags=re.IGNORECASE))
    # "replace A with B and C with D"
    req.settle(re.sub(rf"(?<![a-z])((?:replac|chang|switch|swap)\w*\s+(?:the\s+)?{MARK}\s+(?:with|by|for|to)\s+(?:the\s+)?{MARK}\s*(?:,|(?:,\s*)?and)\s+)(?=(?:the\s+)?{MARK}\s+(?:with|by|for|to)\s)", r"\1replace ", req.marked, flags=re.IGNORECASE))
    kept = re.sub(_NOT_COLUMNS, " ", req.marked, flags=re.IGNORECASE)
    if not fresh or has(MARK, kept):  # a new "bar chart sorted by viability" shows the viability
        req.unread += [req.spelled(m.group())[0].strip() for m in re.finditer(_NOT_COLUMNS, req.marked, re.IGNORECASE)]
        req.settle(kept)
    for pattern, left in _EXCHANGES:
        start = 0
        for _ in range(4):
            m = re.compile(pattern, re.IGNORECASE).search(req.marked, start)
            if not m:
                break
            part = m.groupdict()
            old, new = (next(v for k, v in part.items() if k in (name, f"{name}2", f"{name}3") and v) for name in "ab")
            if left == "= b" and (has(_ALONG, part["mid"]) or re.compile(_COURSE, re.IGNORECASE).match(req.marked, m.end())):
                start = m.end()
                continue
            # A column that stands on both sides stays: "change viability to viability and expression".
            gone, come = ([c for c in req.columns(one) if c not in req.columns(other)] for one, other in ((old, new), (new, old)))
            if gone and come:
                found.append((gone, come, left is None))
            req.saw(m.group())
            kept = {None: "", "b": new, "= b": f"= {new}" if gone or come or fresh else ""}[left]
            if has(r"plot|chart|graph|curve|histogram|图|曲线", part.get("mid") or ""):  # "to a box plot of viability"
                kept += f" to {part['mid']}"
            req.settle(f"{req.marked[:m.start()]}{part.get('lead') or ''}{kept}{req.marked[m.end():]}")
    return found


def by_column(text: str, req: Request, sets=()) -> list[str]:
    """What the values are shown for: "by treatment", "for each batch", "各组别". Sorting "by score" is something else."""
    out: list[str] = []
    some = r"(?:the\s+|each\s+|every\s+|all\s+|different\s+|various\s+|individual\s+|(?:two|three|four|five|six|\d+)\s+)*"
    for m in re.finditer(
        rf"(?:(?P<word>[a-z]+)\s+)?(?<![a-z])(?:by|per|each|every|across)\s+{some}(?P<c>{_LISTED})"
        rf"|(?:[各每]个?|不同的?|按照?)\s*(?P<d>{_LISTED})(?!\s*(?:从[大小高低]|排[序列]|[降升]序|加权|校正|归一|标准化))"
        rf"|(?<![a-z])(?:between|among|compar\w+|(?:for|of|at|in)?\s*(?:all|different|various|several|two|three|four|five|six))\s+{some}(?P<e>{_LISTED})(?!\s+again(?![a-z]))", text, re.IGNORECASE,
    ):
        if not has(r"^(?:sort|order|rank|label|annotat|normali[sz]|divid|multipl|weigh|adjust|correct|scal|averag|pool)", m.group("word") or ""):
            req.saw(m.group()[len(m.group("word") or "") :])
            # "compare doses" is about the doses, and "compare viability" is not one chart for each viability.
            out += req.columns(m.group("c") or m.group("d")) if not m.group("e") else [c for c in req.columns(m.group("e")) if (is_condition(c) and (c in sets or not has(r"^\W*compar", m.group()))) or (has(r"^\W*(?:between|among)", m.group()) and len(req.columns(m.group("e"))) == 1)]
    return list(dict.fromkeys(out))


# "at the 10 mg/kg dose", "for the highest dose", "last day only": the rows with that dose, not a chart of the doses.
_GIVEN = (
    r"(?:(?<![a-z])(?:at|for|in|on|up\s+to|until|above|below|after|before|than|under|during|with|without|remov\w*|drop|hide|delete|exclud\w*|only|keep|omit|rid\s+of|leave\s+out)\s+(?:(?:the|an?|this|that)\s+)?(?:[\w./%°-]+\s+){0,2}"
    r"|(?:去掉|去除|剔除|排除|删掉|删除|不要|不看|[只仅]|在|对(?![照比]))[^\ue000-\uf8ff,，;；。\n]{0,8})$"
)


# "The difference in glucose level" is about what was measured.
_DIFFERS = r"(?<![a-z])(?:differ\w*|changes?|increases?|decreases?|reductions?|improvements?|variations?|shifts?|drops?|rises?)\s+in\s+(?:(?:the|mean|average|median)\s+)*$"


def _only_given(name: str, req: Request) -> bool:
    """Whether a dose, a time or a temperature is only mentioned as a condition, wherever the sentence names it."""
    if not is_condition(name):
        return False
    mark = chr(ord("\ue000") + req.names.index(name))
    return mark in req.said and all(
        (has(_GIVEN, req.said[: m.start()]) and not has(_DIFFERS, req.said[: m.start()])) or has(r"^\s*(?:only(?![a-z])|[时下]|的?时候|的?(?:条件|情况)|组)", req.said[m.end() :]) for m in re.finditer(mark, req.said)
    )


def _roles(req: Request, kind: str, numbers: list[str], pair: tuple[list[str], str, re.Match] | None = None) -> tuple[dict[str, Any], list[str]]:
    """Columns the sentence puts somewhere (x, y, group), and those it only mentions.

    ``pair`` comes from :func:`related`. ``split`` lists what "grouped by" names: the groups of the chart, or the
    categories on x when the sentence names nothing else for them. ``off`` lists
    what the sentence takes away, and ``more`` what it adds.
    """
    roles: dict[str, Any] = {}
    listed: dict[str, list[tuple[bool, int, list[str]]]] = {"off": [], "split": [], "more": [], "part": []}
    by_colour = r"(?:分色|着色|上色|染色)|(?<![a-z])(?:colou?r(?:ed)?|hue)(?![a-z])"
    over = r"(?<!averaged )(?<!average )(?<!pooled )(?<!summed )(?<![a-z])(?:over|against)\s+(?:the\s+)?|随着?\s*" if kind in (*FLAT, "line", "scatter", "dose", "survival") else "(?!)"
    if kind == "line":
        over += r"|(?<![a-z])(?:vs\.?|versus)\s+(?:the\s+)?"
    is_ = r"(?:用|是|为|选|取|设为|改成|改为|换成|改用|换用|显示|[:：=]|(?:(?:should|must|needs?\s+to|to)\s+(?:be|show)|to|is|as|shows?|with|use|from)(?![a-z]))"
    several = {"x": MARK, "y": _LISTED}
    drop = r"去掉|去除|剔除|排除|不要|不画|不看|不用|不显示|不需要|(?<![组性类级区分特差个])别[画看用要]|删除|删掉|移除|隐藏|拿掉|(?<![a-z])(?:remove|drop|hide|without|exclud(?:e|ing)|delete|omit|no|not|(?:don['’]?t|do\s+not|stop)\s+(?:show|plot|draw|use|include|want|need)\w*)(?![a-z])"
    text = req.said
    if pair:
        ys, x, m = pair
        roles.update(x=x, y=ys)
        req.saw(m.group())
        text = text[: m.start()] + "\n" * (m.end() - m.start()) + text[m.end() :]
    title = rf"(?!\s*的?\s*(?:标[签题]|名|单位|刻度|label|title)|\s*[为是:：=]\s*{MARK})"
    for role, pattern in (
        ("off", rf"(?:不(?:要|再|用)?|(?<![组性类级区分特差个])别)按照?\s*(?P<c>{MARK})(?:\s*(?:来)?(?:分组|分色|着色|分层))?|[把将]\s*(?P<c2>{MARK})\s*(?:都|全部?)?(?:去掉|去除|剔除|删掉|删除|移除|拿掉|隐藏)|(?<![a-z])(?:un|(?:no|not|don['’]?t|stop)\s+)(?:group|split|colou?r)\w*\s*(?:by\s+)?(?P<c3>{MARK})"),
        *((a, rf"(?:(?:用|以|把|将|拿)\s*)?=?\s*(?P<c>{several[a]})\s*列?\s*(?:作为?|做|当[作成]?|设置?[为成]|定为|放[在到]|改[为成到作做]|换[为成到]|变[为成]|移[动到至]+|为|是|在)\s*(?:{AXIS[a]}){title}") for a in "xy"),  # 以天数为横轴
        *((a, rf"(?:{AXIS[a]})\s*(?:的?列)?\s*{is_}?\s*=?\s*(?:the\s+)?(?P<c>{several[a]})") for a in "xy"),
        *((a, rf"(?<![a-z0-9_]){a}\s*{is_}?\s*=?\s*(?:the\s+)?(?P<c>{several[a]})") for a in "xy"),
        *((a, rf"(?:(?:用|以|把|将|拿)\s*)?=?\s*(?P<c>{several[a]})\s*列?\s*来?画\s*(?:{AXIS[a]})") for a in "xy"),
        *((a, rf"(?P<c>{several[a]})\s+(?:(?:on|onto|as|for|to|be|is|along)\s+)?(?:the\s+)?(?:{AXIS[a]}){title}|(?P<c2>{several[a]})\s+(?:on|as|for|to)\s+(?:the\s+)?{a}(?![a-z])") for a in "xy"),
        ("group", rf"(?:{by_colour}|颜色)\s*(?:by|with|to|=|:|：|用|按|为|改成|改为|换成|表示|代表|区分)?\s*(?:the\s+)?(?P<c>{MARK})"),
        ("group", rf"(?:按照?|以|用|根据)\s*(?P<c>{MARK})\s*(?:来|进行)?\s*(?:{by_colour})"),
        # In "the control group viability" the group is no order; "group batch" by itself is one.
        ("split", rf"(?:(?<![a-z])(?:(?:group(?:ed|ing)|(?:split|separate)(?:\s+(?:it|them|this|these|the\s+\w+))?|separated|stratif\w+)\s*(?:by|=|:|on|with)?|group\s*(?:by|=|:|on|with))|(?:^|[,，;；\n]|(?<![a-z])(?:and|with)\s)\s*group)\s*(?:the\s+)?(?P<c>{_LISTED})(?!\s*by(?![a-z]))"),
        ("split", rf"(?:按照?|以|用|根据)\s*(?P<c>{MARK})\s*(?:来|进行)?\s*(?:分组|分层|分开|区分|拆分|分类|分(?=\s*(?:$|[,，。;；])))"),
        ("split", rf"分\s*(?P<c>{MARK})\s*(?:来|进行)?(?=[画绘看作做展比统]|$|[,，。;；])"),  # 分品种画
        ("split", rf"(?:分组|分层)\s*(?:用|按|为|是|改成|改为|设为|换成|[:：=])\s*(?P<c>{MARK})"),
        ("group", rf"(?P<c>{MARK})\s+(?:as|in|into)\s+(?:the\s+)?(?:group|colou?rs?|hue|legend)(?![a-z])|(?P<c2>{MARK})\s*(?:用|以)不同的?颜色"),
        ("more", rf"(?:(?<![a-z])(?:add|also(?:\s+(?:show|plot|draw|add))?|include|plus)(?![a-z])|加上?|添加|增加|再加|同时(?:显示|画)|叠加)\s*(?:the\s+|一列\s*)?(?P<c>{_LISTED})|(?P<c2>{_LISTED})\s*(?:(?:too|as\s+well)(?![a-z])|也?\s*(?:一起|都)?\s*(?:[加放画]|显示)(?:进去|进来|上去|出来|上|入)|也(?:要|加|画|显示|放))"),
        ("part", rf"(?:{drop})\s*(?:the\s+)?(?P<c>{MARK})(?:\s*的?\s*(?:标签|标题|轴|单位|误差)|(?:\s+|['’]s\s+)(?:labels?|titles?|axis|units?|names?|legend|log|errors?)(?![a-z]))"),  # not the column itself
        ("off", rf"(?:{drop})\s*(?:the\s+)?(?P<c>{MARK})(?!\s*(?:的(?!数据|曲线|柱|列)|['’]s\s))"),
        ("off", rf"(?P<c>{MARK})\s*(?:就|都)?(?:{AWAY}|不[要画看用显]示?)[了吧掉]*(?=\s*(?:$|[,，。;；\n]|并|再|然后|改?换|加))"),
        ("x", rf"对\s*(?P<c>{MARK})\s*(?:作图|画图|绘图|作曲线|的?(?:曲线|折线|散点)图?)"),
        ("x", rf"(?:{over})(?P<c>{MARK})"),
    ):
        while m := has(pattern, text):
            if role in roles:
                break  # said twice, so the second one is only mentioned
            req.saw(m.group())
            named = req.columns(next(v for k, v in m.groupdict().items() if k[0] == "c" and v))
            if role in listed:
                listed[role].append((not has("group|分组", m.group()), m.start(), named))
                roles["apart"] = roles.get("apart") or (role == "split" and listed[role][-1][0])  # "split by batch" keeps what is there, and "group by batch" may put it on x
            elif role == "y":  # "y: viability, treatment" lists the next column as well
                roles[role] = [c for c in named if c in numbers] or named
            else:
                roles[role] = named[0]
            text = text[: m.start()] + "\n" * (m.end() - m.start()) + text[m.end() :]  # every other place stays the same
    # "split by batch, grouped by treatment": the groups first, then what splits them.
    roles |= {role: list(dict.fromkeys(c for *_, named in (sorted(hits) if role == "split" else hits) for c in named)) for role, hits in listed.items() if hits and role != "part"}
    if "split" in roles and kind not in FLAT:
        roles.setdefault("group", roles.pop("split")[0])
    return roles, req.columns(text)


def left_out(req: Request, kind: str) -> list[str]:
    """The columns the sentence does not want to see."""
    return _roles(req, kind, [])[0].get("off", [])


def _exchanged(swaps: list, current: dict, kind: str, numbers: list[str]) -> dict[str, Any]:
    """The places on the chart after "replace A with B": B stands where A was, and A where B was if both are drawn."""
    place = {k: current.get(k) for k in ("x", "group", "label")}
    ys = list(current.get("y") or [])
    for old, new, trade in swaps:
        if not all(c in numbers for c in new) and any(c in ys for c in old):
            continue  # text cannot be measured
        if kind in ("scatter", "hist", "dose", "survival") and place["x"] in old and new[0] not in numbers:
            continue
        if kind == "survival" and set(new) & {place["x"], *ys}:
            continue  # the times and the events cannot change places
        drawn = [c for c in ys if c in old]
        elsewhere = {c: k for k, c in place.items() if c}
        for a, b in zip(old, new, strict=False):
            if a in elsewhere:
                place[elsewhere[a]] = b
                if b in elsewhere:
                    place[elsewhere[b]] = a
                ys = [a if c == b and a in numbers else c for c in ys]
            elif a in ys and b in elsewhere:
                place[elsewhere[b]] = a
        if trade and set(old + new) <= set(ys):
            ys = [dict(zip(old + new, new + old, strict=True)).get(c, c) for c in ys]
        elif drawn:
            at = ys.index(drawn[0])
            ys = [c for c in (*ys[:at], *new, *ys[at:]) if c not in old]
    out = {k: c for k, c in place.items() if c != current.get(k)}
    if ys and ys != list(current.get("y") or []):
        out["y"] = list(dict.fromkeys(ys))
    return out


def columns_for(kind: str, req: Request, columns: list[dict], current: dict, skip: str | None, swaps: list | None = None) -> dict[str, Any]:
    """The x, y and group columns the sentence names for this kind of chart. ``swaps`` comes from :func:`exchanges`."""
    numbers = number_columns(columns)
    roles, mentioned = _roles(req, kind, numbers, related(req, columns, kind))
    unique = {c["name"]: int(c.get("unique") or 0) for c in columns}
    off = roles.pop("off", [])
    req.away.update(off)
    apart, (split, *second) = roles.pop("apart", False), roles.pop("split", None) or [None]
    if second and kind in FLAT and "x" not in roles and "group" not in roles and set(by_column(req.said, req)) <= {split, *second}:  # "grouped by treatment and batch": both have a place
        roles["x"] = current["x"] if current.get("x") in (split, *second) else split
        split = next(c for c in (split, *second) if c != roles["x"])
    more = [c for c in roles.pop("more", []) if c not in off]
    req.added = [c for c in more if c in numbers]
    mentioned = [c for c in mentioned if c not in off]
    out = dict(roles)
    if swaps and out.get("x"):  # "把体重改成以天数为横轴" gives the days a place of their own
        aside = [swap for swap in swaps if out["x"] in swap[1] and current.get("x") not in swap[0]]
        swaps = [swap for swap in swaps if swap not in aside]
        mentioned += [c for names, *_ in aside for c in names if c not in mentioned]
    if swaps and any(current.get(k) for k in ("x", "y", "group")):
        new = [c for _, names, _ in swaps for c in names]
        # "纵轴由 A 改为 B" says where B goes; only among several columns on y does it matter which one it replaces.
        moved = {k: c for k, c in _exchanged(swaps, current, kind, numbers).items() if not any(c in ([v] if isinstance(v, str) else v) for v in out.values()) or (k == "y" and out.get("y") == new)}
        out.update(moved)
        split = None if split in new and moved else split
        mentioned = [c for c in mentioned if c not in new]
    drawn = [c for c in current.get("y") or [] if c not in off]
    if kind in ("bar", "line") and drawn and not current.get("group") and any(c in numbers for c in more):
        out.setdefault("y", list(dict.fromkeys([*drawn, *(c for c in more if c in numbers)]))[:6])  # beside what is there, not instead of it
    if kind in ("bar", "box", "violin") and current.get("x"):
        beside = next((c for c in more if c not in numbers and c != current["x"]), None)
        if beside:
            out.setdefault("group", beside)
    mentioned += [c for c in more if c not in mentioned]
    if kind in (*FLAT, "line", "scatter") and "x" not in out and not (kind == current.get("kind") and is_time(current.get("x"))):
        along = time_column(req, columns)
        if not along and kind == "line" and not current and has(r"(?<![a-z])trends?(?![a-z])|趋势|变化", req.said):  # "sales trend by region"
            along = next((c for c in numbers if is_time(c) and unique[c] > 1), None)
        if along and along != split and along not in (out.get("y") or []) and along != out.get("group"):
            out["x"] = along
    placed = {out.get("x"), out.get("group"), split, *(out.get("y") or [])}
    # A number after "by" is a category too, as in "viability by dose", when it has few enough values for one.
    by = [c for c in by_column(req.said, req, compared(req, columns)) if c in mentioned and (c not in numbers or unique[c] <= CATEGORIES or kind in ("line", "scatter"))]
    measured = kind not in BIO and any(not is_condition(c) for c in drawn)  # a chart that shows a measurement keeps it when a dose is only mentioned
    fixed = {c["name"] for c in columns if measured and is_setting(c)} - {c for m in re.finditer(_OF, req.said, re.IGNORECASE) for c in req.columns(m[1])}
    num = [c for c in mentioned if c in numbers and c not in by and c != skip and (c not in placed or kind in BIO) and (kind in BIO or not _only_given(c, req)) and c not in fixed]
    num = num if kind in BIO else sorted(num, key=is_condition)  # "year on year sales" shows the sales
    cat = [c for c in (*by, *mentioned) if (c in by or c not in numbers) and c != skip and c not in placed]
    cat = list(dict.fromkeys(cat))
    if kind in FLAT:
        if split and (current.get("group") or (apart and current.get("x") not in (*numbers, None))) and current.get("x") and split != current["x"] and "group" not in out:
            out["group"] = split  # beside the categories on x, or in the place of the groups that are there
        elif split and "x" not in out and (not cat or "group" in out):
            out["x"] = split
        elif split:
            out.setdefault("group", split)
        if cat and "x" not in out:
            out["x"] = cat.pop(0)
        if cat and kind != "pie":
            out.setdefault("group", cat[0])
        if num:
            out.setdefault("y", num[:6] if kind == "bar" else num[:1])
    elif kind in ("line", "heatmap"):
        first = next((c for c in by if is_time(c)), next((c for c in by[:1] if c in numbers), None))  # 各地区每年的销售额: along the years, one line for each region
        if kind == "line" and first in cat and "x" not in out:
            out["x"] = first
            cat.remove(first)
        if cat:
            across = out.get("x") or current.get("x")
            timed = len(cat) == 1 and not is_time(cat[0]) and any(is_time(c) and 2 < unique[c] <= CATEGORIES for c in numbers)  # 各组体重折线图: one line for each group
            out.setdefault("group" if kind == "line" and ("x" in out or across in numbers or timed) else "x", cat[0])
            if kind == "line" and len(cat) > 1:
                out.setdefault("group", cat[1])
        if num:
            out.setdefault("y", num[:40 if kind == "heatmap" else 6])
    elif kind == "scatter":
        if by and by[0] in numbers and by[0] in cat and "x" not in out and (num or "y" in out):
            out["x"] = by[0]
            cat.remove(by[0])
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
        # "time to event by group" with an event written as "dead" and "alive"
        events = [c for c in cat if kind == "survival" and c not in by and unique.get(c) == 2 and has(EVENT, c)]
        amounts = [c for c in cat if kind == "dose" and c in numbers and has(AMOUNT, c)]
        for c in (*(c for c in num if kind != "survival" or unique.get(c) == 2 or follow_up(c)), *events, *amounts):
            if has(AMOUNT, c) if kind == "dose" else unique.get(c) != 2:
                out.setdefault("x", c)
            else:
                out.setdefault("y", [c])
        if left := [c for c in cat if c not in events and c not in amounts]:
            out.setdefault("group", left[0])
    if drawn and drawn != list(current.get("y") or []):
        out.setdefault("y", drawn)
    words = r"group(?:ing|s)?(?![a-z])|分组|分层"
    if current.get("group") and (current["group"] in off or any(refused(words, c) and not has(MARK, c) and req.find(words, c) for c in req.clauses)):
        out.setdefault("group", None)
    return out

__all__ = [
    "CATEGORIES",
    "by_column",
    "columns_for",
    "compared",
    "exchanges",
    "follow_up",
    "is_setting",
    "left_out",
    "related",
]
