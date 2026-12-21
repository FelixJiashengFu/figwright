"""Shared constants, errors, and palette helpers for data plots."""

from __future__ import annotations

from ..themes import get_theme, label_color

KINDS = ("bar", "line", "scatter", "box", "violin", "hist", "heatmap", "pie", "volcano")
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

_OKABE = ["#0072b2", "#e69f00", "#009e73", "#cc79a7", "#56b4e9", "#d55e00", "#f0e442", "#000000"]
_MONO = ["#1f2937", "#6b7280", "#9ca3af", "#374151", "#d1d5db", "#111827"]


class PlotError(ValueError):
    """The table or the spec cannot be plotted; the message is for the user."""


def _override_colors(spec: dict, colors: list[str]) -> list[str]:
    for i, color in enumerate(spec["colors"][: len(colors)]):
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
