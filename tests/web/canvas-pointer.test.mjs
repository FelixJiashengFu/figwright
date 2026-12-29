/* Canvas pointer, wheel, inline text editing, connect completion, and file-drop unit tests using lightweight fakes. */
import test, { beforeEach } from 'node:test';
import assert from 'node:assert/strict';

/* ------------------------------------------------- minimal event harness */
function makeTarget() {
  const listeners = new Map();
  const classes = new Set();
  return {
    style: {},
    dataset: {},
    focused: 0,
    captured: [],
    classList: {
      add: (c) => classes.add(c),
      remove: (c) => classes.delete(c),
      contains: (c) => classes.has(c),
    },
    addEventListener(type, fn) {
      listeners.set(type, [...(listeners.get(type) || []), fn]);
    },
    removeEventListener(type, fn) {
      listeners.set(type, (listeners.get(type) || []).filter((f) => f !== fn));
    },
    dispatch(type, event = {}) {
      const results = [];
      for (const fn of [...(listeners.get(type) || [])]) results.push(fn(event));
      return results;
    },
    clearListeners() { listeners.clear(); },
    focus() { this.focused += 1; },
    setPointerCapture(id) { this.captured.push(id); },
    getBoundingClientRect() { return { left: 10, top: 20, width: 800, height: 600 }; },
    closest() { return null; },
  };
}

const win = makeTarget();
let editingWrap = null;
let pointElement = null;
const doc = {
  getElementById: (id) => (id === 'editing' ? editingWrap : null),
  querySelectorAll: () => [],
  elementFromPoint: () => pointElement,
  documentElement: {},
};

globalThis.window = win;
globalThis.document = doc;
if (typeof globalThis.CustomEvent === 'undefined') {
  globalThis.CustomEvent = class CustomEvent {
    constructor(type, opts) { this.type = type; this.detail = opts?.detail; }
  };
}

const { setupPointer } = await import('../../src/figwright/web/canvas-pointer.js');
const { editText, setupChrome } = await import('../../src/figwright/web/canvas-chrome.js');

function makeEditor() {
  const wrap = makeTarget();
  const svg = { style: {} };
  const calls = [];
  const log = (name) => (...args) => { calls.push([name, ...args]); };
  const scene = {
    width: 800,
    height: 600,
    style: { fontSize: 16 },
    nodes: [
      { id: 'n1', type: 'rect', x: 50, y: 50, w: 100, h: 60, text: 'Alpha' },
      { id: 'n2', type: 'rect', x: 250, y: 50, w: 100, h: 60, text: 'Beta' },
    ],
    edges: [],
  };
  const ed = {
    wrap,
    svg,
    calls,
    scene,
    tool: 'select',
    zoom: 1,
    pan: { x: 0, y: 0 },
    showNotes: true,
    drag: null,
    hover: null,
    connectFrom: null,
    selection: new Set(),
    _pendingFlags: null,
    _pendingPointer: null,
    _pendingWheel: null,
    toScene(cx, cy) { return [(cx - 10 - this.pan.x) / this.zoom, (cy - 20 - this.pan.y) / this.zoom]; },
    byId(id) { return this.scene.nodes.find((n) => n.id === id) || null; },
    isEdge() { return false; },
    pick(x, y) {
      for (const n of this.scene.nodes) {
        if (x >= n.x && x <= n.x + n.w && y >= n.y && y <= n.y + n.h) return n.id;
      }
      return null;
    },
    select(id, add = false) {
      if (!add) this.selection.clear();
      if (id) this.selection.add(id);
    },
    movingNodes() { return this.scene.nodes.filter((n) => this.selection.has(n.id)); },
    snapshot() { return { scene: JSON.stringify(this.scene), revision: 1 }; },
    rebuildIndices: log('rebuildIndices'),
    render: log('render'),
    scheduleFrame: log('scheduleFrame'),
    cancelFrame() {
      calls.push(['cancelFrame']);
      this._pendingFlags = null;
      this._pendingPointer = null;
      this._pendingWheel = null;
    },
    finishChange: log('finishChange'),
    growCanvas() { return false; },
    panBy(dx, dy) {
      calls.push(['panBy', dx, dy]);
      this.pan = { x: this.pan.x + dx, y: this.pan.y + dy };
    },
    addNode: log('addNode'),
    addEdge(from, to, fromSide, toSide) { calls.push(['addEdge', from, to, fromSide, toSide]); },
    setTool(tool) { this.tool = tool; calls.push(['setTool', tool]); },
    editText(id) { calls.push(['editText', id]); editText(this, id); },
    change(fn) { fn(); calls.push(['change']); },
  };
  return ed;
}

function makeEditingDom() {
  const area = makeTarget();
  area.value = '';
  area.selected = 0;
  area.select = () => { area.selected += 1; };
  const wrap = makeTarget();
  wrap.classList.add('hidden');
  wrap.querySelector = (sel) => (sel === 'textarea' ? area : null);
  return { wrap, area };
}

