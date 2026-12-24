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

# What a time runs to, and what an event column records. A curve needs both to be the same.
_END_POINTS = {
    "death": words(r"os|dss|css|overall survival|death|dead|died|deceased|mortality|vital", "总生存|疾病特异|死亡|去世|身故"),
    "recurrence": words(r"dfs|dfi|rfs|disease[ -]?free|recur\w*|relaps\w*", "无病|复发"),
    "progression": words(r"pfs|pfi|ttp|progress\w*", "进展"),
    "metastasis": words(r"d?mfs|metasta\w*", "转移"),
    "graft": words(r"(?:(?:allo)?grafts?|implants?|access|stents?|kidney|device) (?:surviv\w*|loss|lost|fail\w*|time|status)|patency|explant\w*", "(?:移植[物肾肝]|种植体|植入物)(?:存活|生存|丢失|失功|失败)|通畅"),
    "any event": words(r"efs|event[ -]?free", "无事件"),
    "another": words(r"respon\w*|(?<!from )(?<!since )(?<!after )(?:treatment|therapy|surgery)|tumou?r event|discharge|symptoms?|onset|illness|wait\w*",
                     "治疗(?!后)|手术(?!后)|出院|病程|症状|发病|等待"),
}
_ANY_END_POINT = words("os|pfs|pfi|dfs|dfi|rfs|efs|dss|css|ttp|mfs|dmfs")
_CENSOR_NAME = words(r"cens\w*|cnsr\w*", "删失|截尾")
_STATUS = words("status|state", "状态|情况")
_CDISC_CENSOR = re.compile(r"\s*cnsr\s*", re.IGNORECASE)  # the one name with a definition: 0 is the event, other numbers say why a row is censored
# 'Alive', 'Relapse-free' and '未复发' ask whether all is well. 'Progression-free survival' is the name of an end point.
_WELL = words(r"alive|living|survived|(?:event|disease|relapse|recurrence|progression|metastas[ie]s|failure)[ -]?free(?!(?: |-)?(?:surv|int))"
              r"|(?:no|not|without) (?:events?|death|dead|died|deceased|relapsed?|recurrence|recurred|progression|progressed)",
              "[无未](?:死亡|复发|进展|事件|发生|转移)(?!生存)|健在|在世|存活(?!状态|情况|时间|率)|^(?:是否)?生存$")
_ILL = words(r"dead|death|died|deceased|expired|events?|relapsed?|recurrence|recurred|progress(?:ed|ion)|failed|failure", "死亡|已故|去世|病故|逝世|身故|复发|进展|事件")
_SURVIVAL = words(r"surviv\w*|vital", "生存|存活")  # 1 could mean alive as well as dead
_LOST = words(r"censor\w*|lost|ltfu", "删失|截尾|失访")
_EVENT_NAMES = (
    re.compile(r"^(?:event|status|state|death|died|dead|cens\w*|cnsr|outcome|fustat|vital(?: status)?|relapsed?|progression|recurrence|e|d|delta)$"
               r"|^(?:生存状态|存活状态|事件|事件状态|终点事件|结局|转归|状态|死亡|是否死亡|删失|复发|是否复发)$"),
    words(r"event|dead|death|died|deceased|mortality|cens\w*|cnsr\w*|relapse\w*|recur\w*|progress\w*|vital|os|pfs|pfi|dfs|dfi|rfs|efs|dss|ttp|mfs|dmfs"
          r"|(?:(?:allo)?grafts?|implants?|access|stents?|patency|kidney|device) (?:loss|lost|fail\w*)",
           "(?:移植[物肾肝]|种植体|植入物)(?:丢失|失功|失败)|事件|死亡|删失|截尾|复发|进展|结局|转归|生存状态|存活状态|终点"),
    re.compile(r"(?:patient|disease|follow ?-?up|last|current|survival) (?:status|state)|(?:病人|患者|随访|疾病|末次|目前).*(?:状态|情况)|是否(?:存活|生存|健在|在世)|^(?:alive|living|survived)(?: status)?$"),
)
_NOT_EVENT = words(r"time|date|months?|days?|weeks?|years?|yrs?|cause|age|history|prior|previous", "时间|日期|原因|年|月|天|病史|家族史|既往")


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


