/* Chinese for what the engine says about models, services and edits; see notes.js. */

import { state } from './core/state.js';
import { bare } from './notes-engine.js';

const ROUND = { 'visual critique': '看图检查', 'layout repair': '版面修复' };
/** Themes are named in the interface's own words, not by the id the engine uses. */
const themeName = (id) => state.meta?.themes?.find((theme) => theme.id === id)?.label?.zh || id;

/* What the text rules drew: "bar chart, x = treatment, y = viability, only stage in [I, II]" (offline_notes.py). */
const KINDS = {
  'bar chart': '柱状图', 'box plot': '箱线图', 'violin plot': '小提琴图', 'line chart': '折线图', 'scatter plot': '散点图', histogram: '直方图', 'pie chart': '饼图',
  'heat map': '热图', 'volcano plot': '火山图', 'survival curves': '生存曲线', 'dose-response curves': '剂量反应曲线', 'forest plot': '森林图',
};
const PLACES = { x: '横轴', y: '纵轴', group: '分组', slices: '扇区', time: '时间', event: '事件' };
const STATISTICS = {
  'the number of rows': '行数', 'shares of the rows': '比例', 'the median': '中位数', 'the maximum': '最大值', 'the minimum': '最小值', 'the total': '总和', 'the mean': '平均值',
};
/** "a, b and 9 more" as 「a」、「b」等 11 个. */
const named = (list) => {
  const [, names, more] = /^([\s\S]*?)(?: and (\d+) more)?$/.exec(list);
  const each = names.split(', ');
  return `「${each.join('」、「')}」${more ? `等 ${each.length + Number(more)} 个` : ''}`;
};
const SHOWN = [
  [/^the mean of ([\s\S]+)$/, (m) => `${named(m[1])}的平均值`],
  [/^(?:the )?total of ([\s\S]+?)(?: in each slice)?$/, (m) => `${named(m[1])}的总和`],
  [/^the median and the spread of ([\s\S]+)$/, (m) => `${named(m[1])}的中位数和分布范围`],
  [/^the distribution of ([\s\S]+)$/, (m) => `${named(m[1])}的分布`],
  [/^every value of ([\s\S]+)$/, (m) => `${named(m[1])}的每个数值`],
  [/^only the top (\d+)(?: rows| of ([\s\S]+?)) by ([\s\S]+)$/, (m) => `只画${named(m[3])}最大的 ${m[1]} ${m[2] ? `个${named(m[2])}` : '行'}`],
  [/^only the first (\d+)(?: rows| of ([\s\S]+))$/, (m) => `只画前 ${m[1]} ${m[2] ? `个${named(m[2])}` : '行'}`],
  [/^only ([\s\S]+?) (not in|in) \[([\s\S]*)\]$/, (m) => `${m[2] === 'in' ? '只画' : '不画'}「${m[1]}」为${named(m[3])}的行`],
  [/^only ([\s\S]+) from (\S+) to (\S+)$/, (m) => `只画「${m[1]}」从 ${m[2]} 到 ${m[3]} 的行`],
  [/^only ([\s\S]+) (>=|<=) (\S+)$/, (m) => `只画「${m[1]}」${m[2] === '>=' ? '≥' : '≤'} ${m[3]} 的行`],
  [/^cut-offs \|log2FC\| >= (\S+) and p < (\S+)$/, (m) => `界线是 |log2FC| ≥ ${m[1]}、p < ${m[2]}`],
  [/^size = ([\s\S]+)$/, (m) => `大小是${shown(m[1])}`],
  [/^(x|y|group|slices|time|event) = ([\s\S]+)$/, (m) => `${PLACES[m[1]]}${named(m[2])}`],
];
const shown = (part) => {
  const rule = SHOWN.find(([pattern]) => pattern.test(part));
  return KINDS[part] || (rule ? rule[1](rule[0].exec(part)) : part);
};
const quoted = (list) => `「${list.replace(/^'|'(?=, \d+ more$)|'$/g, '').split(/', '|, (?=\d+ more$)/).join('」、「').replace(/、「(\d+) more」$/, '，还有 $1 处')}」`.replace(/ 处」$/, ' 处');

