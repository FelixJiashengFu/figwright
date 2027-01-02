"""Which columns of a table hold doses, responses and compounds (see :mod:`figwright.plotting.bio_columns`)."""

from __future__ import annotations

import re
from typing import NamedTuple

from .bio_columns import NOT_TIME, first_named, group_column, not_numbers, plain, reads_like_numbers, says, tag, words
from .controls import NO_DRUG, untreated
from .filters import PlotError, is_number
from .repeats import counts_rows, named_repeat, numbers_repeats, only_replicates, side_of_a_plate

# ----------------------------------------------------------------------- dose-response
_DRUG = r"compounds?|drugs?|cmpds?|cpds?|inhibitors?|agents?|molecules?|ligands?", "化合物|药物|药品|药名|抑制剂"
_SUBSTANCE = rf"{_DRUG[0]}|cell ?lines?|cells?|strains?|genotypes?", f"{_DRUG[1]}|细胞|品系"
DRUGS, _SUBSTANCES = words(*_DRUG), words(*_SUBSTANCE)
COMPOUNDS = words(rf"{_SUBSTANCE[0]}|treat\w*|groups?", rf"{_SUBSTANCE[1]}|分组|组别|处理")
DOSES = words(r"dose|doses|dosage|conc\w*|[npuµμm]m|[npuµμm]?mol/l|[npuµμm]?g/(?:ml|l|kg)|(?:log|lg|ln) ?(?:10)? ?[(\[]? ?[mcd]", "剂量|浓度|给药量")
DOSE_WORD = words(r"(?:dose|doses|dosage)(?![ -]?(?:norm|corr|adj|resp|dep|group|level|label|name|no|id|num|index|rank))", "剂量(?!组|水平|编号|名称|反应|依赖)|给药量")
# 'logM', 'ln(conc)' and 'log10nM', but neither a cell line such as LN-229 nor doses in half-log steps.
_LOGARITHM = re.compile(
    r"(?<![a-z])(?<!half[ -])(?<!semi[ -])(?!l[ng][ -]?(?!10(?!\d))\d\d|lnc ?rna)(?:log|lg|ln)(?:[ _]?(?:10|2|e))?(?![ _-]?(?:phase|spaced|spacing|steps?)(?![a-z]))"
    r"(?:(?![a-z0-9])|(?=arithm|ged|trans|dos|conc|molar|drug|compound|cmpd|treat|(?:ant)?agonist|inhibitor|ligand|(?:c|[npuµμm]?(?:m|mol)|[npuµμm]g)(?![a-z])))"
    r"|(?<![a-z])log[dx](?![a-z])|对数|10 ?\^ ?[xn](?![a-z])")
_NEGATIVE_LOGARITHM = re.compile(r"(?:^|[\s(（\[])[-−–] ?(?:log|lg)|负对数")
_LARGEST_LOGARITHM = 45  # e^45 is beyond any concentration in any unit, so larger numbers are plain doses
_RESPONSES = re.compile(r"resp|viab|inhib(?!itor)|activ(?!ator)|surviv|growth(?! factor)|signal|反应|活性|抑制(?!剂)|存活|响应")
PERCENT = re.compile("percent|%")
_READING = (r"od(?: ?\d{3})?|a(?!549|431|375|172|498|673|204|253|427|704)\d{3}|abs(?:orbance)?|optical density|fluor(?:escen\w*)?|lumi(?:nescen\w*)?|rfu|rlu|mfi|cpm|dpm|intensity|readings?|readout|values?|counts?",
            "吸光|光密度|荧光|发光|信号|强度|读数|计数|测[量定]值|数值|活力|增殖")
READINGS = words(*_READING)
# A450 is an absorbance and A549 a cell line. A heading that ends like this names what was measured. 'Viability_drug' and 'Inhibition HDAC' end with what it was measured on.
_QUANTITY = re.compile(
    rf"(?:(?<![a-z])(?:{_READING[0]}|resp(?:onses?)?|viab(?:ility)?|inhib(?:ition)?|activ(?:ity|ities|ation)?|surviv(?:al)?|growth|signals?|percent(?:age)?|(?:viable|live|dead) cells?)|{_READING[1]}|反应|响应|活性|抑制|存活|百分)"
    r"(?: ?(?:\d{3}(?: ?nm)?|\d+ ?(?:h|hrs?|hours?|d|days?|min|小时|天)|rates?|ratios?|index|levels?|scores?|units?|values?|raw|norm(?:ali[sz]ed)?|corr(?:ected)?|[率值度量数比]|强度|程度|水平|分比|分率|结果))*$"
    r"|^(?:%|percent(?:age)?) ?(?:(?:of|untreated|control|ctrl|vehicle|dmso|max(?:imum|imal)?|viable|live|dead|cells?) ?)*$")
