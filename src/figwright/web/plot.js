/* The chart tab: load a table, pick a chart, get the statistics a paper needs. */

import { api, busy, el, fail, options, runJob, saveBlob, state, toast } from './app.js';
import { chooseStyle, styleButton } from './styles.js';
import { sayAll } from './notes.js';
import { getLang, name } from './i18n.js';

const plot = {
  theme: null, table: null, lastFile: null, sheet: null, template: null,
  spec: {}, info: null, loadId: 0, renderId: 0,
};

// Follow the drawing until the user chooses a separate chart style.
function chartTheme() { return plot.theme || state.editor.scene?.style.theme || state.meta.default_theme; }

function zh() { return getLang() === 'zh'; }

function showTable() {
  const out = plot.table;
  const box = document.getElementById('table-preview');
  const table = el('table');
  const head = el('tr');
  for (const c of out.preview.columns) head.append(el('th', { text: c }));
  table.append(el('thead', {}, [head]));
  const body = el('tbody');
  for (const row of out.preview.rows) {
    const tr = el('tr');
    for (const v of row) tr.append(el('td', { text: String(v) }));
    body.append(tr);
  }
  table.append(body);
  box.replaceChildren(table);
  const info = el('p', { class: 'note', text: `${out.rows} ${zh() ? '行' : 'rows'} × ${out.columns.length} ${zh() ? '列' : 'columns'}` });
  box.append(info);
  if (plot.template?.desc) {
    const text = plot.template.desc[getLang()];
    const source = plot.template.source;
    box.append(el('p', { class: 'note' }, [
      source ? el('a', { text, href: source, target: '_blank', rel: 'noopener noreferrer' }) : text,
    ]));
  }
  const sheetSel = document.getElementById('sheet');
  sheetSel.classList.toggle('hidden', out.sheets.length < 2);
  options(sheetSel, out.sheets, null, plot.sheet || out.sheets[0]);
}

async function loadTable({ file, sheet, text, template }) {
  const id = ++plot.loadId;
  const form = new FormData();
  if (file) form.append('file', file);
  if (sheet) form.append('sheet', sheet);
  if (text) form.append('text', text);
  busy(file?.name || (zh() ? '读取数据' : 'Reading the table'));
  try {
    const table = await api.form('/api/plot/table', form);
    if (id !== plot.loadId) return;
    plot.table = table;
    plot.lastFile = file || null;
    plot.sheet = sheet || null;
    plot.template = template || null;
    plot.spec = { ...template?.spec, ...template?.labels?.[getLang()] };
    if (plot.theme) plot.spec.palette = 'theme';
    plot.info = null;
    showTable();
    drawSpec();
    document.getElementById('chart').replaceChildren();
    document.getElementById('plot-caption').textContent = '';
    document.getElementById('plot-stats').replaceChildren();
    await render();
    if (id === plot.loadId && plot.info) window.dispatchEvent(new Event('fw:chart-loaded'));
  } catch (err) {
    if (id === plot.loadId) {
      if (plot.table) showTable();
      fail(err);
    }
  } finally {
    if (id === plot.loadId) busy(null);
  }
}

function syncActions(ready) {
  for (const button of document.querySelectorAll('[data-chart-action]')) button.disabled = !ready;
}

export async function render() {
  if (!plot.table) return;
  const id = ++plot.renderId;
  plot.info = null;
  syncActions(false);
  try {
    const out = await api.send('/api/plot/render', { csv: plot.table.csv, spec: plot.spec, theme: chartTheme(), lang: getLang() });
    if (id !== plot.renderId) return;
    plot.spec = out.spec;
    plot.info = out;
    document.getElementById('chart').innerHTML = out.svg;
    document.getElementById('plot-caption').textContent = out.caption[getLang()] || '';
    drawSpec();
    drawStats(out);
    syncActions(true);
  } catch (err) {
    if (id !== plot.renderId) return;
    document.getElementById('chart').replaceChildren();
    document.getElementById('plot-caption').textContent = '';
    document.getElementById('plot-stats').replaceChildren();
    drawSpec();
    fail(err);
  }
}

