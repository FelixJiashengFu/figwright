"""Row filters asked for in a sentence, read with text rules ("only A, B", "score >= 20").

A name counts as a value only when the table has it, so "only stage I" keeps the
rows whose stage is "I" and "去掉误差线" is no filter. A value that cannot be
found is reported and nothing is filtered: a filter that drops one of the groups
it was asked for draws a wrong chart that looks right. What was understood is cut
out of the request, except for columns it is not about: "viability in Control"
still asks for viability.
"""

from __future__ import annotations

import re
from itertools import pairwise

from .offline_ranges import row_limits, top_rows
from .offline_sentence import Request, has
from .offline_values import (
    DROP_VERB,
    LEFT_OUT,
    LOOKS,
    NOT_AT,
    NUMBER,
    PART,
    REQUEST,
    SPAN_AFTER,
    SPAN_BEFORE,
    TIMES,
    VERBS,
    Found,
    Item,
    Reader,
)

__all__ = ["TOP_LABELS", "Found", "merge_filters", "parse_filters"]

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
    r"\b(?:filter|subset|only|keep|exclud\w*|without|where|whose|ignor\w+|skip\w*|discard\w*|eliminat\w*|top\s+\d+|first\s+\d+|above|below|greater|less|older|younger)\b|\bbetween\s+[-+]?\d"
    r"|筛选|过滤|只看|只保留|仅保留|排除|剔除|忽略|去掉(?!.{0,4}分组).*组|大于|小于|高于|低于|超过|(?<![之以提])前\s*\d+"
)
# Times that no column was named for: "from 0 to 24 h", "第7天之后", "after day 7".
_WHEN = (
    rf"\d\s*(?:to|and|-|–|~|到|至)\s*(?:第|day\s+)?\d+(?:\.\d+)?\s*{TIMES}|(?:第\s*\d+\s*{TIMES}\s*(?:到|至|-|~|[之以]?[后前]|起))|(?<![a-z])(?:day|week|month|hour)s?\s+\d+\s*(?:to|-|–|and)\s*(?:day\s+)?\d"
    rf"|(?<![a-z])(?:after|before|until|since|from)\s+(?:day|week|month|year|hour)?\s*\d|(?<![a-z])(?:within|during|over|up\s+to|(?:first|last))\s+(?:the\s+)?(?:(?:first|last)\s+)?\d+(?:\.\d+)?\s*{TIMES}"
)
_CLEAR = r"(?:clear|remove|reset|no|drop|undo|cancel)\s+(?:(?:all|the|any|my|current)\s+)*filters?(?![a-z])|(?:清除|清空|取消|去掉|删除|删掉|重置|撤销|不要)(?:所有|全部|当前)?的?筛选(?:条件)?"
_COLUMN_IS = (
    r"\s*(?:(?P<out>!=|<>|≠|(?:(?:is|are)\s+)?not(?:\s+in)?(?![a-z])|isn['’]t|不是|不为|不等于|不属于|不含|不包括|不要|排除|去掉|去除|剔除|except(?![a-z])|without(?![a-z]))"
    r"|(?P<sure>==?)|[:：]|(?:is|are|in|equals?(?:\s+to)?)(?![a-z])|为|是|等于|属于|[只仅](?:保留|看|留|画|要|取|选)?)\s*"
)
# Around "stage I and II" with no verb, these words and the names of columns still mean the rows of these stages.
_PLAIN = r"(?:\s*(?:(?:please|the|show|plot|draw|display|use|data|rows?|samples?|patients?|groups?|with|where|for|from|in|of|at|and)(?![a-z])|画|看|显示|用|请|的|且))*\s*"
_AGAIN = r"(?:取消|撤销|不再|(?<![组性类级区])别再?|(?<![a-z])(?:undo|cancel|stop|no\s+longer))\s*$"
_WHERE = r"(?<![a-z])(?:where|with|whose|having|when|(?:in|for)\s+which)\s+(?:the\s+)?$"
_FOR = r"(?:(?<![a-z])(?:for|in|on|within|at|from)\s+(?:the\s+)?|[在对])\s*$"
# "only the last time point", "第一批": which one that is would have to be looked up.
_WHICH = r"\s*(?:the\s+|a\s+)?(?:(?:first|last|final|latest|earliest|highest|lowest|other|another|same|one|two|three|some|certain|random|\d+)\s+)+|\s*(?:最[后早晚初末]的?|第[一二三四五六七八九十]|首|末|前[一两几]|后[一两几]|某|同)[一两几]?个?"
_COMPARED = r"\s*(?:(?:is|are)\s+)?(?:[<>≥≤]=?|(?:greater|less|more|fewer|higher|lower)\s+than|at\s+(?:least|most)|大于|小于|高于|低于|超过|不足|至少|至多)|\s*(?:is\s+)?(?:above|below|over|under)\s+(?:the\s+)?(?:mean|median|average)"
_SIZED = r"\s*(?:%|个|字|号|倍|磅|px|pt|dpi|columns?|panels?|replicates?|times|fold|way)"