_BRACKETS = re.compile(r"[(（\[]([^()（）\[\]]*)[)）\]]")
_TIME_UNIT = re.compile(r"\s*(?:in |time,? ?)?(?:(?:h|hrs?|hours?|min\w*|d|days?|wks?|weeks?|months?)(?![a-z])|小?时|分钟|[天日周月])", re.IGNORECASE)
# 'HeLa drug 1, HeLa drug 2, A549 drug 1, A549 drug 2': the numbers tell drugs apart, not wells.
_COUNTED = re.compile(
    rf"(?:(?<![a-z])(?:{_SUBSTANCE[0]}|lines?|clones?|patients?|donors?|subjects?|animals?|mouse|mice|rats?|mut(?:ants?)?|variants?|(?:si|sh|sg) ?rnas?|groups?|samples?|targets?|channels?|days?|weeks?|hours?|time ?points?)"
    rf"|{_SUBSTANCE[1]}|细胞系|克隆|[药株组天周]|患者|病人|供体|动物|[小大]鼠|突变体?|样[品本]|靶点|通道|小时|时间点?)$")
MEANS = words("mean|avg|average", "均值|平均")
# 'SD', 'Viability SEM' and '95% CI low' go with a mean. 'Viability, low glucose' and 'OD450 KO low passage' were measured.
_SPREADS = r"(?:sd|sem|se|std(?: dev| err)?|cv|stdev|stderr|error|deviation|ci|cl|lcl|ucl|lower|upper)"
_SPREAD = re.compile(rf"{_SPREADS}(?: {_SPREADS}| limits?| bounds?| low| high)*|.* {_SPREADS}(?: limits?| bounds?| low| high)*|(?:sd|sem|se|std|cv|stdev|stderr) .*|.*(?:标准差|标准误|误差|下限|上限).*")
_WHICH_ROW = re.compile(r"(?:.* )?(?:id|no|nr)|days?|passages?|代次|天数?|第?天|.*(?:编号|序号)")

