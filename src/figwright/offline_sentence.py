"""Taking a chart request apart before anything is read into it.

New titles and axis titles are lifted out, every column name becomes one marker
character, and quoted text goes. What is left holds only the request, so a title
such as "Survival curve" or a column called "box_score" cannot choose the chart.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Column number i is written as chr(_FIRST + i), from the private-use area.
_FIRST = 0xE000
MARK = "[\ue000-\uf8ff]"
QUOTED = r"“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|\"[^\"\n]*\"|(?<![a-z0-9])'[^'\n]*'(?![a-z0-9])"
_COMMAND = r"(?:add|remove|use|make|change|hide|show|set|switch|turn|log|drop|put|group|colou?r|rename|draw|plot)\b"
_COMMAND_ZH = r"(?:加|去掉|把|将|用|改|换|取|显示|隐藏|标注|不要|按)"
_AND = rf"\s+(?:and|but|then|with)\s+(?=(?:then\s+)?{_COMMAND})|(?:并且?|但|然后|同时|再)(?={_COMMAND_ZH})"
_VALUE = rf"(?:(?P<quoted>{QUOTED})|(?P<free>[^,，。;；\n]{{1,120}}?)(?=\s*$|\s*[,，。;；\n]|\.\s+{_COMMAND}|{_AND}))"
_SET = r"\s*(?:改成|改为|改叫|设为|设置为|设成|换成|换为|写成|写为|命名为|叫做?|为|是|[:：=]|(?:to|as)(?:\s+(?:be|read|say))?(?=[\s\"“]))\s*"
_NOUN = r"(?:\s*的?\s*(?:标签|名称|标题|名字|文字)|[\s-]*(?:labels?|titles?|names?|text)(?![a-z]))"
AXIS = {
    "x": r"(?:(?<![a-z0-9])x\s*(?:坐标)?轴|横轴|横坐标轴?|(?<![a-z0-9])x[\s-]*axis|(?<![a-z0-9])x(?=[\s-]*(?:label|title))|horizontal\s+axis)",
    "y": r"(?:(?<![a-z0-9])y\s*(?:坐标)?轴|纵轴|纵坐标轴?|(?<![a-z0-9])y[\s-]*axis|(?<![a-z0-9])y(?=[\s-]*(?:label|title))|vertical\s+axis)",
}
_TITLE = r"(?<![轴例])(?<![轴例]的)(?:标题|题目)|(?<!axis )(?<!legend )(?<![a-z])title(?:d(?=\s))?"
LOG = r"(?<![a-z])(?:log(?:arithmic)?(?:\s*-?\s*(?:10|2))?|ln)(?![a-z0-9])(?!\s*-?\s*rank)|对数(?!秩)"
LINEAR = r"(?<![a-z])linear(?![a-z])(?!\s*(?:regress|fit|model|trend))|线性(?!回归|拟合|模型|关系|相关)"
_NO = (
    r"(?:(?<![a-z])(?:no|not|without|remove|hide|drop|delete|omit|disable|don['’]?t|turn\s+off)(?![a-z])(?:\s+(?:show|use|add|draw|plot|include)(?![a-z]))?"
    r"|(?:去掉|去除|不要|不用|不需要|取消|隐藏|删除|删掉|移除|关闭|关掉|别|不(?=[显画加做分]))(?:再)?(?:显示|使用|用|加|画|做)?)"
)
_OFF = r"(?:\s*off(?![a-z])|.{0,6}?(?:去掉|去除|隐藏|删掉|删除|移除|关掉|关闭|取消|不要)[了吧]?\s*$)"
# Between "no" and what it refuses; "without error bars, with the fit" and "不要误差线加显著性" stop in time.
_GAP = r"(?:(?!加|显示|用|改|(?:with|add|show|use|but)\b).){0,40}?"


def has(pattern: str, text: str) -> re.Match | None:
    return re.search(pattern, text, re.IGNORECASE)


@dataclass
class Request:
    """A sentence with its parts separated. ``said`` keeps the columns as marker characters."""

    said: str = ""
    plain: str = ""  # the same words with the column names written out, titles left out
    labels: dict[str, str] = field(default_factory=dict)  # title, xlabel, ylabel
    names: list[str] = field(default_factory=list)
    clauses: list[str] = field(default_factory=list)

    def columns(self, text: str) -> list[str]:
        """The columns marked in ``text``, in order, each once."""
        return list(dict.fromkeys(self.names[ord(m) - _FIRST] for m in re.findall(MARK, text)))

    def wants(self, words: str, ask: str = "") -> bool | None:
        """Whether the sentence asks for one of ``words`` (after ``ask``), refuses it, or neither (None)."""
        out = None
        for clause in self.clauses:
            if refused(words, clause):
                out = False
            elif has(rf"{ask}(?:{words})", clause):
                out = True
        return out


def refused(words: str, clause: str) -> bool:
    """Whether ``clause`` says to leave ``words`` out."""
    return bool(has(rf"{_NO}{_GAP}(?:{words})|(?:{words}){_OFF}", clause))


def _pattern(name: str) -> str | None:
    """How a column name may be written: spaces for underscores, half-width for full-width brackets."""
    parts = [re.sub(r"\\?[(（]", "[(（]", re.sub(r"\\?[)）]", "[)）]", re.escape(p))) for p in re.split(r"[\s_-]+", name) if p]
    if not parts:
        return None
    body = r"[\s_-]+".join(parts)
    if re.fullmatch(r"[a-z]", name, re.IGNORECASE):
        # "a" is also an article, and "x" and "y" are axes before they are columns.
        body += r"(?!\s+(?!(?:and|or|by|vs|versus|against|over)\b)[a-z])" if name in "aA" else r"(?!\s*-?\s*(?:坐标|轴|axis|label|title))(?<!log .)(?<!log-.)"
    elif re.fullmatch("[\u4e00-\u9fff]", name):
        body = f"(?<![\u4e00-\u9fff]){body}(?![\u4e00-\u9fff])|(?<=[按用以看画]){body}"
    before = r"(?<![a-z0-9_])" if re.match(r"[a-z0-9_]", name, re.IGNORECASE) else ""
    after = r"(?![a-z0-9_])" if re.search(r"[a-z0-9_]$", name, re.IGNORECASE) else ""
    return f"{before}(?:{body}){after}"


def _spellings(names: list[str]) -> list[tuple[str, int]]:
    """Every way to say each column, longest first: its name, and the name without its unit when no other column shares it."""
    short = [re.sub(r"\s*[(（\[][^()（）\[\]]*[)）\]]\s*$", "", n).strip() for n in names]
    out = [(n, i) for i, n in enumerate(names) if n.strip()]
    out += [(s, i) for i, s in enumerate(short) if len(s) > 1 and s not in names and short.count(s) == 1]
    return sorted(out, key=lambda pair: -len(pair[0]))


def read(prompt: str, columns: list[dict]) -> Request:
    """Separate the titles, the column names and the request itself."""
    req = Request(names=[str(c.get("name") or "") for c in columns][:6000])
    text, written = re.sub(MARK, " ", prompt or ""), {}
    low = text.lower()
    for name, i in _spellings(req.names):
        # A wide table has thousands of columns, and few of them are in the sentence.
        pattern = _pattern(name) if re.split(r"[\s_(（-]", name.strip())[0].lower() in low else None
        if pattern:
            def mark(m: re.Match, i: int = i) -> str:
                written.setdefault(i, m.group())
                return chr(_FIRST + i)

            text = re.sub(pattern, mark, text, flags=re.IGNORECASE)
    text = re.sub(rf"[\"“「『']({MARK})[\"”」』']", r"\1", text)

    def spell(s: str) -> str:
        return re.sub(MARK, lambda m: written[ord(m.group()) - _FIRST], s)

    def value(m: re.Match) -> str:
        return spell(m.group("quoted")[1:-1] if m.group("quoted") else m.group("free")).strip()

    for axis in ("x", "y"):
        lead = AXIS[axis]
        for pattern in (
            rf"(?<![a-z])(?:label|name)\s+(?:the\s+)?(?P<noun>{lead})\s+(?:(?:as|with|to)\s+)?{_VALUE}",
            rf"{lead}(?P<noun>{_NOUN})\s*(?P<quoted>{QUOTED})(?P<free>)",
            rf"{lead}(?P<noun>{_NOUN})?{_SET}{_VALUE}",
        ):
            m = has(pattern, text)
            if not m:
                continue
            new = value(m)
            if m.group("noun") or m.group("quoted") or not (re.fullmatch(MARK, m.group("free").strip()) or has(rf"{LOG}|{LINEAR}|^[\d\s.~–—到至-]+$", new)):
                req.labels[f"{axis}label"] = new
                text = f"{text[:m.start()]}\n{text[m.end():]}"
                break
    # On a line of its own the title runs to the end of the line, commas and all.
    m = ("\n" in (prompt or "").strip() and re.search(r"(?im)^\s*(?:标题|题目|title)\s*[:：]\s*(?:(?P<quoted>(?!))|(?P<free>.+?))\s*$", text)) or has(
        rf"(?:{_TITLE})(?:{_SET}|\s+(?=[\"“])|(?<=标题)(?=[“「『\"])|(?<=titled)\s+){_VALUE}", text
    )
    if m:
        req.labels["title"] = value(m)
        text = f"{text[:m.start()]}\n{text[m.end():]}"
    req.plain = spell(text)
    req.said = re.sub(QUOTED, lambda m: m.group()[1:-1] if len(m.group()) <= 22 and has(r"图|plot|chart", m.group()) else " ", text, flags=re.IGNORECASE)
    # "bars instead of points" asks for bars.
    req.said = re.sub(r"(?:instead\s+of|rather\s+than|而不是|而非)[^,，。;；\n]*", "", req.said, flags=re.IGNORECASE)
    req.clauses = [c.strip() for c in re.split(rf"[,，。;；\n]|\.\s+|{_AND}", req.said, flags=re.IGNORECASE) if c and c.strip()]
    return req
