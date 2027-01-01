/* The statistics panel of the chart tab: test results and the tables behind them. */

import { el } from './core/dom.js';
import { getLang, name } from './i18n.js';
import { sayAll } from './notes.js';

/** The tests as the Chinese caption names them (TESTS_ZH in plot.py). */
const TESTS_ZH = {
  "Welch's t-test": 'Welch t 检验',
  'Mann-Whitney U test': 'Mann–Whitney U 检验',
  'one-way ANOVA': '单因素方差分析',
  'Kruskal-Wallis': 'Kruskal–Wallis 检验',
  'one-way ANOVA with Tukey HSD': '单因素方差分析，事后用 Tukey HSD 比较',
  'Kruskal-Wallis with Holm-corrected Mann-Whitney U tests': 'Kruskal–Wallis 检验，事后用经 Holm 校正的 Mann–Whitney U 检验比较',
};
const test = (text) => (getLang() === 'zh' && TESTS_ZH[text]) || text;

const num = (v, digits = 3) => (typeof v === 'number' && Number.isFinite(v) ? String(Number(v.toPrecision(digits))) : '—');
const intFmt = (v) => (typeof v === 'number' && Number.isFinite(v) ? v.toLocaleString('en-US') : '—');
const pText = (p) => (typeof p !== 'number' ? 'p —' : p < 0.0001 ? 'p < 0.0001' : `p = ${p.toFixed(p < 0.01 ? 4 : 3)}`);

/** One line that says what was drawn, for a reader who cannot see the chart appear. */
export function chartSummary({ spec, analysis }) {
  const zh = getLang() === 'zh';
  const kind = name('plotKind', spec.kind);
  const count = (n, cn, one, many) => (n ? (zh ? `，${n} ${cn}` : `, ${n} ${n === 1 ? one : many}`) : '');
  return kind + count(analysis?.kind === 'survival' && analysis.groups.length, '组', 'group', 'groups')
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
  if (analysis.kind === 'hist' && analysis.overall) {
    const o = analysis.overall;
    const iqrOf = (item) => (typeof item.q75 === 'number' && typeof item.q25 === 'number' ? num(item.q75 - item.q25) : '—');
    if (analysis.groups?.length) {
      const allRows = [
        ...analysis.groups.map((g) => [
          g.name, intFmt(g.n), `${num(g.mean)} ± ${num(g.sd)}`, `${num(g.median)} (${iqrOf(g)})`, `${num(g.min)} – ${num(g.max)}`,
        ]),
        [zh ? '总计' : 'Overall', intFmt(o.n), `${num(o.mean)} ± ${num(o.sd)}`, `${num(o.median)} (${iqrOf(o)})`, `${num(o.min)} – ${num(o.max)}`],
      ];
      return [{
        lines: [zh ? `分箱数：${o.bins}` : `Bins: ${o.bins}`],
        caption: zh ? '直方图分布摘要' : 'Histogram distribution',
        head: zh ? ['分组', 'n', '均值 ± 标准差', '中位（IQR）', '范围'] : ['Group', 'n', 'Mean ± SD', 'Median (IQR)', 'Min – Max'],
        rows: allRows,
      }];
    }
    return [{
      lines: [],
      caption: zh ? '直方图分布摘要' : 'Histogram distribution',
      head: null,
      rows: [
        [zh ? '样本量 (n)' : 'n', intFmt(o.n)],
        [zh ? '分箱数' : 'Bins', intFmt(o.bins)],
        [zh ? '均值 ± 标准差' : 'Mean ± SD', `${num(o.mean)} ± ${num(o.sd)}`],
        [zh ? '中位数 (IQR)' : 'Median (IQR)', `${num(o.median)} (${iqrOf(o)})`],
        [zh ? '最小值 – 最大值' : 'Min – Max', `${num(o.min)} – ${num(o.max)}`],
      ],
    }];
  }
  return [];
}

/** Volcano hit counts formatted for the Statistics tab. */
export function volcanoCountsTable(counts, spec = {}, lang = 'en') {
  if (!counts) return null;
  const zh = lang === 'zh';
  const fc = spec?.fc_threshold ?? 1;
  const pv = spec?.p_threshold ?? 0.05;
  return {
    caption: zh ? '火山图计数' : 'Volcano counts',
    head: zh ? ['类别', '数量'] : ['Category', 'Count'],
    rows: [
      { key: 'up', label: zh ? '上调' : 'Up', count: counts.up ?? 0 },
      { key: 'down', label: zh ? '下调' : 'Down', count: counts.down ?? 0 },
      { key: 'ns', label: zh ? '不显著' : 'Not significant', count: counts.not_significant ?? 0 },
    ],
    threshold: `|log2FC| >= ${fc}, p < ${pv}`,
  };
}