beforeEach(() => {
  win.clearListeners();
  editingWrap = null;
  pointElement = null;
});

/* --------------------------------------------------------------- pan drags */
test('middle-click, Alt+drag, and touch on empty canvas pan the viewport', () => {
  const ed = makeEditor();
  setupPointer(ed);

  // Middle mouse drag
  let prevented = false;
  ed.wrap.dispatch('pointerdown', { isPrimary: true, button: 1, pointerId: 1, clientX: 100, clientY: 120, target: ed.wrap, preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  assert.equal(ed.drag?.kind, 'pan');
  assert.equal(ed.wrap.classList.contains('dragging'), true);
  win.dispatch('pointermove', { pointerId: 1, clientX: 145, clientY: 150 });
  assert.deepEqual(ed.pan, { x: 45, y: 30 });
  assert.equal(ed.svg.style.transform, 'translate(45px, 30px)');
  ed.wrap.dispatch('pointerup', { pointerId: 1, clientX: 145, clientY: 150 });
  assert.equal(ed.drag, null);
  assert.equal(ed.wrap.classList.contains('dragging'), false);

  // Alt + left drag
  ed.wrap.dispatch('pointerdown', { isPrimary: true, button: 0, altKey: true, pointerId: 2, clientX: 200, clientY: 200, target: ed.wrap, preventDefault() {} });
  win.dispatch('pointermove', { pointerId: 2, clientX: 180, clientY: 230 });
  assert.deepEqual(ed.pan, { x: 25, y: 60 });
  ed.wrap.dispatch('pointerup', { pointerId: 2, clientX: 180, clientY: 230 });

  // Touch drag on empty canvas pans instead of marquee
  ed.wrap.dispatch('pointerdown', { isPrimary: true, button: 0, pointerType: 'touch', pointerId: 3, clientX: 500, clientY: 500, target: ed.wrap });
  assert.equal(ed.drag?.kind, 'pan');
  win.dispatch('pointermove', { pointerId: 3, clientX: 510, clientY: 490 });
  assert.deepEqual(ed.pan, { x: 35, y: 50 });
  ed.wrap.dispatch('pointerup', { pointerId: 3, clientX: 510, clientY: 490 });
});

/* ------------------------------------------------------ non-Ctrl wheel pan */
test('non-Ctrl wheel pans the canvas and ignores events inside #editing', () => {
  const ed = makeEditor();
  setupPointer(ed);

  let prevented = false;
  ed.wrap.dispatch('wheel', { deltaX: 15, deltaY: -25, target: ed.wrap, preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  assert.deepEqual(ed.pan, { x: -15, y: 25 });
  assert.deepEqual(ed.calls, [['panBy', -15, 25]]);

  // Inside #editing: ignored
  let editPrevented = false;
  const insideEditing = { closest: (sel) => (sel === '#editing' ? {} : null) };
  ed.wrap.dispatch('wheel', { deltaX: 10, deltaY: 10, target: insideEditing, preventDefault() { editPrevented = true; } });
  assert.equal(editPrevented, false);
  assert.deepEqual(ed.pan, { x: -15, y: 25 });
});

/* --------------------------------------------- lostpointercapture rollback */
test('lostpointercapture cancels pending frame and rolls back an in-progress drag', () => {
  const ed = makeEditor();
  setupPointer(ed);

  // Start dragging n1 (scene 60, 60 -> client 70, 80)
  ed.wrap.dispatch('pointerdown', { isPrimary: true, button: 0, pointerId: 9, clientX: 70, clientY: 80, target: ed.wrap });
  assert.equal(ed.drag?.kind, 'move');
  win.dispatch('pointermove', { pointerId: 9, clientX: 130, clientY: 120 });
  assert.equal(ed.scene.nodes[0].x, 110);
  assert.equal(ed.scene.nodes[0].y, 90);

  // Different pointerId is ignored
  ed.wrap.dispatch('lostpointercapture', { pointerId: 999 });
  assert.equal(ed.drag?.kind, 'move');

  // Matching pointerId rolls back scene and clears drag/hover
  ed.hover = 'n2';
  ed.wrap.dispatch('lostpointercapture', { pointerId: 9 });
  assert.equal(ed.drag, null);
  assert.equal(ed.hover, null);
  assert.equal(ed.scene.nodes[0].x, 50);
  assert.equal(ed.scene.nodes[0].y, 50);
  assert.ok(ed.calls.some(([name]) => name === 'cancelFrame'));
  assert.ok(ed.calls.some(([name]) => name === 'rebuildIndices'));
  assert.ok(ed.calls.some(([name]) => name === 'render'));
});

/* ---------------------------------------------------- dblclick text editing */
test('dblclick opens inline #editing textarea, commits on blur/Ctrl+Enter, and cancels on Escape', () => {
  const ed = makeEditor();
  setupPointer(ed);
  const { wrap, area } = makeEditingDom();
  editingWrap = wrap;

  // dblclick on n1 (scene 80, 70 -> client 90, 90)
  ed.wrap.dispatch('dblclick', { clientX: 90, clientY: 90, target: ed.wrap });
  assert.equal(wrap.classList.contains('hidden'), false);
  assert.equal(area.value, 'Alpha');
  assert.equal(area.focused, 1);
  assert.equal(area.selected, 1);

  // Escape discards changes and restores focus to canvas wrap
  area.value = 'Discarded';
  let escPrevented = false;
  let escStopped = false;
  area.dispatch('keydown', { key: 'Escape', preventDefault() { escPrevented = true; }, stopPropagation() { escStopped = true; } });
  assert.equal(escPrevented, true);
  assert.equal(escStopped, true);
  assert.equal(wrap.classList.contains('hidden'), true);
  assert.equal(ed.scene.nodes[0].text, 'Alpha');
  assert.equal(ed.wrap.focused, 1);

  // Ctrl+Enter commits changes
  ed.wrap.dispatch('dblclick', { clientX: 90, clientY: 90, target: ed.wrap });
  area.value = 'Updated';
  area.dispatch('keydown', { key: 'Enter', ctrlKey: true, preventDefault() {}, stopPropagation() {} });
  assert.equal(wrap.classList.contains('hidden'), true);
  assert.equal(ed.scene.nodes[0].text, 'Updated');

  // Missing #editing DOM element is safely ignored without throwing
  editingWrap = null;
  assert.doesNotThrow(() => editText(ed, 'n1'));
});

/* ------------------------------------------------------ connect completion */
test('connect tool completes drag-to-node, port-to-port, and click-click connections', () => {
  const ed = makeEditor();
  setupPointer(ed);
  ed.setTool('connect');

  // 1. Drag from n1 (client 90, 90) to n2 (client 290, 90)
  ed.wrap.dispatch('pointerdown', { isPrimary: true, button: 0, pointerId: 11, clientX: 90, clientY: 90, target: ed.wrap });
  win.dispatch('pointermove', { pointerId: 11, clientX: 290, clientY: 90 });
  ed.wrap.dispatch('pointerup', { pointerId: 11, clientX: 290, clientY: 90 });
  assert.deepEqual(ed.calls.find(([name]) => name === 'addEdge'), ['addEdge', 'n1', 'n2', null, null]);

  // 2. Port-to-port drag passes fromSide and toSide
  ed.calls.length = 0;
  const fromPort = { dataset: { port: 'right', node: 'n1' }, closest: () => null };
  pointElement = { dataset: { port: 'left', node: 'n2' } };
  ed.wrap.dispatch('pointerdown', { isPrimary: true, button: 0, pointerId: 12, clientX: 160, clientY: 100, target: fromPort });
  win.dispatch('pointermove', { pointerId: 12, clientX: 260, clientY: 100 });
  ed.wrap.dispatch('pointerup', { pointerId: 12, clientX: 260, clientY: 100 });
  assert.deepEqual(ed.calls.find(([name]) => name === 'addEdge'), ['addEdge', 'n1', 'n2', 'right', 'left']);

  // 3. Click-click connect: click n1, then click n2
  ed.calls.length = 0;
  pointElement = null;
  ed.wrap.dispatch('pointerdown', { isPrimary: true, button: 0, pointerId: 13, clientX: 90, clientY: 90, target: ed.wrap });
  ed.wrap.dispatch('pointerup', { pointerId: 13, clientX: 90, clientY: 90 });
  assert.deepEqual(ed.connectFrom, { node: 'n1', side: null });

  ed.wrap.dispatch('pointerdown', { isPrimary: true, button: 0, pointerId: 14, clientX: 290, clientY: 90, target: ed.wrap });
  ed.wrap.dispatch('pointerup', { pointerId: 14, clientX: 290, clientY: 90 });
  assert.equal(ed.connectFrom, null);
  assert.deepEqual(ed.calls.find(([name]) => name === 'addEdge'), ['addEdge', 'n1', 'n2', null, null]);
});

/* ----------------------------------------------------- drag-and-drop import */
test('setupChrome works without toolbar DOM IDs and imports dropped files', async () => {
  const ed = makeEditor();
  const imported = [];
  assert.doesNotThrow(() => setupChrome(ed, { importFile: async (file) => { imported.push(file); } }));

  let dragoverPrevented = false;
  ed.wrap.dispatch('dragover', { preventDefault() { dragoverPrevented = true; } });
  assert.equal(dragoverPrevented, true);

  const fakeFile = { name: 'figure.svg', size: 128 };
  let dropPrevented = false;
  const pending = ed.wrap.dispatch('drop', {
    preventDefault() { dropPrevented = true; },
    dataTransfer: { files: [fakeFile] },
  });
  await Promise.all(pending);
  assert.equal(dropPrevented, true);
  assert.deepEqual(imported, [fakeFile]);
});
