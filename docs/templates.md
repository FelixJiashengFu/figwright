# Template inputs · 模板输入

A template lays out structured JSON on the machine running Figwright. Using the
same content and theme reproduces the geometry. Generated files may include
operation timestamps, and text rendering can depend on available fonts.

```bash
figwright template flowchart my-content.json -o figure.pptx
```

In the app, choose a template from the **Draw** panel. In MCP, ask
`describe_template` about common fields and pass your content to
`build_template`. The [examples folder](../examples/README.md) contains
testable templates in both languages.

Rules that hold for every kind:

- Unknown keys are ignored, so you can keep your own fields alongside.
- Text is wrapped and the boxes are sized to fit; you do not set coordinates.
- `title` is optional; leave it out and no title band is drawn. Only a poster
  always has one, and it then reads "Untitled poster".
- Whatever a builder leaves out, cuts or changes is reported: connections to an
  id that does not exist, unknown types, kinds and icons, entries without text,
  and anything over the limits below. The figure is still drawn. The CLI prints
  each report as `check: …`, MCP returns it under `notes`, and the app shows it
  in the line above the bar at the bottom. A report names up to three of the
  things it is about and counts the others.

| `kind` | What it holds | Longest text, in characters |
| --- | --- | --- |
| `flowchart` | any number of nodes | title 160, node 240, edge label 60 |
| `workflow` | 12 steps | title 160, step 80, detail 160 |
| `pathway` | any number of entities | title 160, name 80, relation label 40 |
| `abstract` | 4 panels with 4 bullets each | title 200, heading 60, bullet 110, takeaway 260 |
| `poster` | any number of sections | title 240, heading 80, body 2,400, caption 200, authors and affiliations 300 each, contact 200 |
| `prisma` | 60 names in each box | title 160, name 200 |

---

## flowchart

```json
{
  "title": "",
  "direction": "TB",
  "nodes": [
    { "id": "n1", "text": "Start", "kind": "start" },
    { "id": "n2", "text": "Collect samples", "kind": "process" },
    { "id": "n3", "text": "Extract RNA", "kind": "process" },
    { "id": "n4", "text": "QC passed?", "kind": "decision" },
    { "id": "n5", "text": "Library prep and sequencing", "kind": "process" },
    { "id": "n6", "text": "End", "kind": "end" }
  ],
  "edges": [
    { "from": "n1", "to": "n2" },
    { "from": "n2", "to": "n3" },
    { "from": "n3", "to": "n4" },
    { "from": "n4", "to": "n5", "label": "Yes" },
    { "from": "n4", "to": "n3", "label": "No" },
    { "from": "n5", "to": "n6" }
  ]
}
```

- `direction`: `TB` (top to bottom, the default) or `LR` (left to right).
- `kind`: `start`, `end`, `process`, `subprocess`, `decision`, `io`, `data`,
  `note`. Common words are accepted too (`step`, `action`, `task`, `condition`,
  `branch`, `input`, `output`, `database`, `begin`, `stop`, …). A `decision` is
  drawn as a diamond and should read as a question; its outgoing edges want
  labels. An unknown kind is drawn as a process box and reported.
- `from` and `to` are ids of nodes. A node without an id goes by its place in the
  list, `n1`, `n2`, …, unless another node has that id. An edge to an id that no
  node has is left out and reported, and so is an edge from a node to itself. From
  one node to another only the first edge is drawn; a further one is reported when
  its label or its line (`"dash": true`) is different.
- An edge back to an earlier node is routed around the column, so loops
  ("no, do it again") are fine.

## workflow

An experimental procedure as a numbered band of steps.

```json
{
  "title": "",
  "steps": [
    { "title": "Mouse model", "detail": "High-fat diet, 12 weeks", "icon": "mouse" },
    { "title": "Treatment", "detail": "Daily gavage, 4 weeks", "icon": "syringe" },
    { "title": "Tissue collection", "detail": "Liver and serum", "icon": "scissors" },
    { "title": "scRNA-seq", "detail": "10x Genomics", "icon": "dna" },
    { "title": "Analysis", "detail": "Clustering, DE genes", "icon": "chart" }
  ]
}
```

- Only the first 12 steps are drawn. The others are reported.
- `detail` is optional and set in a smaller size under the title.
- `icon` is optional; the name comes from `GET /api/icons` (or
  `figwright.icons.icon_catalog()`). Leave it out and Figwright picks one from
  the words. It does the same for an unknown name, and reports which icon it
  took instead.

