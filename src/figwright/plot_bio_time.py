"""Follow-up times that a table splits over two columns.

Cancer registries write ``days_to_death`` for the dead and ``days_to_last_follow_up`` for
the living. Read from one of the two, a survival curve loses every event or every
censored patient and still looks like a curve. The two are put together when they fit
like that in every row; anything less clear is said in a note.
"""

from __future__ import annotations

from .plot_bio_columns import _TIME_NAMES, NOT_TIME, _plain, cell_text, says, tag, words

_FEW = 5  # so many missing times of one kind, and none of the other, are no accident
_UNITS = {
    "days": (words("days?", "天|日"), "天"), "weeks": (words("weeks?|wks?", "周"), "周"),
    "months": (words("months?|mos?", "月"), "月"), "years": (words("years?|yrs?", "年"), "年"),
}
_END_POINT_NAMES = {"param", "paramcd", "paramn", "parameter", "end point", "endpoint", "end point name", "endpoint name", "end point type", "endpoint type", "终点", "终点名称", "终点类型", "终点指标"}
_HAPPENINGS = (
    words(r"death|dead|died|deceased|mortality|os", "死亡|去世"), words(r"recur\w*|relaps\w*|rfs|dfs|dfi", "复发"),
    words(r"progress\w*|pfs|pfi|ttp", "进展"), words(r"metasta\w*|dmfs|mfs", "转移"), words(r"tumou?r event|treatment|therapy|surgery|discharge|symptoms?|onset|illness|wait\w*", "治疗|手术|出院|病程|症状|发病|等待"),
)


def _unit(name: str) -> str | None:
    return next((unit for unit, (pattern, _) in _UNITS.items() if says(pattern, name)), None)


def events(df, y: str, coding: dict):
    """True for a row with the event, False for a censored one, None where the status is empty."""
    state = cell_text(df[y])
    return state.isin(coding["event"]).astype(object).where(state.notna(), None)


def _other_times(df, numeric: list[str], taken: tuple) -> list[str]:
    return [c for c in numeric if c in df.columns and c not in taken and any(says(p, c) for p in _TIME_NAMES) and not says(NOT_TIME, c) and df[c].nunique() > 2]


def _happenings(*names: str) -> set[int]:
    return {i for i, pattern in enumerate(_HAPPENINGS) for name in names if says(pattern, name)}


def _is_time_of(name: str, event: bool, y: str, coding: dict) -> bool:
    """Whether a column can hold the times of the events, or of the censored rows.

    The time to a relapse is no time to the death that the status column records, nor the end of a follow-up.
    """
    named, wanted = _happenings(name), _happenings(y, *coding["event"])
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
