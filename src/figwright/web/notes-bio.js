/* Chinese for the messages of survival, dose-response and forest plots; see notes.js. */

const WHO = (name) => (name ? `「${name}」的` : '');

export const BIO_RULES = [
  [/^A survival plot needs a follow-up time column/, () => '生存曲线需要一列随访时间和一列事件状态（1 为发生，0 为删失）。'],
  [/^A dose-response plot needs a numeric dose column/, () => '剂量反应图需要一列数值型剂量和一列数值型反应。'],
  [/^A dose-response plot needs at least one dose above zero/, () => '剂量反应图至少需要一个大于 0 的剂量。'],
  [/^A forest plot needs three numeric columns/, () => '森林图需要三列数值：估计值，以及 95% 置信区间的下限和上限。'],
  [/^'(.+)' does not occur in the event column '(.+)'\.$/, (m) => `事件列「${m[2]}」里没有「${m[1]}」这个值。`],
  [/^The event column '(.+)' must hold two states/, (m) => `事件列「${m[1]}」应当只有两种状态，例如 1 和 0，或“死亡”和“存活”。`],
  [/^No row has a follow-up time and an event status\.$/, () => '没有同时填了随访时间和事件状态的行。'],
  [/^Follow-up times must be zero or more\.$/, () => '随访时间不能是负数。'],
  [/^Doses must be zero or more\./, () => '剂量不能是负数。如果这一列已经取过对数，请先换算回原始剂量。'],
  [/^'(.+)' is coded 1 and 2; 2 was read as the event and 1 as censored$/, (m) => `「${m[1]}」用 1 和 2 编码，已按 2 为事件、1 为删失读取`],
  [/^in '(.+)', 1 was read as the event; if 1 means censored there, choose 0 as the event value$/, (m) =>
    `「${m[1]}」里的 1 按事件发生读取；如果 1 表示删失，请把“表示事件的值”改成 0`],
  [/^(\d+) row\(s\) without a time, an event status or a group were left out$/, (m) => `有 ${m[1]} 行缺少时间、事件状态或分组，没有计入`],
  [/^(\d+) row\(s\) without an estimate, both limits or a group were left out$/, (m) => `有 ${m[1]} 行缺少估计值、上下限或亚组，没有计入`],
  [/^the log-rank test needs events in groups/, () => '各组没有在同一段随访时间里出现事件，无法做 log-rank 检验'],
  [/^no hazard ratio: one group has no events/, () => '算不出风险比：有一组没有事件，或某一组的事件全部发生在另一组之前'],
  [/^the data do not determine the (EC50|IC50)(?: of (.+))?: the curve/, (m) => `这些数据确定不了${WHO(m[2])} ${m[1]}：剂量范围需要覆盖曲线两端的平台`],
  [/^the fitted (EC50|IC50)(?: of (.+))? \((.+)\) lies outside the tested doses/, (m) => `拟合出的${WHO(m[2])} ${m[1]}（${m[3]}）超出了实测剂量范围，图上没有标出`],
  [/^no curve was fitted(?: to (.+))?: a four-parameter fit needs/, (m) => `${m[1] ? `「${m[1]}」` : ''}没有拟合曲线：四参数拟合至少需要 4 个剂量和 5 个有变化的数值`],
  [/^No row has an estimate and both limits\.$/, () => '没有同时填了估计值和上下限的行。'],
  [/^This chart supports up to (\d+) studies\. Found (\d+)\./, (m) => `森林图最多支持 ${m[1]} 项研究，当前有 ${m[2]} 项。请先筛选数据。`],
  [/^The estimate for '(.+)' is not inside its own limits\./, (m) => `「${m[1]}」的估计值不在它自己的置信区间里。请检查估计值、下限和上限分别选了哪一列。`],
  [/^A ratio scale needs estimates and limits above zero\./, () => '比值的估计值和上下限都必须大于 0。如果是差值，请关掉对数轴。'],
  [/^(\d+) interval\(s\) are lopsided on this scale/, (m) => `有 ${m[1]} 个置信区间在当前坐标下不对称：比值应当用对数轴，差值应当用线性轴`],
  [/^pooling needs at least two studies$/, () => '至少要有两项研究才能合并'],
  [/^the rows are set at ([\d.]+) pt to fit; make the chart taller$/, (m) => `行距不够，文字缩到了 ${m[1]} pt；请把图调高一些`],
];
