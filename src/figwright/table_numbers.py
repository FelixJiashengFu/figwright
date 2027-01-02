"""Numbers that a table holds as text: percentages, dashes, and commas or points for decimals or for thousands.

'0,452' read as 452 gives an EC50 that is a thousand times too large and looks like any
other. One comma in front of three digits can mean either, so the table as a whole decides
which sign it writes decimals with, and a column that leaves a doubt is named in a note.
A dash can be a missing value, a zero or the untreated group, so a note says how it was read.
"""

from __future__ import annotations

import re
from itertools import pairwise

from .plotting.bio_columns import says, tag, time_rank, words
from .plotting.effect_columns import DOSE_WORD, DOSES, DRUGS
from .plotting.filters import is_number

_MINUS = "\u2212"  # the minus sign of a word processor or a journal, which is no hyphen
_DASHES = {"-", "\u2013", "\u2014", _MINUS}
_TREATMENTS = words("treatments?", "处理")
_CLOCK = words(r"time(?: ?points?)?|hours?|hrs?|h|min(?:utes?)?|days?|weeks?|months?|dates?|visit|cycle|zeit|tage?|stunden?|datum", "时间|时点|小时|分钟|天数|周数|日期|访视")
_NO_NUMBER = {"na", "n/a", "nan", "<na>", "#n/a", "null", "--"} | _DASHES
_THOUSANDS = r"[+-]?[1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?"
_MILLIONS = r"[+-]?[1-9]\d{0,2}(?:,\d{3}){2,}(?:\.\d+)?"  # a number has one decimal sign, so two commas separate thousands
_DECIMAL = r"[+-]?(?:[1-9]\d{0,2}(?:\.\d{3})+|\d*),\d+(?:[eE][+-]?\d+)?"  # 0,452 and 1.234,5
_BELOW_ONE = r"[+-]?0?,\d+(?:[eE][+-]?\d+)?"  # nothing stands in front of the comma, so it separates no thousands
_POINTED_THOUSANDS = r"[+-]?[1-9]\d{0,2}(?:\.\d{3})+"
_POINT = rf"(?!{_POINTED_THOUSANDS}$)[+-]?\d*\.\d+(?:[eE][+-]?\d+)?"
_NUMBER = re.compile(rf"(?:{_THOUSANDS}|{_DECIMAL}|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)%?")  # in any of the ways above


class Signs:
    """What commas and points mean in the numbers of one table, and what was read by that."""

    def __init__(self) -> None:
        self.comma = False  # decimals are written with a comma: a cell proves it, or the table is cut at semicolons for that reason
        self.free = False  # the cells are not cut at commas, so that 12,5 is one number and no list of two
        self.point = False
        self.columns: dict[str, dict[str, str]] = {"decimal": {}, "thousands": {}, "points": {}, "small": {}, "doubt": {}}  # column: one of its cells
        self.dashes: dict[str, dict[str, int]] = {"empty": {}, "zero": {}, "level": {}}  # column: how many cells hold only a dash

    def notes(self) -> list[str]:
        """How the commas, points and dashes were read, for every column in which they leave a doubt."""
        notes = []
        for reading, found in self.columns.items():
            if not found:
                continue
            names, text = _names(found), next(iter(found.values()))
            if reading == "decimal":
                number = plain(text, ".", ",")
                notes.append(f"the comma in {names} was read as the decimal sign: {text} is {number}; if it separates thousands, take the commas out of the numbers")
            elif reading == "thousands":
                number = text.replace(",", "")
                notes.append(f"the comma in {names} was read as a thousands separator: {text} is {number}; if it is the decimal sign, write a point instead")
            elif reading == "points":
                number = text.replace(".", "")
                notes.append(f"the point in {names} was read as a thousands separator, because this table writes decimals with a comma: {text} is {number}")
            elif reading == "small":
                number = text.replace(".", "")
                notes.append(f"the point in {names} was read as a thousands separator, because the numbers without one are whole and below 1000: {text} is {number}; if it is the decimal sign, give every number its decimals")
            else:
                number = text.replace(".", "")
                notes.append(f"the point in {names} was read as the decimal sign; if it separates thousands, so that {text} is {number}, take the points out of the numbers")
        for reading, counts in self.dashes.items():
            if not counts:
                continue
            names, cells = _names(counts), sum(counts.values())
            if reading == "empty":
                notes.append(f"{cells} cell(s) with only a dash in {names} were read as empty; if a dash stands for zero or for no treatment, write 0")
            elif reading == "zero":
                notes.append(f"{cells} cell(s) with only a dash in {names} were read as 0, which a spreadsheet writes as a dash in its accounting format; if they are missing values, empty them")
            else:
                notes.append(f"{cells} cell(s) with only a dash in {names} were kept as a group of their own, such as the untreated one, because the numbers beside them look like doses or levels; if they are missing values, empty them")
        return notes


