/* The engine speaks English. When the interface is in Chinese, these rules
 * translate the messages a user actually meets: layout checks, offline-demo
 * notes, and what an export did. Anything not listed is shown as it came,
 * which is better than a half-translated sentence. The rest of the rules are in
 * notes-bio.js, notes-engine.js and notes-ai.js; tests/test_notes_zh.py checks
 * that no message in the Python code was forgotten.
 */

import { getLang, name } from './i18n.js';
import { AI_EXACT, AI_RULES } from './notes-ai.js';
import { BIO_RULES } from './notes-bio.js';
import { ENGINE_EXACT, ENGINE_RULES } from './notes-engine.js';

/** The rows of the PRISMA diagram, in the words that the figure and its form use. */
const PRISMA_ROWS = {
  'Records identified from': '检索获得的记录', Databases: '数据库', Registers: '注册库', 'Duplicate records removed': '重复记录',
  'Records marked as ineligible by automation tools': '自动化工具判定为不合格的记录', 'Records removed for other reasons': '因其他原因剔除的记录',
  'Records screened': '筛选的记录', 'Records excluded': '排除的记录', 'Reports sought for retrieval': '尝试获取全文的报告',
  'Reports not retrieved': '未能获取的报告', 'Reports assessed for eligibility': '评估合格性的报告', 'Reports excluded': '排除的报告',
  'Studies included in review': '纳入研究', 'Reports of included studies': '纳入研究的报告', Included: '纳入研究',
};

