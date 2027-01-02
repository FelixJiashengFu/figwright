"""Shared server types, job queue, and request/response helpers for FastAPI routers."""

from __future__ import annotations

import base64
import json
import math
import re
import secrets
import sys
import threading
import time
import traceback
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import Request, UploadFile
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from .. import __version__, export_share, generate, offline, plot, raster, store, variants, vectorize
from ..config import ROLES, ConfigError, load_config
from ..examples import EXAMPLES, TEMPLATE_FORMS
from ..providers import ProviderError
from ..scene import EDGE_HEADS, EDGE_ROUTINGS, NODE_TYPES, normalize_scene
from ..sources import SourceError
from ..themes import DEFAULT_THEME, THEMES, style_for_theme

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
MAX_JSON = 80 * 1024 * 1024
MAX_UPLOAD = 40 * 1024 * 1024
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
TOKEN_HEADER = "x-figwright-token"
TOKEN_COOKIE = "fw_token"
CSP = (
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; connect-src 'self'; font-src 'self' data:; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)

_PROVIDER_STATUS = {
    "auth": 502,
    "permission": 502,
    "not_found": 502,
    "rate_limit": 502,
    "refusal": 502,
    "network": 502,
    "server": 502,
    "empty": 502,
    "bad_request": 502,
    "unsupported": 400,
    "config": 400,
}
_STORE_STATUS = {"not_found": 404, "bad_id": 400, "conflict": 409, "too_large": 413, "damaged": 500}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def error_payload(exc: BaseException) -> tuple[int, dict]:
    """Map any exception to ``(http status, {"code", "message"})`` without leaking internals."""
    if isinstance(exc, ApiError):
        return exc.status, {"code": exc.code, "message": exc.message}
    if isinstance(exc, generate.GenerationError):
        return 422, {"code": exc.code, "message": str(exc)}
    if isinstance(exc, ProviderError):
        return _PROVIDER_STATUS.get(exc.code, 502), {"code": f"provider_{exc.code}", "message": str(exc)}
    if isinstance(exc, store.StoreError):
        return _STORE_STATUS.get(exc.code, 400), {"code": exc.code, "message": str(exc)}
    if isinstance(exc, (ConfigError, plot.PlotError, raster.ImageError, SourceError, export_share.ExportError)):
        return 400, {"code": type(exc).__name__.replace("Error", "").lower() or "bad_request", "message": str(exc)}
    if isinstance(exc, ValueError):
        return 400, {"code": "bad_request", "message": str(exc)[:400] or "The request could not be processed."}
    return 500, {
        "code": "internal",
        "message": f"Something went wrong inside Figwright ({type(exc).__name__}). The terminal window has the details.",
    }


