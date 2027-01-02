"""Background jobs and figure/illustration generation routes."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile

from .. import generate
from ..builders import BUILDERS
from ..lint import autofix, lint
from ..scene import normalize_scene
from ..sources import extract_text
from .common import ApiError, call, data_url, from_data_url, get_jobs, parse_scene, read_json, read_upload, resolve_theme

router = APIRouter()


@router.get("/api/jobs/{jid}")
def job_status(jid: str, request: Request) -> dict:
    return get_jobs(request).view(jid)


@router.delete("/api/jobs/{jid}")
def job_cancel(jid: str, request: Request) -> dict:
    get_jobs(request).cancel(jid)
    return {"ok": True}


@router.post("/api/generate")
async def api_generate(request: Request) -> dict:
    b = await read_json(request)
    prompt, kind, quality, source = (
        str(b.get("prompt") or ""),
        str(b.get("kind") or "auto"),
        str(b.get("quality") or "balanced"),
        str(b.get("source") or ""),
    )
    theme = resolve_theme(b.get("theme"))
    jobs = get_jobs(request)
    return {
        "job": jobs.start(
            lambda progress: generate.generate_figure(
                prompt, kind=kind, theme=theme, quality=quality, source=source, progress=progress
            ).to_dict()
        )
    }


@router.post("/api/refine")
async def api_refine(request: Request) -> dict:
    b = await read_json(request)
    scene = parse_scene(b)
    instruction = str(b.get("instruction") or "")
    raw_selection = b.get("selection")
    if raw_selection is not None and not isinstance(raw_selection, list):
        raise ApiError(400, "bad_selection", "Selection must be a list of element IDs.")
    selection = [str(s) for s in (raw_selection or []) if isinstance(s, (str, int))][:200]
    jobs = get_jobs(request)
    return {
        "job": jobs.start(
            lambda progress: generate.refine_figure(
                scene, instruction, selection=selection or None, progress=progress
            ).to_dict()
        )
    }


@router.post("/api/polish")
async def api_polish(request: Request) -> dict:
    scene = parse_scene(await read_json(request))
    jobs = get_jobs(request)
    return {"job": jobs.start(lambda progress: generate.polish_figure(scene, progress=progress).to_dict())}


@router.post("/api/sketch")
async def api_sketch(
    request: Request,
    file: Annotated[UploadFile, File()],
    prompt: Annotated[str, Form()] = "",
    theme: Annotated[str, Form()] = "",
) -> dict:
    _name, data = await read_upload(file)
    th = resolve_theme(theme)
    jobs = get_jobs(request)
    return {
        "job": jobs.start(
            lambda progress: generate.sketch_to_figure(data, prompt=prompt, theme=th, progress=progress).to_dict()
        )
    }


@router.post("/api/illustrate")
async def api_illustrate(
    request: Request,
    prompt: Annotated[str, Form()] = "",
    style: Annotated[str, Form()] = "flat",
    size: Annotated[str, Form()] = "1024x1024",
    theme: Annotated[str, Form()] = "",
    reference: Annotated[UploadFile | None, File()] = None,
) -> dict:
    ref = (await read_upload(reference))[1] if reference is not None and reference.filename else None
    if not re.fullmatch(r"\d{3,4}x\d{3,4}", size):
        size = "1024x1024"
    th = resolve_theme(theme)
    jobs = get_jobs(request)
    return {
        "job": jobs.start(
            lambda progress: generate.illustrate(
                prompt, style=style, size=size, theme=th, reference=ref, progress=progress
            ).to_dict()
        )
    }


@router.post("/api/redraw")
async def api_redraw(request: Request) -> dict:
    b = await read_json(request)
    image = from_data_url(b.get("image"))
    box = b.get("box")
    if not (isinstance(box, list) and len(box) == 4 and all(type(v) in (int, float) for v in box)):
        raise ApiError(400, "bad_region", "Select the region to redraw.")
    prompt, style = str(b.get("prompt") or ""), str(b.get("style") or "flat")

    def work(progress: Callable[[str], None]) -> dict:
        png, info = generate.redraw_region(image, tuple(box), prompt, style=style, progress=progress)
        return {"image": data_url(png), "info": info}

    return {"job": get_jobs(request).start(work)}


@router.post("/api/source")
async def api_source(file: Annotated[UploadFile, File()]) -> dict:
    name, data = await read_upload(file)
    text, notes = await call(extract_text, name, data)
    return {"text": text, "chars": len(text), "notes": notes, "name": name}


@router.post("/api/template")
async def api_template(request: Request) -> dict:
    b = await read_json(request)
    kind = str(b.get("kind") or "")
    content = b.get("content")
    if kind not in BUILDERS:
        raise ApiError(400, "bad_template", "Unknown template.")
    if not isinstance(content, dict):
        raise ApiError(400, "bad_content", "The template content must be a JSON object.")
    theme = resolve_theme(b.get("theme"))

    def work() -> dict:
        scene = BUILDERS[kind](content, theme)
        warnings = (scene.get("meta") or {}).get("warnings") or []
        scene = normalize_scene(scene)
        scene["kind"] = kind
        scene, fixes = autofix(scene, snap=False)
        generate.stamp(scene, "template", "local", "", kind=kind)
        return {"scene": scene, "kind": kind, "notes": fixes + [f"check: {w}" for w in warnings], "issues": lint(scene)}

    return await call(work)
