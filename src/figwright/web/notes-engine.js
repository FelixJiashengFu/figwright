/* Chinese for what the engine says about tables, charts, pictures and files; see notes.js.
 *
 * EXACT holds whole sentences. RULES hold the ones with a name or number inside.
 * tests/test_notes_zh.py fails when a message in the Python code is in neither.
 */

/** A name as Python prints it, without the quotes: 'a b' or "a'b" to a b. */
export const bare = (text) => String(text).replace(/^(['"])([\s\S]*)\1$/, '$2');

const UNIT = { groups: '个分组', categories: '个类别', rows: '行数据', studies: '项研究' };
const BOUND = { min: '最小值', max: '最大值' };
const OPERATOR = { in: '仅保留', not_in: '排除', range: '数值范围', top_n: '前 N 项' };
const list = (text) => text.split(', ').map(bare).join('、');

/** One filter rule as the engine writes it, such as "arm in [A, B]" or "top 5 arm by score". */
export function filterText(rule) {
  const kept = /^(.+?) (not in|in) \[(.*)\]$/.exec(rule);
  if (kept) return `${kept[1]}${kept[2] === 'in' ? ' 为 ' : ' 不为 '}${kept[3].split(', ').join('、')}`;
  const top = /^top (\d+) (.+?)(?: by (.+))?$/.exec(rule);
  if (top) return `${top[3] ? `按 ${top[3]} ` : ''}取前 ${top[1]} ${top[2] === 'rows' ? '行' : `个 ${top[2]}`}`;
  return rule;
}
const filters = (text) => text.split('; ').map(filterText).join('；');

/** What a builder left out, such as "'a', 'b', 'c' and 4 more". */
function named(text) {
  const more = / and (\d+) more$/.exec(text);
  const shown = (more ? text.slice(0, more.index) : text).split(/(?<=['"]), (?=['"])/).map((item) => `「${bare(item)}」`);
  return `${shown.join('、')}${more ? `等 ${shown.length + Number(more[1])} 项` : ''}`;
}

export const ENGINE_EXACT = {
  // Opening a table (plot.py).
  'The table is empty.': '这个表格是空的。',
  'The table has no data rows.': '表格里没有数据行。',
  'The table contains binary data. Save it as a CSV, TSV, or Excel workbook.': '这不是文本表格。请另存为 CSV、TSV 或 Excel 工作簿。',
  'The table is larger than 20 MB. Plot a summary or a subset instead.': '表格超过 20 MB。请先汇总，或只取一部分数据来画。',
  'The Excel workbook has too many archive entries to read.': '这个 Excel 工作簿内部的文件太多，没有读取。',
  'The Excel workbook is too large after decompression. Save the sheet as CSV and open that file, or plot a summary or a subset.':
    '这个 Excel 工作簿解压后太大。请把工作表另存为 CSV 再打开，或先汇总，或只取一部分数据来画。',
  'The Excel workbook could not be read (invalid or corrupted archive).': '读不了这个 Excel 工作簿，文件可能已损坏。',
  'Old .xls files are not supported; save the workbook as .xlsx or CSV.': '不支持旧版 .xls，请另存为 .xlsx 或 CSV。',
  'The Markdown table has a row with a different number of cells from its header.': '这个 Markdown 表格里，有一行的格数和表头不一样。',
  'Choose a file or paste a table.': '请选一个文件，或粘贴一个表格。',
  'Load a table first.': '请先打开一个表格。',
  'Invalid table handle.': '表格编号无效，请重新打开表格。',
  'This table is no longer in server memory. Reload the table and try again.': '程序已经清掉了这个表格，请重新打开后再试。',
  // What a PowerPoint file could not hold (export_pptx.py).
  'a path with an even-odd fill rule (a shape with a cut-out hole) was filled solid: PowerPoint has no even-odd fill for custom geometry':
    '有一个带镂空的形状在 PowerPoint 里被填成了实心：PowerPoint 的自定义形状不支持镂空填充',
  'PowerPoint has no T-bar line ending: inhibition bars are separate short lines next to their connector':
    'PowerPoint 的线条没有 T 形端点：抑制符号画成了连线旁边单独的短线',
  "the figure was scaled down to fit PowerPoint's maximum slide size": '图超过了 PowerPoint 的最大页面，已按比例缩小',
  'PowerPoint pages are at least 25.4 mm on each side, so this page is larger than the figure': 'PowerPoint 的页面每边至少 25.4 mm，所以页面比图大',
  'an embedded image could not be read (corrupt or unsupported data) and was exported as a placeholder': '有一张图片读不出来（数据损坏或格式不支持），导出时用占位框代替',
  'a linked (not embedded) image was exported as a placeholder: embed the image in the figure first': '有一张图片只是链接，没有存进图稿，导出时用占位框代替。请先把图片放进图稿',
  // Saving a chart, and content for a template.
  'Charts can be saved as svg, png, tiff or pdf.': '图表可以保存为 svg、png、tiff 或 pdf。',
  'The chart resolution must be between 1 and 1200 DPI.': '图表分辨率应在 1 到 1200 dpi 之间。',
  'The template content must be a JSON object.': '模板内容应为 JSON 对象。',
  // What a chart needs (plot.py).
  'The chart description must be a JSON object.': '图表设置必须是一个 JSON 对象。',
  'Y must be a column name or a list of column names.': '纵轴必须是列名，或一组列名。',
  'A pie chart needs a category column. Choose one as X.': '饼图需要一列类别，请在横轴里选一列。',
  'A pie chart needs positive values.': '饼图需要大于 0 的数值。',
  'This chart needs at least one numeric column.': '这种图至少需要一列数值。',
  'A line chart needs at least one numeric column besides x.': '折线图除横轴外，至少还需要一列数值。',
  'A scatter plot needs two numeric columns.': '散点图需要两列数值。',
  'A histogram needs a numeric column.': '直方图需要一列数值。',
  'No rows have a numeric value to include in the histogram.': '没有可以画进直方图的数值。',
  'A heat map needs numeric columns.': '热图需要数值列。',
  'A volcano plot needs a fold-change column and a p-value column.': '火山图需要一列差异倍数和一列 p 值。',
  'The p-value column has no values between 0 and 1.': '选作 p 值的这一列里，没有 0 到 1 之间的数。',
  'Charts can be saved as svg, png or pdf.': '图表可以存成 SVG、PNG 或 PDF。',
  'Chart PNG resolution must be between 1 and 1200 DPI.': '图表 PNG 的分辨率要在 1 到 1200 dpi 之间。',
  'The chart would exceed 80 megapixels or 16000 pixels on one side. Reduce the DPI or chart dimensions.':
    '这样导出会超过 8000 万像素，或单边超过 16000 像素。请调低分辨率或缩小图的尺寸。',
  'Statistical brackets are drawn for a single series only; choose one Y column and no group to compare the categories.':
    '只有一组数据时才能标出显著性。要比较各个类别，请只选一个 Y 列，不选分组。',
  // Filters (plot.py).
  'Filter expression cannot be empty.': '筛选条件不能为空。',
  'Filters must be a list of filter rules.': '筛选条件必须是一组规则。',
  'Each filter rule must be a JSON object.': '每条筛选规则都必须是一个 JSON 对象。',
  'A JSON filter must be an object.': 'JSON 筛选条件必须是一个对象。',
  // Native PowerPoint charts (export_pptx.py).
  'faceted small-multiples charts have no native PowerPoint equivalent: the figure was placed as a 300 dpi picture (use the SVG export for an editable vector)':
    'PowerPoint 没有对应分面小多图的可编辑图表，已放成 300 dpi 图片；需要可编辑矢量图时请导出 SVG',
  'the fit line was left out of the native chart (it spans a log axis); add a trendline in PowerPoint or use the picture export':
    '可编辑图表里没有拟合线（用了对数轴）。可以在 PowerPoint 里加趋势线，或改用图片导出',
  'the fit line was left out of the native chart (it spans several groups or a log axis); add a trendline in PowerPoint or use the picture export':
    '可编辑图表里没有拟合线（它跨了几个分组，或用了对数轴）。可以在 PowerPoint 里加趋势线，或改用图片导出',
  'No nonempty facet values to plot.': '没有可以分面的非空取值：选中的分面列是空的。',
  'significance brackets are not part of a native chart; they are in the SVG / PNG export and the statistics are in the caption':
    '可编辑图表里没有显著性标记：导出 SVG 或 PNG 时会有，统计结果写在图注里',
  'individual data points are shown in the SVG / PNG export only; the native chart holds the group means':
    '可编辑图表里只有各组均值；单个数据点只在 SVG 和 PNG 里显示',
  // Chart projects (chart_project.py).
  'The chart project exceeds 40 MiB. Use a smaller table.': '图表工程超过 40 MiB，请换小一点的表格。',
  'Choose a Figwright chart project (.fwchart.json).': '请选一个图匠图表工程文件（.fwchart.json）。',
  'Unsupported chart project schema. Check your Figwright version.': '不支持这种图表工程格式，请检查图匠的版本。',
  'The chart project has no valid Figwright version.': '图表工程里没有有效的图匠版本号。',
  'Unknown theme in the chart project.': '图表工程用了一个不认识的风格。',
  'Use a single line of up to 1024 characters for the chart source.': '数据来源请写成一行，不超过 1024 个字符。',
  'The chart project needs a table.': '图表工程里缺少表格。',
  'The chart table contains invalid Unicode.': '表格里有无效的字符。',
  'Invalid text or number in this chart project.': '图表工程里有无效的文字或数字。',
  'Missing or oversized chart settings.': '图表设置缺失或过大。',
  'Invalid chart settings.': '图表设置无效。',
  'Fix unknown columns before saving or opening this chart project.': '图表用到了表格里没有的列，请先改好，再保存或打开这个工程。',
  'The resolved chart settings are too large. Use shorter column names.': '图表设置过大，请把列名改短一些。',
  'The saved chart settings no longer match this table or this version of Figwright.': '工程里的图表设置和这个表格或当前版本的图匠对不上。',
  'The chart project is not valid UTF-8 JSON.': '图表工程不是有效的 UTF-8 JSON 文件。',
  'Open this chart project in Charts / 请到数据图面板打开图表工程。': '这是图表工程，请到「数据图」里打开。',
  // Pictures (raster.py, vectorize.py).
  'The file is empty.': '这个文件是空的。',
  'The image file is larger than 60 MB.': '图片超过 60 MB。',
  'The file is not an image this tool can read (PNG, JPEG, TIFF, WebP, BMP or GIF).': '读不了这个文件。支持的图片格式有 PNG、JPEG、TIFF、WebP、BMP 和 GIF。',
  'The image contains no finite pixel values.': '图片里没有有效的像素值。',
  'The selected region is empty.': '选中的区域是空的。',
  'The image is fully transparent: there is nothing to trace.': '这张图完全透明，没有可以描的内容。',
  'The options are not valid JSON.': '处理选项不是有效的 JSON。',
  'Expected an embedded image.': '缺少嵌入的图片。',
  'The embedded image is damaged.': '嵌入的图片已损坏。',
  'The image is too large.': '图片太大。',
  // Figures and exports (render.py, scene.py, variants.py, routers).
  'This file does not look like an SVG.': '这个文件不像是 SVG。',
  'This file does not look like a valid SVG.': '这个 SVG 文件的格式有问题。',
  'This SVG declares XML entities, which are not accepted.': '这个 SVG 声明了 XML 实体，出于安全没有打开。',
  'This SVG declares a DTD that cannot be safely stripped.': '这个 SVG 带有无法安全去除的 DTD 声明，没有打开。',
  "PNG export needs the 'resvg-py' package: pip install resvg-py": '导出 PNG 需要 resvg-py，请先运行 pip install resvg-py。',
  'A scene must be a JSON object.': '图稿必须是一个 JSON 对象。',
  'The request has no figure in it.': '请求里没有图稿。',
  'This JSON file does not contain a figure.': '这个 JSON 文件里没有图稿。',
  'This file is not a Figwright figure (JSON could not be read).': '这个文件不是图匠的图稿（JSON 读不出来）。',
  'this SVG was not made by Figwright, so it was placed as a picture: use Image lab > Vectorize to turn it into editable shapes':
    '这个 SVG 不是图匠做的，已当作图片放进来。要变成可编辑的形状，请用「图片工坊」里的「转矢量」',
  'Unknown theme.': '不认识这个风格。',
  'Choose one figure or table for the proofs.': '请选一张图稿或一个表格来做风格对比。',
  'The themes must be distinct entries from the style gallery.': '要对比的风格必须来自风格库，而且不能重复。',
  'The graphical abstract has no panels.': '图文摘要里没有分栏。',
  'The flowchart has no nodes.': '流程图里没有步骤。',
  'The pathway has no entities.': '通路图里没有分子。',
  'The poster has no sections.': '海报里没有分区。',
  'The workflow has no steps.': '实验流程里没有步骤。',
  'Unknown template.': '不认识这个模板。',
  'Selection must be a list of element IDs.': '选中的对象必须用一组编号表示。',
  // Reading a document (sources.py).
  'This does not look like a .docx file.': '这个文件不是 .docx 文档。',
  'The Word file is too large to read.': '这个 Word 文件太大，读不了。',
  'The Word file could not be read.': '读不了这个 Word 文件。',
  'The Word file contains XML entities and was not read.': '这个 Word 文件带有 XML 实体，出于安全没有读取。',
  "Reading PDF needs the 'pypdf' package: pip install pypdf": '读 PDF 需要 pypdf，请先运行 pip install pypdf。',
  'The PDF is password-protected.': '这个 PDF 有密码保护。',
  'Very little text was found. If this is a scanned PDF it has no text layer; paste the text instead.': '几乎没有读到文字。如果是扫描版 PDF，里面没有文字层，请直接粘贴文字。',
  'Old .doc files are not supported; save the document as .docx or PDF.': '不支持旧版 .doc，请另存为 .docx 或 PDF。',
  'Unsupported file type. Use PDF, DOCX, Markdown, LaTeX or plain text.': '不支持这种文件。可以用 PDF、DOCX、Markdown、LaTeX 或纯文本。',
  // Projects (store.py).
  'That is not a project id.': '项目编号无效。',
  'The project metadata is damaged.': '项目信息已损坏。',
  'The project file could not be read (it may be damaged).': '读不了这个项目文件，可能已损坏。',
  'This figure is too large to save (embedded pictures count). Shrink or remove a picture.': '图稿太大，存不下（嵌入的图片也算在内）。请缩小或删掉一张图片。',
  'This project no longer exists.': '这个项目已经不在了。',
  'That version no longer exists.': '这个版本已经不在了。',
  'This figure was saved somewhere else in the meantime. Reload it, or save your copy under a new name.': '这张图在别处存过新版本。请重新打开，或把你的这份另存为新项目。',
  'The base revision must be a non-negative integer.': '版本号必须是不小于 0 的整数。',
  // Requests and jobs (routers/common.py).
  'The request body must be a JSON object.': '请求内容必须是一个 JSON 对象。',
  'The request body is not valid JSON.': '请求内容不是有效的 JSON。',
  'The request is too large.': '请求内容太大。',
  'The request could not be processed.': '这个请求处理不了。',
  'No file was sent.': '没有收到文件。',
  'The job stopped unexpectedly.': '任务意外中断了。',
  'This job no longer exists.': '这个任务已经不在了。',
  'The job queue is full. Wait for a job to finish and try again.': '排队的任务太多，请等一个任务完成后再试。',
};

export const ENGINE_RULES = [
  [/^Unknown node kind (.+) was drawn as a plain process box\.$/, (m) => `不认识节点类型「${bare(m[1])}」，已画成普通的步骤框。`],
  // What the builders could not draw (builders/*.py).
  [/^Nodes without text were left out: (.+)\.$/, (m) => `有的步骤没有文字，没有画出：${named(m[1])}。`],
  [/^Unknown node kinds were drawn as plain process boxes: (.+)\.$/, (m) => `不认识这些节点类型，已画成普通的步骤框：${named(m[1])}。`],
  [/^Unknown direction (.+): the flowchart runs from top to bottom\. Use TB or LR\.$/, (m) => `不认识排列方向「${bare(m[1])}」，流程图已按从上到下排列。可以填 TB（从上到下）或 LR（从左到右）。`],
  [/^Connections without both ends were left out: (\d+)\./, (m) => `有 ${m[1]} 条连线缺少起点或终点，没有画出。每条连线都要写明起点和终点。`],
  [/^Connections to an unknown id were left out: (.+)\. Check the ids\.$/, (m) => `这些连线用了不存在的编号，没有画出：${named(m[1])}。请核对编号。`],
  [/^Connections from a box to itself were left out: (.+)\.$/, (m) => `从一个框连到它自己的线没有画出：${named(m[1])}。`],
  [/^Only the first connection from one box to another is drawn; left out: (.+)\.$/, (m) => `同样两个框之间、方向相同的连线只画第一条，没有画出：${named(m[1])}。`],
  [/^Ids used by more than one box: (.+)\. Their connections go to the last of these boxes\.$/, (m) => `有几个框用了同一个编号：${named(m[1])}。它们的连线都接到了其中最后一个框上。`],
  [/^Unknown icons were replaced: (.+)\.$/, (m) => `不认识这些图标，已换成别的：${named(m[1])}。`],
  [/^Text over (\d+) characters was cut: (.+)\. Shorten it to show all of it\.$/, (m) => `文字超过 ${m[1]} 个字符，已截短：${named(m[2])}。要完整显示，请写短一些。`],
  [/^Entities without a name were left out: (.+)\.$/, (m) => `有的分子没有名称，没有画出：${named(m[1])}。`],
  [/^Unknown entity types were drawn as proteins: (.+)\.$/, (m) => `不认识这些分子类型，已画成蛋白：${named(m[1])}。`],
  [/^Unknown locations were replaced by the usual one for the type: (.+)\.$/, (m) => `不认识这些位置，已换成该类分子常见的位置：${named(m[1])}。`],
  [/^Unknown relation types were drawn as activation arrows: (.+)\. Use activate, (.+) or (\w+)\.$/, (m) =>
    `不认识这些关系类型，已画成激活箭头：${named(m[1])}。可以填 activate、${m[2].split(', ').join('、')} 或 ${m[3]}。`],
  [/^Panels without a heading or bullets were left out: (.+)\.$/, (m) => `有的分栏既没有标题也没有要点，没有画出：${named(m[1])}。`],
  [/^An abstract holds (\d+) panels; left out: (.+)\.$/, (m) => `图文摘要最多放 ${m[1]} 个分栏，没有画出：${named(m[2])}。`],
  [/^A panel holds (\d+) bullets; left out: (.+)\.$/, (m) => `每个分栏最多放 ${m[1]} 条要点，没有画出：${named(m[2])}。`],
  [/^Sections without a heading, text or figure were left out: (.+)\.$/, (m) => `有的分区没有标题、文字和图，没有画出：${named(m[1])}。`],
  [/^Only pictures inside the file are drawn, so these figures are empty boxes: (.+)\. Add the pictures in the editor\.$/, (m) =>
    `只能画出文件里自带的图片，这几张图是空框：${named(m[1])}。请在编辑器里加上图片。`],
  [/^A poster has 1 to (\d+) columns: (.+) was not used, (\d+) were drawn\.$/, (m) => `海报可以有 1 到 ${m[1]} 栏，「${bare(m[2])}」用不了，已排成 ${m[3]} 栏。`],
  [/^The sections do not fit on one sheet even at the smallest text size, so the page is (\d+)% taller/, (m) =>
    `字号缩到最小，一页还是放不下所有分区，所以页面比 A 系列纸张高出 ${m[1]}%。请删减文字，或去掉一张图。`],
  [/^Steps without a title were left out: (.+)\.$/, (m) => `有的步骤没有标题，没有画出：${named(m[1])}。`],
  [/^A workflow holds (\d+) steps; left out: (.+)\.$/, (m) => `实验流程最多放 ${m[1]} 步，没有画出：${named(m[2])}。`],
  [/^There is no row (\d+) to use as the header\.$/, (m) => `表格里没有第 ${m[1]} 行，不能当作表头。`],
  [/^row (\d+) was read as the header; (\d+) row\(s\) above it were left out$/, (m) => `把第 ${m[1]} 行当作表头，没有读入它上面的 ${m[2]} 行`],
  [/^(\d+) row\(s\) of footnotes at the end of the table were left out$/, (m) => `没有读入表格末尾的 ${m[1]} 行脚注`],
  [/^the comma in (.+) was read as the decimal sign: (.+) is (.+); if it separates thousands/, (m) =>
    `「${list(m[1])}」里的逗号按小数点读取：${m[2]} 就是 ${m[3]}；如果逗号是千位分隔符，请去掉逗号`],
  [/^the comma in (.+) was read as a thousands separator: (.+) is (.+); if it is the decimal sign/, (m) =>
    `「${list(m[1])}」里的逗号按千位分隔符读取：${m[2]} 就是 ${m[3]}；如果逗号是小数点，请改成小数点`],
  [/^the point in (.+) was read as a thousands separator, because this table writes decimals with a comma: (.+) is (.+)$/, (m) =>
    `这张表用逗号作小数点，所以「${list(m[1])}」里的点按千位分隔符读取：${m[2]} 就是 ${m[3]}`],
  [/^the point in (.+) was read as a thousands separator, because the numbers without one are whole and below 1000: (.+) is (.+); if it is the decimal sign/, (m) =>
    `「${list(m[1])}」里不带点的数都是小于 1000 的整数，所以点按千位分隔符读取：${m[2]} 就是 ${m[3]}；如果点是小数点，请给每个数都写上小数位`],
  [/^the point in (.+) was read as the decimal sign; if it separates thousands, so that (.+) is (.+), take the points out/, (m) =>
    `「${list(m[1])}」里的点按小数点读取；如果点是千位分隔符，也就是 ${m[2]} 表示 ${m[3]}，请去掉这些点`],
  [/^the time of day in (.+) was left out, because the workbook shows only the date/, (m) =>
    `「${list(m[1])}」里的钟点没有读入，因为工作簿只显示日期；要保留钟点，请把单元格格式改成带时间的`],
  [/^(\d+) cell\(s\) with only a dash in (.+) were read as empty; if a dash stands for zero/, (m) =>
    `「${list(m[2])}」里有 ${m[1]} 个只写了短横线的格子，按空格子读取；如果短横线表示 0 或未处理，请写成 0`],
  [/^(\d+) cell\(s\) with only a dash in (.+) were read as 0, which a spreadsheet writes as a dash/, (m) =>
    `「${list(m[2])}」里有 ${m[1]} 个只写了短横线的格子，按 0 读取，因为电子表格的会计格式把 0 显示成短横线；如果是缺失值，请清空这些格子`],
  [/^(\d+) cell\(s\) with only a dash in (.+) were kept as a group of their own/, (m) =>
    `「${list(m[2])}」里有 ${m[1]} 个只写了短横线的格子，单独算作一组（例如未处理组），因为这一列的数看起来是剂量或等级；如果是缺失值，请清空这些格子`],
  [/^(.+) was not used as a column of numbers, because it is empty; the chart was drawn/, (m) =>
    `「${bare(m[1])}」这一列是空的，没有当作数值列；图里没有用它，或改用了别的列`],
  [/^(.+) was not used as a column of numbers, because (.+) is not a number; the chart was drawn/, (m) =>
    `「${bare(m[1])}」没有当作数值列，因为其中的「${bare(m[2])}」不是数字；图里没有用它，或改用了别的列`],
  // What a chart leaves out of the table (plot_notes.py).
  [/^(\d+) row\(s\) with a value but no entry in '(.+)' were left out; if its cells were merged/, (m) =>
    `有 ${m[1]} 行填了数值，但「${m[2]}」是空的，没有计入；如果这一列有合并的单元格，请在每一行里都写上内容`],
  [/^(\d+) row\(s\) have '(.+)' in '(.+)' and were drawn as a group of that name/, (m) =>
    `「${m[3]}」里有 ${m[1]} 行写着「${m[2]}」，画成了一个同名的组；如果这表示没有填写，请清空这些单元格，或把它们筛选掉`],
  [/^(\d+) more numeric column\(s\) are not shown: (.+); choose the ones you need as Y$/, (m) =>
    `还有 ${m[1]} 个数值列没有画出：${list(m[2])}；请在「纵轴」里选出你需要的列`],
  // Opening a table.
  [/^The table has ([\d,]+) rows and ([\d,]+) columns; the limit is ([\d,]+) rows and ([\d,]+) columns\.$/, (m) =>
    `表格有 ${m[1]} 行、${m[2]} 列；上限是 ${m[3]} 行、${m[4]} 列。`],
  [/^The table exceeds the ([\d,]+)-(column|row) limit\.$/, (m) => `表格超过了 ${m[1]} ${m[2] === 'row' ? '行' : '列'}的上限。`],
  [/^Data row (\d+) has (\d+) cells but the header has (\d+)\. Check the separator/, (m) =>
    `第 ${m[1]} 行数据有 ${m[2]} 格，表头有 ${m[3]} 格。请检查分隔符，或给含分隔符的文字加引号。`],
  [/^The table could not be read \(([\s\S]+)\)\.$/, (m) => `读不了这个表格（${m[1]}）。`],
  // Charts.
  [/^Unknown chart kind (.+?)\. Available: (.+)\.$/, (m) => `不认识图表类型「${bare(m[1])}」。可用的有：${list(m[2])}。`],
  [/^Unknown chart format (.+)\.$/, (m) => `图表不能存成「${bare(m[1])}」格式。`],
  [/^Colors must be a list of up to (\d+) #RRGGBB values or nulls\.$/, (m) => `颜色必须是一组 #RRGGBB 色号，最多 ${m[1]} 个。`],
  [/^Faceting is not supported for (.+) charts; the facet setting was ignored\.$/, (m, say, name) =>
    `「${name('plotKind', m[1])}」暂不支持分面，已忽略分面设置。`],
  [/^Faceting supports up to (\d+) panels\. Found (\d+) panels \((\d+) x (\d+)\)\. Use the Filter panel to narrow the facet values first\.$/, (m) =>
    `分面最多支持 ${m[1]} 个面板，当前共有 ${m[2]} 个面板（${m[3]} × ${m[4]}）。请先在「数据筛选」中缩小范围。`],
  [/^Faceting supports up to (\d+) panels\. Found (\d+) values in '(.+)'\. Use the Filter panel to narrow the facet values first\.$/, (m) =>
    `分面最多支持 ${m[1]} 个面板，「${m[3]}」列有 ${m[2]} 个取值。请先在「数据筛选」中缩小范围。`],
  [/^No nonempty (groups|categories|rows|studies) to plot\.$/, (m) => `没有可以画的${({ groups: '分组', categories: '类别', rows: '行', studies: '研究' })[m[1]]}：选中的列是空的。`],
  [/^This chart supports up to (\d+) (groups|categories|rows)\. Found (\d+)\./, (m) =>
    `此图最多支持 ${m[1]} ${UNIT[m[2]]}，当前有 ${m[3]} ${UNIT[m[2]][0]}。请先筛选或汇总数据。`],
  [/^Rows left out of the volcano plot: (\d+)\./, (m) => `火山图有 ${m[1]} 行没有画出来：p 值要大于 0 且不超过 1，差异倍数要是有限的数。`],
  [/^The chart could not be drawn \(([\s\S]+)\)\.$/, (m) => `图没有画出来（${m[1]}）。`],
  [/^a (.+) chart has no native PowerPoint equivalent: it was placed as a (\d+) dpi picture/, (m, say, name) =>
    `PowerPoint 没有对应「${name('plotKind', m[1])}」的可编辑图表，已放成 ${m[2]} dpi 图片；需要可编辑矢量图时请导出 SVG`],
  [/^error bars are native custom error bars holding the (.+?) values:/, (m) =>
    `误差线是 PowerPoint 自带的自定义误差线，数值为 ${m[1]}；改了数据后，请到「误差线」的「自定义」里更新`],
  // Filters.
  [/^Filtered to ([\d,]+) of ([\d,]+) rows \((.+)\)\.$/, (m) => `已筛选，保留 ${m[1]} / ${m[2]} 行（${filters(m[3])}）。`],
  [/^No rows match the active filters \((.+)\)\. Adjust or clear the filters\.$/, (m) => `没有符合当前筛选条件的数据行（${filters(m[1])}）。请调整或清除筛选。`],
  [/^A filter uses the column '([\s\S]*?)', which is not in this table\. Choose another column or remove the filter; the columns are: ([\s\S]+)$/, (m) =>
    `筛选用到了「${m[1]}」这一列，但表里没有。请换一列，或删掉这条筛选。可用的列：${m[2]}`],
  [/^At most (\d+) filters can be applied at once\.$/, (m) => `最多同时用 ${m[1]} 条筛选。`],
  [/^Could not parse filter ([\s\S]+)\. Use col=a,b/, (m) => `看不懂筛选条件「${bare(m[1])}」。可以写成 列=a,b、列!=a,b、列>=10、列=10..50 或 top:20。`],
  [/^Invalid filter JSON \(([\s\S]+)\)\.$/, (m) => `筛选条件不是有效的 JSON（${m[1]}）。`],
  [/^Filter (lower|upper) bound must be a number: (.+)\.$/, (m) => `筛选范围的${m[1] === 'lower' ? '下限' : '上限'}必须是数字，现在是「${bare(m[2])}」。`],
  [/^Range filter (\w+) on '(.+)' must be a (finite )?number\.$/, (m) => `「${m[2]}」筛选范围的${BOUND[m[1]] || '界限'}必须是${m[3] ? '有限的数' : '数字'}。`],
  [/^Range filter requires a numeric column, but '(.+)' is text\.$/, (m) => `数值范围只能用在数值列上，「${m[1]}」是文字列。`],
  [/^Range filter on '(.+)' needs a min or max value\.$/, (m) => `「${m[1]}」的数值范围至少要填最小值或最大值。`],
  [/^Range filter on '(.+)' has min \((.+)\) greater than max \((.+)\)\.$/, (m) => `「${m[1]}」的最小值 ${m[2]} 比最大值 ${m[3]} 还大。`],
  [/^Unknown filter operator (.+?)\. Available: (.+)\.$/, (m) => `不认识筛选方式「${bare(m[1])}」。可用的有：${list(m[2])}。`],
  [/^Filter '(.+?)' requires a column name\.$/, (m) => `「${OPERATOR[m[1]] || m[1]}」筛选要先选一列。`],
  [/^Filter '(.+?)' on '(.+)' (?:requires a list of values|needs at least one value)\.$/, (m) => `「${m[2]}」的「${OPERATOR[m[1]] || m[1]}」筛选至少要选一个值。`],
  [/^Filter 'top_n' requires a positive integer n \((.+)\)\.$/, (m) => `前 N 项里的 N 必须是正整数（${m[1]}）。`],
  [/^Filter 'top_n' sort column '(.+)' must be numeric\.$/, (m) => `前 N 项的排序依据「${m[1]}」必须是数值列。`],
  // Pictures.
  [/^The image exceeds the safe decoding limit \((\d+) megapixels for Figwright\)\.$/, (m) => `图片超过 ${m[1]} 百万像素的安全上限，没有打开。`],
  [/^The image has ([\d.,]+) megapixels; the limit is (\d+)\.$/, (m) => `图片有 ${m[1]} 百万像素，上限是 ${m[2]}。`],
  [/^Unknown image format (.+?)\. Available: (.+)\.$/, (m) => `图片不能存成「${bare(m[1])}」格式。可用的有：${list(m[2])}。`],
  [/^the output was capped at (\d+) megapixels$/, (m) => `输出已限制在 ${m[1]} 百万像素以内`],
  // Exports.
  [/^That would be ([\d,]+) x ([\d,]+) pixels, which is more than this export allows\./, (m) => `这样导出有 ${m[1]} × ${m[2]} 像素，超过了上限。请调低分辨率或宽度。`],
  [/^Unknown (?:export )?format (.+?)\.(?: Available: (.+)\.)?$/, (m) => `不能导出成「${bare(m[1])}」格式。${m[2] ? `可用的有：${list(m[2])}。` : ''}`],
  [/^Choose between 1 and (\d+) themes\.$/, (m) => `请选 1 到 ${m[1]} 种风格。`],
  // Layout checks.
  [/^'(.+)' extends outside the ([\d.e+-]+)x([\d.e+-]+) canvas\.$/, (m) => `「${m[1]}」超出了 ${Math.round(m[2])} × ${Math.round(m[3])} 的画布。`],
  // Files and documents.
  [/^The file is larger than (\d+) MB\.$/, (m) => `文件超过 ${m[1]} MB。`],
  [/^This file cannot be opened as a figure\. Use a Figwright SVG \/ JSON file or a picture\. \((.+)\)$/, (m, say) => `打不开这个文件。请用图匠的 SVG 或 JSON 文件，或一张图片。（${say(m[1])}）`],
  [/^The PDF could not be read \(([\s\S]+)\)\.$/, (m) => `读不了这个 PDF（${m[1]}）。`],
  [/^The PDF has (\d+) pages; only the first (\d+) were read\.$/, (m) => `这个 PDF 有 ${m[1]} 页，只读了前 ${m[2]} 页。`],
  [/^Something went wrong inside Figwright \((.+)\)\. The terminal window has the details\.$/, (m) => `图匠内部出错了（${m[1]}），详细信息在终端窗口里。`],
];