/** Approximate row count of the exportable Statistics CSV, or 0 if none exist. */
export function statsExportCount(out) {
  if (!out) return 0;
  let total = 0;
  if (out.stats) {
    total += (out.stats.groups?.length || 0) + (out.stats.omnibus ? 1 : 0) + (out.stats.comparisons?.length || 0);
  }
  if (out.fit) total += 1;
  if (out.counts) total += ['up', 'down', 'not_significant'].filter((k) => k in out.counts).length;
  if (out.analysis) {
    const a = out.analysis;
    if (a.kind === 'hist') total += (a.overall ? 1 : 0) + (a.groups?.length || 0);
    else if (a.kind === 'survival') total += (a.groups?.length || 0) + (a.logrank ? 1 : 0) + (a.hr ? 1 : 0);
    else if (a.kind === 'dose') total += a.curves?.length || 0;
    else if (a.kind === 'forest' && a.pooled) total += 1;
  }
  return total;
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
  return [...(tableNotes || []), ...(out.notes || []), ...(out.stats?.notes || [])];
}

/** Fill the statistics panel for one rendered chart. */
export function drawStats(out, tableNotes = []) {
  const zh = getLang() === 'zh';
  const box = document.getElementById('plot-stats');
  box.replaceChildren();
  for (const note of sayAll([...tableNotes, ...out.notes])) box.append(el('p', { class: 'note', text: note }));
  for (const part of analysisTables(out.analysis, getLang())) box.append(...summary(part));
  const volcano = volcanoCountsTable(out.counts, out.spec, getLang());
  if (volcano) {
    const table = el('table', { class: 'volcano-counts' }, [
      el('caption', { text: volcano.caption }),
      el('thead', {}, [el('tr', {}, [
        el('th', { scope: 'col', text: volcano.head[0] }),
        el('th', { scope: 'col', class: 'num', text: volcano.head[1] }),
      ])]),
      el('tbody', {}, volcano.rows.map((r) => el('tr', {}, [
        el('th', { scope: 'row' }, [el('span', { class: `volcano-dot ${r.key}`, 'aria-hidden': 'true' }), r.label]),
        el('td', { class: 'num', text: intFmt(r.count) }),
      ]))),
    ]);
    box.append(table, el('p', { class: 'volcano-thr', text: volcano.threshold }));
  }
  const st = out.stats;
  if (!st) {
    if (['bar', 'box', 'violin'].includes(out.spec.kind)) {
      box.append(el('p', { class: 'note', text: zh ? '在「图表设置」里勾选「组间检验与显著性标记」后，会计算统计量并在图上标出显著性。' : 'Tick "Compare groups, show significance" under Chart settings to run the test and mark the chart.' }));
    }
    if (out.fit) {
      const f = out.fit;
      const fix = (v, d) => (typeof v === 'number' && Number.isFinite(v) ? v.toFixed(d) : '—');
      box.append(el('p', { text: [`r = ${fix(f.r, 3)}`, `R² = ${fix(f.r2, 3)}`, `p = ${typeof f.p === 'number' && Number.isFinite(f.p) ? f.p.toExponential(2) : '—'}`, `n = ${f.n}`].join(zh ? '，' : ', ') }));
    }
    if (!box.childElementCount) box.append(el('p', { class: 'note', text: zh ? '这张图没有统计结果。' : 'There are no statistics for this chart.' }));
    return;
  }
  const n = (v, digits = 4) => (typeof v === 'number' && Number.isFinite(v) ? v.toPrecision(digits) : '—');
  const pval = (v) => (typeof v === 'number' && Number.isFinite(v) ? (v < 0.0001 ? v.toExponential(1) : v.toFixed(4)) : '—');
  const omnibus = st.omnibus ? ` · ${test(st.omnibus.test)} p = ${pval(st.omnibus.p)}` : '';
  if (st.test) box.append(el('p', { text: `${test(st.test)}${omnibus}` }));
  const groups = st.groups || [];
  if (groups.length) {
    const table = el('table');
    table.append(el('caption', { text: zh ? '分组统计' : 'Group summaries' }));
    table.append(el('thead', {}, [el('tr', {}, [
      el('th', { scope: 'col', text: zh ? '分组' : 'Group' }),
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
      body.append(el('tr', {}, [
        el('th', { scope: 'row', text: `${c.a} vs ${c.b}` }),
        el('td', { class: 'num', text: pv === '—' ? pv : (pv.includes('e') || Number(pv) >= 0.0001 ? pv : '< 0.0001') }),
        el('td', { class: 'sig', text: c.stars || 'ns' }),
      ]));
    }
    table.append(body);
    box.append(table);
  }
  for (const n of sayAll(st.notes)) box.append(el('p', { class: 'note', text: n }));
}
