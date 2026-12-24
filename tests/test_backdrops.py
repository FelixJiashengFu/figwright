"""Text and controls stay readable on every backdrop, also where a panel floats over a figure."""

from __future__ import annotations

import re

import pytest

from test_accessibility import (
    DOCC_TOKENS_CSS,
    STYLE_CSS,
    WEB_DIR,
    _extract_root_vars,
    _relative_luminance,
    _resolve_color,
    _strip_comments,
)

BACKDROPS_CSS = (WEB_DIR / "backdrops.css").read_text(encoding="utf-8")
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
    weak = [f"{ink}: {ratio:.2f}" for ink in ("--ink", "--ink-soft", "--accent") if (ratio := _contrast(_resolve_color(f"var({ink})", tokens), seen)) < 4.5]
    assert not weak
