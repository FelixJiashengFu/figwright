"""Regression tests for accessible form labels, icon buttons, and toggles across the web UI."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "src" / "figwright" / "web"
NODE = shutil.which("node")

REQUIRED_I18N_KEYS = [
    "field.inlineText",
    "align.left",
    "align.center",
    "align.right",
    "valign.top",
    "valign.middle",
    "valign.bottom",
    "prop.bold",
    "prop.italic",
    "prop.rotateReset",
    "prop.x",
    "prop.y",
    "prop.w",
    "prop.h",
    "prop.fromSide",
    "prop.toSide",
    "prop.canvasWidth",
    "prop.canvasHeight",
    "color.swatch",
    "color.none",
    "layer.visible",
    "layer.lock",
    "role.provider",
    "role.model",
    "provider.keyFor",
    "provider.urlFor",
]


def test_inline_canvas_editor_has_localized_label():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    match = re.search(r'<div id="editing"[^>]*>(.*?)</div>', html)
    assert match, "#editing container missing in index.html"
    inner = match.group(1)
    assert 'data-i-label="field.inlineText"' in inner
    assert 'aria-label="' in inner


def test_shared_helpers_exported_and_ids_preserved():
    dom_js = (WEB / "core" / "dom.js").read_text(encoding="utf-8")
    for fn in ("uid", "labeledField", "fieldGroup", "iconButton", "toggleButton"):
        assert f"export function {fn}(" in dom_js
    assert "heading.id = 'dialog-heading'" in dom_js

    imagelab_js = (WEB / "imagelab.js").read_text(encoding="utf-8")
    assert "id = `lab-${c.id}`" in imagelab_js
    assert "id: 'lab-format'" in imagelab_js
    assert "id: 'lab-cvd'" in imagelab_js
    assert "labeledField(" in imagelab_js

    settings_js = (WEB / "settings.js").read_text(encoding="utf-8")
    assert "list: `models-${role}`" in settings_js
    assert "id: `models-${role}`" in settings_js
    assert "fieldGroup(" in settings_js
    assert "labeledField(" in settings_js

    panels_js = (WEB / "panels.js").read_text(encoding="utf-8")
    for helper in ("labeledField", "fieldGroup", "iconButton", "toggleButton"):
        assert helper in panels_js


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_i18n_accessibility_keys_defined_in_zh_and_en():
    script = f"""
import {{ STRINGS }} from {json.dumps((WEB / "i18n.js").as_uri())};
const keys = {json.dumps(REQUIRED_I18N_KEYS)};
const missing = [];
for (const lang of ['zh', 'en']) {{
  for (const k of keys) {{
    if (!STRINGS[lang]?.[k]) missing.push(`${{lang}}:${{k}}`);
  }}
}}
console.log(JSON.stringify({{ missing }}));
"""
    proc = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
    data = json.loads(proc.stdout)
    assert data["missing"] == []