const RULES = [
  ...BIO_RULES,
  [/^(?:check: )?(.+): expected ([\d,]+) - ([\d,]+) = (-?[\d,]+), but ([\d,]+) was given\.$/, (m) =>
    `${PRISMA_ROWS[m[1]] || m[1]}对不上：${m[2]} − ${m[3]} = ${m[4]}，填的是 ${m[5]}。`],
  [/^(?:check: )?(.+): ([\d,]+) - ([\d,]+) is negative; check the numbers\.$/, (m) =>
    `${PRISMA_ROWS[m[1]] || m[1]}：${m[2]} − ${m[3]} 小于 0，请核对数字。`],
  [/^(?:check: )?Studies included: ([\d,]+) is more than the ([\d,]+) reports left after exclusions\.$/, (m) =>
    `纳入研究 ${m[1]} 项，比排除后剩下的 ${m[2]} 篇报告还多。`],
  [/^(.+): '(.*)' is not a usable count\. Give a whole number of 0 or more\.$/, (m) => `${PRISMA_ROWS[m[1]] || `「${m[1]}」`}：「${m[2]}」不能当作数量，请填不小于 0 的整数。`],
  [/^(.+): the count (\d+) has no name\.$/, (m) => `${PRISMA_ROWS[m[1]] || m[1]}：${m[2]} 没有写名称。`],
  [/^(.+): (\d+) rows were given and the figure holds (\d+)\. Combine the smaller ones\.$/, (m) =>
    `${PRISMA_ROWS[m[1]] || m[1]}：给了 ${m[2]} 行，图里最多放 ${m[3]} 行，请合并较小的几项。`],
  [/^(?:check: )?(.+): the counts add up to ([\d,]+), but ([\d,]+) was given as the total\.$/, (m) =>
    `${PRISMA_ROWS[m[1]] || m[1]}：各项加起来是 ${m[2]}，填的总数是 ${m[3]}。`],
  [/^A name longer than (\d+) characters was shortened: (.*)$/, (m) => `名称超过 ${m[1]} 个字符，已截短：${m[2]}`],
  [/^offline demo: filtering in natural language could not be fully parsed[^']*(?: Not used: '([\s\S]+)'(?:, (\d+) more)?\.)?$/, (m) =>
    `离线演示：没有读懂这句话里的筛选条件，请在右侧「数据筛选」中设置，或配置 AI 模型。${m[1] ? `没有用上：「${m[1].split("', '").join('」、「')}」${m[2] ? `，还有 ${m[2]} 处` : ''}。` : ''}`],
  [/^Pie chart category totals cannot be negative/, () => '饼图中各类别的总和不能为负。'],
  [/^A scatter plot needs at least one complete data point/, () => '散点图至少需要一个数据完整的点。'],
  [/^The table checksum does not match/, () => '工程中的数据校验失败，请打开原始工程或单独导入 CSV。'],
  [/^The SVG proofs exceed 64 MiB/, () => 'SVG 文件合计超过 64 MiB，请减少风格数量或缩小原图。'],
  [/^offline demo: built with text rules, no AI model was used$/, () => '离线演示：这张图是用内置规则排的，没有用到 AI'],
  [/^the model's answer was cut off at its output limit; the figure may be incomplete$/, () => '模型的回答在长度上限处被截断了，这张图可能不完整'],
  [/^resized (\d+) /, (m) => `调整了 ${m[1]} 处大小，让文字放得下`],
  [/^aligned (\d+) /, (m) => `对齐了 ${m[1]} 处`],
  [/^extended the canvas/, () => '画布已经放大，免得内容被切掉'],
  [/^The figure has no elements\.$/, () => '这张图是空的。'],
  [/^The text of '(.+?)' does not fit its ([\d.]+)x([\d.]+) box\.$/, (m) => `「${m[1]}」的文字放不进 ${m[2]}×${m[3]} 的框。`],
  [/^The text of '(.+?)' is smaller than 9 px and will be unreadable in print\.$/, (m) => `「${m[1]}」的字小于 9 px，印出来看不清。`],
  [/^'(.+?)' and '(.+?)' overlap/, (m) => `「${m[1]}」和「${m[2]}」叠在一起了`],
  [/^Connector '(.+?)' runs across '(.+?)'\.$/, (m) => `连线 ${m[1]} 压过了「${m[2]}」。`],
  [/^This PDF holds a bitmap\./, () => '这个 PDF 里是位图。要矢量 PDF，用导出框里的「打印成矢量 PDF」，或者直接导出 SVG。'],
  [/^a connector with an unusual route was drawn as a free line/, () => '有一条走法特别的连线被画成了自由线条：形状保留，但挪动方框时它不会跟着走'],
  [/^traced at (\d+) x (\d+) px \(the original is (\d+) x (\d+)\)/, (m) => `按 ${m[1]}×${m[2]} 描的（原图 ${m[3]}×${m[4]}）`],
  [/^text in the image becomes outlines, not editable text/, () => '图里的文字会变成轮廓，不再是可编辑文字；要保留文字请重新打一遍'],
  [/^this image has gradients or photographic detail/, () => '这张图有渐变或照片细节，描出来会有色块感；描图更适合线稿、图标和纯色示意图'],
  [/^transparent areas were kept transparent$/, () => '透明的地方保持透明'],
  [/^enlarging interpolates between existing pixels/, () => '放大只是在已有像素之间插值：能满足尺寸或 dpi 要求，但不会凭空长出细节'],
  [/^JPEG has no transparency/, () => 'JPEG 不支持透明，透明处已填成白色'],
  [/^background flattened and whitened$/, () => '压平光照，把纸压白了'],
  [/^empty margins trimmed$/, () => '裁掉了空白边'],
  [/^resampled ([\d.]+)x to (\d+) x (\d+) px \(Lanczos\)$/, (m) => `按 ${m[1]} 倍重采样到 ${m[2]}×${m[3]}（Lanczos）`],
  [/^denoising \(strength ([\d.]+)\)$/, (m) => `去噪（强度 ${m[1]}）`],
  [/^sharpening \(unsharp mask, strength ([\d.]+)\)$/, (m) => `锐化（USM，强度 ${m[1]}）`],
  [/^converted to greyscale$/, () => '转成灰度'],
  [/^colour-vision simulation \((.+?)\); a preview for checking, not for publication$/, (m) => `${m[1]} 色觉模拟：只用来自查，不要拿去投稿`],
  [/^the table has (\d+) rows/, (m) => `表里有 ${m[1]} 行，大约两万行以内画图还很快`],
  [/^procedural placeholder/, () => '这是程序生成的占位图形，不是模型画的'],
  [/^(\d+) value\(s\) are zero or negative and cannot be drawn on a log ([xy]) axis/, (m) => `有 ${m[1]} 个值是 0 或负数，${m[2] === 'y' ? '纵' : '横'}轴取对数后画不出来，这些点没有出现在图里`],
  [/^There is no column called '(.+?)' in this table, so the chart was drawn without it or with another one; the columns are: (.+)$/, (m) => `表里没有「${m[1]}」这一列，图里没有用它，或改用了别的列；可用的列：${m[2]}`],
  // Image lab (raster.py) clean-up steps.
  [/^noise reduction \(non-local means, strength ([\d.]+)\)$/, (m) => `去噪（非局部均值，强度 ${m[1]}）`],
  [/^local contrast \(CLAHE, strength ([\d.]+)\)$/, (m) => `局部对比度增强（CLAHE，强度 ${m[1]}）`],
  [/^brightness ([+-][\d.]+), saturation ([+-][\d.]+)$/, (m) => `亮度 ${m[1]}，饱和度 ${m[2]}`],
  [/^background made transparent \((\d+)% of the image\)$/, (m) => `背景已透明化（占全图 ${m[1]}%）`],
  [/^almost nothing was removed: the border of the image is not a uniform background, or the tolerance is too low$/, () => '几乎没有去除任何内容：图片边缘可能不是纯色背景，或容差设得太低'],
  [/^nearly everything was removed: lower the tolerance$/, () => '几乎整张图都被去除了：请调低容差'],
  [/^the output was capped at (\d+) px on its longer side$/, (m) => `输出已限制在长边 ${m[1]} px 以内`],
  [/^reduced to (\d+) x (\d+) px$/, (m) => `缩小到 ${m[1]}×${m[2]} px`],
  // Bitmap vectorizer (vectorize.py).
  [/^the white background layer was left out so the figure sits directly on the canvas$/, () => '已省略白色背景图层，让图形直接落在画布上'],
  [/^(\d+) separate shapes would be unwieldy, so the result is grouped into one layer per colour$/, (m) => `${m[1]} 个独立形状会太零碎，已按颜色合并成图层`],
  // Group comparison notes (plot.py: compare_groups).
  [/^At least two groups with two or more values each are needed for a test\.$/, () => '需要至少两组、且每组有两个以上数值才能做检验。'],
  [/^Some groups have fewer than 3 values: treat the p-values as a rough guide only\.$/, () => '有些组的样本数少于 3 个：p 值仅供参考。'],
  [/^More than 12 groups: pairwise comparisons were skipped\.$/, () => '组数超过 12 个：已跳过两两比较。'],
  [/^Every value is identical within these groups: (.+)\.$/, (m) => `以下分组的组内数值完全相同：${m[1]}。`],
  [/^The test was skipped because the data have no variation within any group\.$/, () => '所有分组的组内数据都没有变化，已跳过统计检验。'],
  [/^A line chart supports up to (\d+) groups\. Choose fewer groups\.$/, (m) => `折线图最多支持 ${m[1]} 个分组，请减少组数。`],
  [/^No rows have both an X value and a numeric Y value for this line chart\.$/, () => '没有同时提供 X 和数值 Y 的数据行，无法绘制折线图。'],
  [/^The fit needs at least three visible points and two distinct X values\.$/, () => '回归至少需要 3 个可见数据点和 2 个不同的 X 值。'],
  [/^Shapiro-Wilk suggests non-normal data in: (.+)\. Consider the non-parametric test\.$/, (m) => `Shapiro-Wilk 检验提示以下分组数据可能不是正态分布：${m[1]}，可考虑改用非参数检验。`],
  [/^The overall test could not be run \((.+)\)\.$/, (m) => `整体检验未能执行（${m[1]}）。`],
  [/^Tukey HSD could not be run \((.+)\)\.$/, (m) => `Tukey HSD 检验未能执行（${m[1]}）。`],
  // A report of a template builder: the mark for the command line goes, and the report has its own line below.
  [/^check: ([\s\S]+)$/, (m) => say(m[1])],
  ...ENGINE_RULES,
  ...AI_RULES,
];

const EXACT = new Map(Object.entries({ ...ENGINE_EXACT, ...AI_EXACT }));

/** A message quoted inside another one: translated, without its own full stop. */
const inside = (text) => say(text).replace(/。$/, '');

/** The command line writes "note: rows left out"; here a message stands alone. A name at the start keeps its letters. */
const capital = (text) => {
  const known = EXACT.has(text) || RULES.some(([pattern]) => /^\^[a-z]/.test(pattern.source) && pattern.test(text));
  return known ? text.charAt(0).toUpperCase() + text.slice(1) : text;
};

/** Translate one engine message for display. Unknown text comes back unchanged. */
export function say(text) {
  if (typeof text !== 'string') return text;
  if (getLang() !== 'zh') return capital(text);
  const whole = EXACT.get(text);
  if (whole) return whole;
  for (const [pattern, make] of RULES) {
    const m = pattern.exec(text);
    if (m) return make(m, inside, name);
  }
  return text;
}

export function sayAll(list) {
  return (list || []).map(say);
}
