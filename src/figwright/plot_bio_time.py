"""Follow-up times that a table splits over two columns.

Cancer registries write ``days_to_death`` for the dead and ``days_to_last_follow_up`` for
the living. Read from one of the two, a survival curve loses every event or every
censored patient and still looks like a curve. The two are put together when they fit
like that in every row; anything less clear is said in a note.
"""

from __future__ import annotations

import math
import re

from .plot_bio_columns import _plain, cell_text, clash, end_points, says, tag, time_rank, words
from .plot_filters import is_number

_LOOKED_AT = 200  # columns without a telling name; a table with thousands of genes would take minutes
_FEW = 5  # so many missing times of one kind, and none of the other, are no accident
_UNITS = {
    "days": (words("days?", "天|日"), "天"), "weeks": (words("weeks?|wks?", "周"), "周"),
    "months": (words("months?|mos?", "月"), "月"), "years": (words("years?|yrs?", "年"), "年"),
}
_END_POINT_NAMES = {"param", "paramcd", "paramn", "parameter", "end point", "endpoint", "end point name", "endpoint name", "end point type", "endpoint type", "终点", "终点名称", "终点类型", "终点指标"}
PATIENTS = words(r"(?:patient|subject|participant|case|person|donor|animal|mouse|record|usubj|subj)s?[ -]?(?:id|no|num|number|nr|code|key|barcode|submitter id|uuid)|usubjid|subjid|mrn|chart no|submitter id",
                  "(?:患者|病人|受试者|病例|个案|动物)(?:编?号|id|号码|序号|标识|代码)|住院号|病历号|病案号|登记号|门诊号")
_PATIENT = re.compile(r"(?:patient|subject|participant|case|person|mouse|animal|id|编号|序号|姓名|患者|病人|受试者|name)")


def _unit(name: str) -> str | None:
    return next((unit for unit, (pattern, _) in _UNITS.items() if says(pattern, name)), None)


def events(df, y: str, coding: dict):
    """True for a row with the event, False for a censored one, None where the status is empty."""
    state = cell_text(df[y])
    return state.isin(coding["event"]).astype(object).where(state.notna(), None)


def _other_times(df, numeric: list[str], taken: tuple) -> list[str]:
    return [c for c in numeric if c in df.columns and c not in taken and time_rank(c) is not None and df[c].nunique() > 2]


def _is_time_of(name: str, event: bool, y: str, coding: dict) -> bool:
    """Whether a column can hold the times of the events, or of the censored rows.

    The time to a relapse is no time to the death that the status column records, nor the end of a follow-up.
    """
    named, wanted = end_points(name), end_points(y, *coding["event"])
    return not named or (event and (not wanted or bool(named & wanted)))


def other_time(df, x: str, y: str, group: str | None, coding: dict, numeric: list[str]) -> str | None:
    """The column with the times that ``x`` leaves out, if one of the two is filled in for the events and the other for the censored."""
    event = events(df, y, coding)
    known = event.notna()
    mine, lacking = event[known & df[x].notna()].unique(), known & df[x].isna()
    if len(mine) != 1 or not lacking.any():
        return None
    found = []
    for order, c in enumerate(_other_times(df, numeric, (x, y, group))):
        there = df[c].notna()
        theirs = event[known & there].unique()
        if len(theirs) != 1 or theirs[0] == mine[0] or (df[x].notna() & there).any() or _unit(x) != _unit(c):
            continue
        covered = int((lacking & there).sum())
        if 2 * covered >= int(lacking.sum()) and all(_is_time_of(n, bool(state), y, coding) for n, state in ((x, mine[0]), (c, theirs[0]))):
            found.append((-covered, order, c))
    return min(found)[-1] if found else None


def follow_up(df, x: str, rest: str | None):
    return df[x].where(df[x].notna(), df[rest]) if rest else df[x]


def time_label(pen, x: str, rest: str | None) -> str:
    """The name of the time axis. The name of one column would be wrong for the rows of the other."""
    if not rest:
        return x
    unit = _unit(x)
    return pen.say(f"Time ({unit})" if unit else "Time", f"时间（{_UNITS[unit][1]}）" if unit else "时间")


