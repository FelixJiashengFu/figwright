"""Row filters asked for in a sentence, read with text rules ("only A, B", "score >= 20").

A name counts as a value only when the table has it, so "only stage I" keeps the
rows whose stage is "I" and "去掉误差线" is no filter. A value that cannot be
found is reported and nothing is filtered: a filter that drops one of the groups
it was asked for draws a wrong chart that looks right.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .offline_kinds import is_time
from .offline_sentence import QUOTED, Request, has
from .plot_filters import _format_value

# Naming points on the chart, not choosing rows.
TOP_LABELS = (
    r"(?:top_labels|top\s+labels?)\s*(?:=|:|：|to|设为|改为|改成|为|是)?\s*(\d+)"
    r"|(?:label|annotate|show)\s+(?:the\s+)?top\s+(\d+)"
    r"|\btop\s+(\d+)\s*(?:labels?|genes?|hits?|points?|annotations?)"
    r"|(?:label|annotate)\s+(\d+)\s+(?:genes?|hits?|points?)"
    r"|(?:标注|标记|显示)\s*前\s*(\d+)\s*(?:个|项)?"
    r"|前\s*(\d+)\s*个?\s*(?:标签|标注|基因|显著点|点)"
    r"|(?:标注数(?:量)?|标签数(?:量)?|标注点数)\s*(?:=|:|：|设为|改为|改成|为|是)?\s*(\d+)"
)
_INTENT = (
    r"\b(?:filter|subset|only|keep|exclud\w*|without|where|top\s+\d+|first\s+\d+|above|below|greater|less)\b|\bbetween\s+[-+]?\d"
    r"|筛选|过滤|只看|只保留|仅保留|排除|去掉(?!.{0,4}分组).*组|大于|小于|高于|低于|前\s*\d+"
)
_CLEAR = r"(?:clear|remove|reset|no|drop|undo|cancel)\s+(?:(?:all|the|any|my|current)\s+)*filters?(?![a-z])|(?:清除|清空|取消|去掉|删除|删掉|重置|撤销|不要)(?:所有|全部|当前)?的?筛选(?:条件)?"
# Parts of a chart that "without ..." and "only ..." switch, as opposed to groups of rows.
_PART = (
    r"(?:(?:the|any|an?)\s+)?(?:error|group|stat|significan|point|dot|bracket|log\b|linear|confidence|ci\b|band|risk|at[\s-]risk|number|censor|fit|curve|pool|diamond|bars?\b|means?\b|medians?\b|averages?\b|sd\b|sem\b"
    r"|title|legend|grid|label|line|trend|p[\s-]?values?\b|stars?\b|asterisk|regression|hazard|axis|colou?r|误差|显著|散点|数据点|曲线|置信|风险|图例|标题|均值|平均)"
)
# What is no value but the next thing asked for, or not about rows at all: "only A and B, greyscale", "only change the title".
_REQUEST = (
    r"(?<![a-z])(?:charts?|plots?|graphs?|figures?|bars?|box(?:es)?|violins?|lines?|curves?|histograms?|pies?|scatter|heat\s*maps?|error|sd|sem|ci|means?|medians?|averages?|stat\w*|signif\w*"
    r"|tests?|anova|p[\s-]?values?|stars?|asterisks?|points?|dots?|labels?|titles?|legends?|ax[ie]s|scales?|log\w*|linear|colou?r\w*|palettes?|gr[ae]y\w*|mono\w*|black|white|red|blue|green|viridis|okabe|widths?|heights?|mm|cm|inch\w*"
    r"|fonts?|text|sizes?|big\w*|large\w*|small\w*|thick\w*|thin\w*|bold\w*|fit\w*|trend\w*|regress\w*|group\w*|split|sort\w*|filter\w*|add|show|hide|use|make|change|set|draw|display|remove|drop|keep|with|without"
    r"|no|not|none|on|off|true|false|by|it|this|that|between|from|[xy]|rest|same|current|everything|one|two|three|if|when|first|last|top|each|every|please|also|then|grid|background|theme|pool\w*|diamond|risk|censor\w*|hazard|band|bins?|threshold|outliers?)(?![a-z])"
    r"|图|误差|均值|平均|标准|显著|检验|统计|散点|数据点|曲线|线|标[签题注]|轴|坐标|对数|颜?色|灰|黑白|[宽高]度?\s*\d|字[号体]|粗|细|[大小]一?[点些]|拟合|趋势|回归|分组|排序|按|横|纵|改|换|加|去|不|用|显示|画|请|合并|风险|删失|置信|网格|背景|主题|筛选"
)
_NUMBER = r"[+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?"
_SEPARATOR = r"(?:\s*(?:[,，、/&+]|(?<![a-z])(?:and|or|vs\.?|versus)(?![a-z])|以及|和|与|或者?|及|跟))+\s*"
_LEAD = (
    r"\s*(?:[(（\[【]|(?:the|any|all|both|those|only|just|show|plot|draw|display|use|include|rows?|samples?|patients?|groups?|data|values?|where|with|whose|from|for|in|of|is|are)(?![a-z])"
    r"|[:：=]+|为|是|等于|显示|展示|画|看|用|保留|留下|所有|全部|那些|的)\s*"
)
_NOUNS = (
    r"(?:\s*(?:(?:groups?|rows?|samples?|patients?|subjects?|participants?|animals?|mice|rats?|cells?|arms?|levels?|values?|data|conditions?|cohorts?|categor(?:y|ies)|curves?|lines?|bars?|box(?:es)?|violins?)(?![a-z])"
    r"|性(?!别)|[大小]?鼠|组别?|样本|样品|数据|行|类别?|病人|患者|受试者|动物|小鼠|大鼠|细胞|水平|的(?=\s*(?:数据|样本|行|病人|患者|[,，。;；]|$))))*"
)
_UNIT = r"(?:\s*(?:[nµμmp]?M|[nµμmk]?g(?:/(?:m?L|kg))?|m?L|hours?|hrs?|h|days?|d|weeks?|months?|years?|minutes?|min|s|%|小时|天|周|个?月|年|岁|分钟|度)(?![a-z]))?"
_DROP_AFTER = r"除外|去掉|去除|剔除|排除|删掉|删除|移除|不要|隐藏|拿掉"
_END = (
    rf"(?=\s*(?:$|[,，、;；。:：.!?！？)）\]】\n&+/]|(?:and|or|with|without|in|for|on|by|as|using|from|only|please|plus|then|but|at|when|where|across|over|is|are|out|vs|versus|excluded|removed|omitted|dropped|hidden)(?![a-z])"
    rf"|以及|和|与|或|及|跟|并|再|然后|同时|且|但|用|画|做|来|了|吧|这|那|都|全|以外|之外|外|除外|按|显示|{_DROP_AFTER}))"
)
# "only" and "exclude" always mean rows, so a value that is not found is reported; the other words may mean a part of the chart.
_VERBS = (
    r"(?P<out>(?<![a-z])exclud(?:e|ing)(?![a-z])|排除)"
    r"|(?P<maybe_out>(?<![a-z])(?:filter\s+out|without|no|not|remove|drop|hide|omit|delete|except(?:\s+for)?|other\s+than|all\s+(?:[a-z]+\s+){0,2}but|leav(?:e|ing)\s+out|get\s+rid\s+of|don['’]?t\s+(?:show|plot|draw|use|include))(?![a-z])"
    r"|去掉|去除|剔除|删掉|删除|移除|隐藏|拿掉|除了?|不要|不(?:画|看|用|显示|包括|包含|含|取))"
    r"|(?P<only>(?<![a-z])only(?![a-z])|[只仅](?:保留|看|留))"
    r"|(?P<maybe_only>(?<![a-z])(?:just|keep|restrict(?:ed)?\s+to|limit(?:ed)?\s+to|filter\s+(?:to|for|by))(?![a-z])|[只仅](?:画|要|显示|展示|用|取|分析|比较|绘制|选|有|包括)?|保留|留下|筛选出?)"
)
_DROP_VERB = rf"(?:{_VERBS.partition('|(?P<only>')[0]})"
_AT_LEAST = r">=|≥|not\s+(?:below|under|less\s+than|lower\s+than)|at\s+least|no\s+less\s+than|(?:greater|more)\s+than\s+or\s+equal\s+to|大于(?:或)?等于|不小于|不低于|不少于|至少"
_AT_MOST = r"<=|≤|not\s+(?:above|over|more\s+than|greater\s+than|higher\s+than)|at\s+most|no\s+more\s+than|less\s+than\s+or\s+equal\s+to|小于(?:或)?等于|不大于|不高于|不超过|至多|最多"
_MORE = r">|above|over(?!\s*\d+(?:\.\d+)?\s*(?:days?|weeks?|hours?|months?|years?|min))|(?:greater|more|higher)\s+than|大于|高于|超过"
_LESS = r"<|below|under|(?:less|lower|fewer)\s+than|小于|低于|不足"
_COMPARE = rf"\s*(?:(?:is|are|was|值|的值|为)\s*)?(?:(?P<ge>{_AT_LEAST})|(?P<le>{_AT_MOST})|(?P<gt>{_MORE})|(?P<lt>{_LESS}))\s*(?P<n>{_NUMBER})"


@dataclass
class Found:
    """What the sentence says about rows."""

    rules: list[dict] | None = None  # None: nothing; an empty list: take the filters away
    clear: bool = False  # the filters that are there go first
    unread: bool = False  # a filter was asked for in words these rules do not cover
    notes: list[str] = field(default_factory=list)
    rest: str = ""  # the request without the filters, columns as marker characters


@dataclass
class _Item:
    value: str
    column: int | None  # the column named beside it
    holders: dict[int, list[str]]  # column number: how the table writes the value


class _Reader:
    """The sentence next to the values of the table."""

    def __init__(self, req: Request, text: str, columns: list[dict], current: dict):
        self.text, self.columns = text, columns
        self.spans = {a: (b, i) for a, b, i in req.spelled(req.marked)[1]}
        low = text.casefold()
        for i, c in enumerate(columns):  # "stages I and II" and "batches" name the column too
            name = str(c["name"])
            if len(name) > 2 and name.casefold().removesuffix("y") in low:
                for m in re.finditer(rf"(?<![a-z0-9_])(?:{re.escape(name)}e?s|{re.escape(name.removesuffix('y'))}ies)(?![a-z0-9_])", text, re.IGNORECASE):
                    self.spans.setdefault(m.start(), (m.end(), i))
        on_chart = [current.get("group"), current.get("x")]
        self.near = [i for name in on_chart for i, c in enumerate(columns) if name and c["name"] == name]
        self.checked: set[int] = set()  # columns whose every value is known
        self.numbers: dict[int, set[str]] = {}
        spellings: dict[str, dict[int, list[str]]] = {}
        for i, c in enumerate(columns):
            seen = list(dict.fromkeys(_format_value(v, True) if c.get("type") == "number" else str(v) for v in c.get("values") or c.get("examples") or []))
            # Examples are cut at 40 characters, and examples of numbers are rounded.
            if "values" in c or (c.get("type") != "number" and len(seen) >= int(c.get("unique") or 0) and all(len(v) < 40 for v in seen)):
                self.checked.add(i)
            if c.get("type") == "number":
                self.numbers[i] = set(seen)
                continue
            for value in seen:
                short = re.sub(r"(?<=\S)组$|\s+group$", "", value, flags=re.IGNORECASE)
                for written in {value, short if short not in seen else value}:
                    if written.strip() and re.split(r"[\s_-]", written.strip())[0].casefold() in low:
                        spellings.setdefault(self.fold(written), {}).setdefault(i, []).append(value)
        self.spellings = spellings
        words = [r"[\s_-]+".join(map(re.escape, w.split(" "))) for w in sorted(spellings, key=len, reverse=True)]
        body = "|".join(rf"{'(?<![a-z0-9_])' if re.match('[a-z0-9_]', w, re.IGNORECASE) else ''}{w}{'(?![a-z0-9_])' if re.search('[a-z0-9_]$', w, re.IGNORECASE) else ''}" for w in words)
        self.known = re.compile(body or "(?!)", re.IGNORECASE)

    @staticmethod
    def fold(value: str) -> str:
        return re.sub(r"(?<=\w)[\s_-]+(?=\w)", " ", value.strip()).casefold()

    def match(self, pattern: str, pos: int) -> re.Match | None:
        return re.compile(pattern, re.IGNORECASE).match(self.text, pos)

    def ends(self, pos: int) -> bool:
        """Whether a value may stop here: "a" in "without a legend" is no value."""
        possessive = self.match(r"\s*的\s*", pos)  # "Control 的体重"
        return bool(self.match(_END, pos)) or bool(possessive and possessive.end() in self.spans)

    def holders(self, written: str) -> dict[int, list[str]]:
        """Which columns hold a value, and the value as each writes it. The same letters win over the same word in other letters."""
        found = self.spellings.get(self.fold(written), {})
        return {i: [v for v in values if v == written] or values for i, values in found.items()}

    def value(self, pos: int, column: int | None) -> tuple[_Item, int] | None:
        if m := self.match(QUOTED, pos):
            inner = m.group()[1:-1].strip()
            holders = self.holders(inner)
            if column in self.numbers and re.fullmatch(_NUMBER, inner, re.IGNORECASE):
                holders = self.number(inner, column)
            return (_Item(inner, column if column in holders else None, holders), m.end()) if holders else None
        if (m := self.match(rf"第\s*(?P<n>{_NUMBER})\s*(?:天|日|周|个?月|年|小时)|(?:day|week|month|year|hour)\s+(?P<n2>{_NUMBER})", pos)) and self.ends(m.end()):
            number = m.group("n") or m.group("n2")
            holders = {i: values for i, values in self.number(number, None).items() if is_time(self.columns[i]["name"])}
            if holders:
                return _Item(m.group(), None, holders), m.end()
        if m := self.match(_NUMBER, pos):
            holders = self.number(m.group(), column)
            end = self.match(_UNIT + _NOUNS, m.end()).end()
            unchecked = column in self.numbers and column not in self.checked
            if (holders or unchecked) and self.ends(end):
                return _Item(m.group(), column if unchecked or column in holders else None, holders), end
        if m := self.known.match(self.text, pos):
            end = self.match(_NOUNS, m.end()).end()
            holders = self.holders(m.group())
            after = self.spans.get(self.match(r"\s*", end).end())
            if after and after[1] in holders:  # "the Control and High treatments"
                return _Item(m.group(), after[1], holders), after[0]
            if self.ends(end):
                return _Item(m.group(), column if column in holders else None, holders), end
        return None

    def number(self, written: str, column: int | None) -> dict[int, list[str]]:
        """A number is a value of the column named beside it, or else of the columns on the chart, or else of one with few different values."""
        value = _format_value(written, True)
        if column in self.numbers:
            return {column: [value]} if value in self.numbers[column] else {}
        have = [i for i, values in self.numbers.items() if value in values and column is None]
        return {i: [value] for i in [i for i in have if i in self.near] or [i for i in have if i in self.checked and len(self.numbers[i]) <= 20]}

    def idle(self) -> str | None:
        """A value of the table that is written just as there, and that no filter took: "time course for B1"."""
        for m in self.known.finditer(self.text):
            in_name = any(a <= m.start() < b for a, (b, _) in self.spans.items())
            if len(m.group()) > 1 and not in_name and not re.fullmatch(_REQUEST, m.group(), re.IGNORECASE) and any(m.group() in values for values in self.holders(m.group()).values()):
                return m.group()
        return None

    def unchecked(self, items: list[_Item], column: int | None) -> list[int]:
        """The columns a name that was not found may still belong to, because not all their values are known here."""
        near = [i for i in self.near if i not in self.numbers]
        beside = [i for item in items for i in (item.holders if item.column is None else [item.column])]
        every = [i for i in range(len(self.columns)) if i not in self.numbers]
        among = [column] if column is not None else beside or [i for i in near if i not in self.checked] or every
        return [i for i in dict.fromkeys(among) if i not in self.checked and i not in self.numbers]

    def values(self, pos: int, column: int | None = None) -> tuple[list[_Item], list[str], int]:
        """The values listed from ``pos``, the names there that are no value, and where the list ends."""
        items: list[_Item] = []
        unknown: list[str] = []
        limit = m.start() if (m := re.compile(r"[;；。\n]|\.(?:\s|$)").search(self.text, pos)) else len(self.text)
        stop = pos
        if m := self.match(r"\s*(?:and|和|且)(?![a-z])", pos):
            pos = m.end()
        while pos < limit:
            pos = self.match(r"\s*", pos).end()
            if hit := self.value(pos, column):
                item, pos = hit
                items.append(item)
                stop = pos
            elif pos in self.spans:
                pos, column = self.spans[pos]
                continue
            elif (m := self.match(_LEAD, pos)) and m.end() > pos:
                pos = m.end()
                continue
            else:
                piece = re.split(rf"{_SEPARATOR}|{_VERBS}", self.text[pos:limit], maxsplit=1, flags=re.IGNORECASE)[0]
                if not piece.strip() or has(_REQUEST, piece):
                    break
                raw = piece.strip(" '\"“”「」『』").strip()
                if maybe := self.unchecked(items, column):
                    items.append(_Item(raw, maybe[0] if len(maybe) == 1 else None, {i: [] for i in maybe} if len(maybe) > 1 else {}))
                else:
                    unknown.append(raw)
                pos += len(piece)
                stop = pos
            m = self.match(_SEPARATOR, pos)
            if not m:
                break
            pos = m.end()
        return items, unknown, min(stop, limit)


def _place(reader: _Reader, op: str, items: list[_Item], notes: list[str]) -> list[dict]:
    """The filters for some values. Without its column's name a value belongs to the column on the chart, or to the only column that has it."""
    names = [c["name"] for c in reader.columns]
    loose = [item for item in items if item.column is None and item.holders]
    common = set.intersection(*(set(item.holders) for item in loose)) if loose else set()
    out: dict[int, list[str]] = {}
    for item in items:
        column = item.column
        if column is None and item.holders:
            choices = sorted(common or item.holders)
            near = [i for i in dict.fromkeys(reader.near) if i in choices]
            if len(choices) > 1 and len(near) != 1:
                where = ", ".join(names[i] for i in choices[:6])
                notes.append(f"offline demo: no filter was added, because '{item.value}' may belong to several columns: {where}. Write the column in front of it, for example '{names[choices[0]]} {item.value}'.")
                return []
            column = (near or choices)[0]
        if column is None:
            continue
        if not item.holders.get(column):
            notes.append(f"offline demo: the filter uses '{item.value}' as it was typed. Not all values of {names[column]} could be checked, so look at how many rows are left.")
        out.setdefault(column, []).extend(item.holders.get(column) or [item.value])
    return [{"column": names[i], "op": op, "values": list(dict.fromkeys(values))} for i, values in out.items()]


