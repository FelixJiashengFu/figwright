"""What the text rules say about the chart they chose: its kind and columns, and what it shows instead of a count or a median."""

from __future__ import annotations

from typing import Any

from .kinds import BIO, number_columns
from .sentence import MARK, Request, has
from .settings import fold_change

_KINDS = {
    "bar": "bar chart", "box": "box plot", "violin": "violin plot", "line": "line chart", "scatter": "scatter plot", "hist": "histogram", "pie": "pie chart",
    "heatmap": "heat map", "volcano": "volcano plot", "survival": "survival curves", "dose": "dose-response curves", "forest": "forest plot",
}


def short(names: list, most: int = 4) -> str:
    """A list that stays on one line: "a, b, c and 9 more"."""
    words = [n if len(n) <= 40 else f"{n[:37]}..." for n in map(str, names)]
    return ", ".join(words) if len(words) <= most else f"{', '.join(words[: most - 1])} and {len(words) - most + 1} more"


def _rows(rule: dict) -> str:
    """One filter in words: "only stage in [I, II]", "only age from 40 to 60"."""
    column, low, high = rule.get("column"), rule.get("min"), rule.get("max")
    if rule["op"] == "top_n":
        n, by = rule.get("n"), rule.get("by")
        rows = f"{n} of {short([column])}" if column else f"{n} rows"
        return f"only the top {rows} by {short([by])}" if by else f"only the first {rows}"
    name = short([column])
    if rule["op"] == "range":
        ends = f"from {low:g} to {high:g}" if low is not None and high is not None else f">= {low:g}" if low is not None else f"<= {high:g}"
        return f"only {name} {ends}"
    return f"only {name} {'in' if rule['op'] == 'in' else 'not in'} [{short(rule['values'])}]"


def drawn(spec: dict[str, Any], columns: list[dict]) -> tuple[list[str], str | None]:
    """The measurements and the groups that are on the chart.

    Only one measurement fits in most charts, and a group that is the x axis as
    well is none, so the same limits hold here as in ``plot.normalize_spec``.
    """
    kind, numbers = str(spec.get("kind") or "bar"), number_columns(columns)
    x, group, ys = spec.get("x"), spec.get("group"), spec.get("y") or []
    ys = [c for c in ([ys] if isinstance(ys, str) else ys) if c != x or kind in BIO]
    group = None if group in (x, *ys) or kind in ("pie", "heatmap", "volcano") else group
    ys = ys if kind == "heatmap" or (kind in ("bar", "line") and not group) else ys[:1]
    return [c for c in ys if (c in numbers or kind in BIO) and kind != "hist"], group


def described(spec: dict[str, Any], columns: list[dict]) -> str:
    """The first note: what is drawn, from the chart itself and not from the sentence."""
    kind, x = str(spec.get("kind") or "bar"), spec.get("x")
    ys, group = drawn(spec, columns)
    if kind == "pie":
        parts = [("slices", x), ("size", f"total of {ys[0]}" if ys else None)]
    elif kind == "survival":
        parts = [("time", x), ("event", ys[0] if ys else None), ("group", group)]
    else:
        parts = [("x", x), ("y", short(ys)), ("group", group)]
    words = [_KINDS.get(kind, kind), *(f"{name} = {short([value])}" if name != "y" else f"y = {value}" for name, value in parts if value)]
    if kind == "volcano":
        words += [f"cut-offs |log2FC| >= {float(spec.get('fc_threshold') or 1):g} and p < {float(spec.get('p_threshold') or 0.05):g}"]
    return f"offline demo, no AI model used: {', '.join([*words, *map(_rows, spec.get('filters') or [])])}"


