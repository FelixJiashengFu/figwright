"""Groups a sentence speaks of without the name of their column: "one line per group", 按组, "only WT and KO".

A curve or a bar that averages the groups the reader wanted to compare looks
like any other. So these words lead to a column when the table leaves no doubt
which one is meant, and otherwise to a note.
"""

from __future__ import annotations

import re

from .offline_columns import CATEGORIES, _by, follow_up, is_setting
from .offline_filters import merge_filters
from .offline_kinds import AIMS, BARE, FLAT, PERIOD_WORDS, TOPICS, is_condition, is_time, number_columns
from .offline_notes import _short
from .offline_sentence import _FIRST, _UNIT_BEHIND, MARK, Request, has, refused
from .offline_values import Found

# A name or a number for every patient, animal or sample: no group to compare, and nothing that was measured.
_ID = r"(?<![a-z])(?:id|ids|n[or](?!\d)|uuid|barcode|index|name)(?![a-z])|编号|序号|学号|病历号|姓名|名字|鼠号"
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
# "all measurements over time", 所有指标: none of them is taken off the chart.
_EVERY = (
    r"(?<![a-z])(?:all|both|every|each|(?:the\s+)?(?:two|three|four))\s+(?:of\s+)?(?:the\s+|these\s+)?(?:measure(?:ment|d\s+value)?s?|variables?|parameters?|outcomes?|readouts?|columns?)(?![a-z])"
    r"|(?:所有|全部|每个|各个?|[两三四几多]个|[两三四几多]种)的?(?:测量值?|测量结果|指标|变量|参数|数值列|列)"
)
_COMPARE = r"(?<![a-z])(?:compar\w*|vs\.?|versus|between|differ\w*)(?![a-z])|对比|比较|相比|差异|差别|区别"


MOST_LINES = 12  # the same as MAX_LINE_GROUPS in plot.py
_RUNS = (
    r"(?<![a-z])(?:experiments?|exp|runs?|batch(?:es)?|donors?|mouse|mice|rats?|animals?|wells?|trials?|plates?|samples?|specimens?|subjects?|patients?|replicates?|reps?"
    r"|colon(?:y|ies)|clones?|cultures?|flasks?|tubes?|dish(?:es)?|cages?|litters?|volunteers?|participants?|individuals?|persons?|students?|repeats?)(?![a-z])"
    r"|实验|批次|供体|鼠|孔|样品|样本|动物|平行|重复|患者|瓶|皿|克隆|菌落|志愿者|受试者|学生|植株|兔|批号|区组"
)
_MEANS, _SPREAD = r"(?<![a-z])(?:means?|averages?)(?![a-z])|均值|平均", r"(?<![a-z])(?:sem|sd|std|error\s+bars?|standard\s+(?:errors?|deviations?)|s\.\s?(?:e\.\s?m|d)|ci|confidence\s+intervals?)(?![a-z])|误差|标准[误差]|置信区间"
_REPEATS = r"replicate|(?<![a-z])reps?(?![a-z])|重复|平行"  # these are there to be averaged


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
        if (role := m.lastgroup) is None or (role == "weak" and split) or has(_REFUSED, text[: m.start()]) or (role == "h" and has(_BY_SOMETHING, text[: m.start(role)])):
            continue  # "the groups" of a chart that has some, and "no groups"
        before = text[: m.start(role)]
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


def _together(req: Request, column: str) -> bool:
    """Whether the sentence wants one line for all groups: "the mean of all groups", "without groups", 不分组."""
    group = rf"(?:groups?|conditions?|categories|组别?|{chr(_FIRST + req.names.index(column))})(?![a-z])"
    every = r"(?:(?:the|all|both|different)\s+)"
    together = r"(?!\s+(?:in|into|on|within)\s+(?:(?:one|a|an|the|same|single)\s+)+(?:\w+\s+)?(?:charts?|figures?|plots?|graphs?|panels?|axes))"  # side by side in one chart
    return column in req.away or bool(req.find(
        rf"(?<![a-z])(?:(?:mean|average)\s+(?:of|over|across)|averages\s+(?:over|across))\s+(?:the\s+)?(?:all|both)\s+(?:of\s+)?(?:the\s+)?{group}"
        rf"|(?<![a-z])(?:averag|pool|combin|merg)(?:ed|ing)\s+(?:(?:over|across)\s+)?{every}*{group}|(?<![a-z])(?:(?:average|pool)\s+{every}+{group}|(?:combine|merge)\s+{every}+{group}{together})"
        rf"|(?<![a-z])(?:all|both)\s+(?:the\s+)?{group}\s+(?:(?:averaged|pooled)(?![a-z])|(?:combined|merged)(?![a-z]){together})|(?<![a-z])(?:overall|grand)\s+(?:means?|averages?)(?![a-z])"
        rf"|(?<![a-z])(?:no|without|ignor\w+|regardless\s+of)\s+(?:(?:any|the|separate)\s+)*{group}(?!\s+(?:label|name|[a-z0-9](?![a-z0-9])|\d))|(?<![a-z])ungrouped(?![a-z])"
        rf"|合并(?:所有|全部|各)?的?{group}|(?:所有|全部){group}(?:的?数据)?(?:一起|放在一起|合在一起)?的?(?:取|求|算|计算)?(?:平均(?!的?{MARK})|均值|合并)|总体?的?(?:平均|均值)"
        rf"|不(?:要|用|再|需要)?(?:(?:按照?|区分|分){group}|分组)"
    ))


