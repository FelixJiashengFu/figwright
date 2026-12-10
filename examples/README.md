# Examples

Content files you can run straight away, in English and Chinese
(`*.zh.json`). Nothing here needs a model.

## Templates

```bash
figwright template flowchart examples/flowchart.json -o flowchart.svg
figwright template workflow  examples/workflow.zh.json -o 实验流程.pptx
figwright template pathway   examples/pathway.json  -o pathway.pptx --theme okabe
figwright template abstract  examples/abstract.json -o abstract.png --width-mm 183 --dpi 600
figwright template poster    examples/poster.json   -o poster.pdf
figwright template prisma    examples/prisma.json   -o prisma.svg
```

The shape each file follows is documented in [../docs/templates.md](../docs/templates.md).

## Charts

`tumour-volume.csv` is simulated data for three groups of eight animals. It
illustrates group comparisons and significance annotations.

```bash
# box plot, group comparison, significance brackets, and a methods sentence
figwright plot examples/tumour-volume.csv -o tumour.png --kind box --stats --dpi 600

# the same data as a native, editable PowerPoint chart
# (name the column, or it charts every numeric one it finds, body weight included)
figwright plot examples/tumour-volume.csv -o tumour.pptx --kind bar --y tumour_volume_mm3 --error sem

# non-parametric instead, when the data do not look normal
figwright plot examples/tumour-volume.csv -o tumour.svg --kind violin --stats --test nonparametric
```

`dose-response.csv` is a simulated six-point dose series in triplicate for a
log x axis and a linear fit in the displayed axis coordinates.

```bash
figwright plot examples/dose-response.csv -o dose.svg \
  --kind scatter --x concentration_uM --y response_percent --logx --fit
```

### Mauna Loa monthly atmospheric CO₂

The Data tab's **Sample data** button and the template gallery load 34 observed
monthly means from January 2024 through October 2026, grouped by calendar year.
The three columns are the source year and month and the original `average`
column renamed to `co2_ppm`. The values are expressed in parts per million and
retain the source precision. October is the last available month in this
snapshot. Two months are absent from the 2026 curve.

```bash
figwright plot src/figwright/data/mauna-loa-co2-2024-2026.csv -o mauna-loa-co2.svg \
  --kind line --x month --y co2_ppm --group year --error none --palette okabe \
  --title "Monthly atmospheric CO₂ at Mauna Loa" --xlabel "Month" --ylabel "CO₂ (ppm)"
```

NOAA Global Monitoring Laboratory makes these data freely available and asks
users to credit the data providers. Its reference is Xin Lan (NOAA GML) and
Ralph Keeling (Scripps Institution of Oceanography), *Trends in Atmospheric
Carbon Dioxide: Mauna Loa*. NOAA notes that the values can change after quality
control. [Source CSV](https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv)
· [Methods and data-use citation](https://gml.noaa.gov/ccgg/trends/data.html)

The upstream file was created on 2026-11-19, downloaded on 2026-12-10, and had
SHA-256 `163cadae3baa6dec7d3ae066108b50d1018a78447b1b6fc2b6e3936465549d16`.
The bundled snapshot has SHA-256
`33f59d4f1402fbc346ee86f44c60adf47abd859d80b8f2ccfad840d9ed5054ad`.
[Bundled data](../src/figwright/data/mauna-loa-co2-2024-2026.csv)

## Describing a figure in words, with no model connected

```bash
figwright generate "采样、提取 RNA、质检，如果合格则建库测序，否则重新提取" --kind flowchart -o qc.svg
figwright generate "EGF -> EGFR -> RAS -> RAF -> MEK -> ERK -> proliferation; MEK inhibitor -| MEK" --kind pathway -o mapk.svg
figwright generate "identified 1555, 410 duplicates removed, 1145 screened, 980 excluded, 165 sought, 160 assessed, 30 included" --kind prisma -o prisma.svg
```

Each of those says `offline demo: built with text rules, no AI model was used`
and records it on the figure, so the provenance stays honest.
