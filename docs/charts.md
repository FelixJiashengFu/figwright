# Plotting tables · 表格作图

Save a [portable chart project](chart-projects.md) to keep the source values,
the plot specification and the Figwright version together. [Portable chart projects](chart-projects.md) store these
together. The Charts panel, CLI and MCP share the plotting engine.

## Input and column types

| Input | Use |
| --- | --- |
| CSV / TSV | Use one header row. Quote fields that contain the delimiter. Figwright also accepts semicolon-delimited text and recognizes a pasted Markdown table. |
| XLSX / XLSM | Select a worksheet in the Charts panel, pass `--sheet` on the CLI, or pass `sheet` to the MCP `describe_table` and `plot_table` tools. The first worksheet is the default. |
| JSON | A list of records with consistent field names is a straightforward input shape. |

For text files, the decoder tries UTF-8 and GB18030, with UTF-16 support for
files with a byte-order mark. A blank cell is treated as missing. Literal
labels such as `NA` are preserved when importing delimited files or workbooks.
Numeric text is converted only if the nonempty values in the column can be
read consistently as numbers. A column with values such as `12%` and `15%`
becomes `12` and `15`, in percentage units. Numeric infinities are treated as
missing. Inspect the column summary after import, especially for identifiers
that look numeric or group labels with mixed types.

Choose the measurement columns explicitly for reproducible results. The
application can infer columns from the table when a specification is
incomplete. It reports unknown column names and the CLI prints the columns the
chart actually used. The table cap is 20 MiB, 200,000 rows and 200 columns.

## Common specifications

| Chart | Columns and interpretation |
| --- | --- |
| Bar | X gives categories and Y gives a numeric measurement. Columns listed under Y can form multiple series, or a grouping column can split a single Y into series. A plotted bar is a mean. |
| Line | X can be numeric or text. Use one or more Y columns for wide data, or one Y column and a group column for long data. Each point is the mean within a series and X value. |
| Scatter | X and Y are numeric. Use an optional group column to color the points. The fit option computes a single linear regression over the selected rows. |
| Box / violin | Y is a numeric measurement and X supplies the categories. Each category shows a distribution. |
| Histogram | X is the numeric measurement to bin. A grouping column gives separate distributions. |
| Heat map | Numeric columns make up the matrix. Use a text column for row labels and `zscore` to standardize the values within each row. |
| Pie | X is the category. Sectors use sums of Y and require nonnegative totals. |
| Volcano | X contains log₂ fold changes, Y contains raw or adjusted probabilities. The plotted Y coordinate is −log₁₀ of the value supplied. |

For a grouped line, text X values follow the first-seen order in the table and
share positions across groups. Numeric X values are ordered by value. The
grouped line mode supports up to 12 groups. For example, the Mauna Loa chart
uses `month` for X, `co2_ppm` for Y and `year` for group. The bundled series
retains NOAA's monthly precision. [Observed example](../examples/README.md#charts)

In the Charts panel, volcano plots expose interactive controls for **Label**,
**FC threshold**, **P threshold**, and **Top labels**, and histograms expose a
**Bins** control (leave blank or `0` for automatic binning). On the CLI, use
`--spec` for options that have no dedicated command-line flag. The following
example treats `gene`, `log2FC` and `adjusted_p` as your input headings.

```bash
figwright plot measurements.tsv -o volcano.svg --spec \
  '{"kind":"volcano","x":"log2FC","y":["adjusted_p"],"label":"gene","fc_threshold":1,"p_threshold":0.05,"top_labels":8,"width":6.4,"height":4.4}'
```

Here the fold-change threshold applies to the magnitude and the p threshold is
strict. Values outside `0 < p ≤ 1` cannot be drawn on this axis. The volcano plot
uses the probabilities you supply. Include their calculation or adjustment
method in the figure legend.

## Publication settings · 出版设置

Open **Charts → Publication** in the inspector. Set width and height in
millimetres or apply a preset, then check the output at its intended size.
Long titles and dense tick labels may need more room. Leave a point-size
field empty to restore its automatic setting.

在「数据图」的「出版设置」里选择版式，或直接填写宽高（毫米）。展开「逐项调色」
可单独调整各系列的颜色，也能粘贴色号。清空色号即可恢复该项默认配色。黑白打印时，建议用「系列区分」给折线增加不同线型、
给柱图增加纹理或给散点图增加不同点形。设置会随图表工程保存。PNG 分辨率是单独的
导出选项，面板会显示预计像素尺寸。