def _names(columns: dict) -> str:
    return ", ".join(tag(c) for c in list(columns)[:6]) + (", ..." if len(columns) > 6 else "")


def plain(text: str, thousands: str, decimal: str) -> str:
    return text.replace(thousands, "").replace(decimal, ".")


def is_written_as_number(text: str) -> bool:
    """Whether a cell can be read as a number, whatever its commas mean."""
    return bool(_NUMBER.fullmatch(text.strip().replace(_MINUS, "-")))


def one_column(lines: list[str]) -> bool:
    """Whether the lines below a heading are numbers and nothing else, so that '1,234' is one cell and not two."""
    cells = [text for line in lines if (text := line.strip()) and text.lower() not in _NO_NUMBER]
    return bool(cells) and all(map(is_written_as_number, cells))


def text_notes(df, columns: list[str]) -> list[str]:
    """Why columns that were asked for by name hold no numbers. The cell to correct is quoted."""
    import pandas as pd

    notes = []
    for c in columns:
        cells = df[c].dropna().astype(str).str.strip()
        missing = cells.str.lower().isin(_NO_NUMBER)
        filled = cells[~missing]
        odd = filled[~filled.map(is_written_as_number).astype(bool)]
        plain = filled[pd.to_numeric(filled.str.replace(_MINUS, "-", regex=False), errors="coerce").isna()]  # '1,2': a number in some tables, a list in this one
        found = next((some.iloc[0] for some in (odd, plain, cells[missing], cells) if len(some)), None)
        if found is None:
            notes.append(f"{tag(c)} was not used as a column of numbers, because it is empty; the chart was drawn without it or with another one")
        else:
            notes.append(f"{tag(c)} was not used as a column of numbers, because {tag(found)} is not a number; the chart was drawn without it or with another one")
    return notes


def read_numbers(df, signs: Signs) -> None:
    """Turn the text columns of a table that hold nothing but numbers into numbers. Mixed data and labels stay as they are."""
    import pandas as pd

    plain, commas, dashes = {}, {}, {}
    for c in df.columns:
        if pd.api.types.is_numeric_dtype(df[c]):
            continue
        present = df[c].notna()
        raw = df[c].astype(object).where(present, "").astype(str)
        text = raw.str.strip()
        filled = present & ~text.isin(["", "'--"])  # '-- is an empty cell in the clinical tables of the GDC
        observed = filled & ~text.str.lower().isin(_NO_NUMBER)
        cells = text[observed].str.replace(_MINUS, "-", regex=False)
        if len(cells) and cells.str.endswith("%").all():
            cells = cells.str.removesuffix("%")
        df[c] = text.where(filled, None).astype(object)
        dash = text.isin(_DASHES)
        if len(cells) and dash.any():
            dashes[c] = dash, df[c], _is_accounting(raw[observed], raw[dash])
        if cells.str.contains(",", regex=False).any():
            commas[c] = cells
        elif len(cells):
            numbers = pd.to_numeric(cells, errors="coerce")
            if numbers.notna().all():
                df[c] = numbers.reindex(df.index)
                plain[c] = cells
    if commas or signs.columns["decimal"] or signs.free:
        _read_signs(df, plain, commas, signs)
    _read_dashes(df, {c: found for c, found in dashes.items() if is_number(df[c])}, signs)