def _ranges(reader: _Reader, i: int, start: int, end: int) -> tuple[dict | None, int, int, list[str]]:
    """``score >= 20``, ``10 < dose < 100`` and ``score between 5 and 10``: the rule, where its words are, and limits that were meant to be left out."""
    name = reader.columns[i]["name"]
    if m := reader.match(rf"\s*(?:is\s+)?(?:between|介于|在)\s*(?P<a>{_NUMBER})\s*(?:and|to|~|-|–|—|到|和|至)\s*(?P<b>{_NUMBER})\s*(?:之间)?", end):
        low, high = sorted((float(m.group("a")), float(m.group("b"))))
        return {"column": name, "op": "range", "min": low, "max": high}, start, m.end(), []
    low = high = None
    strict = []
    if m := re.search(rf"(?P<n>{_NUMBER})\s*(?:(?P<ge><=|≤)|(?P<gt><)|(?P<le>>=|≥)|(?P<lt>>))\s*$", reader.text[:start], re.IGNORECASE):
        number, start = float(m.group("n")), m.start()
        low, high = (number, None) if m.group("ge") or m.group("gt") else (None, number)
        strict += [m.group("n")] if m.group("gt") or m.group("lt") else []
    while m := reader.match((r"\s*(?:[,，]|and|but|且|并且|而且|但)?" if low is not None or high is not None else "") + _COMPARE, end):
        number, end = float(m.group("n")), m.end()
        if m.group("ge") or m.group("gt"):
            low = number
        else:
            high = number
        strict += [m.group("n")] if m.group("gt") or m.group("lt") else []
    if low is None and high is None:
        return None, start, end, []
    return {"column": name, "op": "range", "min": low, "max": high}, start, end, strict


