# 图表工程 · Portable chart projects

用 `.fwchart.json` 保存一张图所需的表格、绘图设置和数据来源。文件可以离线打开，同一份工程能在工作台和命令行之间往返。重开后可以改列、换主题、重新计算统计量，或导出可编辑的 PowerPoint 图表。

**文件包含导入并清洗后的整张表，包括没有画出来的列。** 分享前请检查其中的个人信息、文件名和来源说明。只想展示图形时，可导出 PNG 或 SVG。原生 PowerPoint 图表也可能含嵌入的数据。

## 工作台

1. 打开「数据图」，选择「实测示例」或导入自己的表格。Excel 文件先选好工作表。
2. 选定数据列、风格和图表设置。在表格下方的「数据来源」填入引用、DOI 或来源说明，点击「保存图表工程」。
3. 下次在「数据图」点击「打开图表工程」，选中下载的 `.fwchart.json`。图表恢复时会使用保存时的主题。需要与当前图稿同步时，在风格选择器中点击「跟随图稿风格」。

文件记录当前工作表的值、列名和设置。请另行保留原始工作簿、公式、清洗脚本及统计方法说明。工程与画布项目分别保存，放到画布上的图表仍是静态快照。

## CLI

Run these commands from a source checkout using the bundled simulated table.
The first command writes a chart and its reusable project. The next two read
only that project.

```bash
figwright plot examples/dose-response.csv -o dose.svg --kind line --x concentration_uM --y response_percent --logx --error sem --theme journal --source "Simulated example, dose-response.csv" --save-project dose.fwchart.json
figwright plot dose.fwchart.json -o dose.pptx
figwright plot dose.fwchart.json -o slides.png --theme blueprint --dpi 180 --title "Dose response" --save-project slides.fwchart.json
```

Use `--spec` to override individual saved fields with a JSON object. Dedicated
options such as `--title` take precedence. Use separate filenames for the
input, chart and saved project. Without `--source`, the CLI records the input
filename and worksheet when applicable, or keeps the existing source label.
The browser exposes that label as an editable text field. Opening a project
does not fetch its source or invoke a model.

## Reproducibility and limits

- **All imported rows and columns travel with the project**, including unused
  columns. Review them and the source text before sharing. The file captures
  the cleaned values from one selected worksheet. Keep the original workbook
  and analysis scripts separately.
- The UTF-8 JSON includes the Figwright version, schema, effective theme,
  normalized plot specification, source label and CSV. A SHA-256 checksum of
  the UTF-8 CSV detects accidental table changes. It cannot authenticate the
  author or verify the other fields.
- Statistics are recalculated on open. Keep the same software environment
  and fonts when comparing results. Set the image DPI and caption language again
  on export. The rendered chart, workbook formulas, unrelated worksheets,
  canvas layout and API credentials from app settings are excluded.
- Save with the `.fwchart.json` suffix. Browser copies such as
  `dose.fwchart (1).json` and projects renamed to `.json` also reopen.
  The project limit is 40 MiB. The embedded
  CSV limit is 20 MiB, 200,000 rows and 200 columns. Use a single source line
  up to 1,024 characters. The settings and source together must fit 256 KiB.
- If the schema, theme, column mapping or checksum fails validation, try the
  original file with the recorded version of Figwright. To change the data,
  import the revised table and save a new project.

[Chart options and statistics](charts.md) · [Examples](../examples/README.md)
