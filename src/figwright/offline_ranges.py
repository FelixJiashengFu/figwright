"""Limits on numbers in a sentence ("score >= 20", "年龄40到60岁", "the first 20 patients"), for :mod:`figwright.offline_filters`.

Range filters are combined with "and" and include their ends. What they cannot
say (one group or another, the rows outside an interval, the lowest ten) is
reported and no filter is added.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .offline_kinds import is_condition, is_time
from .offline_sentence import has
from .offline_values import _GROUPED, DROP_VERB, EITHER, LEFT_OUT, NOUNS, NUMBER, TIMES, UNIT, VERBS, Found, Item, Reader
from .plot_filters import _format_value

_SCALES = {"k": 1e3, "thousand": 1e3, "million": 1e6, "百": 1e2, "千": 1e3, "万": 1e4, "百万": 1e6, "千万": 1e7, "亿": 1e8}
_SCALE = r"(?:\s*(?:k|thousand|million|百万|千万|亿|万|千|百)(?![a-z]))?"
# "1，000", "1 000", "24,5", "10^3" and "2021-05": the number is not finished, and half of it would be a wrong limit.
_GOES_ON = r"[,，'’]\d|[,，]\s*\d+\s*(?:$|[,，;；。])|[ \u00a0\u2009\u202f]\d{3}(?![\d.])|\s*[\^*×±]|[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]|[/:.]\d|\s*[-–—~～]\s*\d|\s*(?:到|至|to\s)\s*\d"
_AT_LEAST = r">=|≥|not\s+(?:below|under|less\s+than|lower\s+than)|at\s+least|no\s+less\s+than|(?:greater|more|higher)\s+than\s+or\s+equal\s+to|大于(?:或)?等于|不小于|不低于|不少于|至少"
_AT_MOST = r"<=|≤|not\s+(?:above|over|more\s+than|greater\s+than|higher\s+than)|at\s+most|no\s+more\s+than|(?:less|lower)\s+than\s+or\s+equal\s+to|up\s+to|小于(?:或)?等于|不大于|不高于|不超过|不多于|至多|最多"
_MORE = r">|above|exceed(?:s|ing)?|beyond|(?:greater|more|higher|older|later|longer|larger|bigger)\s+than|大于|高于|超过|多于|晚于|长于"
_LESS = r"<|below|under|(?:less|lower|fewer|younger|earlier|shorter|smaller)\s+than|小于|低于|不足|不到|少于|早于|短于"
_LONG = rf"over(?!\s*{NUMBER}\s*{TIMES})"  # "viability over 24 hours" is a time course
# These are limits only beside a column of times or ages: "expression from 3 experiments" is none.
_WHEN = {"ge": "|since|starting\\s+(?:from|at|in)|from|自|从", "le": "|until|till|截至|直到", "gt": "|over|after", "lt": "|before"}
_UP = r"\+|\s*(?:and|or|&)\s*(?:above|over|older|more|up|higher|greater|later|larger|longer|beyond)(?![a-z])|\s+(?:upwards?|onwards?)(?![a-z])|\s*[及或和]?其?(?:以上|往上|起)"
_DOWN = r"\s*(?:and|or|&)\s*(?:below|under|younger|less|fewer|lower|earlier|smaller|shorter)(?![a-z])|\s*[及或和]?其?(?:以下|以内|往下|为止)"
_IS = r"\s*(?:(?:is|are|was|were|值|的值|为|的)\s*)?"
# "highlight BMI > 30" and "年龄大于60的标红" leave all rows in the chart.
_MARKED = r"(?:(?<![a-z])(?:highlight|label|annotat|mark|circl|colou?r)\w*|标[出红注记]|突出|高亮|圈出)\s*(?:the\s+|all\s+)*"
_MARK_AFTER = rf"\s*(?:用|以)?\s*(?:{_MARKED}|[红蓝绿灰]色|in\s+(?:red|blue|green|gr[ae]y|bold)(?![a-z]))"
# What may stand in front of a condition: "exclude all patients with", "把".
_BEFORE = (
    rf"(?:(?:{VERBS}|(?<![a-z])(?:where|with|whose|having|the|those|all|any|rows?|samples?|patients?|subjects?|participants?|animals?|mice|cells?|people|points?|dots?|values?|data|who|have|has|are|is|show|plot|draw|only|please)(?![a-z])|[且的把将])\s*)+$"
)
_WHO = r"(?:\s*(?:的|者|人|点|points?(?![a-z])|dots?(?![a-z])))*" + NOUNS + r"\s*的?"

Bound = tuple[float, bool] | None  # the limit, and whether the rows at the limit itself were meant to go


def _num(name: str) -> str:
    return rf"[$€£¥]?(?P<{name}>(?:{_GROUPED}|{NUMBER}){_SCALE})"


def _amount(text: str) -> float:
    m = re.fullmatch(r"(.*?[\d.])\s*([a-z\u4e00-\u9fff]*)", text.replace(",", ""), re.IGNORECASE)
    return round(float(m.group(1)) * _SCALES.get(m.group(2).lower(), 1.0), 12)


@dataclass
class _Limits:
    """What is said beside one column. More than one part means "below 18 or above 30"."""

    column: int
    parts: list[tuple[Bound, Bound]]
    start: int
    end: int
    bad: bool = False  # a limit that cannot be read in full


def _tighter(a: Bound, b: Bound, low: bool) -> Bound:
    if not a or not b:
        return a or b
    return max(a, b) if low else min(a, b, key=lambda bound: (bound[0], not bound[1]))


def _one(reader: Reader, i: int, pos: int, bare: bool = True) -> tuple[Bound, Bound, int, bool] | None:
    """One condition at ``pos``: its limits, where it ends, and whether a number in it goes on. ``bare`` allows "40-60"."""
    name = str(reader.columns[i]["name"])
    timed = is_time(name) or has(r"(?<![a-z])(?:age|duration|latency|follow[\s_-]?up)(?![a-z])|年龄|病程|时长|周期", name)

    def fits(m: re.Match) -> bool:
        """ "viability 24-48 h" is about the time, and "expression 3-5 fold" is no limit."""
        after = reader.match(_WHO, m.end()).end()
        return (timed or not has(rf"\d\s*{TIMES}", m.group())) and (after > m.end() or reader.ends(after) or reader.match(r"\s*\d", after))

    m = bare and reader.match(
        rf"{_IS}(?P<lead>(?:between|from|within|in(?:\s+the\s+range(?:\s+of)?)?|rang(?:e|ing)(?:\s+(?:of|from))?|[:：=]|介于|从|在)\s*)?{_num('a')}{UNIT}"
        rf"\s*(?P<join>and(?![a-z])|to(?![a-z])|through|till|until|~|～|-|–|—|\.\.+|到|至|和|与)\s*{_num('b')}{UNIT}(?P<within>\s*(?:之间|以内|的?范围内?))?", pos)
    if m and fits(m) and (m["join"].lower() not in ("and", "和", "与") or has("between|介于", m["lead"] or "") or m["within"]):
        low, high = sorted((_amount(m["a"]), _amount(m["b"])))
        again = reader.match(rf"\s*(?:[,，、]|and|or|和|或)\s*{NUMBER}\s*(?:to|-|–|~|到|至)\s*{NUMBER}", m.end())  # "18-25 and 30-35"
        bad = bool(reader.match(_GOES_ON, m.end("b")) or again or (m["b"][-1].isalnum() and not m["b"][-1].isdigit() and m["a"][-1].isdigit()))  # "1-2万"
        return (low, False), (high, False), m.end(), bad
    if (m := reader.match(rf"{_IS}(?:(?:from|since|at|从|自|在)\s*)?{_num('n')}{UNIT}(?:(?P<up>{_UP})|(?P<down>{_DOWN})|\s*(?:(?P<after>[之以]后)|(?P<before>[之以]前)))", pos)) and fits(m):
        bound = (_amount(m["n"]), bool(m["after"] or m["before"]))
        return (bound, None, m.end(), False) if m["up"] or m["after"] else (None, bound, m.end(), False)
    when = _WHEN if timed else {"ge": "", "le": "", "gt": f"|{_LONG}", "lt": ""}
    m = reader.match(rf"{_IS}(?P<how>(?P<ge>{_AT_LEAST}{when['ge']})|(?P<le>{_AT_MOST}{when['le']})|(?P<gt>{_MORE}{when['gt']})|(?P<lt>{_LESS}{when['lt']}))\s*{_num('n')}{UNIT}", pos)
    if not m or (not timed and has(rf"\d\s*{TIMES}$", m.group()) and m["how"][0].isalpha() and any(is_time(c["name"]) for c in reader.columns)):
        return None  # "viability up to 24 h" limits the time
    bound = (_amount(m["n"]), bool(m["gt"] or m["lt"]))
    bad = bool(reader.match(_GOES_ON, m.end("n")))
    return (bound, None, m.end(), bad) if m["ge"] or m["gt"] else (None, bound, m.end(), bad)


def _read(reader: Reader, i: int, start: int, end: int) -> _Limits | None:
    """The limits written around the column between ``start`` and ``end``."""
    parts: list[tuple[Bound, Bound]] = []
    low: Bound = None
    high: Bound = None
    bad, behind = False, end
    if m := re.search(rf"{_num('n')}{UNIT}\s*(?:(?P<ge><=|≤)|(?P<gt><)|(?P<le>>=|≥)|(?P<lt>>))\s*$", reader.text[max(0, start - 60) : start], re.IGNORECASE):  # 12 < dose
        bound = (_amount(m["n"]), bool(m["gt"] or m["lt"]))
        start, behind = max(0, start - 60) + m.start(), None  # "2019 <= sales" is about the sales
        bad = bool(re.search(r"\d[,，.' ]$", reader.text[max(0, start - 2) : start]))
        low, high = (bound, None) if m["ge"] or m["gt"] else (None, bound)
    while True:
        said = low or high
        either = reader.match(rf"\s*[,，]?\s*{EITHER}\s*", end) if said else None
        found = _one(reader, i, either.end()) if either else None
        if found:
            parts.append((low, high))
            low = high = None
        else:
            both = reader.match(r"\s*(?:[,，]\s*)?(?:(?:and|but)(?![a-z])|并?且|而且|但)?\s*" if said else "", end)
            found = _one(reader, i, both.end(), bare=not said)
        if not found:
            break
        low, high, end, bad = found[0] or low, found[1] or high, found[2], bad or found[3]
    if low and high and not parts and behind and (other := _elsewhere(reader, i, low[0], high[0])) is not None:
        return _Limits(other, [(low, high)], behind, end, bad)
    return _Limits(i, [*parts, (low, high)], start, end, bad) if low or high else None


def _elsewhere(reader: Reader, i: int, low: float, high: float) -> int | None:
    """The years, for "sales from 2019 to 2021" when no sale is a number like that."""
    def inside(j: int) -> bool:
        return any(low <= float(v) <= high for v in reader.numbers[j])

    if len(reader.numbers[i]) < int(reader.columns[i].get("unique") or 0) or inside(i):
        return None
    others = [j for j in reader.numbers if j != i and is_condition(str(reader.columns[j]["name"])) and inside(j)]
    return others[0] if len(others) == 1 else None


def _link(reader: Reader, a: int, b: int) -> str | None:
    """How two conditions are joined: "or", "and", "," or not at all (None)."""
    m = re.fullmatch(rf"{_WHO}\s*(?P<join>(?:[,，、;；]\s*)?(?:{EITHER}|(?:and|but|&)(?![a-z])|并?且|而且|和|与|但)?)\s*(?P<lead>.*)", reader.text[a:b], re.IGNORECASE)
    if not m or (m["lead"].strip() and (not has(rf"^{_BEFORE}", m["lead"]) or has(VERBS, m["lead"]))):
        return None
    return "or" if has(EITHER, m["join"]) else "," if m["join"].strip() in (",", "，", "、", ";", "；") else "and"


def _beside(reader: Reader, start: int, end: int) -> tuple[list[Item], int, int]:
    """Values that belong to the same description of rows: "male patients with Age > 50", "年龄大于50岁的男性"."""
    after = reader.match(r"\s*(?:的\s*|(?:and|in|among)(?![a-z])\s*|并?且\s*)?", end).end()
    if reader.value(after, None) or after in reader.spans:
        items, names, stop = reader.values(after)
        if items and not names and all(item.known for item in items):
            return items, start, stop
    first = reader.clause(start)[0]
    for m in reader.known.finditer(reader.text, first, start):
        named = next(((a, i) for a, (b, i) in reader.spans.items() if a >= first and b <= m.start() and not reader.text[b : m.start()].strip(" :=：")), None)
        items, names, stop = reader.values(m.start(), named[1] if named else None, start)
        if items and not names and re.fullmatch(rf"{NOUNS}\s*(?:(?:and|with|whose|where|having|who\s+are)(?![a-z])|并?且|的)?\s*", reader.text[stop:start], re.IGNORECASE):
            return items, named[0] if named else m.start(), end
    return [], start, end


def row_limits(reader: Reader, out: Found, thresholds: str) -> list[dict]:
    """The range filters of the sentence, and those for values named in the same breath. Reports in ``out`` what no filter can say."""
    groups: list[tuple[list[_Limits], set[str]]] = []
    for a, (b, i) in sorted(reader.spans.items()):
        if i not in reader.numbers or (thresholds and has(thresholds, reader.columns[i]["name"]) and not has(VERBS, reader.text[:a])):
            continue
        found = _read(reader, i, a, b)
        join = _link(reader, groups[-1][0][-1].end, found.start) if found and groups and groups[-1][0][-1].end <= found.start else None
        if found and join:
            groups[-1][0].append(found)
            groups[-1][1].add(join)
        elif found:
            groups.append(([found], set()))
    limits: dict[int, list[Bound]] = {}
    rules: list[dict] = []
    for group, joins in groups:
        first, end = group[0].start, group[-1].end
        lead = re.search(_BEFORE, reader.text[:first], re.IGNORECASE)
        alone = lead.start() if lead else first
        items, start, end = _beside(reader, alone, end)
        verb = re.search(rf"(?P<verb>{VERBS})\s*(?:the\s+|all\s+)?$", reader.text[:start], re.IGNORECASE) if items else None
        gone = reader.match(_WHO + rf"(?:{LEFT_OUT})", end)
        drop = bool(gone or (lead and has(DROP_VERB, lead.group())) or (verb and re.match(DROP_VERB, verb.group(), re.IGNORECASE)))
        parts = [(limit.column, part) for limit in group for part in limit.parts]
        either = "or" in joins or any(len(limit.parts) > 1 for limit in group)
        other = re.search(rf"{EITHER}\s*$", reader.text[:start], re.IGNORECASE)  # "only Male or Age > 60"
        if after := reader.match(rf"\s*[,，]?\s*{EITHER}\s*", end):  # "Age > 60 or stage IV"
            more, names, stop = reader.values(after.end())
            if more or names or after.end() in reader.spans:
                other, end = after, max(stop, reader.spans.get(after.end(), (stop, 0))[0])
                items = [*items, *more]
        elif other:
            named = [(a, i) for a, (b, i) in reader.spans.items() if reader.clause(start)[0] <= a < start and reader.value(reader.skip(b), i)]
            start = min([start, *(a for a, _ in named)])
        own = {limit.column for limit in group} | {i for item in items for i in item.columns} | ({i for _, i in reader.spans.values()} if other else set())
        stop = gone.end() if gone else m.end() if (m := reader.match(r"\s+only(?![a-z])", end)) else end
        if any(limit.bad for limit in group):
            out.unread = True
        elif other or (either and not drop):
            out.either = True
        elif drop and (items or (joins - {"or"} and (either or len({i for i, _ in parts}) > 1 or "," in joins)) or any(low and high for _, (low, high) in parts)):
            out.unread = True  # which rows go is not certain, or no single range holds what is left
        elif (not drop and not (lead and has(VERBS, lead.group())) and _dropping(reader, start)) or has(rf"{_MARKED}$", reader.text[:start]) or reader.match(_WHO + _MARK_AFTER, end):
            out.unread = True  # "exclude Male and Age > 60" may mean either, and "highlight BMI > 30" keeps every row
        else:
            for i, (low, high) in parts:
                if drop:  # "exclude score > 20" keeps the rest: score up to 20
                    low, high = high and (high[0], not high[1]), low and (low[0], not low[1])
                old = limits.setdefault(i, [None, None])
                old[:] = _tighter(old[0], low, True), _tighter(old[1], high, False)
            if verb:
                start = alone  # "only male patients with ...": the verb has the values
            elif items:
                rules += reader.place("in", items, out.notes)
        reader.take(start, stop, own)
    for i, (low, high) in limits.items():
        name = reader.columns[i]["name"]
        if low and high and (low[0] > high[0] or (low[0] == high[0] and (low[1] or high[1]))):
            out.unread = True  # nothing can be both above 60 and below 40
            continue
        for bound in (low, high):
            if bound and bound[1] and (limit := _format_value(bound[0], True)) in reader.numbers[i]:
                out.notes.append(f"offline demo: rows where {name} is exactly {limit} were kept too, because a range filter includes its ends. Change the limit in the Filter panel to leave them out.")
        rules.append({"column": name, "op": "range", "min": low and low[0], "max": high and high[0]})
    return rules


def _dropping(reader: Reader, pos: int) -> bool:
    """Whether the words before ``pos`` leave some values out and go straight on to it."""
    first = max(reader.said.rfind(c, 0, pos) for c in ";；。\n") + 1
    verbs = list(re.finditer(DROP_VERB, reader.text[first:pos], re.IGNORECASE))
    if not verbs:
        return False
    items, _, end = reader.values(first + verbs[-1].end(), limit=pos)
    return any(item.known for item in items) and bool(re.fullmatch(r"\s*(?:[,，、]\s*)?(?:and|or|with|in|for|at|of|from|和|且|的)?\s*", reader.text[end:pos], re.IGNORECASE))


_COUNTS = {w: n for n, words in enumerate((("two", "二", "两"), ("three", "三"), ("four", "四"), ("five", "五"), ("six", "六"), ("seven", "七"), ("eight", "八"), ("nine", "九"), ("ten", "十")), 2) for w in words}
_COUNT = rf"(\d+(?!\.\d)|(?:{'|'.join(_COUNTS)})(?![a-z十百]))"
_FIRST = rf"(?<![a-z])(?:top|first|largest|highest|biggest)\s+{_COUNT}(?![a-z0-9])|(?:(?<![之以提])前|最[高大多]的?前?)\s*{_COUNT}"
_LAST = rf"(?<![a-z])(?:bottom|last|lowest|smallest)\s+{_COUNT}(?![a-z0-9])|(?:最后|倒数|最[低小少]的?前?)\s*{_COUNT}"
_BY = r"\s*(?:(?:ranked|sorted|ordered)\s+)?by\s+(?:the\s+)?(?:(?:mean|averaged?|avg\.?)\s+)?|\s*[,，]?\s*按照?\s*(?:平均)?"
_ORDER = r"\s*(?:从[大高]到[小低]|(?P<up>从[小低]到[大高]|升序)|降序)?(?:排(?:名|[序列])?)?"
_PEOPLE = r"patients?|subjects?|participants?|animals?|mice|rats?|people|volunteers?|donors?|病人|患者|受试者|动物|小鼠|大鼠|[名位例只头]"
_ENTRIES = r"rows?|records?|samples?|observations?|(?:data\s*)?points?|entries|measurements?|cases?|个?样本|数据点|个|行|条"


def _whose(reader: Reader, noun: str) -> str | None:
    """The column that numbers the patients or animals, when they have several rows each: ten patients are not ten rows then."""
    stem = {"mice": "mouse"}.get(noun.lower(), noun.lower().rstrip("s"))
    anyone = r"(?<![a-z])(?:patient|subject|participant|animal|mouse|rat|volunteer|donor|person)(?![a-z])|病人|患者|受试者|动物|鼠号|编号"
    several = [c["name"] for c in reader.columns if 1 < int(c.get("unique") or 0) < int(c.get("rows") or 0)]
    return next((name for words in (rf"(?<![a-z]){re.escape(stem)}(?![a-z])", anyone) for name in several if has(words, name)), None)


def top_rows(reader: Reader, current: dict) -> tuple[dict | None, int, int] | None:
    """``top 10 rows``, ``top 10 by score``, ``first 3 groups`` and ``前 10 行``. The rule is None for what cannot be said, such as "first 3 days" or "bottom 10"."""
    m = re.search(_FIRST, reader.text, re.IGNORECASE)
    last = None if m else re.search(_LAST, reader.text, re.IGNORECASE)
    if not (m := m or last):
        return None
    word = next(g for g in m.groups() if g)
    count = _COUNTS.get(word.lower()) or int(word)
    start, end = m.span()
    column = by = None
    share = reader.match(r"\s*(?:%|percent(?![a-z]))", end)
    unit = reader.match(rf"\s*(?:(?P<group>groups?|categor(?:y|ies)|个?分?组|个?类别?)|(?P<people>{_PEOPLE})|{_ENTRIES})(?![a-z])", end)
    after = reader.spans.get(reader.match(r"\s*[个名位大强]?\s*的?\s*", end).end())
    known, first = True, re.match("first|前", m.group(), re.IGNORECASE) and not reader.match(r"\s*[名位大强]", end)
    if share:
        end = share.end()
    elif after:
        said = reader.said[: after[0]].split()[-1]
        known = not re.fullmatch(TIMES, said, re.IGNORECASE)  # "the first 7 days" are not the first 7 different values of "day"
        end, column = after[0], reader.columns[after[1]]["name"]
        if after[1] in reader.numbers and not is_condition(column):
            column, by = None, column  # "the top 10 scores"
    elif unit:
        end = unit.end()
        if unit["group"]:
            column = current.get("group") or current.get("x") or next((c["name"] for c in reader.columns if c.get("type") != "number"), None)
        elif unit["people"]:
            column = _whose(reader, unit["people"])
    else:
        known = reader.ends(end)
    rising = False
    for a, (b, i) in reader.spans.items():
        if i not in reader.numbers:
            continue
        between = reader.text[b:start]
        if a >= end and re.fullmatch(_BY, reader.text[end:a], re.IGNORECASE):
            order = reader.match(_ORDER, b)
            by, end, rising = reader.columns[i]["name"], order.end(), bool(order["up"])
        elif a < start and (order := re.fullmatch(rf"{_ORDER}后?的?(?:最[高大]的?)?[取选]?\s*", between)):
            lead = re.search(r"按照?\s*(?:平均)?$", reader.text[:a])  # 按 score 取前 10 行, score 最高的前 10 行, or score 前 3 的 group
            if lead or "最" in between or "排名" in between or reader.text[start] == "最" or (reader.text[start] == "前" and column):
                by, start, rising = reader.columns[i]["name"], lead.start() if lead else a, bool(order["up"])
    if column and not by and not first:  # the engine counts rows when it is not told what to rank by, and nobody asked for that
        said = [reader.columns[i]["name"] for a, (_, i) in sorted(reader.spans.items()) if i in reader.numbers and not is_condition(reader.columns[i]["name"])]
        shown = [c for c in current.get("y") or [] if not is_condition(c)]
        other = re.match(_BY, reader.text[end:], re.IGNORECASE)
        by = said[0] if len(set(said)) == 1 else shown[0] if len(shown) == 1 and not said else None
        known = bool(by) and not (other and end + other.end() not in reader.spans)  # "by total sales"
    if last or share or rising or not known or not count or (not by and re.match("largest|highest|biggest|最", m.group(), re.IGNORECASE)):
        return None, start, end
    return {"op": "top_n", "n": count, "column": column, "by": by}, start, end
