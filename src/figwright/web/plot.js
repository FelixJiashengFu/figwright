/* The chart tab: load a table, pick a chart, get the statistics a paper needs. */

import { api, runJob, withPlotTable } from './core/api.js';
import { announce, busy, el, fail, options, saveBlob, toast } from './core/dom.js';
import { EVENTS, emit, on } from './core/events.js';
import { state } from './core/state.js';
import { chooseStyle, styleButton } from './styles.js';
import { setupCaption, showCaption } from './chart-caption.js';
import { chartToCanvas } from './chart-to-canvas.js';
import { restoreChartProject, setupChartProject } from './chart-project.js';
import { say, sayAll } from './notes.js';
import { defaultFilterRule, filterControls } from './plot-filters.js';
import { hasOwnFields, kindPatch, ownFields } from './plot-kinds.js';
import { isIdColumn, kindColumns, startChart, startNote } from './plot-start.js';
import { chartSummary, drawStats, emptyStats, notesOf, statsExportCount } from './plot-stats.js';
import { publicationControls } from './plot-print.js';
import { reveal } from './panes.js';
import { getLang, name } from './i18n.js';

const plot = {
  theme: null, dpi: 600, table: null, view: null, lastFile: null, sheet: null, template: null,
  spec: {}, start: {}, info: null, shown: null, lastError: null, filtersOpen: false, loadId: 0, renderId: 0,
};

// Follow the drawing until the user chooses a separate chart style.
function chartTheme() { return plot.theme || state.editor.scene?.style.theme || state.meta.default_theme; }

function zh() { return getLang() === 'zh'; }

const count = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
const fmtInt = (n) => (typeof n === 'number' && Number.isFinite(n) ? n.toLocaleString('en-US') : String(n ?? ''));
const fmtVal = (v) => (v === null || v === undefined ? '—' : String(v));

