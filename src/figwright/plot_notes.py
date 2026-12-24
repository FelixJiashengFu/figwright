"""What a general chart leaves out: rows without a group, columns beyond the first few, and 'NA' drawn as a name.

A bar over a third of the measurements looks like any other bar, so each of these is said in a note.
"""

from __future__ import annotations

from .plot_bio_columns import says, tag, without_na
from .plot_bio_time import PATIENTS
from .plot_filters import is_number

_GROUPED = ("bar", "box", "violin", "line", "scatter", "hist")
_MOST = {"bar": 4, "line": 6, "box": 1, "violin": 1}  # columns drawn when nobody chose any


def table_notes(df, spec: dict) -> list[str]:
    """Notes on the rows and columns of a (filtered) table that the chart does not show as they are."""
    kind, x, group = spec["kind"], spec["x"], spec["group"]
    drawn = [c for c in (spec["y"] or [x]) if c]
    names = [c for c, said in ((x, kind in ("bar", "box", "violin", "line", "pie")), (group, kind in _GROUPED)) if c and said and c not in drawn]
    notes = []
    if names and drawn:
        filled = df[drawn].notna().any(axis=1)
        for c in names:
            empty = int((filled & df[c].isna()).sum())
            if empty:
                notes.append(f"{empty} row(s) with a value but no entry in {tag(c)} were left out; if its cells were merged over several rows, write the entry in each row")
            if is_number(df[c]):
                continue
            missing = df[c][filled & df[c].notna() & without_na(df[c]).isna()]
            if len(missing):
                notes.append(f"{len(missing)} row(s) have {tag(missing.iloc[0])} in {tag(c)} and were drawn as a group of that name; if it stands for a missing entry, empty these cells or filter them out")
    rest = _beyond_the_first(df, spec, drawn) if kind in _MOST and not group else []
    if rest:
        notes.append(f"{len(rest)} more numeric column(s) are not shown: {', '.join(tag(c) for c in rest[:6])}{', ...' if len(rest) > 6 else ''}; choose the ones you need as Y")
    return notes


def _beyond_the_first(df, spec: dict, drawn: list[str]) -> list[str]:
    """The columns an automatic choice stopped short of. It takes those with the most different values, so a choice that did not is the user's own."""
    if len(drawn) != _MOST[spec["kind"]] or (spec["kind"] in ("box", "violin") and spec["x"]):
        return []
    levels = {c: int(df[c].nunique()) for c in df.columns if c != spec["x"] and is_number(df[c])}
    rest = [c for c, n in levels.items() if n > 1 and c not in drawn and not says(PATIENTS, c)]
    return rest if all(levels[c] <= min(levels.get(y, 0) for y in drawn) for c in rest) else []
