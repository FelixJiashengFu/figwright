"""Groups a sentence speaks of without the name of their column: "one line per group", 按组, "only WT and KO".

A curve or a bar that averages the groups the reader wanted to compare looks
like any other. So these words lead to a column when the table leaves no doubt
which one is meant, and otherwise to a note.
"""

from __future__ import annotations

import re

from .offline_columns import CATEGORIES, _by, follow_up
from .offline_kinds import AIMS, BARE, FLAT, PERIOD_WORDS, TOPICS, is_condition, is_time, number_columns
from .offline_sentence import _FIRST, _UNIT_BEHIND, MARK, Request, has
from .offline_values import Found

# A name or a number for every patient, animal or sample: no group to compare, and nothing that was measured.
_ID = r"(?<![a-z])(?:id|ids|no|nr|uuid|barcode|index|name)(?![a-z])|编号|序号|学号|病历号|姓名|名字|鼠号"
_WHO = r"(?<![a-z])(?:patient|subject|participant|animal|mouse|rat|volunteer|donor|person|sample|specimen|student)s?(?![a-z])|病人|患者|受试者|动物|小鼠|大鼠|样本|样品|学生"
# The column of the groups by its name, the plainest names first.
_COLUMN = (r"^(?:组别?|分组|groups?)$", r"^(?:组别?|分组|处理组?|实验分?组|试验组|group(?:s|_?(?:id|name))?|treatments?|(?:treatment|study)[\s_]?(?:arm|group)|arms?)$")
_MANY = r"(?:the|all|both|each|every|different|various|separate|individual|these|those|two|three|four|five|six|[2-9])\s+"
_PERSON = r"animals?|mouse|mice|rats?|patients?|subjects?|participants?|person|individuals?|samples?|specimens?|donors?|students?"
_ONE = r"group|condition|category"
_SEVERAL = r"groups|conditions|categories"
# "the control group" and 模型组 are names of one group; these are the ways to speak of all of them. The column takes the place of the named part.
_ALL_GROUPS = (
    rf"(?<![a-z])(?:by|per|each|every|for)\s+(?:{_MANY})*(?:(?:{_PERSON}|study|experimental)\s+)?(?P<a>{_SEVERAL}|(?<!for )(?<!for the )(?:{_ONE}))(?![a-z])(?!\s+(?:[a-z]|\d+)(?![a-z0-9]))"
    rf"|(?<![a-z])(?:across|between|among|within|both|different|various|separate|two|three|four|five|six|[2-9])\s+(?:{_MANY})*(?P<b>{_SEVERAL})(?![a-z])"
    rf"|(?<![a-z])(?<!compare )(?:in|of|to|as|into|show|with|the|all)\s+(?:{_MANY})*(?P<weak>{_SEVERAL})(?![a-z])|(?<![a-z])(?P<c>grouped)(?!\s+(?:by|on|with)(?![a-z]))"
    r"|(?:(?<=按)|(?<=按照))(?P<d>组别?|类别)(?![织成间])|(?:(?<=[各每])|(?<=不同)|(?<=不同的)|(?<![第分])(?<=[两三四五六多几]))(?P<e>个?(?:组别?|类别))(?![织成分])"
    r"|(?:(?<=[各每])|(?<=不同)|(?<=不同的)|(?<=[两三四五六多几]个)|(?<=[两三四五六多几]种))(?P<f>条件|组(?![别成织]))"
    r"|(?:(?<![一-鿿])|(?<=的))(?:(?P<g>组间)(?!比较)|(?P<before>)(?=组间比较))|(?<![a-z])(?P<before2>)(?=compare\s+(?:the\s+)?groups(?![a-z]))"
    r"|(?P<h>分组)(?!\s*(?:用|以|按|为|是|改|设|换|[:：=]|变量|依据|名|标|顺序|颜色|字))"
)
_REFUSED = r"(?:不要?|没有?|无|别|取消|撤销|去掉|去除|删除|删掉|关闭)(?:按照?)?$|(?<![a-z])(?:not?|without|un|remove|drop|hide|don['’]?t\s+\w+)\s*(?:the\s+)?$"
_BY_SOMETHING = rf"(?:按照?|以|用|根据|依据)\s*{MARK}\s*(?:来|进行)?$|(?:按照?|根据|依据)[^,，;；。\n画绘看\ue000-\uf8ff]{{1,12}}$"  # 按治疗分组
_ONE_EACH = rf"(?<![a-z])(?:per|each|every|by)\s+(?:the\s+|individual\s+)*(?:{_PERSON})(?![a-z])(?!\s+(?:{_ONE}|{_SEVERAL}))|每一?[只个位名例]?(?:动物|[小大老]?鼠|病人|患者|受试者|学生|样本|样品)|(?<![a-z])individual(?=\s[^,;.]{{0,24}}(?:curves?|lines?)(?![a-z]))|个体(?=[^,，;；。]{{0,12}}[曲折]线)"
_EACH_PERIOD = r"(?<![a-z])(?<![mµu]g )(?<!kg )(?:per|each|every)\s+(?P<a>day|week|month|year|hour)(?![a-z])|[每逐]\s*(?P<b>个?月|年|周|天|日|小时)(?![龄给服注])|(?P<c>[年月])度|(?<![a-z])(?P<d>month|year|week|hour|dai)ly(?![a-z])"  # 每年的销售额 is by year
_COMPARE = r"(?<![a-z])(?:compar\w*|vs\.?|versus|between|differ\w*)(?![a-z])|对比|比较|相比|差异|差别|区别"


