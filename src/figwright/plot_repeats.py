"""Columns that number the repeats of an experiment: 'Replicate' with 1, 2, 3, 'Exp. No.' with 'Exp 2', '复孔'.

Their rows belong in one curve. No word can show that: 'Experiment' may hold '24 h' and '72 h', and
'Plate format' 96 and 384. So the whole name has to say it, and every label has to be a plain number of a repeat.
"""

from __future__ import annotations

import re

from .plot_bio_columns import _plain, cell_text
from .plot_filters import is_number

_REPLICATE = r"rep(?:licate|eat|lication)?s?|(?:du|tri)plicates?|n|wells?"
_WORD = rf"(?:{_REPLICATE}|plates?|batch(?:es)?|runs?|exp(?:t|eriment)?s?|trials?|dates?|rows?|col(?:umn)?s?)"
_BESIDE = r"(?:biological|biol|bio|technical|tech|independent|id|no|nr|num|number|index|position|pos|of)"
_ZH_REPLICATE = "重[复複]|[复複副]孔|平行样?|孔"
_ZH_WORD = rf"(?:{_ZH_REPLICATE}|板|批次?|实验|试验|日期|次数)"
_NAME = re.compile(rf"(?:{_BESIDE} )*{_WORD}(?: (?:{_WORD}|{_BESIDE}))*|(?:生物学?|技术|独立)?{_ZH_WORD}(?:{_ZH_WORD}|[号位行列]|编号|序号)*")
_QUIET = re.compile(rf"(?:{_BESIDE} )*(?:{_REPLICATE})(?: {_BESIDE})*|(?:生物学?|技术|独立)?(?:{_ZH_REPLICATE})(?:[号位数]|次数|编号|序号)*")
_WELL = re.compile("well|孔|pos")

_DIGITS = str.maketrans("一二三四五六七八九", "123456789")
_NUMBERED = re.compile(rf"(?:(?P<word>[a-z]|{_WORD}|{_ZH_WORD}|第)[ _.\-]*)??(?:#|no\.?|第)? ?0*(?P<at>\d{{1,8}})(?:st|nd|rd|th)?(?: ?(?:{_WORD}|{_ZH_WORD}|次|号))?")
_LETTER = re.compile(rf"(?:(?:{_WORD}|{_ZH_WORD})[ _.\-]*)?[a-h]")
_POSITION = re.compile(r"[a-p]0?\d{1,2}")
_MONTH = "(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_DATE = re.compile(rf"(?:19|20)\d\d[-/.年]?[01]?\d[-/.月]?[0-3]?\d日?(?:[ t]\d\d:\d\d(?::\d\d)?(?:\.\d+)?)?|\d{{1,2}}[-/.]\d{{1,2}}[-/.](?:\d\d)?\d\d|\d{{1,2}}月\d{{1,2}}日"
                   rf"|\d{{1,2}}[ -]{_MONTH}(?:[ ,-]+\d{{2,4}})?|{_MONTH}[ -]\d{{1,2}}(?:[ ,-]+\d{{2,4}})?")


def _bare(name: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", _plain(name)))


def named_repeat(name: str) -> bool:
    """Whether a name says that a column numbers repeats, and nothing else. 'Experiment condition' says more."""
    return bool(_NAME.fullmatch(_bare(name)))


def _count(labels: list[str], wells: bool) -> bool:
    """Whether labels only count: 1, 2, 3, 'Exp 2', 'A' and 'B', or dates. 24 and 72, or 96 and 384, are more than that."""
    if all(_LETTER.fullmatch(v) for v in labels) or all(_DATE.fullmatch(v) for v in labels) or (wells and all(_POSITION.fullmatch(v) for v in labels)):
        return True
    found = [_NUMBERED.fullmatch(v.translate(_DIGITS)) for v in labels]
    if not all(found) or len({m["word"] for m in found}) > 1:
        return False
    numbers = sorted(int(m["at"]) for m in found)
    return numbers[-1] - numbers[0] <= 2 * (len(numbers) - 1)


def numbers_repeats(df, c: str) -> bool:
    """Whether a column only numbers the repeats of an experiment, going by its name and all of its labels."""
    if not named_repeat(c):
        return False
    labels = list(dict.fromkeys(str(v).strip().lower() for v in cell_text(df[c]).dropna()))
    return bool(labels) and _count(labels, bool(_WELL.search(_bare(c))))


def only_replicates(name: str) -> bool:
    """'Replicate' and '复孔' can mean one thing only. An experiment, a plate or a day may also stand for a condition."""
    return bool(_QUIET.fullmatch(_bare(name)))


def side_of_a_plate(name: str) -> bool:
    """'Row' and 'Column', which may hold a compound each."""
    return bool(re.search(r"\b(?:rows?|col(?:umn)?s?)\b|[行列]", _bare(name)))


def counts_rows(df, c: str, by: list[str]) -> bool:
    """Whether whole numbers count the rows, down the table or from 1 at every dose, as the numbers of samples and animals do."""
    if not is_number(df[c]):
        return False
    filled = df[c].dropna()
    if len(filled) < 3 or (filled % 1 != 0).any():
        return False
    if (filled.diff().iloc[1:] == 1).all():
        return True
    if not by:
        return False
    each = filled.groupby([df.loc[filled.index, b] for b in by], dropna=False, sort=False)
    return bool(((each.min() == 1) & (each.max() == each.size()) & (each.nunique() == each.size())).all())
