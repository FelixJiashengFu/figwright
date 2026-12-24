/* Chinese for the messages of survival, dose-response and forest plots; see notes.js. */

const WHO = (name) => (name ? `「${name}」的` : '');

/** The parts a column can play, as the settings panel calls them. */
const PART = {
  time: '随访时间', 'follow-up time': '随访时间', event: '事件状态', group: '分组', dose: '剂量', response: '反应', compound: '化合物',
  study: '研究', estimate: '估计值', 'lower limit': '下限', 'upper limit': '上限', 'estimate or a limit': '估计值或上下限',
};
const values = (text) => text.split(', ').join('、');
/** Names in quotes, as the server lists them. */
const names = (text) => values(text.replace(/'/g, ''));

export const BIO_RULES = [
  // The longer sentences come first: the short one is how they begin.
  [/^A survival plot needs .+ No numeric column is named like a follow-up time/, () =>
    '生存曲线需要一列随访时间，但没有哪个数值列的列名像随访时间，请自己选一列。日期要先换算成时长。'],
  [/^A survival plot needs .+ No column is named like an event status/, () => '生存曲线需要一列事件状态（1 为发生，0 为删失），但没有哪一列的列名像事件状态，请自己选一列。'],
  [/^A survival plot needs a follow-up time column/, () => '生存曲线需要一列随访时间和一列事件状态（1 为发生，0 为删失）。'],
  [/^A dose-response plot needs a numeric dose column/, () => '剂量反应图需要一列数值型剂量和一列数值型反应。'],
  [/^A dose-response plot needs at least one dose above zero, but the (\d+) row\(s\) with such a dose and a response have no entry in '(.+)'; if its cells were merged/, (m) =>
    `剂量反应图至少需要一个大于 0 的剂量。表里有 ${m[1]} 行剂量大于 0 并且有反应值，但「${m[2]}」是空的，没有计入；如果这一列原来是合并单元格，请在每一行都填上内容。`],
  [/^A dose-response plot needs a response beside the doses above zero, and none of these (\d+) row\(s\) has one/, (m) =>
    `剂量反应图需要大于 0 的剂量有对应的反应值，但这 ${m[1]} 行都没有填反应值。`],
  [/^A dose-response plot needs at least one dose above zero/, () => '剂量反应图至少需要一个大于 0 的剂量。'],
  [/^A forest plot needs three numeric columns/, () => '森林图需要三列数值：估计值，以及置信区间的下限和上限。'],
  [/^'(.+)' and '(.+)' name different confidence levels\. Choose two limits/, (m) => `「${m[1]}」和「${m[2]}」的置信水平不同。请选同一个区间的下限和上限。`],
  [/^The rows have different units in '(.+)': (.+)\. Convert them to one unit first, or filter/, (m) =>
    `「${m[1]}」里有不同的单位：${values(m[2])}。请先换算成同一个单位，或筛选出其中一种。`],
  [/^'(.+)' does not occur in the event column '(.+)'\.$/, (m) => `事件列「${m[2]}」里没有「${m[1]}」这个值。`],
  [/^The event column '(.+)' must hold two states/, (m) => `事件列「${m[1]}」应当只有两种状态，例如 1 和 0，或「死亡」和「存活」。`],
  [/^'(.+)' holds these values: (.+)\. Choose the one that means the event happened/, (m) =>
    `「${m[1]}」里有这些值：${values(m[2])}。请在「事件取值」里选出代表事件发生的那个，其余的都算删失。`],
  [/^'(.+)' looks like the event column and holds these values: (.+)\. Choose it as the event column/, (m) =>
    `「${m[1]}」像是事件列，里面有这些值：${values(m[2])}。请先把它选为「事件状态」，再选出代表事件发生的值。`],
  [/^'(.+)' cannot be used as the (.+?): (\d+) of its cells are not plain numbers(?:, for example '(.*)')?\. Correct the table/, (m) =>
    `「${m[1]}」不能用作${PART[m[2]] || m[2]}：有 ${m[3]} 个格子不是纯数字${m[4] ? `，例如「${m[4]}」` : ''}。请改好表格后重新打开。`],
  [/^'(.+)' is chosen for two different parts of this chart\./, (m) => `「${m[1]}」在这张图里选了两次，请把其中一处换成别的列。`],
  [/^Several response columns cannot be combined with a compound column\./, () => '选了化合物列，就不能再选多个反应列。请只留一个反应列，或不选化合物列。'],
  [/^'(.+)' looks like averages, so the limits of an EC50 leave out/, (m) =>
    `「${m[1]}」像是平均值，EC50 的置信区间因此不含重复之间的差异；有单次测量值时请改用单次测量值`],
  [/^'(.+)' has more than the (\d+) groups this chart can show/, (m) => `「${m[1]}」超过了这种图能显示的 ${m[2]} 个分组，所有行画成了一条曲线`],
  [/^'(.+)' is empty for \(nearly\) all censored rows, so all rows were drawn as one curve; if its cells were merged/, (m) =>
    `「${m[1]}」在（几乎）所有删失的行里都是空的，因此没有用作分组，所有行画成了一条曲线；如果这一列原来是合并单元格，请在每一行都填上内容`],
  [/^most rows have no entry in '(.+)'; if its cells were merged/, (m) => `「${m[1]}」在大部分行里是空的；如果这一列原来是合并单元格，请在每一行都填上内容`],
  [/^(\d+) row\(s\) without a dose, a response or a compound were left out$/, (m) => `有 ${m[1]} 行缺少剂量、反应或化合物，没有计入`],
  [/^left out of the log-rank test, because nobody in it was still followed at the first event: (.+)$/, (m) =>
    `没有计入 log-rank 检验（第一次事件发生时，组里已没有仍在随访的人）：${values(m[1].replace(/'/g, ''))}`],
  [/^the plot area is only (\d+) mm high; make the chart taller or show fewer groups$/, (m) => `绘图区只有 ${m[1]} mm 高，请把图调高，或减少分组`],
  [/^the chart is too narrow for its names and numbers; make it wider$/, () => '图的宽度放不下名称和数字，请把图调宽'],
  [/^the weights were left out because the chart is narrow/, () => '图太窄，没有显示权重；调宽后会显示'],
  [/^(\d+) row\(s\) without a name in '(.+)' are called after their place in the table$/, (m) => `「${m[2]}」里有 ${m[1]} 行没有名称，用它们在表格里的行次代替`],
  [/^the intervals of '(.+)' are even on a linear scale/, (m) => `「${m[1]}」的置信区间在线性轴上才对称，像是差值；如果不是比值，请关掉对数轴`],
  [/^the intervals of '(.+)' are even on a log scale/, (m) => `「${m[1]}」的置信区间在对数轴上才对称，像是比值；如果是比值（RR、OR、HR），请打开对数轴`],
  [/^only '?(.+?)'? (?:was|were) (fitted|drawn); not used: (.+)\. To (?:fit|show) them together/, (m) =>
    `只${m[2] === 'fitted' ? '拟合' : '画'}了「${names(m[1])}」，没有用到：${names(m[3])}。要放在一起，请把所有反应值放在一列，化合物放在另一列`],
  [/^read as replicates of the same measurement: (.+); if they are not, choose one of them as the response$/, (m) =>
    `这几列当作同一项测量的重复来拟合：${names(m[1])}；如果不是重复，请只选其中一列作为反应`],
  [/^'(.+)' was read as a name for each dose and not as the compound; if its labels are different compounds/, (m) =>
    `「${m[1]}」当作各个剂量的名称，没有当作化合物；如果里面是不同的化合物，请把它选为化合物列`],
  [/^rows that differ in (.+) were (fitted|drawn) together in one curve; if they are not repeats of the same measurement/, (m) =>
    `「${names(m[1])}」不同的行${m[2] === 'fitted' ? '拟合' : '画'}成了同一条曲线；如果它们不是同一项测量的重复，请筛选出其中一种，或把这一列选为化合物列`],
  [/^read as numbers of repeats, whose rows share one curve: (.+); if they stand for different conditions/, (m) =>
    `「${names(m[1])}」当作重复实验的编号，这些行合用一条曲线；如果编号代表不同的条件，请筛选出其中一种`],
  [/^'(.+)' was read as plain doses, going by its numbers, although its name speaks of a logarithm/, (m) =>
    `「${m[1]}」的列名提到对数，但从数值看是原始剂量，已按原始剂量拟合；如果确实取过对数，请先换算回去`],
  [/^'(.+)' has only one dose for each of its labels, so no curve can be fitted; put the compound/, (m) =>
    `「${m[1]}」里每个名称只对应一个剂量，拟合不出曲线。请把化合物单独放在一列；如果所有行都是同一种化合物，就不要选化合物列。`],
  [/^'(.+)' holds logarithms, going by its name, and a dose-response chart needs the doses themselves\. Convert them back first, with (.+?) for a log10 value\./, (m) =>
    `从列名看，「${m[1]}」是取过对数的值，而剂量反应图需要原始剂量。请先换算回去（以 10 为底的对数用 ${m[2]}）。如果这一列本来就是原始剂量，请把列名里表示对数的字去掉。`],
  [/^The limits of '(.+)' are equal, so its interval has no width\./, (m) => `「${m[1]}」的上下限相等，区间没有宽度。请给出更多小数位。`],
  [/^Every row is a reference without an interval\.$/, () => '每一行都是没有置信区间的参照组，没有可以画的估计值。'],
  [/^'(.+)' must be true or false\.$/, (m) => `「${m[1]}」只能是 true 或 false。`],
  [/^in '(.+)', (.+) is the event and every other value counts as censored: (.+)$/, (m) => `「${m[1]}」里「${m[2]}」为事件，其余的值都算删失：${values(m[3])}`],
  [/^in '(.+)', 0 was read as the event and every other number as censored, which is how CDISC defines this column/, (m) =>
    `「${m[1]}」里的 0 按事件发生读取，其他数字都按删失读取，这是 CDISC 对这一列的定义；如果你的表里 1 表示事件发生，请把「事件取值」改成 1`],
  [/^the time was put together from two columns: '(.+)' for the rows with the event and '(.+)' for the censored ones$/, (m) =>
    `时间由两列合成：发生事件的行用「${m[1]}」，删失的行用「${m[2]}」`],
  [/^all (\d+) row\(s\) without a time (had the event|are censored), so the survival shown is too (?:high|low)(?:; '(.+)' holds times for them: put all times in one column, in the same unit)?$/, (m) =>
    `缺少时间的 ${m[1]} 行全部${m[2] === 'are censored' ? '是删失，图上的生存率因此偏低' : '发生了事件，图上的生存率因此偏高'}${m[3] ? `；这些行的时间在「${m[3]}」里，请把所有时间换算成同一单位，放在一列` : ''}`],
  [/^'(.+)' holds a time for just the rows with the event, but they were drawn at their '(.+?)'; if the event happened at/, (m) =>
    `只有发生事件的行在「${m[1]}」里有时间，但这些行是按「${m[2]}」画的。如果「${m[1]}」才是事件发生的时间，请另做一列：发生事件的填事件时间，其余的填末次随访时间`],
  [/^'(.+)' holds (\d+) end points, and the rows of all of them were drawn together/, (m) => `「${m[1]}」里有 ${m[2]} 种终点，所有行画在了一起；请筛选出其中一种`],
  [/^in '(.+)', (.+) was read as the event; no row is censored$/, (m) => `「${m[1]}」里，${values(m[2])} 按事件读取；没有删失的行`],
  [/^in '(.+)', (.+) was read as censored; no row has the event$/, (m) => `「${m[1]}」里，${values(m[2])} 按删失读取；没有发生事件的行`],
  [/^the follow-up time was read from '(.+)'$/, (m) => `随访时间取自「${m[1]}」`],
  [/^'(.+)' and '(.+)' belong to different end points; choose the time that goes with the event$/, (m) =>
    `「${m[1]}」和「${m[2]}」不是同一个终点；请选与事件对应的时间`],
  [/^(\d+) row\(s\) without an entry in '(.+)' were left out, and all the others (have the event|are censored); if the empty ones/, (m) =>
    (m[3] === 'are censored'
      ? `「${m[2]}」里有 ${m[1]} 行是空的，没有计入，其余的行全部是删失；如果空着表示发生了事件，请在这一列里写明，否则图上的生存率偏高`
      : `「${m[2]}」里有 ${m[1]} 行是空的，没有计入，其余的行全部发生了事件；如果空着表示删失，请在这一列里写明，否则图上的生存率偏低`)],
  [/^(\d+) rows hold only (\d+) different values of '(.+)', and rows with the same value have the same time and event/, (m) =>
    `${m[1]} 行里「${m[3]}」只有 ${m[2]} 个不同的值，而且值相同的行时间和事件也相同，像是同一位患者占了几行，但每一行都算作了一位患者；请让每位患者只留一行`],
  [/^(\d+) rows hold only (\d+) different values of '(.+)', and every row was counted as one patient/, (m) =>
    `${m[1]} 行里「${m[3]}」只有 ${m[2]} 个不同的值，而每一行都算作一位患者；如果同一位患者占了几行，请只保留一行`],
  [/^(\d+) row\(s\) with '(.+)' in '(.+)' were read as having no entry there; if it is the name of a group/, (m) =>
    `「${m[3]}」里有 ${m[1]} 行写着「${m[2]}」，按没有填写处理；如果这是分组的名称，请写全称`],
  [/^not pooled, because the name says that the row sums up others: (.+)$/, (m) => `从名称看，这几行是汇总结果，没有计入合并：${names(m[1])}`],
  [/^not pooled, because the numbers are the result of pooling other rows: (.+)$/, (m) => `从数值看，这几行正是其他行合并后的结果，没有计入合并：${names(m[1])}`],
  [/^pooled like any other row, although it may sum up others: (.+); if it does, take it out of the table$/, (m) =>
    `这几行可能是其他行的汇总，但仍按普通研究计入了合并：${names(m[1])}；如果确实是汇总，请从表格里去掉`],
  [/^(.+): more than one row has this name, and each row was pooled as a study of its own/, (m) =>
    `这些名称不止一行：${names(m[1])}。每一行都算作一项研究来合并；如果它们是不同的结局，请筛选出其中一种`],
  [/^in '(.+)', (.+) was read as the event and (.+) as censored$/, (m) => `「${m[1]}」里，${values(m[2])} 按事件读取，${values(m[3])} 按删失读取`],
  [/^columns matched by name: (.+); check that these are the right ones$/, (m) =>
    `这几列是按列名匹配的：${m[1].replace(/([a-z][a-z -]*) = '(.*?)'(?:, (?=[a-z][a-z -]* = ')|$)/g, (_, part, column) => `${PART[part] || part}「${column}」、`).slice(0, -1)}，请核对`],
  [/^No row has a follow-up time and an event status\.$/, () => '没有同时填了随访时间和事件状态的行。'],
  [/^Follow-up times must be zero or more\.$/, () => '随访时间不能是负数。'],
  [/^Doses must be zero or more\./, () => '剂量不能是负数。如果这一列已经取过对数，请先换算回原始剂量。'],
  [/^'(.+)' is coded 1 and 2; 2 was read as the event and 1 as censored$/, (m) => `「${m[1]}」用 1 和 2 编码，已按 2 为事件、1 为删失读取`],
  [/^in '(.+)', 1 was read as the event; if 1 means censored there, choose 0 as the event value$/, (m) =>
    `「${m[1]}」里的 1 按事件发生读取；如果 1 表示删失，请把「事件取值」改成 0`],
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
