/* Regression tests for Editor partitioned SVG layers, incremental DOM patching,
 * indexed pick()/overlay(), rAF coalescing, and dirty-scoped panel updates.
 *
 * Runs directly under Node.js with a minimal SVG/HTML DOM shim so it executes
 * fast in CI without browser dependencies.
 */

import assert from 'node:assert/strict';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

/* ----------------------------------------------------- minimal DOM harness */
class ClassList {
  constructor(el) { this.el = el; this.set = new Set(); }
  _syncFromAttr(val) {
    this.set = new Set(String(val || '').split(/\s+/).filter(Boolean));
  }
  _syncToAttr() {
    this.el._attrs.set('class', [...this.set].join(' '));
  }
  add(...cls) { for (const c of cls) if (c) this.set.add(c); this._syncToAttr(); }
  remove(...cls) { for (const c of cls) this.set.delete(c); this._syncToAttr(); }
  toggle(c, force) {
    const on = force === undefined ? !this.set.has(c) : Boolean(force);
    if (on) this.set.add(c); else this.set.delete(c);
    this._syncToAttr();
    return on;
  }
  contains(c) { return this.set.has(c); }
}

function parseMarkupToNodes(markup, doc) {
  // Minimal XML/SVG fragment parser sufficient for SVG elements emitted by scene.js / editor.js.
  const root = new MockElement('root', doc);
  const stack = [root];
  const tagRe = /<(\/?)([a-zA-Z0-9:_-]+)([^>]*?)(\/?)>|([^<]+)/g;
  const attrRe = /([a-zA-Z0-9:_-]+)\s*=\s*"([^"]*)"/g;
  let m;
  while ((m = tagRe.exec(markup)) !== null) {
    if (m[5] !== undefined) {
      stack[stack.length - 1]._text += m[5];
      continue;
    }
    const [, closing, tag, attrStr, selfClosing] = m;
    if (closing) {
      if (stack.length > 1) stack.pop();
      continue;
    }
    const el = new MockElement(tag, doc);
    let am;
    attrRe.lastIndex = 0;
    while ((am = attrRe.exec(attrStr)) !== null) {
      const val = am[2]
        .replace(/&quot;/g, '"')
        .replace(/&lt;/g, '<')
        .replace(/&gt;/g, '>')
        .replace(/&amp;/g, '&');
      el.setAttribute(am[1], val);
    }
    stack[stack.length - 1].append(el);
    if (!selfClosing) stack.push(el);
  }
  return root.children;
}