# A heading such as 'A rep 2', 'Viability (R2)', '药物A复孔2', 'OD (2)' or 'Plate 2 (%)': what was measured, a word for repeating it, and a number.
_SAYS_REPLICATE = r"rep(?:licate|eat)?s?|(?:du|tri)plicates?", r"[复複副]孔|平行(?:样品?|孔|组|实验)?|重[复複](?:孔|样|组|实验|测[定量])?"
_COUNT, _GAP, _UNIT = r"\d+|[一二三四五六七八九十]", r"[\s_.\-(（\[]", r"(?P<unit>\s*[(（\[][^()（）\[\]]*[^\d\s()（）\[\]][^()（）\[\]]*[)）\]])?"
_NUMBERED = [re.compile(pattern + _UNIT, re.IGNORECASE) for pattern in (
    rf"(?P<stem>.*?)(?:^|{_GAP}+)(?P<word>{_SAYS_REPLICATE[0]}|well|plate|run|batch|assay|trial|exp(?:t|eriment)?)(?:[\s_.\-]*[(（#]?(?P<at>\d+)|[\s_.\-]+[(（]?(?P<letter>[a-h]))[)）\]]?",
    rf"(?P<stem>.*?)(?:^|{_GAP}+)(?P<word>[rn])[\s_.\-]*[(（#]?(?P<at>\d+)[)）\]]?",
    rf"(?P<stem>.*?){_GAP}*(?P<word>{_SAYS_REPLICATE[1]}|孔|板|批次?|实验)[\s_.\-]*[(（#]?(?P<at>{_COUNT}|[a-h])[)）\]]?",
    rf"(?P<stem>.*?){_GAP}*第\s*(?P<at>{_COUNT})\s*(?P<word>次(?:重复|实验|测[定量])?|[复複副]?孔|板|批次?)[)）\]]?",
    r"(?P<stem>.*?)(?P<gap>[\s_.\-]*[(（\[#]?)(?P<at>\d+)[)）\]]?",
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


def responds(name: str) -> bool:
    return bool(_RESPONSES.search(name.lower()) or PERCENT.search(name.lower()))


def _in_turn(numbers: list[str], first: int) -> bool:
    """1, 2, 3 count repetitions. 24, 48, 72 are hours, and 450 and 630 wavelengths."""
    found = sorted(int(n) for n in numbers if n.isdecimal())
    return len(found) == len(numbers) and any(found == list(range(at, at + len(found))) for at in range(first + 1))


def _is_quantity(stem: str) -> bool:
    """Whether all of a heading says what was measured, so that a number behind it can only count the measurements."""
    bare = _BRACKETS.sub(" ", stem).lstrip(" _.-").rstrip(" _.-%")
    return bool(_QUANTITY.search(plain(bare)) or _QUANTITY.search(bare.lower())) if bare else "%" in stem


def headings(df, x: str | None) -> dict[str, str]:
    """The heading over each unnamed column: a merged cell over three wells leaves its name in the first of them only."""
    over: dict[str, str] = {}
    last = None
    for i, c in enumerate(df.columns):
        if c != f"column{i + 1}":
            last = c if c != x and is_number(df[c]) else None
        elif last and is_number(df[c]):
            over[c] = last
    return over


def curve_names(columns: list[str], over: dict[str, str] | None = None) -> list[str]:
    """What each response column of a wide table belongs to: replicates share one name. ``over`` comes from :func:`headings`."""
    if not over:
        return _curve_names(columns)
    called = [over.get(c, c) for c in columns]
    named = list(dict.fromkeys(called))
    names = dict(zip(named, _curve_names(named), strict=True))
    return [names[c] for c in called]


def _curve_names(columns: list[str]) -> list[str]:
    """The same for columns that all have a name.

    ``A_1, A_2, B_1, B_2``, ``A rep 1, A rep 2`` and ``OD1, OD2`` are replicates, and so is a
    heading that occurs twice. ``cmpd_1, cmpd_2`` and ``Viability_drug1, Viability_drug2`` may as
    well be two compounds and ``JAK1, JAK2`` two enzymes, so they stay apart.
    """
    parts = {c: _numbered(c) for c in columns}
    stems: dict[str, list[str]] = {}
    for m in parts.values():
        if m:
            stems.setdefault(m.stem, []).append(m.at)
    several = {stem: sorted(ats) for stem, ats in stems.items() if len(ats) > 1}
    ends = {counted[0] if (counted := _COUNTED.search(plain(stem))) else stem for stem in several}
    repeated = len(ends) > 1 and len({tuple(ats) for ats in several.values()}) == 1

    def name(c: str) -> str:
        m = parts[c]
        if not m or m.word:
            return m.stem if m else c
        plain, quantity = m.stem in parts, _is_quantity(m.stem)
        if not plain and any(_TIME_UNIT.match(unit) for unit in _BRACKETS.findall(m.stem)):
            return c  # in 'OD 1 (h)' and 'OD 2 (h)' the number is the time
        same = (plain or len(stems[m.stem]) > 1) and (quantity or (m.apart and (plain or repeated)))
        return m.stem if same and _in_turn(stems[m.stem], 2 if plain else 1) else c

    return [name(c) for c in columns]


def _is_spread(name: str) -> bool:
    """Whether a heading, or a part of it in brackets, names the spread around a mean or a limit of an interval."""
    numbered = _numbered(name)
    parts = re.split(r"[()（）\[\]]", numbered.stem if numbered else name)
    return any(_SPREAD.fullmatch(" ".join(re.findall(r"[^\W\d_]+", plain(part)))) for part in parts)


def _measured(name: str) -> bool:
    """Whether a column could be the response, going by its name."""
    numbered = _numbered(name)  # 'Rep 1' and 'Viability day 1' hold values, 'Rep' and 'Day' say which row it is
    stem = numbered.stem if numbered else name
    return not _is_spread(name) and not (_WHICH_ROW.fullmatch(plain(stem)) or named_repeat(stem))


def _is_the_dose_again(df, name: str, x: str) -> bool:
    """The same doses in another unit, or their logarithms. The numbers tell, as 'IL-6 (pg/ml)' and 'Plasma conc' are measured."""
    import numpy as np

    rows = df[[x, name]].dropna()
    dose, other = (rows[c][rows[x] > 0].to_numpy(dtype=float) for c in (x, name))
    if np.unique(dose).size < 2:
        return True
    factor = other[dose.argmax()] / dose.max()
    if factor > 0:
        rounding = other[other > 0].min() / 2  # 0.0003 may have become 0.000 or 0.001
        if (np.abs(other - factor * dose) <= 0.02 * factor * dose + rounding).all():
            return True
    return _says_logarithm(name) and np.unique(other).size > 1 and bool(np.corrcoef(np.log(dose), other)[0, 1] > 0.995)


def _just_a_number(df, name: str, heading: str, by: list[str]) -> bool:
    """The numbers of samples, animals or repeats, unless the heading says that they were measured."""
    return not responds(heading) and not says(READINGS, heading) and (counts_rows(df, name, by) or numbers_repeats(df, name))


def _other_than_the_dose(df, name: str, x: str | None, heading: str) -> bool:
    """Not the dose again, nor a number for each compound, nor the same number in every row."""
    if df[name].nunique() < 2:
        return False
    if responds(heading):
        return True
    if says(DOSE_WORD, heading):
        return False
    if COMPOUNDS.fullmatch(heading.strip().lower()) and (not x or df[name][df[x] != 0].nunique() < 2 or _numbers_compounds(df, x, name)):
        return False  # 'Treated' may hold readings, but also 0 for the vehicle and 1 for every dose
    return not (x and (says(DOSES, heading) or _says_logarithm(heading)) and _is_the_dose_again(df, name, x))


def replicate_columns(columns: list[str], over: dict[str, str]) -> list[str]:
    shared = curve_names(columns, over)
    return [c for c, stem in zip(columns, shared, strict=True) if shared.count(stem) > 1]


def _responses(df, x: str | None, names: list[str], alone: bool) -> list[str]:
    """The response columns: one, or all the replicates of a wide table when no column holds the compound."""
    over = headings(df, x)
    called = {c: over.get(c, c) for c in names}
    usable = [c for c in names if _measured(called[c])]
    usable = [c for c in usable if _other_than_the_dose(df, c, x, called[c]) and not _just_a_number(df, c, called[c], [x] if x else [])] or usable
    usable = [c for c in usable if not (x and _crossed(df, x, c))] or usable  # 'Serum (%)' with a series of doses at 0 and at 10
    single = [c for c in usable if not says(MEANS, called[c])]
    hits = [c for c in single if _RESPONSES.search(called[c].lower())] or [c for c in single if responds(called[c])]
    replicates = replicate_columns(hits or single, over)
    if len(hits) != 1 and replicates and (alone or len(set(curve_names(replicates, over))) == 1):
        return replicates
    means = [c for c in usable if says(MEANS, called[c])]
    if alone and len(means) > 1:
        return means
    best = hits or [c for c in means if responds(called[c])] or [c for c in single if says(READINGS, called[c])]
    if best or not usable:
        return best[:1]
    return [max(usable, key=lambda c: df[c].nunique())]


def _unnamed_dose(df, names: list[str], ys: list[str]) -> str | None:
    """A dose column without a telling name: the first of two measured columns, or the one before a block of replicates."""
    over = headings(df, None)
    usable = [c for c in names if _measured(over.get(c, c))]
    first = next((c for c in usable if not responds(c) and not says(READINGS, c) and not _repeats(c)), None)
    if not first or first in over or says(NOT_TIME, first) or df[first].nunique() < 3:
        return None
    over = headings(df, first)
    rest = [*ys, *(c for c in usable if c != first)]
    return first if rest and len(set(curve_names(rest, over))) < max(2, len(rest)) else None


def _says_logarithm(name: str) -> bool:
    """'log dose', and 'DoseLog' as well."""
    return any(_LOGARITHM.search(text.lower()) for text in (name, re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)))


def is_logarithm(df, name: str) -> bool:
    """Whether a dose column says that it holds logarithms, and its numbers could be."""
    return _says_logarithm(name) and not _spaced_like_doses(df[name])


def _spaced_like_doses(series) -> bool:
    """Doses go up by factors and over a wide range, as 0.01, 0.1, 1 and 10 do. Their logarithms go up in steps."""
    import numpy as np

    levels = np.unique(series.dropna().to_numpy(dtype=float))
    if not levels.size or levels[-1] > _LARGEST_LOGARITHM:
        return bool(levels.size)
    positive = levels[levels > 0]
    if levels[0] < 0 or positive.size < 4 or positive[-1] < 30 * positive[0]:
        return False
    steps, factors = np.diff(positive), np.diff(np.log(positive))
    return bool(factors.std() / factors.mean() < steps.std() / steps.mean())


def one_dose_each(df, dose: str, column: str) -> bool:
    """Whether every label of a column stands beside one dose only, so that none of them can have a curve."""
    rows = df[[column, dose]].dropna()
    return rows[dose].nunique() > 1 and bool(rows.groupby(rows[column].astype(str))[dose].nunique().max() == 1)


_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_AMOUNT = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:[npuµμmk]?(?:mol|g|m|l|iu|u|gy)(?![a-z])(?:\s*/\s*(?:[mµμu]?l|kg|d|day|m2|m²|well)(?![a-z0-9]))*"
    r"|%|ppm|ppb|mpk|倍|[毫微纳]?(?:克|摩尔?|升)(?:/(?:千克|公斤|毫?升))?)")
