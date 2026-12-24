# Figwright releases

## 0.4.0 · 2026-12-24

### Added

- Survival curves with a number-at-risk table, log-rank test and hazard ratio. Dose-response curves with a four-parameter fit and EC50 or IC50. Forest plots with weights, subgroups and random-effects pooling. Results are tested against published values, and three published data sets are included. [Columns and methods](docs/charts.md#survival-dose-response-and-forest-plots)
- Millimetre rulers with journal column guides, the printed size of the smallest lettering, and a view at printed size. Lettering below 5 pt and figures taller than a page are flagged.
- Fourteen backdrops for the workbench, seven dark and seven light, a switch for light, dark or system appearance, and a setting that turns transparency off.
- A search box on Ctrl/⌘ K for actions, templates, icons and styles in English or Chinese, and a list of keyboard shortcuts on `?`.
- A PRISMA form that checks the counts while you type and says which sum does not add up.
- Clinical tables open as they come: CDISC `CNSR` columns, the two time columns of GDC and TCGA tables, and replicate columns such as `Rep 1` or `复孔1`. A note says how each was read.
- Notes say what a chart left out or put together: rows below merged group cells, columns that were not shown, time points that share one curve, rows that outnumber the patients, and how commas, points and lone dashes in numbers were read. The caption of a survival plot names its time column, its event column and the event value.
- How a table was read is said beside its preview, and a button beside the caption opens all notes on a chart.
- Row filters for charts, in the app, with `--filter` and in the MCP tools. They are saved in the chart project. A column summary is shown in the app and with `--describe`.
- Controls for volcano labels and thresholds and for the number of histogram bins.
- TIFF export for charts, at the chosen DPI.
- Figures exported as SVG or PowerPoint keep the printed width set in the export window or with `--width-mm`.
- The offline mode adds a step after a named one, recolours or deletes objects by name, swaps the columns of a chart, and reads row filters from a chart request. After a chart request it says what was drawn and which words were not used.
- The canvas can be used from the keyboard: connect objects from the Layers tab and set the redraw region with numbers. Messages are announced to screen readers.
- Titles and notes above a table's header and footnotes below the table are recognised, left out and reported. The header row can also be set by hand.
- MCP tools open chart projects and describe the survival, dose-response and forest charts.
- Files can be dropped anywhere in the window. Unsaved drawings are kept in the browser and offered again after a crash or an accidental close.
- An [English README](README.en.md) of its own.

### Changed

- Redesigned workbench. The canvas fills the window, and the panels and toolbars float over it. Ctrl/⌘ \ hides the side panels. New logo, and one set of interface icons drawn for this project. The bundled Material and Swift-DocC icon files are gone.
- Chinese text is set in Kai in the interface, on the canvas, in charts and in every export. Latin text keeps its sans or serif face.
- Layers and connectors are listed by name. The properties panel shows the colours, text size and line width actually drawn, theme defaults included, and each colour has one button that opens the palette.
- Template previews show the actual figure in the current style.
- Survival, dose-response and forest charts say how they read the event column and which columns they matched by name. They stop with a message when the table is ambiguous.
- Chart captions name the statistical test in the caption's language and can be expanded and copied. Chart files are named after the title or the table.
- A chart placed on the canvas keeps its printed size and is drawn at print resolution.
- The interface starts in the browser's language.
- Large figures redraw only what changed, and charts reuse a table that was already read.

### Fixed

- In PNG and TIFF files, one Chinese character in a line replaced the font of the Latin words beside it and removed their bold.
- The PRISMA template kept only the numbers and lost the names of databases and exclusion reasons.
- Templates report what they leave out, cut or change, such as connections to an unknown id, unknown types and icons, and panels or steps beyond the limit. An unknown relation type used to become an activation arrow without a word.
- In the PRISMA template a single number for `identified` works, and `registers` is counted and drawn beside named databases. The offline mode reads databases by name, reasons for exclusion and the two kinds of exclusion from a sentence.
- When an action has several notes, all of them are shown. Each used to replace the one before.
- Decimal commas are recognised. `0,452` used to be read as 452. In text pasted from a spreadsheet, `1,234` stays 1234 unless another cell shows that the comma is the decimal sign.
- Date-times in Excel workbooks keep the time of day where the workbook shows it. Hourly readings used to become one point a day.
- One column of numbers such as `1,234` opens as one column. A printed minus sign and a lone dash among numbers are understood.
- The caption of a bar chart mentions SEM, SD or a confidence interval only if error bars are drawn.
- In the offline mode, bars that become a line over time keep one line per treatment. SD or SEM next to "error bars" is the kind of error bar, even if a column has that name.
- "Fold change above 2" in an offline volcano request is drawn as |log2FC| ≥ 1.
- Very small numbers, such as p = 1.6e-7, are no longer shown as 0 in the table preview and the column summary.
- Saving no longer reports an error when another program, such as a virus scanner, briefly holds a file of the project list.
- The Example button fills in the whole example request. It used to fill in a single character.
- Volcano plots report the rows they cannot place, such as those with p = 0.
- Step numbers in workflow figures are readable in every theme.
- Settings are saved even when another program is reading the file at that moment.
- On Windows, `figwright plot` ended in a traceback when its output went to a file or pipe and the caption held a character missing from the system code page, such as "²".

### Security

- Imported SVG files are cleaned with an XML parser instead of text patterns.
- Pictures that a provider returns as a link are fetched only over HTTPS and only from public addresses. Redirects are checked too.
- Moving a provider to another server address removes its saved key.
- Excel files that unpack to more than 150 MB are refused, and the DOCX limit counts the bytes actually unpacked.

## 0.3.0 · 2026-12-11

### Added

- Reopen a chart in the browser or CLI from a single `.fwchart.json` file with cleaned values, source, settings, theme and a CSV checksum. Try the [Mauna Loa example](examples/mauna-loa.fwchart.json).
- Set physical dimensions, point sizes, line weights, markers, gridlines, heat map colours and individual series colours. Use hatches, marker shapes and dashes for print. Native PowerPoint charts carry the supported settings.
- Compare the original with any of 16 themes, preview grayscale and three colour vision simulations, and export up to six starred themes as SVGs with a checksum manifest. The `proofs` CLI accepts editable figures and chart projects.
- Browse 16 illustration treatments for new images and regional edits. Check and copy the prompt before calling a provider.

### Changed

- The style picker previews a selection before applying it. Choosing a chart style resets the individual colour overrides. Use Cancel to keep them.
- Oversized category, group and heat map inputs now give explicit errors. [Chart limits](docs/charts.md#statistics-and-output)

### Fixed

- Native scatter plots retain points after the 4,000th in each series. Doughnut labels retain percentages when overriding their colours.
- Case-sensitive text labels survive CSV round trips. Negative pie totals trigger a diagnostic. Editing a chart by text preserves unspecified local presentation settings.
- Browser-renamed chart project downloads reopen as projects. SVG proof bundles omit comments and embedded source files.

## 0.2.0

The first [GitHub release](https://github.com/FelixJiashengFu/figwright/releases/tag/v0.2.0) introduced the responsive research workspace, grouped lines and project snapshots.