class MockElement {
  constructor(tag, doc) {
    this.tagName = tag;
    this.ownerDocument = doc;
    this.parentNode = null;
    this.children = [];
    this._attrs = new Map();
    this._listeners = new Map();
    this.style = { setProperty() {} };
    this.dataset = {};
    this.classList = new ClassList(this);
    this._text = '';
    this._innerHTML = '';
    this.value = '';
    this.defaultValue = '';
    this.checked = false;
    this.replaceChildrenCalls = 0;
  }
  get className() { return this._attrs.get('class') || ''; }
  set className(v) { this._attrs.set('class', String(v || '')); this.classList._syncFromAttr(v); }
  get textContent() { return this._text; }
  set textContent(v) { this._text = String(v ?? ''); this.children.length = 0; }
  get firstElementChild() { return this.children[0] || null; }
  get nextElementSibling() {
    if (!this.parentNode) return null;
    const i = this.parentNode.children.indexOf(this);
    return i >= 0 && i + 1 < this.parentNode.children.length ? this.parentNode.children[i + 1] : null;
  }
  get innerHTML() { return this._innerHTML; }
  set innerHTML(v) {
    this._innerHTML = String(v || '');
    for (const c of this.children) c.parentNode = null;
    this.children = [];
    if (this._innerHTML) {
      for (const child of parseMarkupToNodes(this._innerHTML, this.ownerDocument)) {
        this.append(child);
      }
    }
  }
  setAttribute(k, v) {
    const s = String(v);
    this._attrs.set(k, s);
    if (k === 'class') this.classList._syncFromAttr(s);
    if (k.startsWith('data-')) {
      const prop = k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
      this.dataset[prop] = s;
    }
    if (k === 'value') { this.value = s; this.defaultValue = s; }
    if (k === 'id') this.id = s;
  }
  getAttribute(k) { return this._attrs.has(k) ? this._attrs.get(k) : null; }
  removeAttribute(k) { this._attrs.delete(k); }
  append(...nodes) {
    for (const n of nodes) {
      if (!n || typeof n === 'string') continue;
      if (n.parentNode) n.remove();
      n.parentNode = this;
      this.children.push(n);
    }
  }
  insertBefore(node, ref) {
    if (node.parentNode) node.remove();
    node.parentNode = this;
    if (!ref) { this.children.push(node); return node; }
    const idx = this.children.indexOf(ref);
    if (idx < 0) this.children.push(node);
    else this.children.splice(idx, 0, node);
    return node;
  }
  remove() {
    if (!this.parentNode) return;
    const idx = this.parentNode.children.indexOf(this);
    if (idx >= 0) this.parentNode.children.splice(idx, 1);
    this.parentNode = null;
  }
  replaceWith(other) {
    if (!this.parentNode) return;
    const parent = this.parentNode;
    const idx = parent.children.indexOf(this);
    if (other.parentNode) other.remove();
    other.parentNode = parent;
    parent.children[idx] = other;
    this.parentNode = null;
  }
  replaceChildren(...nodes) {
    this.replaceChildrenCalls++;
    for (const c of this.children) c.parentNode = null;
    this.children = [];
    this.append(...nodes);
  }
  querySelector(sel) {
    const match = (el) => {
      if (sel.startsWith('[') && sel.endsWith(']')) {
        const inner = sel.slice(1, -1);
        const [k, v] = inner.split('=');
        return el.getAttribute(k) === v?.replace(/^"|"$/g, '');
      }
      return el.tagName === sel;
    };
    for (const c of this.children) {
      if (match(c)) return c;
      const found = c.querySelector(sel);
      if (found) return found;
    }
    return null;
  }
  querySelectorAll(sel) {
    const out = [];
    const walk = (el) => {
      for (const c of el.children) {
        if (c.tagName === sel || (sel.startsWith('.') && c.classList.contains(sel.slice(1)))) out.push(c);
        walk(c);
      }
    };
    walk(this);
    return out;
  }
  closest() { return null; }
  contains() { return false; }
  matches() { return false; }
  hidePopover() {}
  focus() {}
  select() {}
  setPointerCapture() {}
  getBoundingClientRect() { return { left: 0, top: 0, width: 1000, height: 700 }; }
  addEventListener(type, fn) {
    if (!this._listeners.has(type)) this._listeners.set(type, []);
    this._listeners.get(type).push(fn);
  }
  removeEventListener(type, fn) { this._listeners.set(type, (this._listeners.get(type) || []).filter((f) => f !== fn)); }
  dispatchEvent(ev) {
    const list = this._listeners.get(ev.type) || [];
    for (const fn of list) fn(ev);
  }
}

const byId = new Map();
const doc = {
  activeElement: null,
  createElement(tag) { return new MockElement(tag, doc); },
  createElementNS(_ns, tag) { return new MockElement(tag, doc); },
  getElementById(id) { return byId.get(id) || null; },
  querySelectorAll() { return []; },
  querySelector() { return null; },
  elementFromPoint() { return null; },
};
doc.body = new MockElement('body', doc);
doc.body.dataset.tab = 'draw';
doc.addEventListener = (type, fn) => doc.body.addEventListener(type, fn);

const requiredIds = [
  'canvas-title', 'size-label', 'zoom-label', 'sel-count', 'props', 'layers',
  'issues', 'status', 'undo', 'redo', 'zoom-in', 'zoom-out', 'zoom-fit',
  'add-shape', 'add-icon', 'toast', 'busy', 'busy-cancel', 'busy-text', 'editing',
];
for (const id of requiredIds) {
  const el = new MockElement('div', doc);
  el.id = id;
  byId.set(id, el);
}

byId.get('editing').append(doc.createElement('textarea'));

const windowListeners = new Map();
const rafQueue = new Map();
let nextRafId = 1;

