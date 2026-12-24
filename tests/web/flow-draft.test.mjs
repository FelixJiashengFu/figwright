/* Unsaved work: what the bar offers, and that nothing is lost by answering it. */
import test from 'node:test';
import assert from 'node:assert/strict';

import { openDatabase, openPage, wait } from './dom-shim.mjs';
import { claimTab, setupDraft, sortDrafts } from '../../src/figwright/web/draft.js';
import { EVENTS, emit } from '../../src/figwright/web/core/events.js';
import { state } from '../../src/figwright/web/core/state.js';
import { setLang } from '../../src/figwright/web/i18n.js';

const lines = [];
globalThis.BroadcastChannel = class extends globalThis.BroadcastChannel { constructor(name) { super(name); this.unref(); lines.push(this); } };
Object.defineProperty(navigator, 'locks', { value: undefined, configurable: true });
/** The session of one browser tab. */
const session = (values = {}) => {
  globalThis.sessionStorage = { getItem: (k) => values[k] ?? null, setItem: (k, v) => { values[k] = v; } };
  return values;
};

const drawing = (title) => ({ title, nodes: [{ id: 'n1', type: 'rect' }], edges: [] });

/** A page with an editor, stored drafts and the timer in the test's hands. */
async function startTab(t, drafts, tab = 'mine', values = { 'fw.tab-id': tab }) {
  setLang('en');
  const page = openPage('div#draft-bar', 'textarea#prompt', 'div#canvas-wrap');
  page.prompt.offsetParent = page['draft-bar'];
  const records = openDatabase();
  for (const [id, title, ago] of drafts) records.set(id, { id, scene: drawing(title), project: null, savedAt: Date.now() - ago });
  const ed = {
    dirty: false, revision: 0, scene: { nodes: [], edges: [] }, wrap: page['canvas-wrap'],
    load(scene) { this.scene = scene; this.revision += 1; this.dirty = true; },
    draw(title) { this.scene = drawing(title); this.revision += 1; this.dirty = true; },
  };
  Object.assign(state, { editor: ed, project: null });
  session(values);
  let tick;
  t.mock.method(globalThis, 'setInterval', (run) => { tick = run; return 0; });
  await setupDraft();
  t.after(() => { for (const line of lines.splice(0)) line.close(); });
  return { page, records, ed, bar: page['draft-bar'], save: async () => { tick(); await wait(30); }, click: async (id) => { document.getElementById(id).click(); await wait(30); } };
}

test('a draft that this tab has since saved to a project is thrown away, not offered', () => {
  const scene = drawing('A');
  const drafts = [{ id: 'me', savedAt: 900, scene }, { id: 'other', savedAt: 800, scene }];
  assert.deepEqual(sortDrafts(drafts, [], 1000, { id: 'me', at: 950 }), { offer: [drafts[1]], drop: ['me'] });
  assert.equal(sortDrafts(drafts, [], 1000, { id: 'me', at: 850 }).offer.length, 2); // edited after the save
});

test('without locks, open tabs are found by asking them', async (t) => {
  t.after(() => { for (const line of lines.splice(0)) line.close(); });
  const first = session();
  const one = await claimTab();
  assert.deepEqual(one.others, []);
  session();
  const two = await claimTab();
  assert.deepEqual(two.others, [one.id]);
  // A duplicated tab starts with the id of its twin and must take another.
  session({ ...first });
  const twin = await claimTab();
  assert.ok(![one.id, two.id].includes(twin.id));
  assert.deepEqual(twin.others.sort(), [one.id, two.id].sort());
});

test('the offer is announced, and the next draft follows the one restored', async (t) => {
  const { page, bar, click, ed, records } = await startTab(t, [['a', 'Alpha', 60e3], ['b', 'Beta', 120e3]]);
  assert.match(page['sr-polite'].textContent, /Alpha/);
  document.getElementById('draft-restore').focus();
  await click('draft-restore');
  assert.equal(ed.scene.title, 'Alpha');
  assert.equal(document.activeElement, ed.wrap);
  assert.match(bar.textContent, /Beta/);
  await click('draft-discard');
  assert.ok(bar.classList.contains('hidden'));
  assert.equal(document.activeElement, page.prompt);
  assert.deepEqual([...records.keys()], ['mine']);
});

test('restoring asks before it replaces unsaved work', async (t) => {
  const { page, click, ed, bar } = await startTab(t, [['a', 'Alpha', 60e3]]);
  ed.draw('New work');
  await click('draft-restore');
  assert.ok(page.dialog.open);
  page.dialog.querySelector('.ghost').click();
  await wait(10);
  assert.equal(ed.scene.title, 'New work');
  assert.ok(!bar.classList.contains('hidden'));
  await click('draft-restore');
  page.dialog.querySelector('.primary').click();
  await wait(30);
  assert.equal(ed.scene.title, 'Alpha');
});

test('offers left unanswered pile up instead of replacing each other', async (t) => {
  const { records, ed, save } = await startTab(t, [['mine', 'Second', 60e3], ['mine-earlier', 'First', 120e3]]);
  ed.draw('Third');
  await save();
  assert.deepEqual([...records.values()].map((d) => d.scene.title).sort(), ['First', 'Second', 'Third']);
});

test('saving to a project deletes the draft at once and notes the time', async (t) => {
  const values = { 'fw.tab-id': 'mine' };
  const { records, ed, save } = await startTab(t, [], 'mine', values);
  ed.draw('Figure');
  await save();
  assert.equal(records.size, 1);
  ed.dirty = false;
  emit(EVENTS.SAVED);
  await wait(20);
  assert.equal(records.size, 0);
  assert.ok(Date.now() - Number(values['fw.saved-at']) < 5000);
});