def _meaning(text: str) -> bool | None:
    """Whether words such as 'dead of disease' or 'alive with disease' say that the event happened."""
    known = _is_event(text.strip())
    if known is not None:
        return known
    ill = says(_ILL, _WELL.sub(" ", _plain(text)))
    return None if ill == (says(_WELL, text) or says(_LOST, text)) else ill


_CODE_FIRST = re.compile(r"(\d+)\s*[=:：＝]\s*([^\d,;/|，；、()（）\[\]=:：＝]+)")
_WORD_FIRST = re.compile(r"([^\d,;/|，；、()（）\[\]=:：＝]+?)\s*[=:：＝]\s*(\d+)")
_CODE_IN_BRACKETS = re.compile(r"([^\d,;/|，；、()（）\[\]=:：＝]+)[(（]\s*(\d+)\s*[)）]")  # 'Dead(0)/Alive(1)'
_IN_BRACKETS = re.compile(r"[(（\[]([^()（）\[\]]*)[)）\]]")
_CODE_OR_WORD = re.compile(r"\d+|[^\W\d_][^\d,;/|，；、()（）\[\]=:：＝]*")


def _paired(text: str, *, enclosed: bool) -> dict[str, str | None]:
    """The codes that stand beside their words: '0死亡 1生存', '1-alive 2-dead', 'dead 1, alive 2' and '0/1 = alive/dead'.

    Brackets that hold several codes and a state explain the codes, so a code whose word cannot be told gets None there.
    """
    parts = [part.strip(" -–_.") for part in _CODE_OR_WORD.findall(text)]
    codes, said = [part for part in parts if part.isdecimal()], [part for part in parts if not part.isdecimal()]
    order = "".join("0" if part.isdecimal() else "w" for part in parts)
    known = [_meaning(word) is not None for word in said]
    if len(set(codes)) < 2:
        return {}
    in_turn = re.fullmatch("(?:0w)+|(?:w0)+", order)
    if not any(known):  # '0好转 1恶化' explains the codes in words that are not known here, 'within 1 or 2 years' does not
        return dict.fromkeys(codes) if enclosed and in_turn and not any(says(_NOT_EVENT, word) or word.lower() in ("or", "and", "to") for word in said) else {}
    if in_turn or (len(codes) == len(said) and order in ("0" * len(codes) + "w" * len(said), "w" * len(said) + "0" * len(codes))):
        pairs = dict(zip(codes, said, strict=True))
    elif re.fullmatch("w(?:0w)+", order):  # 'Status 1-alive 2-dead'
        pairs, known = dict(zip(codes, said[1:], strict=True)), known[1:]
    else:
        pairs = dict.fromkeys(codes)
    return pairs if enclosed or (all(known) and None not in pairs.values()) else {}


def _said_codes(name: str) -> dict[str, bool | None]:
    """The codes a heading explains, as in 'Status (0=dead, 1=alive)': whether each one is the event, or None for a word not known."""
    inside = next((part for part in _IN_BRACKETS.findall(name) if len(_CODE_OR_WORD.findall(part)) > 2), None)
    pairs = _paired(inside, enclosed=True) if inside else {} if _IN_BRACKETS.search(name) else _paired(name, enclosed=False)
    if not pairs or None in pairs.values():
        pairs = {code: word for code, word in _CODE_FIRST.findall(name)} or {code: word for word, code in _WORD_FIRST.findall(name)} or pairs
    if not pairs:
        return {code: known for word, code in _CODE_IN_BRACKETS.findall(name) if (known := _meaning(word)) is not None}
    asked = re.split(r"[(（\[=:：＝\d]", name)[0]
    turned = says(_WELL, asked) or says(_CENSOR_NAME, asked)
    return {code: known != turned if known is not None and word.strip().lower() in _YES_NO else known
            for code, word in pairs.items() for known in (_meaning(word) if word else None,)}


