# lean-palomar-badge

Zero-dependency Python 3.9+ CLI tool and composite GitHub Action for generating Palomar Registry verification SVG badges, Shields.io endpoint JSONs, self-contained light/dark SVG verification summary cards, and Markdown/JSON/HTML portfolio tables from local Palomar-style Lean 4 repositories.

## Features

- **Zero runtime dependencies**: Built-in YAML subset parser (`yaml_subset.py`) for Palomar `formalization.yaml` (`v0.4`) with mappings, nested indentation, scalars, quoted strings, folded blocks (`>`, `>-`), and lists (`[...]` and `- item`).
- **Repository inspection (`inspect`)**: Reads `formalization.yaml`, `comparator.json`, and `lean-toolchain`, and performs comment/string-aware scanning of non-Challenge Lean files for `sorry`, `admit`, and `native_decide` to compute verification status (`verified`, `pending`, or `draft`).
- **Shields-style SVG badges & endpoint JSON (`badge`)**: Supports `--kind {status,toolchain,axioms,theorems}`, `--style {flat,flat-square}`, `--label`, `--palomar-id`, and `--endpoint-json`.
- **Standalone summary cards (`card`)**: Clean `--theme {light,dark}` SVG cards showing project title, Palomar ID, Lean toolchain, theorem count, axiom status, and sorry/hole count.
- **Portfolio tables (`portfolio`)**: Scans all immediate subdirectories containing `comparator.json` or `formalization.yaml` and emits sorted Markdown, JSON, or HTML tables (with optional `--base-url` repository links).

## Installation

Requires Python 3.9+:

```bash
pip install .
```

Or run directly from source:

```bash
PYTHONPATH=src python3 -m lean_palomar_badge --help
```

## CLI Usage

### `inspect`

```bash
lean-palomar-badge inspect path/to/repo --format text
```

Supports `--format {text,json,markdown}` and `--palomar-id <ID>`.

### `badge`

```bash
lean-palomar-badge badge path/to/repo -o badge.svg \
  --kind status \
  --style flat \
  --palomar-id PLM-0042
```

Generate Shields.io dynamic endpoint JSON:

```bash
lean-palomar-badge badge path/to/repo -o endpoint.json --endpoint-json
```

### `card`

```bash
lean-palomar-badge card path/to/repo -o card.svg --theme dark
```

### `portfolio`

```bash
lean-palomar-badge portfolio path/to/repos \
  --format markdown \
  --base-url https://github.com/example-org
```

Supports `--format {markdown,json,html}` and `--base-url <URL>`.

## GitHub Action Usage

```yaml
- name: Generate Palomar verification badge
  id: palomar_badge
  uses: liuhua3251/lean-palomar-badge@v0.1.0
  with:
    path: "."
    kind: "status"
    style: "flat"
    output: "badges/palomar.svg"
    endpoint-json: "false"
    palomar-id: "PLM-0042"
```

### Action Inputs

| Input | Default | Description |
| --- | --- | --- |
| `path` | `.` | Path to the Lean 4 repository |
| `kind` | `status` | Badge kind (`status`, `toolchain`, `axioms`, `theorems`) |
| `style` | `flat` | Badge style (`flat`, `flat-square`) |
| `output` | `palomar-badge.svg` | Output path for SVG or endpoint JSON |
| `endpoint-json` | `false` | Emit Shields.io endpoint JSON instead of SVG |
| `palomar-id` | `""` | Optional Palomar registry ID |

### Action Outputs

| Output | Description |
| --- | --- |
| `status` | Computed status (`verified`, `pending`, or `draft`) |
| `theorem-count` | Number of theorems |
| `toolchain` | Lean toolchain string |

## Development

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## License

Apache License 2.0. See [LICENSE](LICENSE).
