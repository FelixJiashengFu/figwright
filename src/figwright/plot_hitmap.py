"""SVG viewBox-space hit-map metadata for interactive chart inspection.

Matplotlib remains the single renderer for both screen preview and publication
export. This module converts finalized Matplotlib data coordinates into SVG
viewBox coordinates (72 pt/in) so the Charts tab can render hover tooltips,
click-to-pin highlights, and bidirectional table links without altering the
exported SVG.
"""

from __future__ import annotations

import math
from typing import Any

MAX_HITMAP_POINTS = 4000


def _fmt_num(val: Any, digits: int = 6) -> str:
    if val is None:
        return ""
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return str(val)
    if not math.isfinite(fv):
        return ""
    if fv == 0:
        return "0"
    if abs(fv) < 1e-4 or abs(fv) >= 1e6:
        return f"{fv:.3e}"
    if fv.is_integer() and abs(fv) < 1e9:
        return str(int(fv))
    return f"{fv:.{digits}g}"


def _clean_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return None
    return round(fv, 6) if math.isfinite(fv) else None


def _row_index(idx: Any, fallback: int) -> int:
    try:
        return int(idx)
    except (TypeError, ValueError):
        return fallback


def _svg_converter(fig, ax):
    """Return ``(viewBox, axes_rect, to_svg)`` mapping data coords to SVG viewBox points."""
    dpi = float(fig.dpi or 100.0)
    scale = 72.0 / dpi
    fig_h_px = float(fig.bbox.height)
    vb_w = round(float(fig.get_figwidth()) * 72.0, 2)
    vb_h = round(float(fig.get_figheight()) * 72.0, 2)

    def px_to_svg(px: float, py: float) -> tuple[float, float]:
        return round(px * scale, 2), round((fig_h_px - py) * scale, 2)

    def data_to_svg(x: float, y: float) -> tuple[float, float] | None:
        if not (math.isfinite(x) and math.isfinite(y)):
            return None
        try:
            px, py = ax.transData.transform((x, y))
        except (ValueError, OverflowError):
            return None
        if not (math.isfinite(px) and math.isfinite(py)):
            return None
        return px_to_svg(float(px), float(py))

    bbox = ax.bbox
    x0, y1 = px_to_svg(float(bbox.x0), float(bbox.y0))
    x1, y0 = px_to_svg(float(bbox.x1), float(bbox.y1))
    axes_rect = {
        "x": round(min(x0, x1), 2),
        "y": round(min(y0, y1), 2),
        "w": round(abs(x1 - x0), 2),
        "h": round(abs(y1 - y0), 2),
    }
    return [0.0, 0.0, vb_w, vb_h], axes_rect, data_to_svg


def _rect_from_data(data_to_svg, x0: float, y0: float, x1: float, y1: float) -> list[float] | None:
    p0 = data_to_svg(x0, y0)
    p1 = data_to_svg(x1, y1)
    if p0 is None or p1 is None:
        return None
    left = min(p0[0], p1[0])
    top = min(p0[1], p1[1])
    w = max(1.0, abs(p1[0] - p0[0]))
    h = max(1.0, abs(p1[1] - p0[1]))
    return [round(left, 2), round(top, 2), round(w, 2), round(h, 2)]


def _stride_indices(n: int, limit: int) -> list[int]:
    if n <= limit:
        return list(range(n))
    step = n / limit
    return [int(i * step) for i in range(limit)]


def _build_scatter(records: dict, spec: dict, data_to_svg) -> tuple[str, list[dict], int, bool]:
    x_col, y_col, group_col = spec["x"], spec["y"][0], spec.get("group")
    raw_points: list[dict] = records.get("points") or []
    total = len(raw_points)
    sampled = total > MAX_HITMAP_POINTS
    chosen = [raw_points[i] for i in _stride_indices(total, MAX_HITMAP_POINTS)]
    items: list[dict] = []
    for pt in chosen:
        xy = data_to_svg(pt["x"], pt["y"])
        if xy is None:
            continue
        fields = [{"k": x_col, "v": _fmt_num(pt["x"])}, {"k": y_col, "v": _fmt_num(pt["y"])}]
        if group_col and pt.get("series"):
            fields.append({"k": group_col, "v": str(pt["series"])})
        items.append({
            "t": "point",
            "x": xy[0],
            "y": xy[1],
            "row": pt["row"],
            "series": pt.get("series") or y_col,
            "label": pt.get("label"),
            "color": pt.get("color", ""),
            "fields": fields,
        })
    return "points", items, total, sampled


