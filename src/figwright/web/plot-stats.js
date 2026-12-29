/* The statistics panel of the chart tab: test results and the tables behind them. */

import { el } from './core/dom.js';
import { getLang, name } from './i18n.js';
import { sayAll } from './notes.js';

/** The tests as the Chinese caption names them (TESTS_ZH in plot.py). */
const TESTS_ZH = {
  "Welch's t-test": 'Welch t 检验',
  "Welch's t-test (Holm-adjusted)": 'Welch t 检验（经 Holm 校正）',
  'Mann-Whitney U test': 'Mann–Whitney U 检验',
  'Mann-Whitney U test (Holm-adjusted)': 'Mann–Whitney U 检验（经 Holm 校正）',
  'one-way ANOVA': '单因素方差分析',
  'Kruskal-Wallis': 'Kruskal–Wallis 检验',
  'one-way ANOVA with Tukey HSD': '单因素方差分析，事后用 Tukey HSD 比较',
  'one-way ANOVA with Tukey HSD (Holm-adjusted)': '单因素方差分析，事后用 Tukey HSD（经 Holm 校正）比较',
  'Kruskal-Wallis with Holm-corrected Mann-Whitney U tests': 'Kruskal–Wallis 检验，事后用经 Holm 校正的 Mann–Whitney U 检验比较',
};
const test = (text) => (getLang() === 'zh' && TESTS_ZH[text]) || text;

const num = (v, digits = 3) => (typeof v === 'number' && Number.isFinite(v) ? String(Number(v.toPrecision(digits))) : '—');
const pText = (p) => (typeof p !== 'number' ? 'p —' : p < 0.0001 ? 'p < 0.0001' : `p = ${p.toFixed(p < 0.01 ? 4 : 3)}`);

/** One line that says what was drawn, for a reader who cannot see the chart appear. */
export function chartSummary({ spec, analysis, facets }) {
  const zh = getLang() === 'zh';
  const kind = name('plotKind', spec.kind);
  const count = (n, cn, one, many) => (n ? (zh ? `，${n} ${cn}` : `, ${n} ${n === 1 ? one : many}`) : '');
  return kind + count(facets?.length, '个分面', 'panel', 'panels')
    + count(analysis?.kind === 'survival' && analysis.groups.length, '组', 'group', 'groups')
    + count(analysis?.kind === 'dose' && analysis.curves.length, '条曲线', 'curve', 'curves')
    + count(analysis?.kind === 'forest' && analysis.k, '项研究', 'study', 'studies');
}

/** The numbers of a survival, dose-response or forest plot as `{lines, caption, head, rows}` tables. */
export function analysisTables(analysis, lang = 'en') {
  if (!analysis) return [];
  const zh = lang === 'zh';
  const range = (low, high, open = '—') => `${low === null ? open : num(low)} ${zh ? '至' : 'to'} ${high === null ? open : num(high)}`;
  const bracket = (text) => (zh ? `（${text}）` : ` (${text})`);
  if (analysis.kind === 'survival') {
    const { logrank, hr } = analysis;
    const open = zh ? '未达到' : 'not reached';
    const lines = [];
    if (logrank) lines.push([`Log-rank χ² = ${num(logrank.chi2, 4)}`, `df = ${logrank.df}`, pText(logrank.p)].join(zh ? '，' : ', '));
    if (hr) {
      const who = zh ? `${hr.of} 相对 ${hr.to} 的风险比：` : `Hazard ratio, ${hr.of} to ${hr.to}: `;
      const d = hr.decimals ?? 2;
      lines.push(`${who}${hr.hr.toFixed(d)}${bracket(`95% CI ${hr.low.toFixed(d)} ${zh ? '至' : 'to'} ${hr.high.toFixed(d)}`)}${zh ? '，' : ', '}${pText(hr.p)}`);
    }
    return [{
      lines, caption: zh ? '中位时间' : 'Median time',
      head: zh ? ['分组', '事件 / 人数', '中位（95% CI）'] : ['Group', 'Events / n', 'Median (95% CI)'],
      rows: analysis.groups.map((g) => [zh && analysis.groups.length === 1 && g.name === 'All' ? '全部' : g.name, `${g.events} / ${g.n}`,
        g.median === null ? open : `${num(g.median)}${g.low === null ? '' : bracket(range(g.low, g.high, open))}`]),
    }];
  }
  if (analysis.kind === 'dose' && analysis.curves.length) {
    const unit = analysis.unit ? ` ${analysis.unit}` : '';
    return [{
      lines: [], caption: zh ? '四参数拟合' : 'Four-parameter fit',
      head: zh ? ['曲线', 'EC50 或 IC50（95% CI）', 'Hill 斜率', 'R²'] : ['Curve', 'EC50 or IC50 (95% CI)', 'Hill slope', 'R²'],
      rows: analysis.curves.map((c) => [c.name,
        c.trusted ? `${num(c.ec50)}${unit}${bracket(range(c.ec50_low, c.ec50_high))}` : (zh ? '数据不足以确定' : 'not determined'), num(c.hill), num(c.r2, 4)]),
    }];
  }
  if (analysis.kind === 'forest' && analysis.pooled) {
    const p = analysis.pooled;
    const d = analysis.decimals ?? 2;
    return [{
      lines: [], caption: zh ? '随机效应合并' : 'Random-effects pooling', head: null,
      rows: [
        [zh ? `合并估计（${analysis.level ?? 95}% CI）` : `Pooled estimate (${analysis.level ?? 95}% CI)`, `${p.effect.toFixed(d)}${bracket(`${p.low.toFixed(d)} ${zh ? '至' : 'to'} ${p.high.toFixed(d)}`)}`],
        [zh ? '合并效应检验' : 'Test of the effect', pText(p.p)],
        [zh ? '研究数' : 'Studies', String(analysis.k)],
        [zh ? '异质性' : 'Heterogeneity', [`I² = ${p.i2.toFixed(0)}%`, `τ² = ${num(p.tau2)}`].join(zh ? '，' : ', ')],
        ['Cochran Q', [num(p.q, 4), `df = ${p.df}`, pText(p.q_p)].join(zh ? '，' : ', ')],
      ],
    }];
  }
  return [];
}