class Jobs:
    """Long calls (a model can take a minute) run here; the browser polls for the result."""

    KEEP_SECONDS = 1800
    MAX_PENDING = 12
    MAX_FINISHED = 16

    def __init__(self) -> None:
        self._jobs: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="figwright-job")

    def start(self, fn: Callable[[Callable[[str], None]], Any]) -> str:
        jid = secrets.token_urlsafe(12)
        job: dict[str, Any] = {"status": "queued", "stage": "queued", "created": time.monotonic(), "work": fn}

        def progress(stage: str) -> None:
            with self._lock:
                job["stage"] = str(stage)

        def run() -> None:
            with self._lock:
                if job["status"] == "cancelled":
                    job["finished"] = time.monotonic()
                    return
                job["status"] = "running"
                work = job.pop("work")
            outcome: dict[str, Any] = {
                "status": "error",
                "error": {"code": "internal", "message": "The job stopped unexpectedly."},
            }
            try:
                outcome = {"status": "done", "result": work(progress)}
            except Exception as exc:  # noqa: BLE001 - reported to the client
                status, payload = error_payload(exc)
                if status >= 500:
                    traceback.print_exc()
                outcome = {"status": "error", "error": payload}
            finally:
                with self._lock:
                    if job["status"] != "cancelled":
                        job.update(outcome)
                    job["finished"] = time.monotonic()
                    self._sweep()

        with self._lock:
            self._sweep()
            if sum("finished" not in j for j in self._jobs.values()) >= self.MAX_PENDING:
                raise ApiError(429, "jobs_busy", "The job queue is full. Wait for a job to finish and try again.")
            self._jobs[jid] = job
            job["future"] = self._pool.submit(run)
        return jid

    def _sweep(self) -> None:
        finished = sorted((j["finished"], jid) for jid, j in self._jobs.items() if "finished" in j)
        cutoff = time.monotonic() - self.KEEP_SECONDS
        excess = len(finished) - self.MAX_FINISHED
        for i, (at, jid) in enumerate(finished):
            if i < excess or at < cutoff:
                del self._jobs[jid]

    def _get(self, jid: str) -> dict:
        self._sweep()
        job = self._jobs.get(jid)
        if job is None:
            raise ApiError(404, "not_found", "This job no longer exists.")
        return job

    def view(self, jid: str) -> dict:
        with self._lock:
            job = self._get(jid)
            if job["status"] == "cancelled":
                return {"status": "cancelled"}
            end = job.get("finished", time.monotonic())
            out = {"status": job["status"], "stage": job["stage"], "seconds": round(end - job["created"], 1)}
            if "result" in job:
                out["result"] = job["result"]
            if "error" in job:
                out["error"] = job["error"]
            return out

    def cancel(self, jid: str) -> None:
        with self._lock:
            job = self._get(jid)
            job["status"] = "cancelled"
            job.pop("work", None)
            job.pop("result", None)
            job.pop("error", None)
            if job["future"].cancel():
                job["finished"] = time.monotonic()

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)


def get_jobs(request: Request) -> Jobs:
    """Return the ``Jobs`` runner attached to ``app.state``."""
    return request.app.state.jobs


class TableStore:
    """Bounded, thread-safe LRU cache of parsed plot DataFrames and their cleaned CSV text."""

    MAX_ENTRIES = 16
    MAX_BYTES = 256 * 1024 * 1024

    def __init__(self, max_entries: int = MAX_ENTRIES, max_bytes: int = MAX_BYTES) -> None:
        self._max_entries = max(1, int(max_entries))
        self._max_bytes = max(1, int(max_bytes))
        self._entries: OrderedDict[str, tuple[Any, str, int]] = OrderedDict()
        self._total_bytes = 0
        self._lock = threading.Lock()

    @staticmethod
    def _estimate_bytes(df, csv_text: str) -> int:
        try:
            df_bytes = int(df.memory_usage(index=True, deep=True).sum())
        except Exception:  # noqa: BLE001
            df_bytes = 0
        return max(1, df_bytes + len(csv_text.encode("utf-8")))

    def put(self, df, csv_text: str) -> str:
        size = self._estimate_bytes(df, csv_text)
        table_id = secrets.token_urlsafe(16)
        with self._lock:
            while self._entries and (len(self._entries) >= self._max_entries or self._total_bytes + size > self._max_bytes):
                _old_id, (_old_df, _old_csv, old_size) = self._entries.popitem(last=False)
                self._total_bytes -= old_size
            self._entries[table_id] = (df, csv_text, size)
            self._total_bytes += size
        return table_id

    def get(self, table_id: str) -> tuple[Any, str]:
        with self._lock:
            entry = self._entries.get(table_id)
            if entry is None:
                raise ApiError(410, "table_expired", "This table is no longer in server memory. Reload the table and try again.")
            self._entries.move_to_end(table_id)
            df, csv_text, _size = entry
            return df.copy(deep=False), csv_text

    def evict(self, table_id: str) -> bool:
        with self._lock:
            entry = self._entries.pop(table_id, None)
            if entry is None:
                return False
            self._total_bytes -= entry[2]
            return True

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._total_bytes = 0

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)

    @property
    def total_bytes(self) -> int:
        with self._lock:
            return self._total_bytes


def get_tables(request: Request) -> TableStore:
    """Return the ``TableStore`` attached to ``app.state``."""
    return request.app.state.tables


