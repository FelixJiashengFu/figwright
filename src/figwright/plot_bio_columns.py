"""Which column of a table plays which part in a survival, dose-response or forest plot.

A survival curve drawn from the wrong column looks like any other. So a column the
user named is used or refused, never exchanged; a part left open is filled by the
names and values of the columns and kept in ``guessed``, which the chart reports;
and a table that gives no clear answer is an error that says what is missing.
"""

from __future__ import annotations

import re
from typing import Any

from .plot_filters import PlotError, _format_value, is_number

MAX_GROUPS = 8
_MAX_STATES = 12  # more distinct values than this are measurements, not states
_NOT_FILLED = {"", "na", "n/a", "nan", "<na>", "#n/a", "null", "--", "'--"}


# --------------------------------------------------------------------- names of columns
def _plain(name: str) -> str:
    """``OS_Months`` and ``osMonths`` both as ``os months``. ``nM`` and ``mL`` are units and stay whole."""
    split = re.sub(r"(?<=[a-z])(?=[A-Z])(?<!(?<![A-Za-z])[a-z](?=[A-Z](?![A-Za-z])))|(?<=[A-Z])(?=[A-Z][a-z])", " ", str(name))
    return re.sub(r"[\s_.]+", " ", split).strip().lower()


def words(english: str, chinese: str = "") -> re.Pattern:
    """English words that stand on their own, so that ``follow_up`` holds no ``low``, or any of the Chinese ones."""
    return re.compile(rf"(?<![a-z])(?:{english})(?![a-z])" + (f"|{chinese}" if chinese else ""))


def says(pattern: re.Pattern, name: str) -> bool:
    return bool(pattern.search(_plain(name)) or pattern.search(str(name).lower()))


def first_named(names: list[str], *patterns: re.Pattern) -> str | None:
    """The column that fits the earliest of some patterns, in table order within one."""
    return next((c for pattern in patterns for c in names if says(pattern, c)), None)


def tag(name: Any) -> str:
    """A column name or a value as a message quotes it."""
    text = " ".join(str(name).split())
    return f"'{text if len(text) <= 60 else text[:57] + '...'}'"


def _listed(labels: list[str], limit: int = 6) -> str:
    return ", ".join(tag(v)[1:-1] for v in labels[:limit]) + (", ..." if len(labels) > limit else "")


# --------------------------------------------------------------------------- the event
_EVENT = {
    "1", "yes", "y", "true", "event", "dead", "death", "died", "deceased", "expired", "relapse", "relapsed", "recurrence", "recurred",
    "progressed", "progression", "recurred/progressed", "failed", "failure", "死亡", "已死亡", "死", "已故", "去世", "已去世", "病故", "逝世", "身故",
    "复发", "已复发", "进展", "已进展", "事件", "有事件", "发生", "已发生", "是",
}
_CENSORED = {
    "0", "no", "n", "false", "censored", "censor", "alive", "living", "survived", "lost", "lost to follow-up", "lost to follow up", "ltfu",
    "none", "no event", "event-free", "event free", "disease-free", "disease free", "diseasefree", "progression-free", "relapse-free",
    "存活", "生存", "健在", "在世", "带瘤生存", "无瘤生存", "无病生存", "删失", "截尾", "失访", "未发生", "未死亡", "未复发", "未进展",
    "无事件", "无复发", "无进展", "否", "无",
}
_YES_NO = {"0", "1", "yes", "no", "y", "n", "true", "false", "是", "否"}
_OUTCOME = (_EVENT | _CENSORED) - _YES_NO - {"none", "无", "发生", "已发生", "未发生"}

