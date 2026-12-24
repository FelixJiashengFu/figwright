"""Shared helpers for the deterministic layout builders."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import Any

from ..icons import ICONS, match_icon
from ..scene import new_scene
from ..text import LINE_HEIGHT, is_wide, text_block_size
from ..themes import get_theme, label_color, template_radius

MARGIN = 40.0


def has_cjk(*texts: Any) -> bool:
    return any(is_wide(ch) for t in texts if isinstance(t, str) for ch in t)


def clean(value: Any, limit: int = 400) -> str:
    """Coerce model output to a tidy single string."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        value = "\n".join(clean(v, limit) for v in value)
    s = str(value).replace("\r\n", "\n").replace("\r", "\n").strip()
    s = re.sub(r"[ \t]+", " ", s)
    return s[:limit]


def as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def slug(value: Any, fallback: str) -> str:
    s = re.sub(r"[^\w\-]", "_", str(value or "")).strip("_")[:32]
    return s or fallback


def names(items: Iterable[Any], once: bool = False) -> str:
    """The first three different items for a message, and how many more there are: ``'a', 'b', 'c' and 4 more``.

    An item that comes again counts again, or the number of things left out would be too small.
    With ``once``, for types and icons, it does not.
    """
    texts = [" ".join(clean(item, 10_000).split()) for item in items]
    different = list(dict.fromkeys(texts))
    shown = [repr(t if len(t) <= 32 else t[:31].rstrip() + "…") for t in different[:3]]
    more = len(different if once else texts) - len(shown)
    return ", ".join(shown) + (f" and {more} more" if more else "")


def pick_icon(name: Any, text: str, default: str = "gear") -> str:
    n = str(name or "").strip().lower()
    if n in ICONS:
        return n
    return match_icon(f"{n} {text}", default=default) or default


