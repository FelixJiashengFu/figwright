"""Lines of text at the end of a table that are not data.

Below a title, :func:`figwright.table_header.footnotes` takes any lone text at the end for
a footnote. A table that starts with its header gives no such hint, and its last patient
may have nothing but a name, so there a line has to look like a footnote. One that is
missed turns its column of numbers into text.
"""

from __future__ import annotations

import re

from .table_header import LOOK, _filled, _is_data, footnotes

_MARK = re.compile(
    r"(?:foot)?notes?\b|(?:(?:data )?sources?|abbreviations?|legend)\s*:|[*†‡§#※]"
    r"|(?:备?注释?|附注|脚注|说明|(?:数据|资料)?来源|缩写)\s*\d*\s*[:：、.\s]",
    re.IGNORECASE,
)
# '>36', '12 months', '5 ± 2' and '3 mg/kg' are cells that were meant as data. '3 independent experiments' and '6 patients' are sentences about them.
_LIKE_A_NUMBER = re.compile(
    r"[<>≥≤=~≈约+\-]*\s*\d[\d.,:/^%\-–—~+*×eE±()（）\s]*"
    r"(?:(?!(?:experiments?|replicates?|repeats?|wells?|patients?|subjects?|participants?|cases?|donors?|samples?|animals?|mice|rats?|cells?|rows?)\b)[^\s\d\u4e00-\u9fff]{0,12}"
    r"|(?![例名只次位人组孔行])[\u4e00-\u9fff]{1,2}[+以]?)", re.IGNORECASE)


def _is_marked(row: list) -> bool:
    return bool(_MARK.match(str(next(v for v in row if _filled(v))).strip()))


def _is_text(row: list) -> bool:
    """One text and nothing else, or a marked line that was cut into cells at its commas."""
    cells = [v for v in row if _filled(v)]
    return bool(cells) and not any(_is_data(v) for v in cells) and (len(cells) == 1 or _is_marked(row))


def _is_out_of_place(body, row: list) -> bool:
    """Whether a text stands in a column that otherwise holds numbers or dates."""
    for at, value in enumerate(row):
        if _filled(value) and not _LIKE_A_NUMBER.fullmatch(str(value).strip()):
            others = [v for v in body.iloc[:, at].tolist() if _filled(v)]
            if len(others) > 1 and all(_is_data(v) for v in others):
                return True
    return False


def count_footnotes(df, below_a_title: bool) -> int:
    """How many rows at the end of a table are text about it."""
    if df.shape[1] < 2:
        return 0
    end = df.iloc[-LOOK:].to_numpy(dtype=object).tolist()
    run = next((n for n, row in enumerate(reversed(end)) if not _is_text(row)), len(end))
    if not 0 < run < len(df):
        return 0
    body = df.iloc[:-run]
    # The lines below the first footnote belong to it, also without a mark of their own.
    count = next((run - n for n, row in enumerate(end[-run:]) if (_is_marked(row) and sum(map(_filled, row)) == 1) or _is_out_of_place(body, row)), 0)
    return max(count, footnotes(df) if below_a_title else 0)