globalThis.document = doc;
globalThis.window = {
  addEventListener(type, fn) {
    if (!windowListeners.has(type)) windowListeners.set(type, []);
    windowListeners.get(type).push(fn);
  },
  dispatchEvent(ev) {
    const list = windowListeners.get(ev.type) || [];
    for (const fn of list) fn(ev);
  },
};
globalThis.location = { href: 'http://127.0.0.1:8765/' };
globalThis.sessionStorage = { getItem: () => '', setItem: () => {} };
globalThis.history = { replaceState: () => {} };
globalThis.fetch = () => new Promise(() => {}); // prevent boot() from completing in test
globalThis.requestAnimationFrame = (fn) => {
  const id = nextRafId++;
  rafQueue.set(id, fn);
  return id;
};
globalThis.cancelAnimationFrame = (id) => { rafQueue.delete(id); };
// The stage has no panels over it here, so the whole wrap is free.
globalThis.getComputedStyle = () => ({ paddingLeft: '0px', paddingTop: '0px', paddingRight: '0px', paddingBottom: '0px' });
globalThis.Event = class Event { constructor(type) { this.type = type; } };
globalThis.CustomEvent = class CustomEvent { constructor(type, opts) { this.type = type; this.detail = opts?.detail; } };

function flushRaf() {
  const entries = [...rafQueue.entries()];
  rafQueue.clear();
  for (const [, fn] of entries) fn();
}

const here = dirname(fileURLToPath(import.meta.url));
const webDir = join(here, '..', '..', 'src', 'figwright', 'web');
const { state } = await import(pathToFileURL(join(webDir, 'core', 'state.js')).href);
const { Editor } = await import(pathToFileURL(join(webDir, 'editor.js')).href);

state.meta = {
  default_theme: 'default',
  node_types: ['rect', 'ellipse', 'diamond', 'image', 'note'],
  edge_heads: ['arrow', 'inhibit', 'circle', 'both', 'none'],
  edge_routings: ['straight', 'elbow', 'curve'],
};
state.config = {};
state.icons = { icons: {}, meta: {}, categories: {} };

const host = new MockElement('div', doc);
const wrap = new MockElement('div', doc);
const ed = new Editor(host, wrap);
state.editor = ed;

// 1. Verify partitioned persistent SVG layers
assert.equal(ed.svg.children.length, 5, 'svg must have 5 persistent layer children');
assert.deepEqual(
  ed.svg.children.map((c) => c.getAttribute('data-layer')),
  ['defs', 'background', 'nodes', 'edges', 'overlay'],
);

// Regression guard: setting ed.svg.innerHTML must throw!
let svgInnerHtmlSets = 0;
Object.defineProperty(ed.svg, 'innerHTML', {
  get() { return ''; },
  set() {
    svgInnerHtmlSets++;
    throw new Error('Regression: Editor.render() replaced this.svg.innerHTML');
  },
});

const IMG_HREF_1 = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';
const IMG_HREF_2 = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';

function makeTestScene(theme = 'default') {
  return {
    version: 1,
    kind: 'illustration',
    title: 'Test Scene',
    width: 960,
    height: 600,
    background: '#ffffff',
    style: { theme, fontFamily: 'Arial, sans-serif', fontSize: 16, strokeWidth: 2, palette: ['#2f6fd0'], soft: ['#dbe9f8'] },
    nodes: [
      { id: 'n1', type: 'rect', x: 50, y: 50, w: 120, h: 60, text: 'Box 1' },
      { id: 'n2', type: 'rect', x: 300, y: 50, w: 120, h: 60, text: 'Box 2' },
      { id: 'n3', type: 'rect', x: 550, y: 50, w: 120, h: 60, text: 'Box 3' },
      { id: 'img1', type: 'image', x: 50, y: 200, w: 180, h: 120, href: IMG_HREF_1 },
      { id: 'img2', type: 'image', x: 300, y: 200, w: 180, h: 120, href: IMG_HREF_2 },
    ],
    edges: [
      { id: 'e1', from: 'n1', to: 'n2', routing: 'straight', head: 'arrow' },
      { id: 'e2', from: 'n2', to: 'n3', routing: 'straight', head: 'arrow' },
    ],
    meta: {},
  };
}

