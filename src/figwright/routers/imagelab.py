"""Image enhancement and bitmap vectorization routes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from .. import generate, raster, vectorize
from .common import ApiError, call, data_url, read_upload, resolve_theme

router = APIRouter()


@router.post("/api/image/enhance")
async def image_enhance(
    file: Annotated[UploadFile, File()],
    options: Annotated[str, Form()] = "{}",
) -> dict:
    _name, data = await read_upload(file)
    try:
        opts = json.loads(options)
    except ValueError:
        raise ApiError(400, "bad_json", "The options are not valid JSON.") from None

    def work() -> dict:
        out, info = raster.enhance(data, opts if isinstance(opts, dict) else {})
        preview = out
        if info.get("format") == "tiff":  # browsers cannot show TIFF
            preview = raster.encode(raster.open_image(out), "png")
        return {"image": data_url(out), "preview": data_url(preview) if preview is not out else None, "info": info}

    return await call(work)


@router.post("/api/image/vectorize")
async def image_vectorize(
    file: Annotated[UploadFile, File()],
    colors: Annotated[int, Form()] = 6,
    detail: Annotated[str, Form()] = "medium",
    smooth: Annotated[bool, Form()] = True,
    split: Annotated[bool, Form()] = False,
    theme: Annotated[str, Form()] = "",
) -> dict:
    name, data = await read_upload(file)
    th = resolve_theme(theme)

    def work() -> dict:
        result = vectorize.vectorize(
            data,
            colors=max(2, min(vectorize.MAX_COLORS, colors)),
            detail=detail if detail in vectorize.DETAIL else "medium",
            smooth=bool(smooth),
        )
        scene = vectorize.vector_scene(result, theme=th, title=Path(name).stem[:120], split=bool(split))
        generate.stamp(scene, "vectorize", "local", "tracer", colors=len(result["colors"]))
        return {
            "svg": result["svg"],
            "scene": scene,
            "info": {
                "width": result["width"],
                "height": result["height"],
                "colors": result["colors"],
                "points": result["points"],
                "error": result["error"],
                "notes": result["notes"],
                "layers": len(result["layers"]),
            },
        }

    return await call(work)
