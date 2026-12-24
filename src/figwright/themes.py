"""Named colours and drawing defaults shared by builders, plots and the editor."""

from __future__ import annotations

from copy import deepcopy

from .fonts import KAI, css_stack

FONT_STACK = f"Inter, 'Helvetica Neue', Arial, {css_stack(*KAI, 'PingFang SC', 'Microsoft YaHei', 'Noto Sans CJK SC')}, sans-serif"

SERIF = f"Georgia, 'Times New Roman', {css_stack(*KAI, 'Noto Serif CJK SC', 'Songti SC', 'SimSun')}, serif"

THEMES: dict[str, dict] = {
    "ink": {
        "label": {"zh": "墨蓝", "en": "Ink"},
        "bg": "#ffffff",
        "ink": "#1f2a44",
        "muted": "#5b6478",
        "line": "#3b4a66",
        "panel": "#f4f6fa",
        "strong": ["#2f6fb7", "#e07a3f", "#2a9d8f", "#b8558b", "#8a6fd1", "#c9a227"],
        "soft": ["#dbe9f8", "#fbe6d8", "#d9f0ec", "#f5dcea", "#e6defa", "#f6edc9"],
    },
    "coral": {
        "label": {"zh": "珊瑚", "en": "Coral"},
        "bg": "#fffdfa",
        "ink": "#3a2a2a",
        "muted": "#7a6a66",
        "line": "#5a4642",
        "panel": "#fbf3ee",
        "strong": ["#e4572e", "#17a398", "#f3a712", "#5d5fa8", "#a8327e", "#4f8f3a"],
        "soft": ["#fde0d6", "#d5f1ee", "#fdeec9", "#e0e0f3", "#f3d9e8", "#dcedd5"],
    },
    "forest": {
        "label": {"zh": "森林", "en": "Forest"},
        "bg": "#ffffff",
        "ink": "#1e2d24",
        "muted": "#5a6b60",
        "line": "#35493c",
        "panel": "#f1f6f1",
        "strong": ["#2d7d46", "#c8553d", "#3b6ea5", "#b9892b", "#7b4fa0", "#2a8f9d"],
        "soft": ["#d8eedd", "#f8ded8", "#dbe7f5", "#f6ebcf", "#e9def3", "#d6eff2"],
    },
    "mono": {
        "label": {"zh": "极简灰", "en": "Mono"},
        "bg": "#ffffff",
        "ink": "#111827",
        "muted": "#6b7280",
        "line": "#374151",
        "panel": "#f3f4f6",
        "strong": ["#1f2937", "#4b5563", "#9ca3af", "#0f172a", "#646b78", "#adb5c1"],
        "soft": ["#eef0f3", "#e5e7eb", "#f9fafb", "#dfe3e8", "#f1f2f4", "#fbfbfc"],
    },
    # Colour-blind-safe palette by Masataka Okabe and Kei Ito ("Color Universal Design").
    "okabe": {
        "label": {"zh": "色盲友好 (Okabe-Ito)", "en": "Okabe-Ito (colour-blind safe)"},
        "bg": "#ffffff",
        "ink": "#1a1a1a",
        "muted": "#555555",
        "line": "#333333",
        "panel": "#f5f5f5",
        "strong": ["#0072b2", "#e69f00", "#009e73", "#cc79a7", "#56b4e9", "#d55e00"],
        "soft": ["#d6e9f5", "#fbefd2", "#d4f0e7", "#f6e3ee", "#e0f1fb", "#f8dfd0"],
    },
    "journal": {
        "label": {"zh": "期刊精印", "en": "Journal"},
        "bg": "#ffffff", "ink": "#172338", "muted": "#515e70", "line": "#354659", "panel": "#f2f5f7",
        "strong": ["#185178", "#a03932", "#197566", "#75518a", "#ab701d", "#546680"],
        "soft": ["#e6eff5", "#f8e8e5", "#e0f1ec", "#f1eaf5", "#faf0dc", "#e8ebf1"],
        "font": SERIF, "radius": 2, "stroke": 1.3, "edge": 1.5, "arrow": 8,
    },
    "folio": {
        "label": {"zh": "暖纸图鉴", "en": "Folio"},
        "bg": "#fff9ed", "ink": "#34291f", "muted": "#715941", "line": "#5c4834", "panel": "#f3ebd9",
        "strong": ["#903e27", "#356554", "#b57923", "#445f7a", "#874766", "#697137"],
        "soft": ["#f6dfcc", "#dfebdb", "#f9eac4", "#dfe8ec", "#f1dce2", "#ebeccf"],
        "font": SERIF, "radius": 6, "stroke": 1.6, "edge": 1.6, "left": True, "grid": "y",
    },
    "blueprint": {
        "label": {"zh": "深夜蓝图", "en": "Blueprint"},
        "bg": "#0e2038", "ink": "#f2f7ff", "muted": "#b4c9e4", "line": "#c1ddf5", "panel": "#142b46",
        "strong": ["#60d7f5", "#ffb478", "#68dfbc", "#d1aeff", "#ff90ab", "#f4db73"],
        "soft": ["#143e58", "#473540", "#133f44", "#33345f", "#492d48", "#43402d"],
        "radius": 3, "stroke": 1.6, "edge": 1.8, "arrow": 8, "grid": "both",
    },
    "bloom": {
        "label": {"zh": "柔彩花园", "en": "Bloom"},
        "bg": "#fffbfe", "ink": "#382747", "muted": "#695673", "line": "#655479", "panel": "#f5eef9",
        "strong": ["#7847ab", "#c73e77", "#0b837d", "#bd6424", "#446bc2", "#698237"],
        "soft": ["#ebdefb", "#fcdeec", "#d4f2ed", "#ffe7d2", "#dfeaff", "#e9f2ce"],
        "radius": 20, "stroke": 2.2, "edge": 2.3, "arrow": 10, "grid": "y",
    },
    "swiss": {
        "label": {"zh": "瑞士海报", "en": "Swiss"},
        "bg": "#ffffff", "ink": "#161616", "muted": "#535353", "line": "#242424", "panel": "#f2f2ef",
        "strong": ["#d32e1c", "#1649af", "#171717", "#efac00", "#08746c", "#854a9e"],
        "soft": ["#ffe1da", "#dae7ff", "#e7e7e5", "#fff0bb", "#d8efe7", "#f0dff7"],
        "radius": 0, "stroke": 3, "edge": 3, "arrow": 12, "left": True,
    },
    "tide": {
        "label": {"zh": "潮汐", "en": "Tide"},
        "bg": "#f4fcfa", "ink": "#10383f", "muted": "#416369", "line": "#28575d", "panel": "#e6f4f2",
        "strong": ["#007570", "#2364ae", "#c45028", "#7756a1", "#947011", "#ae4163"],
        "soft": ["#cceee6", "#d9eafb", "#ffe3d4", "#e8e1f8", "#f6edc5", "#fbe1e9"],
        "radius": 14, "stroke": 1.5, "edge": 2.2, "left": True, "grid": "y",
    },
    "aurora": {
        "label": {"zh": "极光", "en": "Aurora"},
        "bg": "#101e23", "ink": "#f0fcff", "muted": "#b1c9d0", "line": "#b8d9da", "panel": "#193237",
        "strong": ["#72efbd", "#c2a2fb", "#ffad8e", "#7dd3fc", "#f1de81", "#f8a9d8"],
        "soft": ["#12463c", "#342f51", "#513531", "#183e52", "#41401e", "#482e47"],
        "radius": 16, "stroke": 1.7, "edge": 2.4, "arrow": 11, "left": True, "grid": "y",
    },
    "slate": {
        "label": {"zh": "石墨投影", "en": "Slate"},
        "bg": "#202125", "ink": "#f9f9fb", "muted": "#c0c3cb", "line": "#e2e4ea", "panel": "#2b2d32",
        "strong": ["#ffce61", "#88bcff", "#ff9187", "#87d6ba", "#d6acf8", "#d0d7e1"],
        "soft": ["#514329", "#293d56", "#533534", "#25453c", "#433652", "#3c414a"],
        "radius": 1, "stroke": 2.6, "edge": 2.8, "arrow": 12, "left": True,
    },
    "atlas": {
        "label": {"zh": "地质图集", "en": "Atlas"},
        "bg": "#fbf8f2", "ink": "#2e3129", "muted": "#615c50", "line": "#4c4f47", "panel": "#f2eee3",
        "strong": ["#814319", "#175d72", "#7b394f", "#4f6a32", "#7954a1", "#ac6415"],
        "soft": ["#f6e1c9", "#d9ebef", "#f5dee2", "#e3ecd3", "#e9e1f2", "#fae7c1"],
        "font": SERIF, "radius": 0, "stroke": 1.4, "edge": 1.8, "arrow": 8, "grid": "both",
    },
    "orchid": {
        "label": {"zh": "紫兰", "en": "Orchid"},
        "bg": "#faf8ff", "ink": "#272044", "muted": "#5d5476", "line": "#4a4169", "panel": "#f0ecfa",
        "strong": ["#592ea9", "#007c86", "#b03665", "#9c590d", "#314eab", "#537423"],
        "soft": ["#e6dbfa", "#d6efee", "#f7ddea", "#fae7cf", "#dbe4ff", "#e3eccc"],
        "radius": 12, "stroke": 2.3, "edge": 1.9, "arrow": 9, "left": True, "grid": "y",
    },
    "proof": {
        "label": {"zh": "印刷校样", "en": "Proof"},
        "bg": "#ffffff", "ink": "#13161a", "muted": "#414a52", "line": "#28343d", "panel": "#f6f7f8",
        "strong": ["#00385e", "#9c3017", "#075b44", "#582b77", "#7d5007", "#474f5b"],
        "soft": ["#e5eff6", "#f9e8e2", "#e1f1ec", "#eee7f5", "#f9efdb", "#edf0f4"],
        "radius": 1, "stroke": 1.8, "edge": 2.4, "arrow": 10, "left": True,
    },
}