function assertSynchronized(label) {
  const sc = ed.scene;
  assert.equal(Object.keys(ed.nodeById).length, sc.nodes.length, `${label}: nodeById count`);
  for (const n of sc.nodes) assert.equal(ed.nodeById[n.id], n, `${label}: nodeById[${n.id}]`);
  assert.equal(ed.nodeEls.size, sc.nodes.filter((n) => !n.hidden).length, `${label}: nodeEls size`);
  assert.deepEqual(
    ed.nodesLayer.children.map((el) => el.getAttribute('data-id')),
    sc.nodes.filter((n) => !n.hidden).map((n) => n.id),
    `${label}: nodesLayer z-order`,
  );
  assert.equal(ed.edgeEls.size, sc.edges.length, `${label}: edgeEls size`);
  for (const e of sc.edges) {
    assert.ok(ed.edgesByNode.get(e.from)?.has(e), `${label}: edgesByNode[${e.from}] has ${e.id}`);
    assert.ok(ed.edgesByNode.get(e.to)?.has(e), `${label}: edgesByNode[${e.to}] has ${e.id}`);
  }
  const layersBox = byId.get('layers');
  const layerList = layersBox.children[0];
  const layerRows = layerList?.tag === 'ul' || layerList?.tagName?.toLowerCase() === 'ul' ? layerList.children : layersBox.children;
  assert.equal(layerRows.length, sc.nodes.length + sc.edges.length, `${label}: layers row count`);
}

ed.load(makeTestScene(), { silent: true });
assertSynchronized('initial load');

const layersBox = byId.get('layers');
const propsBox = byId.get('props');

// Capture initial DOM element references
const img1ElBefore = ed.nodeEls.get('img1').querySelector('image');
const img2ElBefore = ed.nodeEls.get('img2').querySelector('image');
const n3ElBefore = ed.nodeEls.get('n3');
const e2ElBefore = ed.edgeEls.get('e2');
assert.ok(img1ElBefore && img2ElBefore, 'image elements must exist');

// Helper to convert scene coordinates to client coordinates
const toClient = (sx, sy) => [ed.pan.x + sx * ed.zoom, ed.pan.y + sy * ed.zoom];

// 2. Test MOVE drag (n1 -> connected only to e1; n3, img1, img2, e2 untouched)
ed.select('n1');
const layersCallsBeforeDrag = layersBox.replaceChildrenCalls;
const propsCallsBeforeDrag = propsBox.replaceChildrenCalls;
const [startX, startY] = toClient(100, 80);
wrap.dispatchEvent({ type: 'pointerdown', isPrimary: true, button: 0, pointerId: 1, clientX: startX, clientY: startY, target: wrap, preventDefault() {} });
const [moveX1, moveY1] = toClient(120, 90);
const [moveX2, moveY2] = toClient(140, 100);
// Dispatch two pointermoves in the same frame -> must coalesce into 1 rAF
window.dispatchEvent({ type: 'pointermove', pointerId: 1, clientX: moveX1, clientY: moveY1 });
window.dispatchEvent({ type: 'pointermove', pointerId: 1, clientX: moveX2, clientY: moveY2 });
assert.equal(rafQueue.size, 1, 'multiple pointermove events must coalesce into 1 rAF');
flushRaf();
wrap.dispatchEvent({ type: 'pointerup', pointerId: 1, clientX: moveX2, clientY: moveY2 });

assert.equal(svgInnerHtmlSets, 0, 'svg.innerHTML must never be set');
assert.equal(layersBox.replaceChildrenCalls, layersCallsBeforeDrag, 'drawLayers must not call replaceChildren during move drag');
assert.equal(propsBox.replaceChildrenCalls, propsCallsBeforeDrag, 'drawProps must not call replaceChildren during move drag');
assert.equal(ed.nodeEls.get('n3'), n3ElBefore, 'unmoved node n3 must retain DOM identity');
assert.equal(ed.edgeEls.get('e2'), e2ElBefore, 'non-incident edge e2 must retain DOM identity');
assert.equal(ed.nodeEls.get('img1').querySelector('image'), img1ElBefore, 'img1 must retain DOM identity');
assert.equal(ed.nodeEls.get('img2').querySelector('image'), img2ElBefore, 'img2 must retain DOM identity');
assert.equal(ed._propInputs.x.value, String(ed.nodeById.n1.x), 'props x input updated in place');

