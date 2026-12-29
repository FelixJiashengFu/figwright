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
    "appearance.singleKeyShortcuts",
    "appearance.singleKeyShortcuts.on",
    "appearance.singleKeyShortcuts.off",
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


def test_palette_input_has_visible_inset_focus_indicator():
    css = (WEB / "workbench.css").read_text(encoding="utf-8")
    base_match = re.search(r"\.dialog\.palette\s+#palette-input\s*\{([^}]*)\}", css)
    assert base_match, ".dialog.palette #palette-input rule missing"
    assert "outline: none" not in base_match.group(1)

    focus_match = re.search(
        r"\.dialog\.palette\s+#palette-input:focus,\s*\.dialog\.palette\s+#palette-input:focus-visible\s*\{([^}]*)\}",
        css,
    )
    assert focus_match, "#palette-input :focus / :focus-visible rule missing"
    focus_body = focus_match.group(1)
    assert "outline: 2px solid var(--accent)" in focus_body
    assert "outline-offset: -2px" in focus_body
    assert "border-bottom-color: var(--accent)" in focus_body


def test_shortcut_sheet_lists_ctrl_slash():
    shell_js = (WEB / "shell.js").read_text(encoding="utf-8")
    assert "['Ctrl /', 'keys.sheet']" in shell_js