# The same end point in the name of the event and of its time.
_END_POINTS = {
    "os": words("os|overall survival", "总生存"), "pfs": words("pfs|pfi|progression free", "无进展"), "dfs": words("dfs|dfi|disease free", "无病"),
    "rfs": words("rfs|relapse free|recurrence free", "无复发"), "efs": words("efs|event free", "无事件"), "dss": words("dss|css", "疾病特异"),
    "ttp": words("ttp"), "mfs": words("mfs|dmfs|metastasis free", "无转移"),
}
_ANY_END_POINT = words("os|pfs|pfi|dfs|dfi|rfs|efs|dss|css|ttp|mfs|dmfs")
_CENSOR_NAME = words(r"cens\w*|cnsr\w*", "删失|截尾")
_CDISC_CENSOR = re.compile(r"\s*cnsr\s*", re.IGNORECASE)  # the one name with a definition: 0 is the event, other numbers say why a row is censored
_ALIVE_NAME = re.compile(r"^(?:is |was )?(?:alive|survived|living)$|^(?:是否)?(?:存活|生存|健在|在世)$")
_EITHER_WAY = words(r"surviv\w*|vital", "生存|存活")  # 1 could mean alive as well as dead
_EVENT_NAMES = (
    re.compile(r"^(?:event|status|state|death|died|dead|cens\w*|cnsr|outcome|fustat|vital(?: status)?|relapsed?|progression|recurrence|e|d|delta)$"
               r"|^(?:生存状态|存活状态|事件|事件状态|终点事件|结局|转归|状态|死亡|是否死亡|删失|复发|是否复发)$"),
    words(r"event|dead|death|died|deceased|mortality|cens\w*|cnsr\w*|relapse\w*|recur\w*|progress\w*|vital|os|pfs|pfi|dfs|dfi|rfs|efs|dss|ttp|mfs|dmfs",
           "事件|死亡|删失|截尾|复发|进展|结局|转归|生存状态|存活状态|终点"),
    re.compile(r"(?:patient|disease|follow ?-?up|last|current|survival) (?:status|state)|(?:病人|患者|随访|疾病|末次|目前).*(?:状态|情况)|是否(?:存活|生存|健在|在世)|^(?:alive|survived)$"),
)
_NOT_EVENT = words(r"time|date|months?|days?|weeks?|years?|yrs?|cause|age|history", "时间|日期|原因|年|月|天|病史|家族史")


def cell_text(series):
    """Every cell as the text the interface lists it by, None where nothing was filled in."""
    numeric = is_number(series)
    names = {v: _format_value(v, numeric).strip() for v in series.dropna().unique()}
    return series.map({v: None if text.lower() in _NOT_FILLED else text for v, text in names.items()}).astype(object).where(series.notna(), None)


def _states(series) -> list[str]:
    """The distinct labels of a column that could hold states, else an empty list."""
    if series.nunique() > _MAX_STATES + len(_NOT_FILLED):
        return []
    labels = cell_text(series).dropna().unique().tolist()
    if is_number(series):
        labels.sort(key=float)  # 0, 1, 2, and not as they turn up in the rows
    return labels if len(labels) <= _MAX_STATES else []


def _is_event(label: str) -> bool | None:
    word = label.lower()
    coded = re.fullmatch(r"([01])\s*[:：=]\s*(.+)", word)  # '1:DECEASED', the way cBioPortal writes it
    if coded:
        known = _is_event(coded[2])
        return coded[1] == "1" if known is None else known
    return True if word in _EVENT else False if word in _CENSORED else None


def read_states(name: str, labels: list[str]) -> dict | None:
    """Sort the labels of an event column into ``event`` and ``censored``; None when that is not clear."""
    low = {v.lower() for v in labels}
    if _CDISC_CENSOR.fullmatch(name) and labels and all(v.isdecimal() for v in labels):
        if "0" not in low and len(low) > 1:
            return None
        codes = [v == "0" for v in labels]
    elif low and low <= {"1", "2"} and "2" in low:
        if "是否" in name:  # a questionnaire writes 1 for yes and 2 for no, a trial often 2 for the event
            return None
        codes = [v == "2" for v in labels]
    else:
        codes = [_is_event(v) for v in labels]
        if not labels or None in codes:
            return None
        # "censored: yes" and "alive: yes" can be read in one way only. "censored: 1" cannot, see coding_note.
        if low <= _YES_NO and (says(_ALIVE_NAME, name) or (says(_CENSOR_NAME, name) and not low <= {"0", "1"})):
            codes = [not code for code in codes]
    return {key: [v for v, code in zip(labels, codes, strict=True) if code is wanted] for key, wanted in (("event", True), ("censored", False))}


