"""Data plots: a table and a declarative spec in, a publication-style chart out.

The spec is plain data (chart kind, which columns go where, a few options). A
model may write the spec, but no model-written code is ever executed: the
drawing is done by the fixed routines below with Matplotlib.

Statistics follow common practice for small-sample lab data: Welch's t-test or
Mann-Whitney U for two groups, one-way ANOVA with Tukey HSD or Kruskal-Wallis
with Holm-corrected Mann-Whitney tests for more, and every data point is drawn
whenever the groups are small enough to show them.
"""

from __future__ import annotations

import csv
import io
import math
import re
import threading
import zipfile
import zlib
from typing import Any

from .themes import get_theme, label_color

KINDS = ("bar", "line", "scatter", "box", "violin", "hist", "heatmap", "pie", "volcano", "survival", "dose", "forest")
ERRORS = ("sd", "sem", "ci95")
PALETTES = ("theme", "okabe", "viridis", "mono")
FILTER_OPS = ("in", "not_in", "range", "top_n")
MAX_FILTERS = 20
MAX_BYTES = 20 * 1024 * 1024
MAX_UNZIPPED_BYTES = 40 * 1024 * 1024
MAX_ZIP_ENTRIES = 1000
_ZIP_CHUNK_BYTES = 64 * 1024
MAX_ROWS = 200_000
MAX_COLS = 200
MAX_LINE_GROUPS = 12
MAX_PNG_PIXELS = 80_000_000

_LOCK = threading.Lock()
_READY = False
_FONTS = [
    "Arial", "Helvetica", "Liberation Sans", "DejaVu Sans",
    "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC",
    "WenQuanYi Zen Hei", "SimHei",
    # Some Matplotlib/FreeType versions discover only the first face in a TTC.
    "Noto Sans CJK JP", "Noto Serif CJK SC", "Noto Serif CJK JP",
]
_OKABE = ["#0072b2", "#e69f00", "#009e73", "#cc79a7", "#56b4e9", "#d55e00", "#f0e442", "#000000"]
_MONO = ["#1f2937", "#6b7280", "#9ca3af", "#374151", "#d1d5db", "#111827"]


class PlotError(ValueError):
    """The table or the spec cannot be plotted; the message is for the user."""


def _setup() -> None:
    global _READY
    if _READY:
        return
    import logging

    import matplotlib

    matplotlib.use("Agg", force=False)
    # A missing weight of a CJK font is substituted silently; the warning is only noise for users.
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    from matplotlib import font_manager

    have = {f.name for f in font_manager.fontManager.ttflist}
    family = [f for f in _FONTS if f in have] or ["DejaVu Sans"]
    matplotlib.rcParams.update(
        {
            "svg.fonttype": "none",  # keep text as text in SVG so it stays editable
            "font.family": family,
            "axes.unicode_minus": False,
            "pdf.fonttype": 42,
        }
    )
    _READY = True