def max_json_bytes() -> int:
    """Read ``MAX_JSON`` from ``figwright.server`` so tests can monkeypatch it."""
    server_mod = sys.modules.get("figwright.server")
    return getattr(server_mod, "MAX_JSON", MAX_JSON) if server_mod is not None else MAX_JSON


def host_of(value: str) -> str:
    v = (value or "").strip().lower()
    if v.startswith("["):
        return v[1 : v.find("]")] if "]" in v else v
    return v.rsplit(":", 1)[0] if v.count(":") == 1 else v


def _attachment(name: str, ext: str) -> str:
    base = re.sub(r"[\\/:*?\"<>|\x00-\x1f]+", " ", str(name or "")).strip().strip(".")[:80] or "figure"
    ascii_name = re.sub(r"[^A-Za-z0-9._ -]+", "_", base).strip("_ -") or "figure"
    return f"attachment; filename=\"{ascii_name}.{ext}\"; filename*=UTF-8''{quote(base)}.{ext}"


def file_response(
    data: bytes | str,
    media: str,
    name: str,
    ext: str,
    notes: list[str] | None = None,
    info: dict | None = None,
) -> Response:
    headers = {"Content-Disposition": _attachment(name, ext), "Cache-Control": "no-store"}
    if notes:
        headers["X-Figwright-Notes"] = quote(json.dumps(notes[:20], ensure_ascii=False))
    if info:
        headers["X-Figwright-Info"] = quote(json.dumps(info, ensure_ascii=False))
    return Response(
        content=data if isinstance(data, bytes) else data.encode("utf-8"),
        media_type=media,
        headers=headers,
    )


async def call(fn: Callable, *args: Any, **kwargs: Any) -> Any:
    """Run blocking work off the event loop; known errors become clean JSON answers."""
    try:
        return await run_in_threadpool(fn, *args, **kwargs)
    except ApiError:
        raise
    except Exception as exc:
        status, payload = error_payload(exc)
        if status >= 500:
            traceback.print_exc()
        raise ApiError(status, payload["code"], payload["message"]) from exc


