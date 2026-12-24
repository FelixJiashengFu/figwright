"""Matplotlib rendering for data plots."""

from __future__ import annotations

import io
import math
import re
import sys
import threading
from typing import Any

from ..fonts import CHINESE, thicken_chinese
from ..plot_filters import PlotError, apply_filters, is_number
from ..plot_notes import table_notes
from ..themes import get_theme, label_color
from .common import MAX_PNG_PIXELS, _colors, _override_colors, chart_grid, series_dash
from .spec import normalize_spec
from .stats import _bar_series, _levels, _line_series, _pie_totals, compare_groups, group_values, spread

_LOCK = threading.Lock()
_READY = False
_FONTS = ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans", *CHINESE]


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

    from .. import plot_bio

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
        most = 0  # the rows behind one bar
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
                    most = max(most, v.size)
                    hatch = ("", "//", "\\", "xx", "--", "||")[(ci if single else si) % 6] if contrast else None
                    ax.bar(pos, mean, width=width * 0.92, color=color, alpha=0.86, edgecolor=ink, hatch=hatch,
                           linewidth=lw or 0.8, label=lab if needs_label else None, zorder=2)
                    if err > 0:
                        ax.errorbar(pos, mean, yerr=err, color=ink, capsize=3, linewidth=lw or 1.0, zorder=4)
                        info["error"] = spec["error"]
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
            info["stats"] = {"notes": ["Statistical brackets are drawn for a single series only; choose one Y column and no group to compare the categories."], "groups": [], "comparisons": [], "omnibus": None, "test": ""}
        if kind == "bar" and most == 1 and spec["error"] in ("sd", "ci95"):  # SEM is there without being asked for
            info.setdefault("notes", []).append("No error bars, because each bar is a single value.")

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
        chinese = any(re.search("[\u3400-\u9fff]", text) for text in [t for t in (spec["title"], xlabel) if t] or [x])
        ax.set_ylabel(ylabel or ("频数" if chinese else "Count"))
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
        info["slices"] = {"of": spec["y"][0], "by": spec["x"], "combined": totals.attrs["combined"], "other": str(totals.index[-1])}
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
            info.setdefault("notes", []).append(f"Rows left out of the volcano plot: {dropped}. Each needs a p-value above 0 and at most 1, and a finite fold change.")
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
    unused: list[str] = []
    spec = normalize_spec(spec, df, unused)
    filtered_df, filter_meta = apply_filters(df, spec)
    fmt = {"tif": "tiff"}.get(fmt, fmt)
    if fmt not in ("svg", "png", "tiff", "pdf"):
        raise PlotError("Charts can be saved as svg, png, tiff or pdf.")
    bitmap = fmt in ("png", "tiff")
    if bitmap:
        if not math.isfinite(dpi) or not 1 <= dpi <= 1200:
            raise PlotError("The chart resolution must be between 1 and 1200 DPI.")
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
            if left := table_notes(filtered_df, spec):
                info.setdefault("notes", []).extend(left)
            fig.tight_layout()
            if fmt != "svg":
                pkg = sys.modules.get("figwright.plot")
                thicken = getattr(pkg, "thicken_chinese", thicken_chinese) if pkg is not None else thicken_chinese
                thicken(fig)
            buf = io.BytesIO()
            options: dict = {"metadata": {"Date": None}} if fmt == "svg" else {"pil_kwargs": {"compress_level": 1}} if bitmap else {}
            fig.savefig(buf, format="png" if bitmap else fmt, dpi=dpi if bitmap else 100, facecolor=fig.get_facecolor(), **options)
        except PlotError:
            raise
        except Exception as exc:
            raise PlotError(f"The chart could not be drawn ({type(exc).__name__}: {str(exc)[:160]}).") from exc
    info["filter"] = filter_meta
    if filter_meta["kept_rows"] < filter_meta["total_rows"]:
        info.setdefault("notes", []).append(
            f"Filtered to {filter_meta['kept_rows']:,} of {filter_meta['total_rows']:,} rows ({'; '.join(filter_meta['rules'])})."
        )
    if unused:
        info.setdefault("notes", []).extend(unused)
    for name in spec.get("unknown") or []:
        info.setdefault("notes", []).append(
            f"There is no column called '{name}' in this table, so the chart was drawn without it or with another one; the columns are: {', '.join(str(c) for c in df.columns)}"
        )
    info["spec"] = spec
    if bitmap:
        from PIL import Image

        from ..export_share import flatten, write_bitmap

        with Image.open(buf) as drawn:
            return write_bitmap(flatten(drawn), fmt, dpi), info
    return buf.getvalue(), info
