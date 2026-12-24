"""The words of a sentence that no rule used.

The rules mark what they read. Whatever is left at the end, and is neither a
harmless word ("please", "show me") nor part of a column on the chart, is named
in one note: "patients over 60" must not draw every patient without a word.
"""

from __future__ import annotations

import re

from .offline_kinds import BIO, PARTS
from .offline_notes import drawn
from .offline_sentence import QUOTED, Request, has
from .offline_values import _GROUPED, _UNITS, NUMBER, Found

# Words that change nothing on the chart. Keep these lists short: a word that asks for something must not be here.
_WORDS = """
    a an the this that these those it its they them their i we me my our us you your one ones there here
    is are was were be been being am do does did doing can could would should will may might must have has had having let lets
    of in on at to for from by with within into onto as per via and or but nor if then than so that which who whose where when while how what
    between among across over through along around about against vs versus also too both either each every all any some just even still instead rather again
    no not without only except dont don't
    show showing shown plot plotted plotting draw drawn drawing make making create generate give display render present visualise visualize see look want need needs like prefer
    marked summarise summarize summary describe illustrate overview falls rises declines varies develops evolves
    everything run please pls thanks thank hi hello ok okay yes now try use used using keep put set get got go change changed switch turn convert transform replace swap add include including
    remove drop hide delete exclude omit leave take off away out rid undo cancel disable stop clear reset revert check view compare compares compared comparing comparison differ differs difference differences different same separate separately
    chart charts plot plots graph graphs figure figures diagram image picture data dataset table column columns variable variables row rows
    value values level levels measurement measurements measured result results reading readings
    affect affects effect effects influence influences impact distribution distributions
    group groups grouped condition conditions category categories sample samples status patient patients subject subjects participant participants people individual individuals animal animals mice rats cell cells
    two three four five six side together next nice simple new another respectively versions experiment study rename relabel label name call write read says say titled entitled
    move place split axis axes x y
"""
_HARMLESS = frozenset(_WORDS.split())
_HARMLESS_ZH = "[的了吧呢吗啊呀把将被给让以按和与跟及或并而且但再还也都就只仅请帮我你您想要能是为在从一到于中里内上下之其该这那此个张幅条种两三四各每列值人看画做作改换来去不没有]|取(?!代)|用(?![药量])|对(?!照)|时(?!间)|组(?!织)|图(?!例)|表(?!达)|加(?!权)|成"
_HARMLESS_WORDS_ZH = (
    "表示|代表|是多少|谢谢|多谢|麻烦|劳驾|辛苦|帮忙|按照|根据|以及|或者|并且|但是|然后|同时|帮我|我们|想要|需要|希望|可以|能不能|能否|是否|对于|之间|其中|这个|这张|那个|一下|一个|一张|一幅|各组|每组|各个|每个|组间|组别|分组|不同|所有|全部|分别|一起|放在一起"
    "|画出|绘制|生成|创建|给出|显示|展示|呈现|统计|看看|看一?下|查看|观察|比较|对比|相比|进行|改成|改为|改用|换成|换为|变成|变为|转成|设为|设成|设置|调整|使用|采用|选择|加上|添加|增加|叠加|(?<![堆重层])叠上?|去掉|去除|删除|删掉|移除|隐藏|取消|撤销|撤掉|撤去|关掉|关闭|停用|拿掉|不要|不用|没有|保留|保持|不变|作为"
    "|分开|以外|之外|除外|外(?=的)|与否|[横纵xy]?坐标轴?|[横纵xy]?轴|图表(?!示)|图形|图片|图像|表格|数据|数值|成绩|分数|得分|变量|结果|情况|状况|水平|指标|差异|区别|差别|变化|增长|上升|下降|衰减|影响|分析|分布|含量|区分|类别|条件|样本|样品|患者|病人|动物|小鼠|大鼠|细胞|受试者|学生|如何|怎么样?|怎样|什么|多个|几个"
)
# These mean nothing without what follows, and with it they choose rows: "over 60", "after surgery", "until day 7".
_CONDITION = r"(?:(?:over|above|under|below|beyond|older|younger|higher|lower|more|less|greater|fewer|than|before|after|until|till|since|from|between|within|up\s+to|at\s+least|at\s+most|at|on|top|first|last|bottom)\s+)+(?:the\s+)?"
_STRONG = r"(?<![a-z])(?:above|below|under|older|younger|before|after|until|since)(?![a-z])"
_PANELS = r"(?<![a-z])(?:separate|different|two|three|four)\s+(?:charts?|plots?|graphs?|figures?)(?![a-z])"  # there is one chart
_WITH = r"(?:带有?|标[出注明上]?|画出)?\s*"  # 带误差线, 标出p值
# "treatment arm" for the column treatment, and "nitrate concentration" for a measurement: part of the name, unless the column is something else.
_NOUN = r"\s+(?:levels?|status|types?|arms?|class(?:es)?|scores?|values?|measurements?)(?![a-z])|\s*(?:型|之?间)"
_BOTH_KINDS = r"\s*(?:者|的?人群?(?![数口]))"  # 吸烟者和不吸烟者 names both groups, and 不吸烟者 only one
_AMOUNT = r"\s+(?:concentrations?|contents?|amounts?|counts?|rates?|numbers?)(?![a-z])|\s*(?:浓度|含量|[率度量值])"
_BEHIND = r"(?:\s*[-–~]\s*\d+(?:\.\d+)?)?(?:\s*(?:%|°\s*C?|℃|[a-zµμ]+/[a-z0-9]+|(?:[nµμmp]?M|[nµμmk]?[gLm]|[ck]m|h|hrs?|hours?|days?|d|weeks?|months?|years?|yrs?|min|s|x|fold|degrees?|个?月|小时|分钟|[天日周年岁度倍个例号])(?![a-z])))?(?:\s*(?:以上|以下|以内|以后|以前|之后|之前))?"