def _filters(found: Found, current: dict) -> list[dict]:
    """The filters after the sentence."""
    return merge_filters([] if found.clear else current.get("filters") or [], [dict(rule) for rule in found.rules or []])


def _alone(column: dict, filters: list[dict]) -> bool:
    """Whether the filters leave a single group of a column, so that nothing is averaged."""
    unique = int(column.get("unique") or 0)
    left = {"in": lambda r: len(r["values"]), "not_in": lambda r: unique - len(r["values"])}
    return any(r.get("column") == column["name"] and r.get("op") in left and left[r["op"]](r) < 2 for r in filters)


def _names(column: dict, along: dict) -> bool:
    """Whether a column only gives other names to what a line runs along, as "Baseline, Week 4" do for the weeks. Groups that were measured one after the other stay groups, unless each has a single time."""
    treated = has(rf"{_COLUMN[1]}|cohort|队列", str(column["name"]).strip())
    return along["name"] in column.get("labels", ()) and (not treated or column.get("unique") == along.get("unique"))


def _moved(out: dict, current: dict, info: dict) -> bool:
    """Whether the bars stood on something else than what the line runs along."""
    before = info.get(current.get("x")) if current.get("kind") in FLAT else None
    return bool(before) and out["x"] != before["name"] and not _names(before, info[out["x"]])


def _averaged(req: Request, out: dict, columns: list[dict], current: dict) -> list[dict]:
    """The columns whose groups a line may average: the one the bars stood on, or where they stood on single animals or on the times, and for a new chart, those that hold groups."""
    info, x = {c["name"]: c for c in columns}, out["x"]
    if _moved(out, current, info) and (not is_id(info[current["x"]]) or any(map(is_person, req.unnamed))):
        return [info[current["x"]]]
    if not (is_condition(x) or info[x].get("type") == "number"):
        return []  # over names, a line averages no more than bars do
    return [c for c in (columns[i] for i in _candidates(columns)) if c["name"] != x and not _names(c, info[x]) and not has(_REPEATS, str(c["name"]))]


def _numbered(column: dict) -> bool:
    """Whether the values are one word with numbers behind it, such as F1, F2 and F3."""
    values = [str(v) for v in column.get("values") or []]
    return all(re.fullmatch(r"\D+\d+", v) for v in values) and len({re.sub(r"\d+$", "", v) for v in values}) == 1