async def read_json(request: Request) -> dict:
    limit = max_json_bytes()
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > limit:
            raise ApiError(413, "too_large", "The request is too large.")
        raw.extend(chunk)

    def finite_number(value: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Non-finite JSON number")
        return number

    try:
        data = json.loads(raw.decode("utf-8"), parse_constant=finite_number, parse_float=finite_number) if raw else {}
    except (ValueError, RecursionError):
        raise ApiError(400, "bad_json", "The request body is not valid JSON.") from None
    if not isinstance(data, dict):
        raise ApiError(400, "bad_json", "The request body must be a JSON object.")
    return data


async def read_upload(file: UploadFile | None, limit: int = MAX_UPLOAD) -> tuple[str, bytes]:
    if file is None:
        raise ApiError(400, "no_file", "No file was sent.")
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise ApiError(413, "too_large", f"The file is larger than {limit // (1024 * 1024)} MB.")
    if not data:
        raise ApiError(400, "empty_file", "The file is empty.")
    return file.filename or "", data


def parse_scene(body: dict, key: str = "scene") -> dict:
    raw = body.get(key)
    if not isinstance(raw, dict):
        raise ApiError(400, "no_scene", "The request has no figure in it.")
    return normalize_scene(raw)


def resolve_theme(value: Any) -> str | None:
    return value if isinstance(value, str) and value in THEMES else None


def resolve_lang(value: Any, cfg: dict | None = None) -> str:
    if value in ("zh", "en"):
        return value
    return (cfg or load_config()).get("lang", "zh")


def data_url(data: bytes) -> str:
    kind = "png"
    if data[:3] == b"\xff\xd8\xff":
        kind = "jpeg"
    elif data[:4] == b"RIFF":
        kind = "webp"
    elif data[:2] in (b"II", b"MM"):
        kind = "tiff"
    return f"data:image/{kind};base64,{base64.b64encode(data).decode('ascii')}"


def from_data_url(value: Any) -> bytes:
    if not isinstance(value, str) or not value.startswith("data:image/") or ";base64," not in value[:64]:
        raise ApiError(400, "bad_image", "Expected an embedded image.")
    try:
        data = base64.b64decode(value.split(",", 1)[1], validate=False)
    except ValueError:
        raise ApiError(400, "bad_image", "The embedded image is damaged.") from None
    if len(data) > MAX_UPLOAD:
        raise ApiError(413, "too_large", "The image is too large.")
    return data


def request_table(body: dict, tables: TableStore | None = None):
    table_id = body.get("table_id")
    if isinstance(table_id, str) and table_id.strip():
        if tables is None:
            raise ApiError(410, "table_expired", "This table is no longer in server memory. Reload the table and try again.")
        df, _csv = tables.get(table_id)
        return df
    if table_id is not None and not isinstance(table_id, str):
        raise ApiError(400, "bad_table_id", "Invalid table handle.")
    csv = body.get("csv")
    if not isinstance(csv, str) or not csv.strip():
        raise ApiError(400, "no_table", "Load a table first.")
    return plot.load_table("table.csv", csv.encode("utf-8"))


def request_table_csv(body: dict, tables: TableStore | None = None):
    table_id = body.get("table_id")
    if isinstance(table_id, str) and table_id.strip():
        if tables is None:
            raise ApiError(410, "table_expired", "This table is no longer in server memory. Reload the table and try again.")
        _df, csv_text = tables.get(table_id)
        return csv_text
    if table_id is not None and not isinstance(table_id, str):
        raise ApiError(400, "bad_table_id", "Invalid table handle.")
    return body.get("csv")


def meta_payload(cfg: dict) -> dict:
    return {
        "version": __version__,
        "lang": cfg.get("lang", "zh"),
        "lang_chosen": bool(cfg.get("lang_chosen")),
        "offline": {
            role: (
                cfg.get("roles", {}).get(role, {}).get("provider")
                or ("mock" if role != "vision" else cfg.get("roles", {}).get("text", {}).get("provider"))
            )
            == "mock"
            for role in ROLES
        },
        "themes": [{"id": k, **v, "style": style_for_theme(k)} for k, v in THEMES.items()],
        "default_theme": DEFAULT_THEME,
        "kinds": list(offline.KINDS),
        "node_types": list(NODE_TYPES),
        "edge_heads": list(EDGE_HEADS),
        "edge_routings": list(EDGE_ROUTINGS),
        "qualities": list(generate.QUALITIES),
        "image_styles": list(generate.IMAGE_STYLES),
        "image_prompt_prefixes": {
            style: {mode: generate.image_prompt("", style, redraw=mode == "redraw") for mode in ("ill", "redraw")}
            for style in generate.IMAGE_STYLES
        },
        "plot_kinds": list(plot.KINDS),
        "plot_errors": list(plot.ERRORS),
        "plot_palettes": list(plot.PALETTES),
        "vector_details": list(vectorize.DETAIL),
        "cvd_kinds": list(raster.CVD_KINDS),
        "sizes": {"zh": export_share.describe_sizes("zh"), "en": export_share.describe_sizes("en")},
        "examples": EXAMPLES,
        "templates": TEMPLATE_FORMS,
        "refine_help": offline.REFINE_HELP,
        "limits": {
            "upload_mb": MAX_UPLOAD // (1024 * 1024),
            "table_mb": plot.MAX_BYTES // (1024 * 1024),
            "proof_themes": variants.MAX_THEMES,
        },
    }

__all__ = [
    "MAX_JSON",
    "MAX_UPLOAD",
    "WEB_DIR",
    "ApiError",
    "Jobs",
    "TableStore",
    "call",
    "data_url",
    "error_payload",
    "file_response",
    "from_data_url",
    "get_jobs",
    "get_tables",
    "host_of",
    "max_json_bytes",
    "meta_payload",
    "parse_scene",
    "read_json",
    "read_upload",
    "request_table",
    "request_table_csv",
    "resolve_lang",
    "resolve_theme",
]