_COUNT = (
    rf"(?<![a-z])(?:(?:number|count)s?\s+of|how\s+many|counts?|headcount)(?![a-z])(?!\s+(?:the\s+)?(?:{MARK}|bins?|at\s+risk|labels?|points?\s+at))"
    rf"|(?<![a-z])(?:number|count)s?\s+of\s+(?={MARK})|(?:患者|病人|样本|受试者|动物)?(?:人数|例数|个数(?!据)|只数|频数|计数|样本量|样本数|数量)|(?<!是)多少(?:个|人|例|只|名|位)?"
)
_SHARE = r"(?<![a-z])(?:proportions?|percentages?|shares?|fractions?)(?:\s+of)?(?![a-z])|占比|百分比|构成比?|比例(?!尺)"
# What was asked for, how it is called, and the charts that do show it.
_STATISTICS = (
    (_COUNT, "the number of rows", ("hist",)),
    (_SHARE, "shares of the rows", ()),
    (r"(?<![a-z])medians?(?![a-z])|中位数", "the median", ("box", "violin")),
    (r"(?<![a-z])(?:max(?:imum)?|maxima|peaks?)(?![a-z])(?!\s*(?:=|to\s|\d))|最大值|最高值|峰值", "the maximum", ()),
    (r"(?<![a-z])(?<!\d)(?<!\d\s)(?:min(?:imum)?|minima)(?![a-z])(?!\s*(?:=|to\s|\d))|最小值|最低值", "the minimum", ()),
    (r"(?<![a-z])(?:totals?|sums?)(?:\s+of)?(?![a-z])|总和|总计|合计|汇总|总量|总共?(?=[\ue000-\uf8ff])", "the total", ("pie",)),
    (r"(?<![a-z])(?:means?|averages?)(?:\s+of)?(?![a-z])|平均[值分数]?|均[值分]", "the mean", ("bar", "line")),
)


# What a chart shows of its measurement.
_SHOWN = {"bar": "the mean of {}", "pie": "the total of {} in each slice", "box": "the median and the spread of {}", "violin": "the distribution of {}", "scatter": "every value of {}"}


def statistic_note(req: Request, spec: dict, columns: list[dict], current: dict) -> list[str]:
    """A count, a share or a median that the text rules cannot draw, and what the chart shows in its place."""
    if spec.get("kind") in ("bar", "line", "dose"):
        req.find(_STATISTICS[-1][0])
    kind, ys = spec.get("kind"), [c for c in spec.get("y") or [] if c != spec.get("x")]
    if kind not in ("bar", "line", "box", "violin", "pie", "scatter") or not ys:
        return []
    ys = ys if kind in ("bar", "line") and not spec.get("group") else ys[:1]
    shown = _SHOWN.get(kind, _SHOWN["bar"]).format(short(ys))
    numbers = number_columns(columns)
    for words, asked, able in _STATISTICS:
        m = req.find(words)
        if m and kind not in able:
            after = req.columns(req.said[m.end() :][:5])
            if asked == "the number of rows" and after and after[0] in numbers:
                continue  # "number of publications", and the column holds these numbers
            if asked == "shares of the rows" and kind == "pie" and any(c in numbers for c in req.columns(req.said)):
                continue  # each slice is the share of its total
            return [f"offline demo: {asked} cannot be drawn with text rules. The chart shows {shown} instead."]
    if kind == "pie" and current.get("kind") != "pie" and req.columns(req.said) and not any(c in numbers for c in req.columns(req.said)):
        return [f"offline demo: the slices of the pie show {shown.removesuffix(' in each slice')}, not how many rows there are. To show something else, name its column."]
    return []


def fold_note(req: Request, spec: dict) -> list[str]:
    """A fold change was turned into the number the chart draws, because its axis is a logarithm."""
    fold = fold_change(req) if spec.get("kind") == "volcano" else None
    return [f"offline demo: fold change {fold[0]:g} was drawn as |log2FC| >= {fold[1]:g}."] if fold and has(r"\d", str(fold[0])) and fold[0] != fold[1] else []

__all__ = [
    "described",
    "drawn",
    "fold_note",
    "short",
    "statistic_note",
]