def _forms(names: list[str]) -> set[str]:
    """The single words of some names, in one form for "dose" and "doses"."""
    return {word.casefold().rstrip("s") for name in names for word in re.split(r"[\s_()（）\[\]/,-]+", str(name)) if word}


def leftovers(req: Request, found: Found, spec: dict, columns: list[dict]) -> list[str]:
    """What the sentence says and the chart does not show, in the order it was written."""
    ys, group = drawn(spec, columns)
    if spec.get("kind") in BIO:  # the event, or the ends of an interval
        ys = spec.get("y") or []
    shown = {spec.get("x"), group, spec.get("label"), *ys, *(c for r in found.rules or [] for c in (r["column"], r.get("by"))), *req.away, *req.renamed}
    source = text = re.sub(r"(?:instead\s+of|rather\s+than|而不是|而非)[^,，。;；\n]*", lambda m: " " * len(m.group()), found.left, flags=re.IGNORECASE)

    def blank(pattern: str) -> None:
        nonlocal text
        for m in re.finditer(pattern, source, re.IGNORECASE):  # "curves" does not hide the "survival curves" of another rule
            text = text[: m.start()] + " " * len(m.group()) + text[m.end() :]

    blank(PARTS.get(str(spec.get("kind")), "(?!)"))
    if group:
        blank("不同的?颜色(?:代表|表示)?")
    for words in sorted(req.used, key=len, reverse=True):
        if has(r"\w", words):
            body = r"\s+".join(map(re.escape, words.split()))
            blank(rf"{_WITH}{'(?<![a-z0-9])' if re.match('[a-z0-9]', words, re.IGNORECASE) else ''}{body}{'(?![a-z0-9])' if re.search('[a-z0-9]$', words, re.IGNORECASE) else ''}")
    if group:  # 每组一条线
        shape = {"bar": "bars?", "box": "box(?:es)?", "violin": "violins?"}.get(str(spec.get("kind")), "(?:line|curve)s?")
        blank(rf"(?<![a-z])(?:one|separate)\s+(?:{shape}|colou?rs?)(?![a-z])|(?<![a-z])(?:{shape}|colou?r)(?=\s+(?:per|for)(?![a-z]))" + ("" if "line" not in shape else "|一条[曲折]?线"))
    blank("与否")  # 吸烟与否 names no group called 否
    blank(rf"[(（]\s*(?:{_UNITS})\s*[)）]")  # "glucose (mmol/L)"
    for name in filter(None, shown):  # "p values" for the column pvalue
        if re.fullmatch("[a-z]{4,}", name, re.IGNORECASE):
            blank(rf"(?<![a-z]){'[ _-]?'.join(name)}s?(?![a-z])")
    names: list[tuple[int, int]] = []
    refused = any(note.startswith("offline demo: no filter was added") for note in found.notes)  # "only the high dose": that note speaks of the dose
    for a, (b, i) in sorted(found.spans.items()):
        if text[a:b].strip():
            if req.names[i] not in shown and not refused and (spec.get("x") or spec.get("kind") not in BIO):  # there the table decides what goes where
                names.append((a, b))
            text = text[:a] + " " * (b - a) + text[b:]
        noun = "|".join([_NOUN, *([_AMOUNT] if req.names[i] in ys else []), *([_BOTH_KINDS] if [j for _, j in found.spans.values()].count(i) > 1 else [])])
        if req.names[i] in shown and (noun := re.compile(noun, re.IGNORECASE).match(text, b)):
            text = text[:b] + " " * (noun.end() - b) + text[noun.end() :]
            text = f"{text[: a - 1]} {text[a:]}" if noun.group().strip() in ("者", "人", "的人") and text[a - 1 : a] == "非" else text  # 非吸烟者 beside 吸烟者
    # "the drug" beside groups called Drug A and Drug B; a whole value is another matter.
    groups = [str(v) for c in columns if c["name"] in (spec.get("x"), spec.get("group")) and c.get("type") != "number" for v in c.get("values") or c.get("examples") or []]
    known = _forms([n for n in shown if n]) | (_forms(groups) - {v.casefold().rstrip("s") for v in groups})

    def is_known(word: str) -> bool:
        word = word.casefold()
        return word.rstrip("s") in known or any(len(name) > 6 < len(word) and name.startswith(word[:6]) for name in known)  # "annealed" for "annealing time"

    parts, named = list(names), {}
    for a, b, holders in found.loose:
        if text[a:b].strip():
            parts.append((a, b))
            text = text[:a] + " " * (b - a) + text[b:]
        for i, values in holders.items():
            named.setdefault(req.names[i], {}).update({v: (a, b) for v in values})
    for c in columns:  # "males vs females" with nothing but males and females on the axis
        if c["name"] in (spec.get("x"), spec.get("group")) and len(named.get(c["name"], {})) == c.get("unique") and not any(r["column"] == c["name"] for r in found.rules or []):
            parts = [part for part in parts if part not in named[c["name"]].values()]
    for m in re.finditer(rf"(?:{QUOTED})|(?:{_CONDITION})?(?<![\w.])(?:{_GROUPED}|{NUMBER}){_BEHIND}|{_STRONG}|{_PANELS}|[\u4e00-\u9fff]+|[^\W\d_\u4e00-\u9fff](?:[^\W\u4e00-\u9fff]|['’-])*", text, re.IGNORECASE):
        said = m.group()
        if re.match("[\u4e00-\u9fff]", said):
            for piece in re.finditer("[^的和与]+", said):
                a, b = _trim(piece.group())
                if a < b and not any((piece.group()[a:b].rstrip("后时") or piece.group()[a:b]) in str(name) for name in shown if name):  # "各班" for the column 班级, 给药后 for 给药天数
                    parts.append((m.start() + piece.start() + a, m.start() + piece.start() + b))
        elif re.fullmatch(_STRONG, said, re.IGNORECASE):
            after = re.compile(r"\s+\w+").match(found.said, m.end())
            if not after or not is_known(after.group().strip()):  # "after annealing at 500 °C"
                parts.append((m.start(), after.end() if after else m.end()))
        elif not ({said.casefold().replace("’", "'"), re.split("['’]", said.casefold())[0]} & _HARMLESS or is_known(said)):
            parts.append(m.span())
    out: list[tuple[int, int]] = []
    for a, b in sorted(parts):
        between = found.said[out[-1][1] : a] if out and a >= out[-1][1] else "."
        if out and (a < out[-1][1] or (not re.search(r"[,，、;；。.\n]", between) and between.strip() == text[out[-1][1] : a].strip() and len(between.split()) <= 2)):
            out[-1] = out[-1][0], max(b, out[-1][1])  # words that stand together are named together
        else:
            out.append((a, b))
    said = [re.sub(r"\s+", " ", found.said[a:b]).strip(" \"“”「」『』'") for a, b in out]
    said += [words for words in req.unread if _meant(words)]
    return list(dict.fromkeys(s if len(s) <= 60 else f"{s[:57]}..." for s in said if s))