export const AI_EXACT = {
  // Requests that cannot start (generate.py).
  'Describe the figure you want (or attach source material).': '请先描述要画的图，或读入一份资料。',
  'Say what should change.': '请写清楚要改什么。',
  'Describe the illustration you want.': '请先描述要画的插画。',
  'Say what the selected region should become.': '请写清楚选中的区域要改成什么。',
  'Select the region to redraw.': '请先选中要重绘的区域。',
  'Select a region of at least 16 by 16 pixels.': '选中的区域至少要有 16 × 16 像素。',
  // What came back.
  'The model ran out of output space before finishing the figure. Ask for a simpler figure, or pick a model with a larger output limit.':
    '模型的输出长度用完了，图还没画完。请把要求写简单一些，或换一个输出上限更高的模型。',
  'The model returned an empty reply.': '模型没有返回内容。',
  'The model returned an empty figure. Try again or rephrase the request.': '模型返回的图是空的。请再试一次，或换个说法。',
  'The model returned an empty figure. Try a clearer photo.': '模型返回的图是空的。请换一张更清楚的照片。',
  'The image data could not be read.': '读不出图片数据。',
  'No closed shapes were found in the sketch. Draw boxes with closed outlines, or connect a vision model in Settings.':
    '草图里没有找到闭合的形状。请把方框画完整，或在「设置」里接一个看图模型。',
  'nothing needed fixing': '没有需要修复的地方',
  'image models cannot spell, so the picture was requested without text: add labels and arrows in the editor':
    '出图模型写不好文字，所以要的是不带字的图：标注和箭头请在画布上加',
  'only the selected region was replaced; every pixel outside it is unchanged': '只换了选中的区域，其他地方的像素没有变',
  // Offline demo.
  'offline demo: shapes and connectors only. Handwriting is not read without a vision model, so type the labels in the editor':
    '离线演示：只识别形状和连线。没有看图模型就认不出手写字，请在画布上输入文字',
  'offline demo: this is a procedural placeholder, not an AI illustration. Choose an image model in Settings':
    '离线演示：这是程序生成的占位图，不是 AI 插画。请在「设置」里选一个出图模型',
  'offline demo: the region was filled with a procedural placeholder, not an AI redraw. Choose an image model in Settings':
    '离线演示：选中的区域填的是程序生成的占位图，不是 AI 重绘。请在「设置」里选一个出图模型',
  'The offline demo has no language model. Choose a provider in Settings for this feature.': '离线演示没有语言模型。要用这个功能，请在「设置」里选一个接口。',
  // Bars that were asked for with SD or CI (plot.py).
  'No error bars, because each bar is a single value.': '没有误差线，因为每根柱子只有一个数值。',
  // Settings (config.py, providers).
  'The API address must start with https:// (or http:// for a server on this computer or local network).': '接口地址要以 https:// 开头；本机或局域网里的服务可以用 http://。',
  'Do not put credentials in the API address; use the key field.': '不要把密钥写在接口地址里，请填到密钥一栏。',
  'Plain http:// would send your API key unencrypted. Use https://, or http:// only for a local server.': '用 http:// 会明文发送密钥。请改用 https://；只有本机服务可以用 http://。',
  'Only https:// URLs are allowed here.': '这里只能用 https:// 地址。',
  'The target URL is not a valid http(s) address.': '目标地址不是有效的 http(s) 地址。',
  'Credentials in URLs are not allowed.': '地址里不能带密钥或账号。',
  'Plain http:// is not allowed for this provider.': '这个接口不能用 http://。',
  'The API address has an invalid port.': '接口地址里的端口无效。',
  'The target URL has an invalid port.': '目标地址里的端口无效。',
  'That IP address is in a blocked range (link-local, multicast, unspecified, or reserved).': '这个 IP 地址属于禁止访问的范围。',
  'That host resolves to a blocked IP address.': '这个主机指向禁止访问的 IP 地址。',
  'No image model is configured. Open Settings and choose a provider for images.': '还没有配置出图模型。请到「设置」里选一个出图接口。',
  'No model is configured. Open Settings and choose a provider.': '还没有配置模型。请到「设置」里选一个接口。',
  'That does not look like an API key (it contains spaces or mask characters).': '这不像是密钥：里面有空格或遮挡符号。',
  'Unknown provider.': '不认识这个接口。',
  "Choose a model first (the 'list models' button shows what the provider offers).": '请先选一个模型。点「列出模型」可以看到接口提供哪些模型。',
  // Services.
  'The provider kept rejecting the request.': '接口一直拒绝这个请求。',
  'The provider returned an error.': '接口返回了错误。',
  "The provider's content filter blocked this request.": '接口的内容审核拦下了这个请求。',
  'The model returned no text. If this is a reasoning model, raise its output limit or pick another model.': '模型没有返回文字。如果是推理模型，请调高输出上限，或换一个模型。',
  'The model returned no text. If it is a thinking model, its whole output budget may have gone to thinking; try again or raise the limit.':
    '模型没有返回文字。如果是推理模型，输出额度可能都用在思考上了，请再试一次或调高上限。',
  'This provider has no image-editing endpoint; generation from text still works.': '这个接口不能改图，但仍然可以按文字生成图片。',
  'The provider returned no image.': '接口没有返回图片。',
  'The provider returned an image link that is not https; refusing to download it.': '接口给的图片链接不是 https，没有下载。',
  'The provider returned an invalid image link; refusing to download it.': '接口给的图片链接无效，没有下载。',
  'The provider returned an image link with embedded credentials; refusing to download it.': '接口给的图片链接里带有账号信息，没有下载。',
  'The provider returned an image link whose host did not resolve; refusing to download it.': '接口给的图片链接找不到主机，没有下载。',
  'The provider returned an image link pointing to an invalid address; refusing to download it.': '接口给的图片链接指向无效的地址，没有下载。',
  'The provider returned an image link pointing to a non-public address; refusing to download it.': '接口给的图片链接指向内网地址，没有下载。',
  'The provider returned too many redirects for the generated image.': '下载生成的图片时跳转次数过多。',
  'The generated image is unreasonably large.': '生成的图片大得不正常，没有下载。',
  'the provider does not support JSON mode; asked for JSON in the prompt instead': '接口不支持 JSON 模式，已改为在提示词里要求返回 JSON',
  'the model does not support JSON mode; asked for JSON in the prompt instead': '模型不支持 JSON 模式，已改为在提示词里要求返回 JSON',
  'Anthropic kept rejecting the request.': 'Anthropic 一直拒绝这个请求。',
  'Claude returned no text.': 'Claude 没有返回文字。',
  "The 'anthropic' package is missing: pip install anthropic": '缺少 anthropic 程序包，请先运行 pip install anthropic。',
  'Google sent a reply that is not valid JSON.': 'Google 返回的内容不是有效的 JSON。',
  'Invalid Gemini model name.': 'Gemini 模型名称无效。',
  'The model returned no image. Choose a Gemini model that can output images for the image role.': '模型没有返回图片。出图模型请选能输出图片的 Gemini 模型。',
  // Edits (ops.py).
  'nothing was changed': '没有改动任何内容',
  'replaced the whole figure': '已换成新的图',
  'changed the title': '已修改标题',
  'the title already says that': '标题已经是这样了',
  'the figure already uses that theme': '已经是这种风格了',
  'already tidy, nothing changed': '版面已经整齐，没有改动',
  'updated the style': '已修改样式',
  'updated the canvas': '已修改画布',
  'ignored a non-object operation': '有一步写法不对，没有执行',
  'the operations could not be read as JSON': '读不懂模型给出的修改步骤',
  'no operations were given': '没有给出修改步骤',
  'replace_scene without a scene': '换图的步骤里没有图',
  'replace_scene: the new scene is empty': '要换上的图是空的',
  'update without changes': '有一步没有写要改什么',
  'add_node: invalid node': '要添加的对象写法不对',
  'add_edge: unknown endpoint': '要添加的连线找不到起点或终点',
  "replace_text needs 'find' and 'replace'": '替换文字要写清楚原文和新文字',
  'set_title without a title': '修改标题的步骤里没有标题',
};

