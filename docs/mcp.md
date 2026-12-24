# Figwright MCP · 助手连接

An MCP client can start Figwright as a local tool server. Install the optional
`mcp` dependency from a source checkout and configure the client to start it.

```bash
python -m pip install -e ".[mcp]"
figwright mcp            # speaks MCP over stdio
```

Use the executable from the environment where you installed Figwright. The
desktop web server can run separately.

## Connecting it

**Claude Code** (and anything that reads the same config):

```bash
claude mcp add figwright -- figwright mcp
```

**Claude Desktop** — add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "figwright": {
      "command": "figwright",
      "args": ["mcp"],
      "env": { "FIGWRIGHT_OUTPUT_DIR": "~/Desktop/Figures" }
    }
  }
}
```

**Codex CLI** — in `~/.codex/config.toml`:

```toml
[mcp_servers.figwright]
command = "figwright"
args = ["mcp"]
```

If `figwright` is inside a virtual environment, give the full path to it
(`/path/to/.venv/bin/figwright`, or `.venv\Scripts\figwright.exe` on Windows).

## The tools

| Tool | What it does |
| --- | --- |
| `list_capabilities` | Themes, figure kinds, chart kinds, formats, journal widths, which model is configured. Worth calling first. |
| `generate_figure` | Description → editable figure. `kind="auto"` lets Figwright choose. |
| `refine_figure` | An instruction applied to a saved figure; writes a new file and leaves the original alone. |
| `build_template` | Structured content → figure, with no model involved. |
| `describe_template` | A worked example of the content one template expects. |
| `export_figure` | PPTX (editable shapes), SVG, PNG, TIFF, JPEG, WebP, PDF, at a dpi or a journal column width. |
| `plot_table` | CSV/TSV/XLSX/JSON → chart, with error bars, group comparison and significance brackets. Survival, dose-response and forest plots also return their estimates under `analysis`. |
| `describe_table` | The columns of a table, their types and example values. |
| `vectorize_image` | Bitmap → editable vector shapes. |
| `enhance_image` | Clean up a photo, gel scan or screenshot; set its print size. |
| `lint_figure` | Report overlaps, clipped text and crossing connectors, and optionally fix them. |

Tools producing files write them into `FIGWRIGHT_OUTPUT_DIR`, which defaults to
`~/Figwright`. Their reports include the saved path. Diagram generation and
some other tools return a small visual preview. Capability and table-description
calls return JSON without writing files. A same-name result is given a new name
when its timestamp collides with an existing output.

## File access

The tools read regular files in your home directory, the client's working
directory or the configured output directory. Relative paths are evaluated from
the working directory. Dot-prefixed names and symbolic links are refused. Each
input is capped at 40 MiB. Individual features can impose a lower limit, such
as the 20 MiB table limit. Output names are reduced to letters, digits, CJK,
dots, dashes and underscores. The tools expose figure operations and have no
command-execution tool.

Figwright's provider settings are independent of the model that operates the
MCP client. The default offline demo uses rule-based drawing, and
`list_capabilities` reports `"offline_demo": true`. For provider-assisted
actions, see the data flow for each model role. [Provider setup](providers.md)
