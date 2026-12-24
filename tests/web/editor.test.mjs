/* Working on the canvas: where the shortcuts apply, the rotate handle, names instead of ids, and a panel that keeps the focus. */
import test, { beforeEach } from 'node:test';
import assert from 'node:assert/strict';

/* ------------------------------------------------- just enough of a page */
const listeners = new Map();
const listen = (type, fn, capture = false) => {
  const key = `${type} ${Boolean(capture)}`;
  listeners.set(key, [...(listeners.get(key) || []), fn]);
};
const fire = (type, event) => { for (const capture of [true, false]) for (const fn of listeners.get(`${type} ${capture}`) || []) fn(event); };
const page = {
  addEventListener: listen, activeElement: null, open: null,
  querySelector: () => page.open, querySelectorAll: () => [], getElementById: () => null,
  documentElement: {},
  body: { dataset: { tab: 'draw' }, closest: () => null },
};
globalThis.document = page;
globalThis.window = { addEventListener: listen };

const { setupKeys } = await import('../../src/figwright/web/canvas-keys.js');
const { rotateSpot } = await import('../../src/figwright/web/canvas-overlay.js');
const { setLang } = await import('../../src/figwright/web/i18n.js');
const { issueText } = await import('../../src/figwright/web/issue-list.js');
const { keepFocus, whenSettled } = await import('../../src/figwright/web/keep-place.js');
const { choiceNames, edgeLabel, nodeLabel, objectName } = await import('../../src/figwright/web/object-names.js');