function showTable(view = plot.view) {
  const out = plot.table;
  if (!out) return;
  const active = view || out;
  const preview = active.preview || out.preview;
  const cols = active.columns || out.columns;
  const rows = active.rows ?? out.rows;
  const totalRows = active.total_rows ?? out.rows;
  const filtered = Boolean(active.filtered);

  const box = document.getElementById('table-preview');
  const table = el('table');
  const head = el('tr');
  for (const c of preview.columns) head.append(el('th', { scope: 'col', text: c }));
  table.append(el('thead', {}, [head]));
  const body = el('tbody');
  for (const row of preview.rows) {
    const tr = el('tr');
    for (const v of row) tr.append(el('td', { text: String(v) }));
    body.append(tr);
  }
  table.append(body);
  box.replaceChildren(table);
  let metaHost = document.getElementById('table-meta-bar');
  if (!metaHost) {
    metaHost = el('div', { id: 'table-meta-bar', class: 'table-meta-bar' });
    box.after(metaHost);
  }
  const dimsText = filtered
    ? (zh() ? `${fmtInt(rows)} / ${fmtInt(totalRows)} 行 · 已筛选` : `${fmtInt(rows)} of ${fmtInt(totalRows)} rows · filtered`)
    : (zh() ? `${fmtInt(rows)} 行 × ${cols.length} 列` : `${count(rows, 'row')} × ${count(cols.length, 'column')}`);
  const metaParts = [el('span', { class: filtered ? 'table-dims filtered' : 'table-dims', text: dimsText })];
  if (plot.template?.desc) {
    const text = plot.template.desc[getLang()];
    const source = plot.template.source;
    metaParts.push(el('p', { class: 'note' }, [
      source ? el('a', { text, href: source, target: '_blank', rel: 'noopener noreferrer' }) : text,
    ]));
  }
  // How the table was read is said beside it: a comma read the wrong way changes every number.
  for (const text of sayAll(out.notes)) metaParts.push(el('p', { class: 'note', text }));
  metaHost.replaceChildren(...metaParts);
  const sheetSel = document.getElementById('sheet');
  sheetSel.classList.toggle('hidden', out.sheets.length < 2);
  options(sheetSel, out.sheets, null, plot.sheet || out.sheets[0]);

  let summaryHost = document.getElementById('table-summary-box');
  if (!summaryHost) {
    summaryHost = el('div', { id: 'table-summary-box' });
    metaHost.after(summaryHost);
  }
  const prevOpen = document.getElementById('table-summary')?.open;
  const details = el('details', { class: 'inline-help table-summary', id: 'table-summary', open: prevOpen ?? true }, [
    el('summary', { text: zh() ? `列摘要 · ${cols.length} 列` : `Column summary · ${count(cols.length, 'column')}` }),
  ]);
  if (out.header_row && !plot.template) {
    const row = el('input', { type: 'number', min: 1, step: 1, value: out.header_row });
    row.addEventListener('change', () => {
      if (row.checkValidity() && row.value) loadTable({ file: plot.lastFile, text: plot.lastText, sheet: plot.sheet, header: row.value });
    });
    details.append(el('label', { class: 'header-row' }, [zh() ? '表头在第' : 'Header in row', row, zh() ? '行' : '']));
  }
  const sTable = el('table');
  const sHead = el('tr', {}, [
    el('th', { scope: 'col', text: zh() ? '列名' : 'Column' }),
    el('th', { scope: 'col', text: zh() ? '类型' : 'Type' }),
    el('th', { scope: 'col', class: 'num', text: zh() ? '非空' : 'Filled' }),
  ]);
  sTable.append(el('thead', {}, [sHead]));
  const sBody = el('tbody');
  for (const col of cols) {
    const typeLabel = col.type === 'number' ? (zh() ? '数值' : 'number') : (zh() ? '文本' : 'text');
    const exText = (col.examples || []).join(', ');
    const miss = col.missing ?? Math.max(0, rows - col.rows);
    const metaNode = col.type === 'number'
      ? el('div', { class: 'col-stats', title: exText }, [
        el('span', {}, [zh() ? '最小: ' : 'Min: ', el('strong', { text: fmtVal(col.min) })]),
        el('span', {}, [zh() ? '最大: ' : 'Max: ', el('strong', { text: fmtVal(col.max) })]),
        el('span', {}, [zh() ? '均值: ' : 'Mean: ', el('strong', { text: fmtVal(col.mean) })]),
        el('span', {}, [zh() ? '中位: ' : 'Median: ', el('strong', { text: fmtVal(col.median) })]),
        el('span', { class: 'col-miss' }, [zh() ? '缺失: ' : 'Missing: ', el('strong', { text: fmtInt(miss) })]),
      ])
      : el('div', { class: 'col-ex', text: zh() ? `唯一: ${fmtInt(col.unique)} · 缺失: ${fmtInt(miss)}` : `Unique: ${fmtInt(col.unique)} · Missing: ${fmtInt(miss)}`, title: exText });
    const nameCell = el('th', { scope: 'row', class: 'col-cell' }, [
      el('div', { class: 'col-name', text: col.name }),
      metaNode,
    ]);
    sBody.append(el('tr', {}, [
      nameCell,
      el('td', { text: typeLabel }),
      el('td', { class: 'num', text: fmtInt(col.rows) }),
    ]));
  }
  sTable.append(sBody);
  details.append(el('div', { class: 'summary-wrap' }, [sTable]));
  summaryHost.replaceChildren(details);
}

