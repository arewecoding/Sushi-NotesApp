# Codebase Health, Clean Code, SOLID, Naming & Documentation Standards

Use this for every code change. Sushi scales through strict modularity, self-documenting structure, intent-revealing names, clear dependency docstrings, and ruthless elimination of accidental complexity.

---

## 1. SOLID Principles in Sushi's Architecture

1. **Single Responsibility Principle (SRP) & Hard Size Caps:**
   - Every module, class, and component owns **one reason to change**.
   - **Svelte Components (`*.svelte`):** Max **~250 lines**. Extract sub-components or companion `*.ts` state/controller modules before crossing this limit. Extract event handlers >15 lines into named functions.
   - **Rust Engine Dispatcher (`engine.rs`):** Dispatcher only. Any method exceeding **~20 lines** must delegate to a pure function in its domain module (`selection.rs`, `shapes.rs`, `geometry.rs`, etc.).
   - **Python IPC Commands (`sushi/ipc/commands/`):** Thin boundary adapters only (`validate payload -> call 1 service method -> return ok/err envelope`). Zero business logic.
   - **Repo-Wide Ceiling:** **Never push a file past 1,000 lines** ([`thermonuclear_code-review.md`](thermonuclear_code-review.md) Rule #1). Decompose first.

2. **Open/Closed Principle (OCP) — Eliminate Spaghetti Conditionals:**
   - Do not bolt ad-hoc `if/elif` special cases or boolean mode flags onto busy functions ([`thermonuclear_code-review.md`](thermonuclear_code-review.md) Rule #2).
   - Extend behavior via typed registries, plugin contracts (e.g., `block-plugin-contract.md`), strategy tables, or dedicated domain policies.

3. **Liskov Substitution & Contract Integrity (LSP):**
   - Every block component (`CanvasBlock.svelte`, etc.) honors the standard block contract (`block: BlockData`, `noteId: string`; events: `change`, `focus`, `blur`, `delete`).
   - All Python IPC commands return standardized `ok(data)` or `err(code, message)` envelopes backed by Pydantic models—never raw dicts or unhandled exceptions.
   - Avoid `any`, `unknown`, or cast-heavy TypeScript that obscures invariants.

4. **Interface Segregation Principle (ISP):**
   - Keep Svelte stores, IPC client modules, and Python service interfaces narrow and focused on a single domain slice.
   - Do not pass god-objects or full application state when a specific typed DTO or narrow slice suffices.

5. **Dependency Inversion & Layered Flow (DIP):**
   - Dependencies flow strictly downward (see [`architecture-rules.md`](architecture-rules.md) for monorepo folder symmetry):
     `Components -> Typed IPC Clients -> Python IPC Commands -> Application Services -> Domain Modules -> Infrastructure`
   - Lower layers (`infrastructure`, `domains`) never import from upper layers (`application`, `ipc`).
   - Enforced automatically via `scripts/check_architecture.py` and `tests/test_architecture.py`.

---

## 2. Cross-Runtime Naming Conventions

Names must be **intent-revealing, searchable, and symmetric across language boundaries** so jumping from Svelte to Python or Rust requires zero mental translation.

### Language & Layer Naming Matrix

| Layer / Runtime | Construct | Convention | Concrete Example |
|---|---|---|---|
| **Python** | Modules, packages, functions, methods, variables | `snake_case` | `block_factory.py`, `migrate_canvas()`, `stroke_count` |
| **Python** | Domain Services & Coordinators | `PascalCase` (`<Domain>Service`, `<Workflow>Coordinator`) | `VaultService`, `NotesService`, `RagQueryCoordinator` |
| **Python** | IPC Command Handlers | `verb_noun_cmd` | `save_canvas_block_cmd`, `search_notes_cmd` |
| **Python** | Pydantic DTOs / Models | `PascalCase` (`<Action><Noun>Request`/`Response`) | `SaveCanvasBlockRequest`, `NoteBlockModel` |
| **TypeScript / Svelte** | Components, Types, Interfaces | `PascalCase` | `CanvasBlock.svelte`, `BlockPluginContract` |
| **TypeScript / Svelte** | Functions, variables, stores | `camelCase` | `activeNoteId`, `computeViewportBounds()` |
| **TypeScript / Svelte** | Typed IPC Client Wrappers | `verbNoun()` (exact mirror of `verb_noun_cmd`) | `saveCanvasBlock()` wraps `save_canvas_block_cmd` |
| **TypeScript / Svelte** | Event Handlers & Callback Props | `handle<Action>` (internal) / `on<Event>` (prop) | `handlePointerDown`, `onBlockChange` |
| **Rust / WASM** | Functions, methods, modules, fields | `snake_case` | `replay_stroke`, `snap_to_angle`, `compute_bbox` |
| **Rust / WASM** | Types, Structs, Enums, Traits | `PascalCase` | `CanvasEngine`, `HistoryEntry`, `StrokeTool` |
| **Rust / WASM** | Non-History Preview Methods | `<verb>_<noun>_preview` | `transform_selection_preview` |
| **All Runtimes** | Booleans & Feature Flags | `is*`, `has*`, `can*`, `should*` / `FLAG_*` | `isDirty`, `hasSelection`, `FLAG_CANVAS_V2` |
| **All Runtimes** | Named Constants (No Magic Numbers) | `UPPER_SNAKE_CASE` | `UNDO_HISTORY_LIMIT`, `PALM_REJECT_TIMEOUT_MS` |

### Naming Anti-Patterns (Strictly Forbidden)
- **No Vague Nouns/Verbs:** Avoid meaningless names like `data`, `info`, `item`, `val`, `temp`, `process()`, `handle()`, `doWork()`, or `Manager`/`Helper`/`Util` classes when a specific domain noun exists.
- **No Cryptic Abbreviations:** Write `selectionBoundingBox` or `selection_bbox`, not `selBx`; write `configuration`, not `cfg` (unless local scope is < 5 lines).
- **No Asymmetric IPC Names:** Never name a frontend client function `updateNote()` if the Python command it calls is `save_note_block_cmd`. Keep the verb and noun aligned across the bridge.

---

## 3. Code Documentation & Docstring Standards

Good code explains *what* it is doing through clean naming; **docstrings and comments explain *why* it exists, what invariants it requires, and *how it connects* to upstream callers and downstream dependencies.**

### 1. Module / File Header Docstrings
Every non-trivial Python module (`.py`), TypeScript service/client/controller (`.ts`), and Rust module (`.rs`) should begin with a concise top-of-file docstring stating:
- **Responsibility:** What single concept or capability this file owns.
- **Architectural Connections:** Who calls this module (upstream) and what it depends on (downstream).

```python
"""Vault file-tree indexing and SQLite synchronization service.

Layer: Domain Service (sushi.domains.vault)
Upstream callers: sushi.ipc.commands.vault, sushi.application.coordinators
Downstream deps: sushi.infrastructure.filesystem, sushi.infrastructure.database
"""
```

### 2. Public Function, Method & Service Docstrings (`Interface Before Implementation`)
When creating or modifying any service method, IPC command, exported TypeScript client function, or Rust engine entrypoint, write a clear docstring **before** implementing the body:
- **Purpose:** Concise 1-sentence summary of the operation.
- **Args / Inputs:** Parameter meanings, constraints, and **units/coordinate spaces** (e.g., in Rust/Canvas, always state `// canvas space` vs. `// screen space`; in storage code, state whether a path is relative to vault root or OS-resolved).
- **Returns / Output:** Exact return type or IPC envelope (`ok(T)` / `err(code, message)`).
- **Side Effects & Dependencies:** Explicitly note if the function mutates `sushi.db`, writes files via `filesys.py`, suppresses filesystem watcher echoes, or pushes an undo `HistoryEntry`.
- **Errors / Failure Modes:** What error codes or exceptions are returned when invariants fail.

### 3. Inline Comments & Documentation Integrity
- **Comment the *Why*, Never the Obvious *What*:** Use inline comments for non-obvious algorithmic choices, performance trade-offs, coordinate math, or platform quirks.
- **Preserve Existing Documentation:** Never strip valid docstrings or architectural comments during edits (`Maintain documentation integrity`). Update docstrings in the same commit whenever a function's signature, side effects, or dependencies change.
- **Keep General Docs in Sync:** When changing how components or domains connect, update the high-level guides in `documentation/` or `build_docs/permanent/architecture/` as required by [`architecture-rules.md`](architecture-rules.md).

---

## 4. Clean Code & "Code Judo" Standards

Before accepting working code, apply the [`thermonuclear_code-review.md`](thermonuclear_code-review.md) lens:

- **Seek the "Code Judo" Move:** Look for a structural reframing or better data model that makes whole branches, helper layers, or state synchronization disappear entirely.
- **No Magic Numbers:** Any numeric literal other than obvious `0`, `1`, or `2` must be a named constant at the top of the file or in `constants.ts` / `constants.py`.
- **No Pass-Through Wrappers:** Delete identity wrappers or thin indirection layers that do not protect a boundary or remove real duplication.
- **Feature Flags Gate Incomplete Phases:** Gate phase-boundary features with `flag("feature_name")` in Python and `FLAG_*` in Svelte. Never leave dead or half-wired code paths ungated.

---

## 5. Zero-Untested-Code & Defensive Testing Policy

Untested behavioral code is legacy debt on arrival.

1. **Same-Commit Test Rule:** Every new service method, domain invariant, data migration, or IPC contract change must ship with automated unit/contract tests in the same commit.
2. **Fail-First Bug Fixes:** When fixing a bug, first reproduce it with a failing test (or capture deterministic evidence in `debug_trace.log`), fix the root cause, and keep the regression test.
3. **Test Failure & Boundary Paths:** Every test suite for a feature must cover:
   - Happy path behavior.
   - Invalid/malformed inputs, missing files, or corrupted JSON (`storage-and-config-architecture.md` fallback behavior).
   - Boundary error envelopes (`err(code, message)`) and disabled feature flags.
4. **Characterization Tests Before Refactors:** When refactoring legacy code that lacks tests, write characterization tests locking in current behavior *before* restructuring.

---

## 6. Local-First Data Safety & Pre-Completion Checklist

- **Storage & Path Hygiene:** Strictly obey [`storage-and-config-architecture.md`](storage-and-config-architecture.md) (`platformdirs`, relative paths in `sushi.db`, Defaults + Merge Override configs, automatic/startup temp cleanup).
- **Centralized Atomic I/O:** Route file reads/writes through `filesys.py` (`atomic_write`, `read_json`) and run deserialized data through migration pipelines (`migrate_*`).
- **Fail Closed & Log Structurally:** Validate untrusted inputs at boundaries. Use `structlog` with `snake_case` event nouns (`log.info("canvas_saved", canvas_id=...)`), never inside hot loops.

### Pre-Completion Review Checklist
- [ ] **Structure & Folder Symmetry:** Are files placed in the right vertical domain slice (`architecture-rules.md`) without catch-all folders?
- [ ] **Naming & Docstrings:** Are names intent-revealing and symmetric across IPC boundaries? Do new modules and methods document their role, inputs/outputs, side effects, and upstream/downstream connections?
- [ ] **Thermo-Nuclear Bar:** Does the diff pass [`thermonuclear_code-review.md`](thermonuclear_code-review.md) (file size caps, zero spaghetti branching, "code judo" simplifications)?
- [ ] **Tests & Validation:** Are all new/changed behaviors covered by automated tests that ran and passed in this session?
- [ ] **General Docs Sync:** If component connections or workflows changed, was `documentation/` updated?
