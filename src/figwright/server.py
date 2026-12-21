"""The local web app: a small JSON API plus the static editor.

Security model, in short:

* The server listens on this computer only unless started with ``--allow-remote``.
* Requests must be addressed to a local host name (stops DNS-rebinding) and
  must not come from another web site (``Origin`` / ``Sec-Fetch-Site`` checks),
  so a page you visit cannot quietly drive the app or read your figures.
* With ``--allow-remote`` every request needs the access token printed at start-up.
* API keys are stored locally, shown masked, and never returned by any endpoint.
* Nothing a model writes is executed: models return data (a scene, a chart
  description) that is validated and drawn by this program.
"""

from __future__ import annotations

import secrets
import traceback
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__, export_share, generate, plot, raster, store
from .config import ConfigError
from .providers import ProviderError
from .routers import ALL_ROUTERS
from .routers.common import (
    CSP,
    LOCAL_HOSTS,
    MAX_JSON,
    MAX_UPLOAD,
    TOKEN_COOKIE,
    TOKEN_HEADER,
    WEB_DIR,
    ApiError,
    Jobs,
    TableStore,
    _host_of,
    error_payload,
    meta_payload,
)
from .sources import SourceError

_KNOWN_ERRORS = (
    generate.GenerationError,
    ProviderError,
    store.StoreError,
    ConfigError,
    plot.PlotError,
    raster.ImageError,
    SourceError,
    export_share.ExportError,
)


def _deny(status: int, code: str, message: str) -> Response:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def _token_matches(offered: str | None, expected: str | None) -> bool:
    return bool(offered and expected and secrets.compare_digest(offered.encode("utf-8"), expected.encode("utf-8")))


def _token_ok(request: Request, token: str | None) -> bool:
    if not token:
        return True
    candidates = (request.headers.get(TOKEN_HEADER), request.cookies.get(TOKEN_COOKIE), request.query_params.get("token"))
    return any(_token_matches(offered, token) for offered in candidates)


async def _api_error(_request: Request, exc: ApiError) -> Response:
    return _deny(exc.status, exc.code, exc.message)


async def _known_error(_request: Request, exc: Exception) -> Response:
    status, payload = error_payload(exc)
    return JSONResponse({"error": payload}, status_code=status)


async def _any_error(_request: Request, exc: Exception) -> Response:
    status, payload = error_payload(exc)
    if status >= 500:
        traceback.print_exception(type(exc), exc, exc.__traceback__)
    return JSONResponse({"error": payload}, status_code=status)


def create_app(token: str | None = None, allow_remote: bool = False) -> FastAPI:
    """Build the application. ``token`` protects every request; it is required with ``allow_remote``."""
    if allow_remote and not token:
        raise ValueError("Remote access needs an access token.")
    jobs = Jobs()
    tables = TableStore()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            jobs.close()
            tables.clear()

    app = FastAPI(title="Figwright", version=__version__, docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.jobs = jobs
    app.state.tables = tables

    @app.middleware("http")
    async def guard(request: Request, call_next):
        host = _host_of(request.headers.get("host", ""))
        if not allow_remote and host not in LOCAL_HOSTS:
            return _deny(403, "bad_host", "Figwright only answers on this computer (localhost). Start it with --allow-remote to use it from other devices.")
        path = request.url.path
        api = path.startswith("/api/")
        unsafe = request.method not in ("GET", "HEAD", "OPTIONS")
        if api or unsafe:
            site = request.headers.get("sec-fetch-site")
            if site and site not in ("same-origin", "none"):
                return _deny(403, "cross_site", "Requests from other web sites are not accepted.")
            origin = request.headers.get("origin")
            if origin is not None and (unsafe or api):
                parsed = urlparse(origin)
                if origin == "null" or parsed.netloc.lower() != request.headers.get("host", "").lower():
                    return _deny(403, "cross_site", "Requests from other web sites are not accepted.")
        if token and (api or path == "/" or path.startswith("/static/")) and not _token_ok(request, token):
            if api:
                return _deny(401, "token", "This Figwright server needs its access token. Open the address printed in the terminal.")
            return HTMLResponse(
                "<!doctype html><meta charset='utf-8'><title>Figwright</title>"
                "<p style='font:16px sans-serif;margin:3em'>This Figwright server needs its access token. "
                "Open the full address printed in the terminal where it was started.</p>",
                status_code=401,
            )
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_JSON:
            return _deny(413, "too_large", "The request is too large.")
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        if not api:
            response.headers.setdefault("Content-Security-Policy", CSP)
            response.headers.setdefault("Cache-Control", "no-cache")
        else:
            response.headers.setdefault("Cache-Control", "no-store")
        if token and _token_matches(request.query_params.get("token"), token) and not _token_matches(request.cookies.get(TOKEN_COOKIE), token):
            response.set_cookie(TOKEN_COOKIE, token, httponly=True, secure=request.url.scheme == "https", samesite="strict", max_age=30 * 24 * 3600)
        return response

    app.add_exception_handler(ApiError, _api_error)
    for known in _KNOWN_ERRORS:
        app.add_exception_handler(known, _known_error)
    app.add_exception_handler(Exception, _any_error)

    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")
    for router in ALL_ROUTERS:
        app.include_router(router)
    return app


__all__ = [
    "CSP",
    "LOCAL_HOSTS",
    "MAX_JSON",
    "MAX_UPLOAD",
    "TOKEN_COOKIE",
    "TOKEN_HEADER",
    "WEB_DIR",
    "ApiError",
    "Jobs",
    "create_app",
    "error_payload",
    "meta_payload",
]
