"""Fitting words around the data of a survival, dose-response or forest plot.

A legend or a test result must not cover a curve, and a long name must not push the
plot out of the picture. So the chart is laid out once before these are placed, and
everything is measured on that picture.
"""

from __future__ import annotations

import math
import re
import warnings
from collections.abc import Callable

from .themes import THEMES

_CHINESE = re.compile("[\u3400-\u9fff]")
# Hinting changes the width of small type by up to a sixth on a screen of 100 dpi, so texts are
# measured finer than that. Looking for free space needs no such detail.
_FINE, _COARSE = 200, 100
_EDGE = 6  # pixels at the coarse resolution kept free along the axes and around a box


class Pen:
    """What every routine needs to match the rest of the figure."""

    def __init__(self, ax, spec: dict, theme: dict, colors: Callable, info: dict):
        self.ax, self.spec, self.theme, self.colors, self.info = ax, spec, theme, colors, info
        ax.figure.set_dpi(_FINE)  # for the layout only: a file is written at the resolution asked for
        self.ink, self.fs = theme["ink"], spec["font_size"] or 10
        self.lw, self.ms = spec["line_width"], spec["marker_size"]
        self.across = spec["width"] * 72  # points
        self.theme_name = next((name for name, known in THEMES.items() if known is theme), None)
        # The words a chart adds follow the ones the user gave it: titles first, else the column names.
        typed = [spec[key] for key in ("title", "xlabel", "ylabel") if spec[key]]
        self.zh = any(_CHINESE.search(text) for text in typed or [spec["x"] or "", *spec["y"]])

    def say(self, english: str, chinese: str) -> str:
        return chinese if self.zh else english

    def note(self, text: str) -> None:
        self.info.setdefault("notes", []).append(text)

    def dash(self, index: int) -> str:
        from .plot import series_dash

        return series_dash(index, self.theme_name, self.spec["palette"], self.spec["line_style"])

    def beside(self, text: str, xy, coords, offset, **style):
        """Text hung a fixed number of points from an anchor, inside or outside the axes."""
        style = {"fontsize": self.fs - 1, "color": self.ink, **style}
        return self.ax.annotate(text, xy=xy, xycoords=coords, xytext=offset, textcoords="offset points", annotation_clip=False, **style)

    # ------------------------------------------------------------------ measuring
    def _renderer(self):
        return self.ax.figure.canvas.get_renderer()

    def width(self, artists) -> float:
        """The widest of some texts, in points."""
        renderer = self._renderer()
        return max((a.get_window_extent(renderer).width for a in artists), default=0) * 72 / self.ax.figure.dpi

    def measure(self, text: str, size: float, weight: str = "normal") -> float:
        """The width of a text that is not drawn, in points."""
        probe = self.ax.text(0, 0, text, fontsize=size, fontweight=weight, transform=self.ax.transAxes)
        wide = self.width([probe])
        probe.remove()
        return wide

    def shorten(self, names: list[str], limit: float, size: float, weight: str = "normal") -> list[str]:
        """Cut names wider than ``limit`` points in the middle, and keep different names different."""
        def cut(name: str, lead: float) -> str:
            if self.measure(name, size, weight) <= limit:
                return name
            few, many = 2, len(name) - 1
            while few < many:  # the longest cut that still fits
                keep = (few + many + 1) // 2
                few, many = (keep, many) if self.measure(ends(name, keep, lead), size, weight) <= limit else (few, keep - 1)
            return ends(name, few, lead)

        def ends(name: str, keep: int, lead: float) -> str:
            head = max(1, round(keep * lead))
            return f"{name[:head].rstrip()}…{name[len(name) - max(1, keep - head):].lstrip()}"

        for lead in (0.6, 0.85, 0.3):
            out = {name: cut(name, lead) for name in names}
            if len(set(out.values())) == len(out):
                return [out[name] for name in names]
        order = {name: f"{i + 1}. " for i, name in enumerate(out)}
        return [order[name] + out[name] for name in names]

    # ----------------------------------------------------------------- arranging
    def settle(self) -> None:
        """Give the axes the size they will have, the title included."""
        spec, ax = self.spec, self.ax
        if spec["title"]:
            ax.set_title(spec["title"], fontsize=self.fs + 2, pad=10)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # what does not fit is measured and reported by the caller
            ax.figure.tight_layout()
        ax.set_title("")

    def thin_ticks(self, ticks: list[float], names: list[str], keep: float | None = None) -> list[float]:
        """Leave out x ticks whose labels would touch; the one at ``keep`` stays. Returns what is left."""
        ax = self.ax
        wide = [self.measure(name, self.fs - 1) for name in names]
        points = 72 / ax.figure.dpi
        for step in range(1, len(ticks) + 1):
            start = ticks.index(keep) % step if keep in ticks else 0
            shown = list(range(start, len(ticks), step))
            at = [ax.transData.transform((ticks[i], 0))[0] * points for i in shown]
            if all(b - a >= (wide[i] + wide[j]) / 2 + 0.35 * self.fs for a, b, i, j in zip(at, at[1:], shown, shown[1:], strict=False)):
                break
        ax.set_xticks([ticks[i] for i in shown], [names[i] for i in shown])
        return [ticks[i] for i in shown]

    def below(self) -> float:
        """How far the axis title and anything under it reach below the axes, in points."""
        ax = self.ax
        renderer = self._renderer()
        return (ax.get_window_extent(renderer).y0 - ax.get_tightbbox(renderer).y0) * 72 / ax.figure.dpi

    def check_height(self) -> None:
        """Break an axis title longer than its axis, and say so when the plot is left with too little room to be read."""
        label, box = self.ax.yaxis.label, self.ax.get_window_extent()
        words = label.get_text().split(" ")
        if len(words) > 1 and "\n" not in label.get_text() and label.get_window_extent(self._renderer()).height > 1.1 * box.height:
            cut = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
            label.set_text(" ".join(words[:cut]) + "\n" + " ".join(words[cut:]))
            self.settle()
        high = self.ax.get_window_extent(self._renderer()).height / self.ax.figure.dpi * 25.4
        if high < 18:
            self.note(f"the plot area is only {high:.0f} mm high; make the chart taller or show fewer groups")


