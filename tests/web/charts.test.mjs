/* The chart page and the PRISMA form, as far as they can be tested without a browser. */
import test from 'node:test';
import assert from 'node:assert/strict';

import { pictureDpi, updatedPicture } from '../../src/figwright/web/chart-to-canvas.js';
import { setLang } from '../../src/figwright/web/i18n.js';
import { say } from '../../src/figwright/web/notes.js';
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

test('a patient list opens as a survival plot, by follow-up time and never by age or hospital number', () => {
  const patients = table(120, ['patient_id', 'text', 120], ['age_years', 'number', 48], ['sex', 'text', 2, ['F', 'M']],
    ['arm', 'text', 2, ['Drug', 'Placebo']], ['os_months', 'number', 61], ['death', 'number', 2, [0, 1]]);
  const { spec, why } = startChart(patients);
  assert.deepEqual(spec, { kind: 'survival', x: 'os_months', y: ['death'], group: 'arm' });
  assert.match(startNote({ why }, 'en'), /"os_months", "death", "arm"\. Check them/);
  assert.match(startNote({ why }, 'zh'), /「os_months」、「death」、「arm」。请核对/);

  const chinese = table(80, ['住院号', 'number', 80, [100231, 100232]], ['年龄', 'number', 40], ['随访时间', 'number', 50], ['结局', 'text', 2, ['存活', '死亡']]);
  assert.deepEqual(startChart(chinese).spec, { kind: 'survival', x: '随访时间', y: ['结局'] });
});

test('two states that do not say which one is the event are left to the reader', () => {
  const trial = table(60, ['AVAL', 'number', 40], ['CNSR', 'number', 2, ['0', '1']], ['TRTP', 'text', 2]);
  assert.equal(startChart(trial).spec.kind, 'survival');
  const unclear = table(60, ['time', 'number', 40], ['status', 'text', 2, ['A', 'B']]);
  assert.deepEqual(startChart(unclear), { spec: {} });
});

test('dose and forest tables open as their own kind', () => {
  assert.equal(startChart(table(30, ['dose', 'number', 8], ['viability', 'number', 29])).spec.kind, 'dose');
  assert.equal(startChart(table(30, ['time_h', 'number', 8], ['conc', 'number', 25])).spec.kind, undefined, 'a blood level over time is no dose');
  for (const names of [['复孔1', '复孔2', '复孔3'], ['OD1', 'OD2', 'OD3'], ['viability_1', 'viability_2']]) {
    const replicates = names.map((name) => [name, 'number', 29]);
    assert.deepEqual(startChart(table(30, ['dose', 'number', 8], ...replicates)).spec, { kind: 'dose', x: 'dose' }, 'the server pools the replicates');
  }
  assert.deepEqual(startChart(table(9, ['study', 'text', 9], ['or', 'number', 9], ['lower', 'number', 9], ['upper', 'number', 9])).spec,
    { kind: 'forest', y: ['or', 'lower', 'upper'] });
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