async function loadTable({ file, sheet, text, template, header }) {
  const id = ++plot.loadId;
  const form = new FormData();
  if (file) form.append('file', file);
  if (sheet) form.append('sheet', sheet);
  if (text) form.append('text', text);
  if (header) form.append('header', header);
  busy(file?.name || (zh() ? '读取数据' : 'Reading the table'));
  try {
    const table = await api.form('/api/plot/table', form);
    if (id !== plot.loadId) return;
    plot.table = table;
    plot.view = null;
    plot.lastFile = file || null;
    plot.lastText = file ? null : text;
    plot.sheet = sheet || null;
    plot.template = template || null;
    plot.start = template || table.project ? {} : startChart(table);
    plot.spec = { ...plot.start.spec, ...template?.spec, ...template?.labels?.[getLang()] };
    if (plot.theme) plot.spec.palette = 'theme';
    restoreChartProject(plot);
    plot.info = null;
    plot.shown = null;
    plot.lastError = null;
    showTable();
    drawSpec();
    document.getElementById('chart').replaceChildren();
    showCaption('');
    emptyStats();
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

function syncDataMenu() {
  const pop = document.getElementById('plot-data-pop');
  if (!pop) return;
  const out = plot.info;
  const rows = out?.table?.rows ?? plot.table?.rows ?? 0;
  const statsRows = statsExportCount(out);
  const hits = out?.spec?.kind === 'volcano' ? ((out.counts?.up || 0) + (out.counts?.down || 0)) : 0;
  const items = [
    ['csv', zh() ? '筛选后 CSV' : 'Filtered CSV', rows ? fmtInt(rows) : '', !out],
    ['stats_csv', zh() ? '统计结果 CSV' : 'Statistics CSV', statsRows ? (zh() ? `${statsRows} 行` : count(statsRows, 'row')) : '', !out || !statsRows],
    ['volcano_hits_csv', zh() ? '火山图显著基因 CSV' : 'Volcano hits CSV', hits ? fmtInt(hits) : '', !out || !hits],
  ];
  for (const [fmt, label, badge, disabled] of items) {
    const btn = pop.querySelector(`[data-export-fmt="${fmt}"]`);
    if (!btn) continue;
    btn.disabled = disabled;
    btn.querySelector('.data-item-label').textContent = label;
    btn.querySelector('.data-item-count').textContent = badge;
  }
}

function syncActions(ready) {
  for (const button of document.querySelectorAll('[data-chart-action]')) button.disabled = !ready;
  syncDataMenu();
}

function detectCardinalityTarget(message) {
  const cols = plot.table?.columns || [];
  const limitMatch = /supports up to (\d+) (groups|categories|rows)/i.exec(message || '');
  if (!limitMatch) return null;
  const limit = Number(limitMatch[1]);
  const unit = limitMatch[2].toLowerCase();
  if (unit === 'rows') return { unit, limit, column: null, count: plot.table?.rows || 0 };
  const candidates = [];
  if (unit === 'groups' && plot.spec.group) candidates.push(plot.spec.group);
  if (unit === 'categories' && plot.spec.x) candidates.push(plot.spec.x);
  if (plot.spec.group) candidates.push(plot.spec.group);
  if (plot.spec.x) candidates.push(plot.spec.x);
  for (const c of cols) candidates.push(c.name);
  for (const cname of candidates) {
    const col = cols.find((c) => c.name === cname);
    if (col && col.unique > limit) return { unit, limit, column: col.name, count: col.unique };
  }
  return { unit, limit, column: plot.spec.group || plot.spec.x || cols[0]?.name || null, count: 0 };
}

/** Leaving a chart with its own fields, the columns are chosen again, and never one that only names the rows. */
const changeKind = (from, to) => ({ ...kindPatch(from, to), ...(hasOwnFields(from) && !hasOwnFields(to) && kindColumns(plot.table, to)) });

/** Leave the keyboard on a setting, or where one can go on from when the settings are not on screen. */
function focusSetting(id) {
  for (const node of [document.getElementById(id), document.querySelector('#tab-plot .panel-switch [aria-pressed="true"]'), document.getElementById('plot-styles')]) {
    if (!node?.getClientRects().length) continue;
    node.focus({ preventScroll: true });
    if (document.activeElement === node) return;
  }
}

/** A table that does not say which chart it is for: ask, instead of drawing something odd. */
function showChoices() {
  const { choices, skipped } = plot.start;
  const why = skipped?.length ? startNote({ skipped }, getLang()) : '';
  document.getElementById('chart').replaceChildren(el('div', { class: 'plot-error plot-choices' }, [
    el('h3', { text: zh() ? '选一种图' : 'Choose a chart' }),
    why && el('p', { text: why }),
    el('p', { text: zh() ? '从列名看不出该画哪种图。选一种开始，之后可以在「图表设置」里更改。'
      : 'The column names do not say which chart fits. Start with one of these; you can change it under Chart settings.' }),
    el('div', { class: 'row' }, choices.map((kind) => el('button', {
      type: 'button', text: name('plotKind', kind),
      onclick: () => { plot.start = {}; Object.assign(plot.spec, kindColumns(plot.table, kind)); focusSetting('plot-kind-field'); render(); },
    }))),
  ]));
}

function openFilterRecovery(target) {
  plot.filtersOpen = true;
  const filters = [...(plot.spec.filters || [])];
  if (target) {
    if (target.unit === 'rows') {
      if (!filters.some((f) => f.op === 'top_n' && !f.column)) {
        filters.push({ op: 'top_n', n: Math.min(50, target.limit || 200), column: null, by: null });
      }
    } else if (target.column && !filters.some((f) => f.column === target.column)) {
      const rule = defaultFilterRule(plot.table, target.column, 'in');
      if (rule.values?.length) rule.values = rule.values.slice(0, Math.min(4, target.limit || 4));
      filters.push(rule);
    }
    plot.spec.filters = filters;
    drawSpec();
    render();
  } else {
    drawSpec();
  }
  const panel = document.getElementById('plot-filters');
  if (panel) {
    panel.open = true;
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    reveal(panel).scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'nearest' });
  }
  focusSetting(plot.spec.filters?.length ? `filter-${plot.spec.filters.length - 1}-col` : 'plot-filter-add');
}