def is_id(column: dict) -> bool:
    """Whether a column numbers or names the rows (or the patients behind them) rather than putting them into groups."""
    name, unique = str(column["name"]).replace("_", " "), int(column.get("unique") or 0)
    alone = unique == column.get("rows")
    if column.get("type") == "number":
        return bool(has(_ID, name) or (has(_WHO, name) and unique > CATEGORIES))
    return bool((has(_ID, name) and unique > 5) or (has(_WHO, name) and (alone or unique > 10)) or (alone and unique > CATEGORIES))


def _candidates(columns: list[dict]) -> list[int]:
    """The columns "group" can stand for: one with such a name, or else the text columns that put the rows into a few groups."""
    for pattern in _COLUMN:
        if named := [i for i, c in enumerate(columns) if has(pattern, re.sub(_UNIT_BEHIND, "", str(c["name"])).strip())]:
            return named
    return [i for i, c in enumerate(columns) if c.get("type") != "number" and 2 <= int(c.get("unique") or 0) <= 10 and not is_id(c) and not is_time(c["name"])]


def name_groups(req: Request, columns: list[dict], current: dict) -> None:
    """Write the column of the groups into the request where the sentence only says "group". What stays open is kept in ``req.unnamed``."""
    text = req.marked
    for i, name in enumerate(req.names):  # a column may be called like the verb: 按性别分组, "group by sex"
        if name in ("分组", "组") or name.casefold() == "group":
            mark = chr(_FIRST + i)
            text = re.sub(rf"((?:按照?|以|用|根据)\s*(?!{mark}){MARK}\s*){mark}|((?:^|[,，;；\n]|(?<![a-z])(?:and|then|also|please)\s)\s*){mark}(?=\s+by\s)", lambda m, name=name: f"{m[1] or m[2] or ''}{name}", text, flags=re.IGNORECASE)
    for m in reversed(list(re.finditer(_EACH_PERIOD, text, re.IGNORECASE))):
        role = m.lastgroup
        same = next(words for words in PERIOD_WORDS if re.fullmatch(words, m[role].lower().removeprefix("个").replace("dai", "day"), re.IGNORECASE))
        times = [i for i, c in enumerate(columns) if is_time(c["name"]) and c.get("unique") != 1 and has(rf"(?<![a-z])(?:{same})(?![a-z])", str(c["name"]))]
        if len(times) == 1:
            req.written.setdefault(times[0], m[role])
            text = f"{text[: m.start(role)].removesuffix('逐')}{'per ' if role == 'd' else ''}{'每' if text[m.start()] == '逐' else ''}{chr(_FIRST + times[0])}{text[m.end() :]}"
    found = _candidates(columns)
    split = any(c["name"] in (current.get("x"), current.get("group")) and c.get("type") != "number" and not is_id(c) for c in columns)
    for m in reversed(list(re.finditer(_ALL_GROUPS, text, re.IGNORECASE))):
        role, before = m.lastgroup, text[: m.start(m.lastgroup)]
        if (role == "weak" and split) or has(_REFUSED, text[: m.start()]) or (role == "h" and has(_BY_SOMETHING, before)):
            continue  # "the groups" of a chart that has some, and "no groups"
        if len(found) == 1:
            req.written.setdefault(found[0], m[role] or "groups")
            text = f"{before}{chr(_FIRST + found[0])}{text[m.end(role) :]}"
        elif m[role]:
            req.unnamed.append(m.group())
    req.unnamed += [m.group() for m in re.finditer(_ONE_EACH, text, re.IGNORECASE)]
    for words in req.unnamed:
        req.saw(words)  # they get a note of their own
    req.settle(text)


