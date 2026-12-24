/* The first chart for a table nobody has said anything about.
 *
 * The server draws bars unless told otherwise. That suits a table of groups, but a
 * patient list opens with one bar per hospital number, and a table of doses as bars
 * of mean concentration. This picks a better start from the column names, says in
 * the panel what it went by, and asks when nothing fits. No DOM here.
 */

/** The server draws at most this many categories. */
const MAX_BARS = 40;

const words = (list) => new RegExp(`(^|[^a-z])(${list})([^a-z]|$)`, 'i');
const either = (latin, chinese) => (name) => words(latin).test(name) || new RegExp(chinese).test(name);
const named = {
  id: either('id|ids|mrn|no|number|patients?|subjects?|participants?|sample ?id|case ?no', '编号|序号|住院号|病历号|病案号|门诊号|登记号|身份证|姓名|受试者|患者$|病人$'),
  event: either('events?|status|state|dead|death|died|censor(ed|ing)?|cnsr|relapsed?|progress(ed|ion)?', '事件|状态|结局|死亡|删失|复发|进展'),
  time: either('time|aval|follow[ _-]?up|survival|os|pfs|dfs|rfs|efs', '时间|随访|生存期'),
  unit: either('months?|weeks?|days?|years?', '月数|周数|天数|年数'),
  age: either('age|birth|born', '年龄|出生'),
  group: either('groups?|arms?|treatments?|treated|therapy|regimen', '组别|分组|治疗|处理|方案|^组$'),
  dose: either('doses?|conc|concentrations?', '剂量|浓度'),
  response: either('responses?|viability|inhibition|activity|signal|survival|percent', '反应|响应|活性|活力|抑制|存活率|%'),
  replicate: either('(od|abs|absorbance|rfu|rlu|rep|repeat|replicate|well|plate)[ _.-]?\\d+', '[复複副]孔|平行|重[复複]|吸光|荧光|发光|第\\s*\\d+\\s*次'),
  estimate: either('or|rr|hr|irr|smd|md|es|estimate|effect|ratio', '估计|效应|比值比|风险比|危险比|相对危险度'),
  low: either('low|lower|lcl|lo|lb', '下限'),
  high: either('high|upper|ucl|hi|ub', '上限'),
  change: either('log2?fc|log2?_?fold_?change|log2foldchange', '差异倍数'),
  p: either('p|p[ ._]?val(ue)?|p[ ._]?adj|fdr|q[ ._]?val(ue)?', 'p ?值|P ?值'),
};

const EVENT_VALUES = [['0', '1'], ['1', '2'], ['false', 'true'], ['alive', 'dead'], ['alive', 'deceased'], ['censored', 'event'], ['censored', 'dead'],
  ['no', 'yes'], ['存活', '死亡'], ['生存', '死亡'], ['删失', '事件'], ['删失', '死亡'], ['否', '是']]
  .map((pair) => pair.sort().join('|'));

/** Two states that can mean "it happened" and "it did not", as the server reads them. */
function twoStates(table, column) {
  const values = table.filter_options?.[column.name]?.values;
  return values?.length === 2 && EVENT_VALUES.includes(values.map((v) => v.trim().toLowerCase()).sort().join('|'));
}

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
  const { rows } = table;
  const ids = table.columns.filter((c) => isIdColumn(c, rows));
  const real = table.columns.filter((c) => !ids.includes(c) && c.unique > 1);
  const numbers = real.filter((c) => c.type === 'number');
  const find = (list, what) => list.find((c) => named[what](c.name));

  const event = real.find((c) => named.event(c.name) && twoStates(table, c));
  // "OS_months" says more than "months", and an age in years is no follow-up time.
  const times = numbers.filter((c) => c !== event && c.unique > 2 && !named.age(c.name) && !named.response(c.name.replace(/survival/i, '')));
  const time = find(times, 'time') || find(times, 'unit');
  if (event && time) {
    // Without a name to go by, the server compares the first text column that has a few values.
    const group = find(real.filter((c) => c !== event && c !== time && c.unique <= 8), 'group');
    const columns = [time, event, ...(group ? [group] : [])].map((c) => c.name);
    return { spec: { kind: 'survival', x: time.name, y: [event.name], ...(group && { group: group.name }) }, why: { kind: 'survival', columns } };
  }

  const low = find(numbers, 'low');
  const high = find(numbers, 'high');
  if (low && high && low !== high) {
    const rest = numbers.filter((c) => c !== low && c !== high);
    const estimate = find(rest, 'estimate') || (rest.length === 1 ? rest[0] : null);
    if (estimate) {
      const y = [estimate.name, low.name, high.name];
      return { spec: { kind: 'forest', y }, why: { kind: 'forest', columns: y } };
    }
  }

  // Concentration over time is a blood level, not a dose, so a time column rules this out.
  const dose = find(numbers, 'dose');
  if (dose && dose.unique >= 4 && !numbers.some((c) => (named.time(c.name) || named.unit(c.name)) && !named.age(c.name) && !named.response(c.name))) {
    const rest = numbers.filter((c) => c !== dose);
    const responses = rest.filter((c) => named.response(c.name));
    // Several readings of one thing: the server fits them together, and says which columns it took.
    if (responses.length > 1 || (!responses.length && rest.length > 1 && rest.some((c) => named.replicate(c.name)))) {
      return { spec: { kind: 'dose', x: dose.name }, why: { kind: 'dose', columns: [dose.name] } };
    }
    const response = responses[0] || (rest.length === 1 ? rest[0] : null);
    if (response) {
      return { spec: { kind: 'dose', x: dose.name, y: [response.name] }, why: { kind: 'dose', columns: [dose.name, response.name] } };
    }
  }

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
