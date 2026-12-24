"""Which columns of a table hold estimates and their limits, and what kind of limits they are."""

from __future__ import annotations

import re

from .plot_bio_columns import _plain, not_numbers, reads_like_numbers, says, tag, words
from .plot_filters import PlotError

_BOUND = r"(?:(?:hr|or|rr|est|ci|95 ?%? ?ci|ci ?95|95) ?)*(?:{})(?: ?(?:95|ci|cl|bound|limit|\d))*"
# 'CI start' in RevMan, 'L95', 'l-95% CI' and 'Q2.5' in brms, 'LLCI' in PROCESS, 'X2.5..' in a data frame of R, '[0.025' in statsmodels, '[95% conf.' and 'interval]' in Stata.
LOWER = words(_BOUND.format("lower|lwr|low|lo|lcl|lci|llci|ll|lb|cil|ci (?:start|from|min)|l(?=[ -]?9[059](?!\\d))"),
              r"(?<![\d.])2\.5 ?%|(?<![a-z])(?:q|x|ci[ _]?)(?:0?\.025|2\.5)(?!\d)|^q5$|^\[\d\d% conf|^[\[(]?0?\.0(?:05|25|5)[\])]?$|下限|下界| l$")
UPPER = words(_BOUND.format("upper|upr|upp|high|hi|ucl|uci|ulci|ul|ub|ciu|cih|ci (?:end|to|max)|u(?=[ -]?9[059](?!\\d))"),
              r"97\.5 ?%|(?<![a-z])(?:q|x|ci[ _]?)(?:0?\.975|97\.5)(?!\d)|^q95$|^interval\]$|^[\[(]?0?\.9(?:95|75|5)[\])]?$|上限|上界| u$")
_LOGGED = re.compile(r"(?<![a-z])(?:log|ln)|对数")
RATIO = words(r"(?:a|adj|m|mv|uv|c|s|i)?(?:or|rr|hr)|smr|odds|hazards?|(?:risk|rate|odds|hazard|response) ratio|relative risk|ratio",
              "比值比|优势比|风险比|危险比|危害比|率比|相对危险|相对风险|比值")
_MEASURES = r"effect\w*|smd|wmd|md|rd|diff\w*|mean diff\w*|beta|b(?!\d)|coef\w*|hedges?['’]?s? ?g|cohen['’]?s? ?d|^g(?!\d)", "效应|均数差|均值差|差值|系数"
MEASURE = words(*_MEASURES)  # an estimate says less: roofs and budgets have one as well. Nor is 'Vitamin B12' a coefficient
EFFECT = words(rf"est\w*|{_MEASURES[0]}", f"估计|{_MEASURES[1]}")
_NOT_AN_EFFECT = words(r"id|no|year|n|n\d|total|events?|cases?|weights?|p|p ?-?val\w*|se|sd|follow ?-?up|age", "年份|编号|序号|例数|样本量|权重|标准误|总数|年龄")
STUDIES = words(r"stud(?:y|ies)|trials?|authors?|subgroups?|variables?|factors?", "研究|试验|作者|亚组|变量|因素")

# '90% CI lower', 'CI90 low', 'L95', 'Upper (90)', '2.5 %' and 'q95' name a level. The 67 in 'Ki67 lower' and the 60 in 'Month 60 lower' do not.
_PERCENT = re.compile(r"(?<!\d)(?<!\d\.)(\d{1,2}(?:\.\d+)?|0?\.\d+)(?!\d|\.\d)")
_LEVEL_AFTER = re.compile(r"[ _.)）\]]*(?:%|pct|per ?cent|ci|cl|conf|cred|置信|可信|(?<=^\d\d)[ _.]?(?:low|upp))")
_LEVEL_BEFORE = re.compile(r"(?:(?<![a-z])(?:ci|cl|lower|upper|low|high|lo|hi|lcl|ucl|lci|uci|ll|ul|lb|ub|l|u|q|p|x|limit|bound|conf|level)|[限界])[ _.(（\[]*$")


def is_ratio(name: str) -> bool:
    """Whether a column name says that it holds ratios. A logarithm of one is already on the right scale."""
    return says(RATIO, name) and not says(_LOGGED, name)


