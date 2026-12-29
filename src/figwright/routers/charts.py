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


def _table_preview(df, limit: int = 12) -> dict:
    preview = df.head(limit)
    return {
        "columns": [str(c) for c in preview.columns],
        "rows": [
            [
                ""
                if v is None or (isinstance(v, float) and math.isnan(v))
                else (plot.short_number(v, 6) if isinstance(v, float) else str(v))
                for v in row
            ]
            for row in preview.itertuples(index=False, name=None)
        ],
    }


def table_payload(df, tables, notes: list[str] | None = None, sheets: list[str] | None = None, *, csv_text: str | None = None, source: str = "") -> dict:
    csv_data = plot.table_csv(df) if csv_text is None else csv_text
    df.attrs["source"] = source
    table_id = tables.put(df, csv_data)
    return {
        "table_id": table_id,
        "csv": csv_data,
        "columns": plot.describe(df),
        "filter_options": plot.filter_options(df),
        "rows": len(df),
        "preview": _table_preview(df),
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
        svg, info = plot.render_plot(df, spec, theme, "svg")
        flt = info.get("filter") or {}
        active = bool(flt.get("active"))
        filtered_df = plot.apply_filters(df, info["spec"])[0] if active else df
        return {
            "svg": svg.decode("utf-8"),
            "spec": info["spec"],
            "stats": info.get("stats"),
            "fit": info.get("fit"),
            "counts": info.get("counts"),
            "analysis": info.get("analysis"),
            "filter": info.get("filter"),
            "table": {
                "rows": len(filtered_df),
                "total_rows": len(df),
                "filtered": active,
                "columns": plot.describe(filtered_df),
                "preview": _table_preview(filtered_df),
            },
            "notes": info.get("notes") or [],
            "caption": {"zh": plot.caption(info, "zh"), "en": plot.caption(info, "en")},
            "lang": lang,
            "series_styles": info.get("series_styles", []),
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
        if fmt in ("csv", "stats_csv", "volcano_hits_csv"):
            from ..plot_export import export_table_data

            data, info = export_table_data(df, spec, fmt, theme)
            base = chart_name(info["spec"], source, lang)
            suffix = {"csv": "-filtered" if (info.get("filter") or {}).get("active") else "", "stats_csv": "-stats", "volcano_hits_csv": "-volcano-hits"}[fmt]
            return _file(data, "text/csv; charset=utf-8", f"{base}{suffix}", "csv")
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
