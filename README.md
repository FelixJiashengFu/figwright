<div align="center">
  <img src="src/figwright/web/logo.svg" width="58" height="58" alt="">
  <h1>Figwright · 图匠</h1>
  <p><strong>按期刊栏宽画科研示意图和统计图，导出可继续编辑的 SVG 和 PowerPoint。全部在本机完成。</strong></p>
  <p>Draw research figures at their printed size, on your own computer. Export SVG and PowerPoint you can still edit.</p>

[![Release v0.3.0](https://img.shields.io/badge/Release-v0.3.0-11685f)](https://github.com/FelixJiashengFu/figwright/releases/tag/v0.3.0) [![Tests](https://github.com/FelixJiashengFu/figwright/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/FelixJiashengFu/figwright/actions/workflows/ci.yml) [![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](https://www.python.org/downloads/) [![MIT License](https://img.shields.io/badge/License-MIT-2f855a)](LICENSE)

**[下载 v0.3.0 安装包][wheel]**　·　**[下载 CO₂ 示例工程][demo]**　·　[安装步骤](#quickstart)　·　[试用示例](#first-chart)　·　[English](#english)

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/workshop-desktop-dark.png">
  <img src="docs/assets/workshop-desktop-light.png" alt="图匠画图工作台。中间是六步实验流程图，四周是毫米标尺，标尺上的红线标出期刊的两栏，右侧是所选文字的属性。" width="100%">
</picture>

<p align="center"><sub>实验流程模板按双栏 183 mm 排版。标尺以毫米计，红线是期刊的两栏，底部显示印出来后最小的字有几磅。</sub></p>

> [!NOTE]
> 本页介绍 `main` 分支的新版工作台，含新增的生存曲线、剂量反应曲线和森林图。这些尚未发布，v0.3.0 安装包仍是旧界面。想先用新版，请[从源码安装](#from-source)。
> This page describes the unreleased version on `main`. The v0.3.0 package has the earlier interface and nine chart types.

[三种医学统计图](#published-data) · [按印刷尺寸画](#print-size) · [绘图工作台](#workflows) · [风格对照](#styles) · [插画与重绘](#illustrations) · [示例与数据](#gallery) · [导出格式](#formats) · [统计方法](#statistics) · [模型与 MCP](#models) · [开发与测试](#development) · [贡献者](#contributors)

<a id="published-data"></a>

## 用已发表的数据核对过 · Checked against published results

生存曲线、剂量反应曲线和森林图随软件附带三份已发表的真实数据。下面三张图由内置命令直接生成，图上的统计量与原始文献或常用 R 软件包的结果一致，并写成了[自动测试](tests/test_biostats.py)。

| 生存曲线 · Survival | 剂量反应 · Dose-response | 森林图 · Forest plot |
| --- | --- | --- |
| ![6-MP 与安慰剂组的缓解期生存曲线，附风险人数表](docs/assets/chart-survival.png) | ![阿魏酸抑制黑麦草根长的四参数曲线，标出 IC50](docs/assets/chart-dose.png) | ![13 项卡介苗试验的森林图与随机效应合并值](docs/assets/chart-forest.png) |
| Kaplan–Meier 曲线、删失标记、风险人数表、log-rank 检验和风险比。数据：[Freireich 等，1963](https://doi.org/10.1182/blood.V21.6.699.699) | 四参数拟合，给出 EC50 或 IC50 及 95% CI。数据不足以确定时不标数值。数据：[Inderjit 等，2002](https://doi.org/10.1034/j.1399-3054.2002.1140312.x) | 各研究的估计、区间和权重，可选随机效应合并与异质性。数据：[Colditz 等，1994](https://doi.org/10.1001/jama.1994.03510330076038) |

在「数据图」空白页点对应的示例就能打开，再换成自己的表格。[列的要求与计算方法](docs/charts.md#survival-dose-response-and-forest-plots) · [复现命令](examples/README.md#survival-dose-response-and-forest-plots)

<a id="print-size"></a>

## 按印刷尺寸画 · Draw at printed size

![图文摘要按单栏 89 mm 显示，底部红字提示最小字只有 3.2 pt](docs/assets/print-size.png)

图在屏幕上看着清楚，缩到一栏宽时字常常太小。选好栏宽后，标尺换成毫米，底部实时显示印出来后最小的字。低于 5 pt 会变红，点一下就选中这些文字。点尺子图标，画面会缩放到接近印刷的大小。高度超过 247 mm 也会提示。5 pt 是常见下限，请以投稿期刊的要求为准。

<a id="quickstart"></a>

## 安装与启动 · Quick start

准备好 **Python 3.10+**，在新目录里运行对应命令。首次安装需要联网。安装后，模板、数据图、风格预览和导出都能在本机运行，无需 API 密钥。

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install "https://github.com/FelixJiashengFu/figwright/releases/download/v0.3.0/figwright-0.3.0-py3-none-any.whl"
.venv/bin/figwright doctor
.venv/bin/figwright
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "https://github.com/FelixJiashengFu/figwright/releases/download/v0.3.0/figwright-0.3.0-py3-none-any.whl"
.\.venv\Scripts\figwright.exe doctor
.\.venv\Scripts\figwright.exe
```

浏览器会打开本地工作台。若未自动打开，请访问终端显示的地址。默认监听 `127.0.0.1`，从 `8765` 开始查找空闲端口。保持终端运行，结束时按 `Ctrl+C`。下次启动只需在同一目录执行最后一行。

<details>
<summary><strong>手动下载、文件校验与源码安装（含新版） · Downloads, checksums and source install</strong></summary>

| [v0.3.0 发布附件](https://github.com/FelixJiashengFu/figwright/releases/tag/v0.3.0) | 用途 |
| --- | --- |
| [figwright-0.3.0-py3-none-any.whl][wheel] | 通用 Python 安装包。已下载时，可将上方安装命令中的网址替换为文件路径。 |
| [figwright-0.3.0.tar.gz][sdist] | 用 pip 从源码分发包构建安装。 |
| [mauna-loa.fwchart.json][demo] | 含 34 条观测、来源、分组和双栏版式，可直接在「数据图」打开。 |
| [SHA256SUMS.txt][sums] | 前三个文件的 SHA-256 校验值。 |

下载全部四个文件到同一目录后，在 macOS 运行 `shasum -a 256 -c SHA256SUMS.txt`，Linux 运行 `sha256sum -c SHA256SUMS.txt`。若只下载了一个附件，直接计算它的 SHA-256，再与清单中对应的行核对。PowerShell 可用 `Get-FileHash .\figwright-0.3.0-py3-none-any.whl -Algorithm SHA256`。

<a id="from-source"></a>

从源码运行可用 [v0.3.0 源码 ZIP](https://github.com/FelixJiashengFu/figwright/archive/refs/tags/v0.3.0.zip)，也可克隆仓库。克隆得到的是 `main` 分支的新版。

```bash
git clone https://github.com/FelixJiashengFu/figwright.git
cd figwright
./start.command
```

macOS 可双击 `start.command`，Linux 可在终端执行，Windows 运行 `start.bat`。启动脚本首次安装时会一并安装可选的 MCP 依赖。需要开发环境时请看[开发与测试](#development)。

</details>

<a id="first-chart"></a>

## 从同一份数据做论文图和报告图

1. **打开工程。** 下载 [Mauna Loa 图表工程][demo]，进入 **数据图 → 打开图表工程**。可以看到 2024、2025、2026 三条折线。也可直接点 **实测示例** 从内置表格开始。
2. **设置版式。** 在右侧 **出版设置** 选择 85 mm 单栏、180 mm 双栏或 16∶9 演示。准备黑白打印时，在 **系列区分** 中选择交替线型。
3. **比较配色。** 打开 **风格 → 对照原稿**，试试「印刷校样」和「极光」。应用风格后再做 **逐项调色**，因为切换主题或配色会清除单独指定的色号。
4. **分别保存。** 点 **保存图表工程** 留下可重新计算的源文件，点 **PPTX** 导出可编辑的折线图。把图放到画布上得到的是静态快照。

> [!IMPORTANT]
> `.fwchart.json` 保存清洗后的完整表格，包含未绘制的行列和来源说明。分享前请检查文件内容。只需展示结果时，可导出 PNG 或不含工程数据的 SVG 校样。

[图表工程指南](docs/chart-projects.md) · [出版设置](docs/charts.md#publication-settings--出版设置) · [原始观测与示例命令](#gallery) · [更新记录](CHANGELOG.md)

<details>
<summary><strong>用命令行导出 PPTX 和三套 SVG 校样 · CLI example</strong></summary>

把[工程文件][demo]放到 `.venv` 所在目录，在该目录运行。以下示例使用 macOS / Linux。Windows PowerShell 可将 `.venv/bin/figwright` 换成 `.\.venv\Scripts\figwright.exe`。

```bash
.venv/bin/figwright plot mauna-loa.fwchart.json -o co2.pptx
.venv/bin/figwright proofs mauna-loa.fwchart.json --themes proof aurora atlas -o co2-styles.zip
```

`co2.pptx` 中的三条系列分别有 12、12、10 个数据点。`co2-styles.zip` 包含「印刷校样」「极光」「地质图集」三份 SVG，以及带 SHA-256 的 `manifest.json`。

</details>

<details>
<summary><strong>单栏设置与手机界面实拍 · Publication and mobile views</strong></summary>

![单栏输出设为 85 × 64 mm，逐项修改 2025 年折线颜色](docs/assets/publication.png)

<p align="center">
  <img src="docs/assets/workshop-mobile-light.png" width="275" alt="手机浅色模式打开 CO₂ 工程">
  <img src="docs/assets/style-mobile.png" width="275" alt="手机深色模式对照原图和极光主题">
</p>

手机上点击「工具」打开工程，点击「检查器」调整出版设置，再切回「工作区」查看图表。

</details>

<a id="workflows"></a>

## 工作台 · Workflows

| 你要做什么 | 从哪里开始 | 建议保留 |
| --- | --- | --- |
| 画流程图、信号通路或图文摘要 | **画图 → 模板**，从[六种模板](#templates)中选一个例子，再双击修改文字 | 带内嵌场景的 SVG 或图稿 JSON |
| 从 CSV 或 Excel 做统计图 | **数据图 → 打开表格**，指定横轴、纵轴和分组 | 图表工程与原始表格 |
| 比较几套投稿配色 | **风格 → 对照原稿**，点 ☆ 收藏，再导出 SVG 包 | 原稿、校样和校验清单 |
| 写系统综述的 PRISMA 流程图 | **画图 → 模板 → PRISMA 2020**，在表单里填各库检出数、排除原因和纳入数 | 图稿 JSON 与原始计数 |
| 准备插画或局部重绘 | **画图 → AI 插画** 或 **图片工坊 → 局部重绘** | 原图、提示词和最终图稿 |

<table>
  <tr>
    <td width="58%"><img alt="PRISMA 表单，提示筛选的记录对不上：1537 − 410 = 1127，填的是 1145" src="docs/assets/prisma-form.png"></td>
    <td><img alt="命令面板，可搜索操作、模板、图标和风格" src="docs/assets/command-palette.png"></td>
  </tr>
  <tr>
    <td>PRISMA 表单边填边核对。数字对不上时，直接写出算式和差在哪里。</td>
    <td>按 <kbd>Ctrl</kbd>/<kbd>⌘</kbd> <kbd>K</kbd> 搜操作、模板、图标和风格，中英文都行。</td>
  </tr>
</table>

<details>
<summary>工作台功能、项目历史和键盘操作 · Workspace reference</summary>

<table>
  <tr><th>Desktop · light</th><th>Mobile · dark</th></tr>
  <tr>
    <td><img alt="桌面端工作台，MAPK 模板按单栏显示，选中 EGFR 后右侧列出它的属性" src="docs/assets/workspace-desktop.png" width="720"></td>
    <td><img alt="移动端深色工作台，可切换工具、画布和检查器" src="docs/assets/workspace-mobile.png" width="195"></td>
  </tr>
</table>

两张截图使用同一个信号通路模板。桌面同时显示工具、画布和检查器。手机通过画布上方的按钮切换面板。

| 功能 | 操作与输出 |
| --- | --- |
| 文字和文档 | 描述流程或版式，选择图形种类后生成。可读取 PDF 的文本层、DOCX 正文、Markdown 或纯文本等。规则模式支持箭头、分支、编号和 PRISMA 计数。 |
| 草图和插画 | 用局部轮廓检测提出方框和连线，配置视觉模型时可结合原图整理。插画和选区重绘可调用图像模型，默认演示绘制带说明的占位图。 |
| 模板 | 六种 JSON 构建器，覆盖判断与回环流程图、实验流程、信号通路、图文摘要、A 系列竖版海报、PRISMA 2020。加载例子后可修改数据和文字再排版。 |
| 画布 | 拖拽、连线、网格吸附、对齐、图层、分组、撤销与重做、文字与样式属性。排版检查可定位重叠、溢出、连接线穿框等问题，并整理可修复项。 |
| 表格图 | 导入 CSV、TSV、XLSX、XLSM 或 JSON，选择列、组、误差、对数轴及可用统计。可导出独立图表，或添加图表快照到示意图。 |
| 图片工坊 | 位图分色描摹及路径简化、去噪、锐化、匀光、裁切、背景去除、印刷尺寸调整。矢量化适合线稿、标识和色块。照片被分层量化，放大使用 Lanczos 重采样。 |
| 打开文件 | 把表格、图稿、图片或文档拖进窗口，会自动送到对应的页面。 |
| 未存草稿 | 画布内容每隔几秒存在本浏览器里。意外关闭后再打开，会问是否恢复。清除浏览器数据会一并清掉草稿，正式保存请用存档。 |
| 项目 | 存档、另存项目、复制、批注和按版本恢复。修订号用于识别其他标签页先写入的修改。遇到冲突可保留当前编辑为副本。恢复旧稿后，点存档才将它保存为当前版本。 |

界面图标为本项目绘制，明暗主题和排版变量改编自 Apple 发起的开源 Swift-DocC-Render。资源随应用安装。外观可跟随系统，也可固定为浅色或深色。窄屏可切换画布、工具和检查器。中英界面使用同一组控件，未翻译的引擎诊断会显示英文。[上游提交与许可证](src/figwright/web/vendor/README.md)

触屏可在画布中拖动图元，使用显式缩放控件。按 `?` 查看全部快捷键。使用键盘时先聚焦画布，再用 `V` 选择、`C` 连线、`T` 加文字、`N` 加批注，方向键微移。`Ctrl/Cmd+Z` 撤销，`Ctrl/Cmd+Shift+Z` 重做，`Ctrl/Cmd+G` 分组。

</details>

<a id="styles"></a>

## 图稿和数据图风格 · Figure and chart styles

点 **风格**，在 16 套预设里按中英文名搜索。空画布展示示例，打开作品后可直接对照原稿，检查灰度打印和三种色觉模拟。点 **应用风格** 确认，按 Esc 取消。图稿支持 `Ctrl/Cmd+Z` 撤销，也可以在离线修改框中输入“换成暖纸图鉴风格”。

点 ☆ 最多收藏 6 套风格。收藏按浏览器和站点保存。**导出 SVG 包** 从原稿分别生成原色校样和 SHA-256 清单，合计 SVG 上限为 64 MiB。图表校样按各主题配色生成，不沿用逐项调色。校样保留图中可见的内容，省略批注和内嵌工程。后续编辑请另存图稿或图表工程。

![原稿与极光风格并排预览，右侧可选风格或收藏](docs/assets/figure-styles.png)

<details>
<summary><strong>16 套主题、适用场景及 CLI 示例 · Theme catalogue</strong></summary>

| 风格 | 视觉特点 | 适用场景 |
| --- | --- | --- |
| 印刷校样 `proof` | 白底、深色系列、紧凑直角 | 论文和报告校样 |
| 极光 `aurora`、石墨投影 `slate` | 深青与炭黑底、明亮强调色 | 组会和投影 |
| 地质图集 `atlas`、紫兰 `orchid` | 暖纸衬线配双向网格、浅紫配圆角 | 教材和图文摘要 |
| 期刊精印 `journal` | 白底、衬线字、细边框 | 论文流程图和多面板图 |
| 暖纸图鉴 `folio` | 米白纸色、赭红和松绿、左对齐标题 | 教材和图鉴 |
| 深夜蓝图 `blueprint` | 深蓝底、亮色线条、双向网格 | 投影和深色幻灯片 |
| 柔彩花园 `bloom` | 大圆角、紫红和薄荷色 | 图文摘要和科普 |
| 瑞士海报 `swiss` | 直角、粗线、红蓝对比 | 海报和远距离阅读 |
| 潮汐 `tide` | 浅青底、圆角、水平参考线 | 实验报告和组会 |
| 墨蓝 `ink`、珊瑚 `coral`、森林 `forest` | 默认墨蓝、暖色和自然色 | 日常画图 |
| 极简灰 `mono`、色盲友好 `okabe` | 灰度线型或 Okabe–Ito 配色 | 黑白打印和颜色区分 |

数据图默认跟随图稿风格。在数据图页单独选择风格会切换到该套配色，图稿保持原样。点 **跟随图稿风格** 可重新同步。在图形设置里仍可单选配色。热图保留连续色阶，火山图用方向不同的三角标记区分上调和下调。以下为同一份 Mauna Loa 数据的深色版。

![深夜蓝图风格的 Mauna Loa CO₂ 月均浓度折线图](docs/assets/co2-blueprint.png)

Use **Styles** above the canvas or chart. Select **Use figure style** to link charts back to the drawing. The CLI and MCP tools accept the same theme IDs. The font actually used depends on the fonts installed locally.

```bash
figwright template workflow examples/workflow.json -o workflow.svg --theme journal
figwright export workflow.svg -o poster.pptx --theme swiss
figwright plot src/figwright/data/mauna-loa-co2-2024-2026.csv -o co2-blueprint.png \
  --kind line --x month --y co2_ppm --group year --error none --theme blueprint \
  --title 'Mauna Loa atmospheric CO₂ by month' --xlabel 'Month' \
  --ylabel 'Monthly mean CO₂ (ppm)' --dpi 160
```

图稿切换风格会替换预设值，保留布局以及与原预设不同的自定义字体、线宽和非主题颜色。与预设完全相同的手选值也会跟随切换。已插入的位图保留原色。可锁定样式供后续绘图使用，也可用色觉模拟检查颜色依赖。[Okabe–Ito 配色说明](https://jfly.uni-koeln.de/color/)

</details>

<a id="illustrations"></a>

## 插画和局部重绘 · Illustration styles

在 **浏览风格与提示词** 中按用途筛选 16 种风格，可编辑描述、查看和复制完整提示词。新建插画时可插入图稿主题色。局部重绘会在提交时把选区作为参考图发给图像模型。缩略图是本地 SVG 示意。浏览和编辑不调用模型，实际生成需要图像服务，离线演示使用占位图。[风格目录及科学使用注意事项](docs/illustrations.md)

![插画风格浏览器及铜版雕刻提示词草稿](docs/assets/illustration-styles.png)

<a id="templates"></a>

## 六种模板 · Templates

| `kind` | 内容 | 中英示例 |
| --- | --- | --- |
| `flowchart` | 节点、连线、上下或左右方向、判断分支 | [中文](examples/flowchart.zh.json) · [English](examples/flowchart.json) |
| `workflow` | 步骤、简述、可选图标 | [中文](examples/workflow.zh.json) · [English](examples/workflow.json) |
| `pathway` | 实体、激活与抑制等关系 | [中文](examples/pathway.zh.json) · [English](examples/pathway.json) |
| `abstract` | 面板标题、内容、面板之间的关系 | [中文](examples/abstract.zh.json) · [English](examples/abstract.json) |
| `poster` | 作者、单位、章节和图位，支持 2、3 或 4 栏 | [中文](examples/poster.zh.json) · [English](examples/poster.json) |
| `prisma` | 检索、去重、筛选、排除和纳入计数 | [中文](examples/prisma.zh.json) · [English](examples/prisma.json) |

PRISMA 构建器会核对阶段计数的算术关系。纳排原因、研究数和报告数需要按实际综述填写。海报超出最小字号可容纳的范围时会报告溢出。[模板字段](docs/templates.md) · [PRISMA 2020 流程图与说明](https://www.prisma-statement.org/prisma-2020-flow-diagram)

<a id="gallery"></a>

## 示例与实测数据 · Gallery

下方复现命令均从源码仓库根目录运行，使用已激活的虚拟环境。

### Mauna Loa 月均 CO₂ · NOAA observations

![NOAA Mauna Loa 月均二氧化碳浓度，按 2024、2025 和 2026 年三条线绘制](docs/assets/mauna-loa-co2.png)

图中使用 **2024 年 1 月至 2026 年 10 月**的 34 条 NOAA GML 大气 CO₂ 月均观测。三年的 10 月值依次为 422.38、424.87 和 426.69 ppm。三个年份共用月份坐标，2026 年曲线到 10 月结束，对应快照中已有的月份。上游文件的创建日期为 2026 年 11 月 19 日，仓库保留此次发布所用的固定子集。[原始数据](https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv) · [NOAA 方法与引用](https://gml.noaa.gov/ccgg/trends/data.html) · [随包数据](src/figwright/data/mauna-loa-co2-2024-2026.csv)

[下载双栏图表工程][demo] · [查看工程参数](examples/mauna-loa.fwchart.json)

In **Charts**, set X to `month`, Y to `co2_ppm`, and Group to `year`. Each row is already a monthly mean, so turn off error bars.

<details>
<summary>复现观测图 · Reproduce the NOAA chart</summary>

```bash
figwright plot src/figwright/data/mauna-loa-co2-2024-2026.csv -o co2.png \
  --kind line --x month --y co2_ppm --group year --error none --palette okabe \
  --title 'Mauna Loa atmospheric CO₂ by month' --xlabel 'Month' \
  --ylabel 'Monthly mean CO₂ (ppm)' --dpi 160
```

</details>

### 模板输出 · Template renders

<table>
  <tr>
    <th>实验流程 · Workflow</th>
    <th>文献筛选 · PRISMA 2020</th>
  </tr>
  <tr>
    <td><img alt="Figwright 生成的六步实验流程图" src="docs/assets/workflow.png" width="480"></td>
    <td><img alt="Figwright 生成的 PRISMA 2020 示例筛选流程图" src="docs/assets/prisma.png" width="480"></td>
  </tr>
  <tr>
    <td><a href="examples/workflow.json">JSON</a> 中的步骤、图标和说明生成了这一页。</td>
    <td><a href="examples/prisma.json">JSON</a> 中的教学演示计数可以重新排版和校核。</td>
  </tr>
</table>

这些图片由仓库中的模板实际导出。流程、PRISMA、模拟剂量反应（`dose-response.csv`）及肿瘤体积样例供软件演示，引用数据时请查看每个例子的来源说明。[示例目录](examples/README.md)

<details>
<summary>复现这两张图 · Reproduce the gallery</summary>

```bash
figwright template workflow examples/workflow.json -o workflow.png --width-mm 152.4 --dpi 160
figwright template prisma examples/prisma.json -o prisma.png --width-mm 152.4 --dpi 160
```

</details>

<details>
<summary><strong>从模板生成可编辑图稿，再用 CLI 修改 · Diagram CLI</strong></summary>

以下命令从源码仓库根目录执行。先在当前终端激活环境，macOS / Linux 用 `source .venv/bin/activate`，Windows PowerShell 用 `.\.venv\Scripts\Activate.ps1`。也可用环境中可执行文件的完整路径代替 `figwright`。

```bash
figwright template workflow examples/workflow.json -o out/workflow.svg --theme okabe
figwright lint out/workflow.svg
figwright export out/workflow.svg -o out/workflow.pptx
figwright export out/workflow.svg -o out/workflow.tif --width-mm 89 --dpi 600

figwright generate "Collect samples, check quality, if QC passes then sequence, otherwise repeat extraction" --kind flowchart -o out/qc.svg
figwright refine out/qc.svg "Set font size to 20" -o out/qc-revised.svg
```

如果 `refine` 省略 `-o`，CLI 会覆盖输入文件。上面的命令显式指定输出，保留原稿。每个子命令都有 `--help`。

</details>

<a id="formats"></a>

## 文件格式与再编辑 · File formats

| 输出 | 适用场景与编辑范围 |
| --- | --- |
| 图表工程 · `.fwchart.json` | 当前工作表所有清洗值、数据来源、有效主题、参数与 CSV 校验值。重开时重新计算统计量。请保留原始工作簿，导出时重选 PNG 分辨率和图注语言。 |
| Figwright JSON · `.figwright.json` | 项目独立副本。保留画布、节点、边、样式、批注和场景元数据。 |
| Figwright SVG | 通用矢量图。默认内嵌场景，导回 Figwright 后可继续改尺寸、文本、节点和连线。外部编辑器修改 SVG 图元后可能保留旧的内嵌场景。 |
| SVG 校样包 · `.zip` | 最多 6 套主题和一份校验清单。省略批注和内嵌工程，适合比较风格。 |
| 图表 SVG | Matplotlib 矢量图，保留标签文字。继续调整数据、分组和统计时打开图表工程。 |
| PPTX | 示意图使用可编辑形状、文字和自由路径，位图素材作为图片。原生图表见下。 |
| PNG / JPEG / TIFF / WebP | 按像素或物理宽度设置输出，适合投稿、幻灯片及网页。透明背景适用于支持的格式。 |
| PDF | 画布直接导出为嵌入位图的 PDF。使用画布的打印功能或从 SVG 转换，可保留矢量图元。图表 PDF 由 Matplotlib 输出。 |
| 单文件 HTML | 本地浏览器打开，可下载 SVG 或 PNG。分享时发送文件。可附批注及制作记录，无需托管服务。 |

柱状、折线、散点、饼图可导出 PPTX 原生图表。箱线、小提琴、直方、热图、火山图、生存曲线、剂量反应和森林图在 PPTX 中使用 300 DPI 图片。显著性括号和原始样本点等标注以图表 SVG 或 PNG 为准。PowerPoint 中的字体、布局和图表渲染依赖接收者的环境。

画布位图的印刷尺寸使用 `像素宽 = round(栏宽 mm × DPI / 25.4)`。89 mm 在 600 DPI 下约为 2,102 px。界面预设 89、120、183、254 mm，具体宽度和分辨率以出版方要求为准。画布位图导出上限为 1.2 亿像素，数据图 PNG 上限为 8,000 万像素，两者长边均不得超过 16,000 px。

分享给他人时，SVG、PPTX 和 HTML 是否包含批注取决于导出时的批注选项。JSON 保存完整场景。需要只含绘图图元的 SVG 时，用 `figwright export figure.svg -o publication.svg --no-embed` 省略内嵌的编辑场景。输出仍可能包含可见的图像内容和文字。制作记录列出已记录的操作、服务商、模型和时间，可生成场景 SHA-256 和 AI 使用披露草稿。记录的范围是 Figwright 保存的步骤，外部素材和人工审阅另行核实。

<a id="statistics"></a>

## 图表与统计方法 · Chart methods

十二类图表为 `bar`、`line`、`scatter`、`box`、`violin`、`hist`、`heatmap`、`pie`、`volcano`、`survival`、`dose`、`forest`。列名、缺失和异常值处理对结果有直接影响。命令行可重复 `--y` 选择多个数值列，也支持传入 `--spec` JSON。建议保留输入表和绘制命令以便复现。

折线图支持长表分组。设置 `--group` 后按该列分线，每组在同一 X 值上的重复观测取均值。最多可绘制 12 组。数值 X 按数值排序，文本 X 采用表中首次出现的顺序。

| 选项 | 实际计算 |
| --- | --- |
| `--error sd` | 样本标准差，分母为 `n − 1`。 |
| `--error sem` | 标准误，等于 `SD / √n`。 |
| `--error ci95` | 均值的双侧 t 区间，半宽为 `t(0.975, n−1) × SEM`。 |
| `--stats --test parametric` | 两组 Welch t 检验。多组使用单因素 ANOVA 与 Tukey HSD。 |
| `--stats --test nonparametric` | 两组双侧 Mann–Whitney U 检验。多组使用 Kruskal–Wallis，事后两两 Mann–Whitney U 用 Holm 校正。 |
| `--fit` | 散点图的线性回归，返回样本数、`r`、`R²` 和斜率检验的 `p`。对数轴上符合条件的输入会在变换后的坐标中拟合。 |
| 生存曲线 | Kaplan–Meier 估计，log-log 95% 置信带。分组比较用 log-rank 检验。两组时用 Cox 模型给出风险比，结点按 Efron 法处理。 |
| 剂量反应 | 对全部观测做四参数 logistic 最小二乘拟合，EC50 的区间在对数剂量上计算。零剂量画在断轴左侧并参与拟合。 |
| 森林图 | 方块面积随权重增大。`--fit` 用 DerSimonian–Laird 随机效应模型合并，并给出 Q、I² 和 τ²。 |
| 火山图 | 使用输入的 `log2FC` 和 `p` 列进行绘制及阈值分类。输入校正后的数值时按该列含义标注图注。 |

组间检验以独立样本为前提。对于配对、重复测量、复杂抽样或多因素模型，使用匹配实验设计的分析工具。图注根据实际执行的汇总与统计生成，可复核后使用。工程文件上限为 40 MiB。内含的 CSV 或单独导入的表格上限为 20 MiB、200,000 行和 200 列。[作图参数与数据处理](docs/charts.md) · [示例与命令](examples/README.md) · [SciPy 统计参考](https://docs.scipy.org/doc/scipy/reference/stats.html)

<a id="models"></a>

## 模型、隐私与 MCP · Models, privacy and MCP

默认配置的 `text` 使用离线规则。需要模型时打开 **设置**，填写对应服务设置，列出可用模型，分别给 `text`、`vision`、`image` 选择模型，并运行测试。服务商列表中的角色表示接口预设，具体能力取决于模型和账户。无需把模型名或密钥写进项目源文件。[服务商配置](docs/providers.md)

```bash
figwright config providers
figwright config show
figwright config set-key openai
figwright config role text openai YOUR_MODEL_ID
```

- 文本、视觉及图像请求由后端发送到你配置的服务。附件内容、图形摘要和图片是否发送取决于触发的操作。模板、手工编辑、显式图表绘制、位图处理和导出在本地执行。[具体发送内容](docs/providers.md#what-is-sent-and-when)
- 默认配置文件在 `~/.figwright/config.json`，项目在 `~/.figwright/projects`。使用 `FIGWRIGHT_HOME` 可改数据目录。API 密钥可由环境提供，也可保存在本地配置文件中，命令行和界面展示掩码。备份项目时检查要共享的文件。
- PDF 最多读取前 60 页。生成图稿时，若资料文本超过 24,000 字符，系统会保留开头 16,800 字符和结尾 7,200 字符，省略中间部分。扫描件需先获取可复制文字。可选商业服务的身份验证、计费、模型可用性和数据处理条款适用各自规则。
- MCP 通过标准输入与输出连接 Codex、Claude 等客户端，提供 11 个工具，含查询能力、绘制、检查、导出和图像操作。普通 wheel 默认不含 MCP 依赖。使用源码安装时执行 `python -m pip install -e ".[mcp]"`，再配置客户端启动 `figwright mcp`。默认输出目录是 `~/Figwright`，可用 `FIGWRIGHT_OUTPUT_DIR` 改路径。[客户端配置与文件范围](docs/mcp.md)

<details>
<summary>服务地址与远程访问 · Server settings</summary>

使用 `figwright serve --port 8765 --no-browser` 启动后手动打开地址。若需在可信网络中从其他设备访问，使用 `figwright serve --allow-remote`，并打开终端打印的令牌地址。跨网络部署请先配置 HTTPS。远程用户会共用该服务的项目和模型配置。

</details>

<a id="development"></a>

## 架构与验证 · Architecture and verification

[v0.3.0](https://github.com/FelixJiashengFu/figwright/releases/tag/v0.3.0) 发布时本地通过 747 项测试。[合并前](https://github.com/FelixJiashengFu/figwright/actions/runs/48930096141)和[合并后](https://github.com/FelixJiashengFu/figwright/actions/runs/48930428777)的 Linux、macOS、Windows × Python 3.10、3.13 检查均已通过。版本记录见 [CHANGELOG](CHANGELOG.md)。

<details>
<summary>渲染路径与源码索引 · Architecture and code map</summary>

```mermaid
flowchart LR
    Prompt["Text, source text or sketch"] --> Generate["Rules or configured provider"]
    Template["Template JSON"] --> Builders["Structured builders"]
    Generate --> Scene["Normalized scene JSON"]
    Builders --> Scene
    Scene <--> Editor["Browser canvas · JS"]
    Scene --> Lint["Layout checks and repair"]
    Lint --> Scene
    Scene --> Render["SVG, raster, HTML and PPTX"]
    Editor --> Store["Local projects and snapshots"]
    Table["CSV, TSV, XLSX or JSON"] --> Chart["pandas, SciPy and Matplotlib"]
    Chart --> Export["Chart SVG, PNG, PDF and PPTX"]
    Project[".fwchart.json"] <--> Chart
    Chart -->|Snapshot| Editor
    Chart --> Proofs["SVG proofs + checksums"]
    Scene --> Proofs
```

| 模块 | 职责 |
| --- | --- |
| [`cli.py`](src/figwright/cli.py) · [`server.py`](src/figwright/server.py) · [`mcp_server.py`](src/figwright/mcp_server.py) | 命令行、FastAPI 与 MCP 共用生成、作图和导出引擎。 |
| [`scene.py`](src/figwright/scene.py) · [`geometry.py`](src/figwright/geometry.py) · [`web/scene.js`](src/figwright/web/scene.js) | 场景结构、布局几何和预览路径。 |
| [`generate.py`](src/figwright/generate.py) · [`offline.py`](src/figwright/offline.py) · [`builders/`](src/figwright/builders/) | 模型编排、离线解析和结构化排版。 |
| [`plot.py`](src/figwright/plot.py) · [`plot_bio.py`](src/figwright/plot_bio.py) · [`biostats.py`](src/figwright/biostats.py) · [`vectorize.py`](src/figwright/vectorize.py) · [`raster.py`](src/figwright/raster.py) | 表格统计、绘制、位图描摹及增强。 |
| [`render.py`](src/figwright/render.py) · [`export_pptx.py`](src/figwright/export_pptx.py) · [`export_share.py`](src/figwright/export_share.py) | SVG、PowerPoint、印刷输出和制作记录。 |
| [`chart_project.py`](src/figwright/chart_project.py) · [`themes.py`](src/figwright/themes.py) · [`variants.py`](src/figwright/variants.py) | 图表工程读写和校验、主题切换及批量 SVG 校样。 |
| [`store.py`](src/figwright/store.py) · [`web/`](src/figwright/web/) | 本地项目与快照、静态 ES 模块工作台。 |

</details>

在已激活的虚拟环境中，从仓库根目录运行测试。

```bash
python -m pip install -e ".[dev]"
figwright doctor
python -m pytest
```

- CI 使用 Node.js 22 进行渲染对账。测试涵盖模板、渲染器、API、MCP、统计、图像和输出文件。[CI 工作流](.github/workflows/ci.yml)
- 对账测试在 Node.js 中执行 JavaScript 并与 Python 渲染对比，覆盖仓库内的场景样本。安装 Node.js 后才会运行这项检查。[渲染对账测试](tests/test_parity.py)
- 服务商协议由假服务和 SDK 测试覆盖。连接实际账号后应在设置页验证所选模型。PPTX 的测试会读回生成文件并检查形状、原生图表和说明。正式交付前在目标演示软件中检查版式。[服务商测试](tests/test_providers.py) · [导出测试](tests/test_export.py)

<details>
<summary>v0.2.0 回顾 · Previous release</summary>

- 改版研究工作台，加入打包在本地的开源面板资源。新增 NOAA 实测数据示例与长表分组折线，覆盖图表预览和导出。
- 加强表格与场景输入处理、导出选项和透明图像处理。可省略 SVG 的内嵌编辑数据，批注开关同样作用于可编辑的嵌入数据。
- 项目恢复使用稳定快照标识。长任务服务限制并发与积压，队列内取消会阻止任务开始，运行中取消会舍弃结果。
- MCP 避免重名输出覆盖原件，拒绝经符号链接读取文件。普通配置修改只持久化保存值，进程环境覆盖继续按变量生效。

</details>

<a id="english"></a>

## English

Run the [installation commands](#quickstart) for your platform, then download the [Mauna Loa project][demo] and choose **Charts → Open project**. You should see three annual series with 12, 12 and 10 monthly observations. No model key is needed for this example.

- **To prepare a paper**, open **Publication** and choose a single or double column. Use different marker shapes and line patterns when printing in grayscale.
- **To check a figure at its printed size**, choose a column width under the canvas. The rulers switch to millimetres and the smallest lettering is shown in points. It turns red below 5 pt.
- **For survival, dose-response and forest plots**, open the bundled published data in **Charts**, then load your own table. [Columns and methods](docs/charts.md#survival-dose-response-and-forest-plots)
- **To prepare slides**, try **Styles → Compare** and select Aurora. Apply a theme before adjusting individual colours. Switching the theme resets colour overrides.
- **To revise the plot**, save a `.fwchart.json` project. It includes the full cleaned table and its source, even columns you did not plot. Review them before sharing. A chart placed on the drawing canvas is a static snapshot.
- **To make a diagram**, start from a template in **Draw**. Save the editable scene as JSON or export an SVG with the scene embedded.

With the downloaded project in your current directory and Figwright on your PATH, export a native PowerPoint chart and three SVG proofs.

```bash
figwright plot mauna-loa.fwchart.json -o co2.pptx
figwright proofs mauna-loa.fwchart.json --themes proof aurora atlas -o co2-styles.zip
```

Native PowerPoint charts are available for bars, lines, scatter plots and pies. Other plots are embedded as images. Illustration and redraw prompts can be previewed locally. To generate images, configure a provider in **Settings**.

[Examples](examples/README.md) · [Project format](docs/chart-projects.md) · [Chart options](docs/charts.md) · [Illustrations](docs/illustrations.md) · [Model data flow](docs/providers.md) · [MCP](docs/mcp.md)

<a id="contributors"></a>

## 贡献者 · Contributors

[Jiasheng Fu](https://github.com/FelixJiashengFu) 维护 Figwright，并使用两款 AI 编程助手参与开发。

- [Codex](https://github.com/codex) 协助实现 [v0.3.0 的图表工程、出版设置与风格对照](https://github.com/FelixJiashengFu/figwright/pull/3)，补充回归测试和[工作台实拍教程](https://github.com/FelixJiashengFu/figwright/commit/aac6b8d8c55b4db84407570fe2e460cb80dbf5af)。
- [Claude](https://github.com/claude) 参与[初版开发](https://github.com/FelixJiashengFu/figwright/commit/0121738d332cff375c6e258cf2a7592652bb7e89)，协助修复 Windows 测试和通路图文字换行问题。

[查看 GitHub 贡献统计 · View contributions](https://github.com/FelixJiashengFu/figwright/graphs/contributors)

## License and references

Figwright is distributed under the MIT License. Interface icons are drawn for this project. The colour and type tokens adapted from Swift-DocC-Render use Apache-2.0 with Runtime Library Exception. Illustration and observational examples are documented with their respective sources. [MIT License](LICENSE) · [Third-party notices](src/figwright/web/vendor/README.md) · [Examples](examples/README.md)

[Issues](https://github.com/FelixJiashengFu/figwright/issues) · [Releases](https://github.com/FelixJiashengFu/figwright/releases)

[wheel]: https://github.com/FelixJiashengFu/figwright/releases/download/v0.3.0/figwright-0.3.0-py3-none-any.whl
[sdist]: https://github.com/FelixJiashengFu/figwright/releases/download/v0.3.0/figwright-0.3.0.tar.gz
[demo]: https://github.com/FelixJiashengFu/figwright/releases/download/v0.3.0/mauna-loa.fwchart.json
[sums]: https://github.com/FelixJiashengFu/figwright/releases/download/v0.3.0/SHA256SUMS.txt
