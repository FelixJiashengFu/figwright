"""Deterministic layout builders.

Each builder turns *semantic* content (steps, entities, sections...) into a
finished scene. A language model only has to decide what the figure says; the
arithmetic of where things go is done here, which is far more reliable.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps

from .abstract import build_abstract
from .flowchart import build_flowchart
from .pathway import build_pathway
from .poster import build_poster
from .prisma import build_prisma
from .workflow import build_workflow


def _for_objects(build: Callable[..., dict]) -> Callable[..., dict]:
    """``build``, with a message instead of a crash for a JSON file or a model's answer that is no object."""

    @wraps(build)
    def checked(content: dict, theme: str | None = None) -> dict:
        if not isinstance(content, dict):
            raise ValueError("The template content must be a JSON object.")  # noqa: TRY004
        return build(content, theme)

    return checked


BUILDERS: dict[str, Callable[..., dict]] = {
    "flowchart": _for_objects(build_flowchart),
    "workflow": _for_objects(build_workflow),
    "pathway": _for_objects(build_pathway),
    "abstract": _for_objects(build_abstract),
    "poster": _for_objects(build_poster),
    "prisma": _for_objects(build_prisma),
}

__all__ = ["BUILDERS", "build_abstract", "build_flowchart", "build_pathway", "build_poster", "build_prisma", "build_workflow"]