def _is_accounting(numbers, dashes) -> bool:
    """Whether the dashes are zeros in the accounting format of a spreadsheet: ' -   ' beside ' 1,204 ', with room for two decimals behind the dash."""
    behind = {len(text) - len(text.rstrip()) for text in numbers}
    return len(behind) == 1 and 0 not in behind and all(text[0].isspace() and len(text) - len(text.rstrip()) == min(behind) + 2 for text in dashes)


def _read_dashes(df, dashes: dict, signs: Signs) -> None:
    """Decide what the dashes in the columns of numbers stand for. They are empty cells by now."""
    levels = [c for c, (dash, _, zero) in dashes.items() if not zero and _are_levels(df, c, dash)]
    for c, (dash, text, zero) in dashes.items():
        if c in levels:
            df[c] = text
            for found in signs.columns.values():
                found.pop(c, None)
        elif zero:
            df.loc[dash, c] = 0
        signs.dashes["level" if c in levels else "zero" if zero else "empty"][c] = int(dash.sum())


def _are_levels(df, c: str, dash) -> bool:
    """Whether the numbers of a column are doses, grades or the like, so that a dash is one more of them: the untreated group.

    Levels stand in front of what was measured on them. Either they come back in several rows, each about as often as
    the others, or they fill the first column in their order, with the dashes at one end. Measured numbers do neither.
    """
    numbers = df[c].dropna()
    each = numbers.value_counts()
    at = list(df.columns).index(c)
    named = any(says(names, c) for names in (DOSES, DRUGS, _TREATMENTS))
    measured = max((df[m].nunique() for m in df.columns[at + 1:] if is_number(df[m])), default=0)
    often = [*each, int(dash.sum())]
    if measured > len(often) and 2 * int((each > 1).sum()) > len(each) and (named or (often[-1] > 1 and max(often) <= 2 * min(often))):
        return True
    row = dash[dash | df[c].notna()].tolist()
    course = any(df[o].is_unique and (time_rank(o) is not None or says(_CLOCK, o)) for o in df.columns[:at])  # but '24 h' in every row is no time course
    if (at and (course or not any(says(names, c) for names in (DOSE_WORD, DRUGS, _TREATMENTS)))) or not measured or not (all(row[:often[-1]]) or all(row[-often[-1]:])):
        return False
    if not any(df.loc[dash, m].notna().any() for m in df.columns[at + 1:] if is_number(df[m])):
        return False  # the untreated group was measured too, and here the SD is missing with the value
    if named:
        return bool(numbers.is_monotonic_increasing or numbers.is_monotonic_decreasing)
    return len(numbers) > 2 and bool(numbers.is_monotonic_increasing and (numbers % 1 == 0).all())


def _small_beside(cut, rest) -> bool:
    """Whether whole numbers below 1000 stand beside the numbers that were cut into thousands: 850 beside 1,234."""
    return len(cut) > 0 and len(rest) > 0 and bool(rest.str.fullmatch(r"[+-]?\d{1,3}").all())


def _is_series(c: str, cut, rest) -> bool:
    """Whether the points stand in a dilution series (300, 100, 33.333, 11.111) or in means of three counts (150, 45.667), read as decimals."""
    import pandas as pd

    cells = pd.concat([cut, rest]).sort_index()
    cells = cells[cells.astype(float) != 0]  # the untreated control may stand at either end
    decimals, counts = cells.astype(float), cells.str.replace(".", "", regex=False).astype(float)
    if counts.is_monotonic_increasing or counts.is_monotonic_decreasing:
        return False
    in_order = decimals.nunique() > 4 and (decimals.is_monotonic_increasing or decimals.is_monotonic_decreasing)
    levels = sorted(set(decimals))
    factors = [b / a for a, b in pairwise(levels)]
    evenly = len(factors) > 1 and max(factors) < 1.01 * min(factors)  # 600, 75, 9.375, 1.172
    return bool(in_order or evenly or says(DOSE_WORD, c) or cut.str.contains(r"\.(?:333|667)$").all())


