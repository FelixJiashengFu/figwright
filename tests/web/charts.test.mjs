/* The chart page and the PRISMA form, as far as they can be tested without a browser. */
import test from 'node:test';
import assert from 'node:assert/strict';

import { openPage, serve, wait } from './dom-shim.mjs';
import { pictureDpi, updatedPicture } from '../../src/figwright/web/chart-to-canvas.js';
import { state } from '../../src/figwright/web/core/state.js';
import { setLang } from '../../src/figwright/web/i18n.js';
import { say } from '../../src/figwright/web/notes.js';
import { setupPlot } from '../../src/figwright/web/plot.js';
import { forestColumns } from '../../src/figwright/web/plot-kinds.js';
import { currentPreset, sizePresets } from '../../src/figwright/web/plot-print.js';
import { isIdColumn, kindColumns, startChart, startNote } from '../../src/figwright/web/plot-start.js';
import { analysisTables, chartSummary } from '../../src/figwright/web/plot-stats.js';
import { prismaProblems, warnedField } from '../../src/figwright/web/prisma-form.js';

const inChinese = (work) => { setLang('zh'); try { work(); } finally { setLang('en'); } };

/** A table as the server describes it: `[name, type, distinct values, values to filter by]`. */
const table = (rows, ...columns) => ({
  rows,
  columns: columns.map(([name, type, unique, examples = []]) => ({ name, type, unique, examples: examples.map(String) })),
  filter_options: Object.fromEntries(columns.map(([name, type, , values = []]) => [name, { type, values: values.map(String) }])),
});

test('the server decides whether a table opens as a survival, dose-response or forest plot', () => {
  const patients = table(120, ['patient_id', 'text', 120], ['ECOG status', 'number', 2, [0, 1]],
    ['arm', 'text', 2, ['Drug', 'Placebo']], ['os_months', 'number', 61], ['death', 'number', 2, [0, 1]]);
  const { spec, why } = startChart({ ...patients, start: { kind: 'survival', columns: ['os_months', 'death', 'arm'] } });
  assert.deepEqual(spec, { kind: 'survival' }, 'columns sent from here would count as chosen, and the note that asks to check them would be lost');
  assert.match(startNote({ why }, 'en'), /"os_months", "death", "arm"\. Check them/);
  assert.match(startNote({ why }, 'zh'), /「os_months」、「death」、「arm」。请核对/);
});

test('without a word from the server no column name makes a table a medical chart', () => {
  const names = [['OS_months', 'death', 'arm'], ['dose', 'viability', 'compound'], ['Control', 'Low', 'High'], ['HR', 'lower', 'upper']];
  for (const [one, two, three] of names) {
    const lab = table(30, [one, 'number', 20], [two, 'number', 2, [0, 1]], [three, 'number', 20]);
    for (const start of [null, undefined]) assert.deepEqual(startChart({ ...lab, start }), { spec: {} });
  }
});

test('a column of IDs is neither a group nor a measurement', () => {
  const lab = table(90, ['编号', 'text', 90], ['组别', 'text', 3], ['血红蛋白', 'number', 70]);
  const { spec, skipped } = startChart(lab);
  assert.deepEqual(spec, { kind: 'bar', x: '组别', y: ['血红蛋白'] });
  assert.deepEqual(skipped, ['编号']);
  assert.deepEqual(kindColumns(lab, 'box'), { kind: 'box', x: '组别', y: ['血红蛋白'] });
  assert.equal(isIdColumn({ name: 'value', type: 'number', unique: 90, examples: ['1.5'] }, 90), false);

  const numbers = table(90, ['sample id', 'text', 90], ['IL6', 'number', 80], ['CRP', 'number', 85]);
  assert.deepEqual(startChart(numbers).choices, ['scatter', 'hist']);
  assert.deepEqual(kindColumns(numbers, 'scatter'), { kind: 'scatter', x: 'IL6', y: ['CRP'] });
});

test('an unfinished set of forest columns keeps every column in its own place', () => {
  const failed = { y: [] };
  const lowFirst = forestColumns(failed, 1, 'lower');
  assert.deepEqual(lowFirst, { y: [], limits: [null, 'lower', null] });
  const two = forestColumns({ ...failed, ...lowFirst }, 0, 'or');
  assert.deepEqual(two.limits, ['or', 'lower', null]);
  assert.deepEqual(forestColumns({ ...failed, ...two }, 2, 'upper'), { y: ['or', 'lower', 'upper'], limits: undefined });
  assert.deepEqual(forestColumns({ y: ['or', 'lower', 'upper'] }, 1, null), { y: [], limits: undefined }, '"auto" matches all three again');
});

