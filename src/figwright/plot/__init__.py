"""Data plots: a table and a declarative spec in, a publication-style chart out.

The spec is plain data (chart kind, which columns go where, a few options). A
model may write the spec, but no model-written code is ever executed: the
drawing is done by the fixed routines in this package with Matplotlib.

Statistics follow common practice for small-sample lab data: Welch's t-test or
Mann-Whitney U for two groups, one-way ANOVA with Tukey HSD or Kruskal-Wallis
with Holm-corrected Mann-Whitney tests for more, and every data point is drawn
whenever the groups are small enough to show them.
"""

from __future__ import annotations

from .caption import caption
from .common import (
    ERRORS,
    FILTER_OPS,
    KINDS,
    MAX_BYTES,
    MAX_COLS,
    MAX_FILTERS,
    MAX_LINE_GROUPS,
    MAX_PNG_PIXELS,
    MAX_ROWS,
    MAX_UNZIPPED_BYTES,
    MAX_ZIP_ENTRIES,
    PALETTES,
    PlotError,
    chart_grid,
    series_dash,
)
from .data import (
    decode_text,
    describe,
    filter_options,
    is_number,
    load_table,
    parse_text_table,
    sheet_names,
    table_csv,
)
from .filters import apply_filters, parse_filter_expr
from .render import render_plot
from .spec import normalize_spec
from .stats import chart_data, compare_groups, group_values, holm, spread, stars

__all__ = [
    "ERRORS",
    "FILTER_OPS",
    "KINDS",
    "MAX_BYTES",
    "MAX_COLS",
    "MAX_FILTERS",
    "MAX_LINE_GROUPS",
    "MAX_PNG_PIXELS",
    "MAX_ROWS",
    "MAX_UNZIPPED_BYTES",
    "MAX_ZIP_ENTRIES",
    "PALETTES",
    "PlotError",
    "apply_filters",
    "caption",
    "chart_data",
    "chart_grid",
    "compare_groups",
    "decode_text",
    "describe",
    "filter_options",
    "group_values",
    "holm",
    "is_number",
    "load_table",
    "normalize_spec",
    "parse_filter_expr",
    "parse_text_table",
    "render_plot",
    "series_dash",
    "sheet_names",
    "spread",
    "stars",
    "table_csv",
]
