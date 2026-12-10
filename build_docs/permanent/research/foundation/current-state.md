# Foundation Research: Current State

- Date: 2026-08-07
- Tracking: [SUSHI-237](https://linear.app/are-we-coding/issue/SUSHI-237/research-current-foundation-architecture-against-restructuring-target)
- Scope: Stage 1 research from `build_docs/permanent/project/Sushi - Foundation Restructuring Plan.md`
- Status: Complete; no restructuring or implementation performed

## Scope

This research establishes what Sushi actually implements today and resolves the
conflict between the `.jnote`/`VaultService` architecture described by
`build_docs/permanent/ideas/sushi-project-masterplan.md` and the kernel/plugin/
`.vdp` target described by the foundation restructuring plan.

## Method

Evidence inspected directly:

- Python source under `src-tauri/src-python/sushi/`, especially notes, vault,
  persistence, IPC, bootstrap, knowledge, and agent paths.
- Frontend source under `src/lib/app/`, `src/lib/features/`, and
  `src/lib/ipc/clients/`.
- Rust/Tauri shell source under `src-tauri/src/` and the WASM canvas engine.
- Tests under `src-tauri/tests/`, package scripts, and the static architecture
  checker.
- Git history through commit `1a68e1a`, including the July 12 architecture
  migration and July 25 agent-runtime work.
- Linear issues SUSHI-5 through SUSHI-10, SUSHI-12, SUSHI-39, SUSHI-228,
  SUSHI-229, SUSHI-233, and SUSHI-234.

The worktree began on `main`, 38 commits ahead of `origin/main`, with unrelated
changes in the Canvas submodule, `ideas/sushi-canvas-implementation-plan.md`,
`.artifacts/`, and the untracked foundation plan. Those changes were preserved.

## Executive Finding

The live application is a `.jnote`-based service-oriented monolith that has been
incrementally reorganized into domain-oriented directories and thin IPC modules.
The reorganization is real, but the persistence and runtime ownership model is
still substantially the one described by the older masterplan: a central
`VaultService`, per-note `ActiveNote` state, an in-memory `FileIndex`, a
filesystem watcher, and JSON note files.

The kernel/core/domain plugin architecture and `.vdp` content-addressed storage
are not partially implemented features. They are backlog/target-state designs.
SUSHI-6 has not landed and remains in Linear Backlog. No repository commit was
found that implements its object-store, manifest, checkpoint, or snapshot-log
scope.

This resolves Research Task #1 as a factual finding, not an architectural
choice. No ADR is required for the finding itself. Stage 2 still needs an
explicit decision about how the newer foundation target relates to the accepted
July 12 incremental target organization.

## Current Runtime Shape

### Frontend

- SvelteKit/Svelte 5 code is organized mostly by app shell and feature under
  `src/lib/app/` and `src/lib/features/`.
- Routes are thin and raw PyTauri command strings are concentrated in
  `src/lib/ipc/clients/`, matching the July 12 target direction.
- `src/lib/app/components/layout/MainArea.svelte` remains the editor
  coordinator and selects concrete block components with an explicit
  `if/else-if` chain.
- First-party renderers exist for text, todo, code, LaTeX, canvas, table,
  reference/link, and image blocks. They are renderers inside one note editor,
  not plugins registered through a shared full-page/small-mode contract.
- Block-generic chrome is still owned by `MainArea.svelte`; there is no shared
  `BlockShell` component. Linear SUSHI-233 remains Backlog.

### Python and IPC

- `src-tauri/src-python/sushi/bootstrap.py` composes `VaultService`,
  `KnowledgeRuntimeService`, `PDFService`, and `AgentService` as managed state.
- The IPC surface is split across 12 modules in
  `src-tauri/src-python/sushi/ipc/commands/` and exposed through the compatibility
  facade `sushi/commands.py`.
- The static guard currently finds 48 unique commands. Command names are
  protected by `src-tauri/tests/test_architecture.py`.
- Top-level modules such as `vault_service.py`, `cache_db.py`, `filesys.py`, and
  `block_factory.py` are compatibility facades over the newer package paths.
- `src-tauri/src-python/sushi/domains/vault/service.py` still owns the central
  `VaultService`, `ActiveNote`, `ActiveFileTree`, watcher, file index, resource
  manager, active-note registry, autosave, echo suppression, and note-event
  callbacks. Moving the code did not yet decompose those responsibilities.

### Rust and WASM

- The Tauri Rust crate remains a thin bootstrap/shell layer in
  `src-tauri/src/{lib,main,python,tauri_builder}.rs`.
- Canvas behavior is a separate Rust/WASM engine under `Canvas/canvas-engine/`
  and is integrated through frontend adapters. It is not a kernel service or a
  plugin registered through a common contract.

## Persistence and Data Ownership

### Source of truth

- Notes are plain `.jnote` JSON files represented by `NoteFile` in
  `src-tauri/src-python/sushi/domains/notes/models.py`.
- A note contains metadata, an ordered inline list of blocks, and custom fields.
  Blocks have stable `block_id`, `type`, inline `data`, `version`, `tags`, and
  `backlinks` fields.
- The sample vault contains 21 `.jnote` files, one `.jcanvas`, one `.db`, and one
  `.index` file. This was counted without reading note content.
- Canvas block data points to sidecar `.jcanvas` and thumbnail resources under a
  sibling `.sushi-resources/` directory managed by
  `src-tauri/src-python/sushi/domains/vault/resources.py`.
- Writes use a temporary file followed by `os.replace` in
  `src-tauri/src-python/sushi/infrastructure/filesystem.py`.
- `ActiveNote` performs a 2.5-second debounced backend save; the watcher and
  `VaultService` implement self-write echo suppression and external hot reload.

### SQLite

- `FileIndex` in `src-tauri/src-python/sushi/domains/vault/index.py` defaults to
  SQLite `:memory:` and indexes notes, directories, and canvas files. It is
  rebuilt from filesystem source data.
- The knowledge subsystem separately persists an FTS5 database at
  `<vault>/.sushi/knowledge-v1.sqlite3` and rebuilds/reconciles from `.jnote`
  files.
- No code was found configuring SQLite WAL for current note durability. SQLite
  is therefore not the mutable working-copy durability layer described by the
  `.vdp` target.
- There is no `objects/` store, `manifest.json`, content-addressed note object,
  tree hash, checkpoint freezer, append-only snapshot log, snapshot GC, or
  restore path.

### Migration support

- Current-format compatibility is protected by facades and atomic write paths.
- Migration scaffolding exists for canvas and book versions in
  `src-tauri/src-python/sushi/domains/notes/migrations.py`.
- No `.jnote` to `.vdp` migration exists, and no characterization suite covers
  such a transition.

## Block and Plugin State

- `UnifiedBlockFactory` in
  `src-tauri/src-python/sushi/domains/notes/block_factory.py` maps seven backend
  creation types: text, todo, code, image, LaTeX, canvas, and table.
- Its common responsibilities are create, basic validate, and deletion cleanup.
  It does not define render, serialize, deserialize, version, diff, or patch
  behavior as a plugin contract.
- Frontend dispatch is separately hardcoded in `MainArea.svelte`, including
  link/reference and loading/failure UI states not represented by the backend
  factory in the same way.
- There is no single registry joining backend schema behavior, small-mode
  rendering, full-page rendering, permissions, or MCP exposure.
- Tags and backlinks exist as fields and note-link UI helpers, but there is no
  Tags/Graph core plugin, graph index, or generalized cross-plugin backlink
  service.
- Note timestamps and agent conversation timestamps exist, but there is no
  Timeline core plugin or universal capture-time address for blocks.
- No Calendar or Capture core plugin was found.

## Kernel and Agentic Services

| Target service | Current evidence | Finding |
|---|---|---|
| Event bus | Tauri UI events plus a `VaultService` list of note-event callbacks | Purpose-specific callbacks, not a typed shared bus |
| Object store | Inline `.jnote` blocks and `.sushi-resources/` sidecars | Not implemented |
| Scheduler | No scheduler implementation or dependency found | Not implemented |
| Agent gateway | A working chat-first `AgentService` and typed agent IPC | Internal chat runtime exists; gateway does not |
| Per-plugin MCP | Empty package scaffolds under `domains/agents/system/mcp/` | Not implemented |
| Permission seam | No per-plugin/per-tool external-agent permission model found | Not implemented |

The completed SUSHI-228 work is useful application-layer agent infrastructure,
but its own scope explicitly excluded MCP tools and external tool-use flows. It
must not be mistaken for the target master gateway.

## Dependency State

- The July 12 migration established domain-oriented package locations, a thin
  IPC split, compatibility facades, and a static upward-dependency guard.
- The guard prohibits domains from importing application/IPC layers and
  infrastructure from importing upper layers. It does not prohibit one domain
  from importing another.
- `sushi.domains.knowledge` imports `sushi.domains.notes` directly. Under the
  proposed core/domain plugin rule, this relationship needs classification:
  it is acceptable only if notes/text becomes a core contract dependency rather
  than an arbitrary domain-to-domain dependency.
- `VaultService` remains the cross-cutting coordinator for notes, resources,
  watcher events, indexing hooks, and UI notifications.

## Test and Validation State

- Thirteen Python test files exist. Coverage is concentrated in agent runtime,
  knowledge/chat, IPC contracts, imports, and static architecture.
- No frontend unit/component test files or test script were found.
- No Canvas Rust test modules were found.
- Persistence-sensitive vault operations, watcher behavior, autosave,
  `.jnote` migrations, and end-to-end relaunch durability do not have a
  comparable automated regression suite in `src-tauri/tests/`.

Validation run during research:

- `.venv/Scripts/python.exe scripts/check_architecture.py` passed: 48 unique IPC
  commands and no enforced dependency violations.
- `.venv/Scripts/python.exe -m unittest discover -s src-tauri/tests` ran 56 tests
  successfully but ended with two import errors because two modules import
  `pytest`, which is not installed in the project environment.
- `.venv/Scripts/python.exe -m pytest src-tauri/tests -q` could not run because
  `pytest` is unavailable.
- `npm.cmd run check` failed on baseline TypeScript errors in Canvas, PDF, and
  table code. The sandbox also caused repeated style-preprocessing access errors,
  so the full diagnostic count is not a clean repository-only signal.
- The documented `uv run` commands attempted to resolve undeclared build/test
  dependencies over the network and could not run in the restricted environment.

The older masterplan statement that there are no automated tests is therefore
false today, but a testing-foundation phase is still warranted before persistence
migration because the most data-sensitive paths lack coverage and the declared
test environment cannot run the whole suite reproducibly.

## Git and Linear Chronology

- The `.jnote` application began in commit `9ddf98c` on 2026-02-07.
- Canvas/code blocks and vault services were substantially expanded before the
  foundation target (`4b1d792`, 2026-04-06; `db1f219`, 2026-06-24).
- On 2026-07-12, commits `ac5f438`, `8ed9184`, `0cfb4b8`, and `2556f40` split IPC,
  extracted domain package locations, reorganized the frontend, and isolated the
  composition root. These were incremental structural moves over `.jnote`, not
  a kernel or persistence rewrite.
- SUSHI-6 was created on 2026-07-22 and remains Backlog. SUSHI-5, SUSHI-7,
  SUSHI-8, SUSHI-9, SUSHI-10, SUSHI-233, and SUSHI-234 are also backlog items.
- SUSHI-9 contains a newer explicit decision than the foundation plan: reject and
  surface hash mismatches by default; auto-adoption is deferred.
- SUSHI-228 was completed on 2026-07-25 and added the current chat-first agent
  runtime. Its scope explicitly excluded MCP.

## Resolution of the Documentation Conflict

`sushi-project-masterplan.md` is stale in paths, IPC count, and its claim of no
tests, but it remains substantially correct about live persistence and vault
ownership. The foundation restructuring plan is the proposed target/process
authority, not a description of current implementation. SUSHI-6 is planned work,
not the source of the currently working Markdown editor.

No ADR is created during Research because no target architecture was selected or
changed. The unresolved target-authority question is recorded in
`open-questions.md` and must be answered before Stage 2 can safely sequence work.

## Non-Binding Recommendation to Stage 2

Treat the current `.jnote` vertical slice as the behavior and data-safety baseline
to characterize, then design incremental seams around it. Do not describe SUSHI-6
as already implemented, and do not start `.vdp` migration planning until target
authority, SQLite ownership, and test-environment reproducibility are resolved.