def _hundreds(cut, rest) -> bool:
    """Whether points before three digits cut thousands, because 850 stands beside 1.234 and would be far more than the others.

    A 1 beside 5.218 is the control of a fold change, a 100 beside 85.231 that of a percentage, and 250 beside 248.312 a weight.
    """
    if not len(rest) or not rest.str.fullmatch(r"[+-]?\d{1,3}").all():
        return False
    whole = max((int(v.lstrip("+-")) for v in set(rest) - {"100"}), default=0)
    return whole >= 100 and whole > 2 * cut.str.lstrip("+-").astype(float).max()


def _written_in_thousands(cut, rest) -> bool:
    """Whether a column shows by itself that its commas separate thousands, as far as one can tell from '21,345'.

    Decimals would not all have three places while the numbers without a comma have none, nor would they all end in zero.
    """
    if not cut.str.fullmatch(_THOUSANDS).all():
        return False
    return _small_beside(cut, rest) or (len(cut) > 2 and not len(rest) and bool(cut.str.endswith("0").all()))


def _read_signs(df, plain: dict, commas: dict, signs: Signs) -> None:
    import pandas as pd

    def all_like(cells, pattern: str) -> bool:
        return bool(cells.str.fullmatch(pattern).all())

    # A cell that leaves no doubt speaks for the whole table.
    ways = {}
    for c, cells in commas.items():
        cut = cells[cells.str.contains(",", regex=False)]
        rest = cells.drop(cut.index)
        whole = pd.to_numeric(rest, errors="coerce").notna().all()
        decimal = whole and all_like(cut, _DECIMAL) and not rest.str.contains(".", regex=False).any()
        signs.point = signs.point or bool(cut.str.fullmatch(_MILLIONS).any())
        thousands = whole and all_like(cut, _THOUSANDS)
        ways[c] = cut, decimal, thousands, decimal and (not thousands if signs.free else bool(cut.str.fullmatch(_BELOW_ONE).any()))
    signs.point = signs.point or any(cells.str.fullmatch(_POINT).any() for cells in plain.values()) or any(
        thousands and cut.str.contains(".", regex=False).any() for cut, _, thousands, _ in ways.values())
    sure = any(certain for *_, certain in ways.values())
    signs.comma = signs.comma or sure
    signs.point = signs.point or (not sure and any(_written_in_thousands(cut, commas[c].drop(cut.index)) for c, (cut, *_) in ways.items()))
    # 1.234 leaves the same doubt as 1,234 as long as no point of the table is certain to be a decimal sign.
    pointed = {}
    for c, cells in plain.items() if not signs.point else ():
        cut = cells[cells.str.contains(".", regex=False)]
        if len(cut) and all_like(cut, _POINTED_THOUSANDS):
            pointed[c] = cut, cells.drop(cut.index)
    small = signs.free and any(_hundreds(*parts) and not _is_series(c, *parts) for c, parts in pointed.items())
    signs.comma = signs.comma or small
    for c, (cut, decimal, thousands, certain) in ways.items():
        if decimal and signs.comma and (certain or not thousands or not signs.point):
            read, numbers = "decimal", commas[c].str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
        elif thousands:
            read, numbers = "thousands", commas[c].str.replace(",", "", regex=False)
        else:
            continue
        if read == "decimal" or not (cut.str.fullmatch(_MILLIONS) | cut.str.contains(".", regex=False)).any():  # 1,234,567 and 1,234.50 leave no doubt
            signs.columns[read][c] = cut.iloc[0]
        df[c] = pd.to_numeric(numbers).reindex(df.index)
    for c, (cut, rest) in pointed.items():
        if signs.columns["decimal"] or small:
            signs.columns["points" if signs.columns["decimal"] else "small"][c] = cut.iloc[0]
            df[c] = pd.to_numeric(plain[c].str.replace(".", "", regex=False)).reindex(df.index)
        elif signs.free and ((signs.comma and not len(rest)) or any(signs.comma or len(v) == 3 for v in set(rest) - {"1", "100"})):
            # semicolons speak for a decimal comma, but programs write them beside points as well; 950 beside 845.312 leaves the same doubt
            signs.columns["doubt"][c] = cut.iloc[0]