def crowded(req: Request, out: dict, found: Found, columns: list[dict], current: dict, named: list[str]) -> list[str]:
    """An age has a value for nearly every patient, so it makes no groups for survival curves, and it is no follow-up time either."""
    for c in columns if out.get("kind") == "survival" else []:
        name, unique = c["name"], int(c.get("unique") or 0)
        if name in named and c.get("type") == "number" and unique > 8 and name not in (out.get("x"), *(out.get("y") or []), *(r["column"] for r in found.rules or [])) and not follow_up(name):
            if out.get("group") == name:
                out["group"] = current.get("group") if current.get("group") != name else None
            req.away.add(name)
            note = f"offline demo: '{name}' was not used, because its {unique} different values are too many for groups. Add a column that puts them into a few groups, and name that one."
            return [note]
    return []


def other_chart(req: Request, columns: list[dict]) -> str | None:
    """"age by treatment" beside survival curves asks for the ages, and these curves have no place for them."""
    if has(rf"{TOPICS['survival']}|{BARE['survival']}|(?<![a-z])(?:curves?|times?|axis|km)(?![a-z])|曲线|时间|轴", req.plain):
        return None
    asked = [c for c in req.columns(req.said) if c not in _by(req.said, req) and not follow_up(c)]
    kind = "hist" if req.find(AIMS["hist"]) else "box"
    return kind if any(c["name"] in asked and c.get("type") == "number" and int(c.get("unique") or 0) > 8 for c in columns) else None


def is_person(words: str) -> bool:
    """"one line per animal" asks for the lines of the animals, "one line per group" for those of the groups."""
    return not has(rf"{_ONE}|{_SEVERAL}|grouped|[组类条]", words)


def unnamed_note(req: Request, spec: dict, found: Found, columns: list[dict], current: dict, named: list[str]) -> list[str]:
    """The groups that were asked for and not found, unless the sentence or the chart it changes says which column holds them."""
    shown = [c for c in columns if c["name"] in (spec.get("x"), spec.get("group"))]
    named = [*named, *(column for column, _ in _picked(found, columns, str(spec.get("kind"))))]  # 灌溉和干旱两种条件
    ids = [c["name"] for c in columns if is_id(c)]
    for words in req.unnamed:
        person = is_person(words)
        if person and (has(r"points?|dots?|点", req.plain) or any(c["name"] in ids for c in shown)):
            continue
        if not person and any(c["name"] not in ids and not is_time(c["name"]) and c["name"] in (*named, current.get("x"), current.get("group")) and (c.get("type") != "number" or int(c.get("unique") or 0) <= CATEGORIES) for c in shown):
            continue
        open_ = ids if person else [columns[i]["name"] for i in _candidates(columns)]
        write = next((c for c in open_ if c not in {s["name"] for s in shown}), (open_ or [c["name"] for c in columns])[0])
        return [f"offline demo: '{words}' was not used, because the sentence does not name the column that holds the groups. Write its name, for example 'by {write}'."]
    return []