class Room:
    """The empty parts of the axes, read off the picture drawn so far."""

    def __init__(self, pen: Pen):
        import numpy as np

        ax, fig = pen.ax, pen.ax.figure
        grid = [line for line in (*ax.get_xgridlines(), *ax.get_ygridlines()) if line.get_visible()]
        for line in grid:  # a legend may stand on the grid
            line.set_visible(False)
        fig.set_dpi(_COARSE)
        fig.canvas.draw()
        picture = np.asarray(fig.canvas.buffer_rgba())[..., :3].astype(int)
        for line in grid:
            line.set_visible(True)
        box = ax.get_window_extent()
        top = picture.shape[0] - box.y1
        crop = picture[max(0, round(top)):round(top + box.height), max(0, round(box.x0)):round(box.x1)][::-1]
        paper = np.array([round(v * 255) for v in ax.patch.get_facecolor()[:3]])
        self.used = (abs(crop - paper) > 6).any(axis=2)
        # The axis lines run along the edges and are not in anybody's way.
        self.used[:3], self.used[:, :3] = False, False
        self.high, self.wide = self.used.shape
        fig.set_dpi(_FINE)

    def find(self, wide: float, high: float, corner: str) -> tuple[float, float] | None:
        """The free place along the edges closest to a corner, as the lower left pixel of a box of this size."""
        import numpy as np

        w, h = math.ceil(wide), math.ceil(high)
        right, top = self.wide - w - _EDGE, self.high - h - _EDGE
        if right < _EDGE or top < _EDGE:
            return None
        total = np.zeros((self.high + 1, self.wide + 1), dtype=int)
        total[1:, 1:] = self.used.cumsum(axis=0).cumsum(axis=1)
        goal = (right if "right" in corner else _EDGE, top if "upper" in corner else _EDGE)
        spots = {(x, y) for x in (_EDGE, right) for y in (*range(_EDGE, top, 4), top)}
        spots |= {(x, y) for x in (*range(_EDGE, right, 4), right) for y in (_EDGE, top)}
        gap = _EDGE - 2
        for x, y in sorted(spots, key=lambda spot: (math.dist(spot, goal), spot)):
            x0, x1, y0, y1 = x - gap, x + w + gap, y - gap, y + h + gap
            if total[y1, x1] - total[y0, x1] - total[y1, x0] + total[y0, x0] == 0:
                self.used[y:y + h, x:x + w] = True
                return x, y
        return None

    def anchor(self, spot: tuple[float, float], wide: float, high: float) -> tuple[str, str, tuple[float, float]]:
        """``(horizontal, vertical, point)`` that hold a box in its place by the side nearest to the edge."""
        x, y = spot
        side = ("left", x) if x + wide / 2 <= self.wide / 2 else ("right", x + wide)
        level = ("bottom", y) if y + high / 2 <= self.high / 2 else ("top", y + high)
        return side[0], level[0], (side[1] / self.wide, level[1] / self.high)