_LEVEL = re.compile(
    r"(?<![a-z])(?:(?:very|ultra|super|extra|low(?:er|est|ish)?|mid(?:dle)?|med(?:ium|ian)?|inter(?:mediate)?|mod(?:erate)?|high(?:er|est)?|max(?:imum|imal)?|min(?:imum|imal)?"
    r"|dos(?:e|es|age)|conc(?:entration)?|groups?|grp|levels?)[ _.\-]*)+(?![a-z])|[极很超最较低中高小大第号组]|剂量|浓度|给药|水平|[\W_]+")
_COUNTING = str.maketrans("一二三四五六七八九甲乙丙丁戊己庚辛", "12345678912345678")


def _beside_the_dose(labels: list[str]) -> tuple[list[str], list[list[float]]]:
    """What labels, in the order of their doses, say beside the height of the dose, and their numbers. A vehicle in front is left out."""
    left, numbers = [], []
    for label in labels:
        text = _AMOUNT.sub(" ", label.lower().translate(_COUNTING))
        numbers.append([float(n) for n in _NUMBER.findall(text)])
        left.append(" ".join(word.rstrip("s") for word in _LEVEL.sub(" ", _NUMBER.sub(" ", text)).split()))
    if left and NO_DRUG.fullmatch(left[0]):  # a log axis has no zero, so a table may give the vehicle a tiny dose
        left, numbers = left[1:], numbers[1:]
    if all(re.fullmatch("v?[lmh]d?", name) for name in left):
        left = [""]
    elif len(set(left)) > 1 and all(re.fullmatch("[a-z]", name) for name in left) and not any(_AMOUNT.search(label.lower()) for label in labels):
        left, numbers = [""], [[ord(name), *more] for name, more in zip(left, numbers, strict=True)]
    return left, numbers