def time_notes(df, spec: dict, event, numeric: list[str]) -> list[str]:
    """Where the times came from, and what is wrong when they are missing for the events only or for the censored only."""
    x, y, group, rest = spec["x"], spec["y"][0], spec["group"], spec["time_rest"]
    time = follow_up(df, x, rest)
    kept, lost = event[time.notna()].dropna(), event[time.isna()].dropna()
    others = _other_times(df, numeric, (x, y, group, rest))
    notes = []
    if clash(x, end_points(y, *spec["coding"]["event"])):
        notes.append(f"{tag(x)} and {tag(y)} belong to different end points; choose the time that goes with the event")
    if rest:
        dead, alive = (x, rest) if (event[df[x].notna()] == True).any() or (event[df[rest].notna()] == False).any() else (rest, x)  # noqa: E712 - None is neither
        notes.append(f"the time was put together from two columns: {tag(dead)} for the rows with the event and {tag(alive)} for the censored ones")
    if lost.nunique() == 1 and (len(lost) >= _FEW or not (kept == lost.iloc[0]).any()):
        partner = next((c for c in others if 2 * df.loc[lost.index, c].notna().sum() >= len(lost) and _is_time_of(c, bool(lost.iloc[0]), y, spec["coding"])), None)
        hint = f"; {tag(partner)} holds times for them: put all times in one column, in the same unit" if partner else ""
        if lost.iloc[0]:
            notes.append(f"all {len(lost)} row(s) without a time had the event, so the survival shown is too high{hint}")
        else:
            notes.append(f"all {len(lost)} row(s) without a time are censored, so the survival shown is too low{hint}")
    elif not rest and kept.nunique() == 2:
        for c in others:
            if not _is_time_of(c, True, y, spec["coding"]):
                continue
            filled = df.loc[kept.index, c].notna()
            if (filled == kept.astype(bool)).all() and (df.loc[kept.index, c] != time[kept.index])[filled].any():
                notes.append(f"{tag(c)} holds a time for just the rows with the event, but they were drawn at their {tag(x)}; if the event happened at {tag(c)}, make one column with the time to the event or to the last follow-up")
                break
    several = next((c for c in df.columns if _plain(c) in _END_POINT_NAMES and c != group and df[c].nunique() > 1), None)
    if several:
        notes.append(f"{tag(several)} holds {df[several].nunique()} end points, and the rows of all of them were drawn together; filter the table to one of them")
    return notes


def patients_note(df, taken: tuple, time, event, group: str | None) -> str | None:
    """Rows that outnumber the patients. A registry export has one row for each treatment, and each would count as a patient.

    The column that tells is found by its numbers: rows of one patient carry the same time and event, whatever the
    column is called. Only where they do not does its name have to say that it holds patients.
    """
    outcome = time.astype(str) + " " + event.astype(str)
    by_chance = float((outcome.value_counts(normalize=True) ** 2).sum())  # half of the mice may be alive on the last day
    named = [c for c in df.columns if c not in taken and (says(PATIENTS, c) or _PATIENT.fullmatch(_plain(c)))]
    others = [c for c in df.columns if c not in taken and c not in named and time_rank(c) is None and not _END_POINT_NAMES & {_plain(c)}][:_LOOKED_AT]
    for c in (*named, *others):
        filled = df[c].dropna()
        different = filled.nunique()
        if not 2 < different < len(filled) or (is_number(filled) and (filled % 1 != 0).any()):
            continue
        outcomes = outcome[filled.index].groupby(filled, sort=False).agg(["size", "nunique"])
        several = outcomes[outcomes["size"] > 1]
        same, many = int((several["nunique"] == 1).sum()), len(several)
        if same > 1 and 2 * same >= many and _no_accident(same, many, by_chance, 1 if c in named else len(others)):
            return f"{len(filled)} rows hold only {different} different values of {tag(c)}, and rows with the same value have the same time and event, so they look like rows of one patient, but each was counted as a patient; keep one row for each patient"
        if c in named and not _numbered_in_each(filled, df[group] if group else None):
            return f"{len(filled)} rows hold only {different} different values of {tag(c)}, and every row was counted as one patient; if a patient has several rows, keep one of them"
    return None


def _no_accident(same: int, many: int, chance: float, tries: int) -> bool:
    """Whether so many of the repeated values agree in their outcome that chance would hardly do it in one of ``tries`` columns."""
    share = same / many
    if share <= chance:
        return False
    surprise = share * math.log(share / chance) + ((1 - share) * math.log((1 - share) / (1 - chance)) if share < 1 else 0)
    return many * surprise > math.log(20 * tries)  # Chernoff's bound on the binomial distribution


def _numbered_in_each(numbers, group) -> bool:
    """Whether patients are numbered from 1 in each group, so that the two called 'M1' are not the same mouse."""
    if group is None:
        return False
    text = cell_text(numbers).astype(str)
    found = text.str.extract(r"^\D{0,20}?0*(\d{1,6})$")[0]
    if found.isna().any():
        return False
    each = found.astype(int).groupby(group[numbers.index].astype(str))
    return bool((each.nunique() == each.size()).all() and (each.min() == 1).all())


def one_state_note(y: str, event, missing: int) -> str | None:
    """An event column that is filled in for the dead only: leaving out the empty cells leaves out everybody who is alive."""
    if not missing or event.nunique() != 1:
        return None
    if event.iloc[0]:
        return f"{missing} row(s) without an entry in {tag(y)} were left out, and all the others have the event; if the empty ones are censored, write that in the column, because the survival shown is too low without them"
    return f"{missing} row(s) without an entry in {tag(y)} were left out, and all the others are censored; if the empty ones have the event, write that in the column, because the survival shown is too high without them"
