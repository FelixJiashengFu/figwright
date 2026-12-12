"""Render a bounded set of SVG proofs without attaching project data."""

from __future__ import annotations

import hashlib
import io
import json
from zipfile import ZIP_DEFLATED, ZipFile

from . import __version__, plot, render
from .export_share import ExportError
from .scene import normalize_scene, without_notes
from .themes import THEMES, retheme

MAX_THEMES = 6
MAX_BYTES = 64 * 1024 * 1024


def svg_proofs(names: list[str], *, scene: dict | None = None, table=None, spec: dict | None = None) -> bytes:
    """Build each proof from the original, never from a previous colour mapping."""
    if not isinstance(names, list) or not 1 <= len(names) <= MAX_THEMES:
        raise ExportError(f"Choose between 1 and {MAX_THEMES} themes.")
    if any(not isinstance(key, str) or key not in THEMES for key in names) or len(set(names)) != len(names):
        raise ExportError("The themes must be distinct entries from the style gallery.")
    if (scene is None) == (table is None):
        raise ExportError("Choose one figure or table for the proofs.")
    if scene is not None:
        scene = without_notes(scene)
    else:
        spec = {**(spec or {}), "palette": "theme", "colors": []}

    buffer = io.BytesIO()
    kind = "chart" if table is not None else "figure"
    entries = []
    size = 0
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED, compresslevel=3) as archive:
        for i, key in enumerate(names, start=1):
            if scene is not None:
                variant = normalize_scene(retheme(scene, key))
                svg = render.render_svg(variant, include_notes=False, embed_scene=False).encode("utf-8")
            else:
                svg, _ = plot.render_plot(table, spec, key, "svg")
            size += len(svg)
            if size > MAX_BYTES:
                raise ExportError("The SVG proofs exceed 64 MiB. Choose fewer styles or reduce the input size.")
            filename = f"{i:02}-{key}.svg"
            archive.writestr(filename, svg)
            entries.append({"file": filename, "theme": key, "sha256": hashlib.sha256(svg).hexdigest()})
        manifest = {"figwright": __version__, "kind": kind, "proofs": entries}
        archive.writestr("manifest.json", json.dumps(manifest, indent=2) + "\n")
    return buffer.getvalue()