def _build_volcano(records: dict, spec: dict, data_to_svg) -> tuple[str, list[dict], int, bool]:
    x_col, p_col = spec["x"], spec["y"][0]
    raw_points: list[dict] = records.get("points") or []
    total = len(raw_points)
    sampled = total > MAX_HITMAP_POINTS
    if sampled:
        sig = [pt for pt in raw_points if pt.get("status") in ("up", "down")]
        ns = [pt for pt in raw_points if pt.get("status") not in ("up", "down")]
        if len(sig) >= MAX_HITMAP_POINTS:
            sig.sort(key=lambda pt: -pt["logp"])
            chosen = sig[:MAX_HITMAP_POINTS]
        else:
            rem = MAX_HITMAP_POINTS - len(sig)
            chosen = sig + [ns[i] for i in _stride_indices(len(ns), rem)]
    else:
        chosen = raw_points
    items: list[dict] = []
    for pt in chosen:
        xy = data_to_svg(pt["fc"], pt["logp"])
        if xy is None:
            continue
        items.append({
            "t": "point",
            "x": xy[0],
            "y": xy[1],
            "row": pt["row"],
            "series": pt.get("status", "n.s."),
            "label": pt.get("label"),
            "color": pt.get("color", ""),
            "fields": [
                {"k": x_col, "v": _fmt_num(pt["fc"])},
                {"k": p_col, "v": _fmt_num(pt["p"])},
                {"k": f"-log10({p_col})", "v": _fmt_num(pt["logp"], 4)},
            ],
        })
    return "points", items, total, sampled


def _build_line(records: dict, spec: dict, data_to_svg) -> tuple[str, list[dict], int, bool]:
    x_col = spec["x"]
    raw_points: list[dict] = records.get("points") or []
    total = len(raw_points)
    sampled = total > MAX_HITMAP_POINTS
    chosen = [raw_points[i] for i in _stride_indices(total, MAX_HITMAP_POINTS)]
    items: list[dict] = []
    for pt in chosen:
        xy = data_to_svg(pt["x"], pt["y"])
        if xy is None:
            continue
        y_name = pt.get("y_col") or (spec["y"][0] if spec.get("y") else "Y")
        fields = [
            {"k": x_col, "v": pt["x_label"]},
            {"k": y_name, "v": _fmt_num(pt["y"])},
        ]
        if pt.get("err") and pt["err"] > 0:
            fields.append({"k": f"± {spec.get('error') or 'err'}", "v": _fmt_num(pt["err"], 4)})
        if pt.get("n", 1) > 1:
            fields.append({"k": "n", "v": str(pt["n"])})
        items.append({
            "t": "point",
            "x": xy[0],
            "y": xy[1],
            "row": pt.get("row"),
            "series": pt.get("series", ""),
            "label": pt.get("label"),
            "color": pt.get("color", ""),
            "fields": fields,
        })
    return "points", items, total, sampled


def _build_bar_box_violin(records: dict, spec: dict, data_to_svg) -> tuple[str, list[dict], int, bool]:
    x_col = spec.get("x") or ""
    items: list[dict] = []
    raw_points: list[dict] = records.get("points") or []
    raw_bars: list[dict] = records.get("bars") or []
    total = len(raw_points) + len(raw_bars)
    sampled = len(raw_points) > MAX_HITMAP_POINTS
    chosen_pts = [raw_points[i] for i in _stride_indices(len(raw_points), MAX_HITMAP_POINTS)]
    for pt in chosen_pts:
        xy = data_to_svg(pt["x"], pt["y"])
        if xy is None:
            continue
        fields = []
        if x_col:
            fields.append({"k": x_col, "v": str(pt["category"])})
        fields.append({"k": pt["y_col"], "v": _fmt_num(pt["y"])})
        items.append({
            "t": "point",
            "x": xy[0],
            "y": xy[1],
            "row": pt["row"],
            "series": pt.get("series") or pt["category"],
            "label": pt.get("label"),
            "color": pt.get("color", ""),
            "fields": fields,
        })
    for bar in raw_bars:
        bbox = _rect_from_data(data_to_svg, bar["x0"], bar["y0"], bar["x1"], bar["y1"])
        if bbox is None:
            continue
        fields = []
        if x_col:
            fields.append({"k": x_col, "v": str(bar["category"])})
        for fk, fv in bar["summary"]:
            fields.append({"k": fk, "v": fv})
        items.append({
            "t": "bar",
            "bbox": bbox,
            "x": round(bbox[0] + bbox[2] / 2, 2),
            "y": round(bbox[1], 2),
            "row": bar.get("row"),
            "series": bar.get("series") or bar["category"],
            "label": str(bar["category"]),
            "color": bar.get("color", ""),
            "fields": fields,
        })
    return "mixed", items, total, sampled


def _build_hist(records: dict, spec: dict, data_to_svg) -> tuple[str, list[dict], int, bool]:
    x_col = spec["x"]
    raw_bins: list[dict] = records.get("bins") or []
    items: list[dict] = []
    for b in raw_bins:
        bbox = _rect_from_data(data_to_svg, b["x0"], 0.0 if not spec.get("logy") else max(0.5, b["y0"]), b["x1"], b["count"])
        if bbox is None:
            continue
        fields = [
            {"k": x_col, "v": f"{_fmt_num(b['x0'], 5)} – {_fmt_num(b['x1'], 5)}"},
            {"k": "Count", "v": str(b["count"])},
        ]
        if b.get("series") and b["series"] != x_col:
            fields.append({"k": spec.get("group") or "Group", "v": str(b["series"])})
        items.append({
            "t": "bar",
            "bbox": bbox,
            "x": round(bbox[0] + bbox[2] / 2, 2),
            "y": round(bbox[1], 2),
            "row": b.get("row"),
            "series": b.get("series") or x_col,
            "label": f"[{_fmt_num(b['x0'], 4)}, {_fmt_num(b['x1'], 4)})",
            "color": b.get("color", ""),
            "fields": fields,
        })
    return "bars", items, len(items), False


