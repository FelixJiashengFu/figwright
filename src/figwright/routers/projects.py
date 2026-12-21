"""Saved project CRUD, thumbnail, and version history routes."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import Response

from .. import render, store
from .common import ApiError, _json, _scene, call

router = APIRouter()


@router.get("/api/projects")
def projects() -> dict:
    return {"projects": store.list_projects()}


@router.post("/api/projects")
async def project_create(request: Request) -> dict:
    b = await _json(request)
    scene = _scene(b)
    return await call(store.create_project, b.get("name"), scene)


@router.get("/api/projects/{pid}")
def project_get(pid: str) -> dict:
    return store.load_project(pid)


@router.put("/api/projects/{pid}")
async def project_put(pid: str, request: Request) -> dict:
    b = await _json(request)
    scene = _scene(b) if b.get("scene") is not None else None
    base = b.get("base_rev")
    if base is not None and (type(base) is not int or base < 0):
        raise ApiError(400, "bad_revision", "The base revision must be a non-negative integer.")
    return await call(store.save_project, pid, scene, b.get("name"), base, bool(b.get("snapshot")), str(b.get("label") or ""))


@router.delete("/api/projects/{pid}")
def project_delete(pid: str) -> dict:
    store.delete_project(pid)
    return {"ok": True}


@router.post("/api/projects/{pid}/duplicate")
def project_duplicate(pid: str) -> dict:
    return store.duplicate_project(pid)


@router.get("/api/projects/{pid}/thumb.svg")
def project_thumb(pid: str) -> Response:
    scene = store.load_project(pid)["scene"]
    return Response(
        render.render_svg(scene, embed_scene=False),
        media_type="image/svg+xml",
        headers={
            "Content-Security-Policy": "default-src 'none'; img-src data:; style-src 'unsafe-inline'",
            "Cache-Control": "no-store",
        },
    )


@router.get("/api/projects/{pid}/versions")
def project_versions(pid: str) -> dict:
    return {"versions": store.list_versions(pid)}


@router.post("/api/projects/{pid}/versions")
async def project_snapshot(pid: str, request: Request) -> dict:
    b = await _json(request)
    return {"versions": await call(store.snapshot_project, pid, str(b.get("label") or ""))}


@router.get("/api/projects/{pid}/versions/{index}")
def project_version(pid: str, index: int, version_id: str | None = None) -> dict:
    return store.load_version(pid, index, version_id=version_id)