def _top(reader: _Reader, current: dict) -> tuple[dict | None, int, int] | None:
    """``top 10 rows``, ``top 10 by score``, ``first 3 groups`` and ``前 10 行``. The rule is None when something else is counted, such as "first 3 days"."""
    m = re.search(r"(?<![a-z])(?:top|first)\s+(\d+)(?![a-z0-9.%])|前\s*(\d+)", reader.text, re.IGNORECASE)
    count = int(m.group(1) or m.group(2)) if m else 0
    if not count:
        return None
    start, end = m.span()
    column = by = None
    unit = reader.match(r"\s*(?:(?P<group>groups?|categor(?:y|ies)|个?分?组|个?类别?)|rows?|records?|samples?|个?样本|行|条)(?![a-z])", end)
    after = reader.spans.get(reader.match(r"\s*个?\s*", end).end())
    if unit:
        end = unit.end()
        if unit.group("group"):
            column = current.get("group") or current.get("x") or next((c["name"] for c in reader.columns if c.get("type") != "number"), None)
    elif after:
        end, column = after[0], reader.columns[after[1]]["name"]
    elif not reader.ends(end):
        return None, start, end
    for a, (b, i) in reader.spans.items():
        if i not in reader.numbers:
            continue
        between = reader.text[b:start]
        if lead := re.fullmatch(r"\s*(?:(?:ranked|sorted|ordered)\s+)?by\s+(?:the\s+)?|\s*按照?\s*", reader.text[end:a], re.IGNORECASE) if a >= end else None:
            by, end = reader.columns[i]["name"], b
        elif a < start and re.fullmatch(r"\s*(?:从[大高]到[小低]|降序)?(?:排[序列]?)?后?的?(?:最[高大]的?)?[取选]?\s*", between):
            lead = re.search(r"按照?\s*$", reader.text[:a])  # 按 score 取前 10 行, or score 最高的前 10 行
            if lead or "最" in between:
                by, start = reader.columns[i]["name"], lead.start() if lead else a
    return {"op": "top_n", "n": count, "column": column, "by": by}, start, end


