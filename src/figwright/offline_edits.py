"""Changing a figure from a sentence, with text rules instead of a model.

:func:`refine` answers with operations (see :mod:`figwright.ops`) and with what
to tell the person: what was changed, by the names on the figure, or why nothing
was. A sentence may hold several requests; each one sees the figure the way the
ones before it left it.
"""

from __future__ import annotations

import re

from .offline_place import Placing, label_of, unit_of
from .offline_sentence import QUOTED, has
from .ops import apply_ops
from .scene import norm_color, normalize_scene
from .themes import THEMES, label_color

_COLOURS = {
    "红": "red", "蓝": "blue", "绿": "green", "黄": "yellow", "橙": "orange", "橘": "orange", "紫": "purple", "粉": "pink", "粉红": "pink",
    "灰": "gray", "黑": "black", "白": "white", "青": "teal", "棕": "brown", "褐": "brown", "透明": "none",
}  # fmt: skip
_THEME_WORDS = {"墨蓝": "ink", "珊瑚": "coral", "森林": "forest", "极简": "mono", "灰度": "mono", "黑白": "mono", "色盲": "okabe", "colour-blind": "okabe", "color-blind": "okabe", "colorblind": "okabe"}
_THEME_WORDS.update({theme["label"]["zh"]: key for key, theme in THEMES.items()})
_THEME_WORDS.update({key: key for key in THEMES})

_MARK = "[\ue000-\uf8ff]"
_VERB = (
    r"(?:请|再)?(?:把|将|给|在|删|去掉|移除|添加|增加|新增|插入|加|连接|连线|换|用|改|标题|题目|背景|字号|字体|线条)"
    r"|(?:please\s+)?(?:make|add|insert|put|delete|remove|rename|replace|change|connect|link|join|set|use|switch|turn|colou?r|paint|fill|title|background|draw)(?![a-z])"
)
_BREAK = rf"[；;。\n]+|(?:[,，、]\s*(?:and\s+|then\s+|并且?|然后|再|同时)*|\s+and\s+(?:then\s+)?|\s*(?:然后|同时|并且)\s*)(?={_VERB})"
_NEXT_TO = r"^(?:after|before)\s+[^,]+$|^在.+(?:后面?|前面?|之后|之前)$"  # "after QC, add ..." is one request
_THING = r"方框|框框|框|盒子|节点|步骤|卡片|元素|模块|图形"
_SUFFIX = rf"\s*(?:的|[那这]一?个?)*\s*(?:{_THING})\s*$|\s*[那这]一?[个步]\s*$"
_THING_EN = r"box|node|step|card|shape|element|stage|circle|diamond"
# Things a sentence can be about that are not names on the figure.
_SETTING = r"(?:the\s+)?(?:标题|题目|背景|画布|主题|配色|风格|颜色|字体?|字号|文字|线条?|线宽|线型|箭头|连线|宽度|高度|大小|title|background|canvas|theme|style|colou?rs?|fonts?|text|lines?|arrows?|width|height|size)"
_NEW = r"(?:(?:一个|个|一)?新?的?(?:步骤|节点|方框|框|文字|标注|步)|一个)?\s*(?:叫做?|名为|[:：])?\s*"
_NEW_EN = rf"(?:(?:an?|one|another|the)\s+)?(?:new\s+)?(?:(?:{_THING_EN}|label|text)(?![a-z])\s*(?:called|named|labell?ed|:)?\s*)?"
_ADD = r"(?:添加|增加|新增|插入|加上|加)"

REFINE_HELP = {
    "zh": "离线演示模式只认识这些修改：换主题（如「换成森林主题」）、字体大一点/小一点、字号 18、线条粗一点、标题改为 X、把 A 改成 B、把 A 改成红色、删除 A、连接 A 和 B、在 A 后面加一步 X、添加节点 X、背景改为白色。接入大模型后可以随便说。",
    "en": "Offline demo mode understands: switch theme (e.g. 'use the forest theme'), bigger/smaller text, font size 18, thicker lines, title to X, rename A to B, make A red, delete A, connect A to B, add a step called X after A, add node X, background white. Connect a model for free-form requests.",
}