DEFAULT_THEME = "ink"


def get_theme(name: str | None) -> dict:
    return THEMES.get(name or DEFAULT_THEME, THEMES[DEFAULT_THEME])


def style_for_theme(name: str | None = None) -> dict:
    """Build the ``scene.style`` object for a theme."""
    key = name if name in THEMES else DEFAULT_THEME
    t = THEMES[key]
    return {
        "theme": key,
        "fontFamily": t.get("font", FONT_STACK),
        "fontSize": 16,
        "textColor": t["ink"],
        "mutedColor": t["muted"],
        "stroke": t["line"],
        "strokeWidth": t.get("stroke", 2),
        "fill": t["soft"][0],
        "panel": t["panel"],
        "edgeColor": t["line"],
        "edgeWidth": t.get("edge", 2),
        "cornerRadius": t.get("radius", 10),
        "arrowSize": t.get("arrow", 9),
        "palette": list(t["strong"]),
        "soft": list(t["soft"]),
        "locked": False,
    }


def label_color(fill: str) -> str:
    """Choose the higher contrast of white and black on a solid RGB fill."""
    channels = [int(fill[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    luminance = sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722), strict=False))
    return "#ffffff" if 1.05 / (luminance + 0.05) >= (luminance + 0.05) / 0.05 else "#000000"