## pathway

A signalling pathway: who acts on whom, and how.

```json
{
  "title": "MAPK signalling",
  "entities": [
    { "id": "egf",  "name": "EGF",  "type": "ligand" },
    { "id": "egfr", "name": "EGFR", "type": "receptor" },
    { "id": "ras",  "name": "RAS",  "type": "kinase" },
    { "id": "erk",  "name": "ERK",  "type": "kinase" },
    { "id": "myc",  "name": "MYC",  "type": "tf" },
    { "id": "prolif", "name": "Proliferation", "type": "process" },
    { "id": "drug", "name": "MEK inhibitor", "type": "drug" }
  ],
  "relations": [
    { "from": "egf", "to": "egfr", "type": "bind" },
    { "from": "egfr", "to": "ras", "type": "activate" },
    { "from": "ras", "to": "erk", "type": "activate" },
    { "from": "erk", "to": "myc", "type": "phosphorylate" },
    { "from": "myc", "to": "prolif", "type": "activate" },
    { "from": "drug", "to": "erk", "type": "inhibit" }
  ]
}
```

- `type` on an entity decides the shape and the band it sits in: `ligand`,
  `receptor`, `protein`, `kinase`, `tf` (transcription factor), `gene`, `rna`,
  `complex`, `molecule`, `drug`, `process`. Many synonyms are accepted
  (`cytokine`, `growth factor`, `gpcr`, `transporter`, `enzyme`, `phosphatase`,
  `metabolite`, `lipid`, `ion`, `mrna`, `mirna`, `antibody`, `inhibitor`,
  `phenotype`, `outcome`, …). Ligands and drugs sit on top, receptors in the
  membrane, genes and transcription factors in the nucleus band, processes at the
  bottom, the others in the cytoplasm. A drug with a single target stands beside
  that target when there is room. An entity without a type is drawn as a protein.
  So is one with an unknown type, and that is reported.
- `location` (or `compartment`) on an entity overrides that: `extracellular`,
  `membrane`, `cytoplasm`, `nucleus`, `outcome`. Mitochondria and the ER count as
  cytoplasm. An unknown location is reported, and the usual one for the type is
  used.
- `from` and `to` on a relation are ids or names of entities. If several entities
  have the same id or name, the relation goes to the last of them, and that is
  reported. A relation to an entity that is not listed is left out and reported, and
  so is a relation of an entity to itself. From one entity to another only the first
  relation is drawn; a further one with a different type or label is reported. Two
  words for the same type, such as `activate` and `phosphorylate`, are no
  difference.
- `type` on a relation decides the arrow head: `activate` (arrow), `inhibit`
  (bar), `bind` (plain line), `translocate` (dashed arrow), `indirect` (dashed),
  `indirect_inhibit` (dashed bar). Synonyms again work: `phosphorylate`,
  `transcribe`, `translate`, `secrete`, `recruit`, `degrade`, `upregulate`,
  `downregulate`, `->`, `-|`, `+`, `-`. A relation without a type is drawn as an
  activation arrow. So is one with an unknown type, and that is reported: correct
  the type, or the figure claims an activation you did not write.

## abstract

A graphical abstract: problem, approach, finding, takeaway.

```json
{
  "title": "A 30-minute paper strip detects resistant bacteria",
  "panels": [
    { "heading": "Problem",  "icon": "bacterium", "bullets": ["Resistant infections are rising", "Culture takes 2 to 3 days"] },
    { "heading": "Approach", "icon": "scissors",  "bullets": ["CRISPR-based paper strip", "No instrument, 30-minute readout"] },
    { "heading": "Finding",  "icon": "chart",     "bullets": ["120 clinical samples", "Close agreement with culture"] }
  ],
  "takeaway": "Strip testing is suitable for point-of-care screening."
}
```

- Use two to four panels with up to four bullets each. Panels after the fourth
  and bullets after the fourth are left out and reported.
- `icon` works as in a workflow.
- `takeaway` is the sentence across the bottom. Optional.

## poster

A conference poster, laid out in A-series portrait proportions (print it at any
A size; A0 is 841 mm wide).

