/* The filter section of the chart settings: which rows of the table are drawn. */

import { el, icon, toast } from './core/dom.js';
import { getLang } from './i18n.js';

/** A first rule for a column: a few of its values, or its whole range. */
export function defaultFilterRule(table, colName, preferredOp) {
  const opts = table?.filter_options || {};
  const fallbackCol = colName || table?.columns?.[0]?.name || '';
  const info = opts[fallbackCol];
  if (preferredOp === 'top_n') {
    return { op: 'top_n', n: 20, column: colName || null, by: null };
  }
  if (preferredOp === 'range' || (!preferredOp && info?.type === 'number' && (!info.values || info.values.length > 12))) {
    return { column: fallbackCol, op: 'range', min: info?.min ?? 0, max: info?.max ?? null };
  }
  const initialVals = (info?.values || []).slice(0, 4);
  if (!initialVals.length) {
    const colDesc = table?.columns?.find((c) => c.name === fallbackCol);
    if (colDesc?.examples?.length) initialVals.push(String(colDesc.examples[0]));
  }
  return { column: fallbackCol, op: preferredOp || 'in', values: initialVals };
}

/**
 * The filter section. Every control has a stable id, because the settings panel is
 * rebuilt after each change and gives the focus back by id. `hold` keeps a change
 * without drawing the chart, for a rule that is not complete yet.
 */
export function filterControls({ table, filter: flt, spec, names, numeric, set, hold, open, onToggle }) {
  const label = (cn, en) => (getLang() === 'zh' ? cn : en);
  const filters = Array.isArray(spec.filters) ? spec.filters : [];
  const opts = table?.filter_options || {};
  const totalRows = flt?.total_rows ?? table?.rows ?? 0;
  const keptRows = flt?.kept_rows ?? totalRows;
  const rowBadge = flt?.active
    ? label(`保留 ${keptRows} / ${totalRows} 行`, `${keptRows} / ${totalRows} rows`)
    : label(`${totalRows} 行`, `${totalRows} rows`);
  const summaryText = label('数据筛选', 'Filter')
    + (filters.length ? label(`（${filters.length}）`, ` (${filters.length})`) : '')
    + ` · ${rowBadge}`;

  const panel = el('details', { class: 'inline-help', id: 'plot-filters', open }, [
    el('summary', { style: 'padding:6px 0;font-weight:600;color:var(--ink)', text: summaryText }),
  ]);
  panel.addEventListener('toggle', () => onToggle(panel.open));

  const updateRule = (idx, nextRule, triggerRender = true) => {
    const next = filters.map((r, i) => (i === idx ? nextRule : r));
    (triggerRender ? set : hold)({ filters: next });
  };
  const removeRule = (idx) => set({ filters: filters.filter((_, i) => i !== idx) });

  for (const [idx, rule] of filters.entries()) {
    const op = rule.op || 'in';
    const colName = rule.column || '';
    const colInfo = colName ? opts[colName] : null;
    const isNum = colName && numeric.includes(colName);
    const id = `filter-${idx}`;
    const card = el('div', { class: 'filter-rule', role: 'group', 'aria-label': label(`第 ${idx + 1} 条筛选`, `Filter ${idx + 1}`) });

    // Column selector
    const colSel = el('select', { id: `${id}-col`, 'aria-label': label('筛选列', 'Filter column') });
    if (op === 'top_n') {
      colSel.append(el('option', { value: '', text: label('全部行', 'All rows'), selected: !colName }));
    }
    if (colName && !names.includes(colName)) {
      colSel.append(el('option', { value: colName, text: label(`${colName}（表里没有）`, `${colName} (not in this table)`), selected: true }));
    }
    for (const n of names) colSel.append(el('option', { value: n, text: n, selected: n === colName }));
    colSel.addEventListener('change', () => {
      const nextCol = colSel.value || null;
      if (op === 'top_n') {
        updateRule(idx, { op: 'top_n', n: rule.n || 10, column: nextCol, by: rule.by || null });
      } else {
        const nextOp = op === 'range' && !numeric.includes(nextCol) ? 'in' : op;
        updateRule(idx, defaultFilterRule(table, nextCol, nextOp));
      }
    });

    // Operator selector
    const opChoices = [
      ['in', label('仅保留', 'Keep')],
      ['not_in', label('排除', 'Exclude')],
    ];
    if (isNum || op === 'range') opChoices.push(['range', label('数值范围', 'Range')]);
    opChoices.push(['top_n', label('前 N 项', 'Top N')]);
    const opSel = el('select', { id: `${id}-op`, 'aria-label': label('筛选方式', 'Filter operator') });
    for (const [key, text] of opChoices) opSel.append(el('option', { value: key, text, selected: key === op }));
    opSel.addEventListener('change', () => {
      const nextOp = opSel.value;
      const targetCol = nextOp === 'range' ? (isNum ? colName : numeric[0] || colName) : (colName || names[0]);
      updateRule(idx, defaultFilterRule(table, targetCol, nextOp));
    });

    const delBtn = el('button', {
      type: 'button', class: 'ghost', id: `${id}-remove`, title: label('删除筛选', 'Remove filter'),
      'aria-label': label(`删除第 ${idx + 1} 条筛选`, `Remove filter ${idx + 1}`),
      html: icon('close'), onclick: () => removeRule(idx),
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
              type: 'button', class: 'ghost', id: `${id}-all`, text: label('全选', 'All'),
              onclick: () => updateRule(idx, { column: colName, op, values: [...colInfo.values] }),
            }),
            el('button', {
              type: 'button', class: 'ghost', id: `${id}-none`, text: label('清空', 'None'),
              onclick: () => updateRule(idx, { column: colName, op, values: [] }, false),
            }),
          ]),
        ]);
        const list = el('div', { class: 'filter-checks' });
        for (const [i, val] of colInfo.values.entries()) {
          const cb = el('input', { type: 'checkbox', id: `${id}-val-${i}`, checked: selected.has(val) });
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
          type: 'text', id: `${id}-values`,
          'aria-label': label('筛选值，用逗号分隔', 'Filter values, comma-separated'),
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
        type: 'number', step: 'any', id: `${id}-min`,
        value: rule.min ?? '',
        placeholder: colInfo?.min !== undefined ? `${label('最小', 'Min')} (${colInfo.min})` : label('最小值', 'Min'),
        'aria-label': label('最小值', 'Min'),
      });
      const maxIn = el('input', {
        type: 'number', step: 'any', id: `${id}-max`,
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
        type: 'number', min: 1, step: 1, id: `${id}-n`, value: rule.n ?? 10,
        'aria-label': 'N', style: 'width:76px;flex:0 0 76px',
      });
      nIn.addEventListener('change', () => {
        const n = Math.max(1, Math.round(Number(nIn.value) || 1));
        updateRule(idx, { op: 'top_n', n, column: colName || null, by: rule.by || null });
      });
      const bySel = el('select', { id: `${id}-by`, 'aria-label': label('排序依据', 'Sort by') }, [
        el('option', { value: '', text: label('默认顺序/频次', 'Order / frequency'), selected: !rule.by }),
        rule.by && !numeric.includes(rule.by) ? el('option', { value: rule.by, text: label(`按 ${rule.by}（没有这个数值列）`, `by ${rule.by} (no such number column)`), selected: true }) : '',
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
        onToggle(true);
        const target = spec.group || spec.x || names[0];
        const next = [...filters, defaultFilterRule(table, target)];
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
