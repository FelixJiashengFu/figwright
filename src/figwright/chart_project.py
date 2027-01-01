"""Portable chart projects. A project never requests a file, URL or provider."""

from __future__ import annotations

import hashlib
import json
import re

from . import __version__, plot
from .plot import PlotError
from .themes import DEFAULT_THEME, THEMES

SUFFIX = ".fwchart.json"
MAX_BYTES = 40 * 1024 * 1024  # Leave room for JSON escaping of the 20 MiB table.
_SCHEMA = 1
_MAX_SETTINGS = 256 * 1024


def is_project(filename: str, data: bytes = b"") -> bool:
    """Recognize browser duplicate names and renamed projects without guessing from table cells."""
    name = filename.lower()
    if not name.endswith(".json"):
        return False
    if re.search(r"\.fwchart(?: (?:\(\d+\)|\d+))?\.json$", name):
        return True
    # Our writer always puts the app marker first. Avoid decoding large tables
    # here. Only parse ambiguous, reordered objects to distinguish nested keys.
    if re.match(rb'^(?:\xef\xbb\xbf)?\s*\{\s*"app"\s*:\s*"figwright-chart"\s*[,}]', data):
        return True
    if b'"figwright-chart"' not in data or not re.match(rb'^(?:\xef\xbb\xbf)?\s*\{', data):
        return False
    try:
        candidate = json.loads(data.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        return False
    return isinstance(candidate, dict) and candidate.get("app") == "figwright-chart"


def _encode(value, *, pretty: bool = False) -> bytes:
    try:
        return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2 if pretty else None).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        raise PlotError("Invalid text or number in this chart project.") from None


def _check_size(size: int) -> None:
    if size > MAX_BYTES:
        raise PlotError("The chart project exceeds 40 MiB. Use a smaller table.")


def _validate(project: dict, *, opening: bool):
    """Validate projects before import and export. Never substitute a missing column on load."""
    if not isinstance(project, dict) or project.get("app") != "figwright-chart":
        raise PlotError("Choose a Figwright chart project (.fwchart.json).")
    if type(project.get("schema")) is not int or project["schema"] != _SCHEMA:
        raise PlotError("Unsupported chart project schema. Check your Figwright version.")
    version = project.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"[a-zA-Z0-9.+-]{1,64}", version):
        raise PlotError("The chart project has no valid Figwright version.")
    theme = project.get("theme")
    if not isinstance(theme, str) or theme not in THEMES:
        raise PlotError("Unknown theme in the chart project.")
    source = project.get("source")
    if not isinstance(source, str) or len(source) > 1024 or any(ord(c) < 32 for c in source):
        raise PlotError("Use a single line of up to 1024 characters for the chart source.")
    csv = project.get("csv")
    if not isinstance(csv, str) or not csv.strip():
        raise PlotError("The chart project needs a table.")
    try:
        data = csv.encode("utf-8")
    except UnicodeError:
        raise PlotError("The chart table contains invalid Unicode.") from None
    digest = hashlib.sha256(data).hexdigest()
    if opening and digest != project.get("csv_sha256"):
        raise PlotError("The table checksum does not match. Reopen the original project or import the CSV separately.")
    project["csv_sha256"] = digest

    spec = project.get("spec")
    if not isinstance(spec, dict) or len(_encode([source, spec])) > _MAX_SETTINGS:
        raise PlotError("Missing or oversized chart settings.")
    df = plot.load_table("chart.csv", data)
    try:
        normalized = plot.normalize_spec(spec, df)
    except PlotError:
        raise
    except (TypeError, OverflowError, ValueError, RecursionError):
        raise PlotError("Invalid chart settings.") from None
    if normalized["unknown"] or spec.get("unknown"):
        raise PlotError("Fix unknown columns before saving or opening this chart project.")
    if len(_encode([source, normalized])) > _MAX_SETTINGS:
        raise PlotError("The resolved chart settings are too large. Use shorter column names.")
    expected_spec = {
        "filters": [],
        "facet_col": None,
        "facet_row": None,
        "facet_wrap": 3,
        "facet_scales": "fixed",
        **spec,
    }
    if opening and normalized != expected_spec:
        raise PlotError("The saved chart settings no longer match this table or this version of Figwright.")
    project["spec"] = normalized
    return df


def dumps(csv: str, spec: dict, theme: str | None = None, source: str | None = None) -> bytes:
    """Freeze the effective theme and normalized spec alongside the chart's full CSV."""
    project = {
        "app": "figwright-chart", "schema": _SCHEMA, "version": __version__,
        "theme": DEFAULT_THEME if theme is None else theme,
        "source": "" if source is None else source,
        "spec": spec, "csv": csv,
    }
    _validate(project, opening=False)
    data = _encode(project, pretty=True)
    _check_size(len(data))
    return data


def loads(data: bytes):
    """Read a local project. Return the validated DataFrame and project metadata."""
    _check_size(len(data))
    try:
        project = json.loads(data.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise PlotError("The chart project is not valid UTF-8 JSON.") from None
    return _validate(project, opening=True), project
