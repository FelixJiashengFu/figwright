"""Which columns of a table hold doses and responses, or estimates and their limits.

The rules are those of :mod:`figwright.plot_bio_columns`: a column the user named is
used or refused, and a table without a clear answer is an error.
"""

from __future__ import annotations

import re

from .plot_bio_columns import NOT_TIME, first_named, group_column, not_numbers, reads_like_numbers, says, tag, words
from .plot_filters import PlotError, is_number

# ----------------------------------------------------------------------- dose-response
COMPOUNDS = words(r"compounds?|drugs?|cmpds?|treat\w*|inhibitor|agent|molecule|ligand|cell ?lines?|cells?|strain|genotype|groups?", "化合物|药物|药品|抑制剂|细胞|分组|组别|处理|品系")
_DOSES = words(r"dose|doses|dosage|conc\w*|[npuµμm]m|[npuµμm]?mol/l|[npuµμm]?g/(?:ml|l|kg)|log ?m", "剂量|浓度|给药量")
_RESPONSES = re.compile(r"resp|viab|inhib|activ|surviv|growth|signal|percent|%|反应|活性|抑制|存活|响应")
_MEANS = words("mean|avg|average", "均值|平均")
_NOT_A_RESPONSE = words(r"id|no|plate|well|rep\w*|batch|run|day|passage|n|sd|sem|se|std|cv|stdev|error|ci|lower|upper|low|high",
                         "编号|序号|板|孔|重复|批次|标准差|标准误|误差|下限|上限")
_REPLICATE = re.compile(r"(?P<stem>.*?)(?:(?:^|[\s_.\-]+)(?P<word>rep(?:licate)?s?|重复|well|孔|r|n)?[\s_.\-]*[(#（]?(?P<at>\d+)[)）]?)", re.IGNORECASE)


def curve_names(columns: list[str]) -> list[str]:
    """What each response column of a wide table belongs to: replicates share one name.

    ``A_1, A_2, B_1, B_2`` and ``A rep 1, A rep 2`` are replicates, and so is a heading that
    occurs twice. ``cmpd_1, cmpd_2, cmpd_3`` may as well be three compounds, so they stay apart.
    """
    parts = {c: _REPLICATE.fullmatch(c.strip()) for c in columns}
    stems: dict[str, dict[str, str]] = {}
    for c, m in parts.items():
        if m:
            stems.setdefault(m["stem"].strip(), {})[c] = m["at"]
    numbered = [sorted(ats.values()) for ats in stems.values() if len(ats) > 1]
    repeated = len(numbered) > 1 and all(ats == numbered[0] for ats in numbered)

    def name(c: str) -> str:
        m = parts[c]
        if not m:
            return c
        stem = m["stem"].strip()
        same = m["word"] or stem in parts or (len(stems[stem]) > 1 and (repeated or _RESPONSES.search(stem.lower())))
        return stem if same else c

    return [name(c) for c in columns]


def _measured(name: str) -> bool:
    numbered = _REPLICATE.fullmatch(name.strip())  # 'Rep 1' holds values, 'Rep' says which replicate a row is
    return not says(_NOT_A_RESPONSE, numbered["stem"] if numbered else name)


def _responses(df, names: list[str], alone: bool) -> list[str]:
    """The response columns: one, or all the replicates of a wide table when no column holds the compound."""
    usable = [c for c in names if _measured(c)]
    hits = [c for c in usable if _RESPONSES.search(c.lower())]
    pool = hits or usable
    shared = curve_names(pool)
    replicates = [c for c, stem in zip(pool, shared, strict=True) if shared.count(stem) > 1]
    if len(hits) != 1 and replicates and (alone or len(set(curve_names(replicates))) == 1):
        return replicates
    means = [c for c in usable if says(_MEANS, c)]
    if alone and len(means) > 1:
        return means
    return hits[:1] or [max(usable, key=lambda c: df[c].nunique())] if usable else []


def _unnamed_dose(df, names: list[str], ys: list[str]) -> str | None:
    """A dose column without a telling name: the first of two measured columns, or the one before a block of replicates."""
    usable = [c for c in names if _measured(c)]
    first = next((c for c in usable if not _RESPONSES.search(c.lower())), None)
    if not first or says(NOT_TIME, first) or df[first].nunique() < 3:
        return None
    rest = [*ys, *(c for c in usable if c != first)]
    return first if rest and len(set(curve_names(rest))) < max(2, len(rest)) else None


