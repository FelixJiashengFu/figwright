"""Numbers that a table holds as text: percentages, and commas for decimals or for thousands.

'0,452' read as 452 gives an EC50 that is a thousand times too large and looks like any
other. One comma in front of three digits can mean either, so the table as a whole decides
which sign it writes decimals with, and every column that had commas is named in a note.
"""

from __future__ import annotations

from .plot_bio_columns import tag

_NO_NUMBER = {"na", "n/a", "nan", "<na>", "#n/a", "null", "--"}
_THOUSANDS = r"[+-]?[1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?"
_MILLIONS = r"[+-]?[1-9]\d{0,2}(?:,\d{3}){2,}(?:\.\d+)?"  # a number has one decimal sign, so two commas separate thousands
_DECIMAL = r"[+-]?(?:[1-9]\d{0,2}(?:\.\d{3})+|\d*),\d+(?:[eE][+-]?\d+)?"  # 0,452 and 1.234,5
_BELOW_ONE = r"[+-]?0?,\d+(?:[eE][+-]?\d+)?"  # nothing stands in front of the comma, so it separates no thousands
_POINTED_THOUSANDS = r"[+-]?[1-9]\d{0,2}(?:\.\d{3})+"
_POINT = rf"(?!{_POINTED_THOUSANDS}$)[+-]?\d*\.\d+(?:[eE][+-]?\d+)?"


class Signs:
    """What commas and points mean in the numbers of one table, and what was read by that."""

    def __init__(self, by_separator: bool = False):
        self.comma = by_separator  # a table cut at semicolons or tabs is free to write decimals with a comma
        self.point = False
        self.columns: dict[str, dict[str, str]] = {"decimal": {}, "thousands": {}, "points": {}}  # column: one of its cells

    def notes(self) -> list[str]:
        """How the commas were read, for every column that had any."""
        notes = []
        for reading, found in self.columns.items():
            if not found:
                continue
            names = ", ".join(tag(c) for c in list(found)[:6]) + (", ..." if len(found) > 6 else "")
            text = next(iter(found.values()))
            if reading == "decimal":
                number = _plain(text, ".", ",")
                notes.append(f"the comma in {names} was read as the decimal sign: {text} is {number}; if it separates thousands, take the commas out of the numbers")
            elif reading == "thousands":
                number = text.replace(",", "")
                notes.append(f"the comma in {names} was read as a thousands separator: {text} is {number}; if it is the decimal sign, write a point instead")
            else:
                number = text.replace(".", "")
                notes.append(f"the point in {names} was read as a thousands separator, because this table writes decimals with a comma: {text} is {number}")
        return notes


def _plain(text: str, thousands: str, decimal: str) -> str:
    return text.replace(thousands, "").replace(decimal, ".")


def read_numbers(df, signs: Signs) -> None:
    """Turn the text columns of a table that hold nothing but numbers into numbers. Mixed data and labels stay as they are."""
    import pandas as pd

    plain, commas = {}, {}
    for c in df.columns:
        if pd.api.types.is_numeric_dtype(df[c]):
            continue
        present = df[c].notna()
        text = df[c].astype(object).where(present, "").astype(str).str.strip()
        filled = present & ~text.isin(["", "'--"])  # '-- is an empty cell in the clinical tables of the GDC
        observed = filled & ~text.str.lower().isin(_NO_NUMBER)
        cells = text[observed]
        if len(cells) and cells.str.endswith("%").all():
            cells = cells.str.removesuffix("%")
        df[c] = text.where(filled, None).astype(object)
        if cells.str.contains(",", regex=False).any():
            commas[c] = cells
        elif len(cells):
            numbers = pd.to_numeric(cells, errors="coerce")
            if numbers.notna().all():
                df[c] = numbers.reindex(df.index)
                plain[c] = cells
    if commas or signs.columns["decimal"]:
        _read_commas(df, plain, commas, signs)


def _written_in_thousands(cut, rest) -> bool:
    """Whether a column shows by itself that its commas separate thousands, as far as one can tell from '21,345'.

    Decimals would not all have three places while the numbers without a comma have none, nor would they all end in zero.
    """
    if not cut.str.fullmatch(_THOUSANDS).all():
        return False
    small = len(rest) > 0 and bool(rest.str.fullmatch(r"[+-]?\d{1,3}").all())
    return small or (len(cut) > 2 and not len(rest) and bool(cut.str.endswith("0").all()))


def _read_commas(df, plain: dict, commas: dict, signs: Signs) -> None:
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
        ways[c] = cut, decimal, whole and all_like(cut, _THOUSANDS), decimal and bool(cut.str.fullmatch(_BELOW_ONE).any())
    signs.point = signs.point or any(cells.str.fullmatch(_POINT).any() for cells in plain.values()) or any(
        thousands and cut.str.contains(".", regex=False).any() for cut, _, thousands, _ in ways.values())
    sure = any(certain for *_, certain in ways.values())
    signs.comma = signs.comma or sure
    signs.point = signs.point or (not sure and any(_written_in_thousands(cut, commas[c].drop(cut.index)) for c, (cut, *_) in ways.items()))
    for c, (cut, decimal, thousands, certain) in ways.items():
        if decimal and signs.comma and (certain or not thousands or not signs.point):
            read, numbers = "decimal", commas[c].str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
        elif thousands:
            read, numbers = "thousands", commas[c].str.replace(",", "", regex=False)
        else:
            continue
        signs.columns[read][c] = cut.iloc[0]
        df[c] = pd.to_numeric(numbers).reindex(df.index)
    if signs.columns["decimal"] and not signs.point:
        for c, cells in plain.items():
            cut = cells[cells.str.contains(".", regex=False)]
            if len(cut) and all_like(cut, _POINTED_THOUSANDS):
                signs.columns["points"][c] = cut.iloc[0]
                df[c] = pd.to_numeric(cells.str.replace(".", "", regex=False)).reindex(df.index)