function drawSpec() {
  const box = document.getElementById('plot-spec');
  const focus = box.contains(document.activeElement) ? document.activeElement.id : '';
  box.replaceChildren();
  if (!plot.table) {
    box.append(el('p', { class: 'note', text: zh() ? '先打开一个表格。' : 'Open a table first.' }));
    return;
  }
  const spec = plot.spec;
  const names = plot.table.columns.map((c) => c.name);
  const numeric = plot.table.columns.filter((c) => c.type === 'number').map((c) => c.name);
  const set = (patch) => { Object.assign(plot.spec, patch); render(); };

  const row = (key, label, control) => {
    control.id = `plot-${key}-field`;
    return el('div', { class: 'prop' }, [el('label', { text: label, for: control.id }), control]);
  };
  const select = (values, current, onPick, group, blank) => {
    const sel = el('select');
    if (blank) sel.append(el('option', { value: '', text: blank, selected: !current }));
    for (const v of values) sel.append(el('option', { value: v, text: group ? name(group, v) : v, selected: v === current }));
    sel.addEventListener('change', () => onPick(sel.value));
    return sel;
  };

  const kind = spec.kind || 'bar';
  const chartKinds = state.meta.plot_kinds;
  const hasGroups = ['bar', 'line', 'scatter', 'box', 'violin', 'hist'].includes(kind);
  const hasErrors = ['bar', 'line'].includes(kind);
  const hasStats = ['bar', 'box', 'violin'].includes(kind);
  const blank = zh() ? '自动' : 'auto';
  const xNames = ['scatter', 'hist', 'volcano'].includes(kind) ? numeric : names;
  box.append(row('kind', zh() ? '图型' : 'Chart', select(chartKinds, kind, (v) => set({ kind: v }), 'plotKind')));
  box.append(row('x', kind === 'heatmap' ? (zh() ? '行标签' : 'Row labels') : (zh() ? '横轴' : 'X'), select(xNames, spec.x, (v) => set({ x: v }), null, blank)));
  if (kind !== 'hist') {
    const yNames = numeric.filter((n) => n !== spec.x && n !== spec.group);
    const multi = kind === 'heatmap' || (['bar', 'line'].includes(kind) && !spec.group);
    const yLabel = kind === 'heatmap' ? (zh() ? '数值列' : 'Value columns') : (zh() ? '纵轴' : 'Y');
    if (multi) {
      const ySel = el('select', { multiple: true, size: Math.min(5, Math.max(2, yNames.length)) });
      for (const n of yNames) ySel.append(el('option', { value: n, text: n, selected: (spec.y || []).includes(n) }));
      ySel.addEventListener('change', () => set({ y: [...ySel.selectedOptions].map((o) => o.value) }));
      box.append(row('y', yLabel, ySel));
    } else {
      box.append(row('y', yLabel, select(yNames, spec.y?.[0], (v) => set({ y: v ? [v] : [] }), null, blank)));
    }
  }
  if (hasGroups) {
    const groups = names.filter((n) => n !== spec.x && (!['scatter', 'hist'].includes(kind) || !(spec.y || []).includes(n)));
    box.append(row('group', zh() ? '分组' : 'Group', select(groups, spec.group, (v) => set({ group: v || null }), null, zh() ? '不分组' : 'none')));
  }
  if (hasErrors) box.append(row('error', zh() ? '误差线' : 'Error', select([...state.meta.plot_errors, 'none'], spec.error || 'none', (v) => set({ error: v === 'none' ? null : v }), 'plotError')));
  if (hasStats && spec.stats) {
    const tests = [
      ['parametric', zh() ? '参数检验' : 'Parametric'],
      ['nonparametric', zh() ? '非参数检验' : 'Nonparametric'],
    ];
    const pick = el('select', {}, tests.map(([value, label]) => el('option', { value, text: label, selected: value === spec.test })));
    pick.addEventListener('change', () => set({ test: pick.value }));
    box.append(row('test', zh() ? '检验方法' : 'Test method', pick));
  }
  box.append(row('palette', zh() ? '配色' : 'Palette', select(state.meta.plot_palettes, spec.palette || 'theme', (v) => set({ palette: v }), 'palette')));

  const checks = el('div');
  for (const [key, label, shown] of [
    ['stats', zh() ? '组间检验与显著性标记' : 'Compare groups, show significance', hasStats],
    ['points', zh() ? '显示数据点' : 'Show data markers', hasStats || kind === 'line'],
    ['fit', zh() ? '回归拟合线' : 'Regression line', kind === 'scatter'],
    ['logy', zh() ? '纵轴取对数' : 'Log y axis', hasStats || ['line', 'scatter', 'hist'].includes(kind)],
    ['logx', zh() ? '横轴取对数' : 'Log x axis', ['line', 'scatter', 'hist'].includes(kind) && numeric.includes(spec.x)],
    ['zscore', zh() ? '按行标准化' : 'Z-score rows', kind === 'heatmap'],
  ]) {
    if (!shown) continue;
    const input = el('input', { id: `plot-${key}-field`, type: 'checkbox', checked: key === 'points' ? spec.points !== false : Boolean(spec[key]) });
    input.addEventListener('change', () => set({ [key]: input.checked }));
    checks.append(el('label', { class: 'check', style: 'display:flex;margin:3px 0' }, [input, el('span', { text: label })]));
  }
  box.append(checks);

  for (const [key, label] of [['title', zh() ? '标题' : 'Title'], ['xlabel', zh() ? '横轴标题' : 'X label'], ['ylabel', zh() ? '纵轴标题' : 'Y label']]) {
    const input = el('input', { type: 'text', value: spec[key] || '' });
    input.addEventListener('change', () => set({ [key]: input.value }));
    box.append(row(key, label, input));
  }

  box.append(el('div', { class: 'row' }, [
    el('button', { class: 'grow', 'data-chart-action': '', text: zh() ? '放到画布' : 'Put on canvas', disabled: !plot.info, onclick: toCanvas }),
  ]));
  if (focus) document.getElementById(focus)?.focus({ preventScroll: true });
}