// 3. Test MOVING an <image> node itself preserves <image> DOM identity
ed.select('img1');
const layersBeforeImgDrag = layersBox.replaceChildrenCalls;
const [ix0, iy0] = toClient(100, 250);
const [ix1, iy1] = toClient(130, 270);
wrap.dispatchEvent({ type: 'pointerdown', isPrimary: true, button: 0, pointerId: 2, clientX: ix0, clientY: iy0, target: wrap, preventDefault() {} });
window.dispatchEvent({ type: 'pointermove', pointerId: 2, clientX: ix1, clientY: iy1 });
flushRaf();
wrap.dispatchEvent({ type: 'pointerup', pointerId: 2, clientX: ix1, clientY: iy1 });
assert.equal(ed.nodeEls.get('img1').querySelector('image'), img1ElBefore, 'moved image node must retain <image> DOM identity');
assert.equal(layersBox.replaceChildrenCalls, layersBeforeImgDrag, 'drawLayers not rebuilt when moving image');

// 4. Test RESIZE and ROTATE drags
ed.select('n1');
const layersBeforeResize = layersBox.replaceChildrenCalls;
const propsBeforeResize = propsBox.replaceChildrenCalls;
const handleTarget = { dataset: { handle: 'se' }, closest: () => null };
const [rx0, ry0] = toClient(ed.nodeById.n1.x + ed.nodeById.n1.w, ed.nodeById.n1.y + ed.nodeById.n1.h);
const [rx1, ry1] = toClient(ed.nodeById.n1.x + ed.nodeById.n1.w + 30, ed.nodeById.n1.y + ed.nodeById.n1.h + 20);
wrap.dispatchEvent({ type: 'pointerdown', isPrimary: true, button: 0, pointerId: 3, clientX: rx0, clientY: ry0, target: handleTarget, preventDefault() {} });
window.dispatchEvent({ type: 'pointermove', pointerId: 3, clientX: rx1, clientY: ry1 });
flushRaf();
wrap.dispatchEvent({ type: 'pointerup', pointerId: 3, clientX: rx1, clientY: ry1 });
assert.equal(layersBox.replaceChildrenCalls, layersBeforeResize, 'drawLayers not rebuilt during resize');
assert.equal(propsBox.replaceChildrenCalls, propsBeforeResize, 'drawProps not rebuilt during resize');
assert.equal(ed._propInputs.w.value, String(ed.nodeById.n1.w), 'props w input updated in place');

const rotTarget = { dataset: { handle: 'rotate' }, closest: () => null };
wrap.dispatchEvent({ type: 'pointerdown', isPrimary: true, button: 0, pointerId: 4, clientX: rx0, clientY: ry0, target: rotTarget, preventDefault() {} });
window.dispatchEvent({ type: 'pointermove', pointerId: 4, clientX: rx0 + 40, clientY: ry0 + 20 });
flushRaf();
wrap.dispatchEvent({ type: 'pointerup', pointerId: 4, clientX: rx0 + 40, clientY: ry0 + 20 });
assert.equal(layersBox.replaceChildrenCalls, layersBeforeResize, 'drawLayers not rebuilt during rotate');
assert.equal(propsBox.replaceChildrenCalls, propsBeforeResize, 'drawProps not rebuilt during rotate');
assert.equal(ed.nodeEls.get('img1').querySelector('image'), img1ElBefore, 'img1 preserved across resize/rotate');

// 5. Test ZOOM (setZoom + coalesced Ctrl+wheel)
const layersBeforeZoom = layersBox.replaceChildrenCalls;
const propsBeforeZoom = propsBox.replaceChildrenCalls;
const n1BeforeZoom = ed.nodeEls.get('n1');
const e1BeforeZoom = ed.edgeEls.get('e1');
ed.setZoom(ed.zoom * 1.25);
wrap.dispatchEvent({ type: 'wheel', ctrlKey: true, deltaY: -100, clientX: 200, clientY: 200, target: wrap, preventDefault() {} });
wrap.dispatchEvent({ type: 'wheel', ctrlKey: true, deltaY: -100, clientX: 200, clientY: 200, target: wrap, preventDefault() {} });
assert.equal(rafQueue.size, 1, 'multiple Ctrl+wheel events must coalesce into 1 rAF');
flushRaf();
assert.equal(layersBox.replaceChildrenCalls, layersBeforeZoom, 'drawLayers not rebuilt during zoom');
assert.equal(propsBox.replaceChildrenCalls, propsBeforeZoom, 'drawProps not rebuilt during zoom');
assert.equal(ed.nodeEls.get('n1'), n1BeforeZoom, 'node DOM preserved during zoom');
assert.equal(ed.edgeEls.get('e1'), e1BeforeZoom, 'edge DOM preserved during zoom');
assert.equal(ed.nodeEls.get('img1').querySelector('image'), img1ElBefore, 'img1 preserved during zoom');