function summary({ lines, caption, head, rows }) {
  const table = el('table', {}, [el('caption', { text: caption })]);
  if (head) table.append(el('thead', {}, [el('tr', {}, head.map((text) => el('th', { scope: 'col', text })))]));
  table.append(el('tbody', {}, rows.map((row) => el('tr', {}, row.map((text, i) => (i ? el('td', { text }) : el('th', { scope: 'row', text })))))));
  return [...lines.map((text) => el('p', { text })), table];
}

/** Without a chart the panel says what will be in it. */
export function emptyStats() {
  document.getElementById('plot-stats').replaceChildren(el('p', { class: 'note', text: getLang() === 'zh'
    ? '画好图后，这里会显示检验结果、各组的数值和提示。' : 'Test results, group values and remarks appear here once a chart is drawn.' }));
}

/** What there is to know about a chart: how its table was read, what was left out, how the test was chosen. */
export function notesOf(out, tableNotes = []) {
  const facetNotes = (out.facets || []).flatMap((f) => f.stats?.notes || []);
  return [...(tableNotes || []), ...(out.notes || []), ...(out.stats?.notes || []), ...facetNotes];
}

function renderFitBlock(box, fit, fits, zh) {
  const fix = (v, d) => (typeof v === 'number' && Number.isFinite(v) ? v.toFixed(d) : '—');
  const pfmt = (v) => (typeof v !== 'number' || !Number.isFinite(v) ? '—' : v < 0.0001 ? '< 0.0001' : v.toFixed(v < 0.01 ? 4 : 3));
  if (fits?.length) {
    const table = el('table');
    table.append(el('caption', { text: zh ? '分组线性回归' : 'Per-group linear regression' }));
    table.append(el('thead', {}, [el('tr', {}, [
      el('th', { scope: 'col', text: zh ? '分组' : 'Group' }),
      el('th', { scope: 'col', text: 'r' }),
      el('th', { scope: 'col', text: 'R²' }),
      el('th', { scope: 'col', text: 'p' }),
      el('th', { scope: 'col', text: zh ? '斜率' : 'Slope' }),
      el('th', { scope: 'col', text: 'n' }),
    ])]));
    const body = el('tbody');
    for (const f of fits) {
      body.append(el('tr', {}, [
        el('th', { scope: 'row', text: f.group }),
        el('td', { class: 'num', text: fix(f.r, 3) }),
        el('td', { class: 'num', text: fix(f.r2, 3) }),
        el('td', { class: 'num', text: pfmt(f.p) }),
        el('td', { class: 'num', text: num(f.slope, 3) }),
        el('td', { class: 'num', text: String(f.n) }),
      ]));
    }
    table.append(body);
    box.append(table);
    return true;
  }
  if (fit) {
    box.append(el('p', {
      text: [
        `r = ${fix(fit.r, 3)}`,
        `R² = ${fix(fit.r2, 3)}`,
        `p = ${typeof fit.p === 'number' && Number.isFinite(fit.p) ? fit.p.toExponential(2) : '—'}`,
        `n = ${fit.n}`,
      ].join(zh ? '，' : ', '),
    }));
    return true;
  }
  return false;
}