def _colour(word: str) -> str | None:
    """The colour a word stands for: 红色, light blue, #2f6fb7."""
    w = re.sub(r"(?:颜?色)?的?$", "", _plain(word).lower()).strip()
    colour = norm_color(_COLOURS.get(w) or w.replace(" ", ""))
    shade = re.fullmatch(r"(?:(?P<pale>浅|淡|light|pale)|深|暗|dark|deep)\s*(?P<of>.+)", w)
    if colour or not shade:
        return colour
    base = norm_color(_COLOURS.get(shade["of"]) or shade["of"])
    if not base or base == "none":
        return None
    towards, share = (255, 0.65) if shade["pale"] else (0, 0.35)
    return "#" + "".join(f"{round(int(base[i:i + 2], 16) * (1 - share) + towards * share):02x}" for i in (1, 3, 5))


def _plain(name: str) -> str:
    return name.strip().strip("\"'“”‘’「」『』").strip()


def _bare(name: str) -> str:
    """ "the QC box" and 质检那个框 are the elements called QC and 质检."""
    short = re.sub(rf"^\s*(?:the|an?|this|that)\s+|\s+(?:{_THING_EN})\s*$|{_SUFFIX}", "", name, flags=re.IGNORECASE)
    return _plain(short) or _plain(name)


def _new_name(name: str) -> str:
    """The label for something new: "an alignment step" is called alignment, and a name in quotes is taken as it is."""
    return _plain(name) if re.fullmatch(QUOTED, name.strip()) else _bare(name)


def _same(text: str) -> str:
    return " ".join(text.split()).lower()