test('chart presets have the widths of the canvas and the exports, and the one in use is shown', () => {
  const presets = sizePresets([{ id: 'single', mm: 89, label: 'Single' }, { id: 'onehalf', mm: 120, label: '1.5' }, { id: 'double', mm: 183, label: 'Double' }]);
  assert.deepEqual(presets.map((p) => [p.id, Math.round(p.patch.width * 25.4)]), [['single', 89], ['double', 183]]);
  const single = presets[0].patch;
  assert.equal(currentPreset({}, presets), 'default');
  assert.equal(currentPreset({ ...single, width: Number(single.width.toFixed(4)) }, presets), 'single');
  assert.equal(currentPreset({ ...single, height: 4 }, presets), '');
});

test('a chart goes to the canvas at 600 dpi unless the picture would be refused', () => {
  assert.equal(pictureDpi({ width: 3.5, height: 2.6 }), 600);
  const huge = pictureDpi({ width: 20, height: 20 });
  assert.ok(huge * 20 <= 16000 && (huge * 20) ** 2 <= 80e6);
});

test('updating a chart on the canvas keeps the scale it was given there', () => {
  const node = { w: 445, h: 335, x: 7 };
  const next = updatedPicture(node, { w: 89, h: 67 }, { href: 'data:b', made: { w: 183, h: 122 }, pt: 6, text: 'Survival' });
  assert.deepEqual(next, { href: 'data:b', text: 'Survival', print: { w: 183, h: 122, pt: 6 }, w: 915, h: 610 });
  assert.equal(updatedPicture(node, { w: 89, h: 67 }, { made: { w: 89, h: 67 }, pt: null }).print, undefined, 'unmeasured lettering is not reported as 0 pt');
});

test('a finished chart is announced with its kind and its groups', () => inChinese(() => {
  assert.equal(chartSummary({ spec: { kind: 'survival' }, analysis: { kind: 'survival', groups: [{}, {}] } }), '生存曲线，2 组');
}));

test('what a chart left out or put together is said in Chinese as well', () => inChinese(() => {
  assert.equal(say("the comma in 'OD450', 'Dose' was read as the decimal sign: 0,452 is 0.452; if it separates thousands, take the commas out of the numbers"),
    '「OD450、Dose」里的逗号按小数点读取：0,452 就是 0.452；如果逗号是千位分隔符，请去掉逗号');
  assert.equal(say("rows that differ in 'Time' were drawn together in one curve; if they are not repeats of the same measurement, filter the table to one of them, or choose that column as the compound"),
    '「Time」不同的行画成了同一条曲线；如果它们不是同一项测量的重复，请筛选出其中一种，或把这一列选为化合物列');
  assert.equal(say("in 'Status (0=dead, 1=alive)', 0 was read as the event and 1 as censored"), '「Status (0=dead, 1=alive)」里，0 按事件读取，1 按删失读取');
  assert.equal(say("in 'Death', Yes was read as the event; no row is censored"), '「Death」里，Yes 按事件读取；没有删失的行');
}));

test('results are punctuated for the language they are in', () => {
  const analysis = {
    kind: 'survival', groups: [{ name: 'A', n: 21, events: 9, median: 23, low: 13, high: null }],
    logrank: { chi2: 16.79, df: 1, p: 0.00004 },
  };
  const zh = JSON.stringify(analysisTables(analysis, 'zh'));
  assert.ok(zh.includes('（13 至 未达到）'), zh);
  assert.ok(JSON.stringify(analysisTables(analysis, 'en')).includes('(13 to not reached)'));
});

const FIELDS = [
  { id: 'identified', kind: 'sources', label: { en: 'Records identified from', zh: '检索获得的记录' } },
  { id: 'duplicates', kind: 'count', label: { en: 'Duplicate records removed', zh: '重复记录' } },
  { id: 'included_studies', kind: 'count', label: { en: 'Studies included in review', zh: '纳入研究' } },
];