def _percents(name: str) -> set[float]:
    plain, found = str(name).lower(), set()
    for m in _PERCENT.finditer(plain):
        after = _LEVEL_AFTER.match(plain, m.end())
        before = plain[: m.start()]
        alone = float(m[1]) < 1 and re.fullmatch(r"[\[(]?", before) and re.fullmatch(r"[\])]?", plain[m.end():])  # '[0.025'
        if alone or _LEVEL_BEFORE.search(before) or (after and not before[-1:].isalpha()):
            share = float(m[1]) < 1 and not (after and after[0].endswith("%"))  # 0.95 is 95%, but 0.5% is half a percent
            found.add(round(float(m[1]) * (100 if share else 1), 4))
    return found


def confidence(low: str, high: str) -> float:
    """The level of an interval in percent, going by the names of its limits; 95 when they do not say."""
    lower, upper = _percents(low), _percents(high)
    for a in lower:
        if a < 50 and round(100 - a, 4) in upper:  # '5 %' and '95 %' are the ends of a 90% interval
            return round(100 - 2 * a, 4)
    levels = [{n for n in found if n >= 50} for found in (lower, upper)]
    said = levels[0] & levels[1] or levels[0] | levels[1]
    if len(said) > 1:
        raise PlotError(f"{tag(low)} and {tag(high)} name different confidence levels. Choose two limits that belong together.")
    return said.pop() if said else 95.0


def _limits(df, names: list[str]) -> tuple[str | None, str | None]:
    low = next((c for c in names if says(LOWER, c) and not says(UPPER, c)), None)
    uppers = [c for c in names if says(UPPER, c) and not says(LOWER, c)]
    # A table with 90% and 95% limits side by side has two of each.
    high = next((c for c in uppers if low and _percents(c) == _percents(low)), uppers[0] if uppers else None)
    if len(names) != 3 or (low and high):
        return low, high
    # Three columns without telling names: the numbers show which one lies between the others.
    rows = df[names].dropna()
    for a, b, c in ((0, 1, 2), (1, 0, 2), (2, 0, 1)):  # estimate, lower, upper
        e, one, two = (rows[names[i]] for i in (a, b, c))
        for lo, hi, ends in ((one, two, (b, c)), (two, one, (c, b))):
            if len(rows) and ((lo <= e) & (e <= hi)).all() and (lo < hi).any():
                return names[ends[0]], names[ends[1]]
    return low, high


def forest_columns(df, x: str | None, ys: list[str], numeric: list[str], text: list[str]) -> tuple:
    ys = ys[:3]
    for c in ys:
        if c not in numeric:
            raise not_numbers(df, c, "estimate or a limit")
    if len(ys) < 2:
        rest = [c for c in numeric if c not in ys and c != x]
        low, high = _limits(df, [c for c in rest if not says(_NOT_AN_EFFECT, c)] if not ys else rest)
        middle = [c for c in rest if c not in (low, high) and not says(_NOT_AN_EFFECT, c)]
        if low and high and not ys:
            rows = df[[*middle, low, high]].dropna()
            between = [c for c in middle if len(rows) and ((rows[c] >= rows[low]) & (rows[c] <= rows[high])).all()]
            middle = [c for c in middle if says(RATIO, c) or says(EFFECT, c)] or between or middle
            middle = [c for c in middle if c in between] or middle
        ys = [c for c in ((ys or middle or [None])[0], low, high) if c]
    if len(ys) != 3 or len(set(ys)) < 3:
        spoilt = next((c for c in text if (says(LOWER, c) or says(UPPER, c) or is_ratio(c)) and reads_like_numbers(df[c])), None)
        if spoilt:
            raise not_numbers(df, spoilt, "estimate or a limit")
        raise PlotError("A forest plot needs three numeric columns: the estimate and its lower and upper confidence limits.")
    confidence(*ys[1:])
    # RevMan has an empty 'Subgroup' before 'Study', and in the subgroups of one trial the study is always the same.
    varied = [c for c in text if df[c].nunique() > 1] or text
    named = [c for c in varied if says(STUDIES, c)]
    whole = [c for c in named if STUDIES.fullmatch(_plain(c))]  # 'Study notes' and 'Trial registration' say more about a study
    return x or max(whole, key=lambda c: df[c].nunique(), default=next(iter(named or varied), None)), ys
