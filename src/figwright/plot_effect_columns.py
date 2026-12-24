"""Which columns of a table hold doses and responses, or estimates and their limits.

The rules are those of :mod:`figwright.plot_bio_columns`: a column the user named is
used or refused, and a table without a clear answer is an error.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from .plot_bio_columns import NOT_TIME, first_named, group_column, not_numbers, reads_like_numbers, says, tag, words
from .plot_filters import PlotError, is_number

# ----------------------------------------------------------------------- dose-response
_SUBSTANCE = r"compounds?|drugs?|cmpds?|inhibitor|agent|molecule|ligand|cell ?lines?|cells?|strain|genotype", "化合物|药物|药品|抑制剂|细胞|品系"
_SUBSTANCES = words(*_SUBSTANCE)
COMPOUNDS = words(rf"{_SUBSTANCE[0]}|treat\w*|groups?", rf"{_SUBSTANCE[1]}|分组|组别|处理")
_DOSES = words(r"dose|doses|dosage|conc\w*|[npuµμm]m|[npuµμm]?mol/l|[npuµμm]?g/(?:ml|l|kg)|(?:log|lg|ln) ?(?:10)? ?[(\[]? ?[mcd]", "剂量|浓度|给药量")
_LOGARITHM = re.compile(r"(?<![a-z])(?:log|lg|ln)(?:10|2|e)?(?:(?![a-z0-9])|(?=(?:dos|conc|molar|drug|compound|(?:ant)?agonist|inhibitor|ligand)|[mc](?![a-z])))|对数")
_NEGATIVE_LOGARITHM = re.compile(r"(?:^|[\s(（\[])[-−–] ?(?:log|lg)|负对数")
_LARGEST_LOGARITHM = 45  # e^45 is beyond any concentration in any unit, so larger numbers are plain doses
_RESPONSES = re.compile(r"resp|viab|inhib(?!itor)|activ(?!ator)|surviv|growth(?! factor)|signal|percent|%|反应|活性|抑制(?!剂)|存活|响应")
_READINGS = words(r"od(?: ?\d{3})?|a\d{3}|abs(?:orbance)?|optical density|fluor\w*|lumi\w*|rfu|rlu|mfi|cpm|dpm|intensity|readings?|readout|values?|counts?",
                  "吸光|光密度|荧光|发光|信号|强度|读数|计数|测[量定]值|数值|活力|增殖")
_MEANS = words("mean|avg|average", "均值|平均")
_NOT_A_RESPONSE = words(r"id|no|plate|well|rep\w*|batch|run|day|passage|n|sd|sem|se|std|cv|stdev|error|ci|lower|upper|low|high",
                         "编号|序号|板|孔|重[复複]|平行|批次|标准差|标准误|误差|下限|上限")

# A heading such as 'A rep 2', 'Viability_R2', '药物A复孔2', 'OD (2)' or 'Plate 2 (%)': what was measured, a word for repeating it, and a number.
_SAYS_REPLICATE = r"rep(?:licate|eat)?s?|(?:du|tri)plicates?", r"[复複副]孔|平行(?:样品?|孔|组|实验)?|重[复複](?:孔|样|组|实验|测[定量])?"
_COUNT, _UNIT = r"\d+|[一二三四五六七八九十]", r"(?P<unit>\s*[(（\[][^()（）\[\]]*[^\d\s()（）\[\]][^()（）\[\]]*[)）\]])?"
_NUMBERED = [re.compile(pattern + _UNIT, re.IGNORECASE) for pattern in (
    rf"(?P<stem>.*?)(?:^|[\s_.\-]+)(?P<word>{_SAYS_REPLICATE[0]}|well|plate|run|batch|assay|trial|exp(?:t|eriment)?)(?:[\s_.\-]*[(（#]?(?P<at>\d+)|[\s_.\-]+[(（]?(?P<letter>[a-h]))[)）]?",
    r"(?P<stem>.*?)(?:^|[\s_.\-]+)(?P<word>[rn])[\s_.\-]*[(（#]?(?P<at>\d+)[)）]?",
    rf"(?P<stem>.*?)[\s_.\-]*(?P<word>{_SAYS_REPLICATE[1]}|孔|板|批次?|实验)[\s_.\-]*[(（#]?(?P<at>{_COUNT}|[a-h])[)）]?",
    rf"(?P<stem>.*?)[\s_.\-]*第\s*(?P<at>{_COUNT})\s*(?P<word>次(?:重复|实验|测[定量])?|[复複副]?孔|板|批次?)",
    r"(?P<stem>.*?)(?P<gap>[\s_.\-]*[(（#]?)(?P<at>\d+)[)）]?",
)]
_REPLICATE_WORD = re.compile("|".join(_SAYS_REPLICATE), re.IGNORECASE)


class _Heading(NamedTuple):
    stem: str  # what was measured, with its unit
    word: str  # the word for a repetition, if there is one
    at: str
    apart: bool  # something stands between the name and the number


def _numbered(name: str) -> _Heading | None:
    for pattern in _NUMBERED if len(name) <= 200 else ():
        m = pattern.fullmatch(name.strip())
        if m:
            part = m.groupdict()
            stem = part["stem"].strip()
            return _Heading(stem + (part["unit"] or "" if stem else ""), part.get("word") or "", part["at"] or part["letter"], bool(part.get("gap") or part.get("word")))
    return None


def _repeats(name: str) -> str:
    """The word for a repetition in a heading, as in 'Plate 2' or '复孔2'."""
    numbered = _numbered(name)
    return numbered.word if numbered else ""


def _responds(name: str) -> bool:
    return bool(_RESPONSES.search(name.lower()))


def _in_turn(numbers: list[str], first: int) -> bool:
    """1, 2, 3 count repetitions. 24, 48, 72 are hours, and 450 and 630 wavelengths."""
    found = sorted(int(n) for n in numbers if n.isdecimal())
    return len(found) == len(numbers) and any(found == list(range(at, at + len(found))) for at in range(first + 1))


def curve_names(columns: list[str]) -> list[str]:
    """What each response column of a wide table belongs to: replicates share one name.

    ``A_1, A_2, B_1, B_2``, ``A rep 1, A rep 2`` and ``OD1, OD2`` are replicates, and so is a
    heading that occurs twice. ``cmpd_1, cmpd_2`` may as well be two compounds and ``JAK1, JAK2``
    two enzymes, so they stay apart.
    """
    parts = {c: _numbered(c) for c in columns}
    stems: dict[str, list[str]] = {}
    for m in parts.values():
        if m:
            stems.setdefault(m.stem, []).append(m.at)
    several = [sorted(ats) for ats in stems.values() if len(ats) > 1]
    repeated = len(several) > 1 and all(ats == several[0] for ats in several)

    def name(c: str) -> str:
        m = parts[c]
        if not m or m.word:
            return m.stem if m else c
        plain, quantity = m.stem in parts, _responds(m.stem) or says(_READINGS, m.stem)
        same = (plain or len(stems[m.stem]) > 1) and (quantity or (m.apart and (plain or repeated)))
        return m.stem if same and _in_turn(stems[m.stem], 2 if plain else 1) else c

    return [name(c) for c in columns]


def _measured(name: str) -> bool:
    numbered = _numbered(name)  # 'Rep 1' holds values, 'Rep' says which replicate a row is
    return not says(_NOT_A_RESPONSE, numbered.stem if numbered else name)


def _other_than_the_dose(name: str) -> bool:
    """Not the dose again in another unit, nor a number for each group."""
    return _responds(name) or not (says(_DOSES, name) or COMPOUNDS.fullmatch(name.strip().lower()))


def _replicates(columns: list[str]) -> list[str]:
    shared = curve_names(columns)
    return [c for c, stem in zip(columns, shared, strict=True) if shared.count(stem) > 1]


def _responses(df, names: list[str], alone: bool) -> list[str]:
    """The response columns: one, or all the replicates of a wide table when no column holds the compound."""
    usable = [c for c in names if _measured(c)]
    usable = [c for c in usable if _other_than_the_dose(c)] or usable
    single = [c for c in usable if not says(_MEANS, c)]
    hits = [c for c in single if _responds(c)]
    replicates = _replicates(hits or single)
    if len(hits) != 1 and replicates and (alone or len(set(curve_names(replicates))) == 1):
        return replicates
    means = [c for c in usable if says(_MEANS, c)]
    if alone and len(means) > 1:
        return means
    best = hits or [c for c in means if _responds(c)] or [c for c in single if says(_READINGS, c)]
    return best[:1] or [max(usable, key=lambda c: df[c].nunique())] if usable else []


def _unnamed_dose(df, names: list[str], ys: list[str]) -> str | None:
    """A dose column without a telling name: the first of two measured columns, or the one before a block of replicates."""
    usable = [c for c in names if _measured(c)]
    first = next((c for c in usable if not _responds(c) and not says(_READINGS, c) and not _repeats(c)), None)
    if not first or says(NOT_TIME, first) or df[first].nunique() < 3:
        return None
    rest = [*ys, *(c for c in usable if c != first)]
    return first if rest and len(set(curve_names(rest))) < max(2, len(rest)) else None


def is_logarithm(df, name: str) -> bool:
    """Whether a dose column says that it holds logarithms, and its numbers could be."""
    return bool(_LOGARITHM.search(name.lower())) and not df[name].max() > _LARGEST_LOGARITHM


def one_dose_each(df, dose: str, column: str) -> bool:
    """Whether every label of a column stands beside one dose only, so that none of them can have a curve."""
    rows = df[[column, dose]].dropna()
    return rows[dose].nunique() > 1 and bool(rows.groupby(rows[column].astype(str))[dose].nunique().max() == 1)


def _names_the_dose(df, dose: str, column: str) -> bool:
    """'Vehicle', 'low' and 'high' beside 0, 1 and 10: another name for the dose. Several labels may share the zero dose.

    Under 'Drug' they would be different drugs, each tested at one dose, and one curve through them means nothing.
    """
    if says(_SUBSTANCES, column) or not one_dose_each(df, dose, column):
        return False
    rows = df[[column, dose]].dropna()
    rows = rows[rows[dose] != 0]
    return rows.empty or bool(rows[column].astype(str).groupby(rows[dose]).nunique().max() == 1)


def _compound(df, x: str | None, taken: list[str]) -> tuple[str | None, list[str]]:
    """The column that says which compound a row belongs to, and the ones passed over because they only name the dose."""
    numeric = [c for c in df.columns if is_number(df[c])]
    # '10 µM' is a dose or a response, but '5-FU' and '12b' under 'Drug' are compounds. 'Cell viability' names no cells.
    amounts = [c for c in df.columns if (_responds(c) or says(_READINGS, c) if c in numeric else reads_like_numbers(df[c]) and (_responds(c) or says(_DOSES, c) or not says(COMPOUNDS, c)))]
    labels: list[str] = []
    while True:
        # A column with too many compounds counts as well: one curve through nine of them has an EC50 that belongs to none.
        group = next(filter(None, group_column(df, numeric, (*taken, *amounts, *labels), COMPOUNDS)), None)
        if not (x and group and _names_the_dose(df, x, group)):
            return group, labels
        labels.append(group)


def dose_notes(df, spec: dict) -> list[str]:
    """What a fit does not show about the responses it was made from."""
    x, ys = spec["x"], spec["y"]
    notes = [f"{tag(c)} looks like averages, so the limits of an EC50 leave out the spread between replicates; use the single measurements if you have them" for c in ys if says(_MEANS, c)][:1]
    pooled = [c for c in _replicates(ys) if not _REPLICATE_WORD.fullmatch(_repeats(c))]
    if pooled:
        notes.append(f"read as replicates of the same measurement: {', '.join(tag(c) for c in pooled[:6])}{', ...' if len(pooled) > 6 else ''}; if they are not, choose one of them as the response")
    labels = _compound(df, x, [x, *ys])[1] if "group" in spec["guessed"] else []
    if labels:
        notes.append(f"{tag(labels[0])} only gives each dose a name, so it was not used as the compound")
    others = [c for c in df.columns if c not in (x, spec["group"], *ys, *labels) and is_number(df[c]) and _measured(c) and _other_than_the_dose(c)]
    if "y" in spec["guessed"]:
        if any(_responds(c) for c in ys):
            others = [c for c in others if _responds(c)]
    else:  # the user's own choice: only a replicate of the same thing is worth a word
        mine = set(curve_names([*ys, *others])[:len(ys)])
        others = [c for c, name in zip(others, curve_names([*ys, *others])[len(ys):], strict=True) if name in mine]
    if _replicates(ys):
        others = [c for c in others if not says(_MEANS, c)]  # the average of what was fitted
    if others:
        notes.append(f"only {', '.join(tag(c) for c in ys[:4])} {'were' if len(ys) > 1 else 'was'} fitted; not used: {', '.join(tag(c) for c in others[:6])}{', ...' if len(others) > 6 else ''}. To fit them together, put all responses in one column and the compound in another")
    return notes


def dose_columns(df, x: str | None, ys: list[str], group: str | None, open_group: bool, numeric: list[str]) -> tuple:
    for name, part in [(x, "dose"), *((c, "response") for c in ys)]:
        if name and name not in numeric:
            raise not_numbers(df, name, part)
    spare = [c for c in numeric if c not in (x, group, *ys)]
    text = [c for c in df.columns if c not in numeric and reads_like_numbers(df[c])]
    if not x:
        x = first_named([c for c in spare if not is_logarithm(df, c)], _DOSES) or first_named(spare, _DOSES)
        if not x and first_named(text, _DOSES):
            raise not_numbers(df, first_named(text, _DOSES), "dose")
        x = x or _unnamed_dose(df, spare, ys)
    if x and is_logarithm(df, x):
        power = "10^-x" if _NEGATIVE_LOGARITHM.search(x.lower()) else "10^x"
        raise PlotError(f"{tag(x)} holds logarithms, going by its name, and a dose-response chart needs the doses themselves. Convert them back first, with {power} for a log10 value. If they are plain doses already, take the logarithm out of the column's name.")
    labels: list[str] = []
    if open_group:
        group, labels = _compound(df, x, [c for c in (x, *ys) if c])
    ys = ys or _responses(df, [c for c in numeric if c not in (x, group, *labels)], alone=not group)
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
