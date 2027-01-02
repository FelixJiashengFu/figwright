"""Pages, metadata, health, and provider settings routes."""

from __future__ import annotations

import time

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from .. import __version__
from ..config import PRESETS, load_config, patch_config, provider_settings, public_config
from ..icons import icon_catalog
from ..providers import make_provider
from .common import WEB_DIR, ApiError, call, meta_payload, read_json

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse((WEB_DIR / "index.html").read_text(encoding="utf-8"))


@router.get("/favicon.ico")
def favicon() -> Response:
    return Response((WEB_DIR / "logo.svg").read_bytes(), media_type="image/svg+xml", headers={"Cache-Control": "max-age=86400"})


@router.get("/api/meta")
def meta() -> dict:
    return meta_payload(load_config())


@router.get("/api/icons")
def icons() -> dict:
    return icon_catalog()


@router.get("/api/health")
def health() -> dict:
    return {"ok": True, "version": __version__}


@router.get("/api/config")
def get_config() -> dict:
    return public_config(load_config())


@router.put("/api/config")
async def put_config(request: Request) -> dict:
    patch = await read_json(request)
    return public_config(await call(patch_config, patch))


@router.post("/api/config/models")
async def config_models(request: Request) -> dict:
    body = await read_json(request)
    pid = str(body.get("provider") or "")

    def work() -> dict:
        if pid not in PRESETS:
            raise ApiError(400, "bad_provider", "Unknown provider.")
        provider = make_provider(provider_settings(load_config(), pid))
        try:
            return {"models": provider.list_models()[:400]}
        finally:
            provider.close()

    return await call(work)


@router.post("/api/config/test")
async def config_test(request: Request) -> dict:
    """One tiny request with the chosen model, started only by the user's click."""
    body = await read_json(request)
    pid, model = str(body.get("provider") or ""), str(body.get("model") or "").strip()

    def work() -> dict:
        if pid not in PRESETS:
            raise ApiError(400, "bad_provider", "Unknown provider.")
        settings = provider_settings(load_config(), pid)
        settings["model"] = model or settings["default_model"]
        if settings["type"] != "mock" and not settings["model"]:
            raise ApiError(400, "no_model", "Choose a model first (the 'list models' button shows what the provider offers).")
        provider = make_provider(settings)
        started = time.time()
        try:
            if provider.offline:
                return {"ok": True, "reply": "offline demo", "seconds": 0.0, "model": "offline-demo"}
            result = provider.chat("You are a connection test. Reply with the single word OK.", "Reply with OK.", json_mode=False, max_tokens=64)
            return {
                "ok": True,
                "reply": result.text.strip()[:80],
                "seconds": round(time.time() - started, 1),
                "model": result.model or settings["model"],
                "notes": result.notes,
            }
        finally:
            provider.close()

    return await call(work)