def _size(pen: Pen, artist) -> tuple[float, float]:
    """The size of an artist in the pixels of a :class:`Room`."""
    box, scale = artist.get_window_extent(pen._renderer()), _COARSE / pen.ax.figure.dpi
    return box.width * scale, box.height * scale


def legend_inside(pen: Pen, room: Room, handles: list, labels: list[str], title: str | None = None, corner: str = "upper right"):
    """The legend in a free part of the axes, or None when there is none for it."""
    style = {"frameon": False, "fontsize": pen.fs - 1, "title": title, "title_fontsize": pen.fs - 1, "alignment": "left", "borderaxespad": 0, "borderpad": 0}
    legend = pen.ax.legend(handles, labels, loc="center", **style)
    wide, high = _size(pen, legend)
    legend.remove()
    spot = room.find(wide, high, corner)
    if spot is None:
        return None
    side, level, point = room.anchor(spot, wide, high)
    return pen.ax.legend(handles, labels, loc=f"{'lower' if level == 'bottom' else 'upper'} {side}", bbox_to_anchor=point, **style)


def legend_below(pen: Pen, handles: list, labels: list[str], title: str | None = None):
    """The legend under everything else, in as many columns as the figure is wide enough for."""
    from matplotlib.transforms import ScaledTranslation

    ax, fig = pen.ax, pen.ax.figure
    under = ax.transAxes + ScaledTranslation(0, -(pen.below() + 0.6 * pen.fs) / 72, fig.dpi_scale_trans)
    room = pen.across - 24
    for columns in range(min(len(labels), 4), 0, -1):
        legend = ax.legend(handles, labels, loc="upper left", bbox_to_anchor=(0, 0), bbox_transform=under, ncols=columns, frameon=False, title=title,
                           fontsize=pen.fs - 1, title_fontsize=pen.fs - 1, alignment="left", borderaxespad=0, borderpad=0, columnspacing=1.4)
        wide = pen.width([legend])
        if wide <= room or columns == 1:
            break
    if wide > ax.get_window_extent().width * 72 / fig.dpi:  # wider than the axes: use the space under the axis labels too
        legend.set_loc("upper right")
        legend.set_bbox_to_anchor((1, 0), under)
    pen.settle()
    return legend


def text_free(pen: Pen, room: Room, lines: list[str], corner: str = "lower left"):
    """A few lines in a free part of the axes, else under the chart."""
    ax, size = pen.ax, pen.fs - 1
    probe = ax.text(0, 0, "\n".join(lines), fontsize=size, transform=ax.transAxes)
    wide, high = _size(pen, probe)
    probe.remove()
    spot = room.find(wide, high, corner)
    if spot:
        side, level, point = room.anchor(spot, wide, high)
        return ax.text(*point, "\n".join(lines), transform=ax.transAxes, ha=side, va=level, multialignment="left", fontsize=size, color=pen.ink, zorder=5)
    joined = lines[:1]
    for line in lines[1:]:  # fewer lines take less height from the curves
        together = f"{joined[-1]}   {line}"
        if pen.measure(together, size) <= pen.across - 24:
            joined[-1] = together
        else:
            joined.append(line)
    text = pen.beside("\n".join(joined), (0, 0), "axes fraction", (0, -(pen.below() + 0.6 * pen.fs)), ha="left", va="top")
    if pen.width([text]) > ax.get_window_extent().width * 72 / ax.figure.dpi:
        text.xy = (1, 0)
        text.set(ha="right", multialignment="left")
    pen.settle()
    return text