```json
{
  "title": "Gut microbiome diversity and sleep quality",
  "authors": "First Author, Second Author",
  "affiliations": "Department, University",
  "columns": 3,
  "sections": [
    { "heading": "Background", "body": "• Sleep disorders are increasingly common\n• The gut-brain axis may regulate sleep" },
    { "heading": "Methods", "body": "• 200 adult volunteers\n• Stool 16S rRNA sequencing", "figure": "Study design" },
    { "heading": "Results", "body": "• Lower diversity in the poor-sleep group", "figure": "Diversity comparison" },
    { "heading": "Conclusions", "body": "• Diversity may be a marker of sleep quality" }
  ]
}
```

- `columns`: 1 to 4. Left out or 0, a poster with up to four sections gets two
  columns and a longer one three. Anything else is reported and treated the same
  way.
- `figure` reserves a placeholder box with that caption, for you to drop a real
  figure into afterwards in the editor. A picture can also be given as
  `{ "href": "data:image/png;base64,…", "caption": "…" }`. A list of captions or
  pictures draws them one below the other. A link to a picture is not downloaded:
  the box stays empty, and that is reported.
- `contact` adds a line along the bottom; `authors` and `affiliations` go under
  the title. All three are optional.
- Sections are poured into the columns in order, and the body font size is
  chosen (21 down to 14 px on a page 1,000 px wide) so that everything fits on
  one sheet. If it still does not fit, the page becomes taller than A-series
  paper, and the report says by how much.

## prisma

A PRISMA 2020 flow diagram. Enter the counts you have. The builder calculates
derived totals and draws the applicable boxes. In the workbench the template
opens a form that checks the counts as you type. [PRISMA 2020 diagrams](https://www.prisma-statement.org/prisma-2020-flow-diagram)

```json
{
  "identified": [
    { "name": "PubMed", "n": 820 },
    { "name": "Embase", "n": 640 },
    { "name": "Cochrane", "n": 95 }
  ],
  "duplicates": 410,
  "automation": 0,
  "other_removed": 0,
  "screened": 1145,
  "excluded": 980,
  "sought": 165,
  "not_retrieved": 5,
  "assessed": 160,
  "excluded_reports": [
    { "reason": "Wrong study design", "n": 70 },
    { "reason": "Wrong outcome", "n": 48 },
    { "reason": "Incomplete data", "n": 12 }
  ],
  "included_studies": 30,
  "included_reports": 30
}
```

- `identified` may also be a single number when you do not want it split by
  database: `"identified": 1555` is the total. `excluded_reports` takes a single
  number in the same way.
- `registers` adds trial registers, as one number, as a name, or as a list like
  `identified`. They get their own lines in the first box and count in the sum.
  Next to a list in `identified` they are added to it.
- `databases` is one number for all databases together, for when you have no
  names: `"databases": 1535, "registers": 20`.
- Next to a single number in `identified`, `databases` and `registers` are parts of
  that total. When one of them is a number and the other is missing, the missing
  one is calculated: with `"identified": 1555, "registers": 20` the box shows 1,535
  and 20.
- The builder also calculates the records screened, the reports sought and assessed,
  and the studies included when you leave them out, each from the box before it. For
  the reports sought it needs the records excluded, and for the studies included the
  reports excluded. Removed records and reports not retrieved count as 0 in this
  when you do not give them. Any other count you leave out shows `?`.
- If you give fewer studies than there are reports left, the reports of included
  studies are drawn too, because several reports can describe one study. If you give
  only the reports of included studies, the studies show `?`.
- A name may stand without a number and then shows `?`. The sum is open in that
  case, so give the total too: as `identified_total` or `excluded_reports_total`
  next to a list. The box then shows the total above the names.
- The numbers are checked against each other: a sum that does not add up is
  reported as `check: …` and the figure is still drawn, because your numbers are
  not Figwright's to change. Only an entry that cannot be used at all, such as a
  negative count or a count without a name in a list, stops with a message.
- `lang`: `en` or `zh` sets the language of the boxes. Left out, it follows the
  title and the names.

---

## Offline parsing instead of JSON

If you would rather write a sentence than JSON, `figwright generate` will parse
one into the same content shape without a model:

```bash
figwright generate "采样、提取、质检，如果合格则测序，否则重新提取" --kind flowchart -o fig.svg
figwright generate "identified 1555, 410 duplicates, 1145 screened, 980 excluded, 160 assessed, 30 included" --kind prisma -o prisma.svg
```

Offline rules recognize arrows (`A -> B`), numbered or bulleted steps,
`if … then …` / `如果……则……`, and `n = …` counts. The figure's record describes
how the result was generated. Use template JSON for precise relationships,
explicit labels, and reproducible counts.
