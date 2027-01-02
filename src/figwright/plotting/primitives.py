"""Leaf plotting primitives shared by ``figwright.plotting`` modules."""

from __future__ import annotations

import math

from .filters import PlotError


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


def levels(column, limit: int, unit: str = "groups") -> list[str]:
    """Protect both renderers from clutter without silently dropping data."""
    labels = column.dropna().astype(str).unique().tolist()
    if not labels:
        raise PlotError(f"No nonempty {unit} to plot.")
    if len(labels) > limit:
        raise PlotError(f"This chart supports up to {limit} {unit}. Found {len(labels)}. Filter or aggregate the table first.")
    return labels


def series_dash(index: int, theme: str | None, palette: str, mode: str = "auto") -> str:
    """Use redundant encodings in monochrome and on a second palette cycle."""
    if mode == "solid":
        return "-"
    if mode == "contrast" or theme == "mono" or palette == "mono":
        return ("-", "--", "-.", ":")[index % 4]
    return "-" if index < 6 else "--"


def jitter(n: int, width: float, seed: int):
    import numpy as np

    return (np.random.default_rng(seed).random(n) - 0.5) * width


__all__ = [
    "jitter",
    "levels",
    "series_dash",
    "spread",
]