def ranked(out: dict, found: Found, columns: list[dict], current: dict, named: list[str]) -> None:
    """The chart of "the top 3 countries by growth" shows the growth of the countries, unless the sentence or the chart it changes names something else."""
    rule = next((r for r in found.rules or [] if r["op"] == "top_n" and r.get("by")), None)
    if not rule or out.get("kind") not in (*FLAT, "line"):
        return
    numbers = number_columns(columns)
    if not any(c in numbers and c != rule["by"] and (not is_condition(c) or c in (out.get("y") or [])[:1]) for c in named) and (not current or len(current.get("y") or []) != 1) and out.get("x") != rule["by"]:
        out["y"] = [rule["by"]]
    if rule.get("column") and not current and out["kind"] in FLAT and not any(c not in numbers and c != rule["column"] for c in named):
        out["x"] = rule["column"]


def _picked(found: Found, columns: list[dict], kind: str) -> list[tuple[str, list[str]]]:
    """The columns of which the sentence picked two groups or more, and these groups."""
    info = {c["name"]: c for c in columns}
    most = {"hist": 6, "line": 10, "scatter": 10}.get(kind, 8)
    out = []
    for rule in found.rules or []:
        column, values = rule.get("column"), [str(v) for v in rule.get("values") or []]
        if column not in info or (rule["op"] != "in" and (kind != "line" or is_id(info[column]))):
            continue
        left = {"in": len(values), "not_in": int(info[column].get("unique") or 0) - len(values), "top_n": int(rule.get("n") or 0)}.get(rule["op"], 0)
        if 2 <= left <= most:
            out.append((column, values if rule["op"] == "in" else []))
    said: dict[int, list[str]] = {}
    for *_, holders in found.loose:
        for i, values in holders.items():
            said.setdefault(i, []).extend(values)
    return out + [(columns[i]["name"], list(dict.fromkeys(v))) for i, v in said.items() if len(set(v)) > 1 and int(columns[i].get("unique") or 0) <= most]


def keep_apart(out: dict, found: Found, columns: list[dict], current: dict, named: list[str]) -> list[str]:
    """Groups that were picked are there to be compared, so they become the groups of the chart. Where it has no place for them, a note says so.

    A sentence that only takes rows out of a chart leaves its columns alone, except for a line that would run through the mean of these groups.
    """
    kind, ys = str(out.get("kind")), [c for c in out.get("y") or []]
    if kind in ("line", "dose") and (one := next((r for r in found.rules or [] if r["op"] == "in" and len(r["values"]) == 1 and r["column"] == out.get("x")), None)):
        note = f"offline demo: only {one['values'][0]} is left of {one['column']} on the x axis, so there is no line to draw. Ask for a bar chart to compare the groups."
        return [note]
    if kind not in (*FLAT, "line", "scatter", "hist", "survival"):
        return []
    compared = has(_COMPARE, found.said)
    if current and kind != "line" and not compared and all(out.get(k) == current.get(k) for k in ("kind", "x", "y", "group")):
        return []
    picked = _picked(found if kind != "survival" else Found(loose=found.loose), columns, kind)
    ids = {c["name"] for c in columns if is_id(c)}
    settled = {*named, *(column for column, _ in picked)} - ids
    for column, values in picked:
        if column in (out.get("x"), out.get("group"), *ys):
            continue
        if kind in FLAT and out.get("x") not in settled and (not current or kind != current.get("kind") or out.get("x") in ids or (compared and out.get("group"))):
            out["x"] = column
        elif kind != "pie" and (not out.get("group") or (not current and out["group"] not in named)) and sum(c in named for c in ys) < 2:
            out["group"] = column
        elif compared and values:
            note = f"offline demo: {', '.join(values)} are drawn together, because the chart has no place left for {column}. To compare them, use {column} for the groups or the x axis."
            return [note]
    return []