def _only_levels(labels: list[str], doses: list[float]) -> bool:
    """Whether labels, in the order of their doses, say no more than how high each dose is: 'low' and 'high', 'G1' and 'G2', '3 mg/kg'.

    Whatever else they say has to be the same in all of them. 'cisplatin' and 'taxol' are two drugs, and so is a
    positive control beside the doses of the test compound, also when it is called 'G6' and has a dose out of turn.
    """
    left, numbers = _beside_the_dose(labels)
    if len(set(left)) > 1 or numbers not in (sorted(numbers), sorted(numbers, reverse=True)):
        return False
    counted = any(numbers) and [n[-1:] for n in numbers] != [[d] for d in doses[len(doses) - len(numbers):]]
    return not (counted and left and says(_SUBSTANCES, left[0]))  # 'Compound 1' and 'Compound 2'


def _names_the_dose(df, dose: str, column: str) -> bool:
    """'Vehicle', 'low' and 'high' beside 0, 1 and 10: another name for the dose. Several labels may share the zero dose.

    Under 'Drug' they would be different drugs, each tested at one dose, and one curve through them means nothing.
    """
    if says(_SUBSTANCES, column) or not one_dose_each(df, dose, column):
        return False
    rows = df[[column, dose]].dropna()
    pairs = rows[rows[dose] != 0].assign(**{column: rows[column].astype(str)}).drop_duplicates().sort_values(dose)
    return pairs.empty or (pairs[dose].is_unique and _only_levels(pairs[column].tolist(), pairs[dose].astype(float).tolist()))