def parse_filters(req: Request, columns: list[dict], current: dict | None, *, thresholds: str = "") -> Found:
    """Common filter wordings. ``thresholds`` matches the columns whose limits are cut-offs of the chart (volcano plots), not filters."""
    current = current or {}
    # "label the top 5" names points; it does not leave five rows. Blanks keep every position.
    # And "not only A but also B" chooses nothing.
    text = re.sub(rf"{TOP_LABELS}|(?<![a-z])not\s+(?:only|just)(?![a-z])|不[仅只光]", lambda m: " " * len(m.group()), req.plain, flags=re.IGNORECASE)
    out = Found(rest=req.marked)
    seen: list[tuple[int, int]] = []  # understood, though no filter
    reader = Reader(req, text, columns, current)
    unknown: list[str] = []

    if m := has(_CLEAR, text):
        out.clear = True
        reader.take(*m.span())
    rules = row_limits(reader, out, thresholds)
    if top := top_rows(reader, current):
        rule, start, end = top
        out.unread = out.unread or rule is None
        rules += [rule] if rule else []
        reader.take(start, end)

    def add(op: str, items: list[Item], names: list[Item], start: int, end: int, column: int | None = None) -> None:
        """Take these values as a filter. Without the names that are no value a choice would be a wrong one, so then there is none."""
        if lead := has(_WHERE, reader.text[:start]):
            start = lead.start()
        placed = [] if names else reader.place(op, items, out.notes)
        if op == "in" and any(b.either and not a.columns & b.columns for a, b in pairwise(items)):
            out.either = True  # "only Male or Never smokers"
        rules.extend(placed)
        unknown.extend(name.value for name in names)
        named = {rule["column"] for rule in placed}
        own = {i for i, c in enumerate(columns) if c["name"] in named} | {n.column for n in names if n.column not in reader.numbers} | {column}
        reader.take(start, end, own if placed or names else None)

    def listed(op: str, start: int, pos: int, column: int | None = None, sure: bool = False, own: bool = False) -> list[Item]:
        """Take the values listed from ``pos`` as a filter, if one of them is known or a filter was plainly meant. Returns the names that are no value."""
        items, names, end = reader.values(pos, column)
        if reader.measured(items, end):
            return names
        if any(item.known for item in items) or ((sure or any(n.rows for n in names)) and (items or names)):
            add(op, items, names, start, end, column if own else None)
        return names

    _trailing(reader, add)
    for a, (b, i) in sorted(reader.spans.items()):
        if not reader.live(a, b):
            continue
        before = re.split(r"[,，;；。\n]", reader.text[:a])[-1]
        if m := reader.match(_COLUMN_IS, b):
            listed("not_in" if m["out"] else "in", a, m.end(), i, sure=bool(m["sure"] or has(_WHERE, before)), own=bool(m["sure"]))
        elif (lead := has(_FOR, before)) and not has(LOOKS, before):
            start, (_, names, end) = a - len(before) + lead.start(), reader.values(a)
            if has(DROP_VERB, before) and _drops(reader, a - len(before), start):  # "exclude A in region North"
                out.unread = True
                reader.take(start, max(end, b))
            else:
                listed("in", start, a)
    _verbs(reader, out, seen, listed)
    _at(reader, add)
    for a, (b, i) in sorted(reader.spans.items()):  # "stage I and II" by itself
        if not reader.live(a, b) or not reader.value(reader.skip(b), i):
            continue
        start = reader.clause(a)[0]
        before = reader.text[start:a]
        for c, (d, _) in reader.spans.items():
            if start <= c < a:
                before = before[: c - start] + " " * (d - c) + before[d - start :]
        if re.fullmatch(_PLAIN, before, re.IGNORECASE):
            items, names, end = reader.values(a)
            if not names and all(item.column is not None for item in items) and reader.match(r"\s*(?:$|[,，;；。.\n]|(?:by|with|using|over)(?![a-z])|按|的)", end):
                listed("in", a, a)
    _limits_left(reader, out, bool(current), thresholds)
    if rules:
        reader.text = re.sub(r"(?<![a-z])(?:filter(?:ed)?|subset)(?:\s+(?:to|by|for|on))?(?![a-z])|筛选出?", lambda m: " " * len(m.group()), reader.text, flags=re.IGNORECASE)
    elif m := has(r"(?<![a-z])filter\w*|筛选|过滤", reader.text):  # nothing in "filter by treatment" is a new axis
        out.unread = True
        reader.take(m.start(), reader.clause(m.end())[1])

    idle = reader.idle()
    for a, (b, i) in reader.spans.items():  # "mark the 24 h time point" is about the time, and asks for no axis
        said = has(rf"(?<![\d.])({NUMBER})\s*{TIMES}\s*$", reader.text[:a])
        if said and reader.live(a, b) and i in reader.times(said.group(1)):
            reader.take(a, b)
    out.rest = _without(req, reader.cuts)
    refused = "offline demo: no filter was added"
    if unknown:
        out.notes.insert(0, f"offline demo: no filter was added, because the table has no value called {', '.join(dict.fromkeys(unknown))}. Check the spelling, write the column in front of the value, or choose the values in the Filter panel.")
    if out.either:
        out.notes.insert(0, "offline demo: no filter was added, because filters are combined with 'and', and 'or' between two conditions cannot be drawn. Ask for one condition at a time, or mark the rows in a new column of the table and filter by that column.")
    if any(note.startswith(refused) for note in out.notes):
        # One condition that is missing would draw rows that were not asked for, or leave out rows that were.
        out.notes, out.unread = [n for n in out.notes if n.startswith(refused)], False
        return out
    out.rules = rules or None
    if idle:
        out.notes.append(f"offline demo: nothing was done with '{idle}'. To draw only these rows, write 'only {idle}'; to leave them out, write 'exclude {idle}'.")
    for a, b in seen:
        reader.blank(a, b)
    # "without error bars" is no filter; "exclude outliers" is one that these rules do not cover.
    left = re.sub(rf"(?:{VERBS})\s*{PART}\w*", "", reader.text, flags=re.IGNORECASE)
    times = [clause for clause in re.split(r"[,，;；。\n]", left) if not has(LOOKS, clause)]  # "y axis from 0 to 24"
    out.unread = out.unread or (not idle and (has(_INTENT, left) is not None or any(has(_WHEN, clause) for clause in times)))
    return out