test('a PRISMA entry that would be dropped is named with its control', () => {
  const problems = prismaProblems(FIELDS, { identified: [{ name: 'PubMed', n: '1.5' }, { name: ' ', n: 40 }, { name: '', n: '' }], duplicates: -3, included_studies: '' });
  assert.deepEqual(problems.map((p) => p.at), ['identified:0:n', 'identified:1:name', 'duplicates']);
  assert.match(problems[0].text, /^PubMed: enter a whole number/);
  assert.match(problems[1].text, /the count 40 has no name/);
  assert.deepEqual(prismaProblems(FIELDS, { identified: [{ name: 'PubMed', n: 12 }], duplicates: 0, included_studies: '3' }), []);
});

test('a PRISMA warning points at its field and uses the words of the form', () => {
  assert.equal(warnedField(FIELDS, 'Duplicate records removed: 3 - 5 is negative; check the numbers.'), 'duplicates');
  assert.equal(warnedField(FIELDS, 'Studies included: 40 is more than the 30 reports left after exclusions.'), 'included_studies');
  assert.equal(warnedField(FIELDS, 'something else'), null);
  inChinese(() => {
    assert.equal(say('Reports sought for retrieval: expected 90 - 10 = 80, but 70 was given.'), '尝试获取全文的报告对不上：90 − 10 = 80，填的是 70。');
    assert.equal(say("PubMed: '-3' is not a usable count. Give a whole number of 0 or more."), '「PubMed」：「-3」不能当作数量，请填不小于 0 的整数。');
  });
});

function setupPlotPage() {
  setLang('en');
  const page = openPage(
    'div#plot-toolbar', 'button#plot-styles', 'input#table-file', 'button#table-paste-btn',
    'textarea#table-paste', 'select#sheet', 'div#table-preview', 'textarea#plot-ask',
    'button#plot-ask-go', 'div#chart', 'span#plot-caption', 'div#plot-spec', 'div#plot-stats',
  );
  state.meta = {
    default_theme: 'nature',
    themes: [{ id: 'nature', label: { en: 'Nature', zh: 'Nature' }, strong: ['#167564', '#d95f02'] }],
    templates: [],
    plot_kinds: ['bar', 'line', 'scatter', 'box', 'violin', 'hist', 'heatmap', 'volcano'],
    plot_errors: ['sem', 'sd', 'ci'],
    plot_palettes: ['theme', 'okabe'],
    sizes: { en: [{ id: 'single', mm: 89, label: 'Single' }], zh: [{ id: 'single', mm: 89, label: '单栏' }] },
  };
  state.editor = { scene: null };
  setupPlot();
  return page;
}

function ambiguousTable(tableId, idCol, numA, numB) {
  return {
    table_id: tableId,
    rows: 90,
    sheets: ['Sheet1'],
    notes: [],
    columns: [
      { name: idCol, type: 'text', unique: 90, rows: 90, examples: ['G1', 'G2'] },
      { name: numA, type: 'number', unique: 85, rows: 90, examples: ['1.2', '-2.4'] },
      { name: numB, type: 'number', unique: 88, rows: 90, examples: ['0.01', '0.0005'] },
    ],
    preview: { columns: [idCol, numA, numB], rows: [['G1', '1.2', '0.01']] },
    filter_options: {},
  };
}

async function until(check, timeout = 1500) {
  const deadline = Date.now() + timeout;
  while (!check()) {
    if (Date.now() > deadline) throw new Error('timed out waiting for condition');
    await wait(15);
  }
}

async function pasteTable(page, csv = 'id,a,b\n1,2,3') {
  page['table-paste'].value = csv;
  page['table-paste'].nextElementSibling.click();
  await wait(20);
}

