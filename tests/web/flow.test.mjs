/* The ways through the app: dialogs, saving, dropping files, the command palette, print size and export. */
import test from 'node:test';
import assert from 'node:assert/strict';

import { FakeElement, event, openPage, serve, wait } from './dom-shim.mjs';
import { exampleFor, exportDialog, firstLang, printVector } from '../../src/figwright/web/boot.js';
import { showCaption } from '../../src/figwright/web/chart-caption.js';
import { placeChart } from '../../src/figwright/web/chart-picture.js';
import { runJob } from '../../src/figwright/web/core/api.js';
import { confirmBox, markTall, prompt, toast } from '../../src/figwright/web/core/dom.js';
import { state } from '../../src/figwright/web/core/state.js';
import { routeFile, setupDrops } from '../../src/figwright/web/drops.js';
import { setLang, STRINGS } from '../../src/figwright/web/i18n.js';
import { commitField, openPalette, setupPalette } from '../../src/figwright/web/palette.js';
import { notesOf } from '../../src/figwright/web/plot-stats.js';
import { legibility } from '../../src/figwright/web/print-size.js';
import { refresh, saveProject } from '../../src/figwright/web/projects.js';
import { letteringNote, showAtPrintSize } from '../../src/figwright/web/rulers.js';
import { keyName, macLabel } from '../../src/figwright/web/shell.js';

const near = (a, b, tolerance = 1e-6) => assert.ok(Math.abs(a - b) < tolerance, `${a} is not ${b}`);
const scene = (over = {}) => ({ width: 1000, height: 500, style: { fontSize: 16 }, nodes: [], edges: [], ...over });
const SIZES = [{ id: 'double', mm: 183, label: 'Double' }, { id: 'single', mm: 89, label: 'Single' }];

function start(...parts) {
  setLang('en');
  const page = openPage(...parts);
  state.meta = { sizes: { en: SIZES, zh: SIZES }, templates: [], themes: [], node_types: ['rect', 'image'] };
  state.icons = { icons: {}, meta: {} };
  state.project = null;
  state.editor = { dirty: false, revision: 1, scene: scene(), wrap: page['canvas-wrap'], markSaved() { this.dirty = false; } };
  return page;
}
const buttons = (node) => node.querySelectorAll('button').map((b) => b.textContent);
const press = (node, label) => node.querySelectorAll('button').find((b) => b.textContent === label).click();

/* -------------------------------------------------------------- dialogs */
test('a dialog opened by the answer to another one stays open', async () => {
  const { dialog } = start();
  const first = confirmBox('First?').then(() => confirmBox('Second?'));
  press(dialog, 'OK');
  await wait(10);
  assert.ok(dialog.open);
  assert.match(dialog.textContent, /Second/);
  press(dialog, 'Cancel');
  assert.equal(await first, false);
});

test('Enter that accepts an input method candidate does not answer a prompt', async () => {
  const { dialog } = start();
  const answer = prompt('Name', 'xianliti');
  const input = dialog.querySelector('input');
  input.dispatchEvent(event('keydown', { key: 'Enter', isComposing: true }));
  assert.ok(dialog.open);
  input.value = '线粒体';
  input.dispatchEvent(event('keydown', { key: 'Enter', isComposing: false }));
  assert.equal(await answer, '线粒体');
});

test('all notes of one action are shown together', () => {
  const page = start();
  toast(['Bar chart of yield by plot', "No column is called 'ash'"]);
  assert.equal(page.toast.textContent, "Bar chart of yield by plot\nNo column is called 'ash'");
  assert.ok(!page.toast.classList.contains('hidden'));
  toast([]);
  assert.match(page.toast.textContent, /ash/, 'an action without notes leaves the last message alone');
});

test('the caption says how many notes there are on the table and the chart', () => {
  const page = start('span#plot-caption', 'button#plot-caption-more', 'button#plot-caption-copy', 'button#plot-caption-notes');
  const notes = notesOf({ notes: ['4 rows were left out'], stats: { notes: ['n is small'] } }, ['Row 2 was read as the header']);
  assert.equal(notes.length, 3);
  showCaption('Mean ± SEM.', notes.length);
  assert.equal(page['plot-caption-notes'].textContent, '3 notes');
  showCaption('Mean ± SEM.', notesOf({ notes: [], stats: null }).length);
  assert.equal(page['plot-caption-notes'].textContent, '', 'nothing to say, no button');
});

