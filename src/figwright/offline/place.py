"""Putting a new step into a figure that is already laid out.

The step is a copy of the one beside it with a new label. Whatever lies beyond
it moves along to make room, and the connector it lands on is led through it.
"""

from __future__ import annotations

from typing import Any

from ..builders.common import pick_icon
from ..lint import text_fit

_SPAN = {"x": "w", "y": "h"}


def label_of(node: dict) -> str:
    """What a person would call the node."""
    return " ".join(str(node.get("text") or node.get("name") or node["id"]).split())[:60]


def unit_of(scene: dict, node: dict) -> tuple[list[dict], dict]:
    """The nodes that belong together, and the one connectors hold: a card with its icon, number and label, or just the node."""
    group = node.get("group")
    members = [n for n in scene.get("nodes") or [] if group and n.get("group") == group]
    card = next((n for n in members if n["id"] == group or n.get("role") in ("card", "panel")), None)
    return (members, card) if card else ([node], node)


def _reach(nodes: list[dict], axis: str) -> tuple[float, float]:
    return min(n[axis] for n in nodes), max(n[axis] + n[_SPAN[axis]] for n in nodes)


def _centre(nodes: list[dict], axis: str) -> float:
    return sum(_reach(nodes, axis)) / 2


class Placing:
    def __init__(self, scene: dict) -> None:
        self.scene = scene
        self.nodes: list[dict] = scene.get("nodes") or []
        self.by_id = {n["id"]: n for n in self.nodes}
        self.edges = [e for e in scene.get("edges") or [] if isinstance(e.get("from"), str) and isinstance(e.get("to"), str)]
        self.used = {*self.by_id, *(e["id"] for e in scene.get("edges") or [])}

    def insert(self, place: dict, label: str, before: bool) -> tuple[list[dict], list[str]]:
        """Operations for a step called ``label`` next to ``place``, or the names to choose from when several connectors qualify.

        Both are empty when nothing connects ``place`` to the rest of the figure.
        """
        unit, anchor = unit_of(self.scene, place)
        here, there = ("to", "from") if before else ("from", "to")
        ids = {n["id"] for n in unit}
        ways = [e for e in self.edges if e[here] in ids and e[there] not in ids]
        back = [e for e in self.edges if e[there] in ids and e[here] not in ids]
        if len(ways) > 1:
            return [], [self.name(e[there]) for e in ways]
        if self.edges and not ways and not back:  # a heading beside the steps, say
            return [], []
        way = ways[0] if ways else None
        guide = way or (back[0] if back else None)
        axis, side = self.flow(guide)
        # An arrow that returns to an earlier step does not show which way the figure runs.
        loop = bool(way and back and not before and (ahead := self.flow(back[0]))[1] != side and ahead[0] == axis)
        if loop:
            side = -side
        beside, side = (unit_of(self.scene, self.by_id[way["from"]])[0], side) if before and way else (unit, -side if before else side)

        look = self.look(place, anchor, way, there)
        number = next((int(n["text"]) for n in unit if n.get("role") == "step-number" and str(n.get("text")).isdecimal()), None)
        number = None if number is None else number + (0 if before else 1)
        copies, new_id = self.copy(look, label, number)
        size = _reach(copies, axis)[1] - _reach(copies, axis)[0]
        start, ops = self.room(beside, axis, side, size, [self.by_id[guide[end]] for end in ("from", "to")] if guide else [])
        across = "y" if axis == "x" else "x"
        shift = {axis: start - _reach(copies, axis)[0], across: _centre(beside, across) - _centre(copies, across)}
        for n in copies:
            n["x"], n["y"] = round(n["x"] + shift["x"], 1), round(n["y"] + shift["y"], 1)
        added = [{"op": "add_node", "node": n} for n in copies]
        if number is not None:
            later = [n for n in self.nodes if n.get("role") == "step-number" and str(n.get("text")).isdecimal() and int(n["text"]) >= number]
            ops += [{"op": "update", "id": n["id"], "set": {"text": str(int(n["text"]) + 1)}} for n in later]
        return added + self.connect(anchor["id"], new_id, way, back, loop, before) + ops + self.canvas(ops, copies), []

    def name(self, ident: str) -> str:
        node = self.by_id[ident]
        unit = unit_of(self.scene, node)[0]
        return label_of(node if node.get("text") else next((n for n in unit if n.get("text") and n.get("role") != "step-number"), node))

    def flow(self, edge: dict | None) -> tuple[str, int]:
        """The direction a connector runs in; downwards when there is none to go by."""
        if edge is None:
            return "y", 1
        run = {a: _centre([self.by_id[edge["to"]]], a) - _centre([self.by_id[edge["from"]]], a) for a in "xy"}
        axis = "y" if abs(run["y"]) >= abs(run["x"]) else "x"
        return axis, 1 if run[axis] >= 0 else -1

    def look(self, place: dict, anchor: dict, way: dict | None, there: str) -> tuple[list[dict], dict, dict]:
        """``(nodes, the one connectors hold, the one with the label)`` to copy. A start, an end or a decision is not the pattern for a step."""
        if place is not anchor or anchor.get("type") not in ("pill", "diamond"):
            unit = unit_of(self.scene, anchor)[0]
            words = place if place is not anchor or place.get("text") else next((n for n in unit if n.get("text") and n.get("role") != "step-number"), anchor)
            return unit, anchor, words
        steps = [n for n in ([self.by_id[way[there]]] if way else []) + self.nodes if n.get("type") == "rect" and n.get("text") and unit_of(self.scene, n)[0] == [n]]
        plain = steps[0] if steps else {**{k: v for k, v in anchor.items() if k != "role"}, "type": "rect"}
        return [plain], plain, plain

    def copy(self, look: tuple[list[dict], dict, dict], label: str, number: int | None) -> tuple[list[dict], str]:
        unit, anchor, words = look
        copies, new_id, k = [], "", len(self.nodes)
        for n in unit:
            if n is not anchor and n is not words and n.get("type") != "icon" and n.get("role") != "step-number":
                continue  # a description belongs to the step it was written for
            k += 1
            while f"n{k}" in self.used:
                k += 1
            new: dict[str, Any] = {**{key: v for key, v in n.items() if key not in ("locked", "group", "name")}, "id": f"n{k}"}
            if n is anchor:
                new_id = new["id"]
            if n is words:
                new["text"] = label
            elif n.get("role") == "step-number":
                new["text"] = str(number)
            elif n.get("type") == "icon":
                new["icon"] = pick_icon(None, label)
            copies.append(new)
        if len(copies) > 1:
            for new in copies:
                new["group"] = new_id
        # A longer label needs a taller box, and the card around it as well.
        written = next(n for n in copies if n.get("text") == label)
        _w, need, _aw, has = text_fit(written, self.scene.get("style") or {})
        if need > has + 1:
            for n in {written["id"]: written, new_id: next(n for n in copies if n["id"] == new_id)}.values():
                n["h"] = round(n["h"] + need - has + 2, 1)
        return copies, new_id

    def room(self, beside: list[dict], axis: str, side: int, size: float, ends: list[dict]) -> tuple[float, list[dict]]:
        """Where a step ``size`` long starts beside ``beside``, and the operations that clear the place."""
        lo, hi = _reach(beside, axis)
        gap = 56.0
        if ends:
            first, second = sorted((_reach([n], axis) for n in ends), key=sum)
            gap = max(30.0, min(80.0, second[0] - first[1]))
        step = round(size + gap, 1)
        ids = {n["id"] for n in beside}
        others: dict[str, list[dict]] = {}
        for n in self.nodes:
            if n["id"] not in ids:
                others.setdefault(f"group {n['group']}" if n.get("group") else n["id"], []).append(n)
        blocks = list(others.values())
        if axis == "x":
            # A row with space left at its end takes the step without moving the other rows.
            top, bottom = _reach(beside, "y")
            row = [b for b in blocks if _reach(b, "y")[0] < bottom and _reach(b, "y")[1] > top and (_centre(b, axis) - (lo + hi) / 2) * side > 0]
            edge = _reach(self.nodes, axis)
            far = _reach([*beside, *(n for b in row for n in b)], axis)
            if (far[1] + step <= edge[1]) if side > 0 else (far[0] - step >= edge[0]):
                return (hi + gap if side > 0 else lo - gap - size), [self.move(n, axis, side * step) for b in row for n in b]
        line = hi if side > 0 else lo
        ops: list[dict] = []

        def clear(block: list[dict]) -> None:
            start, end = _reach(block, axis)
            if start <= lo and end >= hi and end - start > hi - lo + gap / 2:
                if len(block) > 1:
                    for n in block:
                        clear([n])
                else:  # a frame, a title or a bar across the figure
                    ops.append({"op": "update", "id": block[0]["id"], "set": {_SPAN[axis]: round(block[0][_SPAN[axis]] + step, 1)}})
            elif (start + end) / 2 > line:
                ops.extend(self.move(n, axis, step) for n in block)

        for block in blocks:
            clear(block)
        if side < 0:
            ops += [self.move(n, axis, step) for n in beside]
        for e in self.scene.get("edges") or []:  # connectors that end at a point, not at an element
            for end in ("from", "to"):
                if isinstance(e.get(end), list) and e[end]["xy".index(axis)] > line:
                    x, y = e[end]
                    ops.append({"op": "update", "id": e["id"], "set": {end: [x + step, y] if axis == "x" else [x, y + step]}})
        return (hi + gap if side > 0 else lo), ops

    @staticmethod
    def move(node: dict, axis: str, by: float) -> dict:
        return {"op": "move", "id": node["id"], f"d{axis}": by, "group": False}

    @staticmethod
    def connect(old: str, new: str, way: dict | None, back: list[dict], loop: bool, before: bool) -> list[dict]:
        """The connector ``way`` now stops at the new step, and another one goes on from there."""
        def like(edge: dict | None, **ends: str) -> dict:
            look = {k: v for k, v in (edge or {}).items() if k not in ("id", "label", "from", "to")}
            return {"op": "add_edge", "edge": {**look, **ends}}

        if way is None:
            return [like(back[0] if back else None, **({"from": new, "to": old} if before else {"from": old, "to": new}))]
        if loop:  # the arrow back leaves from the new step
            return [{"op": "update", "id": way["id"], "set": {"from": new}}, like(back[0], **{"from": old, "to": new})]
        return [{"op": "update", "id": way["id"], "set": {"to": new}}, like(way, **{"from": new, "to": way["to"]})]

    def canvas(self, ops: list[dict], copies: list[dict]) -> list[dict]:
        """A larger canvas when the figure grew, with the margin it had."""
        after = {n["id"]: dict(n) for n in self.nodes}
        for op in ops:
            node = after.get(op["id"])
            if node and op["op"] == "move":
                node["x"] += op.get("dx", 0)
                node["y"] += op.get("dy", 0)
            elif node:
                node.update({k: v for k, v in op["set"].items() if k in ("w", "h")})
        size: dict[str, float] = {}
        for axis, key in (("x", "width"), ("y", "height")):
            now = float(self.scene.get(key) or 0)
            margin = max(20.0, min(60.0, now - _reach(self.nodes, axis)[1]))
            size[key] = max(now, round(_reach([*after.values(), *copies], axis)[1] + margin, 1))
        return [{"op": "set_canvas", **size}] if any(size[k] != self.scene.get(k) for k in size) else []
