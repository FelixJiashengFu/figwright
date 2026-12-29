"""Text and controls stay readable on every backdrop, also where a panel floats over a figure."""

from __future__ import annotations

import re

import pytest

from test_accessibility import (
    DOCC_TOKENS_CSS,
    STYLE_CSS,
    WEB_DIR,
    _extract_root_vars,
    _extract_rule_body,
    _relative_luminance,
    _resolve_color,
    _strip_comments,
)

BACKDROPS_CSS = (WEB_DIR / "backdrops.css").read_text(encoding="utf-8")
WORKBENCH_CSS = (WEB_DIR / "workbench.css").read_text(encoding="utf-8")
INSPECTOR_CSS = (WEB_DIR / "inspector.css").read_text(encoding="utf-8")
ILLUSTRATIONS_CSS = (WEB_DIR / "illustrations.css").read_text(encoding="utf-8")
RULERS_JS = (WEB_DIR / "rulers.js").read_text(encoding="utf-8")
THEME_BOOT = (WEB_DIR / "theme-boot.js").read_text(encoding="utf-8")
FIVE = {"--bd-top", "--bd-mid", "--bd-low", "--glow", "--accent"}
RULE = re.compile(r'\[data-(dark|light)="([a-z]+)"\]\s*\{([^}]*)\}')
BACKDROPS = {
    (scheme, name): dict(re.findall(r"(--[a-z-]+):\s*(#[0-9a-f]{6});", body))
    for scheme, name, body in RULE.findall(_strip_comments(BACKDROPS_CSS))
    if "--bd-top" in body
}

# (text, the fill it sits on, the least contrast)
PAIRS = [
    *[(ink, fill, 4.5) for ink in ("--ink", "--ink-soft") for fill in ("--panel", "--popup", "--field", "--hover")],
    ("--ink", "--accent-soft", 4.5),
    ("--accent", "--panel", 4.5),
    ("--accent", "--field", 4.5),
    ("--accent", "--accent-soft", 4.5),
    ("--on-primary", "--primary", 4.5),
    ("--on-primary", "--primary-hover", 4.5),
    ("--warning", "--warning-fill", 4.5),
    ("--danger", "--panel", 4.5),
    ("--danger", "--popup", 4.5),
    ("--proof", "--proof-soft", 4.5),
    ("--ok", "--panel", 4.5),
    ("--control-border", "--panel", 3.0),
    ("--control-border", "--field", 3.0),
]


def _tokens(scheme: str, name: str) -> dict[str, str]:
    tokens: dict[str, str] = {}
    for css in (DOCC_TOKENS_CSS, STYLE_CSS):
        light, dark = _extract_root_vars(css.read_text(encoding="utf-8"))
        tokens.update(light)
        if scheme == "dark":
            tokens.update(dark)
    return {**tokens, **BACKDROPS[scheme, name]}


def _contrast(a: tuple, b: tuple) -> float:
    hi, lo = sorted((_relative_luminance(a), _relative_luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_the_page_and_the_script_know_the_same_backdrops():
    assert len(BACKDROPS) == 14
    for (scheme, name), colours in BACKDROPS.items():
        assert set(colours) == FIVE, (scheme, name)
        assert re.search(rf"\b{scheme}\b[^\]]*'{name}'", THEME_BOOT), (scheme, name)


@pytest.mark.parametrize(("scheme", "name"), sorted(BACKDROPS))
def test_every_backdrop_keeps_text_readable(scheme: str, name: str):
    tokens = _tokens(scheme, name)
    weak = [
        f"{ink} on {fill}: {ratio:.2f}"
        for ink, fill, least in PAIRS
        if (ratio := _contrast(_resolve_color(f"var({ink})", tokens), _resolve_color(f"var({fill})", tokens))) < least
    ]
    assert not weak


@pytest.mark.parametrize(("scheme", "name"), sorted(BACKDROPS))
def test_glass_over_a_figure_keeps_text_readable(scheme: str, name: str):
    """The worst case: a white figure under a dark panel, or a near-black one under a light panel."""
    tokens = _tokens(scheme, name)
    glass = float(tokens["--glass"].rstrip("%")) / 100
    figure = (255, 255, 255) if scheme == "dark" else (13, 27, 42)
    panel = _resolve_color("var(--panel)", tokens)
    seen = tuple(p * glass + f * (1 - glass) for p, f in zip(panel, figure, strict=True))
    checks = [
        ("--ink", 4.5),
        ("--ink-soft", 4.5),
        ("--accent", 4.5),
        ("--control-border", 3.0),
    ]
    weak = [
        f"{tok}: {ratio:.2f} (< {least})"
        for tok, least in checks
        if (ratio := _contrast(_resolve_color(f"var({tok})", tokens), seen)) < least
    ]
    assert not weak


def _ruler_spec() -> tuple[float, str]:
    ruler_body = _extract_rule_body(WORKBENCH_CSS, ".ruler")
    bg_match = re.search(
        r"color-mix\(\s*in\s+srgb\s*,\s*var\(--ruler-sheet\)\s+(\d+(?:\.\d+)?)%\s*,\s*transparent\s*\)",
        ruler_body,
    )
    assert bg_match is not None, f"Unexpected .ruler background: {ruler_body!r}"
    ink_match = re.search(r"g\.strokeStyle\s*=\s*g\.fillStyle\s*=\s*pick\(\s*['\"](--[a-z-]+)['\"]\s*\)", RULERS_JS)
    assert ink_match is not None, "Could not locate ruler tick/label ink token in rulers.js"
    return float(bg_match.group(1)) / 100, ink_match.group(1)


@pytest.mark.parametrize(("scheme", "name"), sorted(BACKDROPS))
def test_ruler_over_a_figure_keeps_labels_readable(scheme: str, name: str):
    """10px ruler tick labels must stay at least 4.5:1 over composited ruler strips on all backdrops."""
    tokens = _tokens(scheme, name)
    opacity, ink_token = _ruler_spec()
    figure = (255, 255, 255) if scheme == "dark" else (13, 27, 42)
    sheet = _resolve_color("var(--ruler-sheet)", tokens)
    seen = tuple(s * opacity + f * (1 - opacity) for s, f in zip(sheet, figure, strict=True))
    ink = _resolve_color(f"var({ink_token})", tokens)
    ratio = _contrast(ink, seen)
    assert ratio >= 4.5, f"{scheme}/{name} ruler {ink_token} over {opacity:.0%} --ruler-sheet: {ratio:.2f}"


def test_interactive_controls_and_swatches_use_full_control_border():
    style_css = STYLE_CSS.read_text(encoding="utf-8")
    targets = [
        (WORKBENCH_CSS, ".bar-actions .palette-button"),
        (WORKBENCH_CSS, ".panel-tabs"),
        (style_css, "input[type=range]::-webkit-slider-runnable-track"),
        (style_css, "input[type=range]::-moz-range-track"),
        (style_css, ".file-actions .file"),
        (style_css, ".prop .seg"),
        (style_css, ".swatches button"),
        (style_css, ".opts button"),
        (style_css, ".style-option"),
        (INSPECTOR_CSS, ".color-chip"),
        (ILLUSTRATIONS_CSS, ".ill-tile"),
    ]
    for css_text, selector in targets:
        body = _extract_rule_body(css_text, selector)
        assert "var(--control-border)" in body, f"{selector!r} should use var(--control-border)"
        assert "var(--line)" not in body, f"{selector!r} should not use decorative var(--line)"
        assert "color-mix(in srgb, var(--control-border)" not in body, (
            f"{selector!r} should not dilute var(--control-border)"
        )