_COLUMN_IS = (
    r"\s*(?:(?P<out>!=|<>|≠|(?:(?:is|are)\s+)?not(?:\s+in)?(?![a-z])|isn['’]t|不是|不为|不等于|不属于|不含|不包括|不要|排除|去掉|去除|剔除|except(?![a-z])|without(?![a-z]))"
    r"|(?P<sure>==?)|[:：]|(?:is|are|in|equals?(?:\s+to)?)(?![a-z])|为|是|等于|属于|[只仅](?:保留|看|留|画|要|取|选)?)\s*"
)
# Around "stage I and II" with no verb, these words and the names of columns still mean the rows of these stages; "skip stage I" does not.
_PLAIN = r"(?:\s*(?:(?:please|the|show|plot|draw|display|use|data|rows?|samples?|patients?|groups?|with|where|for|from|in|of|at|and)(?![a-z])|画|看|显示|用|请|的|且))*\s*"
_AGAIN = r"(?:取消|撤销|不再|(?<![组性类级区])别再?|(?<![a-z])(?:undo|cancel|stop|no\s+longer))\s*$"
# "the colour of compound B" and "label stage I" name a part of the chart, not a choice of rows.
_ABOUT_LOOKS = r"colou?r|highlight|label|rename|call|legend|title|order|bold|thick|dash|颜色|突出|标注|标签|改名|图例|标题|顺序|加粗"