class _Edits:
    def __init__(self, scene: dict) -> None:
        self.scene = scene
        self.ops: list[dict] = []
        self.notes: list[str] = []

    @property
    def nodes(self) -> list[dict]:
        return self.scene.get("nodes") or []

    # ------------------------------------------------------------ names
    def find(self, name: str) -> list[dict]:
        """The nodes with this name, or, when there is none, the nodes whose text contains it."""
        wants = list(dict.fromkeys((_plain(name), _bare(name))))
        for want in filter(None, wants):
            hits = [n for n in self.nodes if _same(want) in (_same(n.get("text") or ""), _same(n.get("name") or ""))]
            if hits := hits or [n for n in self.nodes if n["id"] == want]:
                return hits
        for want in wants:
            if len(want) < 2:
                continue
            # "in" is a word of its own, not the middle of "Lining".
            edge = r"(?<![a-z0-9]){}(?![a-z0-9])" if len(want) < 4 and want.isascii() else "{}"
            hits = [n for n in self.nodes if has(edge.format(re.escape(_same(want))), _same(n.get("text") or ""))]
            if hits:
                return [n for n in hits if n.get("role") not in ("title", "step-number")] or hits
        return []

    def one(self, name: str) -> dict | None:
        hits = self.find(name)
        if len({unit_of(self.scene, n)[1]["id"] for n in hits}) == 1:
            return hits[0]
        if hits:
            names = ", ".join(dict.fromkeys(label_of(n) for n in hits))
            self.notes.append(f"“{_bare(name)}” fits several elements ({names}); use the full name")
        else:
            self.missing(name)
        return None

    def missing(self, name: str) -> None:
        self.notes.append(f"no element is called “{_bare(name)}”")

    # --------------------------------------------------------- requests
    def read(self, clause: str) -> bool:
        """Carry out one request; False when it was not understood."""
        steps = (self.insert, self.connect, self.background, self.title, self.settings, self.recolour_or_rename, self.delete, self.add)
        return any(step(clause) for step in steps)

    def insert(self, clause: str) -> bool:
        zh = r"(?P<side>后面|之后|后边|后|前面|之前|前边|前)"
        m = (
            has(rf"^(?:请)?在?\s*(?P<at>.+?)\s*的?{zh}\s*[,，]?\s*(?:再|直接)?{_ADD}\s*{_NEW}(?P<new>.+)$", clause)
            or has(rf"^(?:请)?{_ADD}\s*{_NEW}(?P<new>.+?)\s*[在到]\s*(?P<at>.+?)\s*的?{zh}$", clause)
            or has(rf"(?<![a-z])(?:add|insert|put)\s+{_NEW_EN}(?P<new>.+)\s+(?:right\s+|directly\s+)?(?P<side>after|before)\s+(?P<at>.+)$", clause)
            or has(rf"^(?P<side>after|before)\s+(?P<at>.+?)\s*,?\s+(?:please\s+)?(?:add|insert|put)\s+{_NEW_EN}(?P<new>.+)$", clause)
        )
        if not m:
            return False
        place, label, before = self.one(m["at"]), _new_name(m["new"]), m["side"].lower() in ("before", "前", "前面", "之前", "前边")
        if place is None:
            return True
        name = label_of(place)
        ops, choices = Placing(self.scene).insert(place, label, before)
        if choices and before:
            self.notes.append(f"several elements lead to “{name}” ({', '.join(choices)}); say which one “{label}” comes after")
        elif choices:
            self.notes.append(f"“{name}” leads to several elements ({', '.join(choices)}); say which one “{label}” comes before")
        elif not ops:
            self.notes.append(f"“{name}” is not connected to anything, so “{label}” was not added")
        else:
            self.ops += ops
            self.notes.append(f"added “{label}” before “{name}”" if before else f"added “{label}” after “{name}”")
        return True

    def connect(self, clause: str) -> bool:
        line = r"(?:箭头|连线|线|arrow|connector|line|edge)"
        m = (
            has(r"^(?:请)?(?:连接|连线)\s*(?P<ends>.+)$", clause)
            or has(r"^(?:请)?(?:把|将)\s*(?P<ends>.+?)\s*(?:连接起来|连起来|连接|连上|连在一起|相连)$", clause)
            or has(rf"^(?:请)?从?\s*(?P<ends>.+?)\s*(?:之间)?(?:画|加|添加)(?:上)?(?:一?[条个根])?{line}$", clause)
            or has(r"(?<![a-z])(?:connect|link|join)\s+(?P<ends>.+)$", clause)
            or has(rf"(?<![a-z])(?:draw|add)\s+(?:an?\s+)?{line}\s+(?:from|between)\s+(?P<ends>.+)$", clause)
            or has(r"^(?:请)?(?:把|将)?\s*(?P<ends>.+?连接?到.+)$", clause)
        )
        pairs = [(m["ends"][: s.start()], m["ends"][s.end() :]) for s in re.finditer(r"连接?到|->|→|和|与|到|、|\s+(?:to|and|with)\s+", m["ends"], re.IGNORECASE)] if m else []
        if not pairs:
            return False
        # A name may hold an "and" of its own, so take the split where both halves are on the figure.
        a, b = next((p for p in pairs if self.find(p[0]) and self.find(p[1])), pairs[0])
        first, second = self.one(a), self.one(b)
        if first is None or second is None:
            return True
        start, end = unit_of(self.scene, first)[1]["id"], unit_of(self.scene, second)[1]["id"]
        if any(e.get("from") == start and e.get("to") == end for e in self.scene.get("edges") or []):
            self.notes.append(f"“{label_of(first)}” and “{label_of(second)}” are already connected")
        elif start != end:
            self.ops.append({"op": "add_edge", "edge": {"from": start, "to": end}})
            self.notes.append(f"linked “{label_of(first)}” to “{label_of(second)}”")
        return True

    def background(self, clause: str) -> bool:
        m = (
            has(r"^(?:请)?(?:把|将)?\s*(?:画布|整张图|图)?的?\s*背景(?:颜色|色)?\s*(?:改为|改成|换为|换成|设置?为|设成|变为|变成|调成|用|为|是|[:：])?\s*(?P<c>[#\w ]+)$", clause)
            or has(r"^(?:请)?(?:改用|改成|换成|用|要)?\s*(?P<c>[^的\s]{1,4})的?背景$", clause)
            or has(r"(?<![a-z])background(?:\s+colou?r)?\s*(?:to|as|:|=)?\s*(?P<c>[#\w ]+)$", clause)
            or has(r"(?P<c>(?:(?:light|pale|dark|deep)\s+)?[#\w]+)\s+background$", clause)
        )
        colour = _colour(m["c"]) if m else None
        if not colour:
            return False
        if colour == (self.scene.get("background") or "#ffffff"):
            self.notes.append(f"the background is already {m['c'].strip()}")
        else:
            self.ops.append({"op": "set_canvas", "background": colour})
            self.notes.append("updated the canvas")
        return True

    def title(self, clause: str) -> bool:
        m = has(r"(?:标题|题目)\s*(?:改为|改成|换成|设为|叫|是|[:：])\s*(?P<t>.+)$", clause) or has(r"(?<![a-z])title\s*(?:to|as|:|=)\s*(?P<t>.+)$", clause)
        if not m:
            return False
        title = _plain(m["t"])
        if title == self.scene.get("title"):
            self.notes.append("the title already says that")
        else:
            self.ops.append({"op": "set_title", "title": title})
            self.notes.append("changed the title")
        return True

    def settings(self, clause: str) -> bool:
        """Theme, text size and line width. Names on the figure are left out: a box called "Forest plot" is not a theme."""
        low = _hide(clause, [t for t in self.labels() if t.lower() not in _THEME_WORDS])[0].lower()
        style = self.scene.get("style") or {}
        ops, understood = [], False
        words = [w for w in _THEME_WORDS if has(rf"(?<![a-z]){re.escape(w)}(?![a-z])" if w.isascii() else re.escape(w), low)]
        if words and re.search(r"主题|配色|风格|theme|palette|style|色盲|colou?r", low):
            understood, theme = True, _THEME_WORDS[words[0]]
            if style.get("theme") == theme:
                self.notes.append("the figure already uses that theme")
            else:
                self.ops.append({"op": "set_theme", "theme": theme})
                self.notes.append(f"switched to the {theme} theme")
        size = float(style.get("fontSize", 16))
        if m := re.search(r"(?:字号|字体大小|font\s*size)\s*(?:改为|改成|设为|调到|to|=|:|：)?\s*(\d{1,3})", low):
            ops.append({"fontSize": int(m.group(1))})
        elif re.search(r"字[体号]?.{0,4}大|(?:bigger|larger)\s+(?:text|font)|(?:text|font)\s+(?:bigger|larger)|increase.{0,10}font", low):
            ops.append({"fontSize": round(size * 1.15, 1)})
        elif re.search(r"字[体号]?.{0,4}小|smaller\s+(?:text|font)|(?:text|font)\s+smaller|decrease.{0,10}font", low):
            ops.append({"fontSize": round(size / 1.15, 1)})
        by = 0.75 if re.search(r"线.{0,4}粗|thicker", low) else -0.75 if re.search(r"线.{0,4}细|thinner", low) else 0
        if by:
            ops.append({key: max(0.75, float(style.get(key, 2)) + by) for key in ("strokeWidth", "edgeWidth")})
        if ops:
            self.ops += [{"op": "set_style", "set": change} for change in ops]
            self.notes.append("updated the style")
        return understood or bool(ops)

    def recolour_or_rename(self, clause: str) -> bool:
        m = (
            has(r"^(?:请)?(?:把|将|给)?\s*(?P<a>.+?)\s*(?P<v>改为|改成|改叫|改名为|换为|换成|替换为|替换成|变为|变成|设为|设成|标为|标成|涂成|填成|染成|弄成|调成)\s*(?P<b>.+)$", clause)
            or has(r"(?<![a-z])(?P<v>rename|replace|change|make|turn|set|colou?r|paint|fill)\s+(?P<a>.+?)\s+(?:to|with|into|as|in)\s+(?P<b>.+)$", clause)
            or has(r"(?<![a-z])(?P<v>make|turn|set|colou?r|paint|fill)\s+(?P<a>.+?)\s+(?P<b>(?:(?:light|pale|dark|deep)\s+)?[#\w]+)$", clause)
        )
        if not m:
            return False
        name = re.sub(r"^(?:the\s+)?(?:fill\s+)?colou?r\s+of\s+|['’]s\s+(?:fill\s+)?colou?r$|\s*的?(?:填充|底)?(?:颜色|色)$", "", m["a"], flags=re.IGNORECASE)
        colour = _colour(m["b"])
        hits = self.find(name)
        if not hits and re.fullmatch(_SETTING, _plain(name), re.IGNORECASE):
            return False
        if colour:
            self.recolour(name, hits, colour)
            return True
        named = m["v"].lower() in ("rename", "replace", "change", "make", "改为", "改成", "改叫", "改名为", "换为", "换成", "替换为", "替换成", "变为", "变成")
        if name != m["a"] or not named or (m["v"].lower() == "make" and not has(r"\s(?:to|with|into)\s", clause)):
            return False
        self.rename(name, hits, _plain(m["b"]))
        return True

    def recolour(self, name: str, hits: list[dict], colour: str) -> None:
        if not hits:
            self.missing(name)
            return
        ink = (self.scene.get("style") or {}).get("textColor") or "#000000"
        done: dict[str, str] = {}
        ops: list[dict] = []
        for hit in hits:
            unit, shape = unit_of(self.scene, hit)
            if shape["id"] in done:
                continue
            done[shape["id"]] = label_of(hit)
            key = "color" if shape.get("type") == "text" else "fill"
            if shape.get(key) != colour:
                ops.append({"op": "update", "id": shape["id"], "set": {key: colour}})
            for n in unit if key == "fill" and colour != "none" else []:
                # Dark words on a dark box, or light ones on a light box, cannot be read.
                if n.get("text") and n.get("role") != "step-number" and label_color(n.get("color") or ink) == label_color(colour):
                    ops.append({"op": "update", "id": n["id"], "set": {"color": label_color(colour)}})
        self.ops += ops
        names = "”, “".join(done.values())
        self.notes.append(f"recoloured “{names}”" if ops else f"“{names}” already has that colour")

    def rename(self, name: str, hits: list[dict], new: str) -> None:
        texts = [*self.labels(), *(e.get("label") or "" for e in self.scene.get("edges") or []), self.scene.get("title") or ""]
        for old in dict.fromkeys((_plain(name), _bare(name))):
            if len(old) > 1 and any(old in t for t in texts):
                self.ops.append({"op": "replace_text", "find": old, "replace": new})
                self.notes.append(f"renamed “{old}” to “{new}”")
                return
        if not hits:
            self.missing(name)
            return
        self.ops += [{"op": "update", "id": n["id"], "set": {"text": new}} for n in hits]
        self.notes.append(f"renamed “{label_of(hits[0])}” to “{new}”")

    def delete(self, clause: str) -> bool:
        m = has(r"^(?:请)?(?:删除|删掉|去掉|移除|删)\s*(?P<a>.+)$", clause) or has(r"^(?:请)?(?:把|将)\s*(?P<a>.+?)\s*(?:删除|删掉|去掉|移除|删了)$", clause) or has(r"(?<![a-z])(?:delete|remove)\s+(?P<a>.+)$", clause)
        if not m:
            return False
        if re.fullmatch(r"(?:the\s+)?(?:标题|题目|title)", _plain(m["a"]), re.IGNORECASE) and (heads := [n for n in self.nodes if n.get("role") == "title" or n["id"] == "title"]):
            names, found = [], heads[:1]
        elif not self.find(m["a"]) and re.fullmatch(_SETTING, _plain(m["a"]), re.IGNORECASE):
            return False
        else:
            names = [m["a"]] if self.find(m["a"]) else [part for part in re.split(r"和|与|、|\s+and\s+", m["a"]) if part.strip()]
            found = [n for n in map(self.one, names) if n]
        for node in found:
            self.ops.append({"op": "delete", "ids": [n["id"] for n in unit_of(self.scene, node)[0]]})
            self.notes.append(f"removed “{label_of(node)}”")
        return True

    def add(self, clause: str) -> bool:
        m = has(rf"^(?:请)?(?:添加|增加|加一个|加一步|加个|加上|新增)\s*{_NEW}(?P<new>.+)$", clause) or has(rf"(?<![a-z])add\s+(?=(?:an?\s+|another\s+)?(?:new\s+)?(?:{_THING_EN}|label|text)(?![a-z])){_NEW_EN}(?P<new>.+)$", clause)
        label = _new_name(m["new"]) if m else ""
        if not label or re.fullmatch(rf"(?:{_THING}|{_THING_EN})", label, re.IGNORECASE):
            return False
        nodes = [n for n in self.nodes if not n.get("hidden")]
        y = max((n["y"] + n["h"] for n in nodes), default=40.0) + 30
        self.ops.append({"op": "add_node", "node": {"type": "rect", "text": label, "x": min((n["x"] for n in nodes), default=40.0), "y": y}})
        self.ops.append({"op": "set_canvas", "height": max(float(self.scene.get("height", 800)), y + 110)})
        self.notes.append(f"added a box called “{label}”")
        return True

    def labels(self) -> list[str]:
        return [n["text"] for n in self.nodes if n.get("text")]


