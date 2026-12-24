/* The first chart for a table nobody has said anything about.
 *
 * The server draws bars unless told otherwise. That suits a table of groups, but a
 * patient list opens with one bar per hospital number. Whether a table is one for a
 * survival, dose-response or forest plot is decided by the server alone (table.start),
 * by the same rules that match the columns when such a chart is drawn. The rest is
 * picked here: it says in the panel what it went by, and asks when nothing fits. No DOM here.
 */

/** The server draws at most this many categories. */
const MAX_BARS = 40;

const words = (list) => new RegExp(`(^|[^a-z])(${list})([^a-z]|$)`, 'i');
const either = (latin, chinese) => (name) => words(latin).test(name) || new RegExp(chinese).test(name);
const named = {
  id: either('id|ids|mrn|no|number|patients?|subjects?|participants?|sample ?id|case ?no', '编号|序号|住院号|病历号|病案号|门诊号|登记号|身份证|姓名|受试者|患者$|病人$'),
  change: either('log2?fc|log2?_?fold_?change|log2foldchange', '差异倍数'),
  p: either('p|p[ ._]?val(ue)?|p[ ._]?adj|fdr|q[ ._]?val(ue)?', 'p ?值|P ?值'),
};

/** A column that names each row, such as a hospital number: neither a group nor a measurement. */
export function isIdColumn(column, rows) {
  if (rows <= 12 || column.unique < rows * 0.9) return false;
  if (named.id(column.name)) return column.type !== 'number' || column.examples.every((v) => Number.isInteger(Number(v)));
  return column.type !== 'number' && column.unique > MAX_BARS;
}

/** Groups for the X axis and up to four measurements to compare in them, or null when there are none. */
function groupedColumns(table) {
  const real = table.columns.filter((c) => c.unique > 1 && !isIdColumn(c, table.rows));
  const numbers = real.filter((c) => c.type === 'number');
  const group = real.find((c) => c.type !== 'number' && c.unique <= MAX_BARS);
  if (!numbers.length || (!group && table.columns.some((c) => c.type !== 'number'))) return null;
  return { ...(group && { x: group.name }), y: numbers.sort((a, b) => b.unique - a.unique).slice(0, 4).map((c) => c.name) };
}

/** The column choices for one chart kind, leaving out columns that only name the rows. */
export function kindColumns(table, kind) {
  const numbers = table.columns.filter((c) => c.type === 'number' && c.unique > 1 && !isIdColumn(c, table.rows)).map((c) => c.name);
  if (kind === 'scatter') return { kind, x: numbers[0], y: numbers.slice(1, 2) };
  if (kind === 'hist') return { kind, x: numbers[0], y: [] };
  const besideIds = ['bar', 'line', 'box', 'violin', 'pie'].includes(kind) && table.columns.some((c) => isIdColumn(c, table.rows));
  return { kind, ...(besideIds && groupedColumns(table)) };
}

/**
 * How to open `table`: `{ spec }` to draw, with `why` naming the columns it went by,
 * or `{ choices }` when no chart is an obvious start. An empty spec is the server's own.
 */
export function startChart(table) {
  // Only the kind is sent: the server fills in the columns and names them in its notes.
  if (table.start) return { spec: { kind: table.start.kind }, why: table.start };

  const { rows } = table;
  const ids = table.columns.filter((c) => isIdColumn(c, rows));
  const numbers = table.columns.filter((c) => c.type === 'number' && !ids.includes(c) && c.unique > 1);
  const find = (list, what) => list.find((c) => named[what](c.name));

  // The server takes the first text column as X. Step in only when that would be wrong.
  const text = table.columns.filter((c) => c.type !== 'number');
  if (!ids.length && !(text[0]?.unique > MAX_BARS)) return { spec: {} };
  const grouped = groupedColumns(table);
  if (grouped) return { spec: { kind: 'bar', ...grouped }, skipped: ids.map((c) => c.name) };
  const choices = [];
  if (find(numbers, 'change') && find(numbers, 'p')) choices.push('volcano');
  if (numbers.length > 1) choices.push('scatter');
  if (numbers.length) choices.push('hist');
  return choices.length ? { choices, skipped: ids.map((c) => c.name) } : { spec: {} };
}

/** What the start went by, for the settings panel; empty when it was the server's usual choice. */
export function startNote({ why, skipped }, lang) {
  const zh = lang === 'zh';
  const list = (names) => names.map((name) => (zh ? `「${name}」` : `"${name}"`)).join(zh ? '、' : ', ');
  if (why) {
    return zh ? `图表类型和列是按列名选的：${list(why.columns)}。请核对，不对就在下面改。`
      : `The chart and its columns were chosen by column name: ${list(why.columns)}. Check them, and change them below if they are wrong.`;
  }
  if (!skipped?.length) return '';
  return zh ? `${list(skipped)}像是编号，没有用来作图。` : `${list(skipped)} looks like a row number or ID, so it was left out of the chart.`;
}