def parse_filters(req: Request, columns: list[dict], current: dict | None, *, thresholds: str = "") -> Found:
    """Common filter wordings. ``thresholds`` matches the columns whose limits are cut-offs of the chart (volcano plots), not filters."""
    current = current or {}
    # "label the top 5" names points; it does not leave five rows. Blanks keep every position.
    text = re.sub(TOP_LABELS, lambda m: " " * len(m.group()), req.plain, flags=re.IGNORECASE)
    out = Found(rest=req.marked)
    cuts: list[tuple[int, int]] = []
    seen: list[tuple[int, int]] = []  # understood, though no filter
    reader = _Reader(req, text, columns, current)

    def take(a: int, b: int) -> None:
        cuts.append((a, b))
        reader.text = reader.text[:a] + " " * (b - a) + reader.text[b:]

    if m := has(_CLEAR, text):
        out.clear = True
        take(*m.span())
    rules: list[dict] = []
    unknown: list[str] = []
    for a, (b, i) in sorted(reader.spans.items()):
        if i in reader.numbers:
            rule, start, end, strict = _ranges(reader, i, a, b)
            if not rule or (thresholds and has(thresholds, columns[i]["name"]) and not has(_VERBS, reader.text[:a])):
                continue
            low, high = rule["min"], rule["max"]
            lead = re.search(rf"(?:(?:{_VERBS}|(?<![a-z])(?:where|with|whose|the|rows?|samples?|patients?|values?)(?![a-z])|[且的])\s*)+$", reader.text[:start], re.IGNORECASE)
            if lead and has(rf"(?:{_VERBS})", lead.group()) and re.match(_DROP_VERB, lead.group(), re.IGNORECASE):
                # "exclude score > 20" keeps the rest: score up to 20.
                low, high, strict = high, low, [] if strict else [str(limit) for limit in (low, high) if limit is not None]
                rule.update(min=low, max=high)
            if low is not None and high is not None and (low > high or (lead and re.match(_DROP_VERB, lead.group(), re.IGNORECASE))):
                out.unread = True  # no single range holds what is left
                take(lead.start() if lead else start, end)
                continue
            for limit in strict:
                if _format_value(limit, True) in reader.numbers[i]:
                    out.notes.append(f"offline demo: rows where {columns[i]['name']} is exactly {_format_value(limit, True)} were kept too, because a range filter includes its ends. Change the limit in the Filter panel to leave them out.")
            earlier = next((r for r in rules if r["column"] == rule["column"]), None)
            if earlier:  # "dose > 1 and dose < 10"
                earlier.update({k: v for k, v in rule.items() if k in ("min", "max") and v is not None})
            else:
                rules.append(rule)
            take(lead.start() if lead else start, end)
    top = _top(reader, current)
    if top:
        rule, start, end = top
        out.unread = rule is None
        if rule:
            rules.append(rule)
            take(start, end)

    def clause_end(pos: int) -> int:
        return next((at for at in range(pos, len(reader.text)) if reader.text[at] in ",，;；。\n"), len(reader.text))

    def listed(op: str, start: int, pos: int, column: int | None = None, sure: bool = False) -> list[str]:
        """Take the values listed from ``pos`` as a filter, if one of them is known or a filter was plainly meant. Returns the names that are no value."""
        items, names, end = reader.values(pos, column)
        if any(any(item.holders.values()) for item in items) or (sure and (items or names)):
            unknown.extend(names)
            rules.extend([] if names else _place(reader, op, items, out.notes))
            take(start, end)
        return names

    # 把 Low 去掉, "Control and High only", "leave Low out"
    end = 0
    for m in reader.known.finditer(text):
        if m.start() < end or reader.text[m.start():m.end()] != m.group():
            continue
        before = reader.text[: m.start()].rstrip()
        start, column = next(((a, i) for a, (b, i) in reader.spans.items() if b == len(before)), (m.start(), None))
        before = reader.text[:start]
        if re.search(rf"(?:{_VERBS})\s*(?:the\s+)?$", before, re.IGNORECASE):
            continue
        items, names, end = reader.values(m.start(), column)
        left_out = reader.match(rf"\s*(?:都|全部?)?\s*(?:{_DROP_AFTER})[了吧]?(?=\s*(?:$|[,，。;；.\n]|并|再))|\s+(?:(?:is|are)\s+)?(?:excluded|removed|omitted|dropped|left\s+out)(?![a-z])", end)
        lead = re.search(r"(?:[把将]|(?<![a-z])(?:leave|take|filter)(?![a-z]))\s*(?:the\s+)?$", before, re.IGNORECASE)
        left_out = left_out or (lead and reader.match(r"\s+out(?![a-z])", end))
        kept = reader.match(r"\s+only(?![a-z])", end)
        if any(any(item.holders.values()) for item in items) and not names and (left_out or kept):
            rules.extend(_place(reader, "not_in" if left_out else "in", items, out.notes))
            take(lead.start() if lead else start, (left_out or kept).end())
    for a, (b, i) in sorted(reader.spans.items()):
        if reader.text[a:b] != text[a:b]:
            continue
        if m := reader.match(_COLUMN_IS, b):
            listed("not_in" if m.group("out") else "in", a, m.end(), i, sure=bool(m.group("sure")))
        elif (lead := re.search(r"(?:(?<![a-z])(?:for|in|within|at|from)\s+(?:the\s+)?|[在对])\s*$", reader.text[:a], re.IGNORECASE)) and not has(_ABOUT_LOOKS, re.split(r"[,，;；。\n]", reader.text[:a])[-1]):
            listed("in", lead.start(), a)
    for m in re.finditer(_VERBS, text, re.IGNORECASE):
        if reader.text[m.start():m.end()] != m.group():
            continue
        if again := re.search(_AGAIN, reader.text[: m.start()], re.IGNORECASE):  # "取消只看对照组"
            out.unread = True
            take(again.start(), clause_end(m.end()))
            continue
        out_of = bool(m.group("out") or m.group("maybe_out"))
        names = listed("not_in" if out_of else "in", m.start(), m.end(), sure=bool(m.group("out") or m.group("only")))
        a_column = reader.match(rf"(?:{_LEAD})*\s*", m.end()).end() in reader.spans
        if not has(r"filter|restrict|limit|筛选", m.group()) and (a_column or not (out_of or names)):
            seen.append(m.span())  # "only bars", "keep the title", "exclude viability"
        elif names and m.group("maybe_only") and not has("just", m.group()):
            out.unread = True
    for a, (b, i) in sorted(reader.spans.items()):  # "stage I and II" by itself
        if reader.text[a:b] != text[a:b] or not reader.value(reader.match(r"\s*", b).end(), i):
            continue
        start = max(reader.text.rfind(c, 0, a) for c in ",，;；。\n") + 1
        before = reader.text[start:a]
        for c, (d, _) in reader.spans.items():
            if start <= c < a:
                before = before[: c - start] + " " * (d - c) + before[d - start :]
        if re.fullmatch(_PLAIN, before, re.IGNORECASE):
            items, names, end = reader.values(a)
            if not names and all(item.column is not None for item in items) and reader.match(r"\s*(?:$|[,，;；。.\n]|(?:by|with|using|over)(?![a-z])|按|的)", end):
                listed("in", a, a)
    if rules:
        reader.text = re.sub(r"(?<![a-z])(?:filter(?:ed)?|subset)(?:\s+(?:to|by|for|on))?(?![a-z])|筛选出?", lambda m: " " * len(m.group()), reader.text, flags=re.IGNORECASE)
    elif m := has(r"(?<![a-z])filter\w*|筛选|过滤", reader.text):  # nothing in "filter by treatment" is a new axis
        out.unread = True
        take(m.start(), clause_end(m.end()))

    out.rest = _without(req, cuts)
    if unknown or (rules and any(note.startswith("offline demo: no filter was added") for note in out.notes)):
        # One name that is not there would leave out rows that were asked for.
        out.notes, out.unread = [n for n in out.notes if n.startswith("offline demo: no filter was added")], False
        if unknown:
            out.notes.insert(0, f"offline demo: no filter was added, because the table has no value called {', '.join(dict.fromkeys(unknown))}. Check the spelling, write the column in front of the value, or choose the values in the Filter panel.")
        return out
    out.rules = rules or None
    idle = reader.idle()
    if idle:
        out.notes.append(f"offline demo: nothing was done with '{idle}'. To draw only these rows, write 'only {idle}'; to leave them out, write 'exclude {idle}'.")
    for a, b in seen:
        reader.text = reader.text[:a] + " " * (b - a) + reader.text[b:]
    # "without error bars" is no filter; "exclude outliers" is one that these rules do not cover.
    left = re.sub(rf"\b(?:no|without|remove|only|keep)\s+{_PART}\w*", "", reader.text, flags=re.IGNORECASE)
    out.unread = not idle and (out.unread or has(_INTENT, left) is not None)
    return out


