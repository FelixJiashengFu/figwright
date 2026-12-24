"""The typeface for Chinese text, and how each kind of export is told about it.

Chinese is set in Kai (楷体) next to a sans or serif Latin face. A browser finds
the right face for each character by walking the font list. PNG and PowerPoint
do not, so the functions here name the Chinese face on the Chinese text itself.
"""

from __future__ import annotations

import re
from xml.etree import ElementTree

# Windows, macOS, macOS with Office, then the open fonts common on Linux.
KAI = ("KaiTi", "Kaiti SC", "STKaiti", "LXGW WenKai", "AR PL UKai CN")
# For a computer that has no Kai face at all.
OTHER_CHINESE = (
    "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Zen Hei", "SimHei",
    # Some Matplotlib/FreeType versions discover only the first face in a TTC.
    "Noto Sans CJK JP", "Noto Serif CJK SC", "Noto Serif CJK JP",
)
CHINESE = (*KAI, *OTHER_CHINESE)

# A web face that serves only Chinese characters, so Latin text keeps the system
# font. Kai is drawn small on its body, hence the size-adjust. style.css has the same rule.
WEB_FACE = (
    '@font-face{font-family:"Figwright Kai";src:local("KaiTi"),local("Kaiti SC Regular"),local("STKaitiSC-Regular"),'
    'local("STKaiti"),local("LXGW WenKai"),local("LXGWWenKai-Regular"),local("AR PL UKai CN");'
    "unicode-range:U+2E80-9FFF,U+F900-FAFF,U+FE30-FE4F,U+FF00-FFEF,U+20000-3FFFF;size-adjust:116%}"
)

_CHINESE_NAMES = {name.lower() for name in (*CHINESE, "SimSun", "Songti SC", "DengXian", "FangSong", "Heiti SC", "Source Han Serif SC")}
_CHINESE_RUN = re.compile("([\u2e80-\u9fff\uf900-\ufaff\ufe30-\ufe4f\uff00-\uffef\U00020000-\U0003ffff]+)")
_SVG = "http://www.w3.org/2000/svg"
# resvg swaps the font of a whole line for the first fallback that covers all of it,
# so one Chinese character would cost the Latin words their face and their bold.
# No font has this noncharacter, so no fallback ever covers the line. It is drawn
# with no fill at a size too small to take up room.
_NO_FONT_HAS = "\ufdd0"
# Kai has no bold. Browsers thicken the outline by about this much of the type size.
_BOLD_EM = 0.036


def css_stack(*names: str) -> str:
    """Font names as a CSS list, quoted where a name has a space."""
    return ", ".join(f"'{name}'" if " " in name else name for name in names)


def _chinese_part(families: str) -> str:
    """The list from its first Chinese face on, or an empty string when it names none."""
    names = [name.strip().strip("'\"") for name in families.split(",")]
    at = next((i for i, name in enumerate(names) if name.lower() in _CHINESE_NAMES), None)
    return "" if at is None else css_stack(*names[at:])


def name_chinese_font(svg: str) -> str:
    """Wrap Chinese characters in ``tspan`` elements that ask for the Chinese face of their font list.

    resvg uses the first installed family of a list for everything and picks any
    face at all for the characters it lacks, so a figure exported as PNG would
    not look like the canvas.
    """
    if not _CHINESE_RUN.search(svg):
        return svg
    try:
        root = ElementTree.fromstring(svg)
    except ElementTree.ParseError:
        return svg

    def run(text: str, style: dict) -> tuple[str, list[ElementTree.Element]]:
        before, *rest = _CHINESE_RUN.split(text)
        spans = []
        for chinese, after in zip(rest[::2], rest[1::2], strict=True):
            span = ElementTree.Element(f"{{{_SVG}}}tspan", {"font-family": style["chinese"]})
            thin = style["chinese"].split(",")[0].strip("'") in KAI
            if thin and style["font-weight"] in ("bold", "600", "700", "800", "900") and style["fill"] != "none":
                span.attrib.update({"stroke": style["fill"], "stroke-width": f"{_BOLD_EM}em", "stroke-linejoin": "round"})
            keeper = ElementTree.Element(f"{{{_SVG}}}tspan", {"font-size": "0.01", "fill": "none", "stroke": "none"})
            span.text, keeper.text, keeper.tail = chinese, _NO_FONT_HAS, after
            spans += [span, keeper]
        return before, spans

    def walk(elem: ElementTree.Element, style: dict, in_text: bool) -> None:
        style = {**style, **{k: elem.get(k) for k in ("font-weight", "fill") if elem.get(k)}}
        if elem.get("font-family"):
            style["chinese"] = _chinese_part(elem.get("font-family"))
        in_text = in_text or elem.tag == f"{{{_SVG}}}text"
        children = list(elem)
        for child in children:
            walk(child, style, in_text)
        if not in_text or not style["chinese"]:
            return
        for child in children:
            if child.tail:
                child.tail, spans = run(child.tail, style)
                at = list(elem).index(child) + 1
                elem[at:at] = spans
        if elem.text:
            elem.text, spans = run(elem.text, style)
            elem[0:0] = spans

    walk(root, {"chinese": "", "font-weight": "normal", "fill": "#000000"}, False)
    ElementTree.register_namespace("", _SVG)
    ElementTree.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    return ElementTree.tostring(root, encoding="unicode")


def thicken_chinese(fig) -> None:
    """Make bold Chinese text in a Matplotlib figure look bold in a picture.

    Matplotlib leaves a face without a bold cut as it is, next to Latin letters that
    are bold. The whole line is drawn regular with a thicker outline instead. Not for
    SVG: outlined text is written as shapes there, and a browser thickens it anyway.
    """
    from matplotlib import patheffects
    from matplotlib.text import Text

    for text in fig.findobj(Text):
        if text.get_weight() in ("bold", 600, 700, 800, 900) and _CHINESE_RUN.search(text.get_text()):
            text.set_weight("normal")
            text.set_path_effects([patheffects.withStroke(linewidth=_BOLD_EM * text.get_fontsize(), foreground=text.get_color())])


def name_east_asian_font(xml) -> None:
    """Name the Chinese face next to every Latin face in a piece of PowerPoint XML.

    The titles of a chart name no face at all. PowerPoint gives them the Latin face
    of the chart but not its Chinese one, so they get both by name.
    """
    from pptx.oxml import parse_xml
    from pptx.oxml.ns import nsdecls, qn

    named = [latin.get("typeface") for latin in xml.iter(qn("a:latin"))]
    if named:
        for props in xml.iter(qn("a:rPr"), qn("a:defRPr")):
            if props.find(qn("a:latin")) is None:
                props.get_or_add_latin().set("typeface", named[0])
    for latin in xml.iter(qn("a:latin")):
        following = latin.getnext()
        if following is None or following.tag != qn("a:ea"):
            latin.addnext(parse_xml(f'<a:ea {nsdecls("a")} typeface="{KAI[0]}"/>'))
