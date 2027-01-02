"""Rows of a forest table that sum up other rows, such as 'Total' or 'Overall (I² = 45%)'.

Pooled again with the studies, a total counts every patient twice and makes the interval too narrow.
Programs name these rows in too many ways for a list of words. So the numbers are asked as well: a row
that has the result of pooling the others is their sum, whatever it is called.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from .. import biostats

_WHOLE = (r"(?:grand |sub ?)?totals?|overall|pooled|summary|combined|meta ?analysis|(?:random|fixed|common|mixed) effects?|[rf]e model"
          r"|(?:all|full|whole|entire|itt) (?:studies|trials|patients|participants|subjects|cohort|population|sample)")
_MORE = (r"effects?|estimates?|results?|analysis|model|size|random|fixed|common|re|fe|dl|iv|mh|d l|i v|m h|reml|or|rr|hr|md|smd|rd|odds|risk|hazard|rate|ratio"
         r"|mean|difference|of|for|and|the|all|studies|trials|patients|participants|cohort|population|sample")
_SUM = re.compile(rf"(?:(?:{_MORE}) )*(?:{_WHOLE})(?: (?:{_MORE}|{_WHOLE}))*"
                  r"|(?:合计|总计|小计|总体|汇总|合并|总效应|总人群|全部|所有|整体|综合|荟萃分析|meta ?分析|(?:随机|固定)效应)"
                  r"(?:研究|患者|病人|受试者|人群|样本|效应|模型|估计|分析|结果|量|值|or|rr|hr|md|smd|rd| )*")
_BEGINS_LIKE_ONE = re.compile(r"(?:(?:grand|sub)[ -]?)?total(?![a-z])|overall(?![a-z])|pooled(?![a-z])|合计|总计|小计|总体|汇总")
_BRACKETS = re.compile(r"[(（\[].*?(?:[)）\]]|$)")


class Sums(NamedTuple):
    named: list[int]  # rows with the name of a sum
    counted: list[int]  # rows with the result of pooling other rows
    doubtful: list[int]  # rows that could be either


def is_sum(name: str) -> bool:
    """Whether a name says nothing but that the row sums up others. 'Total knee trial' goes on with a word of its own."""
    bare = re.split("[,;:，；：]", _BRACKETS.sub(" ", name[:200].lower()))[0]
    return bool(_SUM.fullmatch(" ".join(re.findall(r"[^\W_]+", bare))))


def _is_result_of(value: float, error: float, e, se, off: tuple[float, float], *, close: bool) -> bool:
    """Whether a value and its standard error are the fixed-effect or the random-effects result of pooling some rows.

    ``off`` is how far the printed digits can be out. Other methods give slightly other results, so ``close`` asks for less.
    Any study may have the wide interval of a random-effects result, though, and that one has to fit better.
    """
    weights = 1 / se**2
    both = biostats.pool_random(e, se)
    fixed = float((weights * e).sum() / weights.sum()), float(weights.sum() ** -0.5)
    for (mean, spread), (shift, share) in ((fixed, (0.5, 0.35) if close else (0.05, 0.03)), ((both["effect"], both["se"]), (0.2, 0.12) if close else (0.05, 0.03))):
        if abs(value - mean) <= shift * spread + off[0] and abs(error - spread) <= share * spread + off[1]:
            return True
    return False


def find_sums(names: list[str], e, se, rounding, groups: list) -> Sums:
    """Sort out the rows that sum up others. ``rounding`` holds how far the printed digits of each estimate and standard error can be off."""
    def is_result(i: int, rows: list[int], *, close: bool = False) -> bool:
        return _is_result_of(e[i], se[i], e[rows], se[rows], (0.0, 0.0) if close else (rounding[0][i], rounding[1][i]), close=close)

    everyone = range(len(names))
    named = [i for i in everyone if is_sum(names[i])]
    counted: list[int] = []
    doubtful: list[int] = []
    above: list[int] = []  # since the last sum
    for i in everyone:
        others = [k for k in everyone if k != i and k not in named and k not in counted]
        inside = [k for k in others if groups[k] == groups[i]]
        if i not in named and any(len(rows) > 1 and is_result(i, rows) for rows in (above, inside, others)):
            # A total stands at the end or at the head. Elsewhere, one study in thirty has such numbers by chance.
            at_end = any(len(rows) > 2 and (i < rows[0] or i > rows[-1]) and is_result(i, rows) for rows in (inside, others))
            (counted if at_end or _BEGINS_LIKE_ONE.match(names[i].lower()) else doubtful).append(i)
        above = [] if i in named or i in counted else [*above, i]
    left = [i for i in everyone if i not in named and i not in counted]
    for i in left:
        others = [k for k in left if k != i]
        if i not in doubtful and (_BEGINS_LIKE_ONE.match(names[i].lower()) or (len(others) > 2 and not others[0] < i < others[-1] and is_result(i, others, close=True))):
            doubtful.append(i)
    return Sums(named, counted, sorted(doubtful)) if left else Sums([], [], [])


def rounding(e, lo, hi, z: float, ratio: bool) -> tuple:
    """How far rounding the numbers of a table can move an estimate and its standard error, with some room for the rounded studies."""
    half = 0.75 * 10.0 ** -max(len(f"{v:.6f}".rstrip("0").split(".")[1]) for v in (*e, *lo, *hi))
    return (half / e, half * (1 / lo + 1 / hi) / (2 * z)) if ratio else (0 * e + half, 0 * e + half / z)