def _either_way(name: str, labels: list[str]) -> bool:
    """'censored: 1' could mean that the row is censored, or that it is not."""
    return says(_CENSOR_NAME, name) and not _CDISC_CENSOR.fullmatch(name) and set(labels) <= {"0", "1"}


def coding_note(name: str, coding: dict, chosen: str | None) -> str | None:
    """How the event column was read, unless there is only one way to read it."""
    event, rest = coding["event"], coding["censored"]
    labels = {v.lower() for v in event + rest}
    if chosen:
        return f"in {tag(name)}, {_listed([chosen])} is the event and every other value counts as censored: {_listed(rest)}" if len(rest) > 1 else None
    if _CDISC_CENSOR.fullmatch(name) and all(v.isdecimal() for v in labels):
        return f"in {tag(name)}, 0 was read as the event and every other number as censored, which is how CDISC defines this column; if 1 means the event in your table, choose 1 as the event value"
    if labels <= {"1", "2"} and event == ["2"]:
        return f"{tag(name)} is coded 1 and 2; 2 was read as the event and 1 as censored"
    if _either_way(name, event + rest):
        return f"in {tag(name)}, 1 was read as the event; if 1 means censored there, choose 0 as the event value"
    if not event or not rest or (labels <= _YES_NO and _is_event(event[0]) and not says(_EITHER_WAY, name)):
        return None
    return f"in {tag(name)}, {_listed(event)} was read as the event and {_listed(rest)} as censored"


def _asked_value(value: Any, labels: list[str]) -> str | None:
    """The label a chosen event value stands for: 0, 0.0 and '0' are the same, and so are ``true`` and ``yes``."""
    known = {True: ("1", "yes", "true", "y", "是"), False: ("0", "no", "false", "n", "否")}
    for word in known[value] if isinstance(value, bool) else (str(value).strip(),):
        for label in labels:
            if label == word or label.lower() == word.lower():
                return label
        try:
            return next(label for label in labels if re.fullmatch(r"[+-]?\d+(\.\d+)?", label) and float(label) == float(word))
        except (ValueError, StopIteration):
            continue
    return None


def _event_column(df, skip: tuple, wanted: Any) -> str | None:
    """The column that says whether the event happened, going by its name and its values."""
    found = []
    for order, c in enumerate(df.columns):
        labels = [] if c in skip else _states(df[c])
        rank = next((i for i, pattern in enumerate(_EVENT_NAMES) if says(pattern, c)), None)
        if {v.lower().split(":")[-1].strip() for v in labels} & _OUTCOME:
            rank = min(1, 1 if rank is None else rank)
        if not labels or rank is None or says(_NOT_EVENT, c):
            continue
        clear = read_states(c, labels) is not None and not _either_way(c, labels) if wanted is None else _asked_value(wanted, labels) is not None
        # A chosen value belongs to a column that has it. Otherwise the name decides, and an unclear
        # column is asked about rather than passed over for one with a less fitting name.
        found.append(((rank, not clear) if wanted is None else (not clear, rank), order, c))
    return min(found)[-1] if found else None