# ----------------------------------------------------------------------------- data
def _check_xlsx_zip(data: bytes) -> None:
    """Ensure an .xlsx/.xlsm ZIP archive stays within entry-count and decompressed byte caps."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise PlotError("The Excel workbook has too many archive entries to read.")
            if sum(max(0, info.file_size) for info in infos) > MAX_UNZIPPED_BYTES:
                raise PlotError("The Excel workbook is too large after decompression. Plot a summary or a subset instead.")
            remaining = MAX_UNZIPPED_BYTES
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

    if len(data) > MAX_BYTES:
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
    if not (filename or "").lower().endswith((".xlsx", ".xlsm")) or len(data) > MAX_BYTES:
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


def parse_filter_expr(expr: str) -> dict:
    """Parse a CLI --filter expression into a raw filter rule dict."""
    import json

    text = (expr or "").strip()
    if not text:
        raise PlotError("Filter expression cannot be empty.")
    if text.startswith("{"):
        try:
            obj = json.loads(text)
        except ValueError as exc:
            raise PlotError(f"Invalid filter JSON ({exc}).") from None
        if not isinstance(obj, dict):
            raise PlotError("A JSON filter must be an object.")
        return obj
    m = re.fullmatch(r"top:(\d+)(?::(.+))?", text, re.IGNORECASE)
    if m:
        return {"op": "top_n", "n": int(m.group(1)), "column": None, "by": m.group(2).strip() if m.group(2) else None}
    m = re.fullmatch(r"([^:=!<>]+?):top:(\d+)(?::(.+))?", text, re.IGNORECASE)
    if m:
        return {"op": "top_n", "n": int(m.group(2)), "column": m.group(1).strip(), "by": m.group(3).strip() if m.group(3) else None}
    m = re.fullmatch(r"([^=!<>]+?)!=(.+)", text)
    if m:
        vals = [v.strip() for v in m.group(2).split(",") if v.strip()]
        return {"column": m.group(1).strip(), "op": "not_in", "values": vals}
    m = re.fullmatch(r"([^=!<>]+?)>=(.+)", text)
    if m:
        try:
            lo = float(m.group(2).strip())
        except ValueError:
            raise PlotError(f"Filter lower bound must be a number: {text!r}.") from None
        return {"column": m.group(1).strip(), "op": "range", "min": lo, "max": None}
    m = re.fullmatch(r"([^=!<>]+?)<=(.+)", text)
    if m:
        try:
            hi = float(m.group(2).strip())
        except ValueError:
            raise PlotError(f"Filter upper bound must be a number: {text!r}.") from None
        return {"column": m.group(1).strip(), "op": "range", "min": None, "max": hi}
    m = re.fullmatch(r"([^=!<>]+?)(?:=|:)\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\.\.([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", text)
    if m:
        return {"column": m.group(1).strip(), "op": "range", "min": float(m.group(2)), "max": float(m.group(3))}
    m = re.fullmatch(r"([^=!<>]+?)=(.+)", text)
    if m:
        vals = [v.strip() for v in m.group(2).split(",") if v.strip()]
        return {"column": m.group(1).strip(), "op": "in", "values": vals}
    raise PlotError(
        f"Could not parse filter {text!r}. Use col=a,b, col!=a,b, col>=10, col<=50, col=10..50, top:20, col:top:6, or a JSON object."
    )


def _normalize_filters(raw_filters: Any, col, numeric: list[str]) -> list[dict]:
    if raw_filters is None:
        return []
    if not isinstance(raw_filters, list):
        raise PlotError("Filters must be a list of filter rules.")
    if len(raw_filters) > MAX_FILTERS:
        raise PlotError(f"At most {MAX_FILTERS} filters can be applied at once.")
    out: list[dict] = []
    aliases = {
        "eq": "in", "equals": "in", "keep": "in", "include": "in",
        "ne": "not_in", "neq": "not_in", "exclude": "not_in",
        "between": "range", "bounds": "range", "gte": "min", "lte": "max",
        "top": "top_n", "head": "top_n", "limit": "top_n",
    }

    def bound(val: Any, label: str, cname: str) -> float | None:
        if val is None or val == "":
            return None
        if isinstance(val, bool):
            raise PlotError(f"Range filter {label} on '{cname}' must be a number.")
        try:
            fv = float(val)
        except (TypeError, ValueError, OverflowError):
            raise PlotError(f"Range filter {label} on '{cname}' must be a number.") from None
        if not math.isfinite(fv):
            raise PlotError(f"Range filter {label} on '{cname}' must be a finite number.")
        return fv

    for item in raw_filters:
        if not isinstance(item, dict):
            raise PlotError("Each filter rule must be a JSON object.")
        op = str(item.get("op") or "").lower().strip()
        if not op:
            if "values" in item or "value" in item:
                op = "in"
            elif "min" in item or "max" in item:
                op = "range"
            elif "n" in item:
                op = "top_n"
        op = aliases.get(op, op)
        if op == "min":
            item = {**item, "op": "range", "min": item.get("min", item.get("value")), "max": None}
            op = "range"
        elif op == "max":
            item = {**item, "op": "range", "min": None, "max": item.get("max", item.get("value"))}
            op = "range"
        if op not in FILTER_OPS:
            raise PlotError(f"Unknown filter operator {op!r}. Available: {', '.join(FILTER_OPS)}.")

        if op in ("in", "not_in"):
            raw_col = item.get("column")
            if raw_col in (None, ""):
                raise PlotError(f"Filter '{op}' requires a column name.")
            cname = col(raw_col)
            if cname is None:
                continue
            vals = item.get("values")
            if vals is None and "value" in item:
                vals = [item["value"]]
            if isinstance(vals, (str, int, float)) and not isinstance(vals, bool):
                vals = [vals]
            if not isinstance(vals, (list, tuple)):
                raise PlotError(f"Filter '{op}' on '{cname}' requires a list of values.")
            clean_vals = list(dict.fromkeys(str(v) for v in vals if v is not None and str(v) != ""))
            if not clean_vals:
                raise PlotError(f"Filter '{op}' on '{cname}' needs at least one value.")
            out.append({"column": cname, "op": op, "values": clean_vals})
        elif op == "range":
            raw_col = item.get("column")
            if raw_col in (None, ""):
                raise PlotError("Filter 'range' requires a column name.")
            cname = col(raw_col)
            if cname is None:
                continue
            if cname not in numeric:
                raise PlotError(f"Range filter requires a numeric column, but '{cname}' is text.")
            lo = bound(item.get("min"), "min", cname)
            hi = bound(item.get("max"), "max", cname)
            if lo is None and hi is None:
                raise PlotError(f"Range filter on '{cname}' needs a min or max value.")
            if lo is not None and hi is not None and lo > hi:
                raise PlotError(f"Range filter on '{cname}' has min ({lo:g}) greater than max ({hi:g}).")
            out.append({"column": cname, "op": "range", "min": lo, "max": hi})
        elif op == "top_n":
            raw_n = item.get("n")
            if isinstance(raw_n, bool) or raw_n is None:
                raise PlotError(f"Filter 'top_n' requires a positive integer n (1–{MAX_ROWS:,}).")
            try:
                nf = float(raw_n)
            except (TypeError, ValueError, OverflowError):
                raise PlotError(f"Filter 'top_n' requires a positive integer n (1–{MAX_ROWS:,}).") from None
            if not math.isfinite(nf) or not nf.is_integer() or not 1 <= int(nf) <= MAX_ROWS:
                raise PlotError(f"Filter 'top_n' requires a positive integer n (1–{MAX_ROWS:,}).")
            n_val = int(nf)
            raw_col = item.get("column")
            cname = col(raw_col) if raw_col not in (None, "") else None
            if raw_col not in (None, "") and cname is None:
                continue
            raw_by = item.get("by")
            by_name = col(raw_by) if raw_by not in (None, "") else None
            if raw_by not in (None, "") and by_name is None:
                continue
            if by_name is not None and by_name not in numeric:
                raise PlotError(f"Filter 'top_n' sort column '{by_name}' must be numeric.")
            out.append({"op": "top_n", "n": n_val, "column": cname, "by": by_name})
    return out


def _describe_filter(rule: dict) -> str:
    op = rule["op"]
    if op in ("in", "not_in"):
        vals = rule["values"]
        shown = ", ".join(vals[:5]) + (f", … (+{len(vals) - 5})" if len(vals) > 5 else "")
        verb = "in" if op == "in" else "not in"
        return f"{rule['column']} {verb} [{shown}]"
    if op == "range":
        lo, hi = rule["min"], rule["max"]
        if lo is not None and hi is not None:
            return f"{lo:g} ≤ {rule['column']} ≤ {hi:g}"
        if lo is not None:
            return f"{rule['column']} ≥ {lo:g}"
        return f"{rule['column']} ≤ {hi:g}"
    n, cname, by = rule["n"], rule.get("column"), rule.get("by")
    target = cname or "rows"
    return f"top {n} {target}" + (f" by {by}" if by else "")


def apply_filters(df, spec: dict) -> tuple[Any, dict]:
    """Apply canonical spec['filters'] using structured pandas Series operations."""
    import pandas as pd

    total = len(df)
    filters = spec.get("filters") or []
    if not filters:
        return df, {"total_rows": total, "kept_rows": total, "rules": [], "active": False}

    sub = df
    rules = [_describe_filter(rule) for rule in filters]
    for rule in filters:
        op = rule["op"]
        if op in ("in", "not_in"):
            cname = rule["column"]
            series = sub[cname]
            str_vals = set(rule["values"])
            present = series.notna()
            if is_number(series):
                num_vals: set[float] = set()
                for v in str_vals:
                    try:
                        fv = float(v)
                        if math.isfinite(fv):
                            num_vals.add(fv)
                    except ValueError:
                        pass
                formatted = series.where(~present, series.map(lambda v: _format_value(v, True) if pd.notna(v) else ""))
                matched = present & (series.isin(num_vals) | series.astype(str).isin(str_vals) | formatted.isin(str_vals))
            else:
                matched = present & series.astype(str).isin(str_vals)
            sub = sub[matched] if op == "in" else sub[~matched]
        elif op == "range":
            cname = rule["column"]
            vals = pd.to_numeric(sub[cname], errors="coerce")
            mask = vals.notna()
            if rule["min"] is not None:
                mask = mask & (vals >= rule["min"])
            if rule["max"] is not None:
                mask = mask & (vals <= rule["max"])
            sub = sub[mask]
        elif op == "top_n":
            n = rule["n"]
            cname = rule.get("column")
            by = rule.get("by")
            if cname is None:
                if by is not None:
                    scores = pd.to_numeric(sub[by], errors="coerce")
                    valid = sub[scores.notna()]
                    top_idx = scores.loc[valid.index].nlargest(n).index
                    sub = sub.loc[top_idx]
                else:
                    sub = sub.head(n)
            else:
                present = sub[cname].notna()
                num_col = is_number(sub[cname])
                labels = sub.loc[present, cname].map(lambda v, _n=num_col: _format_value(v, _n))
                if len(labels):
                    first_order = {lab: idx for idx, lab in enumerate(dict.fromkeys(labels.tolist()))}
                    if by is not None:
                        vals = pd.to_numeric(sub.loc[present, by], errors="coerce")
                        scores = vals.groupby(labels, sort=False).mean().dropna()
                        ranked = sorted(scores.index.tolist(), key=lambda k: (-float(scores[k]), first_order[k]))
                    else:
                        counts = labels.value_counts(sort=False)
                        ranked = sorted(counts.index.tolist(), key=lambda k: (-int(counts[k]), first_order[k]))
                    keep_cats = set(ranked[:n])
                    all_labels = sub[cname].map(lambda v, _n=num_col: _format_value(v, _n) if pd.notna(v) else "")
                    sub = sub[present & all_labels.isin(keep_cats)]
                else:
                    sub = sub.iloc[0:0]
        if sub.empty:
            raise PlotError(f"No rows match the active filters ({'; '.join(rules)}). Adjust or clear the filters.")

    return sub.reset_index(drop=True), {"total_rows": total, "kept_rows": len(sub), "rules": rules, "active": True}


def normalize_spec(spec: Any, df) -> dict:
    """Validate a spec against the table and fill in defaults."""
    from . import plot_bio

    if not isinstance(spec, dict):
        raise PlotError("The chart description must be a JSON object.")
    cols = list(df.columns)
    lower = {c.lower(): c for c in cols}
    # A column name that is not in the table is replaced by a sensible default, so
    # that a near-miss still draws something. It is remembered here and reported as
    # a note: silently charting a different column is how a figure tells a lie.
    unknown: list[str] = []

    def col(value: Any) -> str | None:
        if value is None or value == "":
            return None
        v = str(value)
        if v in cols:
            return v
        found = lower.get(v.lower().strip())
        if found is None and v.strip() and v not in unknown:
            unknown.append(v)
        return found

    kind = str(spec.get("kind") or spec.get("type") or "bar").lower().strip()
    kind = {"boxplot": "box", "histogram": "hist", "column": "bar", "donut": "pie", "violinplot": "violin", "point": "scatter", "heat": "heatmap", **plot_bio.ALIASES}.get(kind, kind)
    if kind not in KINDS:
        raise PlotError(f"Unknown chart kind {kind!r}. Available: {', '.join(KINDS)}.")
    ys_raw = spec.get("y")
    if isinstance(ys_raw, str):
        ys_raw = [ys_raw]
    if ys_raw is not None and not isinstance(ys_raw, (list, tuple)):
        raise PlotError("Y must be a column name or a list of column names.")
    ys = []
    for v in ys_raw or []:
        c = col(v)
        if c and c not in ys:
            ys.append(c)
    numeric = [c for c in cols if is_number(df[c])]
    text = [c for c in cols if c not in numeric]
    # When the spec does not name a y column, prefer a measurement over a design
    # column: "dose" holding one repeated value is a label, not the thing measured.
    measured = sorted(numeric, key=lambda c: -int(df[c].nunique(dropna=True)))
    # A column holding one repeated value says nothing when charted, so it stays
    # out of the automatic pick unless it is the only numeric column there is.
    varying = [c for c in measured if int(df[c].nunique(dropna=True)) > 1] or measured
    x = col(spec.get("x"))
    group = col(spec.get("group") or spec.get("hue") or spec.get("color"))
    label = col(spec.get("label"))
    options: dict[str, Any] = {}
    if kind in ("bar", "box", "violin", "pie"):
        x = x or (text[0] if text else None)
        if kind == "pie" and not x and len(numeric) >= 2:
            x = next((c for c in numeric if c not in ys), numeric[0])
        if group == x or kind == "pie":
            group = None
        ys = [c for c in ys if c in numeric and c not in (x, group)] or [c for c in varying if c not in (x, group)][:4]
        if kind != "bar" or group:
            ys = ys[:1]
        if kind == "pie" and x is None:
            raise PlotError("A pie chart needs a category column. Choose one as X.")
        if not ys:
            raise PlotError("This chart needs at least one numeric column.")
    elif kind == "line":
        x = x or cols[0]
        if group == x:
            group = None
        ys = [c for c in ys if c in numeric and c not in (x, group)] or [c for c in varying if c not in (x, group)][:6]
        if not ys:
            raise PlotError("A line chart needs at least one numeric column besides x.")
        if group:
            ys = ys[:1]
    elif kind == "scatter":
        # A scatter needs two axes, so a constant column is better than no chart.
        pair = varying if len(varying) > 1 else measured
        if x not in numeric:
            x = next((c for c in pair if c not in ys), None)
        ys = [c for c in ys if c in numeric and c != x][:1] or [c for c in pair if c != x][:1]
        if not x or not ys:
            raise PlotError("A scatter plot needs two numeric columns.")
    elif kind == "hist":
        x = x if x in numeric else (ys[0] if ys and ys[0] in numeric else (varying[0] if varying else None))
        ys = []
        if not x:
            raise PlotError("A histogram needs a numeric column.")
    elif kind == "heatmap":
        ys = [c for c in ys if c in numeric] or numeric[:40]
        x = x if x and x not in ys else (text[0] if text else None)
        if len(ys) < 1:
            raise PlotError("A heat map needs numeric columns.")
    elif kind == "volcano":
        if x not in numeric:
            x = next((lower[k] for k in ("log2fc", "log2foldchange", "logfc", "log2_fold_change") if k in lower and lower[k] in numeric), numeric[0] if numeric else None)
        ys = [c for c in ys if c in numeric and c != x][:1]
        if not ys:
            pick = next((lower[k] for k in ("padj", "p.adj", "fdr", "qvalue", "pvalue", "p_value", "p.value", "p") if k in lower and lower[k] in numeric and lower[k] != x), None)
            ys = [pick] if pick else [c for c in numeric if c != x][:1]
        label = label or (text[0] if text else None)
        if not x or not ys:
            raise PlotError("A volcano plot needs a fold-change column and a p-value column.")
    else:
        x, ys, group, options = plot_bio.resolve(kind, spec, df, (x, ys, group), numeric)
    if group in ys or group == x:
        group = None

    def num(key: str, default: float, lo: float, hi: float) -> float:
        try:
            v = float(spec.get(key, default))
        except (TypeError, ValueError, OverflowError):
            v = default
        return max(lo, min(hi, v)) if not math.isnan(v) else default

    def optional_size(key: str, low: float, high: float) -> float | None:
        try:
            value = float(spec.get(key))
        except (TypeError, ValueError, OverflowError):
            return None
        return max(low, min(high, value)) if math.isfinite(value) else None

    colors = spec.get("colors", [])
    if not isinstance(colors, list) or len(colors) > MAX_COLS or any(
        c is not None and (not isinstance(c, str) or not re.fullmatch("#[0-9a-fA-F]{6}", c)) for c in colors
    ):
        raise PlotError(f"Colors must be a list of up to {MAX_COLS} #RRGGBB values or nulls.")
    grid = spec.get("grid")
    line_style = spec.get("line_style")
    cmap = spec.get("cmap")

    # No "error" key: bars and lines get SEM. An explicit null / "none": no error bars.
    error = str(spec.get("error") or "none").lower() if "error" in spec else ("sem" if kind in ("bar", "line") else "none")
    palette = str(spec.get("palette") or "theme").lower()
    test = str(spec.get("test") or "parametric").lower()
    filters = _normalize_filters(spec.get("filters"), col, numeric)
    return {
        "kind": kind,
        "x": x,
        "y": ys,
        "group": group if kind in ("bar", "box", "violin", "line", "scatter", "hist", *plot_bio.KINDS) else None,
        "label": label,
        "title": str(spec.get("title") or "")[:200],
        "xlabel": str(spec.get("xlabel") if spec.get("xlabel") is not None else "")[:120],
        "ylabel": str(spec.get("ylabel") if spec.get("ylabel") is not None else "")[:120],
        "error": error if error in ERRORS else None,
        "stats": bool(spec.get("stats")),
        "test": "nonparametric" if test.startswith("non") or test in ("mannwhitney", "kruskal", "rank") else "parametric",
        "fit": bool(spec.get("fit")),
        "points": spec.get("points") is not False,
        "logx": bool(spec.get("logx")) and kind in ("scatter", "line", "hist") and x in numeric,
        "logy": bool(spec.get("logy")) and kind in ("scatter", "line", "bar", "box", "violin", "hist"),
        "palette": palette if palette in PALETTES else "theme",
        "colors": [c.lower() if c else None for c in colors],
        "font_size": optional_size("font_size", 5, 24),
        "line_width": optional_size("line_width", 0.25, 6),
        "marker_size": optional_size("marker_size", 2, 24),
        "line_style": line_style if line_style in ("contrast", "solid") else "auto",
        "grid": grid if grid in ("none", "y", "both") else "theme",
        "cmap": cmap if cmap in ("viridis", "magma", "cividis", "RdBu_r", "PuOr") else "auto",
        "bins": int(num("bins", 0, 0, 200)),
        "zscore": bool(spec.get("zscore")),
        "fc_threshold": num("fc_threshold", 1.0, 0.0, 20.0),
        "p_threshold": num("p_threshold", 0.05, 1e-300, 1.0),
        "top_labels": int(num("top_labels", 8, 0, 40)),
        "width": num("width", 6.4, 2.0, 20.0),
        "height": num("height", 4.4, 1.5, 20.0),
        "filters": filters,
        "unknown": unknown,
        **options,
    }


# ---------------------------------------------------------------------------- stats
def stars(p: float) -> str:
    if math.isnan(p):
        return "n/a"
    return "****" if p < 1e-4 else "***" if p < 1e-3 else "**" if p < 1e-2 else "*" if p < 0.05 else "ns"


def holm(pvalues: list[float]) -> list[float]:
    """Holm-Bonferroni step-down adjustment."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adj[i] = running
    return adj