export const AI_RULES = [
  // Figures.
  [/^Unknown figure kind (.+)\.$/, (m) => `不认识这种图：「${bare(m[1])}」。`],
  [/^computer vision found (\d+) shape\(s\) and (\d+) connector\(s\)$/, (m) => `识别到 ${m[1]} 个形状、${m[2]} 条连线`],
  [/^The offline demo could not find the structure of this request \((.+)\) Try arrows/, (m, say) =>
    `离线演示看不出这段话的结构（${say(m[1])}）。可以用箭头或编号写出步骤，或在「设置」里接一个模型。`],
  [/^The model's answer could not be laid out \(([\s\S]+)\)\.$/, (m, say) => `模型给出的内容排不成图（${say(m[1])}）。`],
  [/^Could not read JSON from the model reply \(([\s\S]+?)\)\. It began: ([\s\S]*)$/, (m) => `读不懂模型的回答（${m[1]}）。开头是：${bare(m[2])}`],
  [/^(.+?) skipped: could not render \((.+)\)$/, (m) => `跳过了${ROUND[m[1]] || m[1]}：图没有渲染出来（${m[2]}）`],
  [/^(.+?) skipped: ([\s\S]+)$/, (m, say) => `跳过了${ROUND[m[1]] || m[1]}：${say(m[2])}`],
  [/^(.+): (\d+) change\(s\)$/, (m) => `${ROUND[m[1]] || m[1]}：改了 ${m[2]} 处`],
  [/^(.+) was discarded because it made the layout worse$/, (m) => `${ROUND[m[1]] || m[1]}会让版面更乱，没有采用`],
  // Edits read by the offline text rules (offline_edits.py). They name elements by their labels.
  [/^no element is called “([\s\S]+)”$/, (m) => `图里没有「${m[1]}」`],
  [/^“([\s\S]+)” fits several elements \(([\s\S]+)\); use the full name$/, (m) => `「${m[1]}」对应好几个对象（${m[2].split(', ').join('、')}），请写全名`],
  [/^several elements lead to “([\s\S]+)” \(([\s\S]+)\); say which one “([\s\S]+)” comes after$/, (m) => `有好几条线连到「${m[1]}」（来自${m[2].split(', ').join('、')}），请说明「${m[3]}」加在哪一个后面`],
  [/^“([\s\S]+)” leads to several elements \(([\s\S]+)\); say which one “([\s\S]+)” comes before$/, (m) => `「${m[1]}」后面有好几个分支（${m[2].split(', ').join('、')}），请说明「${m[3]}」加在哪一个前面`],
  [/^“([\s\S]+)” is not connected to anything, so “([\s\S]+)” was not added$/, (m) => `「${m[1]}」没有连线，看不出「${m[2]}」该放在哪里，没有添加`],
  [/^“([\s\S]+)” and “([\s\S]+)” are already connected$/, (m) => `「${m[1]}」和「${m[2]}」已经连着了`],
  [/^“([\s\S]+)” already has that colour$/, (m) => `「${m[1].split('”, “').join('」、「')}」已经是这个颜色了`],
  [/^the background is already (.+)$/, (m) => `背景已经是${/^[ -~]/.test(m[1]) ? ' ' : ''}${m[1]}`],
  [/^recoloured “([\s\S]+)”$/, (m) => `已改「${m[1].split('”, “').join('」、「')}」的颜色`],
  [/^renamed “([\s\S]+)” to “([\s\S]+)”$/, (m) => `已把「${m[1]}」改成「${m[2]}」`],
  [/^removed “([\s\S]+)”$/, (m) => `已删除「${m[1]}」`],
  [/^linked “([\s\S]+)” to “([\s\S]+)”$/, (m) => `已连接「${m[1]}」和「${m[2]}」`],
  [/^added “([\s\S]+)” (before|after) “([\s\S]+)”$/, (m) => `已在「${m[3]}」${m[2] === 'before' ? '前面' : '后面'}加上「${m[1]}」`],
  [/^added a box called “([\s\S]+)”$/, (m) => `已添加「${m[1]}」`],
  [/^not understood: “([\s\S]+)”$/, (m) => `没有看懂：「${m[1]}」`],
  [/^offline demo: no filter was added, because '([\s\S]+)' may belong to several columns: ([\s\S]+)\. Write the column in front of it, for example '([\s\S]+)'\.$/, (m) =>
    `离线演示：没有添加筛选，因为「${m[1]}」可能属于好几列：${m[2].split(', ').join('、')}。请在它前面写上列名，例如「${m[3]}」。`],
  [/^offline demo: no filter was added, because the table has no value called ([\s\S]+)\. Check the spelling/, (m) =>
    `离线演示：没有添加筛选，因为表里没有「${m[1].split(', ').join('」、「')}」。请核对写法，在它前面写上列名，或在「数据筛选」里直接选。`],
  [/^offline demo: no filter was added, because filters are combined with 'and', and 'or' between two conditions/, () =>
    '离线演示：没有添加筛选。多个筛选条件只能同时满足，不能写成两个条件之间的「或」。请一次只写一个条件，或在表格里新加一列标出要画的行，再按那一列筛选。'],
  [/^offline demo: nothing is drawn over time, because the table has no column of times/, () =>
    '离线演示：没有画成随时间变化的图，因为表格里没有时间列，或时间列里只有一个时间点。如果时间列用了别的名字，请写「横轴」和那一列的列名。'],
  [/^offline demo, no AI model used: ([\s\S]+)$/, (m) =>
    `离线演示，没有用到 AI：${m[1].split(/, (?=(?:x|y|group|slices|size|time|event) = |only |cut-offs )/).map(shown).join('，')}`],
  [/^offline demo: these words were not used: ([\s\S]+)\. Check the chart, or set them in the chart settings\.$/, (m) =>
    `离线演示：这些词没有用上：${quoted(m[1])}。请核对图表，或在图表设置里选。`],
  [/^offline demo: ([\s\S]+) cannot be drawn with text rules\. The chart shows ([\s\S]+) instead\.$/, (m) =>
    `离线演示：内置规则画不出${STATISTICS[m[1]] || m[1]}。图上显示的是${shown(m[2])}。`],
  [/^offline demo: the slices of the pie show ([\s\S]+), not how many rows there are\./, (m) =>
    `离线演示：饼图的扇区大小是${shown(m[1])}，不是行数。要显示别的，请写出它的列名。`],
  [/^offline demo: fold change (\S+) was drawn as \|log2FC\| >= (\S+)\.$/, (m) => `离线演示：差异倍数 ${m[1]} 按 |log2FC| ≥ ${m[2]} 来画。`],
  [/^offline demo: this chart shows one measurement, so '([\s\S]+)' took the place of '([\s\S]+)'\./, (m) =>
    `离线演示：这张图只能画一个测量值，所以「${m[1]}」代替了「${m[2]}」。不分组的柱状图或折线图可以同时画两个。`],
  [/^offline demo: a chart with one line for each group shows one measurement\. Left out: ([\s\S]+)\. To show another one, write 'line chart of ([\s\S]+) by ([\s\S]+) over ([\s\S]+)'\.$/, (m) =>
    `离线演示：每组画一条线时，只能画一个测量值。没有画的有${named(m[1])}。要换成别的，请写「按 ${m[3]} 画 ${m[2]} 随 ${m[4]} 变化的折线图」。`],
  [/^offline demo: each line is the mean over all values of '([\s\S]+?)'\.(?: For one line each, write 'line chart of ([\s\S]+) by ([\s\S]+) over ([\s\S]+)'\.)?$/, (m) =>
    `离线演示：每条线是「${m[1]}」所有取值合在一起的平均值。${m[2] ? `要分开各画一条线，请写「按 ${m[3]} 画 ${m[2]} 随 ${m[4]} 变化的折线图」。` : ''}`],
  [/^offline demo: each line is the mean over all groups of ([\s\S]+?)\.(?: For one line each, write 'line chart of ([\s\S]+) by ([\s\S]+) over ([\s\S]+)'\.)?$/, (m) =>
    `离线演示：每条线是${named(m[1])}的所有组合在一起的平均值。${m[2] ? `要分开各画一条线，请写「按 ${m[3]} 画 ${m[2]} 随 ${m[4]} 变化的折线图」。` : ''}`],
  [/^offline demo: error bars are calculated from several rows and cannot be taken from a column, so '([\s\S]+)' was not used for them\.$/, (m) =>
    `离线演示：误差线是用多行数据算出来的，不能直接取自某一列，所以没有用「${m[1]}」这一列画误差线。`],
  [/^offline demo: no error bars, because each (bar|point) is a single value\.$/, (m) =>
    `离线演示：没有误差线，因为每${m[1] === 'bar' ? '根柱子' : '个点'}只有一个数值。`],
  [/^offline demo: '([\s\S]+)' was not used, because the sentence does not name the column that holds the groups\. Write its name, for example 'by ([\s\S]+)'\.$/, (m) =>
    `离线演示：没有用上「${m[1]}」，因为句子里没有写分组在哪一列。请写出那一列的列名，例如「按 ${m[2]}」。`],
  [/^offline demo: '([\s\S]+)' was not used, because its (\d+) different values are too many for groups\./, (m) =>
    `离线演示：没有用上「${m[1]}」，因为它有 ${m[2]} 个不同的值，分组太多。请在表格里加一列，把这些值归成几组，再写那一列的列名。`],
  [/^offline demo: ([\s\S]+) are drawn together, because the chart has no place left for ([\s\S]+?)\. To compare them, use /, (m) =>
    `离线演示：${named(m[1])}合在一起画了，因为图上没有位置放「${m[2]}」。要比较它们，请把「${m[2]}」放到分组或横轴上。`],
  [/^offline demo: only ([\s\S]+?) is left of ([\s\S]+) on the x axis, so there is no line to draw\./, (m) =>
    `离线演示：横轴「${m[2]}」只剩下 ${m[1]} 这一个值，所以画不成线。要比较各组，请改用柱状图。`],
  [/^offline demo: nothing was done with '([\s\S]+)'\. To draw only these rows, write 'only /, (m) =>
    `离线演示：没有处理「${m[1]}」。只画这些行，请写「只画 ${m[1]}」；去掉这些行，请写「去掉 ${m[1]}」。`],
  [/^offline demo: the filter uses '([\s\S]+)' as it was typed\. Not all values of ([\s\S]+) could be checked/, (m) =>
    `离线演示：筛选直接用了你写的「${m[1]}」。「${m[2]}」这一列的值太多，没有逐个核对，请看看还剩多少行。`],
  [/^offline demo: rows where ([\s\S]+) is exactly (\S+) were kept too, because a range filter includes its ends\./, (m) =>
    `离线演示：「${m[1]}」正好等于 ${m[2]} 的行也保留了，因为数值范围包含两端。不想要这些行，请在「数据筛选」里改界限。`],
  [/^offline demo: this kind of chart has no error bars/, () => '离线演示：这种图没有误差线，所以没有加。要显示误差线，请用柱状图、折线图或剂量反应曲线。'],
  [/^offline demo: this kind of chart has no significance marks/, () => '离线演示：这种图没有显著性标记，所以没有加。要比较各组，请用柱状图、箱线图或小提琴图。'],
  [/^offline demo: this kind of chart cannot draw the logarithmic axis/, () => '离线演示：这种图画不出你要的对数轴，所以那个轴没有改。'],
  [/^offline demo: the chart was not changed\. /, () =>
    '离线演示：图表没有改动。要么已经是这样，要么没有看懂这句话。能看懂的有：图表类型、横纵轴和分组用哪一列、标题、误差线、显著性、拟合曲线、对数轴、灰度和色盲友好配色、线宽、字号、以 mm 为单位的尺寸，以及数据筛选。'],
  // Edits. An element's id has no spaces in it, so a model's own summary such as
  // "moved the QC box to the left" is not half translated here.
  [/^skipped: ([\s\S]+)$/, (m, say) => `没有执行：${say(m[1])}`],
  [/^replace_scene: ([\s\S]+)$/, (m, say) => `换图没有成功：${say(m[1])}`],
  [/^(?:update|reorder|move): (?:nothing|no element) called ([\s\S]+)$/, (m) => `找不到「${bare(m[1])}」`],
  [/^delete: nothing called ([\s\S]+)$/, (m) => `找不到要删除的对象：${m[1].replace(/^\[|\]$/g, '').split(', ').map(bare).join('、')}`],
  [/^update: connector ([\s\S]+) lost an endpoint$/, (m) => `连线「${bare(m[1])}」改完会缺一端`],
  [/^update: ([\s\S]+) became invalid$/, (m) => `「${bare(m[1])}」改完就不成立了`],
  [/^replace_text: ([\s\S]+) does not occur$/, (m) => `图里没有「${bare(m[1])}」这几个字`],
  [/^set_theme: unknown theme ([\s\S]+) \(available: (.+)\)$/, (m) => `没有「${bare(m[1])}」这种风格。可用的有：${m[2].split(', ').map(themeName).join('、')}`],
  [/^unknown operation ([\s\S]+)$/, (m) => `不认识这一步：「${bare(m[1])}」`],
  [/^switched to the (.+) theme$/, (m) => `已换成「${themeName(m[1])}」风格`],
  [/^replaced ([\s\S]+) in (\d+) place\(s\)$/, (m) => `替换了 ${m[2]} 处「${bare(m[1])}」`],
  [/^connected (\S+|\[.*?\]) to (\S+|\[.*?\])$/, (m) => `已连接「${m[1]}」和「${m[2]}」`],
  [/^moved (\S+) to the (back|front)$/, (m) => `已把「${m[1]}」移到${m[2] === 'back' ? '最底层' : '最上层'}`],
  [/^(updated|moved|added) (\S+)$/, (m) => `已${({ updated: '修改', moved: '移动', added: '添加' })[m[1]]}「${m[2]}」`],
  [/^deleted ((?:\S+, )*\S+)$/, (m) => `已删除${m[1].split(', ').map((id) => `「${id}」`).join('、')}`],
  // Settings.
  [/^Unknown provider(?: type)? (.+)\.$/, (m) => `不认识接口「${bare(m[1])}」。`],
  [/^Requests to (.+) are blocked by egress policy\.$/, (m) => `按安全规则，不能访问 ${m[1]}。`],
  [/^'(.+)' must be a JSON object\.$/, (m) => `「${m[1]}」必须是一个 JSON 对象。`],
  [/^No API key is set for (.+)\. Add it in Settings\.$/, (m) => `${m[1]} 还没有填密钥，请到「设置」里填写。`],
  [/^No API address is set for (.+)\. Add it in Settings\.$/, (m) => `${m[1]} 还没有填接口地址，请到「设置」里填写。`],
  [/^No model is chosen for (.+)\. Pick one in Settings/, (m) => `${m[1]} 还没有选模型，请到「设置」里选一个。点「列出模型」可以看到有哪些。`],
  // Services. The part in brackets is the service's own wording.
  [/^(.+) cannot be used for text generation\.$/, (m) => `${m[1]} 不能用来生成文字。`],
  [/^(.+) cannot generate images\. Choose another provider/, (m) => `${m[1]} 不能生成图片，请在「设置」里给出图模型换一个接口。`],
  [/^(.+) does not offer a model list\.$/, (m) => `${m[1]} 不提供模型列表。`],
  [/^(The provider|Anthropic|Google) rejected the API key(?: or its permissions)? \(([\s\S]+)\)\.$/, (m) => `${m[1] === 'The provider' ? '接口' : `${m[1]} `}不接受这个密钥（${m[2]}）。`],
  [/^(The provider|Anthropic|Google) rejected the request \(([\s\S]+)\)\.$/, (m) => `${m[1] === 'The provider' ? '接口' : `${m[1]} `}拒绝了这个请求（${m[2]}）。`],
  [/^(The provider|Anthropic|Google) had a problem \(HTTP (\w+): ([\s\S]+)\)\.$/, (m) => `${m[1] === 'The provider' ? '接口' : `${m[1]} `}出了问题（HTTP ${m[2]}：${m[3]}）。`],
  [/^(The provider|Google) responded with an unexpected redirect \(HTTP (\w+)\)\.$/, (m) => `${m[1] === 'The provider' ? '接口' : 'Google '}返回了意外的跳转（HTTP ${m[2]}）。`],
  [/^The provider sent a reply that is not valid JSON \(([\s\S]+)\)\.$/, (m) => `接口返回的内容不是有效的 JSON（${m[1]}）。`],
  [/^The key is not allowed to do this \(([\s\S]+)\)\.$/, (m) => `这个密钥没有权限做这件事（${m[1]}）。`],
  [/^Model not found \(([\s\S]+)\)\. Check the model name in Settings\.$/, (m) => `找不到这个模型（${m[1]}）。请在「设置」里核对模型名称。`],
  [/^Model or endpoint not found \(([\s\S]+)\)\. Check/, (m) => `找不到模型或接口（${m[1]}）。请核对模型名称和接口地址。`],
  [/^Rate limit(?: or quota)? reached \(([\s\S]+)\)\.$/, (m) => `请求太频繁，或额度已经用完（${m[1]}）。`],
  [/^Could not reach (.+?): ([\s\S]+)$/, (m) => `连不上 ${m[1]}：${m[2]}`],
  [/^Could not resolve (.+?): ([\s\S]+)$/, (m) => `找不到主机 ${m[1]}：${m[2]}`],
  [/^Connection to (.+?) failed: ([\s\S]+)$/, (m) => `和 ${m[1]} 的连接断了：${m[2]}`],
  [/^Downloading the generated image failed(?: \(HTTP (\w+)[^)]*\)|: (.+))\.$/, (m) => `生成的图片没有下载成功（${m[1] ? `HTTP ${m[1]}` : m[2]}）。`],
  [/^Google blocked (this request|the answer|the image) \((.+)\)\.$/, (m) => `Google 拦下了${({ 'this request': '这个请求', 'the answer': '这个回答', 'the image': '这张图片' })[m[1]]}（${m[2]}）。`],
  [/^Claude declined this request(?: \(category: (.+)\))?/, (m) => `Claude 拒绝了这个请求${m[1] ? `（类别：${m[1]}）` : ''}。`],
  [/^(.+) declined this request; (.+) answered instead$/, (m) => `${m[1]} 拒绝了这个请求，改由 ${m[2]} 回答`],
];