test('the steps of a job are shown in words', async () => {
  const page = start();
  const views = [['queued', 0], ['critique', 1], ['critique', 5], ['mystery', 6]].map(([stage, seconds]) => ({ stage, seconds, status: 'running' }));
  const shown = [];
  serve({ 'GET /api/jobs/7': () => { shown.push(page['busy-text'].textContent); return [200, views.shift() || { status: 'done', result: 1 }]; } });
  assert.equal(await runJob(async () => ({ job: 7 }), 'Working', { pollInterval: 1 }), 1);
  assert.deepEqual(shown, ['Working', 'Waiting', 'Reviewing the result', 'Reviewing the result, 5 s', 'Working, 6 s']);
  for (const stage of ['queued', 'plan', 'detect', 'draw', 'check', 'repair', 'critique', 'retry']) assert.ok(STRINGS.zh[`stage.${stage}`], stage);
});

/* --------------------------------------------------------------- saving */
const project = { id: 'p1', name: 'Mito', rev: 3 };

test('a project deleted elsewhere is saved as a new one', async () => {
  const { dialog } = start('p#proj-current', 'div#version-list');
  Object.assign(state, { project });
  state.editor.dirty = true;
  const calls = serve({ 'POST /api/projects': ({ name }) => [200, { id: 'p2', name, rev: 1 }] });
  const saved = saveProject();
  await wait(10);
  assert.match(dialog.textContent, /"Mito" was deleted/);
  press(dialog, 'Save');
  await saved;
  assert.deepEqual(state.project, { id: 'p2', name: 'Mito', rev: 1 });
  assert.equal(calls.filter((c) => c.method === 'POST').length, 1);
});

test('a version conflict offers a copy, and the copy gets its name', async () => {
  const { dialog } = start('p#proj-current', 'div#version-list');
  Object.assign(state, { project });
  state.editor.dirty = true;
  serve({
    'PUT /api/projects/p1': () => [409, { error: { code: 'conflict', message: 'x' } }],
    'POST /api/projects': ({ name }) => [200, { id: 'p3', name, rev: 1 }],
  });
  const saved = saveProject();
  await wait(10);
  assert.match(dialog.textContent, /another window/);
  assert.deepEqual(buttons(dialog), ['Cancel', 'Open the other version', 'Overwrite with mine', 'Save a copy']);
  press(dialog, 'Save a copy');
  await wait(10);
  press(dialog, 'Save');
  await saved;
  assert.equal(state.project.name, 'Mito (copy)');
});

test('duplicating and deleting a project keep the keyboard in the list and say what happened', async () => {
  const page = start('div#project-list', 'button#proj-refresh');
  let projects = [{ id: 'a', name: 'A', rev: 1 }, { id: 'b', name: 'B', rev: 1 }];
  serve({
    'GET /api/projects': () => [200, { projects }],
    'POST /api/projects/b/duplicate': () => { projects = [{ id: 'c', name: 'B (copy)', rev: 1 }, ...projects]; return [200, { id: 'c' }]; },
    'DELETE /api/projects/a': () => { projects = projects.filter((p) => p.id !== 'a'); return [200, {}]; },
  });
  await refresh();
  const card = (id) => page['project-list'].querySelector(`[data-project=${id}]`);
  const focused = () => document.activeElement.closest('.card')?.dataset.project;
  press(card('b'), 'Duplicate');
  await wait(20);
  assert.equal(focused(), 'c');
  assert.match(page.toast.textContent, /Duplicated "B"/);
  press(card('a'), 'Delete');
  assert.ok(page.dialog.querySelector('.primary').classList.contains('danger'));
  page.dialog.querySelector('.primary').click();
  await wait(20);
  assert.equal(focused(), 'b');
  assert.match(page.toast.textContent, /Deleted "A"/);
});

/* ------------------------------------------------------------- keyboard */
test('the field being typed in hands over its value before a save', async () => {
  const page = start('textarea#note', 'div#canvas-wrap');
  let kept = '';
  page.note.value = 'typed';
  page.note.addEventListener('blur', () => { kept = page.note.value; });
  page.note.focus();
  assert.equal(await commitField(), true);
  assert.equal(kept, 'typed');
  assert.equal(document.activeElement, page.note);
  page.note.blur();
  assert.equal(await commitField(), false);
});

test('Ctrl+S and Ctrl+E work on the chart page, and say so where there is nothing to save', async () => {
  const page = start('button#open-palette', 'button#plot-project-save', 'button#save-project', 'div#plot-toolbar');
  const used = [];
  const svg = new FakeElement('button');
  svg.className = 'primary';
  svg.setAttribute('data-chart-action', '');
  page['plot-toolbar'].append(svg);
  for (const [button, name] of [[page['plot-project-save'], 'chart'], [page['save-project'], 'figure'], [svg, 'export']]) button.addEventListener('click', () => used.push(name));
  setupPalette(() => {});
  const ctrl = async (key) => { const e = event('keydown', { key, ctrlKey: true }); window.dispatchEvent(e); await wait(); return e.defaultPrevented; };
  document.body.dataset.tab = 'plot';
  assert.ok(await ctrl('s') && await ctrl('e'));
  document.body.dataset.tab = 'draw';
  await ctrl('s');
  assert.deepEqual(used, ['chart', 'export', 'figure']);
  document.body.dataset.tab = 'settings';
  assert.ok(await ctrl('s'));
  assert.match(page.toast.textContent, /not available/);
});