def group_values(df, x: str, y: str) -> tuple[list[str], list]:
    sub = df[[x, y]].dropna()
    grouped = sub.groupby(sub[x].astype(str), sort=False)[y]
    pairs = [(name, group.to_numpy(dtype=float)) for name, group in grouped]
    return [name for name, _ in pairs], [values for _, values in pairs]


def compare_groups(names: list[str], values: list, test: str = "parametric") -> dict:
    """Omnibus and pairwise comparisons between groups of measurements."""
    import numpy as np
    from scipy import stats as st

    out: dict[str, Any] = {"groups": [], "comparisons": [], "omnibus": None, "notes": [], "test": ""}
    for n, v in zip(names, values, strict=False):
        out["groups"].append({"name": n, "n": int(v.size), "mean": float(np.mean(v)) if v.size else float("nan"), "sd": float(np.std(v, ddof=1)) if v.size > 1 else float("nan"), "median": float(np.median(v)) if v.size else float("nan")})
    usable = [(n, v) for n, v in zip(names, values, strict=False) if v.size >= 2]
    if len(usable) < 2:
        out["notes"].append("At least two groups with two or more values each are needed for a test.")
        return out
    if any(v.size < 3 for _n, v in usable):
        out["notes"].append("Some groups have fewer than 3 values: treat the p-values as a rough guide only.")
    if len(usable) > 12:
        out["notes"].append("More than 12 groups: pairwise comparisons were skipped.")
    flat = [n for n, v in usable if float(np.ptp(v)) == 0.0]
    if flat:
        out["notes"].append(f"Every value is identical within these groups: {', '.join(flat[:6])}.")
        all_same = min(v.min() for _n, v in usable) == max(v.max() for _n, v in usable)
        if all_same or (test == "parametric" and len(flat) == len(usable)):
            out["notes"].append("The test was skipped because the data have no variation within any group.")
            return out
    if test == "parametric":
        skewed = []
        for n, v in usable:
            if 3 <= v.size <= 5000 and np.ptp(v) > 0:
                try:
                    if st.shapiro(v).pvalue < 0.05:
                        skewed.append(n)
                except ValueError:
                    pass
        if skewed:
            out["notes"].append(f"Shapiro-Wilk suggests non-normal data in: {', '.join(skewed[:6])}. Consider the non-parametric test.")

    def pair(a, b) -> float:
        try:
            if test == "parametric":
                return float(st.ttest_ind(a, b, equal_var=False).pvalue)
            return float(st.mannwhitneyu(a, b, alternative="two-sided").pvalue)
        except ValueError:
            return float("nan")

    if len(usable) == 2:
        (na, a), (nb, b) = usable
        p = pair(a, b)
        out["test"] = "Welch's t-test" if test == "parametric" else "Mann-Whitney U test"
        comp = {"a": na, "b": nb, "p": p, "p_adj": p, "stars": stars(p)}
        if test == "parametric":
            pooled = math.sqrt(((a.size - 1) * np.var(a, ddof=1) + (b.size - 1) * np.var(b, ddof=1)) / max(1, a.size + b.size - 2))
            comp["cohen_d"] = float((np.mean(a) - np.mean(b)) / pooled) if pooled > 0 else float("nan")
        out["comparisons"].append(comp)
        return out

    arrays = [v for _n, v in usable]
    try:
        if test == "parametric":
            res = st.f_oneway(*arrays)
            out["omnibus"] = {"test": "one-way ANOVA", "statistic": float(res.statistic), "p": float(res.pvalue)}
        else:
            res = st.kruskal(*arrays)
            out["omnibus"] = {"test": "Kruskal-Wallis", "statistic": float(res.statistic), "p": float(res.pvalue)}
    except ValueError as exc:
        out["notes"].append(f"The overall test could not be run ({exc}).")
    if len(usable) > 12:
        out["test"] = out["omnibus"]["test"] if out["omnibus"] else ""
        return out
    pairs = [(i, j) for i in range(len(usable)) for j in range(i + 1, len(usable))]
    if test == "parametric":
        out["test"] = "one-way ANOVA with Tukey HSD"
        try:
            tk = st.tukey_hsd(*arrays)
            for i, j in pairs:
                p = float(tk.pvalue[i, j])
                out["comparisons"].append({"a": usable[i][0], "b": usable[j][0], "p": p, "p_adj": p, "stars": stars(p)})
        except (ValueError, AttributeError) as exc:
            out["notes"].append(f"Tukey HSD could not be run ({exc}).")
    else:
        out["test"] = "Kruskal-Wallis with Holm-corrected Mann-Whitney U tests"
        raw = [pair(usable[i][1], usable[j][1]) for i, j in pairs]
        adj = holm([1.0 if math.isnan(p) else p for p in raw])
        for (i, j), p, pa in zip(pairs, raw, adj, strict=False):
            out["comparisons"].append({"a": usable[i][0], "b": usable[j][0], "p": p, "p_adj": pa, "stars": stars(pa)})
    return out