def _one_each(df, dose: str, column: str) -> bool:
    """Whether each dose has one label. Forty cells with a dose each are no forty drugs."""
    rows = df[df[dose].notna() & (df[dose] != 0)]
    return bool(rows[column].notna().all() and rows.groupby(dose)[column].nunique().max() == 1)


def _several_names(df, dose: str, column: str) -> bool:
    """Whether a column names something else beside each dose: 'cisplatin', 'taxol', or 'low', 'high' and 'positive control'."""
    rows = df[df[dose].notna() & (df[dose] != 0)]
    if is_number(df[column]) or rows[column].isna().any() or not one_dose_each(rows, dose, column):
        return False
    labels = rows.sort_values(dose, kind="stable")[column].astype(str).drop_duplicates()
    return len(set(_beside_the_dose(labels.tolist())[0])) > 1


def _single_doses(df, x: str, names: list[str]) -> list[str]:
    """Columns that hold a label for each dose where ``group_column`` looks no further: a single row for each, or a heading such as 'Dose group'."""
    def fits(c: str) -> bool:
        if says(COMPOUNDS, c) and not says(DOSES, c) and one_dose_each(df, x, c):
            return says(DRUGS, c) or _one_each(df, x, c)
        return (says(COMPOUNDS, c) or says(DOSES, c) or reads_like_numbers(df[c])) and _several_names(df, x, c)

    return [c for c in names if not is_number(df[c]) and not responds(c) and not numbers_repeats(df, c) and fits(c)]


def _compound(df, x: str | None, taken: list[str]) -> tuple[str | None, list[str]]:
    """The column that says which compound a row belongs to, and the ones passed over because they only name the dose."""
    numeric = [c for c in df.columns if is_number(df[c])]
    # '10 µM' is a dose or a response, but '5-FU' and '12b' under 'Drug' are compounds. 'Cell viability' names no cells.
    amounts = [c for c in df.columns if (responds(c) or says(READINGS, c) if c in numeric else reads_like_numbers(df[c]) and (responds(c) or says(DOSES, c) or not says(COMPOUNDS, c)))]
    amounts += [c for c in numeric if x and c != x and says(COMPOUNDS, c) and not _numbers_compounds(df, x, c)]  # the readings of 'Drug A'
    labels: list[str] = []
    rows = [c for c in df.columns if c not in numeric and numbers_repeats(df, c) and not side_of_a_plate(c)]  # and those of a plate, if each has a dose of its own
    while True:
        # A column with too many compounds counts as well: one curve through nine of them has an EC50 that belongs to none.
        group = next(filter(None, group_column(df, numeric, (*taken, *amounts, *labels, *rows), COMPOUNDS)), None)
        if x and not group:
            group = next(iter(_single_doses(df, x, [c for c in df.columns if c not in (*taken, *labels, *rows)])), None)
        if not (x and group and _names_the_dose(df, x, group)):
            return group, labels
        (rows if numbers_repeats(df, group) else labels).append(group)


def _crossed(df, x: str, c: str) -> bool:
    """Whether several labels of a column each have a series of doses.

    Of numbers, and of text such as '24h' and '10% FBS', it takes more: they could be readings that happen to
    repeat. Of numbers, most must have a series, and either the doses start again wherever the label changes, or
    the labels fill most of the grid of labels and doses. A few lost wells, or groups of unequal size, change neither.
    """
    rows = df[[c, x]].dropna()
    if rows.empty:
        return False
    if not is_number(df[c]):
        return bool((rows.groupby(c, sort=False)[x].nunique() > 1).sum() > 1) and (not reads_like_numbers(df[c]) or 2 * rows[c].nunique() <= len(rows))
    dosed = rows[rows[x] != 0]
    if not _have_series(dosed, x, c):
        return False
    if _start_again(rows[c], rows[x]) or _start_again(dosed[c], dosed[x]):
        return True
    return dosed.groupby([c, x], sort=False).ngroups >= 0.75 * dosed[c].nunique() * dosed[x].nunique()


