"""Declarative chart spec validation and default resolution."""

from __future__ import annotations

import math
import re
from typing import Any

from ..plot_filters import PlotError, is_number, normalize_filters
from ..table_numbers import text_notes
from .common import ERRORS, KINDS, MAX_COLS, PALETTES


def normalize_spec(spec: Any, df, notes: list[str] | None = None) -> dict:
    """Validate a spec against the table and fill in defaults. ``notes`` collects why a column that was named is not used."""
    from .. import plot_bio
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
    if notes is not None and kind not in plot_bio.KINDS:
        named = {"scatter": [x, *ys], "volcano": [x, *ys], "hist": [x, *ys[:1]]}.get(kind, ys)
        if kind != "hist" or not set(named) & set(numeric):  # a histogram takes the one that holds numbers
            notes.extend(text_notes(df, [c for c in dict.fromkeys(named) if c in text]))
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
    filters = normalize_filters(spec.get("filters"), col, numeric, cols)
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
