"""Small-multiples faceting layout, shared scaling, and multi-panel rendering."""

from __future__ import annotations

import math
from typing import Any

FACET_KINDS = ("bar", "box", "violin", "line", "scatter", "hist")
FACET_SCALES = ("fixed", "free_y", "free")
MAX_FACET_PANELS = 16


def facet_plan(df, spec: dict[str, Any], error_cls) -> dict[str, Any]:
    """Compute grid geometry and panel definitions for facet_col / facet_row."""
    fcol = spec.get("facet_col")
    frow = spec.get("facet_row")
    wrap = int(spec.get("facet_wrap") or 3)

    if fcol and frow:
        rvals = df[frow].dropna().astype(str).unique().tolist()
        cvals = df[fcol].dropna().astype(str).unique().tolist()
        if not rvals or not cvals:
            raise error_cls("No nonempty facet values to plot.")
        total = len(rvals) * len(cvals)
        if total > MAX_FACET_PANELS:
            raise error_cls(
                f"Faceting supports up to {MAX_FACET_PANELS} panels. Found {total} panels ({len(rvals)} x {len(cvals)}). "
                "Use the Filter panel to narrow the facet values first."
            )
        panels = []
        for r, rv in enumerate(rvals):
            for c, cv in enumerate(cvals):
                mask = (df[frow].astype(str) == rv) & (df[fcol].astype(str) == cv)
                panels.append({"row": r, "col": c, "label": f"{rv} · {cv}", "facet_row": rv, "facet_col": cv, "mask": mask})
        return {"nrows": len(rvals), "ncols": len(cvals), "panels": panels}

    if fcol:
        cvals = df[fcol].dropna().astype(str).unique().tolist()
        if not cvals:
            raise error_cls("No nonempty facet values to plot.")
        if len(cvals) > MAX_FACET_PANELS:
            raise error_cls(
                f"Faceting supports up to {MAX_FACET_PANELS} panels. Found {len(cvals)} values in '{fcol}'. "
                "Use the Filter panel to narrow the facet values first."
            )
        ncols = min(len(cvals), max(1, wrap))
        nrows = math.ceil(len(cvals) / ncols)
        panels = []
        for idx, cv in enumerate(cvals):
            mask = df[fcol].astype(str) == cv
            panels.append({"row": idx // ncols, "col": idx % ncols, "label": cv, "facet_col": cv, "mask": mask})
        return {"nrows": nrows, "ncols": ncols, "panels": panels}

    rvals = df[frow].dropna().astype(str).unique().tolist()
    if not rvals:
        raise error_cls("No nonempty facet values to plot.")
    if len(rvals) > MAX_FACET_PANELS:
        raise error_cls(
            f"Faceting supports up to {MAX_FACET_PANELS} panels. Found {len(rvals)} values in '{frow}'. "
            "Use the Filter panel to narrow the facet values first."
        )
    panels = []
    for r, rv in enumerate(rvals):
        mask = df[frow].astype(str) == rv
        panels.append({"row": r, "col": 0, "label": rv, "facet_row": rv, "mask": mask})
    return {"nrows": len(rvals), "ncols": 1, "panels": panels}


def facet_figsize(spec: dict[str, Any], nrows: int, ncols: int, bitmap: bool, dpi: int, max_pixels: int) -> tuple[float, float]:
    """Scale figure height automatically for multi-row facets within PNG pixel limits."""
    width = float(spec["width"])
    base_height = float(spec["height"])
    height = base_height * (1.0 + 0.65 * (nrows - 1)) if nrows > 1 else base_height
    if bitmap and dpi > 0:
        max_h_side = 16000.0 / dpi
        max_h_area = max_pixels / (width * dpi * dpi) if width > 0 else max_h_side
        height = min(height, max_h_side, max_h_area)
        height = max(height, min(base_height, max_h_side, max_h_area))
    return width, height


def shared_context(df, spec: dict[str, Any], theme: str | None, *, helpers: dict[str, Any]) -> dict[str, Any]:
    """Precompute global category order, series levels, colors, and histogram bins."""
    import numpy as np

    kind = spec["kind"]
    colors_fn = helpers["colors"]
    levels_fn = helpers["levels"]
    is_number_fn = helpers["is_number"]
    ctx: dict[str, Any] = {"is_facet": True}

    if kind in ("bar", "box", "violin"):
        _table, _x, series, cats = helpers["bar_series"](df, spec)
        single = len(series) == 1
        labels = cats if single else [row[0] for row in series]
        cols = colors_fn(spec, theme, len(labels))
        ctx.update(
            cats=cats,
            series=series,
            colors=cols,
            series_styles=[{"label": str(name)[:120], "color": color} for name, color in zip(labels, cols, strict=False)],
        )
    elif kind == "line":
        numeric_x, order, lines = helpers["line_series"](df, spec)
        labels = [ln["name"] for ln in lines]
        cols = colors_fn(spec, theme, len(labels))
        ctx.update(
            numeric_x=numeric_x,
            order=order,
            series_names=labels,
            colors=cols,
            series_styles=[{"label": str(name)[:120], "color": color} for name, color in zip(labels, cols, strict=False)],
        )
    elif kind == "scatter":
        x, ycol = spec["x"], spec["y"][0]
        sub = df[[c for c in (x, ycol, spec["group"]) if c]].dropna()
        groups = levels_fn(sub[spec["group"]], 10) if spec["group"] and not sub.empty else [None]
        labels = groups if spec["group"] else [ycol]
        cols = colors_fn(spec, theme, len(labels))
        ctx.update(
            groups=groups,
            colors=cols,
            series_styles=[{"label": str(name)[:120], "color": color} for name, color in zip(labels, cols, strict=False)],
        )
    elif kind == "hist":
        x = spec["x"]
        sub = df[[c for c in (x, spec["group"]) if c]].dropna()
        groups = levels_fn(sub[spec["group"]], 6) if spec["group"] and not sub.empty else [None]
        labels = groups if spec["group"] else [x]
        cols = colors_fn(spec, theme, len(labels))
        allv = sub[x].to_numpy(dtype=float) if is_number_fn(df[x]) else np.asarray([], dtype=float)
        edges = None
        if allv.size and spec.get("facet_scales") != "free":
            bins = spec["bins"]
            if not bins:
                q25, q75 = np.percentile(allv, [25, 75])
                bw = 2 * (float(q75) - float(q25)) / (allv.size ** (1 / 3))
                est = (float(allv.max()) - float(allv.min())) / bw if bw > 0 else 0.0
                bins = math.ceil(est) if 4 < est <= 60 else min(60, max(5, math.isqrt(allv.size)))
            edges = np.histogram_bin_edges(allv, bins=bins)
        ctx.update(
            groups=groups,
            colors=cols,
            edges=edges,
            series_styles=[{"label": str(name)[:120], "color": color} for name, color in zip(labels, cols, strict=False)],
        )
    return ctx


def render_faceted(
    fig,
    df,
    spec: dict[str, Any],
    theme: str | None,
    plan: dict[str, Any],
    shared: dict[str, Any],
    *,
    draw_fn,
    style_axes_fn,
    theme_dict: dict[str, Any],
) -> dict[str, Any]:
    """Render all facet panels onto fig and aggregate per-panel metadata and statistics."""
    nrows, ncols, panels = plan["nrows"], plan["ncols"], plan["panels"]
    scales = spec.get("facet_scales") or "fixed"
    fs = spec["font_size"] or 10
    ink = theme_dict["ink"]

    axes_grid = [[fig.add_subplot(nrows, ncols, r * ncols + c + 1) for c in range(ncols)] for r in range(nrows)]
    used_cells: set[tuple[int, int]] = set()
    drawn_axes = []
    facets_out: list[dict[str, Any]] = []
    notes: list[str] = []
    xlabel_text = ""
    ylabel_text = ""
    legend_handles: dict[str, Any] = {}
    error_used = None

    for panel in panels:
        r, c = panel["row"], panel["col"]
        used_cells.add((r, c))
        ax = axes_grid[r][c]
        panel_df = df[panel["mask"]]
        entry: dict[str, Any] = {"label": panel["label"], "n": len(panel_df)}
        if "facet_col" in panel:
            entry["facet_col"] = panel["facet_col"]
        if "facet_row" in panel:
            entry["facet_row"] = panel["facet_row"]

        if panel_df.empty:
            style_axes_fn(ax, theme_dict, spec, fs)
            ax.set_title(panel["label"], fontsize=fs, fontweight="bold", color=ink, pad=6)
            ax.text(0.5, 0.5, "No data", transform=ax.transAxes, ha="center", va="center", fontsize=max(7, fs - 1), color=theme_dict["muted"])
            facets_out.append(entry)
            continue

        panel_info = draw_fn(fig, ax, panel_df, spec, theme, shared=shared)
        drawn_axes.append((r, c, ax))
        if not xlabel_text:
            xlabel_text = ax.get_xlabel()
        if not ylabel_text:
            ylabel_text = ax.get_ylabel()
        ax.set_xlabel("")
        ax.set_ylabel("")
        ax.set_title(panel["label"], fontsize=fs, fontweight="bold", color=ink, pad=6)

        handles, labels = ax.get_legend_handles_labels()
        for h, lab in zip(handles, labels, strict=False):
            if lab and lab not in legend_handles:
                legend_handles[lab] = h

        if panel_info.get("stats"):
            entry["stats"] = panel_info["stats"]
        if panel_info.get("fit"):
            entry["fit"] = panel_info["fit"]
        if panel_info.get("fits"):
            entry["fits"] = panel_info["fits"]
        if panel_info.get("error"):
            error_used = panel_info["error"]
        for note in panel_info.get("notes") or []:
            if note not in notes:
                notes.append(note)
        facets_out.append(entry)

    for r in range(nrows):
        for c in range(ncols):
            if (r, c) not in used_cells:
                axes_grid[r][c].set_visible(False)

    if drawn_axes:
        if scales in ("fixed", "free_y"):
            x0 = min(ax.get_xlim()[0] for _, _, ax in drawn_axes)
            x1 = max(ax.get_xlim()[1] for _, _, ax in drawn_axes)
            for _, _, ax in drawn_axes:
                ax.set_xlim(x0, x1)
        if scales == "fixed":
            y0 = min(ax.get_ylim()[0] for _, _, ax in drawn_axes)
            y1 = max(ax.get_ylim()[1] for _, _, ax in drawn_axes)
            for _, _, ax in drawn_axes:
                ax.set_ylim(y0, y1)

        # Hide redundant inner tick labels when scales are shared.
        last_row_for_col: dict[int, int] = {}
        for r, c, _ax in drawn_axes:
            last_row_for_col[c] = max(last_row_for_col.get(c, -1), r)
        for r, c, ax in drawn_axes:
            if scales == "fixed" and c > 0:
                ax.tick_params(labelleft=False)
            if scales in ("fixed", "free_y") and r < last_row_for_col.get(c, r):
                ax.tick_params(labelbottom=False)

    top_margin = 0.96
    if spec.get("title"):
        title = fig.suptitle(spec["title"], fontsize=fs + 2, fontweight="bold", color=ink, y=0.98)
        if "font" in theme_dict:
            title.set_family(["DejaVu Serif", *title.get_family()])
        top_margin -= 0.08
    if legend_handles:
        leg_y = top_margin
        leg = fig.legend(
            list(legend_handles.values()),
            list(legend_handles.keys()),
            loc="upper right",
            bbox_to_anchor=(0.98, leg_y),
            ncol=min(len(legend_handles), 6),
            frameon=False,
            fontsize=max(7, fs - 1),
        )
        for text in leg.get_texts():
            text.set_color(ink)
        top_margin -= 0.08
    if xlabel_text:
        fig.supxlabel(xlabel_text, fontsize=fs, color=ink, y=0.02)
    if ylabel_text:
        fig.supylabel(ylabel_text, fontsize=fs, color=ink, x=0.02)

    rect_bottom = 0.06 if xlabel_text else 0.02
    rect_left = 0.05 if ylabel_text else 0.02
    fig.tight_layout(rect=(rect_left, rect_bottom, 0.99, max(0.72, top_margin)))

    info: dict[str, Any] = {
        "facets": facets_out,
        "series_styles": shared.get("series_styles", []),
    }
    if error_used:
        info["error"] = error_used
    if notes:
        info["notes"] = notes
    return info