function showChartError(err) {
  const chart = document.getElementById('chart');
  const raw = err?.message || String(err || '');
  const msg = say(raw);
  const target = detectCardinalityTarget(raw);
  const zeroRows = /^No rows match the active filters/i.test(raw);
  // Keeping four of the hospital numbers would draw a chart of four patients.
  const column = plot.table?.columns.find((c) => c.name === target?.column);
  const ids = Boolean(column) && isIdColumn(column, plot.table.rows);
  const card = el('div', { class: 'plot-error', role: 'alert' }, [
    el('h3', { text: zh() ? '暂时无法绘制此图' : 'Chart could not be rendered' }),
    // The sentence about the column below says the same with its name.
    ids || !(target?.column && target.count) ? el('p', { text: msg }) : '',
  ]);
  if (ids) {
    card.append(el('p', {
      text: zh()
        ? `「${target.column}」几乎每行都不同，像是编号。请在「图表设置」里换一列。`
        : `"${target.column}" is different in almost every row, like an ID. Choose another column under Chart settings.`,
    }));
  } else if (target?.column && target.count) {
    card.append(el('p', {
      text: zh()
        ? `「${target.column}」这一列有 ${target.count} 个不同的值（上限 ${target.limit}）。请在「数据筛选」里只保留要画的。`
        : `Column "${target.column}" has ${target.count} different values (limit ${target.limit}). Filter to the ones you want to show.`,
    }));
  }
  const actions = el('div', { class: 'row' });
  if ((target && !ids) || zeroRows) {
    actions.append(el('button', {
      class: 'primary',
      id: 'plot-error-filter-btn',
      text: zh() ? '打开数据筛选' : 'Open filter',
      onclick: () => openFilterRecovery(target),
    }));
  }
  if (zeroRows || (plot.spec.filters || []).length) {
    actions.append(el('button', {
      class: 'ghost',
      id: 'plot-error-clear-filters-btn',
      text: zh() ? '清除筛选' : 'Clear filters',
      onclick: () => { plot.spec.filters = []; focusSetting('plot-kind-field'); render(); },
    }));
  }
  if (actions.childNodes.length) card.append(actions);
  chart.replaceChildren(card);
}

function labelChartSvg(out) {
  const svg = document.querySelector('#chart svg');
  if (!svg) return;
  svg.setAttribute('role', 'img');
  const caption = out?.caption?.[getLang()] || '';
  const title = out?.spec?.title || '';
  const kind = name('plotKind', out?.spec?.kind || 'bar');
  const label = [title, caption].filter(Boolean).join(' — ')
    || (zh() ? `数据图：${kind}` : `Chart: ${kind}`);
  svg.setAttribute('aria-label', label);
}

export async function render() {
  if (!plot.table) return;
  const id = ++plot.renderId;
  plot.info = null;
  syncActions(false);
  const chart = document.getElementById('chart');
  chart.removeAttribute('data-drawing');
  if (plot.start.choices) { plot.shown = null; showChoices(); drawSpec(); return; }
  if (plot.spec.limits) { drawSpec(); return; }   // a forest plot whose three columns are not chosen yet
  chart.setAttribute('data-drawing', '');   // the save and export keys wait for it
  try {
    const out = await withPlotTable(plot.table, (source) =>
      api.send('/api/plot/render', { ...source, spec: plot.spec, theme: chartTheme(), lang: getLang() }));
    if (id !== plot.renderId) return;
    plot.spec = out.spec;
    plot.info = out;
    plot.shown = out;
    plot.view = out.table || null;
    plot.lastError = null;
    showTable(plot.view);
    chart.innerHTML = out.svg;
    labelChartSvg(out);
    showCaption(out.caption[getLang()], notesOf(out, plot.table.notes).length);
    drawSpec();
    drawStats(out, plot.table.notes);
    syncActions(true);
    announce(`${zh() ? '图已画好：' : 'Chart ready: '}${chartSummary(out)}`);
  } catch (err) {
    if (id !== plot.renderId) return;
    const known = plot.lastError?.message === err.message;
    plot.lastError = err;
    plot.shown = null;
    showChartError(err);
    showCaption('');
    emptyStats();
    drawSpec();
    // The card in the stage says it, and is read out. On another tab nobody would see it.
    if (document.body.dataset.tab !== 'plot' && !known) fail(err);
  } finally {
    if (id === plot.renderId) chart.removeAttribute('data-drawing');
  }
}