function renderStatsBlock(box, st, zh) {
  if (!st) return false;
  const n = (v, digits = 4) => (typeof v === 'number' && Number.isFinite(v) ? v.toPrecision(digits) : '—');
  const pval = (v) => (typeof v === 'number' && Number.isFinite(v) ? (v < 0.0001 ? v.toExponential(1) : v.toFixed(4)) : '—');
  const omnibus = st.omnibus ? ` · ${test(st.omnibus.test)} p = ${pval(st.omnibus.p)}` : '';
  if (st.test) box.append(el('p', { text: `${test(st.test)}${omnibus}` }));
  const groups = st.groups || [];
  if (groups.length) {
    const table = el('table');
    table.append(el('caption', { text: zh ? '分组统计' : 'Group summaries' }));
    table.append(el('thead', {}, [el('tr', {}, [
      el('th', { scope: 'col', text: st.grouped ? (zh ? '类别 / 分组' : 'Category / Group') : (zh ? '分组' : 'Group') }),
      el('th', { scope: 'col', text: zh ? '样本量' : 'n' }),
      el('th', { scope: 'col', text: zh ? '均值 ± 标准差' : 'Mean ± SD' }),
    ])]));
    const body = el('tbody');
    for (const g of groups) {
      body.append(el('tr', {}, [
        el('th', { scope: 'row', text: g.name }),
        el('td', { text: `n = ${g.n}` }),
        el('td', { text: `${n(g.mean)} ± ${n(g.sd, 3)}` }),
      ]));
    }
    table.append(body);
    box.append(table);
  }
  const comparisons = st.comparisons || [];
  if (comparisons.length) {
    const table = el('table');
    table.append(el('caption', { text: zh ? '两两比较' : 'Pairwise comparisons' }));
    table.append(el('thead', {}, [el('tr', {}, [
      el('th', { scope: 'col', text: zh ? '比较' : 'Comparison' }),
      el('th', { scope: 'col', text: zh ? 'p 值' : 'p-value' }),
      el('th', { scope: 'col', text: zh ? '显著性' : 'Significance' }),
    ])]));
    const body = el('tbody');
    for (const c of comparisons) {
      const pv = pval(c.p_adj ?? c.p);
      const label = c.category ? `${c.category}: ${c.a} vs ${c.b}` : `${c.a} vs ${c.b}`;
      body.append(el('tr', {}, [
        el('th', { scope: 'row', text: label }),
        el('td', { class: 'num', text: pv === '—' ? pv : (pv.includes('e') || Number(pv) >= 0.0001 ? pv : '< 0.0001') }),
        el('td', { class: 'sig', text: c.stars || 'ns' }),
      ]));
    }
    table.append(body);
    box.append(table);
  }
  for (const note of sayAll(st.notes)) box.append(el('p', { class: 'note', text: note }));
  return true;
}

/** Fill the statistics panel for one rendered chart. */
export function drawStats(out, tableNotes = []) {
  const zh = getLang() === 'zh';
  const box = document.getElementById('plot-stats');
  box.replaceChildren();
  for (const note of sayAll([...tableNotes, ...(out.notes || [])])) box.append(el('p', { class: 'note', text: note }));
  for (const part of analysisTables(out.analysis, getLang())) box.append(...summary(part));

  if (out.facets?.length) {
    let anyDetail = false;
    const expandAll = out.facets.length <= 4;
    for (const panel of out.facets) {
      const hasStats = Boolean(panel.stats);
      const hasFit = Boolean(panel.fit || panel.fits?.length);
      if (!hasStats && !hasFit) continue;
      anyDetail = true;
      const details = el('details', { class: 'inline-help', open: expandAll }, [
        el('summary', { style: 'padding:5px 0;font-weight:600;color:var(--ink)', text: `${panel.label} (n = ${panel.n})` }),
      ]);
      renderStatsBlock(details, panel.stats, zh);
      renderFitBlock(details, panel.fit, panel.fits, zh);
      box.append(details);
    }
    if (!anyDetail && ['bar', 'box', 'violin'].includes(out.spec.kind) && !out.spec.stats) {
      box.append(el('p', { class: 'note', text: zh ? '在「图表设置」里勾选「组间检验与显著性标记」后，会计算统计量并在图上标出显著性。' : 'Tick "Compare groups, show significance" under Chart settings to run the test and mark the chart.' }));
    }
    if (!box.childElementCount) box.append(el('p', { class: 'note', text: zh ? '这张图没有统计结果。' : 'There are no statistics for this chart.' }));
    return;
  }

  const hasStats = renderStatsBlock(box, out.stats, zh);
  const hasFit = renderFitBlock(box, out.fit, out.fits, zh);
  if (!hasStats && !hasFit) {
    if (['bar', 'box', 'violin'].includes(out.spec.kind)) {
      box.append(el('p', { class: 'note', text: zh ? '在「图表设置」里勾选「组间检验与显著性标记」后，会计算统计量并在图上标出显著性。' : 'Tick "Compare groups, show significance" under Chart settings to run the test and mark the chart.' }));
    }
    if (!box.childElementCount) box.append(el('p', { class: 'note', text: zh ? '这张图没有统计结果。' : 'There are no statistics for this chart.' }));
  }
}