_PLAIN = rf"(?<![a-z])(?:{'|'.join(_HARMLESS)})(?![a-z])|{_HARMLESS_WORDS_ZH}|{_HARMLESS_ZH}|\W"


def _meant(words: str) -> str:
    """The words without the harmless ones."""
    return re.sub(_PLAIN, "", words, flags=re.IGNORECASE)


def _trim(run: str) -> tuple[int, int]:
    """Where the words with a meaning start and end in a run of Chinese characters."""
    a, b = 0, len(run)
    while a < b:
        m = re.match(rf"{_HARMLESS_WORDS_ZH}|{_HARMLESS_ZH}", run[a:b])
        n = re.search(rf"(?:{_HARMLESS_WORDS_ZH}|{_HARMLESS_ZH})$", run[a:b])
        if not m and not n:
            break
        a, b = a + (m.end() if m else 0), b - (len(n.group()) if n and not (m and n.start() < m.end()) else 0)
    return a, max(a, b)


def rest_notes(rest: list[str], found: Found) -> list[str]:
    """The one note about them. When all of them are values of the table, it says how to choose or drop their rows."""
    listed = ", ".join([f"'{word}'" for word in rest[:5]] + ([f"{len(rest) - 5} more"] if len(rest) > 5 else []))
    if found.unread:
        unused = f" Not used: {listed}." if rest else ""
        return [f"offline demo: filtering in natural language could not be fully parsed; use the Filter panel or configure an AI model.{unused}"]
    if rest and found.idle and all(word == found.idle or not _meant(found.known.sub("", word)) for word in rest):
        values = ", ".join(dict.fromkeys(v for word in rest for v in ([word] if word == found.idle else (m.group() for m in found.known.finditer(word)))))
        return [f"offline demo: nothing was done with '{values}'. To draw only these rows, write 'only {values}'; to leave them out, write 'exclude {values}'."]
    return [f"offline demo: these words were not used: {listed}. Check the chart, or set them in the chart settings."] if rest else []