def _coding(df, y: str, wanted: Any, named: bool) -> tuple[dict, str | None]:
    labels = _states(df[y])
    if wanted is not None:
        # Any column may hold a chosen value, but only the first few others are worth listing.
        every = labels or cell_text(df[y]).dropna().unique().tolist()
        chosen = _asked_value(wanted, every)
        if chosen is None:
            raise PlotError(f"{tag(wanted)} does not occur in the event column {tag(y)}.")
        return {"event": [chosen], "censored": [v for v in every if v != chosen][:_MAX_STATES]}, chosen
    coding = read_states(y, labels)
    if coding:
        return coding, None
    if not labels:
        raise PlotError(f"The event column {tag(y)} must hold two states, such as 1 and 0 or 'dead' and 'alive'.")
    if named:
        raise PlotError(f"{tag(y)} holds these values: {_listed(labels, 12)}. Choose the one that means the event happened (the event value); the others count as censored.")
    raise PlotError(f"{tag(y)} looks like the event column and holds these values: {_listed(labels, 12)}. Choose it as the event column, then choose the value that means the event happened.")


# ---------------------------------------------------------------------------- the time
_SURVIVAL_NEEDS = "A survival plot needs a follow-up time column and an event column (1 = event, 0 = censored)."
_TIME_NAMES = (
    re.compile(r"^(?:(?:os|pfs|pfi|dfs|dfi|rfs|efs|dss|css|ttp|mfs|dmfs|survival|follow ?-?up|event) ?)?(?:time|months?|weeks?|days?|years?|duration)?$|^(?:fu|surv)time$"
               r"|(?:生存|随访|观察|缓解|无进展|无病)(?:时间|期)|^时间"),
    words(r"time|aval|follow ?-?up|fup|surviv\w*|duration|os|pfs|pfi|dfs|dfi|rfs|efs|dss|css|ttp|ttr|mfs|dmfs|tte", "时间|随访|生存|病程"),
    words("months?|mos?|weeks?|wks?|days?|years?|yrs?|hours?|hrs?|t", "月|周|天|日|年|小时"),
)
NOT_TIME = words(
    r"age|aged|birth|born|dob|date|id|no|year|point|pack|dose|start|entry|enrol\w*|admission|operati\w* time|surg\w* time|\w*thrombin|bleeding",
    "年龄|岁|出生|日期|年份|编号|序号|住院|入院|入组|手术时间|诊断|确诊|凝血|出血|剂量|吸烟",
)
_NOT_A_DURATION = re.compile(r"\d{2,4}[-/.年]\d{1,2}[-/.月]\d{1,4}")


def not_numbers(df, name: str, part: str) -> PlotError:
    import pandas as pd

    cells = cell_text(df[name]).dropna()
    bad = cells[pd.to_numeric(cells, errors="coerce").isna()]
    example = f", for example {tag(bad.iloc[0])}" if len(bad) else ""
    return PlotError(f"{tag(name)} cannot be used as the {part}: {len(bad)} of its cells are not plain numbers{example}. Correct the table, then open it again.")


def reads_like_numbers(series) -> bool:
    """Text that was meant as numbers, such as '12 months' or one '>36' among plain ones."""
    cells = cell_text(series).dropna()
    counted = cells.str.match(r"\s*[<>≥≤~约]?\s*\d").sum()
    return bool(len(cells)) and 2 * counted > len(cells) and not cells.str.match(_NOT_A_DURATION).any()


def _end_point(name: str) -> str | None:
    return next((key for key, pattern in _END_POINTS.items() if says(pattern, name)), None)


def _time_column(df, numeric: list[str], skip: tuple, event: str) -> str:
    wanted, found, text, other, short = _end_point(event), [], [], [], []
    for order, c in enumerate(df.columns):
        mine = _end_point(c)
        if c in skip or says(NOT_TIME, c) or (wanted and mine and mine != wanted):
            continue
        rank = next((i for i, pattern in enumerate(_TIME_NAMES) if says(pattern, c)), None)
        entry = (not (wanted and mine), 9 if rank is None else rank, order, c)
        if c not in numeric:
            text += [entry] if rank in (0, 1) and reads_like_numbers(df[c]) else []
        elif df[c].nunique() > 2:
            (other if rank is None else found).append(entry)
        elif rank == 0 and not df[c].dropna().isin([0, 1]).all():  # 'EVENT' or 'OS' with 0 and 1 says whether, not when
            short.append(entry)
    if text and (not found or min(text)[:2] < min(found)[:2]):
        raise not_numbers(df, min(text)[-1], "follow-up time")
    found = found or (other if len(other) == 1 else short)
    if not found:
        raise PlotError(f"{_SURVIVAL_NEEDS} No numeric column is named like a follow-up time: choose it yourself. Dates have to be turned into a duration first.")
    return min(found)[-1]