def _trailing(reader: Reader, add) -> None:
    """The verb comes last: 把 Low 去掉, "Control and High only", "24 h only", "leave Low out"."""
    done = 0
    starts = {m.start() for m in reader.known.finditer(reader.text)} | {m.start() for m in re.finditer(r"第\s*\d|(?<![a-z])(?:day|week|month|year|hour)\s+\d|(?<![\w.,])\d", reader.text, re.IGNORECASE)}
    for pos in sorted(starts):
        if pos < done or not reader.live(pos, pos + 1):
            continue
        before = reader.text[:pos].rstrip()
        start, column = next(((a, i) for a, (b, i) in reader.spans.items() if b == len(before)), (pos, None))
        before = reader.text[max(0, start - 60) : start]
        if re.search(rf"(?:{VERBS})\s*(?:the\s+)?$", before, re.IGNORECASE):
            continue
        items, names, end = reader.values(pos, column)
        if not any(item.known for item in items) or names:
            continue
        done = end
        gone = reader.match(rf"(?:\s*的)?(?:{LEFT_OUT})", end)
        kept = reader.match(r"\s+only(?![a-z])", end)
        lead = has(r"(?:[把将]|(?<![a-z])(?:leave|take|filter|cut|keep|for|in|at|on|from)(?![a-z]))\s*(?:the\s+)?$", before)
        if gone or kept:
            add("not_in" if gone else "in", items, [], lead.start() if lead else start, (gone or kept).end())


def _drops(reader: Reader, first: int, pos: int) -> bool:
    """Whether some values are left out between ``first`` and ``pos``: then "in North" may belong to them or to the chart."""
    verb = list(re.finditer(DROP_VERB, reader.said[first:pos], re.IGNORECASE))[-1:]
    return any(item.known for m in verb for item in reader.values(first + m.end())[0])


def _follows(reader: Reader, pos: int) -> str:
    """What stands behind a verb: "taken" by a filter, a "column", a "chart" part, "" for nothing, or "words" that are not understood."""
    end = re.compile(r"(?:\s*(?:(?:the|an?|any|all|both|its|their|show|plot|draw|display|use|include|want|need|like|see|to|horizontal|vertical|major|minor)(?![a-z])|显示|展示|画|看|用|想|需要|[:：=]))*\s*", re.IGNORECASE).match(reader.said, pos).end()
    if not reader.live(end, end + 1):
        return "taken"
    if end in reader.spans:
        return "column"
    if reader.match(r"$|[,，;；。.\n)]|(?:by|with|without|and|or|but|on|from|for|in|at|as|if|when|then|please)(?![a-z])", end):
        return ""
    piece, about = reader.piece(end, reader.clause(end)[1])
    return "chart" if about == "chart" and re.match(rf"\s*(?:{REQUEST}|{PART}|[一两三几各])", piece, re.IGNORECASE) else "words"