/** An element that answers the selectors the shortcuts ask about. */
function element(tag, { type = '', inside = [], ...more } = {}) {
  const fits = (part) => {
    const [, wantedTag, not = '', wantedType] = /^([.#]?[\w-]*)(?::not\((.*)\))?(?:\[type=(\w+)\])?$/.exec(part.trim()) || [];
    if (/^[.#]/.test(wantedTag)) return inside.includes(wantedTag);
    return wantedTag === tag && !(not && not.includes(`[type=${type}]`)) && (!wantedType || wantedType === type);
  };
  return { tag, type, ...more, closest: (selector) => (selector.split(/,(?![^(]*\))/).some(fits) ? {} : null) };
}

function editor(selected = ['a']) {
  const said = [];
  const say = (word) => (...args) => { said.push([word, ...args]); };
  const node = { id: 'a', x: 10, y: 10 };
  return {
    said, node, wrap: element('div'), drag: null, selection: new Set(selected), scene: { nodes: [node, { id: 'b' }] }, showNotes: true,
    undo: say('undo'), redo: say('redo'), duplicate: say('duplicate'), group: say('group'), ungroup: say('ungroup'),
    remove: say('remove'), setTool: say('tool'), editText: say('edit'), panBy: say('pan'), render() {},
    movingNodes() { return this.selection.size ? [node] : []; },
    change(fn) { fn(); },
  };
}

/** Press a key on `target` and say whether the browser still gets it. */
function press(ed, key, target = page.body, mods = {}) {
  let prevented = false;
  const event = { key, target, preventDefault() { prevented = true; }, get defaultPrevented() { return prevented || Boolean(mods.used); }, ...mods };
  fire('keydown', event);
  return prevented;
}

beforeEach(() => { listeners.clear(); page.open = null; page.body.dataset.tab = 'draw'; page.activeElement = null; setLang('en'); });

/* ------------------------------------------------------------- shortcuts */
test('shortcuts work on the drawing page wherever nothing else needs the key', () => {
  const ed = editor();
  setupKeys(ed);
  const row = element('button', { inside: ['.side'] });
  assert.ok(press(ed, 'Delete', row));
  assert.ok(press(ed, 'd', row, { ctrlKey: true }));
  assert.ok(press(ed, 'z', element('input', { type: 'checkbox' }), { ctrlKey: true }));
  assert.ok(press(ed, 'z', page.body, { ctrlKey: true, shiftKey: true }));
  assert.deepEqual(ed.said, [['remove', ['a']], ['duplicate'], ['undo'], ['redo']]);
  assert.ok(press(ed, 'ArrowRight', row, { shiftKey: true }));
  assert.equal(ed.node.x, 20);
});

test('shortcuts leave fields, lists, dialogs and other pages alone', () => {
  const ed = editor();
  setupKeys(ed);
  for (const target of [element('textarea'), element('input', { type: 'text' }), element('input', { type: 'number' }), element('select')]) {
    for (const key of ['Delete', 'ArrowDown', 't']) assert.equal(press(ed, key, target), false);
  }
  assert.equal(press(ed, 'd', element('textarea'), { ctrlKey: true }), false);
  assert.equal(press(ed, 'Enter', element('button')), false); // it presses that button
  assert.equal(press(ed, 'Delete', page.body, { used: true }), false);
  page.open = {}; // a dialog or a palette
  assert.equal(press(ed, 'Delete'), false);
  page.open = null;
  page.body.dataset.tab = 'plot';
  assert.equal(press(ed, 'Delete'), false);
  assert.deepEqual(ed.said, []);
});

test('undo works from a property field until something is typed in it', () => {
  const ed = editor();
  setupKeys(ed);
  const field = (value) => {
    const target = element('input', { type: 'number', value, defaultValue: '16' });
    const own = target.closest;
    target.closest = (selector) => (own(selector) || selector === '#props' ? target : null);
    return target;
  };
  assert.ok(press(ed, 'z', field('16'), { ctrlKey: true }));
  assert.equal(press(ed, 'z', field('18'), { ctrlKey: true }), false);
  assert.deepEqual(ed.said, [['undo']]);
});

test('with nothing selected the arrows move the view, but still scroll a panel', () => {
  const ed = editor([]);
  setupKeys(ed);
  assert.ok(press(ed, 'ArrowRight', ed.wrap));
  assert.ok(press(ed, 'ArrowUp', ed.wrap, { shiftKey: true }));
  assert.equal(press(ed, 'ArrowDown', element('button', { inside: ['.side'] })), false);
  assert.deepEqual(ed.said.map(([word, dx, dy]) => [word, dx + 0, dy + 0]), [['pan', -40, 0], ['pan', 0, 200]]);
});

/* ---------------------------------------------------------- rotate handle */
test('the rotate handle stays on the paper', () => {
  const paper = { width: 800, height: 400 };
  const at = (over, zoom = 1) => rotateSpot(paper, { x: 100, y: 100, w: 200, h: 40, ...over }, zoom);
  const [above, below, within] = [0, 1, 2];
  assert.equal(at({}), above);
  assert.equal(at({ y: 6 }), below);
  assert.equal(at({ y: 20 }), below);      // half of the handle would be cut off
  assert.equal(at({ y: 20 }, 2), above);   // closer to the object when zoomed in
  assert.equal(at({ y: 0, h: 400 }), within);
  assert.equal(at({ y: 6, rotation: 180 }), above); // it is upside down, so "above" is on the paper
  assert.equal(at({ x: -40, y: 180, w: 60, rotation: 270 }), below);
});

/* ------------------------------------------------------- names, not ids */
const figure = {
  nodes: [
    { id: 'n25', type: 'rect', x: 0, y: 0, w: 200, h: 200 },
    { id: 'n26', type: 'text', x: 20, y: 90, w: 160, h: 20, text: 'Details' },
    { id: 'n27', type: 'text', x: 20, y: 10, w: 160, h: 20, text: 'Clustering and differential expression\nsecond line' },
    { id: 'n28', type: 'icon', icon: 'dna', x: 300, y: 0, w: 20, h: 20 },
    { id: 'n29', type: 'rect', x: 400, y: 0, w: 20, h: 20 },
    { id: 'n30', type: 'rect', x: 500, y: 0, w: 20, h: 20 },
  ],
  edges: [{ id: 's6', from: 'n25', to: 'n29', label: 'yes' }],
};

test('objects are named by what they show', () => {
  const [box, , , icon, blank] = figure.nodes;
  assert.equal(nodeLabel(figure, box), 'Clustering and differential expression'); // the heading drawn in it
  assert.equal(nodeLabel(figure, icon), 'DNA');
  assert.equal(nodeLabel(figure, blank), 'no text');
  assert.equal(edgeLabel(figure, figure.edges[0]), 'Clustering and differential expression → Box: yes');
  assert.equal(objectName(figure, 'n27'), 'Text "Clustering and different…"');
  setLang('zh');
  assert.equal(objectName(figure, 'n26'), '文字「Details」');
  assert.equal(objectName(figure, 'n29'), '方框');
});

test('objects to choose from in a list have different names, and no ids', () => {
  const names = choiceNames(figure);
  assert.deepEqual(names.slice(3), ['DNA (Icon)', 'Box', 'Box 2']);
  assert.equal(new Set(names).size, figure.nodes.length);
  assert.ok(!names.some((label) => /n2\d|n30/.test(label)));
});

test('layout notes read as sentences about named objects', () => {
  const note = (code, ...ids) => issueText(figure, { code, ids, message: `'${ids[0]}' raw` });
  assert.equal(note('off_canvas', 'n26'), 'Text "Details" extends outside the canvas');
  assert.equal(note('overlap', 'n26', 'n28'), 'Text "Details" and Icon "DNA" overlap');
  setLang('zh');
  assert.equal(note('off_canvas', 'n26'), '文字「Details」超出画布');
  for (const code of ['text_overflow', 'tiny_text', 'overlap', 'edge_through_node']) assert.doesNotMatch(note(code, 's6', 'n27'), /n2\d|s6|raw|\{/);
});

/* ------------------------------------------------ a panel drawn afresh */
function panel(...names) {
  const box = {
    items: [],
    contains: (n) => box.items.includes(n),
    querySelectorAll: (tag) => box.items.filter((n) => n.tagName === tag),
  };
  box.fill = () => {
    box.items = names.map((label) => ({
      tagName: 'INPUT', type: 'number', dataset: {}, selected: false, matches: () => true, getAttribute: () => label,
      focus() { page.activeElement = this; }, select() { this.selected = true; },
    }));
  };
  box.fill();
  return box;
}

test('redrawing a panel leaves the focus on the same control, ready to be typed over', () => {
  const box = panel('X position', 'Width', 'Width');
  const [, , held] = box.items;
  held.focus();
  keepFocus(box, box.fill, null);
  assert.notEqual(box.items[2], held);
  assert.equal(page.activeElement, box.items[2]);
  assert.ok(box.items[2].selected);
});

test('when the focused control is gone, the canvas gets the focus', () => {
  const box = panel('Width');
  box.items[0].focus();
  const canvas = { focus() { page.activeElement = this; } };
  keepFocus(box, () => { box.items = []; }, canvas);
  assert.equal(page.activeElement, canvas);
});

test('a value committed on the way out does not take away the control being clicked', async () => {
  const later = () => new Promise((done) => { setTimeout(done, 5); });
  const box = {};
  let drawn = 0;
  const draw = () => { drawn += 1; };
  whenSettled(box, draw);
  assert.equal(drawn, 1);
  const field = {};
  const leave = () => {
    // The page's own listeners run around the field's: it has already lost the focus by then.
    for (const fn of listeners.get('change true')) fn({ target: field });
    whenSettled(box, draw);
    for (const fn of listeners.get('change false')) fn({ target: field });
  };
  fire('pointerdown', {});
  leave();
  await later();
  assert.equal(drawn, 1); // still between the press and the release
  fire('pointerup', {});
  await later();
  assert.equal(drawn, 2);
  leave(); // by Tab
  assert.equal(drawn, 2);
  await later();
  assert.equal(drawn, 3);
});
