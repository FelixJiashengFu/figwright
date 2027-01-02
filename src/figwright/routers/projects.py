"""Saved project CRUD, thumbnail, and version history routes."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import Response

from .. import store
from .common import ApiError, call, parse_scene, read_json

router = APIRouter()


@router.get("/api/projects")
def projects() -> dict:
    return {"projects": store.list_projects()}


@router.post("/api/projects")
async def project_create(request: Request) -> dict:
    b = await read_json(request)
    scene = parse_scene(b)
    return await call(store.create_project, b.get("name"), scene)


@router.get("/api/projects/{pid}")
def project_get(pid: str) -> dict:
    return store.load_project(pid)


@router.put("/api/projects/{pid}")
async def project_put(pid: str, request: Request) -> dict:
    b = await read_json(request)
    scene = parse_scene(b) if b.get("scene") is not None else None
    base = b.get("base_rev")
    if base is not None and (type(base) is not int or base < 0):
        raise ApiError(400, "bad_revision", "The base revision must be a non-negative integer.")
    return await call(store.save_project, pid, scene, b.get("name"), base, bool(b.get("snapshot")), str(b.get("label") or ""))


@router.delete("/api/projects/{pid}")
def project_delete(pid: str) -> dict:
    store.delete_project(pid)
    return {"ok": True}


@router.post("/api/projects/{pid}/duplicate")
async def project_duplicate(pid: str, request: Request) -> dict:
    """Copy a project. The page sends the ``name`` in the language it is showing."""
    return await call(store.duplicate_project, pid, (await read_json(request)).get("name"))


@router.get("/api/projects/{pid}/thumb.svg")
def project_thumb(pid: str, request: Request, rev: str | None = None) -> Response:
    svg_bytes, etag, current_rev = store.get_thumbnail(pid, if_none_match=request.headers.get("if-none-match"))
    cache_control = "private, max-age=31536000, immutable" if (rev is not None and rev == str(current_rev)) else "private, no-cache"
    headers = {
        "Content-Security-Policy": "default-src 'none'; img-src data:; style-src 'unsafe-inline'",
        "Cache-Control": cache_control,
        "ETag": etag,
    }
    if svg_bytes is None:
        return Response(status_code=304, headers=headers)
    return Response(svg_bytes, media_type="image/svg+xml", headers=headers)


@router.get("/api/projects/{pid}/versions")
def project_versions(pid: str) -> dict:
    return {"versions": store.list_versions(pid)}


@router.post("/api/projects/{pid}/versions")
async def project_snapshot(pid: str, request: Request) -> dict:
    b = await read_json(request)
    return {"versions": await call(store.snapshot_project, pid, str(b.get("label") or ""))}


@router.get("/api/projects/{pid}/versions/{index}")
def project_version(pid: str, index: int, version_id: str | None = None) -> dict:
    return store.load_version(pid, index, version_id=version_id)