def _hide(text: str, names: list[str]) -> tuple[str, list[str]]:
    """``text`` with quotes and ``names`` as single marker characters, and what the markers stand for."""
    hidden: list[str] = []

    def mark(m: re.Match) -> str:
        hidden.append(m.group())
        return chr(0xE000 + len(hidden) - 1)

    words = sorted({n for n in names if len(n) > 1}, key=len, reverse=True)
    return re.sub("|".join([QUOTED, *map(re.escape, words)]), mark, re.sub(_MARK, " ", text), flags=re.IGNORECASE), hidden


def _clauses(text: str, names: list[str]) -> list[str]:
    """The requests in a sentence. A name such as "Wash and add buffer" stays whole."""
    names = [n for n in names if not re.fullmatch(_VERB, n, re.IGNORECASE)] + [_plain(q) for q in re.findall(QUOTED, text)]
    said, hidden = _hide(text, names)
    out: list[str] = []
    for part in re.split(_BREAK, said, flags=re.IGNORECASE):
        part = part.strip(" ,，、")
        if out and re.match(_NEXT_TO, out[-1], re.IGNORECASE):
            out[-1] += f", {part}"
        elif part:
            out.append(part)
    return [re.sub(_MARK, lambda m: hidden[ord(m.group()) - 0xE000], c).rstrip(".!！") for c in out]


def refine(scene: dict, instruction: str) -> tuple[list[dict], list[str]]:
    """``(operations, notes)`` for a plain request. Both are empty when nothing in it was understood."""
    edits = _Edits(scene)
    ops: list[dict] = []
    lost: list[str] = []
    for clause in _clauses(instruction or "", edits.labels()):
        if edits.ops:
            edits.scene = apply_ops(normalize_scene(edits.scene), edits.ops)[0]
            edits.ops = []
        if not edits.read(clause):
            lost.append(clause)
        ops += edits.ops
    notes = edits.notes
    for clause in lost if notes else []:
        notes.append(f"not understood: “{clause}”")
    return ops, notes


def refine_ops(scene: dict, instruction: str) -> list[dict]:
    """The operations of :func:`refine` alone."""
    return refine(scene, instruction)[0]
