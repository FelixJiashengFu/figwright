/* The pure logic behind the workbench: print size, drafts, drops, palette, PRISMA rows, chart kinds. */
import test from 'node:test';
import assert from 'node:assert/strict';

import { columnSpans, legibility, printHeight, printZoom, tickSteps, toPoints } from '../../src/figwright/web/print-size.js';
import { ago, sortDrafts } from '../../src/figwright/web/draft.js';
import { routeFile } from '../../src/figwright/web/drops.js';
import { rank, score } from '../../src/figwright/web/palette.js';
import { prismaContent } from '../../src/figwright/web/prisma-form.js';
import { hasOwnFields, kindPatch } from '../../src/figwright/web/plot-kinds.js';
import { analysisTables } from '../../src/figwright/web/plot-stats.js';
import { setLang } from '../../src/figwright/web/i18n.js';
import { say } from '../../src/figwright/web/notes.js';

const near = (a, b, tolerance = 1e-6) => assert.ok(Math.abs(a - b) < tolerance, `${a} is not ${b}`);
const scene = (over = {}) => ({ width: 1000, height: 500, style: { fontSize: 16 }, nodes: [], edges: [], ...over });

test('print size is plain proportion', () => {
  assert.equal(printHeight(scene(), 183), 91.5);
  near(toPoints(1000, scene(), 25.4), 72); // one inch across is 72 pt
  near(printZoom(scene(), 25.4), 0.096); // and 96 CSS pixels
});

test('legibility names the lettering below the limit and ignores what is not printed', () => {
  const s = scene({
    nodes: [
      { id: 'big', type: 'rect', text: 'A', fontSize: 40 }, { id: 'small', type: 'rect', text: 'B', fontSize: 10 },
      { id: 'note', type: 'note', text: 'only for me', fontSize: 4 }, { id: 'gone', type: 'rect', text: 'x', fontSize: 2, hidden: true },
      { id: 'blank', type: 'rect', text: '  ', fontSize: 2 },
    ],
    edges: [{ id: 'e', from: 'big', to: 'small', label: 'yes', fontSize: 11 }],
  });
  const { min, small } = legibility(s, 89);
  near(min, toPoints(10, s, 89));
  assert.deepEqual(small, ['small', 'e']);
  assert.deepEqual(legibility(s, 500).small, []);
  assert.deepEqual(legibility(scene(), 89), { min: null, small: [] });
});

test('ruler ticks stay readable at any zoom, and fine marks divide the numbered ones', () => {
  for (let zoom = 0.02; zoom < 80; zoom *= 1.3) {
    const { minor, major } = tickSteps(zoom);
    assert.equal(major % minor, 0);
    if (major < 500) assert.ok(major * zoom >= 46);
  }
});

test('column guides follow the journal page', () => {
  assert.deepEqual(columnSpans(89), [[0, 89]]);
  assert.deepEqual(columnSpans(183), [[0, 89], [94, 183]]);
  assert.deepEqual(columnSpans(120), [[0, 89], [94, 120]]);
  assert.deepEqual(columnSpans(254), []); // a slide has no text columns
});

test('drafts of open tabs are left alone; old and empty ones are cleared', () => {
  const now = Date.UTC(2026, 11, 24);
  const day = 86400e3;
  const drawn = { nodes: [{}] };
  const { offer, drop } = sortDrafts([
    { id: 'open', savedAt: now, scene: drawn }, { id: 'older', savedAt: now - 2 * day, scene: drawn },
    { id: 'newer', savedAt: now - day, scene: drawn }, { id: 'ancient', savedAt: now - 400 * day, scene: drawn },
    { id: 'empty', savedAt: now - day, scene: { nodes: [] } },
  ], ['open'], now);
  assert.deepEqual(offer.map((d) => d.id), ['newer', 'older']);
  assert.deepEqual(drop.sort(), ['ancient', 'empty']);
});

test('draft ages read naturally', () => {
  assert.equal(ago(5e3, 'zh'), '刚刚');
  assert.equal(ago(5e3, 'en'), 'just now');
  assert.equal(ago(5 * 60e3, 'en'), '5 minutes ago');
  assert.equal(ago(3 * 86400e3, 'en'), '3 days ago');
});