def spread(values, kind: str | None) -> float:
    import numpy as np
    from scipy import stats as st

    n = values.size
    if not kind or n < 2:
        return 0.0
    sd = float(np.std(values, ddof=1))
    if kind == "sd":
        return sd
    sem = sd / math.sqrt(n)
    if kind == "sem":
        return sem
    return float(st.t.ppf(0.975, n - 1)) * sem


# ----------------------------------------------------------------------- aggregation
def _levels(column, limit: int, unit: str = "groups") -> list[str]:
    """Protect both renderers from clutter without silently dropping data."""
    labels = column.dropna().astype(str).unique().tolist()
    if not labels:
        raise PlotError(f"No nonempty {unit} to plot.")
    if len(labels) > limit:
        raise PlotError(f"This chart supports up to {limit} {unit}. Found {len(labels)}. Filter or aggregate the table first.")
    return labels


def _bar_series(df, spec: dict) -> tuple[Any, str, list[tuple[str, str, str | None]], list[str]]:
    """Resolve what the bars are: ``(table, x column, [(legend label, y column, group value)], categories)``."""
    x = spec["x"]
    ys = spec["y"]
    if x is None:
        df = df.assign(**{"": "all"})
        x = ""
    if spec["kind"] == "bar" and len(ys) > 1:
        series: list[tuple[str, str, str | None]] = [(y, y, None) for y in ys]
    elif spec["group"]:
        df = df.dropna(subset=[spec["group"]])
        gvals = _levels(df[spec["group"]], 8)
        series = [(g, ys[0], g) for g in gvals]
    else:
        series = [(ys[0], ys[0], None)]
    cats = _levels(df[x], 40, "categories")
    return df, x, series, cats


def _line_series(df, spec: dict) -> tuple[bool, list[str], list[dict]]:
    """Mean and spread per x for every line: ``(x is numeric, category order, [{name, x, mean, err}])``.

    With a text x axis every series is placed on the same category order, so a
    series that lacks one category leaves a gap instead of sliding sideways.
    """
    import numpy as np

    x, ys, group = spec["x"], spec["y"], spec["group"]
    numeric_x = is_number(df[x])
    order = [] if numeric_x else list(dict.fromkeys(df[x].dropna().astype(str)))
    if group:
        y = ys[0]
        table = df[[x, y, group]].dropna()
        grouped = table.groupby(table[group].astype(str), sort=False)
        if len(grouped) > MAX_LINE_GROUPS:
            raise PlotError(f"A line chart supports up to {MAX_LINE_GROUPS} groups. Choose fewer groups.")
        series = ((key, part, y) for key, part in grouped)
    else:
        series = ((y, df[[x, y]].dropna(), y) for y in ys)
    out: list[dict] = []
    for name, sub, y in series:
        keys = x if numeric_x else sub[x].astype(str)
        values = sub.groupby(keys, sort=numeric_x)[y]
        means = values.mean()
        errs = means * 0.0
        if spec["error"]:
            errs = values.std().fillna(0.0)
            if spec["error"] != "sd":
                n = values.count()
                errs /= np.sqrt(n)
                if spec["error"] == "ci95":
                    from scipy import stats as st

                    errs = errs * np.where(n > 1, st.t.ppf(0.975, n - 1), 0.0)
        if not numeric_x:
            means = means.reindex(order)
            errs = errs.reindex(order, fill_value=0.0)
        xs = means.index.to_numpy(dtype=float) if numeric_x else np.arange(len(order), dtype=float)
        out.append({"name": name, "x": xs, "mean": means.to_numpy(dtype=float), "err": errs.to_numpy(dtype=float)})
    if not any(np.isfinite(line["mean"]).any() for line in out):
        raise PlotError("No rows have both an X value and a numeric Y value for this line chart.")
    return numeric_x, order, out


