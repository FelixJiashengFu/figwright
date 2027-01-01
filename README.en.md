<div align="center">
  <img src="src/figwright/web/logo.svg" width="76" height="76" alt="">
  <h1>Figwright</h1>
  <p><strong>Draw research figures and statistical charts on your own computer, laid out at journal column width, and export PowerPoint and SVG you can still edit.</strong></p>
  <p><a href="README.md">中文</a>　·　<a href="#install">Install</a>　·　<a href="#first-chart">First chart</a>　·　<a href="https://github.com/FelixJiashengFu/figwright/releases/tag/v0.4.0">Download v0.4.0</a></p>

<p align="center"><a href="https://github.com/FelixJiashengFu/figwright#start-of-content" title="Open the repository and select Star at the top right"><img src=".github/star.svg" width="192" height="36" alt="Star on GitHub · figwright"></a></p>

[![Release v0.4.0](https://img.shields.io/badge/Release-v0.4.0-2f6fb7)](https://github.com/FelixJiashengFu/figwright/releases/tag/v0.4.0) [![Tests](https://github.com/FelixJiashengFu/figwright/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/FelixJiashengFu/figwright/actions/workflows/ci.yml) [![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](https://www.python.org/downloads/) [![MIT License](https://img.shields.io/badge/License-MIT-2f855a)](LICENSE)

</div>

![The Figwright workbench in English: an experimental workflow on the canvas with millimetre rulers, templates on the left and the properties of the selected text on the right](docs/assets/workshop-english.png)

**What it does**

- **Diagrams.** Flowcharts, signalling pathways, graphical abstracts, PRISMA flow diagrams and posters. Start from a template or describe the figure in a sentence, then drag things into place.
- **Charts.** Open a CSV or Excel file and pick the columns. Twelve chart types, including survival curves, dose-response curves and forest plots, with the tests and a caption that states what was calculated.
- **Files a journal accepts.** Choose a single or double column. Lettering that would print too small turns red. Export PPTX, SVG, PDF, TIFF or PNG.

Drawing, statistics and export all run locally, with no account and no API key. If you want a model to draft figures or illustrations, connect your own in Settings.

[Checked against published results](#published-data) · [Printed size](#print-size) · [Workbench](#workbench) · [Export formats](#formats) · [Statistics](#statistics) · [Models and privacy](#models) · [Development](#development)

<a id="install"></a>

## Install

You need **Python 3.10 or later**. Run the commands for your system in a new folder. Only the installation needs a network connection.

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install "https://github.com/FelixJiashengFu/figwright/releases/download/v0.4.0/figwright-0.4.0-py3-none-any.whl"
.venv/bin/figwright doctor
.venv/bin/figwright
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "https://github.com/FelixJiashengFu/figwright/releases/download/v0.4.0/figwright-0.4.0-py3-none-any.whl"
.\.venv\Scripts\figwright.exe doctor
.\.venv\Scripts\figwright.exe
```

The workbench opens in your browser. If it does not, open the address shown in the terminal. Keep the terminal running, and press `Ctrl+C` to stop. Next time, run only the last line.

The release page also has the source package, a sample chart project and SHA-256 checksums. To run from source, clone the repository and use `start.command` on macOS and Linux or `start.bat` on Windows.

<a id="first-chart"></a>

## Your first chart

1. Open **Charts** and choose one of the samples, such as **Survival curves**. Each uses published measurements and names its source.
2. Under **Chart settings → Print settings**, choose the single column (89 mm) or double column (183 mm) preset.
3. Open **Styles → Compare** to try another style next to the original, with grayscale and colour vision previews.
4. Choose **PPTX**, **SVG**, **PDF**, **PNG** or **TIFF** at the top. To continue later, choose **Save chart** below the table.

Then open your own table and pick the columns again.

> [!IMPORTANT]
> A chart project (`.fwchart.json`) holds the full cleaned table, including rows and columns you did not plot, and the source note. Check it before you share it.

[Chart projects](docs/chart-projects.md) · [Chart options](docs/charts.md) · [Examples and data sources](examples/README.md)

<a id="published-data"></a>

## Checked against published results

The three charts below come from built-in commands and published data. Their statistics match the original papers or widely used R packages, and [automated tests](tests/test_biostats.py) keep it that way.

| Survival | Dose-response | Forest plot |
| --- | --- | --- |
| ![Remission curves for 6-MP and placebo with a number-at-risk table](docs/assets/chart-survival.png) | ![Four-parameter curve for ferulic acid and ryegrass root length, with the IC50 marked](docs/assets/chart-dose.png) | ![Forest plot of 13 BCG vaccine trials with a random-effects estimate](docs/assets/chart-forest.png) |
| Kaplan–Meier curves, censoring marks, number at risk, log-rank test and hazard ratio. Data: [Freireich et al., 1963](https://doi.org/10.1182/blood.V21.6.699.699) | Four-parameter fit with EC50 or IC50 and its 95% CI. Data: [Inderjit et al., 2002](https://doi.org/10.1034/j.1399-3054.2002.1140312.x) | Estimates, intervals and weights, with optional random-effects pooling and heterogeneity. Data: [Colditz et al., 1994](https://doi.org/10.1001/jama.1994.03510330076038) |

[Required columns and methods](docs/charts.md#survival-dose-response-and-forest-plots)

<a id="print-size"></a>

## Draw at printed size

![A graphical abstract at single-column width, with a warning that its smallest lettering prints at 3.2 pt](docs/assets/print-size.png)

A figure can look fine on screen and still be unreadable at one column. Choose the printed width under the canvas. The rulers then show millimetres, and the bar shows the smallest lettering in points. Below 5 pt it turns red, and a click selects that text. The ruler button shows the figure at about its printed size. Figures taller than 247 mm are flagged too. 5 pt is a common minimum, so check your journal's own rules.

<a id="workbench"></a>

## The workbench

| You want to | Start here | Keep |
| --- | --- | --- |
| Draw a flowchart, pathway or graphical abstract | **Draw → Start → Templates**, then double-click text to change it | The SVG with the figure embedded, or the figure JSON |
| Make a chart from CSV or Excel | **Charts → Open a table** | The chart project and the original table |
| Fill in a PRISMA 2020 diagram | **Draw → Start → Templates → PRISMA 2020 flow diagram** | The figure JSON and your counts |
| Prepare an illustration or redraw part of a picture | **Draw → Illustrate** or **Image lab → Redraw** | The original picture, the prompt and the result |

<table>
  <tr>
    <td width="58%"><img alt="The PRISMA form points out that the number of screened records does not add up" src="docs/assets/prisma-form.png"></td>
    <td><img alt="The command palette searches actions, templates, icons and styles" src="docs/assets/command-palette.png"></td>
  </tr>
  <tr>
    <td>The PRISMA form checks your counts as you type and shows the sum that does not add up.</td>
    <td>Press <kbd>Ctrl</kbd>/<kbd>⌘</kbd> <kbd>K</kbd> to search actions, templates, icons and styles in English or Chinese.</td>
  </tr>
</table>

Panels float over the canvas. Press <kbd>Ctrl</kbd>/<kbd>⌘</kbd> <kbd>\</kbd> to hide the side panels, and `?` to list the keyboard shortcuts. **Appearance** at the top right has fourteen backdrops, seven dark and seven light, and a setting that turns transparency off. The design follows the author's [Particle/Dance](https://github.com/FelixJiashengFu/particle-rust-dance-).

Drop a table, figure, picture or document anywhere in the window to open it on the right page. An unsaved drawing is kept in the browser and offered again after a crash or an accidental close.

Sixteen [figure styles](docs/assets/figure-styles.png) apply to diagrams and charts alike, and up to six can be exported together as SVG proofs. [Sixteen illustration treatments](docs/illustrations.md) help you write a prompt. Generating the picture needs an image provider.

<a id="formats"></a>

## Export formats

| Format | What stays editable |
| --- | --- |
| PPTX | Diagrams become native shapes, text and connectors. Bar, line, scatter and pie charts become native charts. Other chart types are pictures. |
| SVG | Vector shapes and text. A figure exported from the canvas can be opened in Figwright again. |
| PDF | Charts are vector. The canvas exports a bitmap PDF, and **Print a vector PDF** in the export dialog keeps vectors. |
| PNG, TIFF, JPEG, WebP | Bitmaps at the printed width and resolution you choose. |
| HTML | One page to send to somebody, with SVG and PNG downloads. |
| Chart project, figure JSON | Everything needed to continue in Figwright. |

Chinese text is set in Kai and Latin text in a sans or serif face, depending on the style. The fonts actually used depend on what is installed.

<a id="statistics"></a>

## Statistics

| Chart or option | Calculation |
| --- | --- |
| Error bars | Sample SD, SEM, or a two-sided 95% t interval of the mean |
| Two groups | Welch t test, or Mann–Whitney U |
| More groups | One-way ANOVA with Tukey HSD, or Kruskal–Wallis with Holm-corrected pairwise Mann–Whitney U |
| Survival | Kaplan–Meier with log-log 95% bands, log-rank test, and a Cox hazard ratio for two groups (Efron ties) |
| Dose-response | Four-parameter logistic least squares on all observations, with the interval calculated on log dose |
| Forest plot | DerSimonian–Laird random effects with Q, I² and τ² |

The tests assume independent samples. For paired, repeated or multifactor designs, use a tool that models them. [All options and limits](docs/charts.md)

<a id="models"></a>

## Models, privacy and MCP

By default the text role uses offline rules and nothing leaves your computer. If you connect a provider in **Settings**, the text, sketches or pictures of that request go to the service you chose. Keys are read from the environment or stored in `~/.figwright/config.json`, and the interface shows only a masked hint. [What is sent, and when](docs/providers.md#what-is-sent-and-when)

Figwright can also run as an MCP server for Claude, Codex and other clients. Install it from source with `python -m pip install -e ".[mcp]"` and start `figwright mcp`. [Client setup and file access](docs/mcp.md)

<a id="command-line"></a>

## Command line

```bash
figwright template workflow examples/workflow.json -o workflow.svg --theme journal
figwright export workflow.svg -o workflow.tif --width-mm 89 --dpi 600
figwright plot mauna-loa.fwchart.json -o co2.pptx
figwright proofs mauna-loa.fwchart.json --themes proof aurora atlas -o co2-styles.zip
```

Every command has `--help`. [More examples](examples/README.md)

<a id="development"></a>

## Development

```bash
python -m pip install -e ".[dev]"
figwright doctor
python -m pytest
```

Every change is [tested](https://github.com/FelixJiashengFu/figwright/actions/workflows/ci.yml) on Linux, macOS and Windows with Python 3.10 and 3.13. Install Node.js as well, so that the tests can compare the browser's renderer with the Python one. The [Chinese README](README.md#development) has a map of the source code, and [CHANGELOG](CHANGELOG.md) lists what changed.

## License

Figwright is available under the [MIT License](LICENSE). Interface icons are drawn for this project. Some colour and type tokens are adapted from Swift-DocC-Render under Apache-2.0 with the Runtime Library Exception. [Third-party notices](src/figwright/web/vendor/README.md) · [Data sources](examples/README.md)

[Report a problem](https://github.com/FelixJiashengFu/figwright/issues) · [All releases](https://github.com/FelixJiashengFu/figwright/releases)
