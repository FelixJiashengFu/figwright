# Figwright releases

## Unreleased

### Added

- Survival curves with a number-at-risk table, log-rank test and hazard ratio. Dose-response curves with a four-parameter fit and EC50 or IC50. Forest plots with weights, subgroups and random-effects pooling. Results are tested against published values, and three published data sets are included. [Columns and methods](docs/charts.md#survival-dose-response-and-forest-plots)
- Millimetre rulers with journal column guides, the printed size of the smallest lettering, and a view at printed size. Lettering below 5 pt and figures taller than a page are flagged.
- A command palette on Ctrl/⌘ K for actions, templates, icons and styles, and a list of keyboard shortcuts on `?`.
- A PRISMA form that checks the counts while you type and says which sum does not add up.
- Files can be dropped anywhere in the window. Unsaved drawings are kept in the browser and offered again after a crash or an accidental close.
- A switch for light, dark or system appearance. Template previews show the actual figure.

### Changed

- Redesigned workbench with one set of interface icons drawn for this project. The bundled Material and Swift-DocC icon files are gone.
- Layers and connectors are listed by name. The properties panel shows the colours, text size and line width actually drawn, theme defaults included.

### Fixed

- The PRISMA template kept only the numbers and lost the names of databases and exclusion reasons.
- On Windows, `figwright plot` ended in a traceback when its output went to a file or pipe and the caption held a character missing from the system code page, such as "²".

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