def _codes(name: str, labels: list[str]) -> list[bool] | None:
    """Whether each label means that the event happened; None when that is not clear."""
    low, said = {v.lower() for v in labels}, _said_codes(name)
    if low & set(said):
        codes = [said.get(v) for v in labels]
        if len(labels) == 2 and codes.count(None) == 1 and any(v not in said for v in labels):
            codes = [code if code is not None else not codes[1 - i] for i, code in enumerate(codes)]
        return None if None in codes or (len(labels) > 2 and sum(codes) != 1) else codes
    if _CDISC_CENSOR.fullmatch(name) and labels and all(v.isdecimal() for v in labels):
        return None if "0" not in low and len(low) > 1 else [v == "0" for v in labels]
    well = says(_WELL, name)
    # '是否' is a questionnaire, which writes 1 for yes and 2 for no. A trial often writes 2 for the event.
    if low and low <= {"1", "2"} and "2" in low:
        return None if well or "是否" in name else [v == "2" for v in labels]
    codes = [_is_event(v) for v in labels]
    if not labels or None in codes:
        return None
    if low <= _YES_NO:
        numbers = low <= {"0", "1"}
        if well and (says(_ILL, _WELL.sub(" ", _plain(name))) or (numbers and says(_STATUS, name))):
            return None  # 'Dead or alive' and 'Disease-free status' do not say what 1 stands for
        # "censored: yes" and "alive: yes" can be read in one way only. "censored: 1" cannot, see coding_note.
        if well or (says(_CENSOR_NAME, name) and not numbers):
            codes = [not code for code in codes]
    return codes


def read_states(name: str, labels: list[str]) -> dict | None:
    """Sort the labels of an event column into ``event`` and ``censored``; None when that is not clear."""
    codes = _codes(name, labels)
    return codes and {key: [v for v, code in zip(labels, codes, strict=True) if code is wanted] for key, wanted in (("event", True), ("censored", False))}


def _either_way(name: str, labels: list[str]) -> bool:
    """'censored: 1' could mean that the row is censored, or that it is not."""
    return says(_CENSOR_NAME, name) and not _CDISC_CENSOR.fullmatch(name) and set(labels) <= {"0", "1"} and not _said_codes(name)


def coding_note(name: str, coding: dict, chosen: str | None) -> str:
    """How the event column was read. Always said, since a curve of the living looks like any other."""
    event, rest = coding["event"], coding["censored"]
    labels = {v.lower() for v in event + rest}
    if not rest:
        return f"in {tag(name)}, {_listed(event)} was read as the event; no row is censored"
    if not event:
        return f"in {tag(name)}, {_listed(rest)} was read as censored; no row has the event"
    if chosen:
        return f"in {tag(name)}, {_listed([chosen])} is the event and every other value counts as censored: {_listed(rest)}"
    if _CDISC_CENSOR.fullmatch(name) and all(v.isdecimal() for v in labels):
        return f"in {tag(name)}, 0 was read as the event and every other number as censored, which is how CDISC defines this column; if 1 means the event in your table, choose 1 as the event value"
    if labels <= {"1", "2"} and event == ["2"] and not _said_codes(name):
        return f"{tag(name)} is coded 1 and 2; 2 was read as the event and 1 as censored"
    if _either_way(name, event + rest) or (labels <= {"0", "1"} and says(_SURVIVAL, name) and event == ["1"] and not _said_codes(name)):
        return f"in {tag(name)}, 1 was read as the event; if 1 means censored there, choose 0 as the event value"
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


def event_rank(name: str, labels: list[str]) -> int | None:
    """How clearly a column says that it holds an event, by its name and its values. 0 is the clearest."""
    if says(_NOT_EVENT, name):
        return None
    rank = next((i for i, pattern in enumerate(_EVENT_NAMES) if says(pattern, name)), None)
    if {v.lower().split(":")[-1].strip() for v in labels} & _OUTCOME:
        rank = min(1, 1 if rank is None else rank)
    return rank