def _have_series(dosed, x: str, c: str) -> bool:
    """Whether most labels, and more than one, stand beside at least three doses, or beside two if there are no more than three."""
    if 2 * dosed[c].nunique() > len(dosed):
        return False
    doses = dosed.groupby(c, sort=False)[x].nunique()
    return bool((doses >= (3 if dosed[x].nunique() > 3 else 2)).sum() > max(1, len(doses) / 2))


def _start_again(labels, doses) -> bool:
    import numpy as np

    changes, step = labels.ne(labels.shift()).iloc[1:], np.sign(doses.diff().iloc[1:])
    onward = np.sign(step[~changes].sum())
    return bool(onward and (step[changes] == -onward).mean() > 0.9)


def _evenly(dosed, x: str, c: str) -> bool:
    """Whether every label has about as many rows at each dose as the others. Readings fall as they like, so theirs differ by more."""
    rows = dosed.groupby([c, x]).size().unstack(fill_value=0).to_numpy(dtype=float)
    expected = rows.sum(axis=1, keepdims=True) * rows.sum(axis=0) / rows.sum()
    return bool(((rows - expected) ** 2 / expected).sum() < 0.3 * (rows.shape[0] - 1) * (rows.shape[1] - 1))


def _numbers_compounds(df, x: str, c: str) -> bool:
    """Whether numbers stand for compounds, as 1 and 2 under 'Drug' do: each has a series of doses, or one dose in several rows.

    The readings of a drug that does nothing repeat as well. So numbers other than 0, 1, 2 need a table in which
    everything else that was measured is called a response, or about as many rows for each number at every dose.
    """
    rows = df[[c, x]][df[x] != 0].dropna()
    labels = sorted(rows[c].unique())
    if one_dose_each(rows, x, c):
        return 2 * len(labels) <= len(rows)
    controls = [o for o in df.columns if o != x and is_number(df[o]) and untreated(o)]
    if c in controls or (controls and _have_series(rows, x, c) and not _evenly(rows, x, c)):
        return False  # the untreated beside the treated: both are readings
    bare = (COMPOUNDS.fullmatch(plain(c)) and not re.fullmatch("treated|cells?", plain(c))) or re.fullmatch("treatment groups?", plain(c))  # 'Treated' counts the animals
    if bare and 1 < len(labels) <= len(rows) / 2 and not controls and any(o not in (x, c) and is_number(df[o]) and _measured(o) for o in df.columns):
        return True
    if not _have_series(rows, x, c):
        return False
    counted = labels[0] in (0, 1) and labels == [labels[0] + i for i in range(len(labels))]
    called = (bool(responds(o) or says(READINGS, o)) for o in df.columns if o not in (x, c) and is_number(df[o]) and _measured(o))
    first = next(called, None)  # None if nothing else was measured: then these are the readings
    return first is not None and (counted or (first and all(called)) or (_crossed(df, x, c) and _evenly(rows, x, c)))


def _mixed(df, spec: dict, labels: list[str]) -> list[str]:
    """Columns whose labels share a curve although each of them has a series of doses, such as two cell lines below one compound."""
    x, group = spec["x"], spec["group"]

    def share(c: str) -> bool:
        apart = df.groupby(group, sort=False)[c].nunique().max() if group else df[c].nunique()
        return (apart > 1 and _crossed(df, x, c)) or (_several_names(df, x, c) and _one_each(df, x, c))

    return [c for c in df.columns if c not in (x, group, *spec["y"], *labels) and share(c)]


