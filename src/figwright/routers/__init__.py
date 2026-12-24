"""Domain-scoped FastAPI routers for the Figwright HTTP server."""

from __future__ import annotations

from .basics import router as basics_router
from .charts import router as charts_router
from .generation import router as generation_router
from .imagelab import router as imagelab_router
from .projects import router as projects_router
from .scene import router as scene_router
from .templates import router as templates_router

ALL_ROUTERS = (
    basics_router,
    generation_router,
    scene_router,
    charts_router,
    imagelab_router,
    projects_router,
    templates_router,
)

__all__ = [
    "ALL_ROUTERS",
    "basics_router",
    "charts_router",
    "generation_router",
    "imagelab_router",
    "projects_router",
    "scene_router",
    "templates_router",
]