def _precedes(reader: Reader, pos: int) -> str:
    """The same for the words in front of a verb: "viability only", "women only"."""
    before = reader.said[reader.clause(pos)[0] : pos].rstrip()
    at = reader.clause(pos)[0] + len(before)
    if not before:
        return ""
    if not reader.live(at - 1, at):
        return "taken"
    if any(b == at for b, _ in reader.spans.values()):
        return "column"
    return "chart" if has(rf"(?:{REQUEST}|{PART}\w*)$", before) else "words"


def _verbs(reader: Reader, out: Found, seen: list[tuple[int, int]], listed) -> None:
    """"only ...", "exclude ...", 去掉……: values make a filter, and a column or a part of the chart does not."""
    for m in re.finditer(VERBS, reader.said, re.IGNORECASE):
        if not reader.live(*m.span()):
            continue
        if again := re.search(_AGAIN, reader.text[: m.start()], re.IGNORECASE):  # "取消只看对照组"
            out.unread = True
            reader.take(again.start(), reader.clause(m.end())[1])
            continue
        which = reader.match(_WHICH, m.end())
        if which and which.end() in reader.spans and not reader.match(rf"\s*(?:{REQUEST})", reader.spans[which.end()][0]):
            out.unread = True
            reader.take(m.start(), reader.spans[which.end()][0])
            continue
        out_of, sure = bool(m["out"] or m["maybe_out"]), bool(m["out"] or m["only"])
        names = listed("not_in" if out_of else "in", m.start(), m.end(), sure=sure)
        if not reader.live(*m.span()) or has(r"filter|restrict|limit|筛选", m.group()):
            continue
        about = _follows(reader, m.end())
        if about in ("taken", "column") or (about == "chart" and not out_of):
            seen.append(m.span())  # "only bars", "keep the title", "exclude viability"
        elif not out_of and (names or m["only"]) and not (about == "" and _precedes(reader, m.start()) != "words"):
            out.unread = True
        elif not out_of:
            seen.append(m.span())
    for m in re.finditer(LEFT_OUT, reader.said, re.IGNORECASE):  # 中剂量组去掉
        piece = reader.text[reader.clause(m.start())[0] : m.start()]
        if reader.live(*m.span()) and has(r"(?:(?<!分)组|病人|患者|样本|patients?|samples?|animals?|mice)\s*的?$", piece):
            out.unread = True


def _at(reader: Reader, add) -> None:
    """"viability by treatment at 24 h", "sales by product in 2021", 第14天各组体重: the rows of that time or group."""
    for m in re.finditer(r"(?<![a-z])(?:in|at|on|during|within|among)\s+(?:the\s+)?|在|(?=第\s*\d)|(?<![a-z])(?=(?:day|week|month|year|hour)\s+\d)", reader.said, re.IGNORECASE):
        first = reader.clause(m.start())[0]
        before = reader.text[first : m.start()]
        if not reader.live(m.start(), m.end() + 1) or has(f"{NOT_AT}|{LOOKS}", before) or not (hit := reader.value(m.end(), None)):
            continue
        items, names, end = reader.values(m.end())
        # A bare number may be anything: "at 0". With a unit, or as a year, it is a time.
        timed = has(rf"\d\s*{TIMES}|^\s*(?:19|20)\d\d(?!\d)|第|[a-z]\s*\d", reader.text[m.end() : end])
        if re.match("[^a-z]*\\d|day|week|month|year|hour", hit[0].value, re.IGNORECASE) and (not timed or has(SPAN_BEFORE, reader.text[first : m.end()]) or reader.match(SPAN_AFTER, end)):
            continue
        if names or not all(item.known for item in items) or _drops(reader, first, m.start()):
            continue
        add("in", items, [], m.start(), end)
        items, names, end = reader.values(first)
        if items and not names and not reader.text[end : m.start()].strip():  # "A and B in North"
            add("in", items, [], first, end)


def _limits_left(reader: Reader, out: Found, editing: bool, thresholds: str) -> None:
    """A number or a comparison beside a column that no rule took. The column must not become an axis for it."""
    for a, (b, i) in sorted(reader.spans.items()):
        if not reader.live(a, b) or (thresholds and has(thresholds, str(reader.columns[i]["name"]))):
            continue
        m = reader.match(_COMPARED + rf"\s*(?:{NUMBER}|\w+)?", b)
        if not m and i in reader.numbers and (m := reader.match(rf"\s*(?:(?:is|are|about|around|of|from|between)(?![a-z])|[:：=]|为|是|约|在|从|介于)?\s*{NUMBER}(?![\d.]|\s*(?:{REQUEST})|{_SIZED})", b)):
            timed = reader.match(rf"\s*{TIMES}", m.end()) and not reader.live(a, b)
            m = None if timed or (reader.value(reader.skip(b), i) and reader.value(reader.skip(b), i)[0].column != i) else m
        if m:
            out.unread = True
            if editing:
                reader.take(a, m.end())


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
