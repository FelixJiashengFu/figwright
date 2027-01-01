/* Settings for survival, dose-response and forest plots.
 *
 * These charts read their columns by role (time, event, limits) instead of X
 * and Y, so they have their own fields next to the general ones in plot.js.
 */

import { el } from './core/dom.js';
import { getLang } from './i18n.js';

const OWN = ['survival', 'dose', 'forest'];

export function hasOwnFields(kind) { return OWN.includes(kind); }

/**
 * What changes when the chart kind does. Moving to or from one of these charts
 * drops the column choices and switches, because a column that was a good Y is
 * rarely an event status: the server then matches the table afresh.
 */
export function kindPatch(from, to) {
  if (!hasOwnFields(from) && !hasOwnFields(to)) return { kind: to };
  const cleared = Object.fromEntries(['x', 'y', 'group', 'facet_col', 'facet_row', 'label', 'error', 'stats', 'fit', 'logx', 'logy',
    'at_risk', 'event_value', 'colors', 'xlabel', 'ylabel', 'limits'].map((key) => [key, undefined]));
  return { ...cleared, kind: to };
}

/**
 * What changes when one of a forest plot's three columns (0 estimate, 1 lower
 * limit, 2 upper limit) is chosen. A set that is not complete is kept in place in
 * `limits`, which only this page reads: a column must not slide into another role
 * because the one before it is still empty. Setting one of three back to automatic
 * lets the server match them all again.
 */
export function forestColumns(spec, role, value) {
  const now = spec.limits || [0, 1, 2].map((i) => spec.y?.[i] || null);
  const restart = !value && now.every(Boolean);
  const next = now.map((column, i) => (i === role ? value : column === value ? null : column));
  if (restart || !next.some(Boolean)) return { y: [], limits: undefined };
  return next.every(Boolean) ? { y: next, limits: undefined } : { y: [], limits: next };
}

/**
 * Append the fields for one of these charts. The other arguments are the panel's own
 * helpers; `hold` keeps a change without drawing, for a choice that is not complete.
 */
export function ownFields(box, { spec, names, numeric, row, select, set, hold, table, errors }) {
  const zh = getLang() === 'zh';
  const say = (cn, en) => (zh ? cn : en);
  const auto = say('自动', 'auto');
  const [y] = spec.y || [];
  const pick = (key, label, list, value, patch, blank = auto) =>
    box.append(row(key, label, select(list, value, (v) => set(patch(v || null)), null, blank)));
  const check = (key, label, on, patch) => {
    const input = el('input', { id: `plot-${key}-field`, type: 'checkbox', checked: on });
    input.addEventListener('change', () => set(patch(input.checked)));
    box.append(el('label', { class: 'check own-check' }, [input, el('span', { text: label })]));
  };
  const group = (label) => pick('group', label, names.filter((n) => n !== spec.x && !(spec.y || []).includes(n)),
    spec.group, (v) => ({ group: v }), say('不分组', 'none'));

  if (spec.kind === 'survival') {
    pick('x', say('随访时间', 'Time'), numeric.filter((n) => n !== y), spec.x, (v) => ({ x: v }));
    pick('y', say('事件状态', 'Event'), names.filter((n) => n !== spec.x), y, (v) => ({ y: v ? [v] : [], event_value: null }));
    const values = table.filter_options?.[y]?.values || [];
    const read = spec.coding?.event || [];
    if ((values.length > 1 && values.length <= 12) || spec.event_value) {
      pick('event_value', say('事件取值', 'Event value'), [...new Set([...values, spec.event_value].filter(Boolean))],
        spec.event_value, (v) => ({ event_value: v }),
        read.length ? say(`自动（${read.join('、')}）`, `auto (${read.join(', ')})`) : auto);
    }
    group(say('分组', 'Group'));
    check('stats', say('Log-rank 检验和风险比', 'Log-rank test and hazard ratio'), spec.stats !== false, (v) => ({ stats: v }));
    check('at_risk', say('风险人数表', 'Number at risk'), spec.at_risk !== false, (v) => ({ at_risk: v }));
    check('error', say('95% 置信带', '95% confidence band'), spec.error !== null, (v) => ({ error: v ? 'ci95' : null }));
    check('points', say('标出删失', 'Mark censored observations'), spec.points !== false, (v) => ({ points: v }));
  } else if (spec.kind === 'dose') {
    pick('x', say('剂量或浓度', 'Dose'), numeric.filter((n) => n !== y), spec.x, (v) => ({ x: v }));
    pick('y', say('反应', 'Response'), numeric.filter((n) => n !== spec.x), y, (v) => ({ y: v ? [v] : [] }));
    group(say('化合物', 'Compound'));
    box.append(row('error', say('误差线', 'Error'), select([...errors, 'none'], spec.error || 'none',
      (v) => set({ error: v === 'none' ? null : v }), 'plotError')));
    check('fit', say('四参数拟合，标出 EC50 或 IC50', 'Four-parameter fit with EC50 or IC50'), spec.fit !== false, (v) => ({ fit: v }));
    check('points', say('显示每个重复', 'Show every replicate'), spec.points !== false, (v) => ({ points: v }));
    check('logx', say('剂量取对数轴', 'Log dose axis'), spec.logx !== false, (v) => ({ logx: v }));
  } else {
    const chosen = spec.limits || spec.y || [];
    pick('x', say('研究名称', 'Study'), names.filter((n) => !chosen.includes(n)), spec.x, (v) => ({ x: v }));
    for (const [role, key, label] of [[0, 'y', say('估计值', 'Estimate')], [1, 'low', say('置信下限', 'Lower limit')], [2, 'high', say('置信上限', 'Upper limit')]]) {
      box.append(row(key, label, select(numeric, chosen[role], (v) => {
        const patch = forestColumns(spec, role, v || null);
        (patch.limits ? hold : set)(patch);
      }, null, spec.limits ? say('请选择', 'choose') : auto)));
    }
    if (spec.limits) box.append(el('p', { class: 'note', text: say('三列都选好后才会画图。', 'The chart is drawn once all three columns are chosen.') }));
    group(say('亚组', 'Subgroup'));
    check('fit', say('随机效应合并', 'Random-effects pooling'), Boolean(spec.fit), (v) => ({ fit: v }));
    check('logx', say('比值，用对数轴（RR、OR、HR）', 'Ratio on a log axis (RR, OR, HR)'), Boolean(spec.logx), (v) => ({ logx: v }));
  }
}