def _pie_totals(df, spec: dict):
    x, ycol = spec["x"], spec["y"][0]
    sub = df[[x, ycol]].dropna()
    totals = sub.assign(**{x: sub[x].astype(str)}).groupby(x, sort=False)[ycol].sum()
    if (totals < 0).any():
        raise PlotError("Pie chart category totals cannot be negative.")
    totals = totals[totals > 0]
    if totals.empty:
        raise PlotError("A pie chart needs positive values.")
    if len(totals) > 10:
        top = totals.sort_values(ascending=False)
        totals = top.iloc[:9].copy()
        other = "other"
        while other in totals.index:
            other += " (combined)"
        totals.loc[other] = float(top.iloc[9:].sum())
    return totals


def chart_data(df, spec: dict, theme: str | None = None) -> dict | None:
    """The numbers behind a chart, for the kinds an office program can draw natively.

    Returns ``None`` for box, violin, histogram, heat map and volcano plots;
    exporters embed a picture for those. Values are plain floats (``None`` = no data).
    """
    import numpy as np

    spec = normalize_spec(spec, df)
    df, _filter_meta = apply_filters(df, spec)
    kind = spec["kind"]
    base = {"kind": kind, "title": spec["title"], "xlabel": spec["xlabel"], "ylabel": spec["ylabel"], "error": None, "logx": spec["logx"], "logy": spec["logy"], "spec": spec}

    def clean(v: float) -> float | None:
        return float(v) if math.isfinite(v) else None

    if kind == "bar":
        table, x, series, cats = _bar_series(df, spec)
        single = len(series) == 1
        rows = []
        any_err = False
        for lab, ycol, gval in series:
            sub = table if gval is None else table[table[spec["group"]].astype(str) == gval]
            lookup = dict(zip(*group_values(sub, x, ycol), strict=False))
            means, errs = [], []
            for cat in cats:
                v = lookup.get(cat)
                if v is None or not v.size:
                    means.append(None)
                    errs.append(0.0)
                    continue
                means.append(clean(float(np.mean(v))))
                errs.append(spread(v, spec["error"]))
            any_err = any_err or any(e > 0 for e in errs)
            rows.append({"name": lab, "values": means, "errors": errs})
        base.update(categories=cats, series=rows, colors=_colors(spec, theme, len(cats) if single else len(series)), vary=single, error=spec["error"] if any_err else None)
        base["xlabel"] = base["xlabel"] or x
        base["ylabel"] = base["ylabel"] or (spec["y"][0] if len(spec["y"]) == 1 else "")
        return base
    if kind == "line":
        numeric_x, order, lines = _line_series(df, spec)
        rows = []
        any_err = False
        for ln in lines:
            errs = [float(e) for e in ln["err"]]
            any_err = any_err or any(e > 0 for e in errs)
            if numeric_x:
                rows.append({"name": ln["name"], "x": [float(v) for v in ln["x"]], "values": [clean(float(v)) for v in ln["mean"]], "errors": errs})
            else:
                values: list[float | None] = [None] * len(order)
                errors = [0.0] * len(order)
                for xi, m, e in zip(ln["x"], ln["mean"], errs, strict=False):
                    values[int(xi)] = clean(float(m))
                    errors[int(xi)] = e
                rows.append({"name": ln["name"], "values": values, "errors": errors})
        base.update(categories=order, numeric_x=numeric_x, series=rows, colors=_colors(spec, theme, len(rows)), vary=False, error=spec["error"] if any_err else None)
        base["xlabel"] = base["xlabel"] or spec["x"]
        base["ylabel"] = base["ylabel"] or (spec["y"][0] if len(spec["y"]) == 1 else "")
        return base
    if kind == "scatter":
        x, ycol = spec["x"], spec["y"][0]
        sub = df[[c for c in (x, ycol, spec["group"]) if c]].dropna()
        if sub.empty:
            raise PlotError("A scatter plot needs at least one complete data point.")
        groups = _levels(sub[spec["group"]], 10) if spec["group"] else [None]
        rows = []
        for g in groups:
            part = sub if g is None else sub[sub[spec["group"]].astype(str) == g]
            rows.append({"name": g if g is not None else ycol, "x": [float(v) for v in part[x]], "values": [float(v) for v in part[ycol]], "errors": None})
        base.update(categories=[], numeric_x=True, series=rows, colors=_colors(spec, theme, len(rows)), vary=False, fit=bool(spec["fit"]) and len(rows) == 1 and not spec["logx"] and not spec["logy"])
        base["xlabel"] = base["xlabel"] or x
        base["ylabel"] = base["ylabel"] or ycol
        return base
    if kind == "pie":
        totals = _pie_totals(df, spec)
        base.update(categories=[str(k) for k in totals.index], series=[{"name": spec["y"][0], "values": [float(v) for v in totals.to_numpy(dtype=float)], "errors": None}], colors=_colors(spec, theme, len(totals)), vary=True)
        return base
    return None


# -------------------------------------------------------------------------- drawing
def _override_colors(spec: dict, colors: list[str]) -> list[str]:
    for i, color in enumerate(spec["colors"][:len(colors)]):
        if color is not None:
            colors[i] = color
    return colors


def _colors(spec: dict, theme: str | None, n: int) -> list[str]:
    dark = label_color(get_theme(theme)["bg"]) == "#ffffff"
    if spec["palette"] == "okabe":
        base = [*_OKABE[:-1], "#ffffff"] if dark else _OKABE
    elif spec["palette"] == "mono":
        base = ["#f9fafb", "#a0a9b8", "#ccd2dc", "#8994a6", "#e6eaf2", "#b0b9c7"] if dark else _MONO
    elif spec["palette"] == "viridis":
        from matplotlib import colormaps
        from matplotlib.colors import to_hex

        cm = colormaps["viridis"]
        start = 0.36 if dark else 0.08
        base = [to_hex(cm(start + (0.92 - start) * (i / max(1, n - 1)))) for i in range(max(1, n))]
    else:
        base = get_theme(theme)["strong"]
    return _override_colors(spec, [base[i % len(base)] for i in range(max(1, n))])


def series_dash(index: int, theme: str | None, palette: str, mode: str = "auto") -> str:
    """Use redundant encodings in monochrome and on a second palette cycle."""
    if mode == "solid":
        return "-"
    if mode == "contrast" or theme == "mono" or palette == "mono":
        return ("-", "--", "-.", ":")[index % 4]
    return "-" if index < 6 else "--"


def chart_grid(spec: dict, theme: dict) -> str | None:
    if spec["grid"] == "theme":
        return theme.get("grid")
    return None if spec["grid"] == "none" else spec["grid"]


def _style_axes(ax, theme: dict, spec: dict, fs: float) -> None:
    ink = theme["ink"]
    ax.set_facecolor(theme["bg"])
    grid = chart_grid(spec, theme)
    if grid and spec["kind"] not in ("pie", "heatmap"):
        ax.set_axisbelow(True)
        ax.grid(axis=grid, color=theme["muted"], alpha=0.24, linewidth=0.6)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_linewidth(1.0)
        ax.spines[side].set_color(ink)
    ax.tick_params(direction="out", length=4, width=1.0, colors=ink, labelsize=fs - 1)
    for label in (ax.xaxis.label, ax.yaxis.label):
        label.set(color=ink, size=fs)


def _jitter(n: int, width: float, seed: int):
    import numpy as np

    return (np.random.default_rng(seed).random(n) - 0.5) * width


