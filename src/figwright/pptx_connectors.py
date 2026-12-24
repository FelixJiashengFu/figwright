"""Which connector preset, box, rotation and flips reproduce a drawn route in PowerPoint."""

from __future__ import annotations

import math


def _rot(v: tuple[float, float], quarter: int) -> tuple[float, float]:
    """Rotate a vector clockwise (screen coordinates) by ``quarter`` x 90 degrees."""
    x, y = v
    for _ in range(quarter % 4):
        x, y = -y, x
    return x, y


def fit_connector(pts: list[tuple[float, float]], kind: str) -> dict | None:
    """Placement of a bent connector preset whose route equals ``pts`` exactly, or ``None``.

    A connector's own path starts at its top-left corner and ends at the
    bottom-right one. Flips mirror it inside its box and the rotation turns the
    box about its centre, so for each quarter turn there is exactly one box and
    flip pair that joins the two end points; the route decides which turn fits.
    """
    s, e = pts[0], pts[-1]
    cx, cy = (s[0] + e[0]) / 2.0, (s[1] + e[1]) / 2.0
    for quarter in (0, 1, 3, 2):
        d = _rot((e[0] - s[0], e[1] - s[1]), -quarter)
        w, h = abs(d[0]), abs(d[1])
        flip_h, flip_v = d[0] < -1e-6, d[1] < -1e-6
        eu = _rot((-1.0 if flip_h else 1.0, 0.0), quarter)  # where the path's first leg points on the slide
        ev = _rot((0.0, -1.0 if flip_v else 1.0), quarter)
        adj = None
        if kind == "bent2":
            if len(pts) != 3 or w < 0.5 or h < 0.5:
                return None
            corner = (s[0] + eu[0] * w, s[1] + eu[1] * w)
            if math.dist(corner, pts[1]) > 0.6:
                continue
        else:
            if len(pts) != 4 or w < 0.5:
                continue
            x1 = (pts[1][0] - s[0]) * eu[0] + (pts[1][1] - s[1]) * eu[1]
            p1 = (s[0] + eu[0] * x1, s[1] + eu[1] * x1)
            p2 = (p1[0] + ev[0] * h, p1[1] + ev[1] * h)
            if math.dist(p1, pts[1]) > 0.6 or math.dist(p2, pts[2]) > 0.6:
                continue
            adj = x1 / w
            if abs(adj) > 40:
                continue
        return {"x": cx - w / 2.0, "y": cy - h / 2.0, "w": w, "h": h, "rot": quarter * 90, "flip_h": flip_h, "flip_v": flip_v, "adj": adj}
    return None


def fit_curve(s: tuple[float, float], e: tuple[float, float], n1: tuple[float, float], n2: tuple[float, float]) -> tuple[str, dict] | None:
    """Preset for a curved connector leaving along ``n1`` and arriving against ``n2``."""
    d = (e[0] - s[0], e[1] - s[1])
    ahead = d[0] * n1[0] + d[1] * n1[1]
    if ahead <= 1.0:
        return None
    quarter = 0 if abs(n1[0]) > 0.5 else 1
    local = _rot(d, -quarter)
    w, h = abs(local[0]), abs(local[1])
    place = {"x": (s[0] + e[0]) / 2.0 - w / 2.0, "y": (s[1] + e[1]) / 2.0 - h / 2.0, "w": w, "h": h, "rot": quarter * 90, "flip_h": local[0] < -1e-6, "flip_v": local[1] < -1e-6, "adj": None}
    if abs(n1[0] + n2[0]) < 1e-6 and abs(n1[1] + n2[1]) < 1e-6:
        return ("curvedConnector3", place) if w >= 0.5 else None
    if abs(n1[0] * n2[0] + n1[1] * n2[1]) < 1e-6 and -(d[0] * n2[0] + d[1] * n2[1]) > 1.0 and w >= 0.5 and h >= 0.5:
        return "curvedConnector2", place
    return None