test('an accepted chart prompt clears plot.start, renders the suggested chart, and shows full settings', async () => {
  const page = setupPlotPage();
  const suggested = { kind: 'volcano', x: 'log2FC', y: ['p_value'], label: 'gene_id' };
  const calls = serve({
    'POST /api/plot/table': () => [200, ambiguousTable('tbl-volcano', 'gene_id', 'log2FC', 'p_value')],
    'POST /api/plot/suggest': () => [200, { job: 'job-volcano' }],
    'GET /api/jobs/job-volcano': () => [200, {
      status: 'done',
      result: { spec: suggested, info: { notes: ['Switched to volcano plot'] } },
    }],
    'POST /api/plot/render': ({ spec }) => [200, {
      spec,
      svg: '<svg data-kind="volcano"><g /></svg>',
      caption: { en: 'Volcano plot.', zh: '火山图。' },
      notes: [],
      stats: null,
      analysis: null,
    }],
  });

  await pasteTable(page);
  assert.ok(page.chart.querySelector('.plot-choices'), 'ambiguous table opens with Choose a chart card');
  assert.equal(page['plot-ask-go'].disabled, false, 'prompt submit button stays enabled');
  assert.equal(page['plot-spec'].querySelector('#plot-x-field'), null, 'chart settings stay hidden while choices are active');
  assert.equal(calls.filter((c) => c.path === '/api/plot/render').length, 0);

  page['plot-ask'].value = 'draw a volcano plot';
  page['plot-ask-go'].click();
  await until(() => calls.some((c) => c.path === '/api/plot/render') && page['plot-ask'].value === '');
  await wait(20);

  const renders = calls.filter((c) => c.path === '/api/plot/render');
  assert.equal(renders.length, 1, 'render runs once after accepting the suggestion');
  assert.deepEqual(renders[0].body.spec, suggested);
  assert.equal(page.chart.querySelector('.plot-choices'), null, 'Choose a chart card is replaced by the rendered SVG');
  assert.match(page.chart.innerHTML, /<svg data-kind="volcano">/);
  assert.equal(page['plot-ask'].value, '');
  assert.ok(page['plot-spec'].querySelector('#plot-x-field'), 'full chart settings appear once plot.start clears');
  assert.ok(page['plot-spec'].querySelector('#plot-fc_threshold-field'), 'volcano-specific settings appear');
  assert.doesNotMatch(page['plot-spec'].textContent, /looks like a row number or ID/, 'stale startNote is cleared');
});

test('failed or superseded chart prompts leave plot.start and the choice card intact', async () => {
  const page = setupPlotPage();
  let tableCount = 0;
  let releaseJob;
  let suggestMode = 'fail';
  const calls = serve({
    'POST /api/plot/table': () => {
      tableCount += 1;
      return [200, tableCount === 1
        ? ambiguousTable('tbl-1', 'sample_id', 'IL6', 'CRP')
        : ambiguousTable('tbl-2', 'patient_id', 'AST', 'ALT')];
    },
    'POST /api/plot/suggest': () => (suggestMode === 'fail'
      ? [500, { error: { code: 'suggest_failed', message: 'Could not interpret prompt' } }]
      : [200, { job: 'job-stale' }]),
    'GET /api/jobs/job-stale': () => new Promise((resolve) => {
      releaseJob = () => resolve([200, {
        status: 'done',
        result: { spec: { kind: 'scatter', x: 'IL6', y: ['CRP'] }, info: { notes: [] } },
      }]);
    }),
    'POST /api/plot/render': ({ spec }) => [200, {
      spec, svg: '<svg />', caption: { en: 'Chart.', zh: '图。' }, notes: [], stats: null, analysis: null,
    }],
  });

  await pasteTable(page, 'sample_id,IL6,CRP\nS1,1,2');
  assert.ok(page.chart.querySelector('.plot-choices'));

  // 1. Failed /api/plot/suggest must keep plot.start.choices and the choice card intact.
  page['plot-ask'].value = 'make a scatter plot';
  page['plot-ask-go'].click();
  await wait(20);
  assert.ok(page.chart.querySelector('.plot-choices'), 'choice card remains after failed suggest');
  assert.equal(page['plot-spec'].querySelector('#plot-x-field'), null);
  assert.equal(calls.filter((c) => c.path === '/api/plot/render').length, 0);

  // 2. An in-flight suggest superseded by a newer table load must not clear the new table's plot.start.
  suggestMode = 'defer';
  page['plot-ask'].value = 'make a scatter plot';
  page['plot-ask-go'].click();
  await until(() => Boolean(releaseJob));

  await pasteTable(page, 'patient_id,AST,ALT\nP1,10,20');
  assert.ok(page.chart.querySelector('.plot-choices'), 'new ambiguous table shows Choose a chart card');

  releaseJob();
  await wait(30);
  assert.ok(page.chart.querySelector('.plot-choices'), 'stale suggest response leaves new table choice card intact');
  assert.equal(page['plot-spec'].querySelector('#plot-x-field'), null);
  assert.equal(calls.filter((c) => c.path === '/api/plot/render').length, 0);
});