def _brackets(ax, positions: dict[str, float], tops: dict[str, float], comparisons: list[dict], ink: str, fs: float, limit: int = 6) -> None:
    """Significance brackets above groups, shortest spans first, stacked without overlap."""
    shown = [c for c in comparisons if c["stars"] not in ("ns", "n/a")] if len(comparisons) > 1 else list(comparisons)
    shown = [c for c in shown if c["a"] in positions and c["b"] in positions]
    shown.sort(key=lambda c: (abs(positions[c["a"]] - positions[c["b"]]), c["p_adj"]))
    shown = shown[:limit]
    if not shown:
        return
    y0, y1 = ax.get_ylim()
    step = (y1 - y0) * 0.085
    levels: list[tuple[float, float, float]] = []
    top = y1
    for c in shown:
        a, b = sorted((positions[c["a"]], positions[c["b"]]))
        base = max(tops[n] for n, p in positions.items() if a - 1e-9 <= p <= b + 1e-9) + step * 0.5
        for la, lb, ly in levels:
            if not (b < la or a > lb) and base < ly + step:
                base = ly + step
        levels.append((a, b, base))
        ax.plot([a, a, b, b], [base, base + step * 0.25, base + step * 0.25, base], color=ink, linewidth=1.0, clip_on=False)
        ax.text((a + b) / 2, base + step * 0.28, c["stars"], ha="center", va="bottom", fontsize=fs if c["stars"] != "ns" else fs - 1, color=ink)
        top = max(top, base + step * 0.95)
    ax.set_ylim(y0, top)


