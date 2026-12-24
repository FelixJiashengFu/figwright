"""Academic poster: header band and sections flowed into columns (A-series portrait)."""

from __future__ import annotations

import re
from typing import Any

from .common import Canvas, as_list, clean, names

WIDTH = 1000.0
MIN_HEIGHT = 1414.0  # A-series aspect ratio (1 : sqrt 2)
SIDE = 30.0
COL_GAP = 24.0
SEC_GAP = 22.0
HEAD_H = 40.0
FIG_H = 190.0
MAX_COLUMNS = 4
_LINK = re.compile(r"\s*(data:image/|https?://)", re.IGNORECASE)
_EMBEDDED = re.compile(r"\s*data:image/(?!svg)", re.IGNORECASE)  # the pictures that scene.normalize_node keeps


def _figures(c: Canvas, value: Any) -> list[dict]:
    """A section's figure slots: ``true`` (empty placeholder), a caption, ``{"href", "caption"}``, or a list of these."""
    if isinstance(value, (list, tuple)):
        return [figure for item in value for figure in _figures(c, item)]
    if value in (None, False, ""):
        return []
    if isinstance(value, dict):
        href = value.get("href") if isinstance(value.get("href"), str) else ""
        return [{"href": href, "caption": c.text(value.get("caption"), 200)}]
    if isinstance(value, str):
        if _LINK.match(value):
            return [{"href": value, "caption": ""}]
        return [{"href": "", "caption": c.text(value, 200)}]
    return [{"href": "", "caption": ""}]


