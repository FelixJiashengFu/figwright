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

from ..fonts import thicken_chinese
from ..plot_filters import (
    FILTER_OPS,
    MAX_FILTERS,
    MAX_ROWS,
    PlotError,
    apply_filters,
    describe_filter,
    filter_options,
    is_number,
    normalize_filters,
    parse_filter_expr,
)
from .caption import TESTS_ZH, caption
from .common import (
    ERRORS,
    KINDS,
    MAX_BYTES,
    MAX_COLS,
    MAX_LINE_GROUPS,
    MAX_PNG_PIXELS,
    MAX_UNZIPPED_BYTES,
    MAX_ZIP_ENTRIES,
    PALETTES,
    chart_grid,
    series_dash,
)
from .data import (
    decode_text,
    describe,
    load_table,
    parse_text_table,
    read_table,
    sheet_names,
    short_number,
    table_csv,
)
from .render import _jitter, render_plot
from .spec import normalize_spec
from .stats import _levels, chart_data, compare_groups, group_values, holm, spread, stars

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
    "TESTS_ZH",
    "PlotError",
    "_jitter",
    "_levels",
    "apply_filters",
    "caption",
    "chart_data",
    "chart_grid",
    "compare_groups",
    "decode_text",
    "describe",
    "describe_filter",
    "filter_options",
    "group_values",
    "holm",
    "is_number",
    "load_table",
    "normalize_filters",
    "normalize_spec",
    "parse_filter_expr",
    "parse_text_table",
    "read_table",
    "render_plot",
    "series_dash",
    "sheet_names",
    "short_number",
    "spread",
    "stars",
    "table_csv",
    "thicken_chinese",
]