// 6. Test MARQUEE drag
const layersBeforeMarquee = layersBox.replaceChildrenCalls;
const [mx0, my0] = toClient(10, 10);
const [mx1, my1] = toClient(500, 150);
wrap.dispatchEvent({ type: 'pointerdown', isPrimary: true, button: 0, pointerId: 5, clientX: mx0, clientY: my0, target: wrap, preventDefault() {} });
window.dispatchEvent({ type: 'pointermove', pointerId: 5, clientX: mx1, clientY: my1 });
flushRaf();
wrap.dispatchEvent({ type: 'pointerup', pointerId: 5, clientX: mx1, clientY: my1 });
assert.equal(layersBox.replaceChildrenCalls, layersBeforeMarquee, 'drawLayers not rebuilt during marquee');
assert.equal(ed.nodeEls.get('img1').querySelector('image'), img1ElBefore, 'img1 preserved during marquee');

// 7. Test CONNECT hover & drag (and pick node-only)
ed.setTool('connect');
const layersBeforeConnect = layersBox.replaceChildrenCalls;
const [hx, hy] = toClient(350, 80); // inside n2
window.dispatchEvent({ type: 'pointermove', pointerId: 6, clientX: hx, clientY: hy });
flushRaf();
assert.equal(ed.hover, 'n2', 'connect hover highlights target node');
assert.equal(layersBox.replaceChildrenCalls, layersBeforeConnect, 'drawLayers not rebuilt during connect hover');

// Pointing at midpoint of edge e1 (between n1 and n2): includeEdges=true hits e1, includeEdges=false returns null
const e1MidX = (ed.nodeById.n1.x + ed.nodeById.n1.w + ed.nodeById.n2.x) / 2;
const e1MidY = (ed.nodeById.n1.y + ed.nodeById.n1.h / 2 + ed.nodeById.n2.y + ed.nodeById.n2.h / 2) / 2;
assert.equal(ed.pick(e1MidX, e1MidY), 'e1', 'general pick hits edge e1');
assert.equal(ed.pick(e1MidX, e1MidY, { includeEdges: false }), null, 'connect mode pick skips edges');

ed.setTool('select');

// 8. Test keyboard arrow nudge
ed.select('n2');
const layersBeforeNudge = layersBox.replaceChildrenCalls;
const propsBeforeNudge = propsBox.replaceChildrenCalls;
const n2xBefore = ed.nodeById.n2.x;
doc.body.dispatchEvent({ type: 'keydown', key: 'ArrowRight', shiftKey: true, target: wrap, preventDefault() {} });
assert.equal(ed.nodeById.n2.x, n2xBefore + 10, 'arrow nudge moves node');
assert.equal(layersBox.replaceChildrenCalls, layersBeforeNudge, 'drawLayers not rebuilt on arrow nudge');
assert.equal(propsBox.replaceChildrenCalls, propsBeforeNudge, 'drawProps not rebuilt on arrow nudge');
assert.equal(ed.nodeEls.get('img1').querySelector('image'), img1ElBefore, 'img1 preserved on arrow nudge');

// 9. Test full scene replacement operations: undo, redo, order, duplicate, group, remove, theme switch
ed.undo();
assertSynchronized('undo');
assert.equal(ed.nodeEls.get('img1').querySelector('image'), img1ElBefore, 'img1 preserved across undo');

ed.redo();
assertSynchronized('redo');
assert.equal(ed.nodeEls.get('img1').querySelector('image'), img1ElBefore, 'img1 preserved across redo');

ed.select('n1');
ed.order(Infinity);
assertSynchronized('order front');
assert.equal(ed.scene.nodes[ed.scene.nodes.length - 1].id, 'n1', 'n1 moved to front');
assert.equal(ed.nodeEls.get('img1').querySelector('image'), img1ElBefore, 'img1 preserved across reorder');

