"""WCAG 2.2 Level AA contrast (SC 1.4.11) and target-size (SC 2.5.8) regression tests."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from figwright.export_share import _PAGE_CSS

WEB_DIR = Path(__file__).resolve().parents[1] / "src" / "figwright" / "web"
DOCC_TOKENS_CSS = WEB_DIR / "vendor" / "docc-tokens.css"
STYLE_CSS = WEB_DIR / "style.css"

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_HEX_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_VAR_RE = re.compile(r"^var\(\s*(--[a-zA-Z0-9_-]+)\s*\)$")
_COLOR_MIX_RE = re.compile(
    r"^color-mix\(\s*in\s+srgb\s*,\s*(.+?)\s*,\s*(.+?)\s+(\d+(?:\.\d+)?)%\s*\)$"
)


def _strip_comments(css: str) -> str:
    return _COMMENT_RE.sub("", css)


def _extract_brace_block(text: str, open_brace_idx: int) -> tuple[str, int]:
    depth = 0
    for idx in range(open_brace_idx, len(text)):
        ch = text[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace_idx + 1 : idx], idx + 1
    raise ValueError("Unclosed CSS block")


def _extract_root_vars(css: str) -> tuple[dict[str, str], dict[str, str]]:
    """Return (light_vars, dark_vars) defined in :root blocks."""
    cleaned = _strip_comments(css)
    light: dict[str, str] = {}
    dark: dict[str, str] = {}

    def _parse_decls(block: str, target: dict[str, str]) -> None:
        for match in re.finditer(r"(--[a-zA-Z0-9_-]+)\s*:\s*([^;]+);", block):
            target[match.group(1)] = match.group(2).strip()

    idx = 0
    while idx < len(cleaned):
        media_match = re.search(r"@media\s*\(\s*prefers-color-scheme\s*:\s*dark\s*\)\s*\{", cleaned[idx:])
        root_match = re.search(r":root\s*\{", cleaned[idx:])

        candidates = []
        if media_match:
            candidates.append((media_match.start(), "dark", media_match))
        if root_match:
            candidates.append((root_match.start(), "light", root_match))
        if not candidates:
            break

        _, kind, match = min(candidates, key=lambda item: item[0])
        brace_pos = idx + match.end() - 1
        body, next_idx = _extract_brace_block(cleaned, brace_pos)
        if kind == "light":
            _parse_decls(body, light)
        else:
            for inner_root in re.finditer(r":root\s*\{", body):
                inner_body, _ = _extract_brace_block(body, inner_root.end() - 1)
                _parse_decls(inner_body, dark)
        idx = next_idx

    return light, dark


def _parse_hex(value: str) -> tuple[float, float, float]:
    match = _HEX_RE.match(value.strip())
    if not match:
        raise ValueError(f"Unsupported color value: {value!r}")
    raw = match.group(1)
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    return (int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16))


def _resolve_color(expr: str, tokens: dict[str, str], depth: int = 0) -> tuple[float, float, float]:
    if depth > 12:
        raise ValueError(f"Cyclic CSS token reference: {expr!r}")
    expr = expr.strip()
    if _HEX_RE.match(expr):
        return _parse_hex(expr)
    var_match = _VAR_RE.match(expr)
    if var_match:
        name = var_match.group(1)
        if name not in tokens:
            raise KeyError(f"Unknown CSS token: {name}")
        return _resolve_color(tokens[name], tokens, depth + 1)
    mix_match = _COLOR_MIX_RE.match(expr)
    if mix_match:
        c1 = _resolve_color(mix_match.group(1), tokens, depth + 1)
        c2 = _resolve_color(mix_match.group(2), tokens, depth + 1)
        p2 = float(mix_match.group(3)) / 100.0
        p1 = 1.0 - p2
        return (c1[0] * p1 + c2[0] * p2, c1[1] * p1 + c2[1] * p2, c1[2] * p1 + c2[2] * p2)
    raise ValueError(f"Cannot resolve CSS color expression: {expr!r}")


def _relative_luminance(rgb: tuple[float, float, float]) -> float:
    def _linearize(channel: float) -> float:
        s = channel / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (_linearize(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast_ratio(c1: tuple[float, float, float], c2: tuple[float, float, float]) -> float:
    l1, l2 = sorted((_relative_luminance(c1), _relative_luminance(c2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _load_theme_tokens() -> tuple[dict[str, str], dict[str, str]]:
    docc_light, docc_dark = _extract_root_vars(DOCC_TOKENS_CSS.read_text(encoding="utf-8"))
    style_light, style_dark = _extract_root_vars(STYLE_CSS.read_text(encoding="utf-8"))
    light = {**docc_light, **style_light}
    dark = {**light, **docc_dark, **style_dark}
    return light, dark


def _extract_rule_body(css: str, selector: str) -> str:
    cleaned = _strip_comments(css)
    pattern = re.compile(rf"(?:^|[}}\n])\s*{re.escape(selector)}\s*\{{", re.MULTILINE)
    match = pattern.search(cleaned)
    assert match is not None, f"CSS rule not found for selector: {selector!r}"
    body, _ = _extract_brace_block(cleaned, match.end() - 1)
    return body


def _parse_px(body: str, prop: str) -> float:
    match = re.search(rf"(?:^|[;\s]){re.escape(prop)}\s*:\s*(\d+(?:\.\d+)?)px", body)
    assert match is not None, f"Property {prop!r} in px not found in rule: {body!r}"
    return float(match.group(1))


def test_editor_non_text_contrast_tokens():
    light, dark = _load_theme_tokens()
    white = _parse_hex("#ffffff")

    # Control borders against --panel and --field in light and dark modes (SC 1.4.11 >= 3.0:1).
    for mode_name, tokens in (("light", light), ("dark", dark)):
        border = _resolve_color("var(--control-border)", tokens)
        panel = _resolve_color("var(--panel)", tokens)
        field = _resolve_color("var(--field)", tokens)
        assert _contrast_ratio(border, panel) >= 3.0, f"{mode_name} --control-border vs --panel below 3.0:1"
        assert _contrast_ratio(border, field) >= 3.0, f"{mode_name} --control-border vs --field below 3.0:1"

        # Canvas active-state indicators (.editing textarea border and .port stroke) on #ffffff.
        amber = _resolve_color("var(--amber)", tokens)
        teal = _resolve_color("var(--teal)", tokens)
        assert _contrast_ratio(amber, white) >= 3.0, f"{mode_name} --amber vs #ffffff below 3.0:1"
        assert _contrast_ratio(teal, white) >= 3.0, f"{mode_name} --teal vs #ffffff below 3.0:1"


def test_interactive_controls_use_control_border_and_preserve_focus_ring():
    css = STYLE_CSS.read_text(encoding="utf-8")
    for selector in (
        "button, .file",
        "input[type=text], input[type=number], input[type=password], select, textarea",
        "input[type=color]",
        ".proof-catalog input",
    ):
        body = _extract_rule_body(css, selector)
        assert "var(--control-border)" in body, f"{selector!r} should use var(--control-border)"

    # Verify canvas active-state rules still reference --amber and --teal.
    assert "var(--amber)" in _extract_rule_body(css, ".editing textarea")
    assert "var(--teal)" in _extract_rule_body(css, ".port")

    # Preserve keyboard focus ring (WCAG 2.2 SC 1.4.11 Technique G195).
    focus_body = _extract_rule_body(css, ":focus-visible")
    assert "outline:" in focus_body and "none" not in focus_body


def test_share_page_contrast():
    btn_body = _extract_rule_body(_PAGE_CSS, "button")
    btn_hover_body = _extract_rule_body(_PAGE_CSS, "button:hover")
    body_rule = _extract_rule_body(_PAGE_CSS, "body")
    sub_rule = _extract_rule_body(_PAGE_CSS, ".sub")

    border_match = re.search(r"border\s*:\s*1px\s+solid\s+(#[0-9a-fA-F]{3,6})", btn_body)
    bg_match = re.search(r"background\s*:\s*(#[0-9a-fA-F]{3,6})", btn_body)
    hover_bg_match = re.search(r"background\s*:\s*(#[0-9a-fA-F]{3,6})", btn_hover_body)
    page_bg_match = re.search(r"background\s*:\s*(#[0-9a-fA-F]{3,6})", body_rule)
    sub_color_match = re.search(r"color\s*:\s*(#[0-9a-fA-F]{3,6})", sub_rule)

    assert border_match and bg_match and hover_bg_match and page_bg_match and sub_color_match

    btn_border = _parse_hex(border_match.group(1))
    btn_bg = _parse_hex(bg_match.group(1))
    btn_hover_bg = _parse_hex(hover_bg_match.group(1))
    page_bg = _parse_hex(page_bg_match.group(1))
    sub_color = _parse_hex(sub_color_match.group(1))

    assert _contrast_ratio(btn_border, btn_bg) >= 3.0, "Share button border vs background below 3.0:1"
    assert _contrast_ratio(btn_border, btn_hover_bg) >= 3.0, "Share button border vs hover background below 3.0:1"
    assert _contrast_ratio(sub_color, page_bg) >= 4.5, "Share .sub text vs body background below 4.5:1"


@pytest.mark.parametrize(
    ("selector", "props"),
    [
        (".swatches button", ("width", "min-height")),
        (".layer .layer-act", ("min-width", "min-height")),
        (".check", ("min-height",)),
        (".inline-help summary", ("min-height",)),
    ],
)
def test_css_pointer_target_minimum_size(selector: str, props: tuple[str, ...]):
    css = STYLE_CSS.read_text(encoding="utf-8")
    body = _extract_rule_body(css, selector)
    for prop in props:
        assert _parse_px(body, prop) >= 24.0, f"{selector} {prop} must be >= 24px"
