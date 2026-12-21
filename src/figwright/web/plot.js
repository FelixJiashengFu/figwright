/* The chart tab: load a table, pick a chart, get the statistics a paper needs. */

import { api, runJob, withPlotTable } from './core/api.js';
import { busy, el, fail, options, saveBlob, toast } from './core/dom.js';
import { EVENTS, emit, on } from './core/events.js';
import { state } from './core/state.js';
import { chooseStyle, styleButton } from './styles.js';
import { restoreChartProject, setupChartProject } from './chart-project.js';
import { say, sayAll } from './notes.js';
import { getLang, name } from './i18n.js';

const plot = {
  theme: null, dpi: 600, table: null, lastFile: null, sheet: null, template: null,
  spec: {}, info: null, lastError: null, filtersOpen: false, loadId: 0, renderId: 0,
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
  let metaHost = document.getElementById('table-meta-bar');
  if (!metaHost) {
    metaHost = el('div', { id: 'table-meta-bar', class: 'table-meta-bar' });
    box.after(metaHost);
  }
  const metaParts = [el('span', { class: 'table-dims', text: `${out.rows} ${zh() ? '行' : 'rows'} × ${out.columns.length} ${zh() ? '列' : 'columns'}` })];
  if (plot.template?.desc) {
    const text = plot.template.desc[getLang()];
    const source = plot.template.source;
    metaParts.push(el('p', { class: 'note' }, [
      source ? el('a', { text, href: source, target: '_blank', rel: 'noopener noreferrer' }) : text,
    ]));
  }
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
    el('summary', { text: `${zh() ? '列摘要' : 'Column summary'} · ${out.columns.length} ${zh() ? '列' : 'columns'}` }),
  ]);
  const sTable = el('table');
  const sHead = el('tr', {}, [
    el('th', { text: zh() ? '列名 / 示例' : 'Column / Examples' }),
    el('th', { text: zh() ? '类型' : 'Type' }),
    el('th', { class: 'num', text: zh() ? '唯一' : 'Unique' }),
    el('th', { class: 'num', text: zh() ? '非空' : 'Non-null' }),
  ]);
  sTable.append(el('thead', {}, [sHead]));
  const sBody = el('tbody');
  for (const col of out.columns) {
    const typeLabel = col.type === 'number' ? (zh() ? '数值' : 'number') : (zh() ? '文本' : 'text');
    const exText = (col.examples || []).join(', ');
    const nameCell = el('td', { class: 'col-cell' }, [
      el('div', { class: 'col-name', text: col.name }),
      el('div', { class: 'col-ex', text: exText, title: exText }),
    ]);
    sBody.append(el('tr', {}, [
      nameCell,
      el('td', { text: typeLabel }),
      el('td', { class: 'num', text: String(col.unique) }),
      el('td', { class: 'num', text: String(col.rows) }),
    ]));
  }
  sTable.append(sBody);
  details.append(el('div', { class: 'summary-wrap' }, [sTable]));
  summaryHost.replaceChildren(details);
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
    plot.lastError = null;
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

