# Plotting tables · 表格作图

Keep the source table, the plot specification and the version of Figwright to
reproduce a chart. The Charts panel, CLI and MCP share the plotting engine.

## Input and column types

| Input | Use |
| --- | --- |
| CSV / TSV | Use one header row. Quote fields that contain the delimiter. Figwright also accepts semicolon-delimited text and recognizes a pasted Markdown table. |
| XLSX / XLSM | Select a worksheet in the Charts panel or pass its name with `--sheet`. The first worksheet is the default. |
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

Use `--spec` for options that have no dedicated command-line flag. The following
example treats `gene`, `log2FC` and `adjusted_p` as your input headings.

```bash
figwright plot measurements.tsv -o volcano.svg --spec \
  '{"kind":"volcano","x":"log2FC","y":["adjusted_p"],"label":"gene","fc_threshold":1,"p_threshold":0.05,"top_labels":8,"width":6.4,"height":4.4}'
```

Here the fold-change threshold applies to the magnitude and the p threshold is
strict. Values outside `0 < p ≤ 1` cannot be drawn on this axis. The volcano plot
uses the probabilities you supply. Include their calculation or adjustment
method in the figure legend.

## Statistics and output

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