def build_poster(content: dict, theme: str | None = None) -> dict:
    """Build from ``{"title", "authors", "affiliations", "sections": [{"heading", "body", "figure"}], "columns", "contact"}``."""
    c = Canvas(theme, "poster", content.get("title"), 240)
    sections: list[dict] = []
    empty: list[str] = []
    linked: list[str] = []
    for i, raw in enumerate(as_list(content.get("sections"))):
        fields = raw if isinstance(raw, dict) else {}
        heading = c.text(fields.get("heading") or fields.get("title"), 80)
        body = c.text(fields.get("body") or fields.get("text") or fields.get("content"), 2400, heading)
        figures = _figures(c, fields.get("figure"))
        if heading or body or figures:
            sections.append({"heading": heading, "body": body, "figures": figures})
            linked += [f["href"] for f in figures if f["href"] and not _EMBEDDED.match(f["href"])]
        elif any(fields.values()) or (raw and not fields):
            empty.append(f"#{i + 1}")
    if not sections:
        raise ValueError("The poster has no sections.")
    c.note(f"Sections without a heading, text or figure were left out: {names(empty)}.", empty)
    c.note(f"Only pictures inside the file are drawn, so these figures are empty boxes: {names(linked)}. Add the pictures in the editor.", linked)
    asked = content.get("columns")
    try:
        columns_asked = float(asked or 0)
    except (TypeError, ValueError, OverflowError):
        columns_asked = -1.0
    if columns_asked in range(1, MAX_COLUMNS + 1):
        ncol = int(columns_asked)
    else:
        ncol = 2 if len(sections) <= 4 else 3
        if columns_asked:
            c.note(f"A poster has 1 to {MAX_COLUMNS} columns: {clean(asked, 40)!r} was not used, {ncol} were drawn.")

    title = c.scene["title"] or "Untitled poster"
    authors = c.text(content.get("authors"), 300)
    affiliations = c.text(content.get("affiliations") or content.get("affiliation"), 300)

    # ---- header ------------------------------------------------------------------
    tw = WIDTH - 2 * 60
    _w, title_h = c.text_size(title, tw, 34, True)
    _w, auth_h = c.text_size(authors, tw, 18) if authors else (0, 0.0)
    _w, aff_h = c.text_size(affiliations, tw, 14) if affiliations else (0, 0.0)
    header_h = 34 + title_h + (10 + auth_h if authors else 0) + (6 + aff_h if affiliations else 0) + 30
    c.add("rect", 0, 0, WIDTH, header_h, id="header", fill=c.strong(0), stroke="none", rx=0, role="header")
    y = 34.0
    c.add("text", 60, y, tw, title_h, id="title", text=title, fontSize=34, fontWeight="bold", color=c.on_strong(0), valign="top", role="title")
    y += title_h
    if authors:
        y += 10
        c.add("text", 60, y, tw, auth_h, id="authors", text=authors, fontSize=18, color=c.on_strong(0), valign="top")
        y += auth_h
    if affiliations:
        y += 6
        c.add("text", 60, y, tw, aff_h, id="affiliations", text=affiliations, fontSize=14, color=c.on_strong(0), opacity=0.85, valign="top")

    # ---- sections ------------------------------------------------------------------
    col_w = (WIDTH - 2 * SIDE - (ncol - 1) * COL_GAP) / ncol
    body_top = header_h + 30
    avail = MIN_HEIGHT - body_top - 70

    def flow(fs_body: float) -> tuple[list[list[dict]], float]:
        """Measure every section at this font size and pour them into columns."""
        for s in sections:
            _w, s["body_h"] = c.text_size(s["body"], col_w - 32, fs_body) if s["body"] else (0, 0.0)
            s["h"] = HEAD_H + 12 + s["body_h"] + len(s["figures"]) * (FIG_H + 12) + 18
        total = sum(s["h"] for s in sections) + SEC_GAP * (len(sections) - 1)
        target = total / ncol
        cols: list[list[dict]] = [[] for _ in range(ncol)]
        ci, run = 0, 0.0
        for idx, s in enumerate(sections):
            remaining_cols = ncol - ci - 1
            remaining_secs = len(sections) - idx
            # Move on once the column is full enough, but never strand later columns empty-handed.
            if cols[ci] and remaining_cols > 0 and (run + s["h"] / 2 > target or remaining_secs <= remaining_cols):
                ci += 1
                run = 0.0
            cols[ci].append(s)
            run += s["h"] + SEC_GAP
        tallest = max(sum(s["h"] for s in col) + SEC_GAP * max(0, len(col) - 1) for col in cols)
        return cols, tallest

    # Use the largest body size (up to 21 px) that still fits one A-series page.
    fs_body = 21.0
    columns, tallest = flow(fs_body)
    while tallest > avail and fs_body > 14.0:
        fs_body -= 1.0
        columns, tallest = flow(fs_body)
    column_h = max(tallest, min(avail, tallest * 1.6))

    k = 0
    for ci, col in enumerate(columns):
        x = SIDE + ci * (col_w + COL_GAP)
        y = body_top
        used = sum(s["h"] for s in col) + SEC_GAP * max(0, len(col) - 1)
        # Spread the slack so that every column ends on the same line; figures get most of it.
        slack = max(0.0, column_h - used)
        figs = sum(len(s["figures"]) for s in col)
        fig_h = FIG_H + (slack / figs if figs else 0.0)
        for s in col:
            h = s["h"] + (len(s["figures"]) * (slack / figs) if figs else slack / max(1, len(col)))
            g = f"sec{k + 1}"
            c.add("rect", x, y, col_w, h, id=g, fill=c.bg, stroke=c.soft(k), group=g, role="section")
            c.add("rect", x, y, col_w, HEAD_H, fill=c.soft(k), stroke="none", text=s["heading"], fontSize=18, fontWeight="bold", align="left", color=c.ink, group=g, role="section-heading")
            cy = y + HEAD_H + 12
            if s["body"]:
                c.add("text", x + 16, cy, col_w - 32, s["body_h"], text=s["body"], fontSize=fs_body, align="left", valign="top", group=g)
                cy += s["body_h"] + 12
            for fig in s["figures"]:
                cap_h = 0.0
                if fig["caption"]:
                    cap_h = c.text_size(fig["caption"], col_w - 32, 13)[1] + 6
                c.add("image", x + 16, cy, col_w - 32, max(40.0, fig_h - cap_h), href=fig["href"], name=fig["caption"] or s["heading"], group=g, role="figure")
                if fig["caption"]:
                    c.add("text", x + 16, cy + fig_h - cap_h + 4, col_w - 32, cap_h - 4, text=fig["caption"], fontSize=13, color=c.muted, valign="top", group=g)
                cy += fig_h + 12
            y += h + SEC_GAP
            k += 1

    height = max(MIN_HEIGHT, body_top + column_h + 70)
    if tallest > avail:
        c.note(f"The sections do not fit on one sheet even at the smallest text size, so the page is {max(1, round(100 * (height / MIN_HEIGHT - 1)))}% taller than A-series paper. Shorten the text or take out a figure.")
    contact = c.text(content.get("contact"), 200)
    c.add("rect", SIDE, height - 46, WIDTH - 2 * SIDE, 2, fill=c.soft(0), stroke="none", rx=0, role="rule")
    if contact:
        c.add("text", SIDE, height - 38, WIDTH - 2 * SIDE, 22, id="contact", text=contact, fontSize=13, color=c.muted)
    return c.finish(WIDTH, height)