function defaultFilterRule(colName, preferredOp) {
  const opts = plot.table?.filter_options || {};
  const fallbackCol = colName || plot.table?.columns?.[0]?.name || '';
  const info = opts[fallbackCol];
  if (preferredOp === 'top_n') {
    return { op: 'top_n', n: 20, column: colName || null, by: null };
  }
  if (preferredOp === 'range' || (!preferredOp && info?.type === 'number' && (!info.values || info.values.length > 12))) {
    return { column: fallbackCol, op: 'range', min: info?.min ?? 0, max: info?.max ?? null };
  }
  const initialVals = (info?.values || []).slice(0, 4);
  if (!initialVals.length) {
    const colDesc = plot.table?.columns?.find((c) => c.name === fallbackCol);
    if (colDesc?.examples?.length) initialVals.push(String(colDesc.examples[0]));
  }
  return { column: fallbackCol, op: preferredOp || 'in', values: initialVals };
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

function openFilterRecovery(target) {
  plot.filtersOpen = true;
  const filters = [...(plot.spec.filters || [])];
  if (target) {
    if (target.unit === 'rows') {
      if (!filters.some((f) => f.op === 'top_n' && !f.column)) {
        filters.push({ op: 'top_n', n: Math.min(50, target.limit || 200), column: null, by: null });
      }
    } else if (target.column && !filters.some((f) => f.column === target.column)) {
      const rule = defaultFilterRule(target.column, 'in');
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
    panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }
}

function showChartError(err) {
  const chart = document.getElementById('chart');
  const raw = err?.message || String(err || '');
  const msg = say(raw);
  const target = detectCardinalityTarget(raw);
  const zeroRows = /^No rows match the active filters/i.test(raw);
  const card = el('div', { class: 'plot-error', role: 'alert' }, [
    el('h3', { text: zh() ? '暂时无法绘制此图' : 'Chart could not be rendered' }),
    el('p', { text: msg }),
  ]);
  if (target?.column && target.count) {
    card.append(el('p', {
      text: zh()
        ? `当前列「${target.column}」包含 ${target.count} 个唯一值（上限 ${target.limit}）。可直接在右侧筛选保留目标分组。`
        : `Column "${target.column}" has ${target.count} unique values (limit ${target.limit}). Filter to your target subset to render.`,
    }));
  }
  const actions = el('div', { class: 'row' });
  if (target || zeroRows) {
    actions.append(el('button', {
      class: 'primary',
      id: 'plot-error-filter-btn',
      text: zh() ? '打开数据筛选' : 'Open Filter',
      onclick: () => openFilterRecovery(target),
    }));
  }
  if (zeroRows || (plot.spec.filters || []).length) {
    actions.append(el('button', {
      class: 'ghost',
      id: 'plot-error-clear-filters-btn',
      text: zh() ? '清除筛选' : 'Clear filters',
      onclick: () => { plot.spec.filters = []; render(); },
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
  try {
    const out = await withPlotTable(plot.table, (source) =>
      api.send('/api/plot/render', { ...source, spec: plot.spec, theme: chartTheme(), lang: getLang() }));
    if (id !== plot.renderId) return;
    plot.spec = out.spec;
    plot.info = out;
    if (plot.lastError) {
      document.getElementById('toast')?.classList.add('hidden');
    }
    plot.lastError = null;
    document.getElementById('chart').innerHTML = out.svg;
    labelChartSvg(out);
    document.getElementById('plot-caption').textContent = out.caption[getLang()] || '';
    drawSpec();
    drawStats(out);
    syncActions(true);
  } catch (err) {
    if (id !== plot.renderId) return;
    plot.lastError = err;
    showChartError(err);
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

function filterControls(spec, names, numeric, set, open) {
  const label = (cn, en) => (zh() ? cn : en);
  const filters = Array.isArray(spec.filters) ? spec.filters : [];
  const opts = plot.table?.filter_options || {};
  const flt = plot.info?.filter;
  const totalRows = flt?.total_rows ?? plot.table?.rows ?? 0;
  const keptRows = flt?.kept_rows ?? totalRows;
  const rowBadge = flt?.active
    ? label(`保留 ${keptRows} / ${totalRows} 行`, `${keptRows} / ${totalRows} rows`)
    : label(`${totalRows} 行`, `${totalRows} rows`);
  const summaryText = label('数据筛选', 'Filter')
    + (filters.length ? ` (${filters.length})` : '')
    + ` · ${rowBadge}`;

  const panel = el('details', { class: 'inline-help', id: 'plot-filters', open }, [
    el('summary', { style: 'padding:6px 0;font-weight:600;color:var(--ink)', text: summaryText }),
  ]);
  panel.addEventListener('toggle', () => { plot.filtersOpen = panel.open; });

  const updateRule = (idx, nextRule, triggerRender = true) => {
    const next = filters.map((r, i) => (i === idx ? nextRule : r));
    if (triggerRender) set({ filters: next });
    else { plot.spec.filters = next; drawSpec(); }
  };
  const removeRule = (idx) => set({ filters: filters.filter((_, i) => i !== idx) });

  for (const [idx, rule] of filters.entries()) {
    const op = rule.op || 'in';
    const colName = rule.column || '';
    const colInfo = colName ? opts[colName] : null;
    const isNum = colName && numeric.includes(colName);
    const card = el('div', { class: 'filter-rule' });

    // Column selector
    const colSel = el('select', { 'aria-label': label('筛选列', 'Filter column') });
    if (op === 'top_n') {
      colSel.append(el('option', { value: '', text: label('全部行', 'All rows'), selected: !colName }));
    }
    for (const n of names) colSel.append(el('option', { value: n, text: n, selected: n === colName }));
    colSel.addEventListener('change', () => {
      const nextCol = colSel.value || null;
      if (op === 'top_n') {
        updateRule(idx, { op: 'top_n', n: rule.n || 10, column: nextCol, by: rule.by || null });
      } else {
        const nextOp = op === 'range' && !numeric.includes(nextCol) ? 'in' : op;
        updateRule(idx, defaultFilterRule(nextCol, nextOp));
      }
    });

    // Operator selector
    const opChoices = [
      ['in', label('仅保留', 'Keep')],
      ['not_in', label('排除', 'Exclude')],
    ];
    if (isNum || op === 'range') opChoices.push(['range', label('数值范围', 'Range')]);
    opChoices.push(['top_n', label('前 N 项', 'Top N')]);
    const opSel = el('select', { 'aria-label': label('筛选方式', 'Filter operator') });
    for (const [key, text] of opChoices) opSel.append(el('option', { value: key, text, selected: key === op }));
    opSel.addEventListener('change', () => {
      const nextOp = opSel.value;
      const targetCol = nextOp === 'range' ? (isNum ? colName : numeric[0] || colName) : (colName || names[0]);
      updateRule(idx, defaultFilterRule(targetCol, nextOp));
    });

    const delBtn = el('button', {
      type: 'button', class: 'ghost', title: label('删除筛选', 'Remove filter'),
      text: '×', onclick: () => removeRule(idx),
    });
    card.append(el('div', { class: 'filter-head' }, [colSel, opSel, delBtn]));

    // Operator-specific value inputs
    if (op === 'in' || op === 'not_in') {
      const selected = new Set((rule.values || []).map(String));
      if (colInfo?.values?.length) {
        const bar = el('div', { class: 'filter-checks-bar' }, [
          el('span', { text: label(`已选 ${selected.size} / ${colInfo.values.length}`, `${selected.size} / ${colInfo.values.length} selected`) }),
          el('span', { style: 'display:flex;gap:4px' }, [
            el('button', {
              type: 'button', class: 'ghost', text: label('全选', 'All'),
              onclick: () => updateRule(idx, { column: colName, op, values: [...colInfo.values] }),
            }),
            el('button', {
              type: 'button', class: 'ghost', text: label('清空', 'None'),
              onclick: () => updateRule(idx, { column: colName, op, values: [] }, false),
            }),
          ]),
        ]);
        const list = el('div', { class: 'filter-checks' });
        for (const val of colInfo.values) {
          const cb = el('input', { type: 'checkbox', checked: selected.has(val) });
          cb.addEventListener('change', () => {
            const nextVals = colInfo.values.filter((v) => (v === val ? cb.checked : selected.has(v)));
            updateRule(idx, { column: colName, op, values: nextVals }, nextVals.length > 0);
          });
          list.append(el('label', {}, [cb, el('span', { text: val })]));
        }
        card.append(bar, list);
        if (!selected.size) {
          card.append(el('p', { class: 'note', text: label('请至少勾选一个值以应用筛选。', 'Select at least one value to apply.') }));
        }
      } else {
        const inp = el('input', {
          type: 'text',
          value: (rule.values || []).join(', '),
          placeholder: label('用逗号分隔多个值', 'Comma-separated values'),
        });
        inp.addEventListener('change', () => {
          const vals = inp.value.split(',').map((s) => s.trim()).filter(Boolean);
          if (vals.length) updateRule(idx, { column: colName, op, values: vals });
        });
        card.append(inp);
      }
    } else if (op === 'range') {
      const minIn = el('input', {
        type: 'number', step: 'any',
        value: rule.min ?? '',
        placeholder: colInfo?.min !== undefined ? `${label('最小', 'Min')} (${colInfo.min})` : label('最小值', 'Min'),
        'aria-label': label('最小值', 'Min'),
      });
      const maxIn = el('input', {
        type: 'number', step: 'any',
        value: rule.max ?? '',
        placeholder: colInfo?.max !== undefined ? `${label('最大', 'Max')} (${colInfo.max})` : label('最大值', 'Max'),
        'aria-label': label('最大值', 'Max'),
      });
      const applyRange = () => {
        const lo = minIn.value === '' ? null : Number(minIn.value);
        const hi = maxIn.value === '' ? null : Number(maxIn.value);
        if (lo === null && hi === null) return;
        if ((lo !== null && !Number.isFinite(lo)) || (hi !== null && !Number.isFinite(hi))) return;
        if (lo !== null && hi !== null && lo > hi) {
          toast(label('最小值不能大于最大值', 'Min cannot be greater than max'), true);
          return;
        }
        updateRule(idx, { column: colName, op: 'range', min: lo, max: hi });
      };
      minIn.addEventListener('change', applyRange);
      maxIn.addEventListener('change', applyRange);
      card.append(el('div', { class: 'filter-range' }, [minIn, el('span', { text: '–' }), maxIn]));
    } else if (op === 'top_n') {
      const nIn = el('input', {
        type: 'number', min: 1, step: 1, value: rule.n ?? 10,
        'aria-label': 'N', style: 'width:76px;flex:0 0 76px',
      });
      nIn.addEventListener('change', () => {
        const n = Math.max(1, Math.round(Number(nIn.value) || 1));
        updateRule(idx, { op: 'top_n', n, column: colName || null, by: rule.by || null });
      });
      const bySel = el('select', { 'aria-label': label('排序依据', 'Sort by') }, [
        el('option', { value: '', text: label('默认顺序/频次', 'Order / frequency'), selected: !rule.by }),
        ...numeric.map((c) => el('option', { value: c, text: `${label('按', 'by')} ${c}`, selected: c === rule.by })),
      ]);
      bySel.addEventListener('change', () => {
        updateRule(idx, { op: 'top_n', n: rule.n || 10, column: colName || null, by: bySel.value || null });
      });
      card.append(el('div', { class: 'filter-range' }, [nIn, bySel]));
    }
    panel.append(card);
  }

  panel.append(el('div', { class: 'row' }, [
    el('button', {
      type: 'button', class: 'ghost grow', id: 'plot-filter-add',
      text: label('+ 添加筛选', '+ Add filter'),
      onclick: () => {
        plot.filtersOpen = true;
        const target = spec.group || spec.x || names[0];
        const next = [...filters, defaultFilterRule(target)];
        set({ filters: next });
      },
    }),
    el('button', {
      type: 'button', class: 'ghost', id: 'plot-filter-clear',
      text: label('清除筛选', 'Clear filters'),
      disabled: !filters.length,
      onclick: () => set({ filters: [] }),
    }),
  ]));
  return panel;
}

function drawSpec() {
  const box = document.getElementById('plot-spec');
  const printOpen = document.getElementById('plot-print')?.open;
  const colorsOpen = document.getElementById('plot-colors')?.open;
  const filtersOpen = document.getElementById('plot-filters')?.open ?? plot.filtersOpen;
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
  box.append(filterControls(spec, names, numeric, set, filtersOpen));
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
  const groups = st.groups || [];
  if (groups.length) {
    const table = el('table');
    table.append(el('caption', { text: zh() ? '分组统计' : 'Group summaries' }));
    table.append(el('thead', {}, [el('tr', {}, [
      el('th', { scope: 'col', text: zh() ? '分组' : 'Group' }),
      el('th', { scope: 'col', text: zh() ? '样本量' : 'n' }),
      el('th', { scope: 'col', text: zh() ? '均值 ± 标准差' : 'Mean ± SD' }),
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
    table.append(el('caption', { text: zh() ? '两两比较' : 'Pairwise comparisons' }));
    table.append(el('thead', {}, [el('tr', {}, [
      el('th', { scope: 'col', text: zh() ? '比较' : 'Comparison' }),
      el('th', { scope: 'col', text: zh() ? 'p 值' : 'p-value' }),
      el('th', { scope: 'col', text: zh() ? '显著性' : 'Significance' }),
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
    bar.append(el('button', { text: fmt.toUpperCase(), class: fmt === 'svg' ? 'primary' : '', 'data-chart-action': '', disabled: true, onclick: () => exportChart(fmt) }));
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
      labelChartSvg(plot.info);
      document.getElementById('plot-caption').textContent = plot.info.caption[getLang()] || '';
      drawStats(plot.info);
    } else if (plot.lastError) {
      showChartError(plot.lastError);
    }
  });
  drawSpec();
}
