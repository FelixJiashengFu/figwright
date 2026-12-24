# Plotting tables · 表格作图

Save a [portable chart project](chart-projects.md) to keep the source values,
the plot specification and the Figwright version together. The Charts panel,
CLI and MCP share the plotting engine.

## Input and column types

| Input | Use |
| --- | --- |
| CSV / TSV | Use one header row. A title or notes above it and footnotes below the table are recognised, left out and reported. Quote fields that contain the delimiter. Figwright also accepts semicolon-delimited text and recognizes a pasted Markdown table. |
| XLSX / XLSM | Select a worksheet in the Charts panel, pass `--sheet` on the CLI, or pass `sheet` to the MCP `describe_table` and `plot_table` tools. The first worksheet is the default. |
| JSON | A list of records with consistent field names is a straightforward input shape. |

For text files, the decoder tries UTF-8 and GB18030, with UTF-16 support for
files with a byte-order mark. A blank cell is treated as missing. Literal
labels such as `NA` are preserved when importing delimited files or workbooks.
Bar, box, violin and line charts draw such a label as a group of its own and say
so in a note. In the group column of a survival, dose-response or forest plot,
`NA` and `N/A` count as missing, again with a note. A column may itself be called
`Na` or `NA`. Text without any separator is one column when its rows do not split
into as many cells as the heading, as below `Body weight (g)`.
Numeric text is converted only if the nonempty values in the column can be
read consistently as numbers. A comma after a leading zero (`0,452`) is a decimal
comma, and it makes the other single commas of the table decimal as well. In a
file separated by semicolons or tabs a single comma is always read that way,
unless the table shows that its commas separate thousands: by numbers with
decimal points, by a number with two commas (`1,234,567`), by a column that has
`850` beside `1,234`, or by a column of three or more numbers that all end in
zero (`12,500`, `23,800`, `8,640`). Otherwise `12,500` is 12500. The reading notes name every column in which a comma was read, with an
example. Check them, because `12,500` can mean either. A column with values such as `12%` and `15%`
becomes `12` and `15`, in percentage units. Numeric infinities are treated as
missing. Inspect the column summary after import, especially for identifiers
that look numeric or group labels with mixed types.

Choose the measurement columns explicitly for reproducible results. The
application can infer columns from the table when a specification is
incomplete. A chart without a chosen Y shows the first few numeric columns and
names the others in a note. It reports unknown column names and the CLI prints the columns the
chart actually used. The table cap is 20 MiB, 200,000 rows and 200 columns.

A table that you open in the Charts panel starts as a bar chart, unless it is
plainly made for something else. It opens as a survival plot when it has a
follow-up time and a column that is recognisably an event of the same end point
(an ECOG, smoking or receptor status is none), as a forest plot when columns
named as limits enclose an estimate, and as a dose-response plot when there is a
response to four or more doses at a single time point. The server decides this
with the rules that match the columns of these charts, and a note names the
columns it took.

## Common specifications

