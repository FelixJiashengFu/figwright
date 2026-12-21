/* The chart tab: load a table, pick a chart, get the statistics a paper needs. */

import { api, runJob, withPlotTable } from './core/api.js';
import { busy, el, fail, options, saveBlob, toast } from './core/dom.js';
import { EVENTS, emit, on } from './core/events.js';
import { state } from './core/state.js';
import { chooseStyle, styleButton } from './styles.js';
import { restoreChartProject, setupChartProject } from './chart-project.js';
import { sayAll } from './notes.js';
import { getLang, name } from './i18n.js';

const plot = {
  theme: null, dpi: 600, table: null, lastFile: null, sheet: null, template: null,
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
    restoreChartProject(plot);
    plot.info = null;
    showTable();
    drawSpec();
    document.getElementById('chart').replaceChildren();
    document.getElementById('plot-caption').textContent = '';
    document.getElementById('plot-stats').replaceChildren();
    await render();
    if (id === plot.loadId && plot.info) emit(EVENTS.CHART_LOADED);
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
    const out = await withPlotTable(plot.table, (source) =>
      api.send('/api/plot/render', { ...source, spec: plot.spec, theme: chartTheme(), lang: getLang() }));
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

// The spec stores inches, matching Matplotlib and the CLI. Convert only at the UI boundary.
const mm = (inches) => Number((inches * 25.4).toFixed(2));
function publicationControls(spec, kind, row, set, open) {
  const label = (cn, en) => zh() ? cn : en;
  const size = { width: spec.width ?? 6.4, height: spec.height ?? 4.4 };
  const panel = el('details', { class: 'inline-help', id: 'plot-print', open }, [
    el('summary', { style: 'padding:6px 0;font-weight:600;color:var(--ink)',
      text: label('出版设置', 'Publication') + ' · ' + mm(size.width) + ' × ' + mm(size.height) + ' mm' }),
  ]);
  const pick = (choices, value, change) => el('select', { onchange: (e) => change(e.target.value) },
    choices.map(([key, text]) => el('option', { value: key, text, selected: key === value })));
  const presets = [
    [label('单栏', 'Single column'), 85, 64, 8, 1.2, 3],
    [label('双栏', 'Double column'), 180, 120, 10, 1.6, 4.5],
    [label('演示', 'Slides'), 254, 142.875, 14, 2.4, 7],
  ];
  const choices = presets.map(([name, w], i) => [String(i), name + ' · ' + w + ' mm']);
  choices.unshift(['', label('选择版式…', 'Apply preset…')]);
  choices.push(['reset', label('恢复默认尺寸与字号', 'Default sizing')]);
  panel.append(row('preset', label('版式', 'Preset'), pick(choices, '', (value) => {
    if (!value) return;
    if (value === 'reset') {
      set({ width: 6.4, height: 4.4, font_size: null, line_width: null, marker_size: null });
      return;
    }
    const [, w, h, font_size, line_width, marker_size] = presets[Number(value)];
    set({ width: w / 25.4, height: h / 25.4, font_size, line_width, marker_size });
  })));
  const number = (key, text, min, max, step) => {
    const dimension = Object.hasOwn(size, key);
    const value = dimension ? mm(size[key]) : spec[key] ?? '';
    const input = el('input', { type: 'number', min, max, step, value, placeholder: label('自动', 'Auto') });
    input.addEventListener('change', () => {
      if (!dimension && input.value === '' && !input.validity.badInput) { set({ [key]: null }); return; }
      if (!Number.isFinite(input.valueAsNumber) || input.valueAsNumber < min || input.valueAsNumber > max) {
        input.value = value;
        toast(text + ' · ' + min + '–' + max, true);
        return;
      }
      set({ [key]: dimension ? input.valueAsNumber / 25.4 : input.valueAsNumber });
    });
    panel.append(row(key, text, input));
  };
  number('width', label('宽度 mm', 'Width mm'), 50.8, 508, 0.01);
  number('height', label('高度 mm', 'Height mm'), 38.1, 508, 0.01);
  number('font_size', label('字号 pt', 'Type pt'), 5, 24, 0.5);
  if (kind !== 'heatmap' && (kind !== 'scatter' || spec.fit)) {
    number('line_width', label('线宽 pt', 'Stroke pt'), 0.25, 6, 0.05);
  }
  if (['scatter', 'volcano'].includes(kind) || (['bar', 'line', 'box', 'violin'].includes(kind) && spec.points !== false)) {
    number('marker_size', label('标记 pt', 'Marker pt'), 2, 24, 0.5);
  }
  if (!['pie', 'heatmap'].includes(kind)) {
    panel.append(row('grid', label('网格', 'Grid'), pick([
      ['theme', label('跟随主题', 'Theme')], ['none', label('无', 'None')],
      ['y', label('水平', 'Horizontal')], ['both', label('水平与垂直', 'Both axes')],
    ], spec.grid ?? 'theme', (grid) => set({ grid }))));
  }
  if (['line', 'bar', 'scatter'].includes(kind)) {
    const styles = [['auto', label('自动', 'Auto')], ['contrast', {
      line: label('交替线型', 'Alternate dashes'), bar: label('条纹填充', 'Hatched bars'),
      scatter: label('不同点形', 'Distinct markers'),
    }[kind]]];
    if (kind === 'line') styles.push(['solid', label('实线', 'Solid')]);
    panel.append(row('line_style', label('系列区分', 'Series'), pick(styles, spec.line_style,
      (line_style) => set({ line_style }))));
  }
  const resolution = el('p', { class: 'note', role: 'status' });
  const showPixels = () => {
    const w = size.width * plot.dpi, h = size.height * plot.dpi;
    const tooBig = w * h > 80000000 || Math.max(w, h) > 16000;
    resolution.textContent = 'PNG · ' + Math.floor(w) + ' × ' + Math.floor(h) + ' px'
      + (tooBig ? label(' · 超出限制，请降低分辨率或尺寸', ' · Lower the DPI or dimensions to export.') : '');
    resolution.style.color = tooBig ? 'var(--danger)' : '';
  };
  panel.append(row('dpi', 'PNG DPI', pick([150, 300, 600, 1200].map((n) => [n, n]), plot.dpi,
    (dpi) => { plot.dpi = Number(dpi); showPixels(); })), resolution);
  showPixels();
  return panel;
}

function colorControls(spec, series, row, set, open) {
  const panel = el('details', { class: 'inline-help', id: 'plot-colors', open }, [
    el('summary', { style: 'padding:6px 0;font-weight:600;color:var(--ink)', text: zh() ? '逐项调色' : 'Edit individual colors' }),
    el('p', { class: 'note', text: zh() ? '颜色按绘制顺序应用。更换主题或配色会清除自定义色。'
      : 'Colors follow drawing order. Choosing a theme or palette clears overrides.' }),
  ]);
  for (const [i, item] of series.entries()) {
    const change = (e) => {
      const value = e.target.value.trim();
      if (value && !/^#?[0-9a-f]{6}$/i.test(value)) {
        e.target.value = item.color;
        toast(zh() ? '请输入六位色号，例如 #167564' : 'Enter six hex digits, e.g. #167564', true);
        return;
      }
      const colors = [...(plot.spec.colors || [])];
      colors[i] = value ? '#' + value.slice(-6) : null;
      set({ colors });
    };
    const field = el('input', { type: 'color', value: item.color, title: item.label, onchange: change });
    const group = row('color-' + i, item.label, field);
    const hint = zh() ? '清空色号可还原此项' : 'Clear to reset this color';
    group.append(el('input', { type: 'text', id: 'plot-hex-' + i, value: item.color, onchange: change,
      title: hint, 'aria-label': item.label + ' HEX · ' + hint, spellcheck: 'false', style: 'flex:1;font-family:var(--mono)' }));
    panel.append(group);
  }
  panel.append(el('button', { class: 'ghost', text: zh() ? '还原配色' : 'Reset colors',
    disabled: !spec.colors?.some(Boolean), onclick: () => set({ colors: [] }) }));
  return panel;
}

function drawSpec() {
  const box = document.getElementById('plot-spec');
  const printOpen = document.getElementById('plot-print')?.open;
  const colorsOpen = document.getElementById('plot-colors')?.open;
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
  const number = (key, label, value, { min, max, step, integer = false, strictMin = false, emptyValue } = {}) => {
    const shown = emptyValue !== undefined && value === emptyValue ? '' : (value ?? '');
    const input = el('input', {
      type: 'number', min, max, step, value: shown,
      ...(emptyValue !== undefined ? { placeholder: zh() ? '自动' : 'Auto' } : {}),
    });
    input.addEventListener('change', () => {
      if (emptyValue !== undefined && input.value === '' && !input.validity.badInput) {
        set({ [key]: emptyValue });
        return;
      }
      const n = input.valueAsNumber;
      const outOfRange = strictMin ? (n <= min || n > max) : (n < min || n > max);
      if (!Number.isFinite(n) || outOfRange || (integer && !Number.isInteger(n))) {
        input.value = shown;
        toast(label + ' · ' + (strictMin ? `(${min}, ${max}]` : `${min}–${max}`), true);
        return;
      }
      set({ [key]: n });
    });
    box.append(row(key, label, input));
  };

  if (hasGroups) {
    const groups = names.filter((n) => n !== spec.x && (!['scatter', 'hist'].includes(kind) || !(spec.y || []).includes(n)));
    box.append(row('group', zh() ? '分组' : 'Group', select(groups, spec.group, (v) => set({ group: v || null }), null, zh() ? '不分组' : 'none')));
  }
  if (kind === 'hist') {
    number('bins', zh() ? '分箱数' : 'Bins', spec.bins ?? 0, { min: 0, max: 200, step: 1, integer: true, emptyValue: 0 });
  }
  if (kind === 'volcano') {
    const labelNames = names.filter((n) => n !== spec.x && !(spec.y || []).includes(n));
    box.append(row('label', zh() ? '标签' : 'Label', select(labelNames, spec.label, (v) => set({ label: v || null }), null, blank)));
    number('fc_threshold', zh() ? 'FC 阈值' : 'FC threshold', spec.fc_threshold ?? 1.0, { min: 0, max: 20, step: 0.1 });
    number('p_threshold', zh() ? 'P 值阈值' : 'P threshold', spec.p_threshold ?? 0.05, { min: 0, max: 1, step: 0.01, strictMin: true });
    number('top_labels', zh() ? '标注数量' : 'Top labels', spec.top_labels ?? 8, { min: 0, max: 40, step: 1, integer: true });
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
  if (kind === 'heatmap') {
    box.append(row('cmap', zh() ? '色阶' : 'Color map', select(['viridis', 'cividis', 'magma', 'RdBu_r', 'PuOr'],
      spec.cmap === 'auto' ? '' : spec.cmap, (v) => set({ cmap: v || 'auto' }), null, blank)));
  } else if (kind !== 'volcano') {
    box.append(row('palette', zh() ? '配色' : 'Palette', select(state.meta.plot_palettes, spec.palette || 'theme',
      (v) => set({ palette: v, colors: [] }), 'palette')));
  }
  box.append(publicationControls(spec, kind, row, set, printOpen));
  if (plot.info?.series_styles?.length) {
    box.append(colorControls(spec, plot.info.series_styles, row, set, colorsOpen));
  }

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
    const out = await withPlotTable(plot.table, (source) =>
      api.send('/api/plot/image', { ...source, spec: plot.spec, theme: chartTheme() }));
    state.editor.placeImage(out.image, out.width, out.height, out.title);
    document.querySelector('#tabs button[data-go="draw"]').click();
    toast(zh() ? '图已放到画布上，可以和别的面板拼在一起' : 'The chart is on the canvas, ready to be combined into a panel figure');
  } catch (err) { fail(err); } finally { busy(null); }
}

async function exportChart(format) {
  if (!plot.info) return;
  try {
    busy(format.toUpperCase());
    const out = await withPlotTable(plot.table, (source) =>
      api.download('/api/plot/export', {
        ...source, spec: plot.spec, theme: chartTheme(), format, lang: getLang(), dpi: plot.dpi,
      }));
    saveBlob(out.blob, out.filename);
    for (const n of out.notes) toast(n);
  } catch (err) { fail(err); } finally { busy(null); }
}

export function setupPlot() {
  const bar = document.getElementById('plot-toolbar');
  const styles = document.getElementById('plot-styles');
  const syncStyle = () => styleButton(styles, chartTheme());
  styles.addEventListener('click', async () => {
    const id = await chooseStyle(plot.theme, true, plot);
    if (id === undefined) return;
    plot.theme = id;
    plot.spec.palette = 'theme';
    plot.spec.colors = [];
    syncStyle();
    render();
  });
  on(EVENTS.THEME, () => {
    if (!plot.theme) { syncStyle(); render(); }
  });
  on(EVENTS.LANG, syncStyle);
  syncStyle();
  for (const fmt of ['svg', 'png', 'pdf', 'pptx']) {
    bar.append(el('button', { text: fmt.toUpperCase(), class: fmt === 'pptx' ? 'primary' : '', 'data-chart-action': '', disabled: true, onclick: () => exportChart(fmt) }));
  }

  const fileInput = document.getElementById('table-file');
  setupChartProject(plot, chartTheme);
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
      const out = await runJob(() => withPlotTable(table, (source) =>
        api.send('/api/plot/suggest', { ...source, prompt, spec: plot.spec })), zh() ? '想一想…' : 'Thinking...');
      if (out && table === plot.table && currentRender === plot.renderId) {
        plot.spec = out.spec;
        box.value = '';
        for (const n of out.info.notes || []) toast(n);
        await render();
      }
    } catch (err) { fail(err); }
  });

  on(EVENTS.TEMPLATE_PLOT, (e) => {
    loadTable({ text: e.detail.csv, template: e.detail });
  });
  on(EVENTS.LANG, () => {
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