test('the palette groups what it lists and says when nothing matches', async () => {
  globalThis.fwAppearance = { BACKDROPS: { light: [], dark: [] } };
  const { dialog } = start();
  openPalette(() => {});
  const [input, list, news] = [dialog.querySelector('#palette-input'), dialog.querySelector('#palette-list'), dialog.querySelector('[role=status]')];
  assert.deepEqual(list.querySelectorAll('[role=group]').map((g) => g.getAttribute('aria-label')), ['Actions', 'Go to']);
  assert.match(news.textContent, /^Results: \d+$/);
  input.value = 'zzzz';
  input.dispatchEvent(new Event('input'));
  assert.equal(input.getAttribute('aria-expanded'), 'false');
  assert.equal(news.textContent, STRINGS.en['cmd.none']);
  assert.ok(list.hidden && !list.contains(news));
  dialog.dispatchEvent(event('keydown', { key: 'Escape' }));
});

test('shortcuts are written the way a Mac writes them', () => {
  assert.equal(macLabel('Undo (Ctrl+Z)'), 'Undo (⌘Z)');
  assert.equal(macLabel('重做 (Ctrl+Shift+Z)'), '重做 (⇧⌘Z)');
  assert.equal(macLabel('Select (V)'), 'Select (V)');
  assert.deepEqual([keyName('Ctrl', true), keyName('Ctrl', false)], ['⌘', 'Ctrl']);
});

/* ---------------------------------------------------------------- files */
test('dropped files open once and out loud, and only when they come from outside', async () => {
  globalThis.DataTransfer = class { files = []; items = { add: (f) => this.files.push(f) }; };
  const page = start('input#table-file');
  document.body.dataset.tab = 'plot';
  const opened = [];
  page['table-file'].addEventListener('change', () => opened.push(page['table-file'].files[0].name));
  setupDrops();
  const veil = document.getElementById('drop-veil');
  const send = (type, ...names) => { const e = event(type, { dataTransfer: { types: ['Files'], files: names.map((name) => ({ name, type: '' })) } }); window.dispatchEvent(e); return e; };
  // A thumbnail dragged within the page looks like a file to the browser.
  window.dispatchEvent(new Event('dragstart'));
  send('dragenter');
  assert.ok(veil.classList.contains('hidden'));
  assert.ok(send('drop', 'thumb.csv').defaultPrevented);
  window.dispatchEvent(new Event('dragend'));
  // Behind a dialog there is nothing to drop on.
  page.dialog.open = true;
  send('dragenter');
  assert.ok(veil.classList.contains('hidden'));
  assert.equal(send('dragover').dataTransfer.dropEffect, 'none');
  send('drop', 'blocked.csv');
  await wait(5);
  assert.deepEqual(opened, []);
  page.dialog.open = false;
  send('dragenter');
  assert.ok(!veil.classList.contains('hidden'));
  send('drop', 'a.csv', 'b.csv');
  await wait(5);
  assert.deepEqual(opened, ['a.csv']);
  assert.match(page.toast.textContent, /Only one file.*"a\.csv"/);
});

test('a JSON file is a figure by its content, wherever the nodes are, or by its name', () => {
  const late = JSON.stringify({ history: 'x'.repeat(9000), nodes: [{ id: 'a' }] });
  assert.equal(routeFile({ name: 'x.json' }, 'draw', late), 'import-file');
  assert.equal(routeFile({ name: 'x.figwright.json' }, 'draw', ''), 'import-file');
  assert.equal(routeFile({ name: 'x.json' }, 'draw', '[{"nodes": 3, "dose": 1}]'), 'table-file');
  assert.equal(routeFile({ name: 'x.json' }, 'draw', JSON.stringify({ app: 'figwright-chart', nodes: [] })), 'table-file');
});

test('a thumbnail taller than wide is marked, so that it is not shown as a sliver', () => {
  const thumb = new FakeElement('span');
  thumb.className = 'thumb';
  const img = new FakeElement('img');
  thumb.append(img);
  for (const [naturalWidth, naturalHeight, tall] of [[520, 1031, true], [766, 449, false]]) {
    markTall({ target: Object.assign(img, { naturalWidth, naturalHeight }) });
    assert.equal(thumb.classList.contains('tall'), tall);
  }
});