def _draw(fig, ax, df, spec: dict, theme: str | None) -> dict:
    import numpy as np

    from . import plot_bio
    t = get_theme(theme)
    ink = t["ink"]
    kind = spec["kind"]
    info: dict[str, Any] = {}
    fs = spec["font_size"] or 10
    small = max(4, fs - 2)
    lw, ms = spec["line_width"], spec["marker_size"]
    contrast = spec["line_style"] == "contrast"
    _style_axes(ax, t, spec, fs)

    def series_colors(labels, defaults=None):
        colors = _colors(spec, theme, len(labels)) if defaults is None else _override_colors(spec, defaults)
        # Keep the colour editor in the exact order used by the renderer.
        info["series_styles"] = [{"label": str(name)[:120], "color": color} for name, color in zip(labels, colors, strict=False)]
        return colors

    xlabel, ylabel = spec["xlabel"], spec["ylabel"]

    if kind in ("bar", "box", "violin"):
        ys = spec["y"]
        df, x, series, cats = _bar_series(df, spec)
        k = len(series)
        single = k == 1
        colors = series_colors(cats if single else [row[0] for row in series])
        width = 0.72 / k
        positions: dict[str, float] = {}
        tops: dict[str, float] = {}
        for si, (lab, ycol, gval) in enumerate(series):
            sub = df if gval is None else df[df[spec["group"]].astype(str) == gval]
            names, values = group_values(sub, x, ycol)
            lookup = dict(zip(names, values, strict=False))
            needs_label = not single
            for ci, cat in enumerate(cats):
                v = lookup.get(cat, np.asarray([], dtype=float))
                pos = ci + (si - (k - 1) / 2) * width
                color = colors[ci] if single else colors[si]
                if not v.size:
                    continue
                if kind == "bar":
                    mean = float(np.mean(v))
                    err = spread(v, spec["error"])
                    hatch = ("", "//", "\\", "xx", "--", "||")[(ci if single else si) % 6] if contrast else None
                    ax.bar(pos, mean, width=width * 0.92, color=color, alpha=0.86, edgecolor=ink, hatch=hatch,
                           linewidth=lw or 0.8, label=lab if needs_label else None, zorder=2)
                    if err > 0:
                        ax.errorbar(pos, mean, yerr=err, color=ink, capsize=3, linewidth=lw or 1.0, zorder=4)
                    hi = mean + err
                elif kind == "box":
                    bp = ax.boxplot([v], positions=[pos], widths=width * 0.8, patch_artist=True, showfliers=False, zorder=2, manage_ticks=False)
                    for patch in bp["boxes"]:
                        patch.set(facecolor=color, alpha=0.55, edgecolor=ink, linewidth=lw or 1.0)
                    for part in ("whiskers", "caps", "medians"):
                        for line in bp[part]:
                            line.set(color=ink, linewidth=lw or 1.0)
                    if needs_label:
                        ax.bar(pos, 0, color=color, alpha=0.55, edgecolor=ink, label=lab)
                    hi = float(np.max(v))
                else:
                    if v.size >= 3 and np.ptp(v) > 0:
                        vp = ax.violinplot([v], positions=[pos], widths=width * 0.9, showextrema=False)
                        for body in vp["bodies"]:
                            body.set(facecolor=color, alpha=0.5, edgecolor=ink, linewidth=lw or 1.0)
                    ax.plot([pos - width * 0.18, pos + width * 0.18], [np.median(v)] * 2, color=ink, linewidth=lw or 1.6, zorder=4)
                    if needs_label:
                        ax.bar(pos, 0, color=color, alpha=0.5, edgecolor=ink, label=lab)
                    hi = float(np.max(v))
                needs_label = False
                if spec["points"] and v.size <= 60:
                    ax.scatter(pos + _jitter(v.size, width * 0.45, ci * 31 + si), v, s=ms**2 if ms else 13, color=ink if kind == "bar" else color, alpha=0.7, edgecolors=ink if kind != "bar" else "none", linewidths=0.4, zorder=5)
                    hi = max(hi, float(np.max(v)))
                if single:
                    positions[cat] = pos
                    tops[cat] = hi
        ax.set_xticks(range(len(cats)))
        long = max((len(c) for c in cats), default=0) > 8 or len(cats) > 8
        ax.set_xticklabels(cats, rotation=35 if long else 0, ha="right" if long else "center")
        ax.set_xlim(-0.6, len(cats) - 0.4)
        if kind == "bar" and not spec["logy"]:
            lo, hi = ax.get_ylim()
            if lo >= 0:
                ax.set_ylim(0, hi)
        ax.set_xlabel(xlabel or (x or ""))
        ax.set_ylabel(ylabel or (ys[0] if len(ys) == 1 else ""))
        if not single:
            ax.legend(frameon=False, fontsize=fs - 1)
        if spec["stats"] and single:
            names, values = group_values(df, x, ys[0])
            res = compare_groups(names, values, spec["test"])
            info["stats"] = res
            _brackets(ax, positions, tops, res["comparisons"], ink, fs)
        elif spec["stats"]:
            info["stats"] = {"notes": ["Statistical brackets are drawn for a single series only; remove the grouping to compare categories."], "groups": [], "comparisons": [], "omnibus": None, "test": ""}
        if kind == "bar" and spec["error"]:
            info["error"] = spec["error"]

    elif kind == "line":
        x, ys = spec["x"], spec["y"]
        numeric_x, order, lines = _line_series(df, spec)
        colors = series_colors([ln["name"] for ln in lines])
        for i, ln in enumerate(lines):
            xs, means, errs = ln["x"], ln["mean"], ln["err"]
            # Keep series distinguishable in print and when a palette cycles.
            marker = ("o", "s", "^", "D", "v", "P")[i % 6] if spec["points"] else None
            dash = series_dash(i, theme, spec["palette"], spec["line_style"])
            ax.plot(xs, means, marker=marker, linestyle=dash, markersize=ms or 4.5, linewidth=lw or t.get("edge", 1.8),
                    color=colors[i], label=ln["name"], zorder=3)
            if np.any(errs > 0):
                ax.fill_between(xs, means - errs, means + errs, color=colors[i], alpha=0.18, linewidth=0, zorder=2)
                info["error"] = spec["error"]
        if not numeric_x:
            ticks = np.linspace(0, len(order) - 1, min(len(order), 16), dtype=int)
            labels = [order[i] for i in ticks]
            rotate = len(labels) > 8 or any(len(label) > 8 for label in labels)
            ax.set_xticks(ticks)
            ax.set_xticklabels(labels, rotation=35 if rotate else 0, ha="right" if rotate else "center")
        ax.set_xlabel(xlabel or x)
        ax.set_ylabel(ylabel or (ys[0] if len(ys) == 1 else ""))
        if len(lines) > 1 or spec["group"]:
            ax.legend(frameon=False, fontsize=fs - 1, title=spec["group"], title_fontsize=fs)

    elif kind == "scatter":
        from scipy import stats as st

        x, ycol = spec["x"], spec["y"][0]
        sub = df[[c for c in (x, ycol, spec["group"]) if c]].dropna()
        if sub.empty:
            raise PlotError("A scatter plot needs at least one complete data point.")
        groups = _levels(sub[spec["group"]], 10) if spec["group"] else [None]
        colors = series_colors(groups if spec["group"] else [ycol])
        for i, g in enumerate(groups):
            part = sub if g is None else sub[sub[spec["group"]].astype(str) == g]
            marker = ("o", "s", "^", "D", "X", "P")[i % 6] if contrast else "o"
            ax.scatter(part[x], part[ycol], s=ms**2 if ms else 26, marker=marker, color=colors[i],
                       alpha=0.8, edgecolors=t["bg"], linewidths=0.5, label=g, zorder=3)
        visible = sub[sub[x] > 0] if spec["logx"] else sub
        visible = visible[visible[ycol] > 0] if spec["logy"] else visible
        if spec["fit"] and len(visible) >= 3 and visible[x].nunique() > 1:
            fit_x = np.log10(visible[x]) if spec["logx"] else visible[x]
            fit_y = np.log10(visible[ycol]) if spec["logy"] else visible[ycol]
            lr = st.linregress(fit_x.astype(float), fit_y.astype(float))
            xs = np.linspace(float(fit_x.min()), float(fit_x.max()), 60)
            line = lr.intercept + lr.slope * xs
            ax.plot(10**xs if spec["logx"] else xs, 10**line if spec["logy"] else line, color=ink, linewidth=lw or 1.4, linestyle="--", zorder=4)
            ptxt = "p < 0.0001" if lr.pvalue < 1e-4 else f"p = {lr.pvalue:.3g}"
            ax.text(0.03, 0.97, f"r = {lr.rvalue:.3f}, R² = {lr.rvalue**2:.3f}\n{ptxt}, n = {len(visible)}", transform=ax.transAxes, ha="left", va="top", fontsize=fs - 1, color=ink)
            info["fit"] = {"slope": float(lr.slope), "intercept": float(lr.intercept), "r": float(lr.rvalue), "r2": float(lr.rvalue**2), "p": float(lr.pvalue), "n": len(visible)}
        elif spec["fit"]:
            info.setdefault("notes", []).append("The fit needs at least three visible points and two distinct X values.")
        ax.set_xlabel(xlabel or x)
        ax.set_ylabel(ylabel or ycol)
        if spec["group"]:
            ax.legend(frameon=False, fontsize=fs - 1, title=spec["group"], title_fontsize=fs - 1)

    elif kind == "hist":
        x = spec["x"]
        sub = df[[c for c in (x, spec["group"]) if c]].dropna()
        groups = _levels(sub[spec["group"]], 6) if spec["group"] else [None]
        colors = series_colors(groups if spec["group"] else [x])
        allv = sub[x].to_numpy(dtype=float)
        if not allv.size:
            raise PlotError("No rows have a numeric value to include in the histogram.")
        bins = spec["bins"]
        if not bins:
            q25, q75 = np.percentile(allv, [25, 75])
            width = 2 * (float(q75) - float(q25)) / (allv.size ** (1 / 3))
            estimate = (float(allv.max()) - float(allv.min())) / width if width > 0 else 0.0
            bins = math.ceil(estimate) if 4 < estimate <= 60 else min(60, max(5, math.isqrt(allv.size)))
        edges_all = np.histogram_bin_edges(allv, bins=bins)
        for i, g in enumerate(groups):
            part = sub if g is None else sub[sub[spec["group"]].astype(str) == g]
            ax.hist(part[x].to_numpy(dtype=float), bins=edges_all, color=colors[i], alpha=0.8 if g is None else 0.55, edgecolor=t["bg"], linewidth=lw or 0.6, label=g, zorder=2)
        ax.set_xlabel(xlabel or x)
        ax.set_ylabel(ylabel or "Count")
        if spec["group"]:
            ax.legend(frameon=False, fontsize=fs - 1)

    elif kind == "heatmap":
        ys = spec["y"]
        sub = df[ys + ([spec["x"]] if spec["x"] else [])].dropna(subset=ys, how="all")
        if len(sub) > 200:
            raise PlotError(f"This chart supports up to 200 rows. Found {len(sub)}. Filter or aggregate the table first.")
        mat = sub[ys].to_numpy(dtype=float)
        if spec["zscore"]:
            mu = np.nanmean(mat, axis=1, keepdims=True)
            sd = np.nanstd(mat, axis=1, keepdims=True)
            mat = (mat - mu) / np.where(sd > 0, sd, 1.0)
        finite = mat[np.isfinite(mat)]
        diverging = finite.size > 0 and finite.min() < 0 < finite.max()
        vmax = float(np.nanmax(np.abs(finite))) if finite.size else 1.0
        cmap = spec["cmap"] if spec["cmap"] != "auto" else ("RdBu_r" if diverging else "viridis")
        im = ax.imshow(mat, aspect="auto", cmap=cmap, vmin=-vmax if diverging else None,
                       vmax=vmax if diverging else None, interpolation="nearest")
        ax.set_xticks(range(len(ys)))
        ax.set_xticklabels(ys, rotation=40, ha="right")
        rows = sub[spec["x"]].astype(str).tolist() if spec["x"] else [str(i + 1) for i in range(mat.shape[0])]
        if mat.shape[0] <= 45:
            ax.set_yticks(range(mat.shape[0]))
            ax.set_yticklabels(rows, fontsize=small if mat.shape[0] > 22 else fs - 1)
        else:
            ax.set_yticks([])
        for side in ("top", "right", "left", "bottom"):
            ax.spines[side].set_visible(False)
        ax.tick_params(length=0)
        if mat.shape[0] <= 12 and mat.shape[1] <= 12:
            from matplotlib.colors import to_hex

            for r in range(mat.shape[0]):
                for cidx in range(mat.shape[1]):
                    v = mat[r, cidx]
                    if np.isfinite(v):
                        cell = to_hex(im.cmap(im.norm(v)))
                        ax.text(cidx, r, f"{v:.2g}", ha="center", va="center", fontsize=small, color=label_color(cell))
        cbar = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.03)
        cbar.ax.tick_params(labelsize=small, length=2, colors=ink)
        cbar.outline.set_visible(False)
        if spec["zscore"]:
            cbar.set_label("row z-score", fontsize=fs - 1, color=ink)
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)

    elif kind == "pie":
        totals = _pie_totals(df, spec)
        colors = series_colors(totals.index)
        _, _, percentages = ax.pie(totals.to_numpy(dtype=float), labels=list(totals.index), colors=colors, autopct=lambda p: f"{p:.1f}%" if p >= 3 else "", startangle=90, counterclock=False, pctdistance=0.78, wedgeprops={"width": 0.45, "edgecolor": t["bg"], "linewidth": lw or 1.5}, textprops={"fontsize": fs - 1, "color": ink})
        for label, fill in zip(percentages, colors, strict=False):
            label.set_color(label_color(fill))
        ax.set_aspect("equal")

    elif kind == "volcano":
        x, pcol = spec["x"], spec["y"][0]
        cols = [x, pcol] + ([spec["label"]] if spec["label"] else [])
        sub = df[cols].dropna(subset=[x, pcol])
        p = sub[pcol].to_numpy(dtype=float)
        fc = sub[x].to_numpy(dtype=float)
        ok = (p > 0) & (p <= 1) & np.isfinite(fc)
        if not ok.any():
            raise PlotError("The p-value column has no values between 0 and 1.")
        dropped = int((~ok).sum())
        if dropped:
            info["dropped"] = dropped
        p, fc = p[ok], fc[ok]
        logp = -np.log10(p)
        sig = p < spec["p_threshold"]
        up = sig & (fc > 0) & (fc >= spec["fc_threshold"])
        down = sig & (fc < 0) & (fc <= -spec["fc_threshold"])
        ns = ~(up | down)
        c_up, c_down = ("#ff90ab", "#60d7f5") if label_color(t["bg"]) == "#ffffff" else ("#d1495b", "#2f6fb7")
        c_ns, c_down, c_up = series_colors(["n.s.", "down", "up"], ["#b8bec9", c_down, c_up])
        ax.scatter(fc[ns], logp[ns], s=ms**2 / 2 if ms else 9, color=c_ns, alpha=0.7, linewidths=0, zorder=2, label=f"n.s. ({int(ns.sum())})")
        ax.scatter(fc[down], logp[down], s=ms**2 if ms else 17, marker="v", color=c_down, alpha=0.85, linewidths=0, zorder=3, label=f"down ({int(down.sum())})")
        ax.scatter(fc[up], logp[up], s=ms**2 if ms else 17, marker="^", color=c_up, alpha=0.85, linewidths=0, zorder=3, label=f"up ({int(up.sum())})")
        ax.axhline(-math.log10(spec["p_threshold"]), color=ink, linewidth=lw or 0.8, linestyle=":", zorder=1)
        if spec["fc_threshold"] > 0:
            for v in (-spec["fc_threshold"], spec["fc_threshold"]):
                ax.axvline(v, color=ink, linewidth=lw or 0.8, linestyle=":", zorder=1)
        if spec["label"] and spec["top_labels"]:
            labels = sub[spec["label"]].astype(str).to_numpy()[ok]
            hits = np.nonzero(up | down)[0]
            for i in hits[np.argsort(-logp[hits])][: spec["top_labels"]]:
                ax.annotate(labels[i], (fc[i], logp[i]), xytext=(4, 3), textcoords="offset points", fontsize=small, color=ink)
        ax.set_xlabel(xlabel or x)
        ax.set_ylabel(ylabel or f"-log10({pcol})")
        ax.legend(frameon=False, fontsize=small, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.12))
        info["counts"] = {"up": int(up.sum()), "down": int(down.sum()), "not_significant": int(ns.sum())}
    else:
        plot_bio.draw(ax, df, spec, t, series_colors, info)

    if spec["logx"] and kind in ("scatter", "line", "hist"):
        ax.set_xscale("log")
        _log_warning(info, df, [x] if x else [], "x")
    if spec["logy"] and kind in ("scatter", "line", "bar", "box", "violin", "hist", "dose"):
        ax.set_yscale("log")
        _log_warning(info, df, list(spec["y"]), "y")
    legend = ax.get_legend()
    if legend is not None:
        for label in [legend.get_title(), *legend.get_texts()]:
            label.set_color(ink)
    if spec["title"]:
        title = ax.set_title(spec["title"], fontsize=fs + 2, color=ink, loc="left" if t.get("left") else "center",
                             pad=22 if kind == "volcano" else 10, fontweight="bold")
        if "font" in t:
            title.set_family(["DejaVu Serif", *title.get_family()])
    return info


