"""Shared table utilities used by both ``figwright.plotting`` and ``figwright.offline``.

Keeping these neutral helpers here avoids bidirectional imports between the
plotting and offline-parsing subpackages.
"""

from __future__ import annotations

import re
from typing import Any


# ----------------------------------------------------------------- value formatting
def format_value(v: Any, numeric: bool) -> str:
    if numeric:
        fv = float(v)
        if fv.is_integer():
            return str(int(fv))
        return f"{fv:g}"
    return str(v)


# ------------------------------------------------------------------ column naming
def plain(name: str) -> str:
    """``OS_Months`` and ``osMonths`` both as ``os months``. ``nM`` and ``mL`` are units and stay whole."""
    split = re.sub(r"(?<=[a-z])(?=[A-Z])(?<!(?<![A-Za-z])[a-z](?=[A-Z](?![A-Za-z])))|(?<=[A-Z])(?=[A-Z][a-z])", " ", str(name))
    return re.sub(r"[\s_.]+", " ", split).strip().lower()


def words(english: str, chinese: str = "") -> re.Pattern:
    """English words that stand on their own, so that ``follow_up`` holds no ``low``, or any of the Chinese ones."""
    return re.compile(rf"(?<![a-z])(?:{english})(?![a-z])" + (f"|{chinese}" if chinese else ""))


def says(pattern: re.Pattern, name: str) -> bool:
    return bool(pattern.search(plain(name)) or pattern.search(str(name).lower()))


# ------------------------------------------------------------- follow-up time rank
_LENGTHS = "months?|mos?|weeks?|wks?|days?|years?|yrs?"
_TIME_NAMES = (
    re.compile(
        rf"^(?:(?:os|pfs|pfi|dfs|dfi|rfs|efs|dss|css|ttp|mfs|dmfs|(?:overall |(?:progression|disease|relapse|recurrence|event)[ -]free )?survival|follow ?-?up|fu|event) ?)?(?:time|{_LENGTHS}|duration)?$|^(?:fu|surv|s)time$"
        r"|(?:生存|随访|观察|缓解|无进展|无病)(?:时间|期)|^时间"
    ),
    words(r"aval|tte|time to event|time (?:from|since) randomi\w*|follow ?-?up|fup|surviv\w*|os|pfs|pfi|dfs|dfi|rfs|efs|dss|css|ttp|mfs|dmfs", "随访|生存"),
    words(r"time|duration|ttr", "时间|病程"),
    words(rf"{_LENGTHS}|hours?|hrs?|t", "月|周|天|日|年|小时"),
)
_UNIT_IN_BRACKETS = re.compile(rf"\s*[(（\[]\s*(?:in )?(?:{_LENGTHS}|[dhmwy]|个?月|周|天|日|年|小时)\s*[)）\]]\s*$", re.IGNORECASE)
# 'OS from initial diagnosis', 'Diagnosis to death', 'OS_dx' and '确诊后生存时间' are follow-up times. 'diag.time', 'Time to diagnosis' and '诊断时间' are not.
_DIAGNOSIS = r"(?<![a-z])(?:diag|dx)(?!to)[a-z]*"
_ONLY_A_DIAGNOSIS = (
    rf"^(?!.*(?<![a-z])(?:surviv\w*|os)(?![a-z])|.*(?<![a-z])(?:from|since|after|post)(?![a-z])(?:(?!(?<![a-z])to(?![a-z])).)*{_DIAGNOSIS}"
    rf"|.*{_DIAGNOSIS}[\W_]*(?:to|and|until)(?![a-z])).*{_DIAGNOSIS}"
)
NOT_TIME = words(
    rf"age|aged|birth|born|dob|date|id|no|year|point|pack|dose|start|entry|enrol\w*|admission|{_ONLY_A_DIAGNOSIS}|operati\w* time|surg\w* time|\w*thrombin|bleeding|stay|visits?|scores?",
    "年龄|岁|出生|日期|年份|编号|序号|住院|入院|入组|手术时间|凝血|出血|剂量|吸烟|^(?!.*(?:生存|随访|死亡)).*(?:诊断|确诊)",
)


def time_rank(name: str) -> int | None:
    """How clearly a name says that a column holds follow-up times. 0 is the clearest: 'time', 'OS (months)'."""
    return None if says(NOT_TIME, name) else next((i for i, p in enumerate(_TIME_NAMES) if says(p, name) or (i == 0 and says(p, _UNIT_IN_BRACKETS.sub("", name)))), None)