function drawStats(out) {
  const box = document.getElementById('plot-stats');
  box.replaceChildren();
  for (const note of sayAll([...plot.table.notes, ...out.notes])) box.append(el('p', { class: 'note', text: note }));
  const st = out.stats;
  if (!st) {
    if (['bar', 'box', 'violin'].includes(out.spec.kind)) {
      box.append(el('p', { class: 'note', text: zh() ? '勾上“组间检验”即可计算统计量和显示显著性。' : 'Enable Compare groups to calculate significance.' }));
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
  const table = el('table');
  for (const g of st.groups || []) {
    table.append(el('tr', {}, [el('td', { text: g.name }), el('td', { text: `n = ${g.n}` }), el('td', { text: `${n(g.mean)} ± ${n(g.sd, 3)}` })]));
  }
  for (const c of st.comparisons || []) {
    table.append(el('tr', {}, [
      el('td', { text: `${c.a} vs ${c.b}` }),
      el('td', { text: `p = ${pval(c.p_adj ?? c.p)}` }),
      el('td', { class: 'sig', text: c.stars || 'ns' }),
    ]));
  }
  if (table.rows.length) box.append(table);
  for (const n of sayAll(st.notes)) box.append(el('p', { class: 'note', text: n }));
}

async function toCanvas() {
  if (!plot.info) return;
  try {
    busy(zh() ? '生成图片' : 'Rendering');
    const out = await api.send('/api/plot/image', { csv: plot.table.csv, spec: plot.spec, theme: chartTheme() });
    state.editor.placeImage(out.image, out.width, out.height, out.title);
    document.querySelector('#tabs button[data-go="draw"]').click();
    toast(zh() ? '图已放到画布上，可以和别的面板拼在一起' : 'The chart is on the canvas, ready to be combined into a panel figure');
  } catch (err) { fail(err); } finally { busy(null); }
}

async function exportChart(format) {
  if (!plot.info) return;
  try {
    busy(format.toUpperCase());
    const out = await api.download('/api/plot/export', {
      csv: plot.table.csv, spec: plot.spec, theme: chartTheme(), format, lang: getLang(), dpi: 600,
    });
    saveBlob(out.blob, out.filename);
    for (const n of out.notes) toast(n);
  } catch (err) { fail(err); } finally { busy(null); }
}

export function setupPlot() {
  const bar = document.getElementById('plot-toolbar');
  const styles = document.getElementById('plot-styles');
  const syncStyle = () => styleButton(styles, chartTheme());
  styles.addEventListener('click', async () => {
    const id = await chooseStyle(plot.theme, true);
    if (id === undefined) return;
    plot.theme = id;
    plot.spec.palette = 'theme';
    syncStyle();
    render();
  });
  window.addEventListener('fw:theme', () => {
    if (!plot.theme) { syncStyle(); render(); }
  });
  window.addEventListener('fw:lang', syncStyle);
  syncStyle();
  for (const fmt of ['svg', 'png', 'pdf', 'pptx']) {
    bar.append(el('button', { text: fmt.toUpperCase(), class: fmt === 'pptx' ? 'primary' : '', 'data-chart-action': '', disabled: true, onclick: () => exportChart(fmt) }));
  }

  const fileInput = document.getElementById('table-file');
  fileInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) loadTable({ file });
    e.target.value = '';
  });
  document.getElementById('sheet').addEventListener('change', (e) => {
    if (plot.lastFile) loadTable({ file: plot.lastFile, sheet: e.target.value });
  });
  const example = state.meta.templates.find((template) => template.id === 'mauna-loa-co2');
  const sample = el('button', {
    class: 'ghost',
    text: zh() ? '实测示例' : 'Sample data',
    title: example?.desc[getLang()],
    onclick: () => loadTable({ text: example.csv, template: example }),
  });
  if (example) fileInput.closest('.row').append(sample);
  const pasteBox = document.getElementById('table-paste');
  const pasteApply = el('button', {
    class: 'ghost hidden',
    text: zh() ? '加载粘贴的数据' : 'Load pasted data',
    onclick: () => { if (pasteBox.value.trim()) loadTable({ text: pasteBox.value }); },
  });
  pasteBox.after(pasteApply);
  document.getElementById('table-paste-btn').addEventListener('click', () => {
    pasteBox.classList.toggle('hidden');
    pasteApply.classList.toggle('hidden', pasteBox.classList.contains('hidden'));
    if (!pasteBox.classList.contains('hidden')) pasteBox.focus();
  });
  pasteBox.addEventListener('keydown', (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault();
      pasteApply.click();
    }
  });

  document.getElementById('plot-ask-go').addEventListener('click', async () => {
    const box = document.getElementById('plot-ask');
    const prompt = box.value.trim();
    if (!prompt || !plot.table) { if (!plot.table) toast(zh() ? '先打开一个表格' : 'Open a table first', true); return; }
    try {
      const table = plot.table;
      const currentRender = plot.renderId;
      const out = await runJob(() => api.send('/api/plot/suggest', { csv: table.csv, prompt, spec: plot.spec }), zh() ? '想一想…' : 'Thinking...');
      if (out && table === plot.table && currentRender === plot.renderId) {
        plot.spec = out.spec;
        box.value = '';
        for (const n of out.info.notes || []) toast(n);
        await render();
      }
    } catch (err) { fail(err); }
  });

  window.addEventListener('fw:template-plot', (e) => {
    loadTable({ text: e.detail.csv, template: e.detail });
  });
  window.addEventListener('fw:lang', () => {
    sample.textContent = zh() ? '实测示例' : 'Sample data';
    if (example) sample.title = example.desc[getLang()];
    pasteApply.textContent = zh() ? '加载粘贴的数据' : 'Load pasted data';
    drawSpec();
    if (plot.table) showTable();
    if (plot.info) {
      document.getElementById('plot-caption').textContent = plot.info.caption[getLang()] || '';
      drawStats(plot.info);
    }
  });
  drawSpec();
}
