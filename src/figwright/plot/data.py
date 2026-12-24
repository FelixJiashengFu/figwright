"""Table loading, validation, cleaning, and column inspection."""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
import sys
import zipfile
import zlib
from typing import Any

from ..offline_design import add_design
from ..plot_filters import MAX_ROWS, PlotError, filter_options, is_number
from ..plot_footnotes import count_footnotes
from ..table_header import LOOK, cut_at_spaces, find_header, first_lines, left_out, separator, text_rows
from ..table_numbers import Signs, one_column, read_numbers
from .common import (
    _ZIP_CHUNK_BYTES,
    MAX_BYTES,
    MAX_COLS,
    MAX_UNZIPPED_BYTES,
    MAX_ZIP_ENTRIES,
)

_NOT_CLOCK = re.compile(r'"[^"]*"|\\.|\[(?![hms]+\])[^\]]*\]', re.IGNORECASE)  # the parts of a number format that show no time, such as [$-409] and "Uhr"


def _limit(name: str, default: int) -> int:
    """Read a size limit from the facade module if monkeypatched, otherwise use the default."""
    pkg = sys.modules.get("figwright.plot")
    return getattr(pkg, name, default) if pkg is not None else default


def _check_xlsx_zip(data: bytes) -> None:
    """Ensure an .xlsx/.xlsm ZIP archive stays within entry-count and decompressed byte caps."""
    max_entries = _limit("MAX_ZIP_ENTRIES", MAX_ZIP_ENTRIES)
    max_unzipped = _limit("MAX_UNZIPPED_BYTES", MAX_UNZIPPED_BYTES)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            if len(infos) > max_entries:
                raise PlotError("The Excel workbook has too many archive entries to read.")
            if sum(max(0, info.file_size) for info in infos) > max_unzipped:
                raise PlotError("The Excel workbook is too large after decompression. Save the sheet as CSV and open that file, or plot a summary or a subset.")
            remaining = max_unzipped
            for info in infos:
                if info.is_dir():
                    continue
                with zf.open(info) as stream:
                    while True:
                        chunk = stream.read(min(_ZIP_CHUNK_BYTES, remaining + 1))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                        if remaining < 0:
                            raise PlotError("The Excel workbook is too large after decompression. Save the sheet as CSV and open that file, or plot a summary or a subset.")
    except PlotError:
        raise
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, NotImplementedError, OSError) as exc:
        raise PlotError("The Excel workbook could not be read (invalid or corrupted archive).") from exc


def load_table(filename: str, data: bytes, sheet: str | int | None = None):
    """Read CSV / TSV / Excel / JSON into a DataFrame."""
    return read_table(filename, data, sheet)[0]


def read_table(filename: str, data: bytes, sheet: str | int | None = None, header: int | None = None) -> tuple[Any, dict]:
    """Read a table and say how: ``(DataFrame, {"header_row": 1-based row or None, "notes": [...]})``.

    ``header`` names the header row; without it, a title above the header is recognised.
    """
    import pandas as pd

    if len(data) > _limit("MAX_BYTES", MAX_BYTES):
        raise PlotError("The table is larger than 20 MB. Plot a summary or a subset instead.")
    name = (filename or "").lower()
    rows: list[list] = []
    said: list[str] = []
    signs = Signs()
    at: int | None = None  # some formats have no header row
    try:
        if name.endswith((".xlsx", ".xlsm")):
            _check_xlsx_zip(data)
            options = {"sheet_name": sheet if sheet not in (None, "") else 0, "keep_default_na": False, "na_values": [""]}
            with pd.ExcelFile(io.BytesIO(data), engine="openpyxl") as book:
                top = pd.read_excel(book, header=None, nrows=max(LOOK, header or 0), **options)
                rows = top.astype(object).where(top.notna(), None).to_numpy(dtype=object).tolist()
                at = _header_at(rows, header)
                df = _as_shown(pd.read_excel(book, header=at, nrows=_limit("MAX_ROWS", MAX_ROWS) + 1, **options), book, options["sheet_name"], at, said)
        elif name.endswith(".xls"):
            raise PlotError("Old .xls files are not supported; save the workbook as .xlsx or CSV.")
        elif name.endswith(".json"):
            df = pd.read_json(io.BytesIO(data))
        else:
            text = decode_text(data)
            if "\x00" not in text and not text.lstrip().startswith("|"):
                found = text_rows(text, max(LOOK, header or 0))
                rows = [row for _start, row in found]
                at = _header_at(rows, header)
                text = text[found[at][0]:] if at else text
            df = parse_text_table(text, signs)
        df, dropped = _without_footnotes(df, bool(at))
        df = _clean(df, signs)
    except PlotError:
        raise
    except Exception as exc:
        raise PlotError(f"The table could not be read ({type(exc).__name__}: {str(exc)[:160]}).") from exc
    return df, {"header_row": None if at is None else at + 1, "notes": left_out(rows, at or 0, dropped) + said + signs.notes()}