def dose_notes(df, spec: dict) -> list[str]:
    """What a fit does not show about the responses it was made from."""
    x, ys = spec["x"], spec["y"]
    over = headings(df, x)
    notes = [f"{tag(x)} was read as plain doses, going by its numbers, although its name speaks of a logarithm; if it holds logarithms, convert them back first"] if _says_logarithm(x) else []
    notes += [f"{tag(c)} looks like averages, so the limits of an EC50 leave out the spread between replicates; use the single measurements if you have them" for c in ys if says(MEANS, c)][:1]
    pooled = [c for c in replicate_columns(ys, over) if not _REPLICATE_WORD.fullmatch(_repeats(c))]
    if pooled:
        notes.append(f"read as replicates of the same measurement: {', '.join(tag(c) for c in pooled[:6])}{', ...' if len(pooled) > 6 else ''}; if they are not, choose one of them as the response")
    labels = _compound(df, x, [x, *ys])[1] if "group" in spec["guessed"] else []
    if labels:
        notes.append(f"{tag(labels[0])} was read as a name for each dose and not as the compound; if its labels are different compounds, choose it as the compound")
    crossed = _mixed(df, spec, labels)
    repeats = [c for c in df.columns if c not in (x, *ys) and numbers_repeats(df, c)]
    told = [c for c in crossed if c in repeats and not only_replicates(c)]
    if told:
        notes.append(f"read as numbers of repeats, whose rows share one curve: {', '.join(tag(c) for c in told[:4])}{', ...' if len(told) > 4 else ''}; if they stand for different conditions, filter the table to one of them")
    mixed = [c for c in crossed if c not in repeats]
    if mixed:
        notes.append(f"rows that differ in {', '.join(tag(c) for c in mixed[:4])}{', ...' if len(mixed) > 4 else ''} were {'fitted' if spec['fit'] else 'drawn'} together in one curve; if they are not repeats of the same measurement, filter the table to one of them, or choose that column as the compound")
    rest = {c: over.get(c, c) for c in df.columns if c not in (x, spec["group"], *ys, *labels, *mixed) and is_number(df[c])}
    by = [c for c in (x, spec["group"]) if c]
    others = [c for c, called in rest.items() if not _is_spread(called) and _other_than_the_dose(df, c, x, called) and not _just_a_number(df, c, called, by)]
    if replicate_columns(ys, over):
        others = [c for c in others if not says(MEANS, c)]  # the average of what was fitted
    if others:
        notes.append(f"only {', '.join(tag(c) for c in ys[:4])} {'were' if len(ys) > 1 else 'was'} {'fitted' if spec['fit'] else 'drawn'}; not used: {', '.join(tag(c) for c in others[:6])}{', ...' if len(others) > 6 else ''}. To {'fit' if spec['fit'] else 'show'} them together, put all responses in one column and the compound in another")
    return notes


def dose_columns(df, x: str | None, ys: list[str], group: str | None, open_group: bool, numeric: list[str]) -> tuple:
    for name, part in [(x, "dose"), *((c, "response") for c in ys)]:
        if name and name not in numeric:
            raise not_numbers(df, name, part)
    spare = [c for c in numeric if c not in (x, group, *ys)]
    text = [c for c in df.columns if c not in numeric and reads_like_numbers(df[c])]
    if not x:
        plain = [c for c in spare if not is_logarithm(df, c)]
        x, spoilt = first_named(plain, DOSE_WORD), first_named(text, DOSE_WORD, DOSES)
        # 'IL-6 (pg/ml)' could pass for a dose, but not where the dose itself is there as text.
        if spoilt and not x and (says(DOSE_WORD, spoilt) or not first_named(spare, DOSES)):
            raise not_numbers(df, spoilt, "dose")
        x = x or first_named(plain, DOSES) or first_named(spare, DOSES) or _unnamed_dose(df, spare, ys)
    if x and is_logarithm(df, x):
        power = "10^-x" if _NEGATIVE_LOGARITHM.search(x.lower()) else "10^x"
        raise PlotError(f"{tag(x)} holds logarithms, going by its name, and a dose-response chart needs the doses themselves. Convert them back first, with {power} for a log10 value. If they are plain doses already, take the logarithm out of the column's name.")
    labels: list[str] = []
    if open_group:
        group, labels = _compound(df, x, [c for c in (x, *ys) if c])
    ys = ys or _responses(df, x, [c for c in numeric if c not in (x, group, *labels)], alone=not group)
    if x and not ys and text:
        raise not_numbers(df, text[0], "response")
    if not x or not ys:
        raise PlotError("A dose-response plot needs a numeric dose column and a numeric response column. Name the dose column 'dose', or choose it yourself, and give every measurement a row of its own: dose, response, and the compound if there are several.")
    if group and len(set(curve_names(ys, headings(df, x)))) > 1:
        raise PlotError("Several response columns cannot be combined with a compound column. Choose one response column, or no compound column.")
    return x, ys, group


__all__ = ["COMPOUNDS", "DOSES", "DOSE_WORD", "DRUGS", "MEANS", "PERCENT", "READINGS", "curve_names", "dose_columns", "dose_notes", "headings", "is_logarithm", "one_dose_each", "replicate_columns", "responds"]