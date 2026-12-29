"""Per-version snapshot storage with a compact metadata index.

Each project's version history lives under ``projects_dir() / "versions" / pid``:
- ``index.json``: ordered oldest-first metadata entries (version_id, at, rev, label, name, nodes, bytes)
- ``{version_id}.json``: immutable snapshot payload containing the scene

Listing versions reads only ``index.json``; restoring a version reads only the
single target ``{version_id}.json``; pushing a snapshot serializes and writes
only the new snapshot once and prunes in O(1) by tracked byte sizes. Legacy
monolithic ``{pid}.versions.json`` files are read transparently and lazily
migrated on the next snapshot write.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import re
import secrets
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .config import patiently, projects_dir

_VERSION_ID = re.compile(r"[a-f0-9]{32,64}")


def check_version_id(vid: Any, error_cls: type[Exception]) -> str:
    if not isinstance(vid, str) or not _VERSION_ID.fullmatch(vid):
        raise error_cls("That is not a version id.", "bad_id")
    return vid


def versions_dir(pid: str) -> Path:
    return projects_dir() / "versions" / pid


def version_index_path(pid: str) -> Path:
    return versions_dir(pid) / "index.json"


def version_snapshot_path(pid: str, vid: str, error_cls: type[Exception] = ValueError) -> Path:
    return versions_dir(pid) / f"{check_version_id(vid, error_cls)}.json"


def _valid_index_entry(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    vid = entry.get("version_id")
    if not isinstance(vid, str) or not _VERSION_ID.fullmatch(vid):
        return False
    rev = entry.get("rev")
    if rev is not None and (type(rev) is not int or rev < 0):
        return False
    if type(entry.get("nodes")) is not int or entry["nodes"] < 0:
        return False
    if type(entry.get("bytes")) is not int or entry["bytes"] < 0:
        return False
    return all(isinstance(entry.get(key), str) for key in ("at", "label", "name"))


def version_summary(index: int, entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "index": index,
        "version_id": entry["version_id"],
        "at": entry.get("at") or "",
        "rev": entry.get("rev"),
        "label": entry.get("label") or "",
        "nodes": entry["nodes"] if type(entry.get("nodes")) is int else 0,
    }


def summaries_newest_first(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [version_summary(i, e) for i, e in enumerate(entries)][::-1]


def encode_snapshot(doc: dict[str, Any], label: str, now_fn: Callable[[], str]) -> tuple[dict[str, Any], bytes]:
    vid = secrets.token_hex(16)
    scene = doc["scene"]
    nodes = scene.get("nodes")
    payload = {
        "version_id": vid,
        "at": now_fn(),
        "rev": int(doc.get("rev") or 0),
        "label": " ".join(str(label or "").split())[:80],
        "name": doc.get("name") or "",
        "scene": scene,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    entry = {
        "version_id": vid,
        "at": payload["at"],
        "rev": payload["rev"],
        "label": payload["label"],
        "name": payload["name"],
        "nodes": len(nodes) if isinstance(nodes, list) else 0,
        "bytes": len(raw),
    }
    return entry, raw


def _read_legacy_versions(legacy_path: Path) -> list[dict[str, Any]]:
    if not legacy_path.exists():
        return []
    try:
        data = json.loads(legacy_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    versions = [v for v in data if isinstance(v, dict) and isinstance(v.get("scene"), dict)] if isinstance(data, list) else []
    for version in versions:
        vid = version.get("version_id")
        if not isinstance(vid, str) or not _VERSION_ID.fullmatch(vid):
            # Legacy histories have no snapshot ID. Derive one from the unchanged
            # entry so it remains stable when preceding snapshots are pruned.
            data_bytes = json.dumps(version, ensure_ascii=True, sort_keys=True).encode("ascii")
            version["version_id"] = hashlib.sha256(data_bytes).hexdigest()
    return versions


def _legacy_entry_meta(version: dict[str, Any], byte_len: int = 0) -> dict[str, Any]:
    nodes = version["scene"].get("nodes")
    rev = version.get("rev")
    return {
        "version_id": version["version_id"],
        "at": version.get("at") if isinstance(version.get("at"), str) else "",
        "rev": rev if (type(rev) is int and rev >= 0) else None,
        "label": version.get("label") if isinstance(version.get("label"), str) else "",
        "name": version.get("name") if isinstance(version.get("name"), str) else "",
        "nodes": len(nodes) if isinstance(nodes, list) else 0,
        "bytes": byte_len,
    }


def _read_index(pid: str) -> list[dict[str, Any]] | None:
    idx_path = version_index_path(pid)
    if not idx_path.exists():
        return None
    try:
        raw = json.loads(idx_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(raw, list):
        return []
    return [dict(entry) for entry in raw if _valid_index_entry(entry)]


def list_versions(pid: str, legacy_path: Path) -> list[dict[str, Any]]:
    entries = _read_index(pid)
    if entries is not None:
        return summaries_newest_first(entries)
    legacy = _read_legacy_versions(legacy_path)
    return summaries_newest_first([_legacy_entry_meta(v) for v in legacy])


def load_version(
    pid: str,
    legacy_path: Path,
    index: int,
    version_id: str | None,
    error_cls: type[Exception],
) -> dict[str, Any]:
    if version_id is not None:
        check_version_id(version_id, error_cls)

    entries = _read_index(pid)
    if entries is not None:
        if version_id is not None:
            index = next((i for i, e in enumerate(entries) if e["version_id"] == version_id), -1)
        if type(index) is not int or not 0 <= index < len(entries):
            raise error_cls("That version no longer exists.", "not_found")
        entry = entries[index]
        snap_path = version_snapshot_path(pid, entry["version_id"], error_cls)
        try:
            payload = json.loads(snap_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise error_cls("That version no longer exists.", "not_found") from None
        if not isinstance(payload, dict) or not isinstance(payload.get("scene"), dict):
            raise error_cls("That version no longer exists.", "not_found")
        return {**version_summary(index, entry), "scene": payload["scene"]}

    legacy = _read_legacy_versions(legacy_path)
    if version_id is not None:
        index = next((i for i, v in enumerate(legacy) if v["version_id"] == version_id), -1)
    if type(index) is not int or not 0 <= index < len(legacy):
        raise error_cls("That version no longer exists.", "not_found")
    v = legacy[index]
    return {**version_summary(index, _legacy_entry_meta(v)), "scene": v["scene"]}


def push_version(
    pid: str,
    legacy_path: Path,
    doc: dict[str, Any],
    label: str,
    *,
    max_versions: int,
    max_bytes: int,
    now_fn: Callable[[], str],
    write_fn: Callable[[Path, Any], None],
    write_bytes_fn: Callable[[Path, bytes], None],
    error_cls: type[Exception],
    prepared_entry: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if prepared_entry is None:
        new_entry, new_raw = encode_snapshot(doc, label, now_fn)
        write_bytes_fn(version_snapshot_path(pid, new_entry["version_id"], error_cls), new_raw)
    else:
        new_entry = prepared_entry

    existing = _read_index(pid)
    migrated_legacy = False
    legacy_blobs: dict[str, bytes] = {}
    if existing is not None:
        entries = existing
    elif legacy_path.exists():
        migrated_legacy = True
        entries = []
        for version in _read_legacy_versions(legacy_path):
            raw = json.dumps(version, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            vid = version["version_id"]
            legacy_blobs[vid] = raw
            entries.append(_legacy_entry_meta(version, len(raw)))
    else:
        entries = []

    entries.append(new_entry)

    pruned: list[dict[str, Any]] = []
    if max_versions > 0 and len(entries) > max_versions:
        cut = len(entries) - max_versions
        pruned.extend(entries[:cut])
        entries = entries[cut:]

    total_bytes = sum(e["bytes"] for e in entries)
    while len(entries) > 1 and total_bytes > max_bytes:
        dropped = entries.pop(0)
        pruned.append(dropped)
        total_bytes -= dropped["bytes"]

    if migrated_legacy:
        for entry in entries:
            vid = entry["version_id"]
            blob = legacy_blobs.get(vid)
            if blob is not None:
                write_bytes_fn(version_snapshot_path(pid, vid, error_cls), blob)

    write_fn(version_index_path(pid), entries)

    if migrated_legacy:
        with contextlib.suppress(FileNotFoundError):
            patiently(legacy_path.unlink)

    surviving_ids = {e["version_id"] for e in entries}
    for old in pruned:
        vid = old["version_id"]
        if vid not in surviving_ids:
            with contextlib.suppress(FileNotFoundError, OSError):
                patiently(version_snapshot_path(pid, vid, error_cls).unlink)

    return entries


def delete_versions_dir(pid: str) -> None:
    vdir = versions_dir(pid)
    with contextlib.suppress(FileNotFoundError):
        patiently(lambda: shutil.rmtree(vdir))
