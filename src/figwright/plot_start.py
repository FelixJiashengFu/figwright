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
    without_na,
    words,
)
from .plot_bio_time import follow_up, other_time
from .plot_effect_columns import (
    _DOSE_WORD,
    _DOSES,
    _MEANS,
    _PERCENT,
    _READINGS,
    _replicates,
    _responds,
    dose_columns,
    headings,
)
from .plot_filters import PlotError, is_number
from .plot_forest import MAX_STUDIES
from .plot_forest_columns import EFFECT, LOWER, MEASURE, RATIO, STUDIES, UPPER, forest_columns
from .plot_units import refuse_mixed_units

_ENOUGH = 300  # columns; only a wider table is cut down to those with a telling name
_VITAL = words(r"surviv\w*|alive|vital", "存活|生存|健在|在世")
_BOUNDS = words(r"lower|upper|lwr|upr|lcl|ucl|ll|ul|lb|ub|limits?|bounds?", "下限|上限|下界|上界|%")
_CONFIDENCE = words(r"lci|uci|llci|ulci|cil|ciu|cih|ci|(?:lower|upper) cl|conf\w*|cred\w*|[lu]?95", r"置信|可信|(?<![\d.])(?:97|2)\.5 ?%|^[\[(]?0?\.(?:025|975)[\])]?$")  # a control chart has an LCL and a UCL as well
_JUST_LOW_OR_HIGH = re.compile(r"(?:(?:[ah]?hr|a?or|a?rr|smd|md|est(?:imate)?|effect) )?(?:low|lo|high|hi|l|u)")
# 'Debt ratio' and 'Price difference' have a low and a high too. The word before it has to say that a ratio or a difference compares groups, if no column names studies.
_OF_ANYTHING = re.compile(r"(?<![a-z/])(?!(?:means?|medians?|risks?|rates?|hazards?|odds|prevalence|incidence|mortality|response|std|standardi[sz]ed|weighted|adjusted|pooled|treatment|group|percent)(?![a-z]))"
                          r"[a-z/]+ (?:ratios?|diff\w*)(?![a-z])")
# A calibration line and the kinetics of an enzyme have a concentration too, but no IC50. 'Inhibition rate' and '% uptake' are responses.
_KINETICS = words(r"peak ?(?:areas?|heights?)|area (?:ratio|counts?)|^areas?$|velocit\w*|v ?(?:[0₀i]|max|obs)|^v(?=$| ?[(\[])|k ?obs",
                  "峰面积|峰高|(?<!生长)(?<!增殖)(?<!增长)速率|初速|速度")
_JUST_A_RATE = re.compile(r"(?:(?:initial |reaction |uptake )?rate|uptake|反应速率|摄取量?)")  # a heart rate or an apoptosis rate answers to a dose
_SHOTS = words(r"(?:first|second|third|fourth|1st|2nd|3rd|4th|booster) doses?|doses (?:administered|delivered|distributed)", "第[一二三四]剂")
_AMOUNT = re.compile(r"(?<![a-z])(?:(?:[npuµμm]|mc)?(?:g|mol|l)|[npuµμm]m|iu|gy|units?(?= ?/))(?![a-z])")  # '(M)' and '(m)' are millions of people
_SUBSTRATE = words(r"substrates?|^\[s\]|^s(?=\s*(?:$|[(（\[,/]|[munpµμ]?m(?:ol)?(?![a-z])))", "底物")  # but not 'S1P' and 'S-ketamine'
_STANDARD = words(r"standards?(?! dev| err)|calib\w*", "标准(?!差|误|化)|标样|标品|校准")
# 'Study or Subgroup', 'First author, year' and '作者（年份）', but not 'Study site' and 'Trial temperature'.
_ROW_IS_A_STUDY = re.compile(r"(?=.*(?:stud(?:y|ies)|trial|author|subgroup|研究|试验|作者|亚组))(?:stud(?:y|ies)|trials?|authors?|subgroups?|(?:first|lead|included|clinical|patient|name|id|label|reference|year|cohort|population|analysis|level|or|and)(?![a-z])"
                             r"|研究|试验|作者|亚组|第一|纳入|文献|临床|名称|年份|分析|或|及|[\s,，/&()（）])+")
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
    rest = other_time(df, x, y, group, found["coding"], numeric)
    if found.get("sparse") or not _mostly(df, follow_up(df, x, rest), cell_text(df[y]), group=group):
        return []
    refuse_mixed_units(df, "survival")
    return [x, rest, y, group]


def _mostly(df, *parts, group: str | None = None) -> bool:
    """Whether at least half of the rows can be drawn. The compound of a merged cell stands in its first row only, and the others would be left out."""
    drawn = without_na(df[group]).notna() if group else df.notna().any(axis=1)
    for part in parts:
        drawn &= part.notna()
    return 2 * int(drawn.sum()) >= len(df)


def _forest(df, numeric: list[str]) -> list[str]:
    if not any(says(LOWER, c) for c in numeric):
        return []
    estimate, low, high = forest_columns(df, None, [], numeric, [])[1]
    limits = all(says(_BOUNDS, c) or says(_CONFIDENCE, c) or _JUST_LOW_OR_HIGH.fullmatch(_plain(c)) for c in (low, high))
    effects = [c if any(says(STUDIES, name) for name in df.columns) else _OF_ANYTHING.sub(" ", _plain(c)) for c in (estimate, low, high)]
    # 'Control', 'Low' and 'High' are groups. The estimate of a budget has a low and a high as well, and the mean of a control chart an LCL and a UCL.
    if not (limits and (says(MEASURE, effects[0]) or any(_ROW_IS_A_STUDY.fullmatch(_plain(name)) for name in df.columns if name not in numeric) or any(says(RATIO, c) for c in effects) or any(says(_CONFIDENCE, c) for c in (low, high)))):
        return []
    rows = df[[estimate, low, high]].dropna()
    if rows[low].nunique() == rows[high].nunique() == 1 < rows[estimate].nunique():
        return []  # one reference range for all the results of a laboratory
    inside = (rows[low] <= rows[estimate]) & (rows[estimate] <= rows[high])
    return [estimate, low, high] if len(rows) <= MAX_STUDIES and _mostly(df, df[estimate], df[low], df[high]) and inside.mean() >= 0.9 else []


def _dose(df, numeric: list[str]) -> list[str | None]:
    named = [c for c in numeric if (says(_DOSE_WORD, c) or says(_DOSES, c)) and not (says(_SHOTS, c) and not _AMOUNT.search(str(c).lower()))]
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
    if not (says(_DOSE_WORD, x) or _set_by_hand(df[x])) or not _mostly(df, df[x], df[ys].mean(axis=1), group=group):
        return []
    called = {over.get(c, c) for c in ys}
    if says(_SUBSTRATE, x) or any(says(_KINETICS, c) or _JUST_A_RATE.fullmatch(re.sub(r"[(\[].*", "", _plain(c)).strip()) for c in called):
        return []
    if not says(_DOSE_WORD, x) and (any(says(_STANDARD, c) for c in (x, *called)) or (_straight(df[x], df[ys].mean(axis=1)) and not any(_PERCENT.search(c) for c in called))):
        return []
    refuse_mixed_units(df, "dose")
    return [x, *ys[:3], group]


def _straight(dose, response) -> bool:
    """Whether the readings rise in one line with the concentration, as those of a calibration do. Such a line has no EC50."""
    means = response.groupby(dose).mean().dropna()
    return len(means) > 2 and float(means.corr(means.index.to_series())) > 0.9975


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