def _without(req: Request, cuts: list[tuple[int, int]]) -> str:
    """The request without some stretches of ``plain``, which become breaks between clauses."""
    out, pos = "", 0
    for char in req.marked:
        size = len(req.spelled(char)[0])
        if any(a <= pos < b for a, b in cuts):
            out += "" if out.endswith("\n") else "\n"
        else:
            out += char
        pos += size
    return out


def merge_filters(old: list[dict], new: list[dict]) -> list[dict]:
    """New filters beside the ones that are there. Another choice for the same column replaces the earlier one, except that exclusions add up."""
    out = [dict(rule) for rule in old]
    for rule in new:
        same = next((r for r in out if r["op"] == rule["op"] and (rule["op"] == "top_n" or r.get("column") == rule["column"])), None)
        if same is None:
            out.append(rule)
        elif rule["op"] == "not_in":
            same["values"] = list(dict.fromkeys([*same["values"], *rule["values"]]))
        else:
            limits = {k: rule[k] if rule[k] is not None else same.get(k) for k in ("min", "max") if k in rule}  # "score > 5", then "score < 10"
            fits = None in limits.values() or not limits or limits["min"] <= limits["max"]
            same.update(rule | limits if fits else rule)
        if rule["op"] == "in":  # what was left out before may be asked for now
            out = [r for r in out if not (r["op"] == "not_in" and r["column"] == rule["column"])]
    return out
