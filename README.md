# Figwright · 图匠

**在自己的电脑上绘制科研图，保留每次修订所需的源文件。**

A local research figure workshop with editable diagram sources, reproducible charts, and optional bring-your-own models.

[![Tests](https://github.com/FelixJiashengFu/figwright/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/FelixJiashengFu/figwright/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](https://www.python.org/downloads/)
[![MIT License](https://img.shields.io/badge/License-MIT-2f855a)](LICENSE)

[快速开始](#quickstart) · [风格预览](#styles) · [示例与实测数据](#gallery) · [导出与编辑](#formats) · [统计方法](#statistics) · [架构与验证](#development) · [English](#english)

## v0.3.0 · 同一份数据，从论文到报告

用同一份工程保存数据和绘图设置。交稿时做单栏图，报告时换成宽屏深色版，原稿和统计设置都能保留。

1. 在「数据图」点 **实测示例**，或打开 [Mauna Loa 图表工程](examples/mauna-loa.fwchart.json)。
2. 展开 **出版设置**，选择 85 mm 单栏、180 mm 双栏或 16∶9 演示。可改字体大小、线宽和标记，逐项填色号。打印前用交替线型、散点符号或柱纹区分系列。
3. 点 **风格 → 对照原稿**，预览同一张图的不同版本。收藏候选风格即可一次导出多个 SVG。
4. 点 **保存图表工程**，下次直接重开。工程包含清洗后的整个工作表，分享前请检查未绘制的列和来源。

![图表工作台中调整单栏尺寸、折线样式和各年份的颜色](docs/assets/publication.png)

[图表工程与 CLI](docs/chart-projects.md) · [出版设置](docs/charts.md#publication-settings--出版设置) · [插画与重绘](docs/illustrations.md) · [更新记录](CHANGELOG.md)

<a id="gallery"></a>

## 示例与实测数据 · Gallery

### Mauna Loa 月均 CO₂ · NOAA observations

![NOAA Mauna Loa 月均二氧化碳浓度，按 2024、2025 和 2026 年三条线绘制](docs/assets/mauna-loa-co2.png)

这一例子绘制了 **2024 年 1 月至 2026 年 10 月**的 34 条 NOAA GML 大气 CO₂ 月均观测。三年的 10 月值依次为 422.38、424.87 和 426.69 ppm。三个年份共用月份坐标，2026 年曲线到 10 月结束，对应快照中已有的月份。上游文件的创建日期为 2026 年 11 月 19 日，仓库保留此次发布所用的固定子集。[原始数据](https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv) · [NOAA 方法与引用](https://gml.noaa.gov/ccgg/trends/data.html) · [随包数据](src/figwright/data/mauna-loa-co2-2024-2026.csv)

In the plot panel, load the Mauna Loa example and use month for X, monthly mean CO₂ for Y and year for the series. The image above comes from the same data and plot engine.

<details>
<summary>复现观测图 · Reproduce the NOAA chart</summary>

Run from the source directory. Each row is already a monthly mean, so the example disables error bars.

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

这些图片由仓库中的模板实际导出。流程、PRISMA、剂量反应及肿瘤体积样例供软件演示，引用数据时请查看每个例子的来源说明。[示例目录](examples/README.md)

<details>
<summary>复现这两张图 · Reproduce the gallery</summary>

```bash
figwright template workflow examples/workflow.json -o workflow.png --width-mm 152.4 --dpi 160
figwright template prisma examples/prisma.json -o prisma.png --width-mm 152.4 --dpi 160
```

</details>

<a id="quickstart"></a>

## 下载与快速开始 · Download and run

需要 Python **3.10 或更新版本**。首次安装需要下载依赖。面板在浏览器中打开，静态资源由本机应用提供。离线规则、模板、统计和导出安装后即可本地运行。

| 安装方式 | 适用情况 |
| --- | --- |
| GitHub Release wheel · `figwright-0.3.0-py3-none-any.whl` | 已安装 Python，在独立环境中安装应用和依赖 |
| GitHub Release 源码包 · `figwright-0.3.0.tar.gz` | 用 pip 从源码构建安装 |
| GitHub 源码 ZIP 或 Git 克隆 | 运行启动脚本，或使用仓库中的示例、测试和开发文件 |
| 示例工程 · `mauna-loa.fwchart.json` | 在数据图面板直接打开，含 34 条观测、来源、双栏版式和分组设置 |
| Release 校验清单 · `SHA256SUMS.txt` | 核对下载文件与同一 Release 中公布的 SHA-256 |

下载渠道。[GitHub Releases](https://github.com/FelixJiashengFu/figwright/releases)

### 从 Release 安装

在下载目录创建并使用独立虚拟环境，便可直接运行应用。命令以 wheel 为例，源码包也可作为 `pip install` 的参数。

```bash
# macOS / Linux
python3 -m venv .venv
.venv/bin/python -m pip install ./figwright-0.3.0-py3-none-any.whl
.venv/bin/figwright doctor
.venv/bin/figwright
```

```powershell
# Windows PowerShell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .\figwright-0.3.0-py3-none-any.whl
.\.venv\Scripts\figwright.exe doctor
.\.venv\Scripts\figwright.exe
```

<details>
<summary>校验 SHA-256 · Verify the download</summary>

将 wheel 或源码包与清单放在同一个目录。macOS 用 `shasum -a 256 -c SHA256SUMS.txt`，Linux 用 `sha256sum -c SHA256SUMS.txt`。只下载其中一个包时，可单独计算该文件的哈希并核对清单对应条目。PowerShell 中使用 `Get-FileHash .\figwright-0.3.0-py3-none-any.whl -Algorithm SHA256`，将所得值与清单对照。

</details>

### 从源码运行

```bash
git clone https://github.com/FelixJiashengFu/figwright.git
cd figwright
./start.command
```

macOS 可双击 `start.command`，Linux 可在终端运行它。Windows 运行 `start.bat`。脚本首次创建项目目录下的 `.venv`，安装应用及 MCP 依赖。命令行也可在已激活的环境中使用 `python -m pip install -e .`，再运行 `figwright`。

启动后打开终端给出的地址。默认监听 `127.0.0.1`，从端口 `8765` 开始寻找空闲端口。用 `figwright serve --port 8765 --no-browser` 可手动打开页面。若需在可信网络的其他设备上访问，用 `figwright serve --allow-remote`，并使用终端显示的令牌地址。跨网络部署需在服务前配置 HTTPS，远程实例会共用该进程的项目和模型配置。

### 用已有示例走完整流程

以下命令从仓库根目录执行。工作流的 SVG 和 JSON 可重新在面板中打开。

```bash
figwright template workflow examples/workflow.json -o out/workflow.svg --theme okabe
figwright lint out/workflow.svg
figwright export out/workflow.svg -o out/workflow.pptx
figwright export out/workflow.svg -o out/workflow.tif --width-mm 89 --dpi 600

figwright generate "Collect samples, check quality, if QC passes then sequence, otherwise repeat extraction" --kind flowchart -o out/qc.svg
figwright refine out/qc.svg "Set font size to 20" -o out/qc-revised.svg
```

如果 `refine` 省略 `-o`，CLI 会覆盖输入文件。上面的命令显式指定输出，保留原稿。每个子命令都有 `--help`。

<a id="workflows"></a>

## 工作台 · Workflows

<details>
<summary>桌面和移动端实拍 · Desktop and mobile captures</summary>

<table>
  <tr><th>Desktop · light</th><th>Mobile · dark</th></tr>
  <tr>
    <td><img alt="桌面端工作台，已加载 MAPK 模板并显示图层和属性" src="docs/assets/workspace-desktop.png" width="720"></td>
    <td><img alt="移动端深色工作台，可切换工具、画布和检查器" src="docs/assets/workspace-mobile.png" width="195"></td>
  </tr>
</table>

两张截图使用同一个信号通路模板。桌面同时显示工具、画布和检查器。手机通过画布上方的按钮切换面板。

</details>

| 功能 | 操作与输出 |
| --- | --- |
| 文字和文档 | 描述流程或版式，选择图形种类后生成。可读取 PDF 的文本层、DOCX 正文、Markdown 或纯文本等。规则模式支持箭头、分支、编号和 PRISMA 计数。 |
| 草图和插画 | 用局部轮廓检测提出方框和连线，配置视觉模型时可结合原图整理。插画和选区重绘可调用图像模型，默认演示绘制带说明的占位图。 |
| 模板 | 六种 JSON 构建器，覆盖判断与回环流程图、实验流程、信号通路、图文摘要、A 系列竖版海报、PRISMA 2020。加载例子后可修改数据和文字再排版。 |
| 画布 | 拖拽、连线、网格吸附、对齐、图层、分组、撤销与重做、文字与样式属性。排版检查可定位重叠、溢出、连接线穿框等问题，并整理可修复项。 |
| 表格图 | 导入 CSV、TSV、XLSX、XLSM 或 JSON，选择列、组、误差、对数轴及可用统计。可导出独立图表，或添加图表快照到示意图。 |
| 图像实验室 | 位图分色描摹及路径简化、去噪、锐化、匀光、裁切、背景去除、印刷尺寸调整。矢量化适合线稿、标识和色块。照片被分层量化，放大使用 Lanczos 重采样。 |
| 项目 | 存档、另存项目、复制、批注和按版本恢复。修订号用于识别其他标签页先写入的修改。遇到冲突可保留当前编辑为副本。恢复旧稿后，点存档才将它保存为当前版本。 |

面板采用 Google Material Icons 图标，以及 Apple 发起的开源 Swift-DocC-Render 图标和明暗主题、排版变量。资源随应用安装，面板跟随系统的明暗外观，窄屏可切换画布、工具和检查器。中英界面使用同一组控件，未翻译的引擎诊断会显示英文。[上游提交与许可证](src/figwright/web/vendor/README.md)

触屏可在画布中拖动图元，使用显式缩放控件。使用键盘时先聚焦画布，再用 `V` 选择、`C` 连线、`T` 加文字、`N` 加批注，方向键微移。`Ctrl/Cmd+Z` 撤销，`Ctrl/Cmd+Shift+Z` 重做，`Ctrl/Cmd+G` 分组。

<a id="styles"></a>

### 图稿和数据图风格 · Figure and chart styles

点 **风格**，在 16 套预设里按中英文名搜索。空画布展示示例，打开作品后可直接对照原稿，检查灰度打印和三种色觉模拟。点 **应用风格** 确认，按 Esc 取消。图稿支持 `Ctrl/Cmd+Z` 撤销，也可以在离线修改框中输入“换成暖纸图鉴风格”。

点 ☆ 最多收藏 6 套风格。收藏按浏览器和站点保存。**导出 SVG 包** 从原稿分别生成原色校样和 SHA-256 清单，合计 SVG 上限为 64 MiB。校样保留图中可见的内容，省略批注和内嵌工程。后续编辑请另存图稿或图表工程。

![原稿与极光风格并排预览，右侧可选风格或收藏](docs/assets/figure-styles.png)

<details>
<summary>手机上的风格对照 · Mobile preview</summary>

<img alt="深色模式下手机上的风格选择器" src="docs/assets/style-mobile.png" width="320">

</details>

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

### 插画和局部重绘 · Illustration styles

在 **浏览风格与提示词** 中按用途筛选 16 种风格，可编辑描述、插入主题配色、查看和复制完整提示词。缩略图是本地 SVG 示意。浏览和编辑不调用模型，实际生成需要图像服务，离线演示使用占位图。[风格目录及科学使用注意事项](docs/illustrations.md)

![插画风格浏览器及铜版雕刻提示词草稿](docs/assets/illustration-styles.png)

### 六种模板

| `kind` | 内容 | 中英示例 |
| --- | --- | --- |
| `flowchart` | 节点、连线、上下或左右方向、判断分支 | [中文](examples/flowchart.zh.json) · [English](examples/flowchart.json) |
| `workflow` | 步骤、简述、可选图标 | [中文](examples/workflow.zh.json) · [English](examples/workflow.json) |
| `pathway` | 实体、激活与抑制等关系 | [中文](examples/pathway.zh.json) · [English](examples/pathway.json) |
| `abstract` | 面板标题、内容、面板之间的关系 | [中文](examples/abstract.zh.json) · [English](examples/abstract.json) |
| `poster` | 作者、单位、章节和图位，支持 2、3 或 4 栏 | [中文](examples/poster.zh.json) · [English](examples/poster.json) |
| `prisma` | 检索、去重、筛选、排除和纳入计数 | [中文](examples/prisma.zh.json) · [English](examples/prisma.json) |

PRISMA 构建器会核对阶段计数的算术关系。纳排原因、研究数和报告数需要按实际综述填写。海报超出最小字号可容纳的范围时会报告溢出。[模板字段](docs/templates.md) · [PRISMA 2020 流程图与说明](https://www.prisma-statement.org/prisma-2020-flow-diagram)

<a id="formats"></a>

## 文件格式与再编辑 · File formats

| 输出 | 适用场景与编辑范围 |
| --- | --- |
| 图表工程 · `.fwchart.json` | 当前工作表所有清洗值、数据来源、有效主题、参数与 CSV 校验值。重开时重新计算统计量，原工作簿公式需另存。 |
| Figwright JSON · `.figwright.json` | 项目独立副本。保留画布、节点、边、样式、批注和场景元数据。 |
| Figwright SVG | 通用矢量图。默认内嵌场景，导回 Figwright 后可继续改尺寸、文本、节点和连线。外部编辑器修改 SVG 图元后可能保留旧的内嵌场景。 |
| 图表 SVG | Matplotlib 矢量图，保留标签文字。继续调整数据、分组和统计时使用原表与图表设定。 |
| PPTX | 示意图使用可编辑形状、文字和自由路径，位图素材作为图片。原生图表见下。 |
| PNG / JPEG / TIFF / WebP | 按像素或物理宽度设置输出，适合投稿、幻灯片及网页。透明背景适用于支持的格式。 |
| PDF | 画布直接导出为嵌入位图的 PDF。使用画布的打印功能或从 SVG 转换，可保留矢量图元。图表 PDF 由 Matplotlib 输出。 |
| 单文件 HTML | 本地浏览器打开，可下载 SVG 或 PNG。分享时发送文件。可附批注及制作记录，无需托管服务。 |

柱状、折线、散点、饼图可导出 PPTX 原生图表。箱线、小提琴、直方、热图、火山图在 PPTX 中使用 300 DPI 图片。显著性括号和原始样本点等标注以图表 SVG 或 PNG 为准。PowerPoint 中的字体、布局和图表渲染依赖接收者的环境。

画布位图的印刷尺寸使用 `像素宽 = round(栏宽 mm × DPI / 25.4)`。89 mm 在 600 DPI 下约为 2,102 px。界面预设 89、120、183、254 mm，具体宽度和分辨率以出版方要求为准。画布位图导出上限为 1.2 亿像素且长边不超过 16,000 px。

分享给他人时，SVG、PPTX 和 HTML 是否包含批注取决于导出时的批注选项。JSON 保存完整场景。需要只含绘图图元的 SVG 时，用 `figwright export figure.svg -o publication.svg --no-embed` 省略内嵌的编辑场景。输出仍可能包含可见的图像内容和文字。制作记录列出已记录的操作、服务商、模型和时间，可生成场景 SHA-256 和 AI 使用披露草稿。记录的范围是 Figwright 保存的步骤，外部素材和人工审阅另行核实。

<a id="statistics"></a>

## 图表与统计方法 · Chart methods

九类图表为 `bar`、`line`、`scatter`、`box`、`violin`、`hist`、`heatmap`、`pie`、`volcano`。列名、缺失和异常值处理对结果有直接影响。命令行可重复 `--y` 选择多个数值列，也支持传入 `--spec` JSON。建议保留输入表和绘制命令以便复现。

折线图支持长表分组。设置 `--group` 后按该列分线，每组在同一 X 值上的重复观测取均值。最多可绘制 12 组。数值 X 按数值排序，文本 X 采用表中首次出现的顺序。

| 选项 | 实际计算 |
| --- | --- |
| `--error sd` | 样本标准差，分母为 `n − 1`。 |
| `--error sem` | 标准误，等于 `SD / √n`。 |
| `--error ci95` | 均值的双侧 t 区间，半宽为 `t(0.975, n−1) × SEM`。 |
| `--stats --test parametric` | 两组 Welch t 检验。多组使用单因素 ANOVA 与 Tukey HSD。 |
| `--stats --test nonparametric` | 两组双侧 Mann–Whitney U 检验。多组使用 Kruskal–Wallis，事后两两 Mann–Whitney U 用 Holm 校正。 |
| `--fit` | 散点图的线性回归，返回样本数、`r`、`R²` 和斜率检验的 `p`。对数轴上符合条件的输入会在变换后的坐标中拟合。 |
| 火山图 | 使用输入的 `log2FC` 和 `p` 列进行绘制及阈值分类。输入校正后的数值时按该列含义标注图注。 |

组间检验以独立样本为前提。对于配对、重复测量、复杂抽样或多因素模型，使用匹配实验设计的分析工具。图注根据实际执行的汇总与统计生成，可复核后使用。表格处理上限为 20 MiB、200,000 行和 200 列。[作图参数与数据处理](docs/charts.md) · [示例与命令](examples/README.md) · [SciPy 统计参考](https://docs.scipy.org/doc/scipy/reference/stats.html)

<a id="models"></a>

## 模型、隐私与 MCP · Models, privacy and MCP

默认配置的 `text` 使用离线规则。需要模型时打开**设置**，填写对应服务设置，列出可用模型，分别给 `text`、`vision`、`image` 选择模型，并运行测试。服务商列表中的角色表示接口预设，具体能力取决于模型和账户。无需把模型名或密钥写进项目源文件。[服务商配置](docs/providers.md)

```bash
figwright config providers
figwright config show
figwright config set-key openai
figwright config role text openai YOUR_MODEL_ID
```

- 文本、视觉及图像请求由后端发送到你配置的服务。附件内容、图形摘要和图片是否发送取决于触发的操作。模板、手工编辑、显式图表绘制、位图处理和导出在本地执行。[具体发送内容](docs/providers.md#what-is-sent-and-when)
- 默认配置文件在 `~/.figwright/config.json`，项目在 `~/.figwright/projects`。使用 `FIGWRIGHT_HOME` 可改数据目录。API 密钥可由环境提供，也可保存在本地配置文件中，命令行和界面展示掩码。备份项目时检查要共享的文件。
- 文档导入最多读取 PDF 前 60 页并截取提取出的前 24,000 个字符。扫描件需先获取可复制文字。可选商业服务的身份验证、计费、模型可用性和数据处理条款适用各自规则。
- MCP 通过标准输入与输出连接 Codex、Claude 等客户端，提供 11 个工具，含查询能力、绘制、检查、导出和图像操作。使用源码安装时执行 `python -m pip install -e ".[mcp]"`，再配置客户端启动 `figwright mcp`。默认输出目录是 `~/Figwright`，可用 `FIGWRIGHT_OUTPUT_DIR` 改路径。[客户端配置与文件范围](docs/mcp.md)

<a id="development"></a>

## 架构与验证 · Architecture and verification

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
    Chart --> Editor
```

| 模块 | 职责 |
| --- | --- |
| [`cli.py`](src/figwright/cli.py) · [`server.py`](src/figwright/server.py) · [`mcp_server.py`](src/figwright/mcp_server.py) | 命令行、FastAPI 与 MCP 共用生成、作图和导出引擎。 |
| [`scene.py`](src/figwright/scene.py) · [`geometry.py`](src/figwright/geometry.py) · [`web/scene.js`](src/figwright/web/scene.js) | 场景结构、布局几何和预览路径。 |
| [`generate.py`](src/figwright/generate.py) · [`offline.py`](src/figwright/offline.py) · [`builders/`](src/figwright/builders/) | 模型编排、离线解析和结构化排版。 |
| [`plot.py`](src/figwright/plot.py) · [`vectorize.py`](src/figwright/vectorize.py) · [`raster.py`](src/figwright/raster.py) | 表格统计、绘制、位图描摹及增强。 |
| [`render.py`](src/figwright/render.py) · [`export_pptx.py`](src/figwright/export_pptx.py) · [`export_share.py`](src/figwright/export_share.py) | SVG、PowerPoint、印刷输出和制作记录。 |
| [`store.py`](src/figwright/store.py) · [`web/`](src/figwright/web/) | 本地项目与快照、静态 ES 模块工作台。 |

```bash
python -m pip install -e ".[dev]"
figwright doctor
python -m pytest
```

- CI 的验证矩阵配置了 Linux、macOS 和 Windows × Python 3.10 与 3.13，并安装 Node.js 22。测试涵盖模板、渲染器、API、MCP、统计、图像和输出文件。[CI 工作流](.github/workflows/ci.yml)
- 对账测试在 Node.js 中执行 JavaScript 并与 Python 渲染对比，覆盖仓库内的场景样本。安装 Node.js 后才会运行这项检查。[渲染对账测试](tests/test_parity.py)
- 服务商协议由假服务和 SDK 测试覆盖。连接实际账号后应在设置页验证所选模型。PPTX 的测试会读回生成文件并检查形状、原生图表和说明。正式交付前在目标演示软件中检查版式。[服务商测试](tests/test_providers.py) · [导出测试](tests/test_export.py)

## v0.2.0 回顾 · Previous release

- 改版研究工作台，加入打包在本地的开源面板资源。新增 NOAA 实测数据示例与长表分组折线，覆盖图表预览和导出。
- 加强表格与场景输入处理、导出选项和透明图像处理。可省略 SVG 的内嵌编辑数据，批注开关同样作用于可编辑的嵌入数据。
- 项目恢复使用稳定快照标识。长任务服务限制并发与积压，队列内取消会阻止任务开始，运行中取消会舍弃结果。
- MCP 避免重名输出覆盖原件，拒绝经符号链接读取文件。普通配置修改只持久化保存值，进程环境覆盖继续按变量生效。

<a id="english"></a>

## English

Figwright runs on your computer. It draws workflows, signaling pathways, graphical abstracts, posters, PRISMA 2020 diagrams and other illustrations through a browser editor or CLI. The editable source is a JSON scene. A Figwright SVG carries this scene and can be reopened. A portable [chart project](docs/chart-projects.md) carries the cleaned table, source, theme and plot settings. Review all columns before sharing it. With a source checkout, try these commands to produce an editable chart and a set of SVG proofs without the embedded project.

```bash
figwright plot examples/mauna-loa.fwchart.json -o co2.pptx
figwright proofs examples/mauna-loa.fwchart.json --themes proof aurora atlas -o co2-styles.zip
```

**Styles** previews the current figure or chart before applying a theme. Compare it with the original, check grayscale and colour vision simulations, and star up to six themes to export in one ZIP. The [illustration gallery](docs/illustrations.md) previews the full prompt locally before you send anything to an image model.

1. Install Python 3.10+ and a [release wheel](https://github.com/FelixJiashengFu/figwright/releases), or run `./start.command` on macOS/Linux or `start.bat` on Windows from the source checkout. Start `figwright` and open the printed local address. [Commands for each platform](#quickstart)
2. Load a template or enter a description. For a model-free workflow, describe explicit steps and branches or use `figwright template flowchart examples/flowchart.json -o workflow.svg`. Save projects from the editor, then export a slide, publication image or a self-contained HTML file. [Examples](examples/README.md) · [Template inputs](docs/templates.md)
3. Plot a CSV, TSV, workbook or JSON table. Use native PowerPoint charts for bar, line, scatter and pie. Other charts become pictures in PPTX. Use chart SVG or PDF for vector output. Editable diagrams in PPTX use shapes, text and freeforms where applicable. [Format details](#formats)
4. To use an AI model, choose text, vision and image roles separately in Settings and test the configured model. Direct plotting, templates and image processing run locally. Read the data flow before sending attachments to a provider. [Provider setup](docs/providers.md)
5. For clients that support MCP, install the `mcp` extra and configure `figwright mcp` as a stdio server. [MCP setup](docs/mcp.md)

Statistical analysis uses SciPy and reports the tests it ran. The chart guide covers inputs, error bars, independent-group tests and fit coordinates. A scanned PDF needs a text layer for document import. Provider protocol checks use test services. [Chart guide](docs/charts.md) · [Methods table](#statistics) · [CI runs](https://github.com/FelixJiashengFu/figwright/actions/workflows/ci.yml)

## License and references

Figwright is distributed under the MIT License. The bundled Google Material Icons are Apache-2.0. Swift-DocC-Render icons and adapted tokens use Apache-2.0 with Runtime Library Exception. Illustration and observational examples are documented with their respective sources. [MIT License](LICENSE) · [Third-party notices](src/figwright/web/vendor/README.md) · [Examples](examples/README.md)

[Issues](https://github.com/FelixJiashengFu/figwright/issues) · [Releases](https://github.com/FelixJiashengFu/figwright/releases)