def survival_columns(df, x: str | None, ys: list[str], group: str | None, open_group: bool, numeric: list[str], wanted: Any) -> tuple:
    """``(time, event, group, options)`` with the coding of the event settled on the whole table."""
    named = next((c for c in ys if read_states(c, _states(df[c]))), ys[0] if ys else None)
    y = named or _event_column(df, (x, group), wanted)
    if not y:
        raise PlotError(f"{_SURVIVAL_NEEDS} No column is named like an event status: choose it yourself.")
    coding, event_value = _coding(df, y, wanted, named=bool(named))
    if x and x not in numeric:
        raise not_numbers(df, x, "follow-up time")
    x = x or _time_column(df, numeric, (y, group), y)
    crowded = None
    if open_group:
        group, crowded = group_column(df, numeric, (x, y), _ARMS)
    return x, y, group, {"event_value": event_value, "coding": coding, "crowded": crowded}

# --------------------------------------------------------------------------- the groups
_ARMS = words(r"arms?|armcd|groups?|treat\w*|trt(?:\d\d)?[pa]?n?|therap\w*|cohort|regimen|intervention|randomi\w*|drug", "分组|组别|治疗|处理|干预|方案|用药|队列|^组$")
_SEX = words("sex|gender", "性别")
_NOT_GROUP = words(r"date|time|duration|cycles?|dose|respon\w*|age|rep\w*|plate|well|batch|experiment|run|cause",
                    "日期|时间|周期|剂量|疗效|次数|年龄|重[复複]|平行|板|孔|批次|住院号|原因")
_NAME = words("id|name", "编号|姓名")  # of a patient, unless it is 'Compound name'


def group_column(df, numeric: list[str], skip: tuple, names: re.Pattern) -> tuple[str | None, str | None]:
    """``(group, crowded)``: the column that splits the rows, or the one that would if it had fewer groups."""
    found = []
    for order, c in enumerate(df.columns):
        fits, levels = says(names, c), df[c].nunique()
        if c in skip or says(_NOT_GROUP, c) or (says(_NAME, c) and not fits):
            continue
        if not fits and (c in numeric or any(says(p, c) for p in _EVENT_NAMES) or {v.lower() for v in _states(df[c])} & _OUTCOME):
            continue
        if levels > MAX_GROUPS and fits and c not in numeric and 2 * levels <= len(df):
            return None, c
        if 2 <= levels <= MAX_GROUPS and levels < (len(df) if fits else len(df) / 2):
            found.append((0 if fits else 2 if says(_SEX, c) else 1, order, c))
    return (min(found)[-1] if found else None), None


# ------------------------------------------------------------------------- the report
def matched_note(spec: dict) -> str | None:
    """Which columns were matched by name, for the user to check."""
    guessed = spec["guessed"]
    x, y, group = {"survival": ("time", ("event",), "group"), "dose": ("dose", ("response",) * 99, "compound"), "forest": ("study", ("estimate", "lower limit", "upper limit"), "")}[spec["kind"]]
    parts = [f"{x} = {tag(guessed['x'])}"] if guessed.get("x") else []
    parts += [f"{word} = {tag(c)}" for word, c in zip(y, (guessed.get("y") or [])[:6], strict=False)]
    parts += [f"{group} = {tag(guessed['group'])}"] if guessed.get("group") else []
    return f"columns matched by name: {', '.join(parts)}; check that these are the right ones" if parts else None