test('dropped files reach the input that can read them', () => {
  const cases = [
    [{ name: 'a.csv' }, 'draw', 'table-file'], [{ name: 'A.XLSX' }, 'draw', 'table-file'],
    [{ name: 'fig.svg' }, 'plot', 'import-file'], [{ name: 'gel.tif' }, 'image', 'lab-file'], [{ name: 'gel.png' }, 'draw', 'import-file'],
    [{ name: 'notes.txt' }, 'draw', 'source-file'], [{ name: 'notes.txt' }, 'plot', 'table-file'], [{ name: 'setup.exe' }, 'draw', null],
  ];
  for (const [file, tab, want] of cases) assert.equal(routeFile(file, tab), want, `${file.name} on ${tab}`);
  assert.equal(routeFile({ name: 'x.json' }, 'draw', '{"app": "figwright-chart"'), 'table-file');
  assert.equal(routeFile({ name: 'x.json' }, 'plot', '{"app":"figwright","nodes":['), 'import-file');
});

test('the palette ranks the start of a title above the middle, and needs every word', () => {
  const entries = [
    { label: 'Export as picture', words: 'png' }, { label: 'Pie chart' }, { label: 'Open a picture' }, { label: 'Picture workshop', first: true },
  ];
  assert.deepEqual(rank('picture', entries).map((e) => e.label), ['Picture workshop', 'Open a picture', 'Export as picture']);
  assert.equal(score('picture chart', entries[0]), 0);
  assert.ok(score('png', entries[0]) > 0);
  assert.deepEqual(rank('  ', entries), [entries[3]]);
});

test('PRISMA rows keep their names and numbers', () => {
  const fields = [{ id: 'sources', kind: 'sources' }, { id: 'excluded', kind: 'reasons' }, { id: 'screened', kind: 'number' }, { id: 'sought', kind: 'number' }];
  const content = prismaContent(fields, {
    sources: [{ name: ' PubMed ', n: '820' }, { name: '', n: '5' }, { name: 'Embase', n: '' }],
    excluded: [], screened: '0', sought: '',
  });
  assert.deepEqual(content, { sources: [{ name: 'PubMed', n: 820 }, { name: 'Embase' }], screened: 0 });
});

test('moving to a chart with its own fields lets the table be matched afresh', () => {
  assert.deepEqual(kindPatch('bar', 'box'), { kind: 'box' });
  for (const [from, to] of [['bar', 'survival'], ['forest', 'line']]) {
    const sent = JSON.parse(JSON.stringify({ x: 'a', y: ['b'], fit: false, palette: 'okabe', ...kindPatch(from, to) }));
    assert.deepEqual(sent, { palette: 'okabe', kind: to });
  }
  assert.ok(hasOwnFields('dose') && !hasOwnFields('scatter'));
});

test('statistics tables say when a value was not reached or not determined', () => {
  const [survival] = analysisTables({
    kind: 'survival', logrank: { chi2: 16.793, df: 1, p: 4.2e-5 },
    hr: { of: 'B', to: 'A', hr: 0.2076, low: 0.0925, high: 0.466, p: 1e-4 },
    groups: [{ name: 'A', n: 21, events: 21, median: 8, low: 4, high: 11 }, { name: 'B', n: 21, events: 9, median: 23, low: 13, high: null }, { name: 'C', n: 4, events: 0, median: null, low: null, high: null }],
  }, 'en');
  assert.deepEqual(survival.lines, ['Log-rank χ² = 16.79, df = 1, p < 0.0001', 'Hazard ratio, B to A: 0.21 (95% CI 0.09 to 0.47), p = 0.0001']);
  assert.deepEqual(survival.rows.map((r) => r[2]), ['8 (4 to 11)', '23 (13 to not reached)', 'not reached']);
  const [dose] = analysisTables({ kind: 'dose', curves: [{ name: 'X', trusted: false, ec50: 900, ec50_low: null, ec50_high: null, hill: 1, r2: 0.9 }] }, 'zh');
  assert.equal(dose.rows[0][1], '数据不足以确定');
  assert.deepEqual(analysisTables(null), []);
  assert.deepEqual(analysisTables({ kind: 'forest', pooled: null }), []);
});

test('engine messages of the new features are translated', () => {
  setLang('zh');
  const messages = [
    'Records screened: expected 736 - 410 = 326, but 1145 was given.', 'Included: 5 - 9 is negative; check the numbers.',
    "'status' is coded 1 and 2; 2 was read as the event and 1 as censored", '3 row(s) without a time, an event status or a group were left out',
    'the data do not determine the EC50 of Drug B: the curve needs doses that reach both plateaus', 'the fitted IC50 (412) lies outside the tested doses, so it is not marked',
    "The estimate for 'Smith 2001' is not inside its own limits. Check which columns hold the estimate, the lower and the upper limit.",
  ];
  for (const text of messages) assert.match(say(text), /[\u4e00-\u9fff]/, text);
  setLang('en');
  assert.equal(say(messages[0]), messages[0]);
});
