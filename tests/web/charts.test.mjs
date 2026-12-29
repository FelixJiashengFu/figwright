/* The chart page and the PRISMA form, as far as they can be tested without a browser. */
import test from 'node:test';
import assert from 'node:assert/strict';

import { pictureDpi, updatedPicture } from '../../src/figwright/web/chart-to-canvas.js';
import { setLang } from '../../src/figwright/web/i18n.js';
import { say } from '../../src/figwright/web/notes.js';
import { forestColumns } from '../../src/figwright/web/plot-kinds.js';
import { currentPreset, sizePresets } from '../../src/figwright/web/plot-print.js';
import { isIdColumn, kindColumns, startChart, startNote } from '../../src/figwright/web/plot-start.js';
import { analysisTables, chartSummary, statsExportCount, volcanoCountsTable } from '../../src/figwright/web/plot-stats.js';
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

test('histogram distribution summaries and volcano counts format in English and Chinese', () => {
  const hist = {
    kind: 'hist', column: 'value', group_by: null, bins: 8,
    overall: { n: 50, bins: 8, min: 1, max: 10, mean: 5.5, sd: 2.1, median: 5.4, q25: 3.2, q75: 7.7 },
    groups: [],
  };
  const enHist = analysisTables(hist, 'en');
  assert.equal(enHist.length, 1);
  assert.equal(enHist[0].caption, 'Histogram distribution');
  assert.ok(enHist[0].rows.some(([k, v]) => k === 'Bins' && v === '8'));

  const groupedHist = { ...hist, group_by: 'arm', groups: [{ name: 'Ctrl', ...hist.overall, n: 25 }] };
  const zhHist = analysisTables(groupedHist, 'zh');
  assert.equal(zhHist[0].caption, '直方图分布摘要');
  assert.equal(zhHist[0].rows.length, 2);

  const vcEn = volcanoCountsTable({ up: 42, down: 29, not_significant: 1335 }, { fc_threshold: 1, p_threshold: 0.05 }, 'en');
  assert.equal(vcEn.caption, 'Volcano counts');
  assert.deepEqual(vcEn.rows.map((r) => [r.key, r.count]), [['up', 42], ['down', 29], ['ns', 1335]]);
  assert.equal(vcEn.threshold, '|log2FC| >= 1, p < 0.05');

  const vcZh = volcanoCountsTable({ up: 2, down: 1, not_significant: 5 }, { fc_threshold: 1.5, p_threshold: 0.01 }, 'zh');
  assert.equal(vcZh.caption, '火山图计数');
  assert.equal(statsExportCount({ counts: { up: 2, down: 1, not_significant: 5 } }), 3);
  assert.equal(statsExportCount({ analysis: groupedHist }), 2);
  assert.equal(statsExportCount({}), 0);
});
