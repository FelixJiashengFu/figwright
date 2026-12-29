"""Projects on disk: one JSON file per figure plus a file of earlier versions.

Everything lives under ``~/.figwright/projects`` (or ``$FIGWRIGHT_HOME``).
Ids are generated here and validated on every call, so an id can never be
used to reach a path outside that folder. Writes are atomic.

Each project carries a revision counter. A save that names the revision it
was based on is refused when somebody else saved in between, which is what
keeps two people editing the same figure over a shared server from silently
overwriting each other.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import secrets
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import patiently, projects_dir
from .render import render_svg
from .scene import normalize_scene

MAX_PROJECT_BYTES = 60 * 1024 * 1024
MAX_VERSIONS = 30
MAX_VERSION_BYTES = 80 * 1024 * 1024
_ID = re.compile(r"[a-f0-9]{16}")
_LOCK = threading.RLock()
_SUMMARY_KEYS = ("id", "name", "kind", "created", "updated", "rev", "width", "height", "nodes")
_INDEX_CACHE: tuple[Path, int, int, int, dict[str, dict[str, Any]]] | None = None


class StoreError(ValueError):
    """A project operation failed; ``code`` is ``not_found``, ``bad_id``, ``conflict`` or ``too_large``."""

    def __init__(self, message: str, code: str = "bad_request") -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _check(pid: Any) -> str:
    if not isinstance(pid, str) or not _ID.fullmatch(pid):
        raise StoreError("That is not a project id.", "bad_id")
    return pid


def _path(pid: str, versions: bool = False) -> Path:
    return projects_dir() / (f"{_check(pid)}.versions.json" if versions else f"{_check(pid)}.json")


def _index_path() -> Path:
    return projects_dir() / "index.json"


def _thumb_path(pid: str) -> Path:
    return projects_dir() / "thumbs" / f"{_check(pid)}.svg"


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.stem + "-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        patiently(lambda: os.replace(tmp, path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.stem + "-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        patiently(lambda: os.replace(tmp, path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise StoreError("This project no longer exists.", "not_found") from None
    except (OSError, ValueError) as exc:
        raise StoreError("The project file could not be read (it may be damaged).", "damaged") from exc


def _summary(doc: dict) -> dict:
    scene = doc["scene"]
    rev = doc.get("rev", 0)
    nodes = scene.get("nodes", [])
    if type(rev) is not int or rev < 0 or not isinstance(nodes, list):
        raise StoreError("The project metadata is damaged.", "damaged")
    return {
        "id": doc.get("id"),
        "name": doc.get("name") or "",
        "kind": scene.get("kind") or "",
        "created": doc.get("created") or "",
        "updated": str(doc.get("updated") or ""),
        "rev": rev,
        "width": scene.get("width"),
        "height": scene.get("height"),
        "nodes": len(nodes),
    }


def _extract_summary(entry: dict[str, Any]) -> dict[str, Any]:
    return {k: entry[k] for k in _SUMMARY_KEYS}


def _valid_index_entry(pid: str, entry: Any) -> bool:
    if not isinstance(entry, dict) or not _ID.fullmatch(pid):
        return False
    if entry.get("id") != pid:
        return False
    if type(entry.get("mtime_ns")) is not int or type(entry.get("size")) is not int or entry["size"] < 0:
        return False
    if type(entry.get("rev")) is not int or entry["rev"] < 0:
        return False
    if type(entry.get("nodes")) is not int or entry["nodes"] < 0:
        return False
    for key in ("name", "kind", "created", "updated"):
        if not isinstance(entry.get(key), str):
            return False
    return "width" in entry and "height" in entry


def _make_index_entry(summary: dict[str, Any], st: os.stat_result, thumb_meta: dict[str, Any] | None = None) -> dict[str, Any]:
    entry: dict[str, Any] = {**_extract_summary(summary), "mtime_ns": st.st_mtime_ns, "size": st.st_size}
    if thumb_meta:
        entry.update(thumb_meta)
    return entry


def _load_index() -> tuple[dict[str, dict[str, Any]], bool]:
    """Load and validate ``index.json``. Returns ``(entries, needs_rewrite)``."""
    global _INDEX_CACHE
    idx_path = _index_path()
    try:
        st = idx_path.stat()
    except OSError:
        return {}, False
    if (
        _INDEX_CACHE is not None
        and _INDEX_CACHE[0] == idx_path
        and _INDEX_CACHE[1] == st.st_ino
        and _INDEX_CACHE[2] == st.st_mtime_ns
        and _INDEX_CACHE[3] == st.st_size
    ):
        return {k: dict(v) for k, v in _INDEX_CACHE[4].items()}, False
    try:
        raw = json.loads(idx_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, True
    if not isinstance(raw, dict):
        return {}, True
    clean: dict[str, dict[str, Any]] = {}
    needs_rewrite = False
    for pid, entry in raw.items():
        if isinstance(pid, str) and _valid_index_entry(pid, entry):
            clean[pid] = dict(entry)
        else:
            needs_rewrite = True
    if not needs_rewrite:
        _INDEX_CACHE = (idx_path, st.st_ino, st.st_mtime_ns, st.st_size, {k: dict(v) for k, v in clean.items()})
    return clean, needs_rewrite


def _save_index(index: dict[str, dict[str, Any]]) -> None:
    """Write ``index.json``. It only saves reading every project again, so a failure must not look like a lost figure."""
    global _INDEX_CACHE
    idx_path = _index_path()
    try:
        _write(idx_path, index)
        st = idx_path.stat()
        _INDEX_CACHE = (idx_path, st.st_ino, st.st_mtime_ns, st.st_size, {k: dict(v) for k, v in index.items()})
    except OSError:
        _INDEX_CACHE = None


def _thumb_etag(svg_bytes: bytes) -> str:
    return f'"{hashlib.sha256(svg_bytes).hexdigest()[:32]}"'


def _etag_matches(if_none_match: str | None, etag: str) -> bool:
    if not if_none_match:
        return False
    target = etag.strip()
    if target.startswith("W/"):
        target = target[2:].strip()
    for part in if_none_match.split(","):
        token = part.strip()
        if token == "*":
            return True
        if token.startswith("W/"):
            token = token[2:].strip()
        if token == target:
            return True
    return False


def _write_thumb(pid: str, scene: dict, st: os.stat_result) -> tuple[bytes, str, dict[str, Any]]:
    """Draw the thumbnail. The last value goes into the index; it is empty when the file could not be
    written, and the thumbnail is then drawn again when somebody looks at the list."""
    svg_bytes = render_svg(scene, embed_scene=False).encode("utf-8")
    etag = _thumb_etag(svg_bytes)
    try:
        _write_bytes(_thumb_path(pid), svg_bytes)
    except OSError:
        return svg_bytes, etag, {}
    return svg_bytes, etag, {"thumb_mtime_ns": st.st_mtime_ns, "thumb_size": st.st_size, "thumb_etag": etag}


def _clean_name(name: Any, scene: dict) -> str:
    s = " ".join(str(name or "").split())[:120]
    return s or str(scene.get("title") or "")[:120] or "Untitled"


def list_projects() -> list[dict]:
    """Newest first. Damaged files are skipped, not fatal."""
    out: list[dict] = []
    folder = projects_dir()
    if not folder.is_dir():
        return out
    with _LOCK:
        index, dirty = _load_index()
        seen: set[str] = set()
        with os.scandir(folder) as it:
            for entry in it:
                name = entry.name
                if not name.endswith(".json"):
                    continue
                stem = name[:-5]
                if not _ID.fullmatch(stem):
                    continue
                try:
                    if not entry.is_file():
                        continue
                    st = entry.stat()
                except OSError:
                    continue
                seen.add(stem)
                cached = index.get(stem)
                if (
                    cached is not None
                    and cached.get("mtime_ns") == st.st_mtime_ns
                    and cached.get("size") == st.st_size
                ):
                    out.append(_extract_summary(cached))
                    continue
                try:
                    summary = _summary(_read_project(stem))
                except StoreError:
                    if stem in index:
                        del index[stem]
                        dirty = True
                    continue
                index[stem] = _make_index_entry(summary, st)
                dirty = True
                out.append(summary)
        stale_ids = [pid for pid in index if pid not in seen]
        if stale_ids:
            for pid in stale_ids:
                del index[pid]
            dirty = True
        if dirty or (index and not _index_path().exists()):
            _save_index(index)
    out.sort(key=lambda d: d["updated"], reverse=True)
    return out


def _read_project(pid: str) -> dict:
    doc = _read(_path(pid))
    if not isinstance(doc, dict) or doc.get("id") != pid or not isinstance(doc.get("scene"), dict):
        raise StoreError("The project file could not be read (it may be damaged).", "damaged")
    _summary(doc)  # validate stored metadata before modifying it
    return doc


def load_project(pid: str) -> dict:
    doc = _read_project(pid)
    return {**_summary(doc), "scene": doc["scene"]}


def get_thumbnail(pid: str, if_none_match: str | None = None) -> tuple[bytes | None, str, int]:
    """Return ``(svg_bytes_or_None, etag, rev)`` for a project's cached SVG thumbnail.

    ``svg_bytes`` is ``None`` when ``if_none_match`` matches the current ETag.
    """
    path = _path(pid)
    try:
        st = path.stat()
    except FileNotFoundError:
        raise StoreError("This project no longer exists.", "not_found") from None
    except OSError as exc:
        raise StoreError("The project file could not be read (it may be damaged).", "damaged") from exc

    with _LOCK:
        index, _ = _load_index()
        entry = index.get(pid)
        thumb_path = _thumb_path(pid)
        if (
            entry is not None
            and entry.get("mtime_ns") == st.st_mtime_ns
            and entry.get("size") == st.st_size
            and entry.get("thumb_mtime_ns") == st.st_mtime_ns
            and entry.get("thumb_size") == st.st_size
            and isinstance(entry.get("thumb_etag"), str)
        ):
            etag = entry["thumb_etag"]
            rev = entry["rev"]
            if _etag_matches(if_none_match, etag) and thumb_path.is_file():
                return None, etag, rev
            try:
                return thumb_path.read_bytes(), etag, rev
            except OSError:
                pass

        doc = _read_project(pid)
        summary = _summary(doc)
        st = path.stat()
        svg_bytes, etag, thumb_meta = _write_thumb(pid, doc["scene"], st)
        index, _ = _load_index()
        index[pid] = _make_index_entry(summary, st, thumb_meta)
        _save_index(index)
        if _etag_matches(if_none_match, etag):
            return None, etag, summary["rev"]
        return svg_bytes, etag, summary["rev"]


def _size_check(scene: dict) -> None:
    if len(json.dumps(scene, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > MAX_PROJECT_BYTES:
        raise StoreError("This figure is too large to save (embedded pictures count). Shrink or remove a picture.", "too_large")


def create_project(name: Any, scene: dict) -> dict:
    scene = normalize_scene(scene)
    _size_check(scene)
    with _LOCK:
        pid = secrets.token_hex(8)
        while _path(pid).exists():
            pid = secrets.token_hex(8)
        now = _now()
        doc = {"id": pid, "name": _clean_name(name, scene), "created": now, "updated": now, "rev": 1, "scene": scene}
        path = _path(pid)
        _write(path, doc)
        st = path.stat()
        summary = _summary(doc)
        _svg, _etag, thumb_meta = _write_thumb(pid, scene, st)
        index, _ = _load_index()
        index[pid] = _make_index_entry(summary, st, thumb_meta)
        _save_index(index)
    return summary


def save_project(pid: str, scene: dict | None = None, name: Any = None, base_rev: int | None = None, snapshot: bool = False, label: str = "") -> dict:
    """Update a project. ``snapshot`` first files the stored state under Versions.

    ``base_rev`` is the revision the caller started from; a mismatch raises a ``conflict``.
    """
    with _LOCK:
        path = _path(pid)
        old_st = path.stat() if path.exists() else None
        doc = _read_project(pid)
        if base_rev is not None and int(base_rev) != int(doc.get("rev") or 0):
            raise StoreError("This figure was saved somewhere else in the meantime. Reload it, or save your copy under a new name.", "conflict")
        if scene is not None:
            scene = normalize_scene(scene)
            _size_check(scene)
        if snapshot:
            _push_version(pid, doc, label)
        scene_changed = scene is not None
        if scene_changed:
            doc["scene"] = scene
        if name is not None:
            doc["name"] = _clean_name(name, doc["scene"])
        doc["updated"] = _now()
        doc["rev"] = int(doc.get("rev") or 0) + 1
        _write(path, doc)
        st = path.stat()
        summary = _summary(doc)
        index, _ = _load_index()
        prev = index.get(pid)
        if (
            not scene_changed
            and old_st is not None
            and prev is not None
            and prev.get("thumb_mtime_ns") == old_st.st_mtime_ns
            and prev.get("thumb_size") == old_st.st_size
            and isinstance(prev.get("thumb_etag"), str)
            and _thumb_path(pid).is_file()
        ):
            thumb_meta = {
                "thumb_mtime_ns": st.st_mtime_ns,
                "thumb_size": st.st_size,
                "thumb_etag": prev["thumb_etag"],
            }
        else:
            _svg, _etag, thumb_meta = _write_thumb(pid, doc["scene"], st)
        index[pid] = _make_index_entry(summary, st, thumb_meta)
        _save_index(index)
    return summary


def delete_project(pid: str) -> None:
    with _LOCK:
        path = _path(pid)
        if not path.exists():
            raise StoreError("This project no longer exists.", "not_found")
        patiently(path.unlink)
        for extra in (_path(pid, versions=True), _thumb_path(pid)):
            with contextlib.suppress(FileNotFoundError):
                patiently(extra.unlink)
        index, _ = _load_index()
        if pid in index:
            del index[pid]
            _save_index(index)


def duplicate_project(pid: str, name: Any = None) -> dict:
    src = load_project(pid)
    return create_project(name or f"{src['name']} (copy)", src["scene"])


# ------------------------------------------------------------------------------ versions
def _versions(pid: str) -> list[dict]:
    path = _path(pid, versions=True)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        raise StoreError("The version history file could not be read (it may be damaged).", "damaged") from exc
    if not isinstance(data, list):
        raise StoreError("The version history file could not be read (it may be damaged).", "damaged")
    versions = [v for v in data if isinstance(v, dict) and isinstance(v.get("scene"), dict)]
    for version in versions:
        if not isinstance(version.get("version_id"), str):
            # Legacy histories have no snapshot ID. Derive one from the unchanged
            # entry so it remains stable when preceding snapshots are pruned.
            data_bytes = json.dumps(version, ensure_ascii=True, sort_keys=True).encode("ascii")
            version["version_id"] = hashlib.sha256(data_bytes).hexdigest()
    return versions


def _push_version(pid: str, doc: dict, label: str = "") -> None:
    versions = _versions(pid)
    versions.append({"version_id": secrets.token_hex(16), "at": _now(), "rev": int(doc.get("rev") or 0), "label": " ".join(str(label or "").split())[:80], "name": doc.get("name") or "", "scene": doc["scene"]})
    versions = versions[-MAX_VERSIONS:]
    # Old versions give way first when embedded pictures make the history heavy.
    while len(versions) > 1 and len(json.dumps(versions, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > MAX_VERSION_BYTES:
        versions.pop(0)
    _write(_path(pid, versions=True), versions)


def list_versions(pid: str) -> list[dict]:
    """Newest first; ``index`` is what :func:`load_version` takes."""
    if not _path(pid).exists():
        raise StoreError("This project no longer exists.", "not_found")
    out = [_version_summary(i, v) for i, v in enumerate(_versions(pid))]
    return out[::-1]


def _version_summary(index: int, version: dict) -> dict:
    nodes = version["scene"].get("nodes")
    return {
        "index": index,
        "version_id": version["version_id"],
        "at": version.get("at") or "",
        "rev": version.get("rev"),
        "label": version.get("label") or "",
        "nodes": len(nodes) if isinstance(nodes, list) else 0,
    }


def load_version(pid: str, index: int, version_id: str | None = None) -> dict:
    versions = _versions(pid)
    if version_id is not None:
        index = next((i for i, v in enumerate(versions) if v["version_id"] == version_id), -1)
    if not isinstance(index, int) or not 0 <= index < len(versions):
        raise StoreError("That version no longer exists.", "not_found")
    v = versions[index]
    return {**_version_summary(index, v), "scene": v["scene"]}


def snapshot_project(pid: str, label: str = "") -> list[dict]:
    """File the current state under Versions without changing it."""
    with _LOCK:
        doc = _read_project(pid)
        _push_version(pid, doc, label)
    return list_versions(pid)