def _run_node(script: str) -> dict:
    proc = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True, encoding="utf-8", check=False)
    assert proc.returncode == 0, f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout)


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_single_key_shortcuts_focus_scope_and_toggle():
    dom_shim = (Path(__file__).resolve().parent / "web" / "dom-shim.mjs").as_uri()
    script = f"""
import {{ event, openPage }} from {json.dumps(dom_shim)};
import {{ setupKeys }} from {json.dumps((WEB / "canvas-keys.js").as_uri())};
import {{ setupPalette }} from {json.dumps((WEB / "palette.js").as_uri())};
import {{ SINGLE_KEY_SHORTCUTS_KEY, setSingleKeyShortcuts, singleKeyShortcutsEnabled }} from {json.dumps((WEB / "appearance.js").as_uri())};
import {{ state }} from {json.dumps((WEB / "core" / "state.js").as_uri())};

const store = new Map();
globalThis.localStorage = {{
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: (k) => store.delete(k),
}};

globalThis.requestAnimationFrame = () => 0;

const page = openPage(
  'button#open-palette', 'button#side-btn', 'div#canvas-wrap', 'div#draw-frame', 'input#show-rulers',
);
document.closest = () => null;
const origQS = document.querySelector.bind(document);
document.querySelector = (s) => (s.includes(':popover-open') ? (page.dialog.open ? page.dialog : null) : origQS(s));
document.body.dataset.tab = 'draw';
const tools = [];
let undos = 0;
const ed = {{
  wrap: page['canvas-wrap'],
  drag: false,
  selection: new Set(),
  scene: {{ nodes: [] }},
  setTool: (t) => tools.push(t),
  undo: () => {{ undos += 1; }},
  fit: () => {{}},
  render: () => {{}},
}};
state.editor = ed;
setupKeys(ed);
setupPalette(() => {{}});

// Outside #canvas-wrap: v/c/t/n and Shift+R must not fire.
page['side-btn'].focus();
for (const k of ['v', 'c', 't', 'n']) {{
  document.dispatchEvent(event('keydown', {{ key: k }}));
}}
const shiftROutside = event('keydown', {{ key: 'R', shiftKey: true }});
window.dispatchEvent(shiftROutside);
const toolsOutside = [...tools];
const rulersOutside = shiftROutside.defaultPrevented;

// Inside #canvas-wrap with toggle enabled: v/c/t/n and Shift+R fire.
page['canvas-wrap'].focus();
for (const k of ['v', 'c', 't', 'n']) {{
  document.dispatchEvent(event('keydown', {{ key: k }}));
}}
const shiftRInside = event('keydown', {{ key: 'R', shiftKey: true }});
window.dispatchEvent(shiftRInside);
const toolsInside = [...tools];
const rulersInside = shiftRInside.defaultPrevented;

// Disable single-key shortcuts: v/c/t/n, Shift+R, and bare ? are suppressed,
// while Ctrl+/ and Ctrl+Z still work.
setSingleKeyShortcuts(false);
const storedAfterDisable = store.get(SINGLE_KEY_SHORTCUTS_KEY);
const enabledAfterDisable = singleKeyShortcutsEnabled();
tools.length = 0;
for (const k of ['v', 'c', 't', 'n']) {{
  document.dispatchEvent(event('keydown', {{ key: k }}));
}}
const shiftRDisabled = event('keydown', {{ key: 'R', shiftKey: true }});
window.dispatchEvent(shiftRDisabled);
const bareQuestionDisabled = event('keydown', {{ key: '?' }});
window.dispatchEvent(bareQuestionDisabled);
const dialogOpenAfterBareQuestion = Boolean(page.dialog.open);

const ctrlSlash = event('keydown', {{ key: '/', ctrlKey: true }});
window.dispatchEvent(ctrlSlash);
const dialogOpenAfterCtrlSlash = Boolean(page.dialog.open);

page.dialog.open = false;
document.dispatchEvent(event('keydown', {{ key: 'z', ctrlKey: true }}));

console.log(JSON.stringify({{
  toolsOutside,
  rulersOutside,
  toolsInside,
  rulersInside,
  storedAfterDisable,
  enabledAfterDisable,
  toolsDisabled: tools,
  rulersDisabled: shiftRDisabled.defaultPrevented,
  bareQuestionDisabled: bareQuestionDisabled.defaultPrevented,
  dialogOpenAfterBareQuestion,
  ctrlSlashPrevented: ctrlSlash.defaultPrevented,
  dialogOpenAfterCtrlSlash,
  undos,
}}));
"""
    res = _run_node(script)
    assert res["toolsOutside"] == []
    assert res["rulersOutside"] is False
    assert res["toolsInside"] == ["select", "connect", "text", "note"]
    assert res["rulersInside"] is True
    assert res["storedAfterDisable"] == "off"
    assert res["enabledAfterDisable"] is False
    assert res["toolsDisabled"] == []
    assert res["rulersDisabled"] is False
    assert res["bareQuestionDisabled"] is False
    assert res["dialogOpenAfterBareQuestion"] is False
    assert res["ctrlSlashPrevented"] is True
    assert res["dialogOpenAfterCtrlSlash"] is True
    assert res["undos"] == 1


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_appearance_popover_focus_order_and_toggle_checkbox():
    dom_shim = (Path(__file__).resolve().parent / "web" / "dom-shim.mjs").as_uri()
    script = f"""
import {{ FakeElement, event, openPage }} from {json.dumps(dom_shim)};
import {{ SINGLE_KEY_SHORTCUTS_KEY, setupAppearance, singleKeyShortcutsEnabled }} from {json.dumps((WEB / "appearance.js").as_uri())};

Object.defineProperty(FakeElement.prototype, 'lastChild', {{
  get() {{ return this.childNodes.at(-1) || (this._tail ||= new FakeElement('span')); }},
}});

const store = new Map();
globalThis.localStorage = {{
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
}};
globalThis.ResizeObserver = class {{ observe() {{}} }};
globalThis.MutationObserver = class {{ observe() {{}} }};
globalThis.fwAppearance = {{
  MODES: ['system', 'light', 'dark'],
  BACKDROPS: {{ dark: ['space'], light: ['lab'] }},
  get: () => 'dark',
  set: () => 'dark',
  scheme: () => 'dark',
  backdrop: () => 'space',
  setBackdrop: () => {{}},
  solid: () => false,
  setSolid: () => {{}},
}};

const page = openPage('button#appearance', 'div#appearance-pop');
setupAppearance();

const checkbox = document.getElementById('appearance-single-keys');
const initialChecked = checkbox.checked;
checkbox.checked = false;
checkbox.dispatchEvent(new Event('change'));
const afterUncheck = {{ enabled: singleKeyShortcutsEnabled(), stored: store.get(SINGLE_KEY_SHORTCUTS_KEY) }};

page.appearance.focus();
page['appearance-pop'].dispatchEvent(event('toggle', {{ newState: 'open' }}));
const focusedOnOpen = document.activeElement?.dataset?.mode || null;

page['appearance-pop'].dispatchEvent(event('toggle', {{ newState: 'closed' }}));
const focusedOnClose = document.activeElement?.id || null;

console.log(JSON.stringify({{ initialChecked, afterUncheck, focusedOnOpen, focusedOnClose }}));
"""
    res = _run_node(script)
    assert res["initialChecked"] is True
    assert res["afterUncheck"] == {"enabled": False, "stored": "off"}
    assert res["focusedOnOpen"] == "dark"
    assert res["focusedOnClose"] == "appearance"


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_toolbar_aria_orientation_and_roving_tabindex():
    dom_shim = (Path(__file__).resolve().parent / "web" / "dom-shim.mjs").as_uri()
    script = f"""
import {{ FakeElement, event, openPage }} from {json.dumps(dom_shim)};
import {{ setupToolbar }} from {json.dumps((WEB / "panes.js").as_uri())};

const page = openPage('div#toolbar');
const media = Object.assign(new EventTarget(), {{ matches: false }});
globalThis.matchMedia = () => media;

const b1 = new FakeElement('button'); b1.id = 't-select'; b1.classList.add('on');
const b2 = new FakeElement('button'); b2.id = 't-connect';
const s1 = new FakeElement('select'); s1.id = 'add-shape';
const b3 = new FakeElement('button'); b3.id = 'undo'; b3.disabled = true;
const b4 = new FakeElement('button'); b4.id = 'tidy';
page.toolbar.append(b1, b2, s1, b3, b4);

setupToolbar();
const orientationWide = page.toolbar.getAttribute('aria-orientation');
const initialTabIndexes = [b1.tabIndex, b2.tabIndex, s1.tabIndex, b3.tabIndex, b4.tabIndex];

b1.focus();
page.toolbar.dispatchEvent(event('keydown', {{ key: 'ArrowDown' }}));
const afterDown1 = document.activeElement.id;
page.toolbar.dispatchEvent(event('keydown', {{ key: 'ArrowDown' }}));
const afterDown2 = document.activeElement.id;

// Alt+ArrowDown on <select> must not be intercepted.
const altDown = event('keydown', {{ key: 'ArrowDown', altKey: true }});
page.toolbar.dispatchEvent(altDown);
const altDownPrevented = altDown.defaultPrevented;

// ArrowDown skips disabled #undo and moves to #tidy.
page.toolbar.dispatchEvent(event('keydown', {{ key: 'ArrowDown' }}));
const afterSkipDisabled = document.activeElement.id;

// Switch to narrow viewport: aria-orientation becomes horizontal and ArrowLeft/ArrowRight work.
media.matches = true;
media.dispatchEvent(new Event('change'));
const orientationNarrow = page.toolbar.getAttribute('aria-orientation');
page.toolbar.dispatchEvent(event('keydown', {{ key: 'ArrowRight' }}));
const afterRightWrap = document.activeElement.id;
page.toolbar.dispatchEvent(event('keydown', {{ key: 'End' }}));
const afterEnd = document.activeElement.id;
page.toolbar.dispatchEvent(event('keydown', {{ key: 'Home' }}));
const afterHome = document.activeElement.id;

console.log(JSON.stringify({{
  orientationWide,
  initialTabIndexes,
  afterDown1,
  afterDown2,
  altDownPrevented,
  afterSkipDisabled,
  orientationNarrow,
  afterRightWrap,
  afterEnd,
  afterHome,
}}));
"""
    res = _run_node(script)
    assert res["orientationWide"] == "vertical"
    assert res["initialTabIndexes"] == [0, -1, -1, -1, -1]
    assert res["afterDown1"] == "t-connect"
    assert res["afterDown2"] == "add-shape"
    assert res["altDownPrevented"] is False
    assert res["afterSkipDisabled"] == "tidy"
    assert res["orientationNarrow"] == "horizontal"
    assert res["afterRightWrap"] == "t-select"
    assert res["afterEnd"] == "tidy"
    assert res["afterHome"] == "t-select"