/* ----------------------------------------------------------- print size */
test('a chart keeps its true width on paper, and its lettering is checked at the size it prints', () => {
  start();
  const wide = scene({ width: 1200, height: 900 });
  const ed = { scene: wide, placeImage(href, w, h) { const node = { id: 'img', type: 'image', href, w, h }; wide.nodes.push(node); return node; } };
  // 85 mm wide, for a figure of 183 mm. The server gives sizes in pixels, 96 to the inch.
  const node = placeChart(ed, { image: 'data:image/png;base64,', width: (85 / 25.4) * 96, height: (67 / 25.4) * 96, smallest_pt: 7 });
  near((node.w / wide.width) * 183, 85);
  near(legibility(wide, 183).min, 7);
  assert.deepEqual(legibility(wide, 183).small, []);
  // The same chart on a figure printed in one column, and one made smaller by hand.
  near(legibility(wide, 89).min, (7 * 89) / 183);
  assert.deepEqual(legibility(wide, 89).small, ['img']);
  node.w /= 2;
  near(legibility(wide, 183).min, 3.5);
});

test('pictures whose lettering nobody measured are named instead of passed', () => {
  start();
  const text = { id: 'a', type: 'rect', text: 'A', fontSize: 30 };
  const picture = { id: 'p', type: 'image', href: 'data:image/png;base64,', w: 10, h: 10 };
  assert.match(letteringNote(scene({ nodes: [text] }), 183).hint, /^All text is at least 5 pt\.$/);
  assert.match(letteringNote(scene({ nodes: [text, picture] }), 183).hint, /not checked/);
  assert.match(letteringNote(scene({ nodes: [text, picture] }), 183).text, /outside pictures/);
  assert.equal(letteringNote(scene({ nodes: [picture] }), 183).text, 'Text in pictures not checked');
  assert.equal(letteringNote(scene({ nodes: [text, { ...picture, href: '' }] }), 183).text, letteringNote(scene({ nodes: [text] }), 183).text);
});

test('the printed size is only claimed when the zoom reached it', () => {
  const { status } = start();
  Object.assign(state.editor, { scene: scene({ width: 80 }), zoom: 1, setZoom(z) { this.zoom = Math.min(6, z); } });
  showAtPrintSize();
  assert.match(status.textContent, /stops at 600%/);
  state.editor.scene = scene();
  showAtPrintSize();
  assert.match(status.textContent, /about as large/);
});

test('every format is asked for at the printed width', async () => {
  const { dialog } = start();
  URL.createObjectURL = () => 'blob:x';
  const calls = serve({ 'POST /api/export': () => [200, {}] });
  for (const [format, field] of [['svg', 'print_width_mm'], ['pptx', 'print_width_mm'], ['png', 'width_mm']]) {
    exportDialog(scene());
    dialog.querySelector(`[data-v=${format}]`).click();
    const size = dialog.querySelector('select');
    assert.ok(!size.closest('fieldset').classList.contains('hidden'), format);
    size.value = 'single';
    size.dispatchEvent(new Event('change'));
    press(dialog, 'Export');
    await wait(10);
    assert.equal(calls.at(-1).body.format, format);
    assert.equal(calls.at(-1).body[field], 89);
  }
});

test('the vector page is as large as the printed figure', async () => {
  start('div#print-root');
  const printing = new Promise((resolve) => { window.print = resolve; });
  printVector(scene(), 89);
  await printing;
  assert.match(document.head.textContent, /@page \{ size: 89\.0mm 44\.5mm;/);
});

/* ------------------------------------------------------------- language */
test('the browser chooses the language until the user does', () => {
  assert.equal(firstLang({ lang: 'zh', lang_chosen: false }, 'en-US'), 'en');
  assert.equal(firstLang({ lang: 'zh', lang_chosen: false }, 'zh-TW'), 'zh');
  assert.equal(firstLang({ lang: 'zh', lang_chosen: true }, 'en-US'), 'zh');
  assert.equal(firstLang({ lang: 'en' }, 'zh-CN'), 'en');
});

test('the example button fills in a whole request', () => {
  const meta = { kinds: ['flowchart', 'poster'], examples: { flowchart: { en: 'Collect samples. Extract RNA.' }, poster: { en: 'Poster. Title: Sleep.', zh: '海报。标题：睡眠。' } } };
  assert.deepEqual(exampleFor(meta, 'flowchart', 'en'), { kind: 'flowchart', text: 'Collect samples. Extract RNA.' });
  assert.deepEqual(exampleFor(meta, 'auto', 'en', () => 0.99), { kind: 'poster', text: 'Poster. Title: Sleep.' });
  assert.deepEqual(exampleFor(meta, 'auto', 'zh', () => 0), { kind: 'poster', text: '海报。标题：睡眠。' }, 'only kinds that have one');
  assert.equal(exampleFor(meta, 'flowchart', 'zh').text, '');
});

test('saving has one name in Chinese', () => {
  for (const [key, text] of Object.entries(STRINGS.zh)) assert.doesNotMatch(text, /存档/, key);
});
