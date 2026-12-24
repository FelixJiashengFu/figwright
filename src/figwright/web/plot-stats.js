/* The statistics panel of the chart tab: test results and the tables behind them. */

import { el } from './core/dom.js';
import { getLang } from './i18n.js';
import { sayAll } from './notes.js';

const num = (v, digits = 3) => (typeof v === 'number' && Number.isFinite(v) ? String(Number(v.toPrecision(digits))) : '—');
const pText = (p) => (typeof p !== 'number' ? 'p —' : p < 0.0001 ? 'p < 0.0001' : `p = ${p.toFixed(p < 0.01 ? 4 : 3)}`);

/** The numbers of a survival, dose-response or forest plot as `{lines, caption, head, rows}` tables. */
export function analysisTables(analysis, lang = 'en') {
  if (!analysis) return [];
  const zh = lang === 'zh';
  const range = (low, high, open = '—') => `${low === null ? open : num(low)} ${zh ? '至' : 'to'} ${high === null ? open : num(high)}`;
  if (analysis.kind === 'survival') {
    const { logrank, hr } = analysis;
    const open = zh ? '未达到' : 'not reached';
    const lines = [];
    if (logrank) lines.push(`Log-rank χ² = ${num(logrank.chi2, 4)}, df = ${logrank.df}, ${pText(logrank.p)}`);
    if (hr) {
      const who = zh ? `${hr.of} 相对 ${hr.to} 的风险比` : `Hazard ratio, ${hr.of} to ${hr.to}`;
      lines.push(`${who}: ${hr.hr.toFixed(2)} (95% CI ${hr.low.toFixed(2)} ${zh ? '至' : 'to'} ${hr.high.toFixed(2)}), ${pText(hr.p)}`);
    }
    return [{
      lines, caption: zh ? '中位时间' : 'Median time',
      head: zh ? ['分组', '事件 / 人数', '中位（95% CI）'] : ['Group', 'Events / n', 'Median (95% CI)'],
      rows: analysis.groups.map((g) => [g.name, `${g.events} / ${g.n}`,
        g.median === null ? open : `${num(g.median)}${g.low === null ? '' : ` (${range(g.low, g.high, open)})`}`]),
    }];
  }
  if (analysis.kind === 'dose' && analysis.curves.length) {
    return [{
      lines: [], caption: zh ? '四参数拟合' : 'Four-parameter fit',
      head: zh ? ['曲线', 'EC50 或 IC50（95% CI）', 'Hill 斜率', 'R²'] : ['Curve', 'EC50 or IC50 (95% CI)', 'Hill slope', 'R²'],
      rows: analysis.curves.map((c) => [c.name,
        c.trusted ? `${num(c.ec50)} (${range(c.ec50_low, c.ec50_high)})` : (zh ? '数据不足以确定' : 'not determined'), num(c.hill), num(c.r2, 4)]),
    }];
  }
  if (analysis.kind === 'forest' && analysis.pooled) {
    const p = analysis.pooled;
    return [{
      lines: [], caption: zh ? '随机效应合并' : 'Random-effects pooling', head: null,
      rows: [
        [zh ? '合并估计（95% CI）' : 'Pooled estimate (95% CI)', `${p.effect.toFixed(2)} (${p.low.toFixed(2)} ${zh ? '至' : 'to'} ${p.high.toFixed(2)})`],
        [zh ? '合并效应检验' : 'Test of the effect', pText(p.p)],
        [zh ? '研究数' : 'Studies', String(analysis.k)],
        [zh ? '异质性' : 'Heterogeneity', `I² = ${p.i2.toFixed(0)}%, τ² = ${num(p.tau2)}`],
        ['Cochran Q', `${num(p.q, 4)}, df = ${p.df}, ${pText(p.q_p)}`],
      ],
    }];
  }
  return [];
}

function summary({ lines, caption, head, rows }) {
  const table = el('table', {}, [el('caption', { text: caption })]);
  if (head) table.append(el('thead', {}, [el('tr', {}, head.map((text) => el('th', { scope: 'col', text })))]));
  table.append(el('tbody', {}, rows.map((row) => el('tr', {}, row.map((text) => el('td', { text }))))));
  return [...lines.map((text) => el('p', { text })), table];
}

/** Fill the statistics panel for one rendered chart. */
export function drawStats(out, tableNotes = []) {
  const zh = getLang() === 'zh';
  const box = document.getElementById('plot-stats');
  box.replaceChildren();
  for (const note of sayAll([...tableNotes, ...out.notes])) box.append(el('p', { class: 'note', text: note }));
  for (const part of analysisTables(out.analysis, getLang())) box.append(...summary(part));
  const st = out.stats;
  if (!st) {
    if (['bar', 'box', 'violin'].includes(out.spec.kind)) {
      box.append(el('p', { class: 'note', text: zh ? '勾上“组间检验”即可计算统计量和显示显著性。' : 'Enable Compare groups to calculate significance.' }));
    }
    if (out.fit) {
      const f = out.fit;
      const fix = (v, d) => (typeof v === 'number' && Number.isFinite(v) ? v.toFixed(d) : '—');
      box.append(el('p', { text: `r = ${fix(f.r, 3)}, R² = ${fix(f.r2, 3)}, p = ${typeof f.p === 'number' && Number.isFinite(f.p) ? f.p.toExponential(2) : '—'}, n = ${f.n}` }));
    }
    return;
  }
  const n = (v, digits = 4) => (typeof v === 'number' && Number.isFinite(v) ? v.toPrecision(digits) : '—');
  const pval = (v) => (typeof v === 'number' && Number.isFinite(v) ? (v < 0.0001 ? v.toExponential(1) : v.toFixed(4)) : '—');
  const omnibus = st.omnibus ? ` · ${st.omnibus.test} p = ${pval(st.omnibus.p)}` : '';
  if (st.test) box.append(el('p', { text: `${st.test}${omnibus}` }));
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
        el('td', { text: g.name }),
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
        el('td', { text: `${c.a} vs ${c.b}` }),
        el('td', { class: 'num', text: pv === '—' ? pv : (pv.includes('e') || Number(pv) >= 0.0001 ? pv : '< 0.0001') }),
        el('td', { class: 'sig', text: c.stars || 'ns' }),
      ]));
    }
    table.append(body);
    box.append(table);
  }
  for (const n of sayAll(st.notes)) box.append(el('p', { class: 'note', text: n }));
}