ed.select('n1');
ed.select('n2', true);
ed.group();
assertSynchronized('group');
assert.ok(ed.nodeById.n1.group && ed.nodeById.n1.group === ed.nodeById.n2.group, 'n1 and n2 grouped');

ed.duplicate();
assertSynchronized('duplicate');

ed.remove(['n3']);
assertSynchronized('delete n3');
assert.equal(ed.nodeById.n3, undefined, 'n3 removed from nodeById');
assert.equal(ed.edgeById.e2, undefined, 'incident edge e2 removed on node delete');

// Theme switch via load()
const themedScene = makeTestScene('blueprint');
ed.load(themedScene);
assertSynchronized('theme switch');
assert.equal(ed.nodeEls.get('img1').querySelector('image'), img1ElBefore, 'img1 preserved across theme switch');

// 10. The rotate handle of an object at the top edge is below it, and taking it does not turn the object over
ed.change(() => { ed.nodeById.n1.y = 4; });
ed.select('n1');
const n1 = ed.nodeById.n1;
const [bx, by] = toClient(n1.x + n1.w / 2, n1.y + n1.h + 22 / ed.zoom);
wrap.dispatchEvent({ type: 'pointerdown', isPrimary: true, button: 0, pointerId: 7, clientX: bx, clientY: by, target: rotTarget, preventDefault() {} });
window.dispatchEvent({ type: 'pointermove', pointerId: 7, clientX: bx - 3, clientY: by });
flushRaf();
wrap.dispatchEvent({ type: 'pointerup', pointerId: 7, clientX: bx - 3, clientY: by });
assert.ok(n1.rotation > 0 && n1.rotation < 10, `a small pull turns it a little, not by ${n1.rotation} degrees`);

// 11. The app's own Ctrl shortcuts keep the text typed on the canvas and go on to the page
const area = byId.get('editing').children[0];
for (const key of ['s', 'e', 'k', 'z']) {
  ed.editText('n2');
  area.value = `typed before ${key}`;
  let stopped = false;
  area.dispatchEvent({ type: 'keydown', key, ctrlKey: true, preventDefault() {}, stopPropagation() { stopped = true; } });
  assert.equal(stopped, key === 'z', `Ctrl+${key} in the text box`);
  assert.equal(ed.nodeById.n2.text === area.value, key !== 'z', `Ctrl+${key} commits the text`);
  area.dispatchEvent({ type: 'blur' });
}

// 12. The properties: no two settings under one label, each colour a single control, no letters or arrows as icons
const { setLang, t } = await import(pathToFileURL(join(webDir, 'i18n.js')).href);
doc.documentElement = {};
const inProps = (tag) => propsBox.querySelectorAll(tag);
for (const lang of ['en', 'zh']) {
  setLang(lang);
  ed.select('n1');
  const labels = inProps('label').map((l) => l.textContent).filter(Boolean);
  assert.equal(new Set(labels).size, labels.length, `${lang}: labels repeat in ${labels}`);
  assert.equal(inProps('.color-open').length, 3);
  assert.equal(inProps('.swatches').length, 0, 'the palettes wait in their popovers');
  const icons = inProps('button').filter((b) => b.getAttribute('aria-label'));
  assert.ok(icons.length >= 9 && icons.every((b) => b.querySelector('path') && !b.textContent));
  ed.select('e1');
  const sides = inProps('select').slice(-2).map((s) => s.children.map((o) => o.textContent));
  for (const names of sides) assert.deepEqual(names, ['auto', 'top', 'right', 'bottom', 'left'].map((side) => t(`connect.side.${side}`)));
}

// 13. The badge counts the layout notes in words
setLang('en');
const note = { code: 'off_canvas', severity: 'error', ids: ['n1'], message: '' };
ed.setIssues([note]);
assert.equal(byId.get('issues').textContent, '1 layout note');
ed.setIssues([note, note]);
assert.equal(byId.get('issues').textContent, '2 layout notes');

assert.equal(svgInnerHtmlSets, 0, 'svg.innerHTML must never be set in any operation');
console.log('ALL EDITOR PATCHING TESTS PASSED');
