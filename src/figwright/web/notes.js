/* The engine speaks English. When the interface is in Chinese, these rules
 * translate the messages a user actually meets: layout checks, offline-demo
 * notes, and what an export did. Anything not listed is shown as it came,
 * which is better than a half-translated sentence.
 */

import { getLang } from './i18n.js';
import { BIO_RULES } from './notes-bio.js';

const PRISMA_ROWS = {
  'Records screened': '筛选的记录', 'Reports sought for retrieval': '寻找全文', 'Reports assessed for eligibility': '全文评估',
  'Reports of included studies': '纳入研究的报告', Included: '纳入研究数',
};

const RULES = [
  ...BIO_RULES,
  [/^(?:check: )?(.+): expected ([\d,]+) - ([\d,]+) = (-?[\d,]+), but ([\d,]+) was given\.$/, (m) =>
    `${PRISMA_ROWS[m[1]] || m[1]}对不上：${m[2]} − ${m[3]} = ${m[4]}，填的是 ${m[5]}。`],
  [/^(?:check: )?(.+): ([\d,]+) - ([\d,]+) is negative; check the numbers\.$/, (m) =>
    `${PRISMA_ROWS[m[1]] || m[1]}：${m[2]} − ${m[3]} 小于 0，请核对数字。`],
  [/^(?:check: )?Studies included: ([\d,]+) is more than the ([\d,]+) reports left after exclusions\.$/, (m) =>
    `纳入研究数 ${m[1]} 比排除后剩下的 ${m[2]} 篇报告还多。`],
  [/^This chart supports up to (\d+) (groups|categories|rows)\. Found (\d+)\./, (m) =>
    `此图最多支持 ${m[1]} ${({ groups: '个分组', categories: '个类别', rows: '行数据' })[m[2]]}，当前有 ${m[3]}。请先筛选或汇总数据。`],
  [/^Filtered to ([\d,]+) of ([\d,]+) rows \((.+)\)\.$/, (m) => `已筛选保留 ${m[1]} / ${m[2]} 行（${m[3]}）。`],
  [/^No rows match the active filters \((.+)\)\. Adjust or clear the filters\.$/, (m) => `没有符合当前筛选条件的数据行（${m[1]}）。请调整或清除筛选。`],
  [/^offline demo: filtering in natural language could not be fully parsed/, () => '离线演示：未能解析自然语言中的筛选条件，请在右侧「数据筛选」中设置，或配置 AI 模型。'],
  [/^Pie chart category totals cannot be negative/, () => '饼图中各类别的总和不能为负。'],
  [/^A scatter plot needs at least one complete data point/, () => '散点图至少需要一个数据完整的点。'],
  [/^The table checksum does not match/, () => '工程中的数据校验失败，请打开原始工程或单独导入 CSV。'],
  [/^The SVG proofs exceed 64 MiB/, () => 'SVG 文件合计超过 64 MiB，请减少风格数量或缩小原图。'],
  [/^offline demo: built with text rules, no AI model was used$/, () => '离线演示：这张图是用内置规则排的，没有用到 AI'],
  [/^the model's answer was cut off at its output limit; the figure may be incomplete$/, () => '模型的回答在长度上限处被截断了，这张图可能不完整'],
  [/^updated (.+)$/, (m) => `改了 ${m[1]}`],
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
  [/^traced at (\d+) x (\d+) px \(the original is (\d+) x (\d+)\)/, (m) => `按 ${m[1]}×${m[2]} 描的（原图 ${m[3]}×${m[4]}），要更细可以调高上限`],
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
  [/^check: (.+)$/, (m) => `对账：${m[1]}`],
  [/^error bars are drawn as a picture/, () => '误差线是作为图形画上去的'],
  [/^procedural placeholder/, () => '这是程序生成的占位图形，不是模型画的'],
  [/^(\d+) value\(s\) are zero or negative and cannot be drawn on a log ([xy]) axis/, (m) => `有 ${m[1]} 个值是 0 或负数，${m[2] === 'y' ? '纵' : '横'}轴取对数后画不出来，这些点没有出现在图里`],
  [/^There is no column called '(.+?)' in this table, so the chart was drawn with another one; the columns are: (.+)$/, (m) => `表里没有「${m[1]}」这一列，图是用别的列画的；可用的列：${m[2]}`],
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
];

/** Translate one engine message for display. Unknown text comes back unchanged. */
export function say(text) {
  if (getLang() !== 'zh' || typeof text !== 'string') return text;
  for (const [pattern, make] of RULES) {
    const m = pattern.exec(text);
    if (m) return make(m);
  }
  return text;
}

export function sayAll(list) {
  return (list || []).map(say);
}
