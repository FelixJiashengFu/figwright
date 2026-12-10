# Model providers · 模型配置

The local application connects directly to the provider and endpoint you
configure. The default offline demo uses rules and procedural shapes. The
selection and the credentials come from your settings or environment.

Choose each role separately in **Settings**.

| Role | What it does | Needs |
| --- | --- | --- |
| `text` | Generates or edits a scene and suggests a plot specification | A chat model that follows instructions to return JSON |
| `vision` | Reads a sketch, a photo of a whiteboard, or a reference figure | A model that accepts images |
| `image` | Draws an illustration as a bitmap (the one place a figure is not vector) | An image model |

Inspect the catalogue and configure a role from the command line.

```bash
figwright config providers              # what can be connected
figwright config set-key anthropic      # the key is read from the prompt or a pipe, never from the command line
figwright config role text anthropic claude-opus-5-5
figwright config role vision anthropic claude-opus-5-5
figwright config show                   # keys are shown masked
```

`claude-opus-5-5` is a documented Claude API ID and the built-in default for the
Anthropic preset. Use the model picker or your provider's catalogue for the IDs
available to your account. An unset `vision` role uses the `text` selection,
which must accept image input for model-based sketch processing. `image` has a
separate selection. [Claude model catalogue](https://platform.claude.com/docs/en/about-claude/models/overview)

Saved keys live in `~/.figwright/config.json`, with mode `0600` on platforms
that enforce those permissions. When there is no saved key, Figwright reads
the provider's environment variable. `figwright config clear-key PROVIDER`
removes the saved value. The matching environment key remains effective until
you remove it from the environment.

For one process or an MCP connection, use `FIGWRIGHT_TEXT_PROVIDER` and
`FIGWRIGHT_TEXT_MODEL`, or the corresponding `VISION` and `IMAGE` variables.
These role overrides are read from the environment when the process runs.
Use `FIGWRIGHT_HOME` to choose a different settings directory. The example
environment file lists supported key variable names and how to load a copy.
[.env.example](../.env.example)

## What can be connected

| Provider | Roles | Environment variable | Notes |
| --- | --- | --- | --- |
| `mock` | text, vision, image | — | Offline demo. No key, no network, no model: text rules and placeholder shapes. This is what you get before you connect anything. |
| `anthropic` | text, vision | `ANTHROPIC_API_KEY` | Native API, streaming |
| `openai` | text, vision, image | `OPENAI_API_KEY` | |
| `gemini` | text, vision, image | `GEMINI_API_KEY` | Native API |
| `deepseek` | text | `DEEPSEEK_API_KEY` | |
| `dashscope` | text, vision | `DASHSCOPE_API_KEY` | Alibaba, Qwen |
| `moonshot` | text, vision | `MOONSHOT_API_KEY` | Kimi |
| `zhipu` | text, vision, image | `ZHIPU_API_KEY` | GLM |
| `siliconflow` | text, vision, image | `SILICONFLOW_API_KEY` | |
| `tokenhub` | text, vision | `TOKENHUB_API_KEY` | Tencent, Hunyuan |
| `qianfan` | text, vision | `QIANFAN_API_KEY` | Baidu, ERNIE |
| `openrouter` | text, vision, image | `OPENROUTER_API_KEY` | |
| `xai` | text, vision, image | `XAI_API_KEY` | Grok |
| `mistral` | text, vision | `MISTRAL_API_KEY` | |
| `groq` | text, vision | `GROQ_API_KEY` | |
| `ollama` | text, vision | — | Local, `http://localhost:11434/v1` |
| `lmstudio` | text, vision | — | Local, `http://localhost:1234/v1` |
| `custom` | text, vision, image | `FIGWRIGHT_CUSTOM_API_KEY` | An OpenAI-compatible endpoint, for example a lab gateway or vLLM, if it implements that role's API |

Most network presets use OpenAI-compatible chat. Anthropic and Gemini use
dedicated adapters. To configure an OpenAI-compatible service outside the
preset list, set `custom` to its base URL, including the API prefix where
required. Use HTTPS for internet endpoints. The UI permits plain HTTP for
local servers and local-network addresses.

## Discover and test models

**List models** asks the configured service for IDs. If the provider lacks a
list endpoint, enter the ID manually. A listed model may still require an
entitlement or support a different set of modalities. **Test** sends a small
chat request. For image-only models, try the illustration workflow to verify
image generation. Local providers such as Ollama and LM Studio need the
server running and the chosen model available before you start Figwright.

## Running with no model at all

The default `mock` provider works without a model service.

- `generate` parses arrows, numbered steps, `if … then …` and `n = …` counts out
  of your sentence, and builds a real flowchart, workflow, pathway, PRISMA
  diagram, abstract or poster from them.
- `refine` understands a list of plain edits (theme, font size, line width,
  title, rename, recolour, delete, connect, add) and tells you so when your
  instruction is outside that list.
- Templates, explicit plot specifications, statistics, vectorization, image
  processing, linting and export use the same local engines in offline mode.
- Illustrations come out as honest placeholder shapes, marked as such.

Rule-generated scenes log the offline provider. Provider errors are reported
when a configured network model refuses or the request fails. Select `mock`
explicitly to return to offline generation.

## What is sent, and when

| You do | What leaves your machine |
| --- | --- |
| Open the local app, edit manually, use templates, explicitly plot a table, trace a picture, or export | These operations run on the Figwright host. The page uses bundled assets and system fonts. |
| `generate` with a provider | The prompt and extracted source text, within the source text limit. |
| `refine` or model-assisted polish | The instruction or repair request and a scene summary with geometry and labels. |
| Sketch conversion with a vision model | The sketch image and local detection hints, to the `vision` endpoint. |
| Illustration and region redraw | The prompt and any supplied reference or cropped selection, to the `image` endpoint. Some compatible providers return a download URL for the result. |
| Plot suggestion or `plot --ask` with a provider | The request, current chart settings if present, and a table profile of up to 60 columns with names, types, distinct counts and up to four examples per column. |
| **List models** and **Test** | A catalogue request and a small chat request, respectively, to the chosen provider. |

The app has no telemetry. When using a remote Figwright instance, files and
edits are first sent to that instance and its configured provider calls run
from there. Check provider data handling before sending confidential material.
