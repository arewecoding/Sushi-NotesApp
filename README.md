<div align="center">
  <img src="assets/logo.png" alt="Sushi logo" width="120" />

  # Sushi

  **A local-first desktop workspace for notes, PDFs, drawings, and grounded AI.**

  ![Status](https://img.shields.io/badge/status-active_development-f59e0b)
  ![Tauri](https://img.shields.io/badge/Tauri-2-24C8DB?logo=tauri&logoColor=white)
  ![Svelte](https://img.shields.io/badge/Svelte-5-FF3E00?logo=svelte&logoColor=white)
  ![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
  ![Rust](https://img.shields.io/badge/Rust-WASM-000000?logo=rust&logoColor=white)
</div>

> [!WARNING]
> Sushi is pre-release software. Back up any vault before pointing a new build at it.

Sushi keeps your notes as plain files in a folder you own. It needs no account and no network connection for core editing, search, or reading. SQLite holds only indexes that can be rebuilt; the source of truth is the `.jnote` files on disk.

## Features

- **Local vaults:** notes and resources live on your filesystem as human-readable JSON (`.jnote`).
- **Block editor:** rich text (Markdown + KaTeX), code, tables, images, references, and canvas blocks.
- **Safe saves:** debounced autosave, atomic writes, format migrations, and external-change detection.
- **Search:** live file tree plus a SQLite FTS5 full-text index.
- **PDF reader:** continuous or single-page view with text selection.
- **Infinite canvas:** drawing and spatial layout powered by a Rust/WASM engine.
- **Grounded chat:** local retrieval with citations to your own blocks; LLM generation is optional.

## Architecture

```mermaid
flowchart LR
    UI["SvelteKit / Svelte 5 UI"] -->|typed IPC| Shell["Tauri / Rust shell"]
    Shell -->|PyTauri| Python["Embedded Python backend"]
    UI --> WASM["Rust / WASM canvas engine"]
    Python --> Vault["Local .jnote vault"]
    Python --> Index["SQLite metadata + FTS5 indexes"]
    Python --> Resources["PDF and canvas resources"]
```

| Layer | Responsibility |
|---|---|
| SvelteKit + TypeScript (`src/`) | App shell, editor, file tree, PDF viewer, search, settings, chat UI |
| Tauri + Rust (`src-tauri/src/`) | Desktop lifecycle, native capabilities, embedded Python bootstrap |
| Python (`src-tauri/src-python/sushi/`) | Vault services, persistence, migrations, indexing, PDF processing, agents |
| Rust/WASM (`Canvas/canvas-engine/`) | Canvas state and rendering |

More detail: [backend architecture](documentation/backend-architecture.md) · [engineering docs](documentation/README.md).

## Getting started

### Prerequisites

Sushi is developed mainly on Windows.

- [Node.js](https://nodejs.org/) and [pnpm](https://pnpm.io/)
- [Rust](https://www.rust-lang.org/tools/install) plus the [Tauri system prerequisites](https://v2.tauri.app/start/prerequisites/)
- [wasm-pack](https://rustwasm.github.io/wasm-pack/installer/)
- [uv](https://docs.astral.sh/uv/) and Python 3.10+

### Run in development

```powershell
git clone --recurse-submodules https://github.com/arewecoding/Sushi-NotesApp.git sushi
cd sushi

pnpm install
uv sync
uv run pnpm tauri dev
```

If you already cloned without submodules, run `git submodule update --init` to fetch the canvas engine.

`uv run` exposes the Python environment that the embedded runtime expects. `tauri dev` builds the WASM canvas package before starting Vite.

### Checks

Run from the repository root:

```powershell
pnpm check                                                   # Svelte + TypeScript
uv run --project src-tauri python scripts/check_architecture.py  # layering rules
cargo check --manifest-path src-tauri/Cargo.toml             # Rust shell
```

Python tests run from `src-tauri/`:

```powershell
cd src-tauri
uv run python -m unittest discover -s tests
```

Building a distributable bundle also needs a standalone Python runtime; see [`scripts/README.md`](scripts/README.md).

## Project structure

```text
sushi/
├── src/                         # SvelteKit frontend
│   └── lib/
│       ├── app/                 # App shell and layout state
│       ├── features/            # Editor, canvas, PDF, search, chat, settings
│       ├── ipc/clients/         # Typed clients for Python IPC commands
│       └── shared/              # Shared UI, state, utilities
├── src-tauri/
│   ├── src/                     # Rust/Tauri shell
│   ├── src-python/sushi/        # Python app: domains, IPC, infrastructure
│   └── tests/                   # Python tests
├── Canvas/                      # Canvas engine (git submodule, Rust → WASM)
├── documentation/               # Product and architecture docs
├── build_docs/                  # ADRs, plans, research, engineering notes
└── scripts/                     # Build and architecture tooling
```

## Roadmap

Current work is on the foundation: explicit block/plugin contracts shared by Python and TypeScript, stable local persistence, smaller service boundaries, and a migration path to self-contained note packages. Sync and multi-device conflict resolution are not implemented.

## Contributing

Keep changes small and focused. Before you change persisted formats or IPC payloads, read [`AGENTS.md`](AGENTS.md) and the relevant guides in [`agent_docs/`](agent_docs/NAVIGATION.md). Include validation for what you changed, and update `documentation/` when behavior changes.
