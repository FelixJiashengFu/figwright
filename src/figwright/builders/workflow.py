"""Experimental workflow: a row (or serpentine) of numbered icon cards."""

from __future__ import annotations

import math

from .common import MARGIN, Canvas, as_list, clean, names

CARD_W = 190.0
ICON = 64.0
GAP_X = 58.0
GAP_Y = 62.0
MAX_STEPS = 12


def _per_row(n: int) -> int:
    if n <= 5:
        return n
    if n <= 8:
        return math.ceil(n / 2)
    return 4


def build_workflow(content: dict, theme: str | None = None) -> dict:
    """Build from ``{"title": ..., "steps": [{"title", "detail", "icon"}]}``."""
    c = Canvas(theme, "workflow", content.get("title"), 160)
    steps: list[dict] = []
    no_title: list[str] = []
    beyond: list[str] = []
    for i, raw in enumerate(as_list(content.get("steps"))):
        if not isinstance(raw, dict):
            raw = {"title": raw}
        given = raw.get("title") or raw.get("name") or raw.get("text")
        if not clean(given):
            if any(raw.values()):
                no_title.append(clean(raw.get("detail") or raw.get("description")) or f"#{i + 1}")
            continue
        if len(steps) == MAX_STEPS:
            beyond.append(given)
            continue
        title = c.text(given, 80)
        detail = c.text(raw.get("detail") or raw.get("description"), 160)
        steps.append({"title": title, "detail": detail, "icon": c.icon(raw.get("icon"), f"{title} {detail}")})
    if not steps:
        raise ValueError("The workflow has no steps.")
    c.note(f"Steps without a title were left out: {names(no_title)}.", no_title)
    c.note(f"A workflow holds {MAX_STEPS} steps; left out: {names(beyond)}.", beyond)

    fs = float(c.style["fontSize"])
    fs_detail = 13.0
    inner = CARD_W - 24
    title_h = max(c.text_size(s["title"], inner, fs, True)[1] for s in steps)
    detail_h = max((c.text_size(s["detail"], inner, fs_detail)[1] for s in steps if s["detail"]), default=0.0)
    card_h = 18 + ICON + 12 + title_h + ((6 + detail_h) if detail_h else 0) + 16

    n = len(steps)
    per_row = _per_row(n)
    rows = math.ceil(n / per_row)
    width = 2 * MARGIN + per_row * CARD_W + (per_row - 1) * GAP_X
    width = max(width, 460.0 if c.scene["title"] else 0.0)
    top = c.title(c.scene["title"], width) if c.scene["title"] else MARGIN
    left = (width - (per_row * CARD_W + (per_row - 1) * GAP_X)) / 2.0

    for i, s in enumerate(steps):
        r, col = divmod(i, per_row)
        if r % 2 == 1:
            col = per_row - 1 - col
        x = left + col * (CARD_W + GAP_X)
        y = top + r * (card_h + GAP_Y)
        k = i
        g = f"s{i + 1}"
        c.add("rect", x, y, CARD_W, card_h, id=g, fill=c.bg, stroke=c.strong(k), group=g, role="card")
        c.add("icon", x + (CARD_W - ICON) / 2, y + 18, ICON, ICON, icon=s["icon"], fill=c.soft(k), accent=c.strong(k), group=g)
        # Accents differ too much in lightness for one number colour, so the accent is the ring around it.
        c.add("ellipse", x + 10, y + 10, 28, 28, fill=c.soft(k), stroke=c.strong(k), text=str(i + 1), color=c.ink, fontWeight="bold", fontSize=14, group=g, role="step-number")
        ty = y + 18 + ICON + 12
        c.add("text", x + 12, ty, inner, title_h, text=s["title"], fontWeight="bold", valign="top", group=g)
        if s["detail"]:
            c.add("text", x + 12, ty + title_h + 6, inner, detail_h, text=s["detail"], fontSize=fs_detail, color=c.muted, valign="top", group=g)

    for i in range(n - 1):
        same_row = i // per_row == (i + 1) // per_row
        props = {"width": 2.5}
        if not same_row:
            props.update(routing="elbow", fromSide="bottom", toSide="top")
        c.edge(f"s{i + 1}", f"s{i + 2}", **props)

    height = top + rows * card_h + (rows - 1) * GAP_Y + MARGIN
    return c.finish(width, height)
