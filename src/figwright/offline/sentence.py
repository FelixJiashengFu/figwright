"""Taking a chart request apart before anything is read into it.

New titles and axis titles are lifted out, every column name becomes one marker
character, and quoted text goes. What is left holds only the request, so a title
such as "Survival curve" or a column called "box_score" cannot choose the chart.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Column number i is written as chr(FIRST + i), from the private-use area.
FIRST = 0xE000
MARK = "[\ue000-\uf8ff]"
_MENTION = 0xF0000  # while the names are being found, every mention has a character of its own
# "横轴=组别 纵轴=血糖" puts a column on the axis; "y轴改成 体重 (g)" writes a new axis title.
_A_COLUMN = rf"^{MARK}\s*(?:$|的?[^\s,，]{{0,6}}(?:图|曲线)$|(?<=\s)(?:[xy](?![a-z])|横|纵|分组|颜色|按|标题|(?:group|split|colou?r|hue|title)))"
QUOTED = r"“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|\"[^\"\n]*\"|(?<![a-z0-9])'[^'\n]*'(?![a-z0-9])"
_COMMAND = r"(?:add|remove|use|make|change|hide|show|set|switch|turn|log|drop|put|group|colou?r|rename|draw|plot)\b"
_COMMAND_ZH = r"(?:加|去掉|把|将|用|改|换|取|显示|隐藏|标注|不要|按)"
_AND = rf"\s+(?:and|but|then|with)\s+(?=(?:then\s+)?{_COMMAND})|(?:并且?|但|然后|同时|再)(?={_COMMAND_ZH})"
# What a title or a label can look like, or where it can stand: "标题改成红色", "move the title to the left".
_STYLE = (
    r"(?:(?:(?:in\s+)?(?:the\s+|an?\s+)?(?:(?:top|bottom|upper|lower|far|dark|light)[\s-]*)?"
    r"(?:left|right|top|bottom|middle|cent(?:er|re)d?|side|bold(?:er)?|italics?|underlined?|upper\s*case|lower\s*case|bigger|larger|smaller|black|white|gr[ae]y|red|blue|green|purple|orange|yellow|brown|pink|navy|arial|helvetica|times(?:\s+new\s+roman)?|\d+\s*(?:pt|px))"
    r"(?:\s+(?:side|corner|colou?r|font|case))?"
    r"|[深浅]?(?:[黑白灰红蓝绿橙黄紫粉棕青]色?|彩色)|[黑宋楷仿]体|仿宋体?|微软雅黑|[斜粗]体|居[左右中]|[靠向][左右上下]|[左右][上下]角?|[大小粗细]|[左右上下]对齐|[图最]?[左右上下][边侧方面]|顶部|底部|中间|\d+\s*(?:号字?|磅|pt|px))\s*){1,3}[.!！]?\s*(?=$|[,，。;；\n])"
)
_SET = rf"\s*(?:[:：=]|(?:改成|改为|改叫|设为|设置为|设成|换成|换为|写成|写为|命名为|叫做?|为|是|(?:to|as)(?:\s+(?:be|read|say))?(?=[\s\"“]))(?!\s*{_STYLE}))\s*"
_NOUN = r"(?:\s*的?\s*(?:标签|名称|标题|名字|文字)|[\s-]*(?:labels?|titles?|names?|text)(?![a-z]))"
AXIS = {
    "x": r"(?:(?<![a-z0-9])x\s*(?:坐标)?轴|横轴|横坐标轴?|(?<![a-z0-9])x[\s-]*axis|(?<![a-z0-9])x(?=[\s-]*(?:label|title))|horizontal\s+axis)",
    "y": r"(?:(?<![a-z0-9])y\s*(?:坐标)?轴|纵轴|纵坐标轴?|(?<![a-z0-9])y[\s-]*axis|(?<![a-z0-9])y(?=[\s-]*(?:label|title))|vertical\s+axis)",
}
# The next label ends the one before: "x label Drug and y label Expression".
_NEXT = (
    rf"\s+(?:(?:and|with)\s+)?(?:(?:the\s+)?(?:{AXIS['x']}|{AXIS['y']})(?:{_NOUN}|\s*(?:改成|改为|设为|换成|写成|为|是|[:：=])|\s+(?:to|as|is)\s)"
    r"|(?:(?:the|chart|plot|figure)\s+){0,2}title\s*[:=]|图?标题\s*(?:[\s:：=为是]|改[成为]|设为|换成|写成))"
)
_JOINED = rf"|\s+and\s+(?:the\s+)?(?:(?:(?:chart|plot|figure)\s+)?title|{AXIS['x']}|{AXIS['y']})\s"
_VALUE = rf"(?:(?P<quoted>{QUOTED})|(?P<free>[^,，。;；\n]{{1,120}}?)(?=\s*$|\s*[,，。;；\n]|\.\s+{_COMMAND}|{_AND}|{_NEXT}{_JOINED}))"
_TITLE_TEXT = _VALUE.replace(_JOINED, "")  # a title may be about axes: "Role of x and y axis genes"
_TITLE = r"(?<![轴例])(?<![轴例]的)(?:标题|题目)|(?<!axis )(?<!legend )(?<![a-z])title(?:d(?=\s))?(?:\s+(?:for|of)\s+(?:the|this)\s+(?:chart|plot|figure|graph)(?![a-z]))?"
# "title Viability vs expression": a title may follow with no "to" or colon, unless what follows is about the title itself.
_ABOUT = (
    rf"(?:{_STYLE}"
    r"|(?:off|on|only|away|hidden|invisible|above|below|longer|shorter|please|none|nothing|empty|blank|\d+)\s*[.!]?\s*(?=$|[,，。;；\n])"
    r"|(?:font|text|size|colou?r|position|style)\s*(?=$|[:：=,，。;；\d\n]|(?:size|colou?r|style|to|as|is|in|bigger|smaller|larger|black|white|red|blue|gr[ae]y)(?![a-z]))"
    r"|(?:to|as|is|and|or|needs?|should|must|too|rotat\w*)(?![a-z])|(?:in|on|at)\s+(?:an?\s+|the\s+)?(?:bold|italics?|bigger|larger|smaller|black|gr[ae]y|white|red|blue|top|bottom|left|right|side|middle)(?![a-z])"
    r"|不(?:要|用|显示|加|需要)|[无空]\s*(?=$|[,，。;；\n])|没有|去掉|去除|删掉|删除|隐藏|取消|撤销|关掉|关闭|加粗|加大|放大(?!倍)|缩小|变[大小]|[大小]一?[点些]|居中|字[号体]|颜色\s*(?=$|[改换用为:：=])|放[在到]|移到|旋转|倾斜|太[大小长短]|也|和|与)"
)
_START = r"(?:^|[,，。;；\n]|\.\s|(?<![a-z])(?:add|set|use|make|with|and|put|give\s+it)\s|加上?|加个|设置|并)\s*(?:(?:the|an?|new|chart|figure|plot|graph|main)\s+){0,3}"
# "change BMI to BMI (kg/m2)" writes the title of the axis; the column stays the same.
_RENAMED = (
    rf"(?:[把将]\s*|(?<![a-z])(?:chang\w*|rename|relabel|label|call|set|switch|turn|convert|replace|write)\s+(?:the\s+)?)?(?P<a>{MARK})(?:\s*的?\s*(?:标签|名称|标题|名字|单位)|\s+(?:label|title|name|unit)s?)?"
    rf"\s*(?:改成|改为|改叫|换成|换为|变成|变为|写成|写为|标[成为]|重?命名为|叫做?|(?<=\s)(?:in)?to(?=\s)|(?<=\s)(?:as|with)(?=\s))\s*(?P<b>(?P=a)(?:\s*(?:%|[(（\[](?!\s*(?:log|ln|对数))[^()（）\[\]\n]{{0,40}}[)）\]]))?)(?=\s*(?:$|[,，。;；\n])|{_AND})"
)
LOG = r"(?<![a-z])(?:log(?:arithmic)?(?:\s*-?\s*(?:10|2))?|ln)(?![a-z0-9])(?!\s*-?\s*rank)|对数(?!秩)"
LINEAR = r"(?<![a-z])linear(?![a-z])(?!\s*(?:regress|fit|model|trend))|线性(?!回归|拟合|模型|关系|相关)"
AWAY = "去掉|去除|剔除|拿掉|隐藏|删掉|删除|移除|关掉|关闭|停用|取消|撤销|撤掉|撤去|不要"
_NO = (
    r"(?:(?<![a-z])(?:no|not|without|remove|hide|drop|delete|omit|disable|don['’]?t|undo|cancel|revert(?!\s+to)|clear(?=\s+(?:the|all|any)\b)"
    r"|get\s+rid\s+of|(?:turn|switch|take)\s+(?:off|away|out))(?![a-z])(?:\s+(?:show|use|add|draw|plot|include)(?![a-z]))?"
    rf"|(?:{AWAY}|不用|不需要|不再|(?<![组性类级区分特差个])别|不(?=[显画加做分]|进行))(?:再)?(?:显示|使用|用|加|画|做)?)"
)
# "log axis off" and "stats: no", but not "log axis and grid off", which leaves the axis alone.
_OFF = (
    r"(?:(?:\s*-?\s*(?!(?:and|or|but|with|add|show|then|turn|switch|cut)\b)[a-z]+){0,2}\s*[:：=]\s*(?:off|no|none|false)(?![a-z])"
    r"|(?:(?:\s+(?!(?:and|or|but|with|add|show|then|turn|switch|cut)\b)[a-z]+){0,2}\s+|\s*)off(?![a-z])"
    rf"|.{{0,6}}?(?:{AWAY})[了吧]?\s*$)"
)
# Between "no" and what it refuses; "without error bars, with the fit" and "不要误差线加显著性" stop in time.
_GAP = r"(?:(?!加|显示|用|改|(?:with|add|show|use|but)\b).){0,40}?"


def has(pattern: str, text: str) -> re.Match | None:
    return re.search(pattern, text, re.IGNORECASE)


@dataclass
class Request:
    """A sentence with its parts separated. ``said`` keeps the columns as marker characters."""

    marked: str = ""  # the sentence with the titles left out and the columns as marker characters
    said: str = ""  # the same without the quotations
    plain: str = ""  # the same as ``marked`` with the column names written out
    labels: dict[str, str] = field(default_factory=dict)  # title, xlabel, ylabel
    renamed: dict[str, str] = field(default_factory=dict)  # column: the axis title it gets, wherever it stands
    names: list[str] = field(default_factory=list)
    clauses: list[str] = field(default_factory=list)
    written: dict[int, str] = field(default_factory=dict)  # column number: how the sentence spells it
    used: set[str] = field(default_factory=set)  # what the rules read, in the words of the sentence
    away: set[str] = field(default_factory=set)  # the columns the sentence asks not to see
    added: list[str] = field(default_factory=list)  # the measurements it wants beside the one on show
    unread: list[str] = field(default_factory=list)  # wishes that were cut out because no rule can follow them
    unnamed: list[str] = field(default_factory=list)  # words for groups whose column is not certain

    def settle(self, text: str) -> None:
        """Take ``text``, with its columns as marker characters, as the request itself."""
        self.marked = text
        self.plain = self.spelled(text)[0]
        said = re.sub(QUOTED, lambda m: m.group()[1:-1] if len(m.group()) <= 22 and has(r"图|plot|chart", m.group()) else " ", text, flags=re.IGNORECASE)
        # "bars instead of points" asks for bars.
        self.said = re.sub(r"(?:instead\s+of|rather\s+than|而不是|而非)[^,，。;；\n]*", "", said, flags=re.IGNORECASE)
        self.clauses = [c.strip() for c in re.split(rf"[,，。;；\n]|\.\s+|{_AND}", self.said, flags=re.IGNORECASE) if c and c.strip()]

    def spelled(self, text: str) -> tuple[str, list[tuple[int, int, int]]]:
        """``text`` with the column names written out, and ``(start, end, column number)`` of each."""
        out, spans = "", []
        for part in re.split(f"({MARK})", text):
            if re.fullmatch(MARK, part):
                i = ord(part) - FIRST
                part = self.written.get(i, self.names[i])
                spans.append((len(out), len(out) + len(part), i))
            out += part
        return out, spans

    def columns(self, text: str) -> list[str]:
        """The columns marked in ``text``, in order, each once."""
        return list(dict.fromkeys(self.names[ord(m) - FIRST] for m in re.findall(MARK, text)))

    def wants(self, words: str, ask: str = "") -> bool | None:
        """Whether the sentence asks for one of ``words`` (after ``ask``), refuses it, or neither (None)."""
        out = None
        for clause in self.clauses:
            if refused(words, clause):
                out = False
            elif has(rf"{ask}(?:{words})", clause):
                out = True
            else:
                continue
            for m in re.finditer(words, clause, re.IGNORECASE):
                self.saw(m.group())
        return out

    def saw(self, text: str) -> None:
        """Remember that a rule has read these words."""
        self.used.update(part.strip() for part in re.split(MARK, text) if part.strip())

    def find(self, pattern: str, text: str | None = None) -> re.Match | None:
        """:func:`has` on the request (or on ``text``), and the words that match count as read."""
        found = list(re.finditer(pattern, self.said if text is None else text, re.IGNORECASE))
        for m in found:
            self.saw(m.group())
        return found[0] if found else None


def refused(words: str, clause: str) -> bool:
    """Whether ``clause`` says to leave ``words`` out."""
    return bool(has(rf"{_NO}{_GAP}(?:{words})|(?:{words}){_OFF}", clause))


def _pattern(name: str, plural: bool = True) -> str | None:
    """How a column name may be written: spaces for underscores, half-width for full-width brackets, one or several ("dose", "doses")."""
    parts = [re.sub(r"\\?[(（]", "[(（]", re.sub(r"\\?[)）]", "[)）]", re.escape(p))) for p in re.split(r"[\s_-]+", name) if p]
    if not parts:
        return None
    body = r"[\s_-]+".join(parts)
    if re.fullmatch(r"[a-z]", name, re.IGNORECASE):
        # "a" is also an article, and "x" and "y" are axes before they are columns.
        body += r"(?!\s+(?!(?:and|or|by|vs|versus|against|over)\b)[a-z])" if name in "aA" else r"(?!\s*-?\s*(?:坐标|轴|axis|label|title))(?<!log .)(?<!log-.)"
    elif re.fullmatch("[\u4e00-\u9fff]", name):
        body = f"(?<![\u4e00-\u9fff]){body}(?![\u4e00-\u9fff])|(?<=[按用以看画]){body}"
    if plural and len(name) > 2 and re.search(r"[a-z]{2}$", name, re.IGNORECASE):
        body = f"{body[:-1]}(?:y|ies)" if re.search(r"[^aeiou]y$", name, re.IGNORECASE) else f"{body}(?:e?s)?"
    before = r"(?<![a-z0-9_])" if re.match(r"[a-z0-9_]", name, re.IGNORECASE) else ""
    after = r"(?![a-z0-9_])" if re.search(r"[a-z0-9_]$", name, re.IGNORECASE) else "(?!据)" if name.endswith("数") else ""  # "第14天数据" has no 天数
    return f"{before}(?:{body}){after}"


# "depth (cm)", "concentration_uM", "time_h": what stands behind the name itself.
UNIT_BEHIND = (
    r"\s*[(（\[][^()（）\[\]]*[)）\]]\s*$|_(?:[nuµμmp]?M|(?:[nuµμmk]?g|IU)(?:[_/](?:m?L|kg|m2))?|m?L|h|hrs?|hours?|d|days?|wks?|weeks?|mo|months?|yrs?|years?|min|mins|minutes?|s|sec|seconds?|[cmn]m|deg_?C|C|K|pct|percent)$"
)


# "only patients with stage I" is about rows, even in a table with a column called "patient".
_ROWS = r"patient|subject|participant|animal|sample|rat|cell|donor|volunteer|person|case|row|point"


def _spellings(names: list[str]) -> list[tuple[str, int]]:
    """Every way to say each column, longest first: its name, and the name without its unit when no other column shares it."""
    short = [re.sub(UNIT_BEHIND, "", n).strip() for n in names]
    out = [(n, i) for i, n in enumerate(names) if n.strip()]
    out += [(s, i) for i, s in enumerate(short) if len(s) > 1 and s not in names and short.count(s) == 1]
    out += [(apart, i) for s, i in out if (apart := re.sub("(?<=[a-z0-9])(?=[A-Z][a-z])", "_", s)) != s and apart not in names]  # "log2 fold change" for log2FoldChange
    return sorted(out, key=lambda pair: -len(pair[0]))


def yes_no(column: dict) -> tuple[str, str] | None:
    """The two values of a column such as "smoker", as the table writes them: "smokers" are its rows with yes, not the column."""
    seen = {str(v).strip().casefold(): str(v) for v in column.get("values") or column.get("examples") or []}
    pairs = (("yes", "no"), ("y", "n"), ("true", "false"), ("是", "否"), ("有", "无"))
    return next(((seen[a], seen[b]) for a, b in pairs if set(seen) == {a, b}), None)


def read(prompt: str, columns: list[dict]) -> Request:
    """Separate the titles, the column names and the request itself."""
    req = Request(names=[str(c.get("name") or "") for c in columns][:6000])
    text, written = re.sub(f"{MARK}|[\U000f0000-\U0010ffff]", " ", (prompt or "")[:20000]), req.written
    text = re.sub(r"\n(?:[^\S\n]*\n){2,}", "\n\n", re.sub(r"[^\S\n]{3,}", "  ", text))  # thousands of blanks would keep the patterns busy for a minute
    low = text.lower()
    found: list[tuple[int, str]] = []  # every mention of a column: its number, and how it is written there
    for name, i in _spellings(req.names):
        # A wide table has thousands of columns, and few of them are in the sentence.
        first = re.split(r"[\s_(（-]", name.strip())[0].lower()
        pattern = _pattern(name, not yes_no(columns[i]) and not re.fullmatch(_ROWS, name, re.IGNORECASE)) if first in low or (first.endswith("y") and first[:-1] in low) else None
        if pattern:
            def mark(m: re.Match, i: int = i) -> str:
                found.append((i, m.group()))
                return chr(_MENTION + len(found) - 1)

            text = re.sub(pattern, mark, text, flags=re.IGNORECASE)
    order = [found[ord(c) - _MENTION] for c in text if ord(c) >= _MENTION]
    written.update(reversed(order))
    text = "".join(chr(FIRST + found[ord(c) - _MENTION][0]) if ord(c) >= _MENTION else c for c in text)
    text = re.sub(rf"[\"“「『']({MARK})[\"”」』']", r"\1", text)

    def value(m: re.Match) -> str:
        """The title as it was typed: "Batch one" keeps its capital even when "batch" came before."""
        part = "quoted" if m.group("quoted") else "free"
        typed = iter(order[len(re.findall(MARK, m.string[: m.start(part)])):])
        return re.sub(MARK, lambda _: next(typed)[1], m.group(part)[1:-1] if part == "quoted" else m.group(part)).strip()

    def lift(m: re.Match) -> str:
        """The text without the title."""
        first, last = (len(re.findall(MARK, m.string[:at])) for at in m.span())
        del order[first:last]
        return f"{m.string[:m.start()]}\n{m.string[m.end():]}"

    for axis in ("x", "y", "x", "title", "x", "y"):  # one label may only be seen when the text before it is gone
        if axis == "title":
            # On a line of its own the title runs to the end of the line, commas and all.
            m = ("\n" in (prompt or "").strip() and re.search(r"(?im)^\s*(?:标题|题目|title)\s*[:：]\s*(?:(?P<quoted>(?!))|(?P<free>.+?))\s*$", text)) or has(
                rf"(?:{_TITLE})(?:\s+from\s[^,，;；\n]{{1,80}}?\sto\s+|{_SET}|\s+(?=[\"“])|(?<=标题)(?=[“「『\"])|(?<=titled)\s+){_TITLE_TEXT}", text
            ) or has(rf"{_START}(?:{_TITLE})[ \t\u3000]+(?:(?:is|should\s+(?:be|read|say))\s+)?(?!{_ABOUT}){_TITLE_TEXT}", text)
            if m:
                req.labels["title"] = value(m)
                text = lift(m)
            continue
        lead = AXIS[axis]
        if f"{axis}label" in req.labels:
            continue
        for pattern in (
            rf"(?<![a-z])(?:label|name)\s+(?:the\s+)?(?P<noun>{lead})\s+(?:(?:as|with|to)\s+)?{_VALUE}",
            rf"{lead}(?P<noun>{_NOUN})\s*(?P<quoted>{QUOTED})(?P<free>)",
            rf"{lead}(?P<noun>{_NOUN})?{_SET}{_VALUE}",
            rf"{_START}{lead}(?P<noun>{_NOUN})[ \t\u3000]+(?:(?:is|should\s+(?:be|read|say))\s+)?(?!{_ABOUT}){_VALUE}",
        ):
            m = has(pattern, text)
            if not m:
                continue
            new = value(m)
            if m.group("noun") or m.group("quoted") or not (has(_A_COLUMN, m.group("free").strip()) or has(rf"{LOG}|{LINEAR}|^[\d\s.~–—到至-]+$", new)):
                req.labels[f"{axis}label"] = new
                text = lift(m)
                if "label|name" in pattern:  # "label the x axis Drug and the y axis Effect"
                    text = re.sub(rf"\n\s*and\s+(?=(?:the\s+)?(?:{AXIS['x']}|{AXIS['y']}))", "\n label ", text, flags=re.IGNORECASE)
                break
    while m := has(_RENAMED, text):
        was, typed = (order[len(re.findall(MARK, text[: m.start(k)]))][1] for k in "ab")
        title = re.sub(MARK, lambda _, typed=typed: typed, m.group("b"))
        if title.casefold() == was.casefold() and m.start() == m.start("a"):  # "from session to session" renames nothing
            before, after = (len(re.findall(MARK, text[:at])) for at in m.span())
            del order[before + 1 : after]
            text = f"{text[: m.end('a')]} {text[m.end() :]}"
            continue
        if title != was:
            req.renamed[req.columns(m.group("a"))[0]] = title
        text = lift(m)
    req.settle(text)
    return req

__all__ = [
    "AWAY",
    "AXIS",
    "FIRST",
    "LINEAR",
    "LOG",
    "MARK",
    "QUOTED",
    "UNIT_BEHIND",
    "Request",
    "has",
    "read",
    "refused",
    "yes_no",
]
