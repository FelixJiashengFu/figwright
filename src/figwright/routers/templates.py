"""Template previews drawn in the current style, and the PRISMA arithmetic check."""

from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter, Request
from fastapi.responses import Response

from .. import plot, render
from ..builders import BUILDERS
from ..builders.prisma import prisma_check, prisma_problems
from ..examples import TEMPLATE_FORMS
from ..lint import autofix
from ..scene import normalize_scene
from .common import ApiError, call, read_json, resolve_lang, resolve_theme

router = APIRouter()

_TEMPLATES = {tpl["id"]: tpl for tpl in TEMPLATE_FORMS if tpl["type"] in ("builder", "plot")}


@lru_cache(maxsize=512)
def template_svg(tid: str, theme: str | None, lang: str) -> bytes:
    """The figure a template produces, exactly as it lands on the canvas."""
    tpl = _TEMPLATES[tid]
    if tpl["type"] == "plot":
        spec = {**tpl["spec"], **tpl.get("labels", {}).get(lang, {})}
        return plot.render_plot(plot.load_table("template.csv", tpl["csv"].encode("utf-8")), spec, theme, "svg")[0]
    scene = normalize_scene(BUILDERS[tpl["kind"]](tpl["content"][lang], theme))
    scene, _fixes = autofix(scene, snap=False)
    return render.render_svg(scene, include_notes=False, embed_scene=False).encode("utf-8")


@router.get("/api/templates/{tid}/preview.svg")
async def template_preview(tid: str, theme: str = "", lang: str = "zh") -> Response:
    if tid not in _TEMPLATES:
        raise ApiError(404, "bad_template", "Unknown template.")
    svg = await call(template_svg, tid, resolve_theme(theme), resolve_lang(lang))
    # The page adds the version to the address, so an update is never hidden by the cache.
    return Response(svg, media_type="image/svg+xml", headers={
        "Content-Security-Policy": "default-src 'none'; img-src data:; style-src 'unsafe-inline'",
        "Cache-Control": "private, max-age=604800",
    })


@router.post("/api/prisma/check")
async def api_prisma_check(request: Request) -> dict:
    """Derived counts and anything that does not add up, without drawing the diagram.

    ``checked`` is how many sums were compared; ``problems`` are entries that keep the diagram from being drawn.
    """
    content = (await read_json(request)).get("content")
    if not isinstance(content, dict):
        raise ApiError(400, "bad_content", "The template content must be a JSON object.")

    def work() -> dict:
        problems = prisma_problems(content)
        if problems:
            return {"numbers": {}, "warnings": problems, "problems": len(problems), "checked": 0}
        numbers, warnings = prisma_check(content)
        checked = numbers.pop("checked")
        return {"numbers": {k: v for k, v in numbers.items() if isinstance(v, int)}, "warnings": warnings, "problems": 0, "checked": checked}

    return await call(work)
