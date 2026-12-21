"""Table loading, validation, cleaning, and column inspection."""

from __future__ import annotations

import csv
import io
import re
import sys
import zipfile
import zlib
from typing import Any

from .common import (
    _ZIP_CHUNK_BYTES,
    MAX_BYTES,
    MAX_COLS,
    MAX_ROWS,
    MAX_UNZIPPED_BYTES,
    MAX_ZIP_ENTRIES,
    PlotError,
)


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
                raise PlotError("The Excel workbook is too large after decompression. Plot a summary or a subset instead.")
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
                            raise PlotError("The Excel workbook is too large after decompression. Plot a summary or a subset instead.")
    except PlotError:
        raise
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, NotImplementedError, OSError) as exc:
        raise PlotError("The Excel workbook could not be read (invalid or corrupted archive).") from exc


def load_table(filename: str, data: bytes, sheet: str | int | None = None):
    """Read CSV / TSV / Excel / JSON into a DataFrame."""
    import pandas as pd

    if len(data) > _limit("MAX_BYTES", MAX_BYTES):
        raise PlotError("The table is larger than 20 MB. Plot a summary or a subset instead.")
    name = (filename or "").lower()
    try:
        if name.endswith((".xlsx", ".xlsm")):
            _check_xlsx_zip(data)
            df = pd.read_excel(io.BytesIO(data), sheet_name=sheet if sheet not in (None, "") else 0, engine="openpyxl", nrows=MAX_ROWS + 1, keep_default_na=False, na_values=[""])
        elif name.endswith(".xls"):
            raise PlotError("Old .xls files are not supported; save the workbook as .xlsx or CSV.")
        elif name.endswith(".json"):
            df = pd.read_json(io.BytesIO(data))
        else:
            return parse_text_table(decode_text(data))
    except PlotError:
        raise
    except Exception as exc:
        raise PlotError(f"The table could not be read ({type(exc).__name__}: {str(exc)[:160]}).") from exc
    return _clean(df)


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


def parse_text_table(text: str):
    """Parse pasted text: CSV, TSV, semicolon-separated or a Markdown table."""
    import pandas as pd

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
        return _clean(pd.DataFrame(rows[1:], columns=rows[0]))
    # Ignore separators inside quoted fields when finding the header delimiter.
    head = re.sub(r'"(?:[^"]|"")*"', '""', text).lstrip("\r\n").splitlines()[0]
    sep = max(("\t", ",", ";"), key=lambda s: head.count(s))
    if head.count(sep) == 0:
        sep = r"\s+" if len(head.split()) > 1 else ","
    try:
        if sep in ("\t", ",", ";"):
            records = (row for row in csv.reader(io.StringIO(text), delimiter=sep, strict=True) if row)
            width = len(next(records, ()))
            if width > MAX_COLS:
                raise PlotError(f"The table exceeds the {MAX_COLS}-column limit.")
            for i, row in enumerate(records, start=1):
                if i > MAX_ROWS:
                    raise PlotError(f"The table exceeds the {MAX_ROWS:,}-row limit.")
                if len(row) > width:
                    raise PlotError(f"Data row {i} has {len(row)} cells but the header has {width}. Check the separator or quote text containing it.")
        # A cleaned CSV must survive another load. Pandas would otherwise
        # merge distinct labels like True and TRUE into the same boolean.
        frame = pd.read_csv(io.StringIO(text), sep=sep, engine="python", index_col=False,
                            nrows=MAX_ROWS + 1, keep_default_na=False, na_values=[""], dtype=object)
        return _clean(frame)
    except PlotError:
        raise
    except Exception as exc:
        raise PlotError(f"The table could not be read ({str(exc)[:160]}).") from exc


def _clean(df):
    import numpy as np
    import pandas as pd

    if df is None or df.empty or df.shape[1] == 0:
        raise PlotError("The table has no data rows.")
    if df.shape[0] > MAX_ROWS or df.shape[1] > MAX_COLS:
        raise PlotError(f"The table has {df.shape[0]:,} rows and {df.shape[1]} columns; the limit is {MAX_ROWS:,} rows and {MAX_COLS} columns.")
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
        elif pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = df[c].dt.strftime("%Y-%m-%d").astype(object)
        elif not pd.api.types.is_numeric_dtype(df[c]):
            # Convert only homogeneous numeric text. Keep mixed data and literal labels.
            present = df[c].notna()
            as_text = df[c].astype(object).where(present, "").astype(str).str.strip()
            filled = present & (as_text != "")
            observed = filled & ~as_text.str.lower().isin({"na", "n/a", "nan", "<na>", "#n/a", "null"})
            values = as_text.str.removesuffix("%") if observed.any() and as_text[observed].str.endswith("%").all() else as_text
            thousands = values.str.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?")
            num = pd.to_numeric(values.mask(thousands, values.str.replace(",", "", regex=False)), errors="coerce")
            if observed.any() and num[observed].notna().all():
                df[c] = num.where(observed)
            else:
                df[c] = as_text.where(filled, None).astype(object)
        if is_number(df[c]):
            df[c] = df[c].replace([np.inf, -np.inf], np.nan)
    df = df.dropna(how="all")
    if df.empty:
        raise PlotError("The table has no data rows.")
    return df.reset_index(drop=True)


def is_number(series) -> bool:
    import pandas as pd

    return bool(pd.api.types.is_numeric_dtype(series)) and not bool(pd.api.types.is_bool_dtype(series))


def describe(df) -> list[dict]:
    """Column summary for the UI and for the spec-writing model (a few example values, never the whole table)."""
    out = []
    for c in df.columns:
        s = df[c].dropna()
        examples = [(round(float(v), 4) if is_number(df[c]) else str(v)[:40]) for v in s.head(4).tolist()]
        out.append({"name": c, "type": "number" if is_number(df[c]) else "text", "unique": int(s.nunique()), "rows": len(s), "examples": examples})
    return out


def _format_value(v: Any, numeric: bool) -> str:
    if numeric:
        fv = float(v)
        if fv.is_integer():
            return str(int(fv))
        return f"{fv:g}"
    return str(v)


def filter_options(df, max_values: int = 100) -> dict[str, dict]:
    """Per-column filter metadata (distinct values for low/medium cardinality, min/max for numeric) for the UI."""
    out: dict[str, dict] = {}
    for c in df.columns:
        s = df[c].dropna()
        num = is_number(df[c])
        entry: dict[str, Any] = {"type": "number" if num else "text", "unique": int(s.nunique())}
        if num and len(s):
            entry["min"] = float(s.min())
            entry["max"] = float(s.max())
        if 0 < entry["unique"] <= max_values:
            raw_vals = s.tolist()
            entry["values"] = list(dict.fromkeys(_format_value(v, num) for v in raw_vals))
        out[c] = entry
    return out