| Chart | Columns and interpretation |
| --- | --- |
| Bar | X gives categories and Y gives a numeric measurement. Columns listed under Y can form multiple series, or a grouping column can split a single Y into series. A plotted bar is a mean. Rows with a value but no category or group are left out, and a note counts them. Merged cells cause this: write the name in every row. |
| Line | X can be numeric or text. Use one or more Y columns for wide data, or one Y column and a group column for long data. Each point is the mean within a series and X value. |
| Scatter | X and Y are numeric. Use an optional group column to color the points. The fit option computes a single linear regression over the selected rows. |
| Box / violin | Y is a numeric measurement and X supplies the categories. Each category shows a distribution. |
| Histogram | X is the numeric measurement to bin. A grouping column gives separate distributions. |
| Heat map | Numeric columns make up the matrix. Use a text column for row labels and `zscore` to standardize the values within each row. |
| Pie | X is the category. Sectors use sums of Y and require nonnegative totals. The caption says what was added up. |
| Survival | X is the follow-up time and Y the event column. A group column gives one curve per group. [Details](#survival-dose-response-and-forest-plots) |
| Dose-response | X is the dose and Y the response, one row per observation or replicate columns beside each other. A group column gives one curve per compound. |
| Forest | X names the study. Y holds three columns in this order: estimate, lower limit, upper limit. A group column makes subgroups. |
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

## Survival, dose-response and forest plots

These three kinds match the table to their columns when you leave the columns
out. Check the match in the inspector. Each one opens with published data from
the Charts page. [Data and commands](../examples/README.md#survival-dose-response-and-forest-plots)

生存曲线、剂量反应曲线和森林图会按列名猜测各列用途，请在右侧核对。

![数据图页面打开生存曲线示例，右侧为图表设置，底部为可展开和复制的图注](assets/charts-survival.png)

### Survival (`survival`)

| Setting | Effect |
| --- | --- |
| Event column | `1/0`, `1/2`, `true/false`, `yes/no`, `dead/alive`, `死亡/删失`, `已故/健在` and similar words are recognised. With 1 and 2, the larger value is the event. The coding is read from the whole table before any filter, and a note states it. A column named CNSR is read as CDISC defines it: 0 is the event, any other number is censored. Codes in the heading are followed, as in `Status (0=dead, 1=alive)`, `Status 1-alive 2-dead` or `生存状态（0死亡 1生存）`. `Alive`, `Relapse-free` and `未复发` ask the opposite question, so 1 or yes is then censored. A heading that leaves it open, such as `Alive status` with 0 and 1, and all other values have to be settled in `event_value`. |
| `event_value` | States which value means that the event happened. Use it when the coding is the other way round. |
| `at_risk` | The number at risk under the axis. On by default. |
| `stats` | Log-rank test, and the hazard ratio for two groups. On by default. |
| `error` | `ci95` draws the confidence band. `none` hides it. |
| `points` | Tick marks for censored observations. |

Curves are Kaplan–Meier estimates. Bands and the interval of the median use the
log-log transformation. The hazard ratio comes from a Cox model with Efron's
handling of ties and assumes proportional hazards. Curves that cross are a sign
that this assumption fails. It compares the second group with the first group in
the table, which is the reference. The median is the first time at which the
curve is at or below 50%, or the middle of the step when the curve is flat at
exactly 50%. A group in which nobody was still followed at the first event is
left out of the log-rank test, and a note names it. Rows without a time, an event status or a group are
left out, and the count is reported.

The caption and the notes name the time column, the event column and the value
that counts as the event. Further notes appear when:

- the time and the event belong to different end points, such as PFS with death
  or graft survival with death
- the rows outnumber the patients. A column with any name shows it when most rows
  with the same entry also have the same time and event. If the times differ, the
  column has to be called something like `case_id` or `患者编号`, and animals that
  are numbered from 1 in each group are left alone. Every row counts as one
  patient, so keep one row for each
- the event column is filled in for the events only. Write the censored rows in,
  or the survival shown is too low

When one time column is filled in only for
the events and another only for the censored rows (`days_to_death` and
`days_to_last_follow_up`), the two are combined and a note says so.

### Dose-response (`dose`)

The curve is `bottom + (top − bottom) / (1 + (EC50 / dose)^Hill)`, fitted by
least squares to every observation. The confidence interval of the EC50 is
computed on the log scale. A falling curve is labelled IC50.

- Enter doses in ordinary units. Log-transformed doses are refused, also when
  only the column name says so (`logM`, `log dose`, `对数浓度`). If the name
  mentions a logarithm but the numbers are clearly plain doses, they are fitted
  and a note says so.
- A zero dose is drawn to the left of a break in the axis and takes part in
  the fit.
- An EC50 is printed only when the tested doses cover at least 70% of the way
  between the fitted plateaus, its 95% interval is no wider than 100-fold, and
  an EC50 at or beyond either end of the doses fits significantly worse.
  Otherwise a note says why.
- Replicates may stand in columns beside each other (`CmpdA_1`, `CmpdA_2`,
  `CmpdB_1`, `CmpdB_2`). Columns with the same stem are fitted together. So are
  columns such as `复孔1`, `Rep 1` or `OD1`, `OD2`, `OD3`. Numbers that do not
  count up from 1 (`OD450`, `OD630`, or 24, 48 and 72 h) keep the columns apart,
  and so does a number behind a compound, a day or an enzyme
  (`Viability_drug1`, `Inhibition HDAC1`). Unnamed columns directly to the right
  of a named response are its replicates, as below a heading merged over three
  wells.
- A note names every other column whose entries were each tested at several doses,
  such as a time point (`24h`, `72h`), a serum level or a second cell line. Their
  rows share one curve, so filter the table or choose that column as the compound.
- A column counts as the number of a repeat only if its whole name says so and its
  entries are plain counts, letters or dates: `Replicate` with 1, 2, 3 or `Exp. No.`
  with `Exp 1`, `Exp 2`. For experiments, plates, batches, runs and dates a note
  says that their rows share one curve. `Experiment` with `24 h` and `72 h`, or
  `Cells per well`, is a condition like any other.
- Another note lists the numeric columns that were not used, apart from the dose in
  a second unit, the spread around a mean and numbers that only count the rows.
- Doses in different units are refused if a column gives the unit of each row, such
  as `nM` and `µM`. Convert them to one unit or filter the table. Follow-up times in
  days and months are refused in the same way.
- A label column that names a different compound at each dose, or a positive
  control beside a dose series, gives no curve. Labels such as low, mid and high
  are read as names of the dose, and a note says so.
- The EC50 is relative: halfway between the fitted plateaus. It differs from
  the dose that gives 50% of the control when the lower plateau is not zero.

### Forest (`forest`)

- Ratios such as RR, OR and HR belong on a log axis. Column names that look
  like ratios turn it on. Set `logx` yourself for anything else.
- An estimate outside its own limits stops the chart, since it usually means
  that columns were swapped.
- `fit` adds the DerSimonian–Laird random-effects estimate with Q, I² and τ².
  Standard errors are recovered from the limits, so rounded limits give
  slightly different weights from the original analysis. Pooling is off by
  default, because it only makes sense for studies of the same question.
- The confidence level is read from the names of the limits, such as
  `90% CI lower`, `CI90 low` or `5 %` and `95 %`, and is 95% if they do not say.
  The heading, the caption, the standard errors and the pooled interval all use it.
- Rows that sum up others are drawn but not pooled again, and a note names them.
  They are found by their name (`Total`, `Overall (I² = 45%)`, `RE Model`, `合计`)
  or, at the head or the end of the table or of a group, by their numbers, which
  are those of the other rows pooled. A row that is only close to that, or has a
  name such as `Overall survival`, is pooled with a note that asks you to check it.
- Another note names studies that occur in more than one row.
- Ratios are pooled on the log scale and differences on their own scale. The
  caption says which.
- A row whose estimate and limits are all 1 on a ratio scale, or all 0 on a
  difference scale, is drawn as a reference and left out of the pooled estimate.

All three are pictures at 300 DPI in PowerPoint. SVG and PDF keep the vectors.

## Print settings · 出版设置

Open **Charts → Print settings** on the right. Set width and height in
millimetres or apply a preset, then check the output at its intended size.
Long titles and dense tick labels may need more room. Leave a point-size
field empty to restore its automatic setting.

在「数据图」的「出版设置」里选择版式，或直接填写宽高（毫米）。展开「逐项调色」
可单独调整各系列的颜色，也能粘贴色号。清空色号即可恢复该项默认配色。黑白打印时，建议用「系列区分」给折线增加不同线型、
给柱图增加纹理或给散点图增加不同点形。设置会随图表工程保存。PNG 和 TIFF 的分辨率是单独的
导出选项，面板会显示预计像素尺寸。

| Starting point | Size (mm) | Axis label (pt) | Stroke (pt) | Marker (pt) |
| --- | --- | --- | --- | --- |
| Single column | 89 × 67 | 8 | 1.2 | 3 |
| Double column | 183 × 122 | 10 | 1.6 | 4.5 |
| Slides (16∶9) | 254 × 142.875 | 14 | 2.4 | 7 |

The spec uses inches for `width` and `height` (mm divided by 25.4).
PowerPoint fits the chart to a widescreen slide at this aspect ratio.
Use SVG or PDF for actual print dimensions. The resolution of PNG and
TIFF files is set separately at export. An image may have up to 80 megapixels and 16,000
pixels per side.

Try the bundled simulated dose response at single-column size from the repository root.

```bash
figwright plot examples/dose-response.csv -o single-column.svg --spec \
  '{"kind":"line","x":"concentration_uM","y":["response_percent"],"logx":true,"xlabel":"Concentration (µM)","ylabel":"Response (%)","width":3.503937,"height":2.637795,"font_size":8,"line_width":1.2,"marker_size":3,"grid":"y","colors":["#167564"]}'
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
- Bars and lines show SEM by default, as error bars or as a band around the mean. Use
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
- Chart SVG preserves text and vectors. PNG and TIFF take `--dpi`, and PDF preserves
  Matplotlib vector elements. A chart inserted into the diagram editor is a
  rendered snapshot. Keep the original table and settings to revise its data.
- Bar, line, scatter and pie export as PowerPoint chart objects. Group
  comparisons, some fits, and the full point overlays are available in the
  Matplotlib outputs. Other chart types are embedded as 300 DPI pictures.

[CLI examples](../examples/README.md#charts) · [Provider data flow for plot suggestions](providers.md#what-is-sent-and-when)