def dose_notes(df, spec: dict) -> list[str]:
    """What a fit does not show about the responses it was made from."""
    ys = spec["y"]
    notes = [f"{tag(c)} looks like averages, so the limits of an EC50 leave out the spread between replicates; use the single measurements if you have them" for c in ys if says(_MEANS, c)][:1]
    others = [c for c in df.columns if c not in (spec["x"], spec["group"], *ys) and is_number(df[c]) and _measured(c)]
    if "y" in spec["guessed"]:
        if any(_RESPONSES.search(c.lower()) for c in ys):
            others = [c for c in others if _RESPONSES.search(c.lower())]
    else:  # the user's own choice: only a replicate of the same thing is worth a word
        mine = set(curve_names([*ys, *others])[:len(ys)])
        others = [c for c, name in zip(others, curve_names([*ys, *others])[len(ys):], strict=True) if name in mine]
    if others:
        notes.append(f"only {', '.join(tag(c) for c in ys[:4])} was fitted; not used: {', '.join(tag(c) for c in others[:6])}{', ...' if len(others) > 6 else ''}. To fit them together, put all responses in one column and the compound in another")
    return notes


def dose_columns(df, x: str | None, ys: list[str], group: str | None, open_group: bool, numeric: list[str]) -> tuple:
    for name, part in [(x, "dose"), *((c, "response") for c in ys)]:
        if name and name not in numeric:
            raise not_numbers(df, name, part)
    spare = [c for c in numeric if c not in (x, group, *ys)]
    text = [c for c in df.columns if c not in numeric and reads_like_numbers(df[c])]
    if not x:
        x = first_named(spare, _DOSES)
        if not x and first_named(text, _DOSES):
            raise not_numbers(df, first_named(text, _DOSES), "dose")
        x = x or _unnamed_dose(df, spare, ys)
    if open_group:
        # One curve through nine compounds has an EC50 that belongs to none of them.
        group = next(filter(None, group_column(df, numeric, (x, *ys, *text), COMPOUNDS)), None)
    ys = ys or _responses(df, [c for c in numeric if c not in (x, group)], alone=not group)
    if x and not ys and text:
        raise not_numbers(df, text[0], "response")
    if not x or not ys:
        raise PlotError("A dose-response plot needs a numeric dose column and a numeric response column. Name the dose column 'dose', or choose it yourself, and give every measurement a row of its own: dose, response, and the compound if there are several.")
    if group and len(set(curve_names(ys))) > 1:
        raise PlotError("Several response columns cannot be combined with a compound column. Choose one response column, or no compound column.")
    return x, ys, group


# -------------------------------------------------------------------------- forest plots
_BOUND = r"(?:(?:hr|or|rr|est|ci|95 ?%? ?ci|ci ?95|95) ?)*(?:{})(?: ?(?:95|ci|cl|bound|limit|\d))*"
_LOWER = words(_BOUND.format("lower|low|lo|lcl|lci|ll|lb|cil"), r"(?<![\d.])2\.5 ?%|下限|下界| l$")
_UPPER = words(_BOUND.format("upper|upp|high|hi|ucl|uci|ul|ub|ciu|cih"), r"97\.5 ?%|上限|上界| u$")
_LOGGED = re.compile(r"(?<![a-z])(?:log|ln)|对数")
_RATIO = words(r"(?:a|adj|m|mv|uv|c|s|i)?(?:or|rr|hr)|smr|odds|hazards?|(?:risk|rate|odds|hazard|response) ratio|relative risk|ratio",
                "比值比|优势比|风险比|危险比|危害比|率比|相对危险|相对风险|比值")
_EFFECT = words(r"est\w*|effect\w*|smd|wmd|md|rd|diff\w*|mean diff\w*|beta|b|coef\w*|hedges g|cohens? d|g", "效应|估计|均数差|均值差|差值|系数")
_NOT_AN_EFFECT = words(r"id|no|year|n|n\d|total|events?|cases?|weights?|p|p ?-?val\w*|se|sd|follow ?-?up|age", "年份|编号|序号|例数|样本量|权重|标准误|总数|年龄")
_STUDIES = words(r"stud(?:y|ies)|trials?|authors?|subgroups?|variables?|factors?", "研究|试验|作者|亚组|变量|因素")


def is_ratio(name: str) -> bool:
    """Whether a column name says that it holds ratios. A logarithm of one is already on the right scale."""
    return says(_RATIO, name) and not says(_LOGGED, name)


def _limits(df, names: list[str]) -> tuple[str | None, str | None]:
    low = next((c for c in names if says(_LOWER, c) and not says(_UPPER, c)), None)
    high = next((c for c in names if says(_UPPER, c) and not says(_LOWER, c)), None)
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
            middle = [c for c in middle if says(_RATIO, c) or says(_EFFECT, c)] or between or middle
            middle = [c for c in middle if c in between] or middle
        ys = [c for c in ((ys or middle or [None])[0], low, high) if c]
    if len(ys) != 3 or len(set(ys)) < 3:
        spoilt = next((c for c in text if (says(_LOWER, c) or says(_UPPER, c) or is_ratio(c)) and reads_like_numbers(df[c])), None)
        if spoilt:
            raise not_numbers(df, spoilt, "estimate or a limit")
        raise PlotError("A forest plot needs three numeric columns: the estimate and its lower and upper 95% limits.")
    return (x or first_named(text, _STUDIES) or (text[0] if text else None)), ys