# Some templates use a different radius from ordinary nodes. Keep the
# original proportions and leave semantic pathway shapes alone.
_RADII = {"card": 14, "panel": 20, "takeaway": 14, "section": 10, "section-heading": 10,
          "prisma-box": 4, "prisma-side": 4, "phase": 8}


def template_radius(role: str, theme: dict) -> float | None:
    if role not in _RADII:
        return None
    return min(26, _RADII[role] * theme.get("radius", 10) / 10)


def _slot_pairs(old: dict, new: dict) -> dict[str, str]:
    pairs: dict[str, str] = {}
    for key in ("bg", "ink", "muted", "line", "panel"):
        pairs[old[key].lower()] = new[key]
    for i, c in enumerate(old["strong"]):
        pairs[c.lower()] = new["strong"][i % len(new["strong"])]
    for i, c in enumerate(old["soft"]):
        pairs[c.lower()] = new["soft"][i % len(new["soft"])]
    return pairs


def retheme(scene: dict, new_theme: str) -> dict:
    """Return a copy of ``scene`` recoloured from its current theme to ``new_theme``.

    Colours that are not theme slots (hand-picked by the user) are left alone.
    """
    out = deepcopy(scene)
    style = out.get("style") or {}
    old = get_theme(style.get("theme"))
    new = get_theme(new_theme)
    if new_theme not in THEMES or new_theme == style.get("theme"):
        return out
    pairs = _slot_pairs(old, new)

    def swap(v):
        if isinstance(v, str) and v.lower() in pairs:
            return pairs[v.lower()]
        return v

    poster_fill = next((n.get("fill") for n in out.get("nodes", []) if n.get("role") == "header"), None)
    for node in out.get("nodes", []):
        role = node.get("role", "")
        # Older scenes have no role on step numbers or poster bylines.
        fill = node.get("fill")
        on_accent = None
        if role in ("takeaway", "step-number") or (
            out.get("kind") == "workflow" and node.get("type") == "ellipse" and node.get("group")
        ):
            if fill in old["strong"]:
                on_accent = old["strong"].index(fill)
        elif out.get("kind") == "poster" and node.get("id") in ("title", "authors", "affiliations") and poster_fill == old["strong"][0]:
            on_accent = 0
        for k in ("fill", "stroke", "color", "accent"):
            if k not in node:
                continue
            if k == "color" and on_accent is not None and node[k] in ("#ffffff", label_color(old["strong"][on_accent])):
                node[k] = label_color(new["strong"][on_accent])
            elif k == "fill" and node[k] == "#ffffff" and (role in _RADII or node.get("type") == "icon"):
                node[k] = new["bg"]
            else:
                node[k] = swap(node[k])
        if "rx" in node and node["rx"] == template_radius(role, old):
            node["rx"] = template_radius(role, new)
        if role == "title" and node.get("align", "center") == ("left" if old.get("left") else "center"):
            if new.get("left"):
                node["align"] = "left"
            else:
                node.pop("align", None)
    for edge in out.get("edges", []):
        for k in ("color", "labelColor"):
            if k in edge:
                edge[k] = swap(edge[k])
    if "background" in out:
        out["background"] = swap(out["background"])
    # Only replace defaults. Preserve explicit typography, custom colours,
    # widths and individual palette overrides in older editable files.
    previous = style_for_theme(style.get("theme"))
    new_style = style_for_theme(new_theme)
    for k, v in style.items():
        if k == "theme" or v == previous.get(k):
            continue
        if k in ("palette", "soft") and isinstance(v, list):
            new_style[k] = [swap(c) for c in v]
        else:
            new_style[k] = swap(v) if k in ("textColor", "mutedColor", "stroke", "fill", "panel", "edgeColor") else v
    out["style"] = new_style
    return out
