"""Scene linting, autofix, retheming, import, export, and disclosure routes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response

from .. import __version__, export_share, generate, raster, render, variants
from ..lint import autofix, lint
from ..scene import normalize_scene
from ..themes import retheme
from .common import (
    ApiError,
    call,
    file_response,
    get_tables,
    parse_scene,
    read_json,
    read_upload,
    request_table,
    resolve_lang,
    resolve_theme,
)

router = APIRouter()


@router.post("/api/lint")
async def api_lint(request: Request) -> dict:
    scene = parse_scene(await read_json(request))
    return {"issues": await call(lint, scene)}


@router.post("/api/autofix")
async def api_autofix(request: Request) -> dict:
    b = await read_json(request)
    scene = parse_scene(b)

    def work() -> dict:
        fixed, notes = autofix(scene, snap=b.get("snap") is not False)
        return {"scene": fixed, "notes": notes or ["already tidy, nothing changed"], "issues": lint(fixed)}

    return await call(work)


@router.post("/api/retheme")
async def api_retheme(request: Request) -> dict:
    b = await read_json(request)
    theme = resolve_theme(b.get("theme"))
    if not theme:
        raise ApiError(400, "bad_theme", "Unknown theme.")
    scene = parse_scene(b)
    return {"scene": await call(lambda: normalize_scene(retheme(scene, theme)))}


@router.post("/api/styles/proofs")
async def style_proofs(request: Request) -> Response:
    tables = get_tables(request)
    b = await read_json(request)

    def work() -> Response:
        has_table = "table_id" in b or "csv" in b
        has_scene = "scene" in b
        if has_scene and not has_table:
            data = variants.svg_proofs(b.get("themes"), scene=parse_scene(b))
        elif has_table and not has_scene:
            spec = b.get("spec") if isinstance(b.get("spec"), dict) else {}
            data = variants.svg_proofs(b.get("themes"), table=request_table(b, tables), spec=spec)
        else:
            raise ApiError(400, "bad_input", "Choose one figure or table for the proofs.")
        return file_response(data, "application/zip", "figwright-styles", "zip")

    return await call(work)


@router.post("/api/normalize")
async def api_normalize(request: Request) -> dict:
    return {"scene": parse_scene(await read_json(request))}


@router.post("/api/import")
async def api_import(file: Annotated[UploadFile, File()], theme: Annotated[str, Form()] = "") -> dict:
    name, data = await read_upload(file)
    th = resolve_theme(theme)

    def work() -> dict:
        low = name.lower()
        head = data[:2000].lstrip()
        notes: list[str] = []
        if low.endswith((".json", ".figwright")) or head[:1] == b"{":
            try:
                raw = json.loads(data.decode("utf-8-sig"))
            except (ValueError, UnicodeDecodeError):
                raise ApiError(400, "bad_file", "This file is not a Figwright figure (JSON could not be read).") from None
            if isinstance(raw, dict) and raw.get("app") == "figwright-chart":
                raise ApiError(400, "bad_file", "Open this chart project in Charts / 请到数据图面板打开图表工程。")
            if isinstance(raw, dict) and isinstance(raw.get("scene"), dict):
                raw = raw["scene"]
            if not isinstance(raw, dict) or not isinstance(raw.get("nodes"), list):
                raise ApiError(400, "bad_file", "This JSON file does not contain a figure.")
            return {"scene": normalize_scene(raw), "notes": notes, "editable": True}
        if low.endswith(".svg") or b"<svg" in head.lower():
            text = data.decode("utf-8", errors="replace")
            raw = render.extract_scene_from_svg(text)
            if raw is not None:
                return {"scene": normalize_scene(raw), "notes": notes, "editable": True}
            png = render.foreign_svg_to_png(text)
            scene = normalize_scene(generate.image_scene(png, title=Path(name).stem[:120], theme=th))
            generate.stamp(scene, "import", "local", "svg")
            notes.append(
                "this SVG was not made by Figwright, so it was placed as a picture: use Image lab > Vectorize to turn it into editable shapes"
            )
            return {"scene": scene, "notes": notes, "editable": False}
        try:
            raster.open_image(data)
        except raster.ImageError as exc:
            raise ApiError(
                400,
                "bad_file",
                f"This file cannot be opened as a figure. Use a Figwright SVG / JSON file or a picture. ({exc})",
            ) from None
        # Browsers show PNG and JPEG everywhere; anything else (TIFF, BMP...) is converted once here.
        web_safe = data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff"
        scene = normalize_scene(
            generate.image_scene(
                data if web_safe else raster.encode(raster.open_image(data), "png"),
                title=Path(name).stem[:120],
                theme=th,
            )
        )
        generate.stamp(scene, "import", "local", "image")
        return {"scene": scene, "notes": notes, "editable": False}

    return await call(work)


@router.post("/api/export")
async def api_export(request: Request) -> Response:
    b = await read_json(request)
    scene = parse_scene(b)
    fmt = str(b.get("format") or "svg").lower()
    lang = resolve_lang(b.get("lang"))
    name = str(b.get("name") or scene.get("title") or "figure")
    include_notes = bool(b.get("include_notes"))

    def num(key: str) -> float | None:
        v = b.get(key)
        return float(v) if isinstance(v, (int, float)) and 0 < v < 1e6 else None

    print_width = num("print_width_mm")  # the width chosen in the status bar, for SVG, PowerPoint and the print page

    def work() -> Response:
        if fmt == "svg":
            return file_response(
                render.render_svg(scene, include_notes=include_notes, embed_scene=b.get("embed") is not False, width_mm=print_width),
                "image/svg+xml",
                name,
                "svg",
            )
        if fmt == "json":
            return file_response(
                json.dumps({"app": "figwright", "version": __version__, "scene": scene}, ensure_ascii=False, indent=1),
                "application/json",
                name,
                "figwright.json",
            )
        if fmt == "pptx":
            from ..export_pptx import scene_to_pptx

            data, notes = scene_to_pptx(
                scene,
                include_notes=include_notes,
                disclosure=export_share.disclosure(scene, lang) if b.get("disclosure") is not False else "",
                width_mm=print_width,
            )
            return file_response(
                data,
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                name,
                "pptx",
                notes,
            )
        if fmt in ("html", "share"):
            return file_response(
                export_share.share_html(
                    scene,
                    lang,
                    include_notes=b.get("include_notes") is not False,
                    record=b.get("record") is not False,
                ),
                "text/html; charset=utf-8",
                name,
                "html",
            )
        if fmt == "record":
            return file_response(export_share.record_html(scene, lang), "text/html; charset=utf-8", f"{name} record", "html")
        if fmt == "record-json":
            return file_response(
                json.dumps(export_share.provenance_report(scene), ensure_ascii=False, indent=2),
                "application/json",
                f"{name} record",
                "json",
            )
        if fmt in export_share.RASTER_FORMATS or fmt in ("jpg", "tif"):
            data, info = export_share.export_raster(
                scene,
                fmt,
                dpi=num("dpi") or 300.0,
                width_mm=num("width_mm"),
                scale=num("scale"),
                transparent=bool(b.get("transparent")),
            )
            ext = {"jpeg": "jpg", "tiff": "tif"}.get(info["format"], info["format"])
            media = {
                "png": "image/png",
                "jpeg": "image/jpeg",
                "tiff": "image/tiff",
                "webp": "image/webp",
                "pdf": "application/pdf",
            }[info["format"]]
            return file_response(data, media, name, ext, [info["note"]] if info.get("note") else None, info)
        raise ApiError(400, "bad_format", f"Unknown export format {fmt!r}.")

    return await call(work)


@router.post("/api/disclosure")
async def api_disclosure(request: Request) -> dict:
    scene = parse_scene(await read_json(request))
    return {
        "zh": export_share.disclosure(scene, "zh"),
        "en": export_share.disclosure(scene, "en"),
        "models": export_share.ai_models(scene),
        "steps": export_share.provenance(scene),
    }