# ---------------------------------------------------------- condition & table design
_TIME_NAME = r"(?<![a-z])(?:time(?:[\s_-]?points?)?|days?|dates?|weeks?|hours?|hrs?|months?|years?|minutes?)(?![a-z])|时间|天数|日期|周数|月份|年份|小时"
AMOUNT = r"dose|conc|剂量|浓度"
CONDITION = rf"{AMOUNT}|(?<![a-z])(?:temp(?:erature)?|depth|passage|cycle|replicate|level)s?(?![a-z])|温度|深度|代数|重复"


def _has(pattern: str, text: str) -> re.Match | None:
    return re.search(pattern, text, re.IGNORECASE)


def is_time(name: str | None) -> bool:
    return bool(name and _has(_TIME_NAME, name))


def is_condition(name: str | None) -> bool:
    """Whether a column holds what was set, not what was measured: doses, times, temperatures."""
    return is_time(name) or bool(name and _has(CONDITION, name))


_DATE = r"\d{4}\D\d{1,2}(?:\D\d{1,2}(?!\d).*)?"  # the year first, so that the numbers give the order
_MOST = 100  # a text column with more values names rows, not groups or times
# What describes a day comes back again and again on a line over dates. Two sites sampled in turn do so as well, but they are two lines.
_OF_DAY = r"(?<![a-z])(?:week\s?days?|week\s?ends?|day\s?types?|weather|season|phase|holiday|light|work\s?days?|dow|sky|rain\w*)(?![a-z])|星期|周几|周末|日期?类型|天气|下雨|季节|昼夜|阶段|假日|假期|工作日"


def add_design(df, columns: list[dict]) -> None:
    """Add two marks to the columns whose values come back.

    ``even``: each value comes as often as the others, as doses do and measured levels do not.
    ``planned``: the same for a table with a few more controls or a few lost samples. The whole days until recovery come once at both ends and often between.
    ``labels``: the columns this text column only gives other names to, such as the weeks of a visit.
    """
    import numpy as np

    places = {}
    for c in columns:
        if 1 < c["unique"] < c["rows"]:
            places[c["name"]] = at = _places(df[c["name"]], c["type"] == "number")
            counts = np.bincount(at[at >= 0])
            c["even"] = bool(counts.min() == counts.max())
            c["planned"] = bool(2 * c["unique"] <= c["rows"] and (c["even"] or 6 <= 2 * counts.min() >= counts.max()))
    axes = [c for c in columns if c["name"] in places and (c["type"] == "number" or is_condition(c["name"]))]  # what a line can run along
    for c in columns:
        if c["type"] != "number" and c["name"] in places and c["unique"] <= _MOST:
            c["labels"] = [
                a["name"]
                for a in axes
                if a is not c
                and c["unique"] <= a["unique"]
                and _labels(places[c["name"]], places[a["name"]], bool(re.search(_OF_DAY, c["name"], re.IGNORECASE)))
            ]


def _places(column, number: bool):
    """For each row the place of its value on an axis: numbers and dates in order, other text as it comes. -1 stands for an empty cell."""
    import numpy as np
    import pandas as pd

    at, values = pd.factorize(column, sort=number)
    if number or not all(re.fullmatch(_DATE, str(v)) for v in values):
        return at
    order = sorted(range(len(values)), key=lambda i: [int(n) for n in re.findall(r"\d+", str(values[i]))])
    place = np.empty(len(values) + 1, dtype=int)
    place[order], place[-1] = range(len(values)), -1
    return place[at]


def _labels(names, along, stretches=False) -> bool:
    """Whether every value of ``along`` has one name, and each name one stretch of them. One name may come back: winter, or baseline, drug, baseline."""
    import numpy as np

    both = (names >= 0) & (along >= 0)
    names, along = names[both], along[both]
    if not names.size:
        return False
    found = np.full(along.max() + 1, -1)
    found[along] = names
    if (found[along] != names).any():
        return False
    found = found[found >= 0]
    return stretches or 1 + np.count_nonzero(np.diff(found)) <= np.unique(found).size + 1


__all__ = [
    "AMOUNT",
    "CONDITION",
    "NOT_TIME",
    "add_design",
    "format_value",
    "is_condition",
    "is_time",
    "plain",
    "says",
    "time_rank",
    "words",
]
