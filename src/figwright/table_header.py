"""Tables that do not start with their header.

Hospital and lab workbooks often open with a merged title and a note, and end
with a footnote. The first row then names one column at best, and reading it as
the header turns every column into text. The rules here only look past a first
row that is mostly empty, and whatever they decide is reported to the user.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
from typing import Any

LOOK = 30  # rows searched for the header
_MISSING = {"", "na", "n/a", "nan", "<na>", "#n/a", "null", "nat"}
_DATE = re.compile(r"\d{2,4}[-/.年]\d{1,2}([-/.月]\d{1,2}日?)?(\s+[\d:]+)?")


def _filled(value: Any) -> bool:
    return value is not None and str(value).strip().lower() not in _MISSING


def _written(value: Any) -> bool:
    """Whether there is anything in a cell. 'Na' as the name of a column is sodium, not a missing value."""
    return value is not None and bool(str(value).strip())


def _is_data(value: Any) -> bool:
    """A number or a date: something a header cell is not."""
    if isinstance(value, (int, float, dt.date, dt.time)):
        return True
    text = str(value).strip()
    if _DATE.fullmatch(text):
        return True
    try:
        float(text.replace(",", "").removesuffix("%"))
    except ValueError:
        return False
    return True


def find_header(rows: list[list]) -> int:
    """Index of the header among the first ``rows`` of a table; the first row with anything in it unless that is a title."""
    cells = [[v for v in row if _written(v)] for row in rows]
    first = next((i for i, row in enumerate(cells) if row), 0)
    width = max((len(row) for row in cells), default=0)
    if width < 2 or 2 * len(cells[first]) > width:
        return first
    # The first row that fills the width has to be names, with numbers or dates below it.
    at = next(i for i, row in enumerate(cells) if 5 * len(row) >= 4 * width)
    names = [str(v).strip() for v in cells[at]]
    if any(_is_data(v) for v in cells[at]) or len(set(names)) < len(names):
        return first
    return at if any(_is_data(v) for row in cells[at + 1:] for v in row) else first


def text_rows(text: str, limit: int) -> list[tuple[int, list[str]]]:
    """The first rows of a text table, each with the position in ``text`` where it begins."""
    sample = re.sub(r'"(?:[^"]|"")*"', "", "".join(line for line, _ in zip(io.StringIO(text), range(LOOK), strict=False)))
    sep = max(("\t", ",", ";"), key=sample.count)
    at = 0

    def lines():
        nonlocal at
        for line in io.StringIO(text):
            at += len(line)
            yield line

    reader = csv.reader(lines(), delimiter=sep)
    out: list[tuple[int, list[str]]] = []
    try:
        while len(out) < limit:
            start = at
            out.append((start, next(reader)))
    except (StopIteration, csv.Error):
        pass
    return out


def cut_at_spaces(lines: list[str]) -> bool:
    """Whether text without a separator is a table with spaces between its cells, or one column named 'Body weight (g)'."""
    head, *rows = [len(line.split()) for line in lines if line.strip()]
    return 2 * rows.count(head) > len(rows)


def footnotes(df) -> int:
    """How many rows at the end hold one piece of text and nothing else."""
    if df.shape[1] < 3:
        return 0
    count = 0
    for row in reversed(df.iloc[-LOOK:].to_numpy(dtype=object).tolist()):
        cells = [v for v in row if _filled(v)]
        if len(cells) != 1 or _is_data(cells[0]):
            break
        count += 1
    return count if count < len(df) else 0


def left_out(rows: list[list], at: int, dropped: int) -> list[str]:
    """What was left out of the table, in words."""
    notes = []
    above = sum(1 for row in rows[:at] if any(_written(v) for v in row))
    if above:
        notes.append(f"row {at + 1} was read as the header; {above} row(s) above it were left out")
    if dropped:
        notes.append(f"{dropped} row(s) of footnotes at the end of the table were left out")
    return notes
