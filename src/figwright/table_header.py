"""Tables that do not start with their header.

Hospital and lab workbooks often open with a merged title and a note, and end
with a footnote. The first row then names one column at best, and reading it as
the header turns every column into text. The rules here only look past a first
row that is mostly empty, and whatever they decide is reported to the user.
"""

from __future__ import annotations

import csv
import datetime as dt
import re
from collections import Counter
from typing import Any

LOOK = 30  # rows searched for the header
_MISSING = {"", "na", "n/a", "nan", "<na>", "#n/a", "null", "nat"}
_NO_NAME = _MISSING - {"", "nat"}  # NAT is normal tissue next to a tumour
_QUOTED = re.compile(r'(?<![^\t,;\r\n])"(?:[^"]|"")*(?:"|\Z)')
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
    text = str(value).strip().replace("\u2212", "-")
    if _DATE.fullmatch(text):
        return True
    try:
        float(text.replace(",", "").removesuffix("%"))
    except ValueError:
        return False
    return True


def _is_missing(value: Any) -> bool:
    """A word for a missing value. 'Na' may be the name of a column."""
    text = str(value).strip()
    return text != "Na" and text.lower() in _NO_NAME


def _heads_numbers(row: list, below: list) -> bool:
    """Whether a row with 'Null' (a genotype) or 'NA' (noradrenaline) in it is a header: another of its names stands above a number."""
    return any(_written(name) and not _is_missing(name) and _written(v) and _is_data(v) for name, v in zip(row, below, strict=False))


def find_header(rows: list[list]) -> int:
    """Index of the header among the first ``rows`` of a table; the first row with anything in it unless that is a title."""
    cells = [[v for v in row if _written(v)] for row in rows]
    first = next((i for i, row in enumerate(cells) if row), 0)
    width = max((len(row) for row in cells), default=0)
    if width < 2 or 2 * len(cells[first]) > width:
        return first
    if len(cells[first]) == width - 1 and not _written(rows[first][0]):
        return first  # ',value' stands above names that have no heading of their own
    # The first row that fills the width has to be names, with numbers or dates below it.
    at = next(i for i, row in enumerate(cells) if 5 * len(row) >= 4 * width)
    names = [str(v).strip() for v in cells[at]]
    if any(_is_data(v) for v in cells[at]) or len(set(names)) < len(names):
        return first
    if any(_is_missing(v) for v in cells[at]) and not any(_heads_numbers(rows[at], row) for row in rows[at + 1:at + 4]):
        return first
    return at if any(_is_data(v) for row in cells[at + 1:] for v in row) else first


def iter_lines(text: str, start: int = 0):
    """Yield lines from ``text`` lazily starting at ``start``, without copying ``text``."""
    pos = start
    length = len(text)
    while pos < length:
        nl = text.find("\n", pos)
        cr = text.find("\r", pos, nl if nl != -1 else length)
        if cr != -1:
            end = cr + 2 if cr + 1 < length and text[cr + 1] == "\n" else cr + 1
        elif nl != -1:
            end = nl + 1
        else:
            end = length
        yield text[pos:end]
        pos = end


def first_lines(text: str) -> list[str]:
    """The first lines of a text table that hold anything, without what stands in quotes."""
    start = 0
    length = len(text)
    while start < length and text[start] in "\r\n":
        start += 1
    sample = "".join(line for line, _ in zip(iter_lines(text, start), range(LOOK), strict=False))
    return [line for line in _QUOTED.sub('""', sample).splitlines() if line.strip()]


def separator(text: str) -> str:
    """What cuts a text table into cells: a tab, a semicolon or a comma.

    It cuts the header and the rows below it alike. A list of genes, 'Boston, MA' and a title hold
    commas too, but not one in every line, and the header next to them has none. 'Zeit, h;Masse, g'
    above '0,5;1,2' does have one in every line, and then the semicolons cut, unless they stand in a name like 'Sample; batch'.
    """
    lines = first_lines(text)
    named = next((line for line in lines if ";" in line), "; ")
    semicolons = "; " not in named and not re.search(r",[^\W\d]", named)
    alone = semicolons and not re.search(r",\S", named)  # then a comma in the title may not outnumber them
    tabs = 2 * sum("\t" in line.strip() for line in lines) >= max(len(lines), 1)  # one at the end of every line cuts nothing

    def fit(sep: str) -> tuple:
        widths = [line.count(sep) + 1 for line in lines]
        together = longest = top = 0
        for width in widths:  # a row may lack its last cells, but none is wider than the header
            together, top = (together + 1, top) if 1 < width <= top else (int(width > 1), width)
            longest = max(longest, together)
        cells, alike = next(iter(Counter(w for w in widths if w > 1).most_common(1)), (0, 0))
        return tabs and sep == "\t", longest + (alone and sep == ";"), semicolons and sep == ";", alike, cells  # nobody types a tab into a cell

    return max("\t,;", key=fit)


def text_rows(text: str, limit: int) -> list[tuple[int, list[str]]]:
    """The first rows of a text table, each with the position in ``text`` where it begins."""
    sep = separator(text)
    at = 0

    def lines():
        nonlocal at
        for line in iter_lines(text):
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