class Canvas:
    """Accumulates nodes and edges with automatic ids and theme lookups.

    Whatever a builder leaves out, cuts or changes goes into ``notes``, one line for each kind
    of change; ``finish`` hands them over as ``scene["meta"]["warnings"]``.
    """

    def __init__(self, theme: str | None, kind: str, title: Any = "", limit: int | None = None) -> None:
        self.notes: list[str] = []
        self._cut: dict[int, list[str]] = {}
        self._icons: list[str] = []
        self.scene = new_scene(theme=theme, kind=kind, title=title if limit is None else self.text(title, limit))
        self.style = self.scene["style"]
        self.t = get_theme(self.style["theme"])
        self.taken: set[str] = set()  # ids that an automatic one must not repeat
        self._n = 0
        self._e = 0

    # -- theme shortcuts ---------------------------------------------------------
    def soft(self, i: int) -> str:
        return self.t["soft"][i % len(self.t["soft"])]

    def strong(self, i: int) -> str:
        return self.t["strong"][i % len(self.t["strong"])]

    def on_strong(self, i: int) -> str:
        return label_color(self.strong(i))

    @property
    def bg(self) -> str:
        return self.t["bg"]

    @property
    def ink(self) -> str:
        return self.t["ink"]

    @property
    def muted(self) -> str:
        return self.t["muted"]

    @property
    def line(self) -> str:
        return self.t["line"]

    @property
    def panel(self) -> str:
        return self.t["panel"]

    # -- reading content -----------------------------------------------------------
    def note(self, text: str, when: Any = True) -> None:
        """Tell the user ``text``; with a list of what it is about, only when that list has something in it."""
        if when:
            self.notes.append(text)

    def text(self, value: Any, limit: int, name: str = "") -> str:
        """``clean`` that remembers what it had to cut; ``name`` is what to call a long text in the message."""
        full = clean(value, 10**7)
        if len(full) > limit:
            self._cut.setdefault(limit, []).append(name or full)
        return full[:limit]

    def icon(self, name: Any, text: str, default: str = "gear") -> str:
        """The icon called ``name``, or the best match for the words when there is none of that name."""
        icon = pick_icon(name, text, default)
        if name and str(name).strip().lower() not in ("", *ICONS):
            self._icons.append(f"{name} → {icon}")
        return icon

    def box_id(self, given: str, fallback: str) -> str:
        """The id in the scene for a box that was given this one: tidied, and different from all others."""
        nid = slug(given, fallback)
        while nid in self.taken:
            nid += "_"
        self.taken.add(nid)
        return nid

    def links(self, value: Any, ids: dict[str, list[str]], says: Callable[[dict], tuple[str, ...]]) -> list[tuple[str, str, dict]]:
        """The connections that can be drawn, as ``(from, to, what was given)``.

        ``ids`` has the boxes for each id or name a connection may use. ``says`` gives what the
        figure would show of a connection, in words: only a second one that says something else is a loss.
        """
        kept: dict[tuple[str, str], tuple[str, ...]] = {}
        out: list[tuple[str, str, dict]] = []
        open_ended, unknown, shared, loops, repeated = 0, [], [], [], []
        for raw in as_list(value):
            a, b = (raw.get("from", raw.get("source")), raw.get("to", raw.get("target"))) if isinstance(raw, dict) else (None, None)
            if a in (None, "") or b in (None, ""):
                open_ended += 1
                continue
            a, b = str(a), str(b)
            boxes = [ids.get(end, []) for end in (a, b)]
            if not all(boxes):
                unknown.append(f"{a} → {b}")
                continue
            shared += [end for end, found in zip((a, b), boxes, strict=True) if len(found) > 1]
            pair = (boxes[0][-1], boxes[1][-1])
            if pair[0] == pair[1]:
                loops.append(a)
                continue
            said = says(raw)
            if pair in kept:
                if said != kept[pair]:
                    detail = ", ".join(filter(None, said))
                    repeated.append(f"{a} → {b} ({detail})" if detail else f"{a} → {b}")
                continue
            kept[pair] = said
            out.append((*pair, raw))
        self.note(f"Connections without both ends were left out: {open_ended}. Each needs a \"from\" and a \"to\".", open_ended)
        self.note(f"Connections to an unknown id were left out: {names(unknown)}. Check the ids.", unknown)
        self.note(f"Connections from a box to itself were left out: {names(loops)}.", loops)
        self.note(f"Only the first connection from one box to another is drawn; left out: {names(repeated)}.", repeated)
        self.note(f"Ids used by more than one box: {names(shared, once=True)}. Their connections go to the last of these boxes.", shared)
        return out

    # -- building ------------------------------------------------------------------
    def add(self, type_: str, x: float, y: float, w: float, h: float, id: str | None = None, **props: Any) -> str:
        self._n += 1
        while id is None and f"n{self._n}" in self.taken:
            self._n += 1
        nid = id or f"n{self._n}"
        node = {"id": nid, "type": type_, "x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1)}
        role = props.get("role", "")
        radius = template_radius(role, self.t)
        if radius is not None:
            props.setdefault("rx", radius)
        if role == "title" and self.t.get("left"):
            props.setdefault("align", "left")
        node.update({k: v for k, v in props.items() if v is not None and v != ""})
        self.scene["nodes"].append(node)
        return nid

    def edge(self, a: Any, b: Any, **props: Any) -> str:
        self._e += 1
        eid = f"e{self._e}"
        edge = {"id": eid, "from": a, "to": b, "head": props.pop("head", "arrow")}
        edge.update({k: v for k, v in props.items() if v is not None and v != "" and v is not False})
        self.scene["edges"].append(edge)
        return eid

    def text_size(self, text: str, max_w: float, fs: float, bold: bool = False) -> tuple[float, float]:
        w, h, _lines = text_block_size(text, max_w, fs, bold)
        return w, h

    def title(self, text: str, width: float, y: float = MARGIN - 8, fs: float = 24) -> float:
        """Add a centred title; returns the y coordinate below it."""
        text = clean(text, 240)
        if not text:
            return y
        _w, h = self.text_size(text, width - 2 * MARGIN, fs, True)
        self.add("text", MARGIN, y, width - 2 * MARGIN, h + 4, id="title", text=text, fontSize=fs, fontWeight="bold", color=self.ink, role="title")
        return y + h + 22

    def finish(self, width: float, height: float) -> dict:
        self.scene["width"] = round(max(200.0, width), 1)
        self.scene["height"] = round(max(160.0, height), 1)
        self.note(f"Unknown icons were replaced: {names(self._icons, once=True)}.", self._icons)
        for limit, texts in self._cut.items():
            self.note(f"Text over {limit} characters was cut: {names(texts)}. Shorten it to show all of it.")
        if self.notes:
            self.scene["meta"]["warnings"] = self.notes
        return self.scene


def line_height(fs: float) -> float:
    return fs * LINE_HEIGHT