def _event_columns(df, skip: tuple, wanted: Any) -> list[tuple[bool, str]]:
    """The columns that could say whether the event happened, the likeliest first, each with whether its values can be read."""
    found = []
    for order, c in enumerate(df.columns):
        if c in skip or says(_NOT_EVENT, c) or (is_number(df[c]) and not any(says(p, c) for p in _EVENT_NAMES)):
            continue
        labels = _states(df[c])
        rank = event_rank(c, labels)
        if not labels or rank is None:
            continue
        clear = read_states(c, labels) is not None and not _either_way(c, labels) if wanted is None else _asked_value(wanted, labels) is not None
        # A chosen value belongs to a column that has it. Otherwise the name decides, and an unclear
        # column is asked about rather than passed over for one with a less fitting name.
        found.append(((rank, not clear) if wanted is None else (not clear, rank), order, clear, c))
    return [(clear, c) for *_, clear, c in sorted(found)]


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
_LENGTHS = "months?|mos?|weeks?|wks?|days?|years?|yrs?"
_TIME_NAMES = (
    re.compile(rf"^(?:(?:os|pfs|pfi|dfs|dfi|rfs|efs|dss|css|ttp|mfs|dmfs|(?:overall |(?:progression|disease|relapse|recurrence|event)[ -]free )?survival|follow ?-?up|fu|event) ?)?(?:time|{_LENGTHS}|duration)?$|^(?:fu|surv|s)time$"
               r"|(?:生存|随访|观察|缓解|无进展|无病)(?:时间|期)|^时间"),
    words(r"aval|tte|time to event|time (?:from|since) randomi\w*|follow ?-?up|fup|surviv\w*|os|pfs|pfi|dfs|dfi|rfs|efs|dss|css|ttp|mfs|dmfs", "随访|生存"),
    words(r"time|duration|ttr", "时间|病程"),
    words(rf"{_LENGTHS}|hours?|hrs?|t", "月|周|天|日|年|小时"),
)
_UNIT_IN_BRACKETS = re.compile(rf"\s*[(（\[]\s*(?:in )?(?:{_LENGTHS}|[dhmwy]|个?月|周|天|日|年|小时)\s*[)）\]]\s*$", re.IGNORECASE)
# 'OS from initial diagnosis', 'Diagnosis to death', 'OS_dx' and '确诊后生存时间' are follow-up times. 'diag.time', 'Time to diagnosis' and '诊断时间' are not.
_DIAGNOSIS = r"(?<![a-z])(?:diag|dx)(?!to)[a-z]*"
_ONLY_A_DIAGNOSIS = (rf"^(?!.*(?<![a-z])(?:surviv\w*|os)(?![a-z])|.*(?<![a-z])(?:from|since|after|post)(?![a-z])(?:(?!(?<![a-z])to(?![a-z])).)*{_DIAGNOSIS}"
                     rf"|.*{_DIAGNOSIS}[\W_]*(?:to|and|until)(?![a-z])).*{_DIAGNOSIS}")
