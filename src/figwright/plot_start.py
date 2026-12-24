"""Whether a table that was just opened is plainly one for a survival, dose-response or forest plot.

The columns are matched by the functions that draw these charts, so the first chart and a chart
asked for by name can never disagree. To open one unasked takes more than a match, though: every
part must be named for what it is, and the numbers must behave like it. In doubt there is no answer,
and the table opens like any other.
"""

from __future__ import annotations

import re

from .plot_bio_columns import (
    MAX_GROUPS,
    _plain,
    _states,
    cell_text,
    clash,
    end_points,
    event_rank,
    says,
    survival_columns,
    time_rank,
    words,
)
from .plot_bio_time import other_time
from .plot_effect_columns import (
    _DOSE_WORD,
    _DOSES,
    _MEANS,
    _READINGS,
    _replicates,
    _responds,
    dose_columns,
    headings,
)
from .plot_filters import PlotError, is_number
from .plot_forest import MAX_STUDIES
from .plot_forest_columns import EFFECT, LOWER, RATIO, UPPER, forest_columns
from .plot_units import refuse_mixed_units

_ENOUGH = 300  # columns; only a wider table is cut down to those with a telling name
_VITAL = words(r"surviv\w*|alive|vital", "存活|生存|健在|在世")
_BOUNDS = words(r"lower|upper|lcl|ucl|lci|uci|ll|ul|lb|ub|cil|ciu|ci|conf\w*|limits?|bounds?|95", "下限|上限|下界|上界|置信|可信|%")
_CONFIDENCE = words(r"lcl|ucl|lci|uci|cil|ciu|ci|conf\w*|95", "置信|可信|97[.]5|2[.]5")
_JUST_LOW_OR_HIGH = re.compile(r"(?:(?:[ah]?hr|a?or|a?rr|smd|md|est(?:imate)?|effect) )?(?:low|lo|high|hi|l|u)")
_CENTRE = words(r"means?|median|rate|proportion|prevalence|incidence", "均值|平均|中位|率|比例")
_CLOCK = words(r"time(?: ?points?)?|hours?|hrs?|h|days?|weeks?|months?|visit|cycle", "时间|时点|小时|天数|周数|月数|第.天|访视")


def start(df) -> dict | None:
    """``{"kind", "columns"}`` for a table that shows by itself which of the three charts it was made for, else None."""
    if df.shape[1] > _ENOUGH:
        df = df[[c for c in df.columns if _telling(c)][:_ENOUGH]]
    numeric = [c for c in df.columns if is_number(df[c])]
    for kind, find in (("survival", _survival), ("forest", _forest), ("dose", _dose)):
        try:
            columns = find(df, numeric)
        except PlotError:
            continue
        if columns:
            return {"kind": kind, "columns": [c for c in columns if c]}
    return None


def _telling(name: str) -> bool:
    return time_rank(name) is not None or event_rank(name, []) is not None or any(says(p, name) for p in (_DOSES, _DOSE_WORD, _READINGS, LOWER, UPPER, RATIO, EFFECT, _CLOCK)) or _responds(name)


def _survival(df, numeric: list[str]) -> list[str | None]:
    if not any(time_rank(c) is not None for c in numeric):
        return []
    x, y, group, found = survival_columns(df, None, [], None, True, numeric, None)
    rank, happened = event_rank(y, _states(df[y])), end_points(y, *found["coding"]["event"])
    if rank is None or (rank > 1 and not says(_VITAL, y)) or clash(x, happened) or (df[x] < 0).any():
        return []
    if time_rank(x) not in (0, 1) and not end_points(x) & happened:
        return []  # any 'duration' or 'days' could be the length of something else
    refuse_mixed_units(df, "survival")
    return [x, other_time(df, x, y, group, found["coding"], numeric), y, group]


def _forest(df, numeric: list[str]) -> list[str]:
    if not any(says(LOWER, c) for c in numeric):
        return []
    estimate, low, high = forest_columns(df, None, [], numeric, [])[1]
    effect = says(RATIO, estimate) or says(EFFECT, estimate)
    limits = all(says(_BOUNDS, c) for c in (low, high)) and (effect or says(_CENTRE, estimate) or all(says(_CONFIDENCE, c) for c in (low, high)))
    if not limits and not (effect and all(_JUST_LOW_OR_HIGH.fullmatch(_plain(c)) for c in (low, high))):
        return []  # 'Control', 'Low' and 'High' are groups
    rows = df[[estimate, low, high]].dropna()
    inside = (rows[low] <= rows[estimate]) & (rows[estimate] <= rows[high])
    return [estimate, low, high] if 0 < len(rows) <= MAX_STUDIES and inside.mean() >= 0.9 else []


def _dose(df, numeric: list[str]) -> list[str | None]:
    named = [c for c in numeric if says(_DOSE_WORD, c) or says(_DOSES, c)]
    # Concentration over time is a blood level. Doses at several times are several curves.
    if not named or any(says(_CLOCK, c) and not _responds(c) and df[c].nunique() > 1 for c in df.columns):
        return []
    x, ys, group = dose_columns(df, None, [], None, True, numeric)
    if x not in named or df[x].nunique() < 4 or (df[x] < 0).any() or (group and cell_text(df[group]).nunique() > MAX_GROUPS):
        return []
    others = [c for c in numeric if c not in (x, group) and df[c].nunique() > 1]
    over = headings(df, x)
    if not (_responds(ys[0]) or says(_READINGS, ys[0]) or says(_MEANS, ys[0]) or _replicates(ys, over) or others == ys):
        return []
    if not (says(_DOSE_WORD, x) or _set_by_hand(df[x])):
        return []
    refuse_mixed_units(df, "dose")
    return [x, *ys[:3], group]


def _set_by_hand(series) -> bool:
    """Whether concentrations were chosen: they come back in several rows, or go up by one factor. Measured ones do neither."""
    import numpy as np

    filled = series.dropna()
    if 2 * filled.nunique() <= len(filled):
        return True
    positive = np.unique(filled[filled > 0].to_numpy(dtype=float))
    if positive.size < 4 or positive[-1] < 10 * positive[0]:
        return False
    steps = np.diff(np.log(positive))
    return bool(steps.std() < 0.35 * steps.mean())
