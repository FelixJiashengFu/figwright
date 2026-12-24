"""Columns that hold a unit for every row, as an export from a database or a plate reader does.

Doses of 1 nM and 1 µM are the same number, and so are 12 days and 12 months. Drawn on one axis they
make a curve that looks like any other, so a table with several units is refused until they are one.
"""

from __future__ import annotations

import re

from .plot_bio_columns import cell_text, says, tag, words
from .plot_filters import PlotError, is_number

_NAMED = words("units?|uom", "单位")
_AMOUNTS = {"[pnumk]?m", "[pnumk]?mol(?:ar)?(?:/(?:[mu]?l|kg|g))?", "[pnumk]?g", "[pnumk]?g/(?:[mu]?l|dl|kg|g|m2|well|d|day)", "[mu]?l", "(?:[km]?iu|[mk]?u)(?:/(?:[mu]?l|kg))?", "%", "pp[mbt]", "[mc]?gy", "log(?:10)?(?:m|\\(m\\)|\\[m\\])?",
            "(?:pico|nano|micro|milli)?(?:molar|gram(?:s)?)", "[皮纳微毫千]?(?:摩尔?|克)(?:/(?:[微毫]?升|千克|公斤|克))?"}
_AMOUNT = re.compile("|".join(_AMOUNTS))
_TIMES = {"day": "d|days?|天|日", "week": "w|wks?|weeks?|周|星期", "month": "m|mos?|mths?|months?|个?月", "year": "y|yrs?|years?|年", "hour": "h|hrs?|hours?|小时"}
_SAME = str.maketrans({"µ": "u", "μ": "u", "²": "2", " ": "", "·": "", "^": ""})


def _amount(label: str) -> str | None:
    """'µM', 'uM' and 'umol/L' are one unit."""
    text = re.sub(r"(?<=[a-z0-9])[ .]?([mu]?l|kg|g|m2)-1$", r"/\1", label.strip().lower()).translate(_SAME).replace("mcg", "ug")
    if not _AMOUNT.fullmatch(text):
        return None
    for word, short in (("pico", "p"), ("nano", "n"), ("micro", "u"), ("milli", "m"), ("molar", "m"), ("grams", "g"), ("gram", "g"),
                        ("皮", "p"), ("纳", "n"), ("微", "u"), ("毫", "m"), ("千克", "kg"), ("公斤", "kg"), ("摩尔", "mol"), ("摩", "mol"), ("克", "g"), ("升", "l")):
        text = text.replace(word, short)
    return re.sub(r"^([pnumk]?)mol(?:/l)?$", r"\1m", text)


def _time(label: str) -> str | None:
    text = label.strip().lower().rstrip(".")
    return next((unit for unit, names in _TIMES.items() if re.fullmatch(names, text)), None)


def refuse_mixed_units(df, kind: str) -> None:
    """Stop at a column that gives the rows of a chart more than one unit of dose or time."""
    read = _time if kind == "survival" else _amount
    for c in df.columns:
        if is_number(df[c]) or df[c].nunique() < 2 or df[c].nunique() > 12:
            continue
        labels = list(dict.fromkeys(cell_text(df[c]).dropna()))
        units = [read(v) for v in labels]
        if says(_NAMED, c):  # a label that is not known is a unit of its own there, as long as the others are units
            certain, units = any(units), [unit or label for unit, label in zip(units, labels, strict=True)]
        else:  # 'L', 'M' and 'H' under 'Size' or 'Risk' are no units
            certain = None not in units and all(len(v) > 1 for v in labels)
        if not certain or len(set(units)) < 2:
            continue
        raise PlotError(f"The rows have different units in {tag(c)}: {', '.join(tag(v)[1:-1] for v in labels[:6])}. Convert them to one unit first, or filter the table to one of them.")