function colorControls(spec, series, row, set, open) {
  const panel = el('details', { class: 'inline-help', id: 'plot-colors', open }, [
    el('summary', { style: 'padding:6px 0;font-weight:600;color:var(--ink)', text: zh() ? '逐项调色' : 'Edit individual colours' }),
    el('p', { class: 'note', text: zh() ? '颜色按绘制顺序应用。更换主题或配色会清除自定义色。'
      : 'Colours follow the drawing order. Choosing a style or palette clears them.' }),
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
    const hint = zh() ? '清空色号可还原此项' : 'Clear the field to reset this colour';
    group.append(el('input', { type: 'text', id: 'plot-hex-' + i, value: item.color, onchange: change,
      title: hint, 'aria-label': item.label + ' HEX · ' + hint, spellcheck: 'false', style: 'flex:1' }));
    panel.append(group);
  }
  panel.append(el('button', { class: 'ghost', text: zh() ? '还原配色' : 'Reset colours',
    disabled: !spec.colors?.some(Boolean), onclick: () => set({ colors: [] }) }));
  return panel;
}

function drawSpec() {
  const box = document.getElementById('plot-spec');
  document.getElementById('plot-ask-go').disabled = !plot.table;
  const printOpen = document.getElementById('plot-print')?.open;
  const colorsOpen = document.getElementById('plot-colors')?.open;
  const filtersOpen = document.getElementById('plot-filters')?.open ?? plot.filtersOpen;
  const focus = box.contains(document.activeElement) ? document.activeElement.id : '';
  const scrolled = [...box.querySelectorAll('.filter-checks')].map((list) => list.scrollTop);
  box.replaceChildren();
  if (!plot.table) {
    box.append(el('p', { class: 'note', text: zh() ? '先打开一个表格。' : 'Open a table first.' }));
    return;
  }
  const spec = plot.spec;
  const names = plot.table.columns.map((c) => c.name);
  const numeric = plot.table.columns.filter((c) => c.type === 'number').map((c) => c.name);
  const set = (patch) => {
    // The remark on how the first chart was chosen is over once the user chooses.
    if (['kind', 'x', 'y', 'group'].some((key) => key in patch)) plot.start = {};
    Object.assign(plot.spec, patch);
    render();
  };
  // Keep an unfinished choice without drawing it. The chart on screen no longer matches, so it cannot be exported.
  const hold = (patch) => { Object.assign(plot.spec, patch); plot.info = null; syncActions(false); drawSpec(); };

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
  const { choices } = plot.start;
  box.append(row('kind', zh() ? '图表类型' : 'Chart type', select(chartKinds, choices ? '' : kind, (v) => set(choices ? kindColumns(plot.table, v) : changeKind(kind, v)),
    'plotKind', choices && (zh() ? '请选择' : 'choose'))));
  if (choices) return;
  const note = startNote(plot.start, getLang());
  if (note) box.append(el('p', { class: 'note', style: 'margin:0 0 9px', text: note }));
  if (hasOwnFields(kind)) {
    ownFields(box, { spec, names, numeric, row, select, set, hold, table: plot.table, errors: state.meta.plot_errors });
  } else {
    box.append(row('x', kind === 'heatmap' ? (zh() ? '行标签' : 'Row labels') : (zh() ? '横轴' : 'X'), select(xNames, spec.x, (v) => set({ x: v }), null, blank)));
  }
  if (kind !== 'hist' && !hasOwnFields(kind)) {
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
    box.append(row('cmap', zh() ? '色阶' : 'Colour map', select(['viridis', 'cividis', 'magma', 'RdBu_r', 'PuOr'],
      spec.cmap === 'auto' ? '' : spec.cmap, (v) => set({ cmap: v || 'auto' }), null, blank)));
  } else if (kind !== 'volcano') {
    box.append(row('palette', zh() ? '配色' : 'Palette', select(state.meta.plot_palettes, spec.palette || 'theme',
      (v) => set({ palette: v, colors: [] }), 'palette')));
  }
  box.append(filterControls({
    table: plot.table, filter: plot.info?.filter, spec, names, numeric, set, hold, open: filtersOpen, onToggle: (on) => { plot.filtersOpen = on; },
  }));
  box.append(publicationControls({ spec, kind, row, set, open: printOpen, dpi: plot.dpi, onDpi: (dpi) => { plot.dpi = dpi; } }));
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
  box.querySelectorAll('.filter-checks').forEach((list, i) => { list.scrollTop = scrolled[i] || 0; });
  if (!focus) return;
  const same = document.getElementById(focus);
  // The control can be gone, with the rule it belonged to, or have nothing left to do.
  (same && !same.disabled ? same : focus.includes('filter-') && document.getElementById('plot-filter-add'))?.focus({ preventScroll: true });
}

function toCanvas() {
  if (!plot.info) return;
  const { spec } = plot.info;
  chartToCanvas({ table: plot.table, spec, theme: chartTheme(), title: spec.title || name('plotKind', spec.kind) });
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
    toast(out.notes);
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
  for (const fmt of ['svg', 'png', 'tiff', 'pdf', 'pptx']) {
    bar.append(el('button', { text: fmt.toUpperCase(), class: fmt === 'svg' ? 'primary' : '', 'data-chart-action': '', disabled: true, onclick: () => exportChart(fmt) }));
  }
  const dataBtn = el('button', {
    id: 'plot-data-btn', type: 'button', class: 'plot-data-btn', 'data-chart-action': '',
    disabled: true, 'aria-haspopup': 'menu', 'aria-expanded': 'false',
  }, [el('span', { id: 'plot-data-label', text: zh() ? '数据' : 'Data' }), el('span', { class: 'plot-data-caret', 'aria-hidden': 'true', text: '▾' })]);
  const dataPop = el('div', { id: 'plot-data-pop', class: 'plot-data-pop glass hidden', role: 'menu' }, [
    'csv', 'stats_csv', 'volcano_hits_csv',
  ].map((fmt) => el('button', {
    type: 'button', role: 'menuitem', class: 'plot-data-item', 'data-export-fmt': fmt, disabled: true,
    onclick: () => { closeDataMenu(); exportChart(fmt); },
  }, [el('span', { class: 'data-item-label' }), el('span', { class: 'data-item-count' })])));
  const closeDataMenu = () => {
    dataPop.classList.add('hidden');
    dataBtn.setAttribute('aria-expanded', 'false');
  };
  dataBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    const open = dataPop.classList.toggle('hidden');
    dataBtn.setAttribute('aria-expanded', String(!open));
    if (!open) syncDataMenu();
  });
  document.addEventListener('click', (e) => {
    if (!dataPop.classList.contains('hidden') && !dataPop.contains(e.target) && e.target !== dataBtn) closeDataMenu();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !dataPop.classList.contains('hidden')) { closeDataMenu(); dataBtn.focus(); }
  });
  bar.append(el('div', { class: 'plot-data-menu' }, [dataBtn, dataPop]));
  syncDataMenu();

  const fileInput = document.getElementById('table-file');
  setupChartProject(plot, chartTheme);
  setupCaption();
  emptyStats();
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
        api.send('/api/plot/suggest', { ...source, prompt, spec: plot.spec })), zh() ? '正在分析修改要求…' : 'Working out the change...');
      if (out && table === plot.table && currentRender === plot.renderId) {
        plot.spec = out.spec;
        box.value = '';
        toast(out.info.notes || []);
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
    const dataLabel = document.getElementById('plot-data-label');
    if (dataLabel) dataLabel.textContent = zh() ? '数据' : 'Data';
    syncDataMenu();
    drawSpec();
    if (plot.table) showTable(plot.view);
    // With a choice half made, the last chart is still on screen.
    const { shown } = plot;
    if (shown) {
      labelChartSvg(shown);
      showCaption(shown.caption[getLang()], notesOf(shown, plot.table.notes).length);
      drawStats(shown, plot.table.notes);
      return;
    }
    emptyStats();
    if (plot.start.choices) showChoices();
    else if (plot.lastError) showChartError(plot.lastError);
  });
  drawSpec();
}