NOT_TIME = words(
    rf"age|aged|birth|born|dob|date|id|no|year|point|pack|dose|start|entry|enrol\w*|admission|{_ONLY_A_DIAGNOSIS}|operati\w* time|surg\w* time|\w*thrombin|bleeding|stay|visits?|scores?",
    "年龄|岁|出生|日期|年份|编号|序号|住院|入院|入组|手术时间|凝血|出血|剂量|吸烟|^(?!.*(?:生存|随访|死亡)).*(?:诊断|确诊)",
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


def time_rank(name: str) -> int | None:
    """How clearly a name says that a column holds follow-up times. 0 is the clearest: 'time', 'OS (months)'."""
    return None if says(NOT_TIME, name) else next((i for i, p in enumerate(_TIME_NAMES) if says(p, name) or (i == 0 and says(p, _UNIT_IN_BRACKETS.sub("", name)))), None)


def end_points(*names: str) -> set[str]:
    """What happens at the end of a time, or what an event column records, as far as the names say it."""
    found = {key for key, pattern in _END_POINTS.items() for name in names if says(pattern, name)}
    for other in ("another", "death"):  # 'Time from surgery to relapse', and 'Progression or death' is what PFS counts
        found = found - {other} or found
    return found


def clash(time: str, event: set[str]) -> bool:
    """Whether a time belongs to another end point than the event."""
    mine = end_points(time)
    return bool(mine and event and not mine & event)


def _time_column(df, numeric: list[str], skip: tuple, event: str, happened: list[str]) -> str:
    wanted, short_names = end_points(event, *happened), set(_ANY_END_POINT.findall(_plain(event)))
    # 'Status' beside 'Progression' is not the end of a PFS time: that one has an event column of its own.
    taken = set() if wanted else end_points(*(c for c in df.columns if c not in (*skip, event) and time_rank(c) is None and any(says(p, c) for p in _EVENT_NAMES[:2])))
    found, text, other, short = [], [], [], []
    for order, c in enumerate(df.columns):
        if c in skip or says(NOT_TIME, c):
            continue
        rank = time_rank(c)
        same = not short_names.isdisjoint(_ANY_END_POINT.findall(_plain(c)))
        # 'days_to_death' is often filled in for the dead only, and then it is no better than any other time.
        fits = bool(wanted & end_points(c)) and df[c].notna().mean() > 0.9 if wanted else not taken & end_points(c)
        entry = ((clash(c, wanted), not same, not fits, 9 if rank is None else rank), order, c)
        if c not in numeric:
            text += [entry] if rank in (0, 1, 2) and reads_like_numbers(df[c]) else []
        elif df[c].nunique() > 2:
            (other if rank is None else found).append(entry)
        elif rank == 0 and not df[c].dropna().isin([0, 1]).all():  # 'EVENT' or 'OS' with 0 and 1 says whether, not when
            short.append(entry)
    if text and (not found or min(text)[0] < min(found)[0]):
        raise not_numbers(df, min(text)[-1], "follow-up time")
    found = found or (other if len(other) == 1 else short)
    if not found:
        raise PlotError(f"{_SURVIVAL_NEEDS} No numeric column is named like a follow-up time: choose it yourself. Dates have to be turned into a duration first.")
    return min(found)[-1]


def _event_and_time(df, x: str | None, group: str | None, numeric: list[str], wanted: Any) -> str | None:
    """The likeliest event column. Among those that can be read, one with a time for its own end point comes first."""
    found = _event_columns(df, (x, group), wanted)
    if not found or not found[0][0]:
        return found[0][1] if found else None
    clear = [c for is_clear, c in found if is_clear]
    for y in clear:
        happened = _coding(df, y, wanted, named=True)[0]["event"]
        try:
            if not clash(x or _time_column(df, numeric, (y, group), y, happened), end_points(y, *happened)):
                return y
        except PlotError:
            break  # no other event column will find a time either
    return clear[0]


def survival_columns(df, x: str | None, ys: list[str], group: str | None, open_group: bool, numeric: list[str], wanted: Any) -> tuple:
    """``(time, event, group, options)`` with the coding of the event settled on the whole table."""
    named = next((c for c in ys if read_states(c, _states(df[c]))), ys[0] if ys else None)
    y = named or _event_and_time(df, x, group, numeric, wanted)
    if not y:
        raise PlotError(f"{_SURVIVAL_NEEDS} No column is named like an event status: choose it yourself.")
    coding, event_value = _coding(df, y, wanted, named=bool(named))
    if x and x not in numeric:
        raise not_numbers(df, x, "follow-up time")
    x = x or _time_column(df, numeric, (y, group), y, coding["event"])
    crowded, passed = None, []
    while open_group:
        group, crowded = group_column(df, numeric, (x, y, *passed), *_ARMS)
        if not group or not _only_with_event(df, group, y, coding):
            break
        passed.append(group)
    sparse = None if group or crowded else next((c for c in passed if any(says(p, c) for p in _ARMS)), None)
    return x, y, group, {"event_value": event_value, "coding": coding, "crowded": crowded, **({"sparse": sparse} if sparse else {})}


_NO_ENTRY = {"/", "\\", "—"}


def _only_with_event(df, c: str, y: str, coding: dict) -> bool:
    """Whether a column is empty for (nearly) all censored rows, as the site of a relapse is. Its curves would leave out everybody who is well.

    It takes three such rows: in one or two the entry may have been forgotten.
    """
    censored = cell_text(df[y]).isin(coding["censored"])
    entries = without_na(df[c])[censored]
    signs = not without_na(df[c]).dropna().astype(str).str.contains(r"\w").any()  # '+' and '-' are the two groups, but '/' is no entry
    if signs and _NO_ENTRY & (labels := set(without_na(df[c]).dropna().astype(str).str.strip())) and not any(re.search("[-−–－×✗✘]", v) for v in labels):
        return False  # beside '+' alone, '—' and '/' are the other group
    filled = ~entries.astype(str).str.strip().isin(_NO_ENTRY) if signs else entries.astype(str).str.contains(r"\w")
    return int(censored.sum()) > 2 and float((entries.notna() & filled).mean()) < 0.1

# --------------------------------------------------------------------------- the groups
_ARMS = (
    words(r"arms?|armcd|treat\w*|trt(?:\d\d)?[pa]?n?|regimen|intervention|randomi\w*", "分组|组别|处理|干预|方案|^组$"),
    words(r"groups?|therap\w*|cohort|drug", "治疗|用药|队列"),
)
_SEX = words("sex|gender", "性别")
_NOT_GROUP = words(r"date|time|duration|cycles?|dose|respon\w*|age|rep\w*|plate|well|batch|experiment|run|cause|prior|previous|access",
                    "日期|时间|周期|剂量|疗效|次数|年龄|重[复複]|平行|板|孔|批次|住院号|原因|死因|既往")
# 'Graft loss' with yes and no came after the treatment, so its curves would compare the outcome with itself.
_HAPPENED = words(r"loss|lost|fail\w*|reject\w*|complicat\w*|discontinu\w*|withdr\w*", "丢失|失败|失功|排斥|并发症|停药")
_NAME = words("id|name", "编号|姓名")  # of a patient, unless it is 'Compound name'


def without_na(series):
    """The names in a group column. 'NA' and 'N/A' stand for an empty cell there; 'Na' is a name."""
    return series if is_number(series) else series.where(~series.astype(str).str.strip().str.lower().isin(_NOT_FILLED) | (series == "Na"), None)


def group_column(df, numeric: list[str], skip: tuple, *names: re.Pattern) -> tuple[str | None, str | None]:
    """``(group, crowded)``: the column that splits the rows, or the one that would if it had fewer groups.

    ``names`` are the words that such a column has in its name, the clearest first. A number has to stand
    in two rows or more on average: 1 and 2 are treatments, but the drug levels of the patients are measured.
    """
    found = []
    for order, c in enumerate(df.columns):
        fits = next((i for i, pattern in enumerate(names) if says(pattern, c)), None)
        if c in skip or says(_NOT_GROUP, c) or (fits is None and (c in numeric or says(_NAME, c))):
            continue
        if fits is None and (any(says(p, c) for p in _EVENT_NAMES) or {v.lower() for v in _states(df[c])} & _OUTCOME):
            continue
        if says(_HAPPENED, c) and {v.lower() for v in _states(df[c])} <= _YES_NO:
            continue
        levels = without_na(df[c]).nunique()
        if levels > MAX_GROUPS and fits is not None and c not in numeric and 2 * levels <= len(df):
            found.append((fits - 0.5, order, c, True))
        elif 2 <= levels <= MAX_GROUPS and (2 * levels <= len(df) if c in numeric else levels < (len(df) if fits is not None else len(df) / 2)):
            found.append((len(names) + says(_SEX, c) if fits is None else fits, order, c, False))
    *_, best, crowded = min(found) if found else (None, False)
    return (None, best) if crowded else (best, None)


# ------------------------------------------------------------------------- the report
def matched_note(spec: dict) -> str | None:
    """Which columns were matched by name, for the user to check."""
    guessed = spec["guessed"]
    x, y, group = {"survival": ("time", ("event",), "group"), "dose": ("dose", ("response",) * 99, "compound"), "forest": ("study", ("estimate", "lower limit", "upper limit"), "")}[spec["kind"]]
    parts = [f"{x} = {tag(guessed['x'])}"] if guessed.get("x") else []
    parts += [f"{word} = {tag(c)}" for word, c in zip(y, (guessed.get("y") or [])[:6], strict=False)]
    parts += [f"{group} = {tag(guessed['group'])}"] if guessed.get("group") else []
    return f"columns matched by name: {', '.join(parts)}; check that these are the right ones" if parts else None
