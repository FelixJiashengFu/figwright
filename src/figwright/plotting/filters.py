"""Row filters for charts: reading a rule, checking it against the table, applying it.

A filter is plain data (``{"column": ..., "op": "in", "values": [...]}``), like
the rest of a chart description, so nothing a model or a file writes is executed.
"""

from __future__ import annotations

import math
import re
from typing import Any

from ..table_shared import format_value

FILTER_OPS = ("in", "not_in", "range", "top_n")
MAX_FILTERS = 20
MAX_ROWS = 200_000


class PlotError(ValueError):
    """The table or the spec cannot be plotted; the message is for the user."""


def is_number(series) -> bool:
    import pandas as pd

    return bool(pd.api.types.is_numeric_dtype(series)) and not bool(pd.api.types.is_bool_dtype(series))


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
            entry["values"] = list(dict.fromkeys(format_value(v, num) for v in raw_vals))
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


def normalize_filters(raw_filters: Any, col, numeric: list[str], columns: list) -> list[dict]:
    """Check filter rules against a table. ``col`` finds the column a name stands for, or None."""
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

    def known(name: Any) -> str:
        found = col(name)
        if found is None:
            # A rule that is passed over leaves rows in the chart that the user believes are gone.
            listed = ", ".join(str(c) for c in columns[:30]) + (", ..." if len(columns) > 30 else "")
            raise PlotError(f"A filter uses the column '{str(name)[:60]}', which is not in this table. Choose another column or remove the filter; the columns are: {listed}")
        return found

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
            cname = known(raw_col)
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
            cname = known(raw_col)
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
            cname = known(raw_col) if raw_col not in (None, "") else None
            raw_by = item.get("by")
            by_name = known(raw_by) if raw_by not in (None, "") else None
            if by_name is not None and by_name not in numeric:
                raise PlotError(f"Filter 'top_n' sort column '{by_name}' must be numeric.")
            out.append({"op": "top_n", "n": n_val, "column": cname, "by": by_name})
    return out


def describe_filter(rule: dict, lang: str = "en") -> str:
    """A rule in words, for the note under the chart (English) and the caption (either language)."""
    op, zh = rule["op"], lang == "zh"
    if op in ("in", "not_in"):
        vals = rule["values"]
        if zh:
            return f"{rule['column']} {'为' if op == 'in' else '不为'} {'、'.join(vals[:5])}" + (f" 等 {len(vals)} 项" if len(vals) > 5 else "")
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
    if zh:
        return (f"按 {by} 取" if by else "") + (f"前 {n} 个 {cname}" if cname else f"前 {n} 行")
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
    rules = [describe_filter(rule) for rule in filters]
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
                formatted = series.where(~present, series.map(lambda v: format_value(v, True) if pd.notna(v) else ""))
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
                labels = sub.loc[present, cname].map(lambda v, _n=num_col: format_value(v, _n))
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
                    all_labels = sub[cname].map(lambda v, _n=num_col: format_value(v, _n) if pd.notna(v) else "")
                    sub = sub[present & all_labels.isin(keep_cats)]
                else:
                    sub = sub.iloc[0:0]
        if sub.empty:
            raise PlotError(f"No rows match the active filters ({'; '.join(rules)}). Adjust or clear the filters.")

    return sub.reset_index(drop=True), {"total_rows": total, "kept_rows": len(sub), "rules": rules, "active": True}

__all__ = [
    "FILTER_OPS",
    "MAX_FILTERS",
    "MAX_ROWS",
    "PlotError",
    "apply_filters",
    "describe_filter",
    "filter_options",
    "format_value",
    "is_number",
    "normalize_filters",
    "parse_filter_expr",
]
