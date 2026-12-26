# Standpoint

[🇫🇷](https://github.com/warith-harchaoui/standpoint/blob/main/LISEZMOI.md) · [🇬🇧](https://github.com/warith-harchaoui/standpoint/blob/main/README.md)

[![CI](https://github.com/warith-harchaoui/standpoint/actions/workflows/ci.yml/badge.svg)](https://github.com/warith-harchaoui/standpoint/actions/workflows/ci.yml) [![License: BSD-3-Clause](https://img.shields.io/badge/License-BSD%203--Clause-blue.svg)](https://github.com/warith-harchaoui/standpoint/blob/main/LICENSE) [![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](#) [![Local-first](https://img.shields.io/badge/local--first-Ollama%20%2B%20SVG-brightgreen.svg)](#local-first)

`Standpoint` belongs to a collection of libraries called `AI Helpers` developed for building Artificial Intelligence.

[🌍 AI Helpers](https://deraison.ai/ai-helpers)

[![Standpoint logo](https://raw.githubusercontent.com/warith-harchaoui/standpoint/main/assets/logo.png)](https://deraison.ai/ai-helpers/#standpoint)

Where do you stand?

Standpoint reads a comparison table (options as rows, criteria as columns, numbers
in the cells) and produces a 2D positioning map and a YAML file with all the
coordinates and coefficients. One command does it.

Drop a [⭐️](https://github.com/warith-harchaoui/standpoint) on GitHub if my help deserves it.

The method is ordinary Principal Component Analysis (PCA): given many columns of numbers, find the few new directions along which the options actually differ the most, so a whole row of ratings collapses into two numbers that still carry most of what distinguishes it from the rest. People have used it for perceptual maps for a long time.

What Standpoint adds is the work you would otherwise do by hand:

- it orients the map around a reference option;
- it names the axes in plain words, in the language of your columns;
- it colours and labels the points;
- it writes everything out, coordinates included.

## Local-first

Everything runs on your machine: parsing, PCA, orientation, colouring, and rendering
the figure as hand-authored SVG, rasterised to PNG by
[`resvg`](https://github.com/RazrFalcon/resvg): no Vega, no chart-rendering runtime.
Your table is never uploaded, and there is no telemetry, no account, and nothing to
sign up for.

The one thing that reaches out is the axis naming, which asks a
local vision-LLM running on `localhost`. Standpoint does not hard-code a model: it ships
a committed brief (`standpoint/llm.brief.yaml`) describing the job, and
[best-engine-ai-helper](https://pypi.org/project/best-engine-ai-helper/) resolves the
best local model for *your* machine on first use, caching the pick to a gitignored
`standpoint/llm.engine.yaml`. The weights are fetched once, then everything works offline.

## Documentation

[💻 Documentation](https://deraison.ai/ai-helpers/docs/standpoint-doc/)

[🗺️ Landscape](https://github.com/warith-harchaoui/standpoint/blob/main/LANDSCAPE.md)

[📋 Examples](https://github.com/warith-harchaoui/standpoint/blob/main/EXAMPLES.md)

Input: a table of options and their ratings.

| Language | Performance | Ease of Learning | Ecosystem | Concurrency | Type Safety | Job Market | Tooling |
|---|---|---|---|---|---|---|---|
| Python | 2 | 5 | 5 | 2 | 2 | 5 | 4 |
| Rust | 5 | 2 | 3 | 5 | 5 | 3 | 4 |
| Go | 4 | 4 | 4 | 5 | 4 | 4 | 4 |
| JavaScript | 3 | 4 | 5 | 3 | 2 | 5 | 3 |
| … | | | | | | | |

Output: a positioning map,

![Programming languages positioning map](https://raw.githubusercontent.com/warith-harchaoui/standpoint/main/examples/programming_languages.png)

plus a YAML file with every option's coordinates, role, colour, and original values.

## Features

- **One command, three-fold deliverable**: a hand-authored, interactive figure
  (PNG + SVG, no Vega), a **written analysis** in Markdown, and a YAML of
  coordinates + coefficients.
- **The analysis owns its numbers.** The variance each axis preserves, the cumulative total and the list of imputed cells are computed and written directly. The model is given the loadings and the positions *as words*, and is forbidden from stating a percentage, a coordinate or a rating.

  A map that disagrees with its own prose is worse than one that says less. An unreachable model costs you the interpretation and nothing else — the figure and the YAML need no model at all.
- **Readable axes**: PCA keeps the axes as weighted sums of your columns; a local
  model names the four poles as positive qualities, guarded against acronyms,
  negatives, and antonym pairs.
- **Multilingual**: axis names and the figure title come out in the table's own
  language (English, French, or Spanish), auto-detected from the column names,
  so a French table reads *Voitures dans le quadrant*.
- **Reference-oriented**: the option you care about is rotated to the top-right; an
  all-max reference is placed just past the best competitor rather than as an outlier.
- **Four highlighted options**: the leader, the weakest overall, and the two
  challengers that reach furthest toward the top and right poles.
- **Polarity aware**: mark a lower-is-better column with `(↓)` (or `--lower`) and
  Standpoint names the benefit (*Affordable*, *Portable*), never the drawback.
- **Layout self-check**: `--check` reads the coordinates back and reports whether the
  figure holds up (leader top-right, labels legible, pole labels drawn).

**One engine, six access surfaces.** The same `positioning()` pipeline is reachable as:

- **Library**: `import standpoint as sp`.
- **CLI**: `standpoint` — one command line, built with click, always installed.
- **GUI**: `standpoint-gui` → a single-page browser app at `/gui` (`[gui]` extra).
- **HTTP API**: a FastAPI app (`POST /api/position`), same `[gui]` extra.
- **MCP**: `standpoint-mcp` publishes the API as MCP tools at `/mcp` (`[mcp]` extra).
- **Static web app**: the same GUI page with the engine compiled to WebAssembly
  (Pyodide), built by `webapp/build.py` into a folder any static host can serve;
  no server process at all (see [GUI.md](https://github.com/warith-harchaoui/standpoint/blob/main/GUI.md) § Static build).

It also ships as a **Claude / OpenCode skill**; see
[skills/standpoint/SKILL.md](https://github.com/warith-harchaoui/standpoint/blob/main/skills/standpoint/SKILL.md)
and the exhaustive
[TRIGGERS.md](https://github.com/warith-harchaoui/standpoint/blob/main/TRIGGERS.md).

## Installation

### The two commands that matter

If you already have Python 3.10 or later, this is the entire install:

```bash
pip install --upgrade standpoint
```

The same command installs it the first time and updates it every time after —
one thing to remember, not two. Add an extra for the browser GUI / API
(`pip install --upgrade "standpoint[gui]"`) or the MCP server
(`pip install --upgrade "standpoint[mcp]"`). Using [pipx](https://pipx.pypa.io)
instead keeps it isolated from every other Python project: `pipx install
standpoint` the first time, `pipx upgrade standpoint` after.

Everything below is the fuller walkthrough (prerequisites, a virtual
environment, troubleshooting) for a machine that doesn't have Python set up
yet, or for anyone who wants more control.

**Prerequisites:** **Python 3.10 or later** and **git**, cross-platform:

- 🍎 **macOS** ([Homebrew](https://brew.sh)): `brew install python git`
- 🐧 **Ubuntu/Debian**: `sudo apt update && sudo apt install -y python3 python3-pip git`
- 🪟 **Windows** (PowerShell): `winget install Python.Python.3.12 Git.Git`

For axis names, install [Ollama](https://ollama.com) and start
it. You do **not** pick a model: on first use best-engine-ai-helper resolves the best
local vision-LLM for your machine from `standpoint/llm.brief.yaml` and pulls it once.

- 🍎 **macOS**: `brew install ollama`, then `ollama serve &`
- 🐧 **Ubuntu/Debian**: `curl -fsSL https://ollama.com/install.sh | sh`, then `ollama serve &`
- 🪟 **Windows**: install from [ollama.com/download](https://ollama.com/download), then launch it

**Use a virtual environment.** Installing into the system Python is the #1 cause of
"it installed but the command isn't found" or a version conflict with another project:

- 🍎 **macOS** / 🐧 **Ubuntu/Debian**:
  ```bash
  python3 -m venv .venv && source .venv/bin/activate
  python -m pip install --upgrade pip   # an old pip is the #1 cause of install failures
  ```
- 🪟 **Windows** (PowerShell):
  ```powershell
  python -m venv .venv; .venv\Scripts\Activate.ps1
  python -m pip install --upgrade pip
  ```

New to Python environments? See [🥸 Tech tips](https://deraison.ai/4ml/#install).

### From PyPI (recommended)

```bash
pip install standpoint             # library + the `standpoint` command
pip install "standpoint[gui]"      # + the browser GUI and HTTP API
pip install "standpoint[mcp]"      # + the MCP server (over the API)
```

### From source

```bash
git clone https://github.com/warith-harchaoui/standpoint.git
cd standpoint
pip install -e .          # or: pip install -r requirements.txt
```

Or install a specific released version straight from GitHub (the import name is
`standpoint`; see [Releases](https://github.com/warith-harchaoui/standpoint/releases)
for the latest tag):

```bash
pip install standpoint
```

### Verify the install

```bash
python -c "import standpoint; print(standpoint.__version__)"   # prints the version
standpoint --help                                               # confirms the CLI is on PATH
```

### Troubleshooting

- 🍎🐧 **`command not found: standpoint`**: the virtual environment isn't activated,
  re-run `source .venv/bin/activate`; or the install failed silently, re-run
  `pip install standpoint` and read the last few lines of its output.
- 🪟 **`standpoint` is not recognized...`**: same cause on Windows, re-run
  `.venv\Scripts\Activate.ps1`, then confirm with `Get-Command standpoint`.
- 🍎🐧🪟 **`ModuleNotFoundError: No module named 'standpoint'`**: you're running a
  different Python than the one you installed into; compare `which python3` /
  `which pip` (macOS/Ubuntu) or `Get-Command python`, `Get-Command pip` (Windows),
  then reinstall with `python -m pip install standpoint` to force the match.
- 🍎🐧 **GUI: "The local Ollama server is not reachable"**: start it with
  `ollama serve` (some installs already run it as a background service), then confirm
  with `curl http://localhost:11434`.
- 🪟 **GUI: "The local Ollama server is not reachable"**: launch the Ollama app from
  the Start menu, then confirm with `Invoke-WebRequest http://localhost:11434`.
- 🍎🐧🪟 **GUI: "The model '...' is not installed"**: `ollama pull <tag>` for the tag in
  the error (the one resolved in `standpoint/llm.engine.yaml`, or whichever `--model` you
  passed); delete that engine file to re-resolve after a hardware change.
- 🍎🐧 **`Address already in use` on `standpoint-gui`**: port 8000 is taken, find the
  process with `lsof -i :8000`, or just run
  `uvicorn standpoint.api:app --port 8001` on a free port instead.
- 🪟 **`Address already in use` on `standpoint-gui`**: find the process with
  `netstat -ano | findstr :8000`, or run
  `uvicorn standpoint.api:app --port 8001` on a free port instead.
- 🍎🐧🪟 **Old Python (< 3.10)**: check with `python3 --version` (or `python --version`
  on Windows); Standpoint requires 3.10+. Install a newer Python with the prerequisite
  commands above rather than patching around the version check.

## Quick start

```bash
# The example table ships in the repository, not in the PyPI package: write it here.
mkdir -p examples
cat > examples/programming_languages.csv <<'CSV'
Programming Language,Performance,Ease of Learning,Ecosystem,Concurrency,Type Safety,Job Market,Tooling
Python,2,5,5,2,2,5,4
Rust,5,2,3,5,5,3,4
Go,4,4,4,5,4,4,4
JavaScript,3,4,5,3,2,5,3
TypeScript,3,3,5,3,4,5,4
Java,4,3,5,4,4,5,5
C++,5,1,4,4,3,4,3
C#,4,3,4,4,4,4,5
Ruby,2,4,3,2,2,3,3
Kotlin,4,3,4,4,4,3,4
Swift,4,3,3,4,4,3,4
Elixir,3,3,2,5,3,2,3
CSV
standpoint examples/programming_languages.csv --outdir out
# without installing: python3 -m standpoint examples/programming_languages.csv --outdir out
```

One command line is installed: `standpoint`. Ask it for `-h` (or `--help`) to see
every flag, and `-V` for the version.

As a library:

```python
import standpoint as sp

pos = sp.positioning("examples/programming_languages.csv")
pos.export("out")  # writes out/python.{png,svg,white.png,white.svg,md,yaml}
print(pos.axes)
# {'x': 'Concurrency ↔ Ecosystem', 'y': 'Safety ↔ Learning'}
```

Pick a different local model for the axis names:

```bash
standpoint my_table.csv --model qwen3:8b
```

More in [EXAMPLES.md](https://github.com/warith-harchaoui/standpoint/blob/main/EXAMPLES.md).

## As a service: GUI, API, MCP, Docker

```bash
pip install "standpoint[gui]"
standpoint-gui                     # browser app → http://localhost:8000/gui
```

![The Standpoint GUI: edit a table and generate the quadrant](https://raw.githubusercontent.com/warith-harchaoui/standpoint/main/assets/gui-preview.png)

The GUI's backend is a FastAPI app: `POST /api/position` returns the SVG and
the YAML. Serve it with the MCP endpoint mounted so an
agent can call `position` as a tool:

```bash
pip install "standpoint[mcp]"
standpoint-mcp                     # API + MCP at /mcp (GUI still at /gui)
```

Or run it all in a container (installs from `requirements.txt`, serves API + MCP):

```bash
docker build -t standpoint .
docker run --rm -p 8000:8000 standpoint

# Or through Compose, which carries the port, env and health probe — and,
# behind --profile llm, an Ollama for the axis naming
docker compose up --build
docker compose --profile llm up --build
```

No server at all? `python webapp/build.py` composes the same GUI as a **static bundle**.

The engine runs in the visitor's browser via Pyodide, and one in-page model — Standpoint's own distilled student, downloaded once at page load behind a full-screen `Patience…` veil, then cached — names the axes and fills the empty cells on auto-fill. No server, no key.

Upload the folder it writes (`--out` says where, `--help` prints the default) to any static web folder and it just works. Details in [GUI.md](https://github.com/warith-harchaoui/standpoint/blob/main/GUI.md) § Static build.

For local library work, a thin conda env wraps the same `requirements.txt`:

```bash
conda env create -f environment.yaml && conda activate env-for-standpoint && pip install -e .
```

## Input format

A CSV or Markdown table. The first column holds the option names; the rest are
numeric criteria on any scale. Higher means better. Empty cells are filled with
the column's minimum, so a missing rating never helps an option.

**And the map says so.** That default is a judgement, not a measurement, and it
travels further than the option it belongs to: criteria are z-scored before the
projection, so an invented value shifts its column's mean and spread and moves
*every* option's coordinates. On a five-option table, one blank cell moved the
affected option 2.47 units vertically — across the quadrant boundary, which is
to say to a different conclusion.

So each run reports what it had to invent:

- a warning on stderr, before the map is drawn;
- `meta.imputed_cells` in the YAML, listing every filled `(option, criterion)`;
- `imputed_attributes` on each option, so one row is readable on its own.

A complete table says nothing at all. The point is not to discourage gaps — it
is that a placement you cannot audit is not auditable, and this tool exists to
be audited.

| Language | Performance | Ease of Learning | Ecosystem | Type Safety | Job Market |
|---|---|---|---|---|---|
| Python | 2 | 5 | 5 | 2 | 5 |
| Rust | 5 | 2 | 3 | 5 | 3 |
| Go | 4 | 4 | 4 | 4 | 4 |

The first row is the reference and goes to the top right. Change it with
`--reference "<name>"`. Mark a lower-is-better column with `(↓)`, e.g.
`Price (↓)`, or list it in `--lower`.

## How it works

![How standpoint works: a comparison table in, a positioning map whose every coordinate can be audited out](https://raw.githubusercontent.com/warith-harchaoui/standpoint/main/assets/diagrams/how-it-works.png)

1. Standardize each criterion to mean 0 and standard deviation 1. PCA is sensitive
   to scale, so this puts every criterion on equal footing.
2. Run PCA and keep two components. The axes stay as weighted sums of the original
   columns, so you can read them.
3. Rotate the map so the reference sits top right. If the reference scores top
   marks on everything, it is placed just past the best competitor on each axis
   rather than far off on its own.
4. Label it. The four highlighted options (leader, weakest, and the two challengers
   furthest toward the top and right poles) come straight from the map geometry.
   Every other option is the same neutral grey, so a colour always means a role.
   A local model reads the loadings and names the four axis ends, as positive
   qualities, in your columns' language (English, French, or Spanish).

The figure keeps to a solid light-grey cross for the axes, the pole words at the
ends, and every name beside its dot, or a little further out on a thin solid
leader line when its dot is crowded. A legend appears only for a name that finds
no place at all, and lists only those names.

![Electric cars, French input gives a French title and French axis names](https://raw.githubusercontent.com/warith-harchaoui/standpoint/main/examples/voitures_electriques.png)

## Notes

- Axis names come from a local model. A guard keeps them positive, distinct, and
  free of acronyms; a larger `--model` helps. `--check` needs no model at all: it
  reads the written coordinates back and reports whether the layout holds up.
- Higher is better by default. For a column where lower is better, mark its header
  with `(↓)` (`Price (↓)`, `Latency (↓)`) or pass `--lower Price,Latency`. Standpoint
  negates it and names the pole for the benefit ("Affordable", "Portable"), never
  the drawback.
- Every figure is written twice: a **transparent** `.png` / `.svg` that drops onto any
  page, and a **white-background** `.white.png` / `.white.svg` for dark surfaces where
  the near-black labels would otherwise vanish on transparency.
- It is a 2D projection. The axes carry a stated fraction of the variance, so read
  it as a summary rather than the whole picture.

## Examples

Tracked in `examples/`, input CSV and generated figures:

| Table | Language | Leader |
|---|---|---|
| `programming_languages.csv` | en | Python |
| `cloud_providers.csv` | en | AWS |
| `laptops.csv` | en | MacBook Air (uses `Price (↓)` / `Weight (↓)`) |
| `voitures_electriques.csv` | fr | Tesla Model 3 |

## Development

```bash
pip install -r requirements-dev.txt   # or: pip install -e ".[dev]"
python3 -m pytest tests/ -q           # deterministic tests; model-backed ones auto-skip
python3 -m ruff check standpoint tests
python3 -m ruff format --check standpoint tests
```

The coding standard for this repository is [CODING.md](https://github.com/warith-harchaoui/standpoint/blob/main/CODING.md);
the contribution and versioning policy is in [CONTRIBUTING.md](https://github.com/warith-harchaoui/standpoint/blob/main/CONTRIBUTING.md).

## Author

[Warith Harchaoui](https://www.linkedin.com/in/warith-harchaoui)

## Credits

PCA perceptual maps are standard (`factoextra` and `FactoMineR` in R, `prince` and
`pca` in Python); using a model to read the components is a newer idea. Colours
come from the ["Good Colors"](https://deraison.ai/colors/) palette.
Figures are hand-authored SVG, rasterised to PNG by
[`resvg`](https://github.com/RazrFalcon/resvg).

## License

BSD 3-Clause, the same license as scikit-learn. See
[`LICENSE`](https://github.com/warith-harchaoui/standpoint/blob/main/LICENSE).
