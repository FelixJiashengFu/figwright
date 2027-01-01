"""Data chart loading, rendering, suggestion, and export routes."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response

from .. import chart_project, generate, plot, plot_start
from .common import ApiError, _data_url, _file, _json, _lang, _table, _table_csv, _theme, _upload, call, get_jobs, get_tables

router = APIRouter()

_KIND_ZH = {
    "bar": "柱状图", "line": "折线图", "scatter": "散点图", "box": "箱线图", "violin": "小提琴图", "hist": "直方图",
    "heatmap": "热图", "pie": "饼图", "volcano": "火山图", "survival": "生存曲线", "dose": "剂量反应曲线", "forest": "森林图",
}
_TABLE_FILE = re.compile(r"(.+?)(?:\.fwchart)?\.(?:csv|tsv|txt|xlsx|xlsm|json)(?: · .*)?", re.IGNORECASE)


def chart_name(spec: dict, source: str, lang: str) -> str:
    """The name of a download: the chart's title, or else the table's file name with the kind of chart."""
    title = str(spec.get("title") or "").strip()
    table = _TABLE_FILE.fullmatch(source)
    if title or not table:
        return title or "chart"
    kind = str(spec.get("kind") or "")
    return "-".join(part for part in (table[1][:60], _KIND_ZH.get(kind, kind) if lang == "zh" else kind) if part)


def _format_cell(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    return plot.short_number(v, 6) if isinstance(v, float) else str(v)


def table_payload(df, tables, notes: list[str] | None = None, sheets: list[str] | None = None, *, csv_text: str | None = None, source: str = "") -> dict:
    csv_data = plot.table_csv(df) if csv_text is None else csv_text
    df.attrs["source"] = source
    table_id = tables.put(df, csv_data)
    preview = df.head(12)
    return {
        "table_id": table_id,
        "csv": csv_data,
        "columns": plot.describe(df),
        "filter_options": plot.filter_options(df),
        "rows": len(df),
        "preview": {
            "columns": [str(c) for c in preview.columns],
            "rows": [
                [_format_cell(v) for v in row]
                for row in preview.itertuples(index=False, name=None)
            ],
        },
        "sheets": sheets or [],
        "notes": notes or [],
        "start": plot_start.start(df),
    }


@router.post("/api/plot/table")
async def plot_table(
    request: Request,
    file: Annotated[UploadFile | None, File()] = None,
    text: Annotated[str, Form()] = "",
    sheet: Annotated[str, Form()] = "",
    header: Annotated[int | None, Form()] = None,
) -> dict:
    """Read a table. ``header`` is the row (from 1) that holds the column names; without it the row is found."""
    tables = get_tables(request)
    source = ""
    if file is not None and file.filename:
        limit = chart_project.MAX_BYTES if file.filename.lower().endswith(".json") else plot.MAX_BYTES
        name, data = await _upload(file, limit)
        source = name
    elif text.strip():
        name, data = "pasted.txt", text.encode("utf-8")
    else:
        raise ApiError(400, "no_table", "Choose a file or paste a table.")

    def work() -> dict:
        if chart_project.is_project(name, data):
            df, project = chart_project.loads(data)
            return {
                **table_payload(df, tables, csv_text=project["csv"], source=project["source"]),
                "header_row": None,
                "project": {k: project[k] for k in ("theme", "spec", "source", "version")},
            }
        df, read = plot.read_table(name, data, sheet or None, header)
        notes = read["notes"]
        if len(df) > 20000:
            notes.append(f"the table has {len(df)} rows; charts stay fast up to roughly 20000")
        return {**table_payload(df, tables, notes, plot.sheet_names(name, data), source=source), "header_row": read["header_row"]}

    return await call(work)


@router.post("/api/plot/render")
async def plot_render(request: Request) -> dict:
    tables = get_tables(request)
    b = await _json(request)
    theme = _theme(b.get("theme"))
    lang = _lang(b.get("lang"))

    def work() -> dict:
        df = _table(b, tables)
        spec = b.get("spec") if isinstance(b.get("spec"), dict) else {}
        svg, info = plot.render_plot(df, spec, theme, "svg", include_hitmap=True)
        return {
            "svg": svg.decode("utf-8"),
            "spec": info["spec"],
            "stats": info.get("stats"),
            "fit": info.get("fit"),
            "counts": info.get("counts"),
            "analysis": info.get("analysis"),
            "filter": info.get("filter"),
            "notes": info.get("notes") or [],
            "caption": {"zh": plot.caption(info, "zh"), "en": plot.caption(info, "en")},
            "lang": lang,
            "series_styles": info.get("series_styles", []),
            "hitmap": info.get("hitmap"),
        }

    return await call(work)


@router.post("/api/plot/rows")
async def plot_rows(request: Request) -> dict:
    """Paginated, searchable access to all rows of the active table, with jump-to-row by 0-based index."""
    tables = get_tables(request)
    b = await _json(request)
    query = str(b.get("query") or "").strip()
    raw_size = b.get("page_size", 25)
    page_size = max(1, min(200, int(raw_size))) if isinstance(raw_size, (int, float)) and not isinstance(raw_size, bool) else 25
    raw_page = b.get("page", 1)
    page = max(1, int(raw_page)) if isinstance(raw_page, (int, float)) and not isinstance(raw_page, bool) else 1
    raw_row = b.get("row")
    target_row = int(raw_row) if isinstance(raw_row, (int, float)) and not isinstance(raw_row, bool) and int(raw_row) >= 0 else None

    def work() -> dict:
        import numpy as np

        df = _table(b, tables)
        total_rows = len(df)
        cols = [str(c) for c in df.columns]
        if query:
            mask = np.zeros(total_rows, dtype=bool)
            q_lower = query.lower()
            if q_lower.isdigit():
                row_num = int(q_lower) - 1
                if 0 <= row_num < total_rows:
                    mask[row_num] = True
            for col in df.columns:
                mask |= df[col].astype(str).str.contains(q_lower, case=False, regex=False, na=False).to_numpy()
            matched_idx = np.nonzero(mask)[0]
        else:
            matched_idx = np.arange(total_rows, dtype=int)

        matched_rows = len(matched_idx)
        total_pages = max(1, math.ceil(matched_rows / page_size)) if matched_rows else 1
        target_found = False
        chosen_page = page
        if target_row is not None and matched_rows:
            if not query:
                if 0 <= target_row < total_rows:
                    target_found = True
                    chosen_page = (target_row // page_size) + 1
            else:
                pos = int(np.searchsorted(matched_idx, target_row))
                if pos < matched_rows and int(matched_idx[pos]) == target_row:
                    target_found = True
                    chosen_page = (pos // page_size) + 1
        chosen_page = max(1, min(total_pages, chosen_page))
        start = (chosen_page - 1) * page_size
        end = min(matched_rows, start + page_size)
        slice_idx = matched_idx[start:end]
        sub = df.iloc[slice_idx]
        rows = [
            {"index": int(orig_i), "values": [_format_cell(v) for v in row_vals]}
            for orig_i, row_vals in zip(slice_idx, sub.itertuples(index=False, name=None), strict=False)
        ]
        return {
            "columns": cols,
            "total_rows": total_rows,
            "matched_rows": matched_rows,
            "page": chosen_page,
            "page_size": page_size,
            "total_pages": total_pages,
            "start": start,
            "end": end,
            "rows": rows,
            "target_found": target_found,
        }

    return await call(work)


@router.post("/api/plot/suggest")
async def plot_suggest(request: Request) -> dict:
    tables = get_tables(request)
    b = await _json(request)
    prompt = str(b.get("prompt") or "")
    current = b.get("spec") if isinstance(b.get("spec"), dict) and b.get("spec") else None
    df = await call(_table, b, tables)

    def work(progress: Callable[[str], None]) -> dict:
        spec, info = generate.suggest_plot(prompt, plot.describe(df, values=True), current, progress=progress)
        return {"spec": plot.normalize_spec(spec, df), "info": info}

    return {"job": get_jobs(request).start(work)}


@router.post("/api/plot/export")
async def plot_export(request: Request) -> Response:
    tables = get_tables(request)
    b = await _json(request)
    theme = _theme(b.get("theme"))
    fmt = str(b.get("format") or "svg").lower()
    lang = _lang(b.get("lang"))

    def work() -> Response:
        spec = b.get("spec") if isinstance(b.get("spec"), dict) else {}
        if fmt == "project":
            data = chart_project.dumps(_table_csv(b, tables), b.get("spec", {}), b.get("theme"), b.get("source"))
            return _file(data, "application/json", chart_name(spec, str(b.get("source") or ""), lang), "fwchart.json")
        df = _table(b, tables)
        source = str(df.attrs.get("source") or "")
        if fmt == "pptx":
            from ..export_pptx import plot_to_pptx

            _svg, info = plot.render_plot(df, spec, theme, "svg")
            data, notes = plot_to_pptx(df, spec, theme, caption=plot.caption(info, lang))
            return _file(
                data,
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                chart_name(info["spec"], source, lang),
                "pptx",
                notes,
            )
        media = {"svg": "image/svg+xml", "png": "image/png", "tiff": "image/tiff", "tif": "image/tiff", "pdf": "application/pdf"}.get(fmt)
        if not media:
            raise ApiError(400, "bad_format", f"Unknown chart format {fmt!r}.")
        dpi = b.get("dpi")
        data, info = plot.render_plot(
            df,
            spec,
            theme,
            fmt,
            dpi=int(max(72, min(1200, dpi))) if isinstance(dpi, (int, float)) else 300,
        )
        return _file(data, media, chart_name(info["spec"], source, lang), {"tiff": "tif"}.get(fmt, fmt))

    return await call(work)


@router.post("/api/plot/image")
async def plot_image(request: Request) -> dict:
    """The chart as a picture to drop onto the canvas (for multi-panel figures)."""
    tables = get_tables(request)
    b = await _json(request)
    theme = _theme(b.get("theme"))

    def work() -> dict:
        df = _table(b, tables)
        spec = b.get("spec") if isinstance(b.get("spec"), dict) else {}
        png, info = plot.render_plot(df, spec, theme, "png", dpi=200)
        return {
            "image": _data_url(png),
            "width": info["spec"]["width"] * 96,
            "height": info["spec"]["height"] * 96,
            "title": info["spec"]["title"],
        }

    return await call(work)