def _without_footnotes(df, below_a_title: bool) -> tuple[Any, int]:
    """Before the columns are read: one line of text at the end would make text of all the numbers above it."""
    if len(df) > _limit("MAX_ROWS", MAX_ROWS):
        return df, 0  # _clean refuses it, also when a few of the rows are empty
    df = df.dropna(how="all")
    dropped = count_footnotes(df, below_a_title)
    return (df.iloc[:-dropped].infer_objects() if dropped else df), dropped


def _header_at(rows: list[list], header: int | None) -> int:
    if header is None:
        return find_header(rows)
    if not 1 <= header <= len(rows):
        raise PlotError(f"There is no row {header} to use as the header.")
    return header - 1


def sheet_names(filename: str, data: bytes) -> list[str]:
    """Worksheet names of an Excel workbook (empty for other files)."""
    if not (filename or "").lower().endswith((".xlsx", ".xlsm")) or len(data) > _limit("MAX_BYTES", MAX_BYTES):
        return []
    try:
        _check_xlsx_zip(data)
        from openpyxl import load_workbook

        wb = load_workbook(io.BytesIO(data), read_only=True)
        try:
            return [str(n) for n in wb.sheetnames][:50]
        finally:
            wb.close()
    except Exception:  # noqa: BLE001 - a broken workbook is reported by load_table
        return []


def table_csv(df) -> str:
    """The cleaned table as CSV text (what the browser keeps and sends back for each redraw)."""
    # Keep a one-column heading with spaces or a literal Markdown-like prefix
    # unambiguous during delimiter detection, without quoting a whole large table.
    if len(df.columns) == 1 or str(df.columns[0]).lstrip().startswith("|") or any(
        ";" in str(c) or "\t" in str(c) for c in df.columns
    ):
        header = df.head(0).to_csv(index=False, quoting=csv.QUOTE_ALL)
        return header + df.to_csv(index=False, header=False)
    return df.to_csv(index=False)