| Starting point | Size (mm) | Axis label (pt) | Stroke (pt) | Marker (pt) |
| --- | --- | --- | --- | --- |
| Single column | 85 × 64 | 8 | 1.2 | 3 |
| Double column | 180 × 120 | 10 | 1.6 | 4.5 |
| Slides (16∶9) | 254 × 142.875 | 14 | 2.4 | 7 |

The spec uses inches for `width` and `height` (mm divided by 25.4).
PowerPoint fits the chart to a widescreen slide at this aspect ratio.
Use SVG or PDF for actual print dimensions. PNG resolution can be set
separately at export. An image may have up to 80 megapixels and 16,000
pixels per side.

Try the bundled simulated dose response at single-column size from the repository root.

```bash
figwright plot examples/dose-response.csv -o single-column.svg --spec \
  '{"kind":"line","x":"concentration_uM","y":["response_percent"],"logx":true,"xlabel":"Concentration (µM)","ylabel":"Response (%)","width":3.3464567,"height":2.519685,"font_size":8,"line_width":1.2,"marker_size":3,"grid":"y","colors":["#167564"]}'
```

| Spec key | Values and effect |
| --- | --- |
| `font_size` | 5–24 pt for axis labels. Ticks and legends use smaller text and titles use larger text. |
| `line_width` | 0.25–6 pt for data strokes such as line series, bar outlines or a scatter fit. |
| `marker_size` | 2–24 pt for markers, rounded to whole points in native PowerPoint charts. |
| `line_style` | `auto` keeps the theme defaults. `contrast` alternates dashes, bar hatches or scatter symbols. `solid` forces solid line series. |
| `grid` | `theme`, `none`, `y` (horizontal) or `both`. Does not apply to pie charts or heat maps. |
| `colors` | Ordered RGB overrides, e.g. `[null, "#ab32ef"]` changes just the second series. Single-series bar, box, violin and pie charts use category order. Volcano plots use non-significant, down, up. |
| `cmap` | Heat map only. `auto`, `viridis`, `cividis`, `magma`, `RdBu_r` or `PuOr`. When both signs occur, the range is symmetric around zero. |

Colors follow drawing order. Check assignments after changing grouping or
sorting the table. Selecting a new chart theme or palette in the workshop
resets these overrides. Native PowerPoint charts retain editable styles, with
some differences in symbol shapes, hatch density and text layout.

## Comparing styles

Use **Styles → Compare** to preview a theme on the current data. Star one
to six styles for a ZIP of SVGs and a checksum manifest. Both preview and
export replace individual overrides with the theme palette. Colour-vision
simulations apply only on screen. Keep your original project for editing.

```bash
figwright proofs examples/mauna-loa.fwchart.json --themes proof aurora slate -o charts.zip
figwright template workflow examples/workflow.json -o workflow.svg
figwright proofs workflow.svg --themes journal atlas orchid -o figures.zip
```

## Statistics and output

- A scatter plot supports up to 10 groups and a histogram up to 6. Bar,
  box and violin plots support up to 8 groups and 40 X categories. Heat maps
  accept up to 200 nonempty rows. Filter or aggregate larger inputs first.
  These limits are checked before displaying a partial chart. Native scatter
  exports include the data beyond the former 4,000-point cutoff.
- A pie chart rejects negative category totals. Above ten positive categories,
  it combines all but the largest nine into one sector.


- Bars use SEM by default. Lines can show a band around the mean. Use
  `--error none` with observations that already represent published aggregates.
- Compare independent groups with `--stats` on a single bar, box or violin
  series. The reported methods distinguish Welch versus Mann–Whitney for two
  groups, and ANOVA with Tukey HSD versus Kruskal–Wallis with Holm-adjusted
  pairwise tests for more groups. Pairwise testing is skipped above 12 usable
  groups. Inspect the resulting counts, warnings and methods text. [Methods](../README.md#statistics)
- A scatter with `--fit --logx` can fit against log₁₀(X) when all fitted X values
  are positive, and likewise for `--logy`. Check which coordinate transformation
  applies before reporting the fit. Inspect warnings about nonpositive values
  on logarithmic axes.
- Chart SVG preserves text and vectors. PNG takes `--dpi`, and PDF preserves
  Matplotlib vector elements. A chart inserted into the diagram editor is a
  rendered snapshot. Keep the original table and settings to revise its data.
- Bar, line, scatter and pie export as PowerPoint chart objects. Group
  comparisons, some fits, and the full point overlays are available in the
  Matplotlib outputs. Other chart types are embedded as 300 DPI pictures.

[CLI examples](../examples/README.md#charts) · [Provider data flow for plot suggestions](providers.md#what-is-sent-and-when)