def one_line_each(req: Request, out: dict, current: dict, asked: dict, found: Found, columns: list[dict]) -> None:
    """Bars over treatments become one line for each treatment, not the mean of them all.

    Such a chart has place for one measurement, so the first one stays, or the one
    that was named. When all of them were asked for, all of them stay. A new line, and
    bars that stood on the times already, get the groups only where no measurement has
    to leave for them; elsewhere :func:`line_notes` says that the line is a mean.
    """
    info = {c["name"]: c for c in columns}
    x, was = out.get("x"), current.get("kind")
    if out.get("kind") != "line" or x not in info or (was and was not in FLAT):
        return
    before, *others = _averaged(req, out, columns, current) or [None]
    if not before or others:
        return
    if out.get("group") in (None, before["name"]) and _together(req, before["name"]):
        out["group"] = None
        req.away.add(before["name"])
        return
    said = req.columns(req.marked)
    named, rows = [c for c in asked.get("y") or [] if c in said], int(info[x].get("rows") or 0)
    if out.get("group") or before.get("type") == "number" or not 1 < int(before.get("unique") or 0) <= MOST_LINES or not ("x" in asked or is_condition(x)):
        return
    if len(named) > 1 or (not named and req.find(_EVERY)) or 0 < rows <= int(info[x].get("unique") or 0):
        return  # nothing is averaged, or the mean was asked for
    # "The mean" or "with SEM" of one value for each time and flask is that of the flasks. Under another heading F1, F2, F3 are only pooled for "the mean with SEM".
    mean, spread, name = has(_MEANS, req.marked), has(_SPREAD, req.marked), str(before["name"])
    once = rows <= int(info[x].get("unique") or 0) * int(before.get("unique") or 0)
    wells = mean and spread and not refused(_SPREAD, req.marked) and has(_RUNS, name) and not has(r"sample|specimen|样[品本]", name)  # three wells of each experiment; a sample can be what is compared
    if (wells or (once and ((mean or spread) if has(_RUNS, name) else (mean and spread and _numbered(before))))) and not has(rf"{_COLUMN[1]}|cohort|队列", str(before["name"]).strip()):
        return
    ys = named or [c for c in out.get("y") or [] if c in info and not is_id(info[c]) and not is_time(c) and not is_setting(info[c])] or (out.get("y") or [])[:1]
    moved, alone = _moved(out, current, info), _alone(before, _filters(found, current))
    if (moved and (len(ys) == 1 or not alone)) or (not moved and len(ys) == 1 and not alone):  # one group alone takes no measurement off the chart
        out["group"], out["y"] = before["name"], ys[:1]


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
    along = next((c for c in columns if c["name"] == out.get("x")), None) if kind == "line" else None
    names = {c["name"] for c in columns if along and _names(c, along)}  # a line runs through "Baseline" and "Week 4"
    for column, values in picked:
        if column in (out.get("x"), out.get("group"), *ys) or column in names:
            continue
        if kind in FLAT and out.get("x") not in settled and (not current or kind != current.get("kind") or out.get("x") in ids or (compared and out.get("group"))):
            out["x"] = column
        elif kind != "pie" and (not out.get("group") or (not current and out["group"] not in named)) and sum(c in named for c in ys) < 2:
            out["group"] = column
        elif compared and values:
            note = f"offline demo: {', '.join(values)} are drawn together, because the chart has no place left for {column}. To compare them, use {column} for the groups or the x axis."
            return [note]
    return []


def line_notes(req: Request, out: dict, columns: list[dict], current: dict, named: list[str], found: Found) -> list[str]:
    """What a line does not show: the measurements that made room for its groups, or the groups that it averages. A chart that was a line already gets the second note only when the filter for one group goes."""
    info = {c["name"]: c for c in columns}
    x, group, ys, was = out.get("x"), out.get("group"), out.get("y") or [], current.get("kind")
    if out.get("kind") != "line" or x not in info or not ys or (was and was not in (*FLAT, "line")):
        return []
    filters = _filters(found, current)
    if group and not (was == "line" and current.get("group")) and ys[0] not in named:
        gone = [c for c in current.get("y") or [] if c in info and c not in (ys[0], x, group, *req.away) and not is_id(info[c]) and not is_time(c)]
        # A dose that stood among the bars was no measurement.
        if gone := [c for c in gone if not (is_setting(info[c]) and info[c].get("even", True))]:
            return [f"offline demo: a chart with one line for each group shows one measurement. Left out: {_short(gone)}. To show another one, write 'line chart of {gone[0]} by {group} over {x}'."]
    if was == "line":
        averaged = [c for c in columns if _alone(c, current.get("filters") or []) and not is_id(c)]
    else:
        averaged = _averaged(req, out, columns, current)
        averaged = averaged if not group else [c for c in averaged if c["name"] == current.get("x") and group not in named]
        if len(averaged) > 1 and any(_alone(c, filters) for c in averaged):
            return []  # one of the groups was chosen, and the others with it
    averaged = [c for c in averaged if c["name"] not in (x, group, *ys) and int(c.get("unique") or 0) > 1 and not _names(c, info[x]) and not is_time(c["name"]) and not _alone(c, filters)]
    along = is_condition(x) or info[x].get("type") == "number"  # over names, a line averages no more than bars do
    if not averaged or not along or int(info[x].get("rows") or 0) <= int(info[x].get("unique") or 0):
        return []
    y = next((c for c in ys if c in info and not is_setting(info[c])), ys[0])
    few = next((c["name"] for c in averaged if int(c["unique"]) <= MOST_LINES), None)
    if len(averaged) > 1:
        listed = _short([c["name"] for c in averaged])
        return [f"offline demo: each line is the mean over all groups of {listed}. For one line each, write 'line chart of {y} by {few} over {x}'." if few else f"offline demo: each line is the mean over all groups of {listed}."]
    name = averaged[0]["name"]
    return [f"offline demo: each line is the mean over all values of '{name}'. For one line each, write 'line chart of {y} by {name} over {x}'." if few else f"offline demo: each line is the mean over all values of '{name}'."]