def _log_warning(info: dict, df, columns: list[str], axis: str) -> None:
    """A log axis cannot show zero or a negative number, and silently drops it.

    A bar that disappears is worse than an ugly chart, so say so.
    """
    import pandas as pd

    bad = 0
    for c in columns:
        if c and c in df.columns and is_number(df[c]):
            values = pd.to_numeric(df[c], errors="coerce")
            bad += int((values <= 0).sum())
    if bad:
        info.setdefault("notes", []).append(
            f"{bad} value(s) are zero or negative and cannot be drawn on a log {axis} axis; they are missing from the chart"
        )


def render_plot(df, spec: dict, theme: str | None = None, fmt: str = "svg", dpi: int = 300) -> tuple[bytes, dict]:
    """Draw the chart. Returns ``(image bytes, info)`` where info carries statistics and notes."""
    spec = normalize_spec(spec, df)
    filtered_df, filter_meta = apply_filters(df, spec)
    if fmt not in ("svg", "png", "pdf"):
        raise PlotError("Charts can be saved as svg, png or pdf.")
    if fmt == "png":
        if not math.isfinite(dpi) or not 1 <= dpi <= 1200:
            raise PlotError("Chart PNG resolution must be between 1 and 1200 DPI.")
        width, height = (spec[key] * dpi for key in ("width", "height"))
        if width * height > MAX_PNG_PIXELS or max(width, height) > 16000:
            raise PlotError("The chart would exceed 80 megapixels or 16000 pixels on one side. Reduce the DPI or chart dimensions.")
    with _LOCK:
        _setup()
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure

        fig = Figure(figsize=(spec["width"], spec["height"]), dpi=100, facecolor=get_theme(theme)["bg"])
        FigureCanvasAgg(fig)
        ax = fig.add_subplot(111)
        try:
            info = _draw(fig, ax, filtered_df, spec, theme)
            fig.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format=fmt, dpi=dpi if fmt == "png" else 100, facecolor=fig.get_facecolor(), metadata={"Date": None} if fmt == "svg" else None)
        except PlotError:
            raise
        except Exception as exc:
            raise PlotError(f"The chart could not be drawn ({type(exc).__name__}: {str(exc)[:160]}).") from exc
    info["filter"] = filter_meta
    if filter_meta["active"]:
        info.setdefault("notes", []).append(
            f"Filtered to {filter_meta['kept_rows']:,} of {filter_meta['total_rows']:,} rows ({'; '.join(filter_meta['rules'])})."
        )
    for name in spec.get("unknown") or []:
        info.setdefault("notes", []).append(
            f"There is no column called '{name}' in this table, so the chart was drawn with another one; the columns are: {', '.join(str(c) for c in df.columns)}"
        )
    info["spec"] = spec
    return buf.getvalue(), info


def caption(info: dict, lang: str = "en") -> str:
    """A methods sentence describing the statistics actually computed, ready for a figure legend."""
    from . import plot_bio
    spec = info.get("spec") or {}
    parts: list[str] = []
    err = {"sd": "SD", "sem": "SEM", "ci95": "95% CI"}.get(info.get("error") or "")
    axes = ", ".join(axis for axis in ("x", "y") if spec.get(f"log{axis}"))
    flt = info.get("filter") or {}
    if lang == "zh":
        if flt.get("active"):
            parts.append(f"已筛选保留 {flt['kept_rows']:,} / {flt['total_rows']:,} 行（{'；'.join(flt['rules'])}）。")
        if err:
            parts.append(f"数据以均值 ± {err} 表示。")
        st = info.get("stats") or {}
        if st.get("test"):
            ns = "、".join(f"{g['name']} n = {g['n']}" for g in st.get("groups", []))
            parts.append(f"统计检验：{st['test']}（{ns}）。")
            om = st.get("omnibus")
            if om:
                parts.append(f"整体检验 {om['test']}：p = {om['p']:.3g}。")
            parts.append("ns 不显著，* p < 0.05，** p < 0.01，*** p < 0.001，**** p < 0.0001。")
        if info.get("fit"):
            f = info["fit"]
            scale = f"（log₁₀ 转换：{axes}）" if axes else ""
            parts.append(f"线性回归{scale}：r = {f['r']:.3f}，R² = {f['r2']:.3f}，p = {f['p']:.3g}，n = {f['n']}。")
        if info.get("counts") is not None and spec.get("kind") == "volcano":
            parts.append(f"阈值：|log2FC| ≥ {spec['fc_threshold']:g} 且 p < {spec['p_threshold']:g}。")
    else:
        if flt.get("active"):
            parts.append(f"Filtered to {flt['kept_rows']:,} of {flt['total_rows']:,} rows ({'; '.join(flt['rules'])}).")
        if err:
            parts.append(f"Data are shown as mean ± {err}.")
        st = info.get("stats") or {}
        if st.get("test"):
            ns = ", ".join(f"{g['name']} n = {g['n']}" for g in st.get("groups", []))
            parts.append(f"Statistics: {st['test']} ({ns}).")
            om = st.get("omnibus")
            if om:
                parts.append(f"Overall {om['test']}: p = {om['p']:.3g}.")
            parts.append("ns, not significant; * p < 0.05; ** p < 0.01; *** p < 0.001; **** p < 0.0001.")
        if info.get("fit"):
            f = info["fit"]
            scale = f" (log₁₀-transformed {axes})" if axes else ""
            parts.append(f"Linear regression{scale}: r = {f['r']:.3f}, R² = {f['r2']:.3f}, p = {f['p']:.3g}, n = {f['n']}.")
        if info.get("counts") is not None and spec.get("kind") == "volcano":
            parts.append(f"Thresholds: |log2FC| ≥ {spec['fc_threshold']:g} and p < {spec['p_threshold']:g}.")
    return " ".join(parts + plot_bio.caption(info, lang))