def _build_pie(records: dict, spec: dict, data_to_svg) -> tuple[str, list[dict], int, bool]:
    center = data_to_svg(0.0, 0.0)
    outer = data_to_svg(1.0, 0.0)
    inner = data_to_svg(0.55, 0.0)
    if center is None or outer is None or inner is None:
        return "wedges", [], 0, False
    cx, cy = center
    r_out = round(math.hypot(outer[0] - cx, outer[1] - cy), 2)
    r_in = round(math.hypot(inner[0] - cx, inner[1] - cy), 2)
    wedges: list[dict] = records.get("wedges") or []
    total_val = sum(w["value"] for w in wedges) or 1.0
    items: list[dict] = []
    angle = 90.0  # startangle=90, counterclock=False
    y_col = spec["y"][0]
    for w in wedges:
        frac = w["value"] / total_val
        span = frac * 360.0
        end_angle = angle - span
        mid_rad = math.radians((angle + end_angle) / 2.0)
        mid_r = (r_in + r_out) / 2.0
        items.append({
            "t": "wedge",
            "cx": cx,
            "cy": cy,
            "r_in": r_in,
            "r_out": r_out,
            "start_deg": round(angle, 3),
            "end_deg": round(end_angle, 3),
            "x": round(cx + mid_r * math.cos(mid_rad), 2),
            "y": round(cy - mid_r * math.sin(mid_rad), 2),
            "row": w.get("row"),
            "series": w["label"],
            "label": w["label"],
            "color": w.get("color", ""),
            "pct": round(frac * 100.0, 2),
            "fields": [
                {"k": spec["x"], "v": w["label"]},
                {"k": y_col, "v": _fmt_num(w["value"])},
                {"k": "%", "v": f"{frac * 100.0:.2f}%"},
            ],
        })
        angle = end_angle
    return "wedges", items, len(items), False


def _build_heatmap(records: dict, axes_rect: dict) -> dict | None:
    hm = records.get("heatmap")
    if not hm:
        return None
    raw_mat = hm["raw"]
    z_mat = hm.get("zscore")
    return {
        "bbox": [axes_rect["x"], axes_rect["y"], axes_rect["w"], axes_rect["h"]],
        "nrows": len(hm["rows"]),
        "ncols": len(hm["cols"]),
        "rows": hm["rows"],
        "row_indices": hm["row_indices"],
        "cols": hm["cols"],
        "raw": [[_clean_float(v) for v in row] for row in raw_mat],
        "zscore": [[_clean_float(v) for v in row] for row in z_mat] if z_mat is not None else None,
    }


def build_hitmap(fig, ax, spec: dict, records: dict | None) -> dict | None:
    """Convert raw draw records into SVG viewBox hit-map metadata."""
    if not records:
        return None
    kind = spec.get("kind")
    view_box, axes_rect, data_to_svg = _svg_converter(fig, ax)
    base: dict[str, Any] = {
        "kind": kind,
        "viewBox": view_box,
        "axes": axes_rect,
        "x_col": spec.get("x"),
        "y_cols": list(spec.get("y") or []),
        "group_col": spec.get("group"),
        "label_col": spec.get("label"),
    }
    if kind == "heatmap":
        grid = _build_heatmap(records, axes_rect)
        if not grid:
            return None
        base.update(mode="heatmap", total_plotted=grid["nrows"] * grid["ncols"], sampled=False, grid=grid, items=[])
        return base
    if kind == "scatter":
        mode, items, total, sampled = _build_scatter(records, spec, data_to_svg)
    elif kind == "volcano":
        mode, items, total, sampled = _build_volcano(records, spec, data_to_svg)
    elif kind == "line":
        mode, items, total, sampled = _build_line(records, spec, data_to_svg)
    elif kind in ("bar", "box", "violin"):
        mode, items, total, sampled = _build_bar_box_violin(records, spec, data_to_svg)
    elif kind == "hist":
        mode, items, total, sampled = _build_hist(records, spec, data_to_svg)
    elif kind == "pie":
        mode, items, total, sampled = _build_pie(records, spec, data_to_svg)
    else:
        return None
    base.update(mode=mode, total_plotted=total, sampled=sampled, items=items)
    return base


def row_index(idx: Any, fallback: int) -> int:
    """Public helper for recording original 0-based DataFrame row indices."""
    return _row_index(idx, fallback)
