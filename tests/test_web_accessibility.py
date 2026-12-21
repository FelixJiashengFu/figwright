"""Regression checks for keyboard accessibility and native modal dialog markup."""

from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "src" / "figwright" / "web"


def test_native_modal_dialog_shell_and_focusable_selectors():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    dom_js = (WEB / "core" / "dom.js").read_text(encoding="utf-8")
    css = (WEB / "style.css").read_text(encoding="utf-8")

    assert '<dialog class="dialog" id="dialog"' in html
    assert 'id="overlay"' not in html
    assert "box.showModal()" in dom_js
    assert "summary" in dom_js and '[tabindex]:not([tabindex="-1"])' in dom_js
    assert ".dialog::backdrop" in css
    assert ".dialog:has(.proof-body)" in css


def test_structured_region_and_connect_controls_present_in_html():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    for control_id in (
        "redraw-x",
        "redraw-y",
        "redraw-w",
        "redraw-h",
        "redraw-full",
        "redraw-center",
        "redraw-clear",
        "connect-from",
        "connect-to",
        "connect-from-side",
        "connect-to-side",
        "connect-go",
    ):
        assert f'id="{control_id}"' in html, f"missing #{control_id}"
    assert 'id="lab-view" class="lab-view" tabindex="0"' in html


def test_layers_use_semantic_buttons_not_clickable_divs():
    panels_js = (WEB / "panels.js").read_text(encoding="utf-8")
    assert "el('div', { class: `layer" not in panels_js
    assert "el('li', { class: `layer" in panels_js
    assert "class: 'layer-select'" in panels_js
    assert "'aria-pressed': String(selected)" in panels_js
    assert "e.key === 'ArrowDown'" in panels_js
    assert "e.key === 'ArrowUp'" in panels_js


def test_i18n_zh_and_en_have_matching_keys():
    i18n_js = (WEB / "i18n.js").read_text(encoding="utf-8")
    zh_block = i18n_js.split("zh: {", 1)[1].split("  },\n  en: {", 1)[0]
    en_block = i18n_js.split("  en: {", 1)[1].split("  },\n};", 1)[0]
    zh_keys = set(re.findall(r"'([^']+)'\s*:", zh_block))
    en_keys = set(re.findall(r"'([^']+)'\s*:", en_block))
    assert zh_keys == en_keys, f"Mismatch: zh-only={zh_keys - en_keys}, en-only={en_keys - zh_keys}"