def decode_text(data: bytes) -> str:
    """Decode a text file: UTF-16 only with a byte-order mark, then UTF-8, then GB18030 (Chinese Excel exports)."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            pass
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def parse_text_table(text: str, signs: Signs | None = None):
    """Parse pasted text: CSV, TSV, semicolon-separated or a Markdown table. ``signs`` collects how its commas were read."""
    import pandas as pd

    signs = signs or Signs()
    text = (text or "").strip("\r\n")
    if not text.strip():
        raise PlotError("The table is empty.")
    if "\x00" in text:
        raise PlotError("The table contains binary data. Save it as a CSV, TSV, or Excel workbook.")
    lines = text.splitlines()
    if lines and lines[0].lstrip().startswith("|"):
        rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines if ln.strip() and not set(ln.strip()) <= set("|-: ")]
        if len(rows) < 2:
            raise PlotError("The table has no data rows.")
        width = len(rows[0])
        if any(len(row) != width for row in rows[1:]):
            raise PlotError("The Markdown table has a row with a different number of cells from its header.")
        return _clean(pd.DataFrame(rows[1:], columns=rows[0]), signs)
    head = (first_lines(text) or [""])[0]
    sep = separator(text)
    if sep not in head:
        sep = max("\t,;", key=head.count)
    if sep not in head:  # one column, which a tab leaves in one piece, or spaces between the cells
        sep = "\t" if one_column(lines[1:]) else r"\s+" if len(head.split()) > 1 and cut_at_spaces(lines) else ","
    signs.comma = signs.comma or sep == ";"  # a spreadsheet writes semicolons where the comma is the decimal sign
    signs.free = signs.free or sep in (";", "\t")
    max_rows = _limit("MAX_ROWS", MAX_ROWS)
    try:
        if sep in ("\t", ",", ";"):
            records = (row for row in csv.reader(io.StringIO(text), delimiter=sep, strict=True) if row)
            width = len(next(records, ()))
            if width > MAX_COLS:
                raise PlotError(f"The table exceeds the {MAX_COLS}-column limit.")
            for i, row in enumerate(records, start=1):
                if i > max_rows:
                    raise PlotError(f"The table exceeds the {max_rows:,}-row limit.")
                if len(row) > width:
                    raise PlotError(f"Data row {i} has {len(row)} cells but the header has {width}. Check the separator or quote text containing it.")
        # A cleaned CSV must survive another load. Pandas would otherwise
        # merge distinct labels like True and TRUE into the same boolean.
        frame = pd.read_csv(io.StringIO(text), sep=sep, engine="python", index_col=False,
                            nrows=max_rows + 1, keep_default_na=False, na_values=[""], dtype=object)
        return _clean(frame, signs)
    except PlotError:
        raise
    except Exception as exc:
        raise PlotError(f"The table could not be read ({str(exc)[:160]}).") from exc


def _as_shown(df, book, sheet: str | int, at: int, said: list[str]):
    """Take the time of day off the dates of a workbook that shows only the day: visits at 8:10 and 8:45 are one day there."""
    import pandas as pd

    cells = book.book.worksheets[sheet] if isinstance(sheet, int) else book.book[sheet]
    clock: dict[int, bool] = {}
    for row in cells.iter_rows(min_row=at + 2, max_row=at + 501):
        for i, cell in enumerate(row):
            if isinstance(cell.value, dt.date):
                clock[i] = clock.get(i, False) or bool(re.search("[hs]", _NOT_CLOCK.sub("", cell.number_format or ""), re.IGNORECASE))
    cut = []
    for i in (i for i, shown in clock.items() if not shown and i < df.shape[1]):
        dates = df.iloc[:, i].astype(object)
        timed = dates.map(lambda v: isinstance(v, dt.datetime) and v is not pd.NaT)
        if any(v.time() != dt.time() for v in dates[timed]):
            cut.append(f"'{str(df.columns[i]).strip()}'")
            df.isetitem(i, dates.map(lambda v: v.date() if isinstance(v, dt.datetime) and v is not pd.NaT else v))
    if cut:
        said.append(f"the time of day in {', '.join(cut)} was left out, because the workbook shows only the date; to keep it, give the cells a format with hours")
    return df


def _dates_as_text(column):
    """The dates in a column of a workbook as text. They keep the time of day when any has one, or hourly readings become one point a day."""
    import pandas as pd

    cells = column.astype(object).tolist()
    found = {i: dt.datetime(v.year, v.month, v.day, *((v.hour, v.minute, v.second, v.microsecond) if isinstance(v, dt.datetime) else ()))
             for i, v in enumerate(cells) if isinstance(v, dt.date) and v is not pd.NaT}
    if not found:
        return column
    half = dt.timedelta(microseconds=500_000)  # 7:59:59.9996 is how a workbook may store 8:00
    whole = {i: (v + half).replace(microsecond=0) if v.microsecond else v for i, v in found.items()}
    if len(set(whole.values())) < len(set(found.values())):  # several readings a second
        texts = {i: f"{v:%Y-%m-%d %H:%M:%S.%f}"[:-3] for i, v in found.items()}
    else:
        clock = "" if all(v.time() == dt.time() for v in whole.values()) else " %H:%M:%S" if any(v.second for v in whole.values()) else " %H:%M"
        texts = {i: v.strftime("%Y-%m-%d" + clock) for i, v in whole.items()}
    return pd.Series([texts.get(i, None if v is pd.NaT else v) for i, v in enumerate(cells)], index=column.index, dtype=object)


def _clean(df, signs: Signs):
    import numpy as np
    import pandas as pd

    max_rows = _limit("MAX_ROWS", MAX_ROWS)
    if df is None or df.empty or df.shape[1] == 0:
        raise PlotError("The table has no data rows.")
    if df.shape[0] > max_rows or df.shape[1] > MAX_COLS:
        raise PlotError(f"The table has {df.shape[0]:,} rows and {df.shape[1]} columns; the limit is {max_rows:,} rows and {MAX_COLS} columns.")
    df = df.copy()
    names: list[str] = []
    for i, c in enumerate(df.columns):
        name = str(c).strip() or f"column{i + 1}"
        if name.startswith("Unnamed:"):
            name = f"column{i + 1}"
        base, k = name, 2
        while name in names:
            name = f"{base}_{k}"
            k += 1
        names.append(name)
    df.columns = names
    df = df.dropna(how="all")
    for c in df.columns:
        if pd.api.types.is_bool_dtype(df[c]):
            df[c] = df[c].map({True: "yes", False: "no"}).astype(object)
        elif not is_number(df[c]) and pd.api.types.infer_dtype(df[c]) != "string":
            df[c] = _dates_as_text(df[c])
    read_numbers(df, signs)
    for c in df.columns:
        if is_number(df[c]):
            df[c] = df[c].replace([np.inf, -np.inf], np.nan)
    df = df.dropna(how="all")
    if df.empty:
        raise PlotError("The table has no data rows.")
    return df.reset_index(drop=True)


def short_number(v: Any, digits: int = 4) -> float:
    """A number short enough to show. A small one keeps three digits, so that p = 1.6e-7 does not read as 0."""
    number = float(v)
    return float(f"{number:.3g}") if 0 < abs(number) < 0.01 else round(number, digits)


def describe(df, values: bool = False) -> list[dict]:
    """Column summary for the UI and for the spec-writing model (a few example values, never the whole table).

    ``values`` adds every value of a column that has few of them, and how the columns belong together. That is
    for the offline text rules, which run on this computer; generate.py sends a model the examples only.
    """
    out = []
    known = filter_options(df) if values else {}
    for c in df.columns:
        s = df[c].dropna()
        examples = [(short_number(v) if is_number(df[c]) else str(v)[:40]) for v in s.drop_duplicates().head(4).tolist()]
        out.append({"name": c, "type": "number" if is_number(df[c]) else "text", "unique": int(s.nunique()), "rows": len(s), "examples": examples})
        if "values" in known.get(c, {}):
            out[-1]["values"] = known[c]["values"]
    if values:
        add_design(df, out)
    return out
