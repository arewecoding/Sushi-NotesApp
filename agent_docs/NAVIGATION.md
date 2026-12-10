# Agent Docs Navigation & Context Router

Load the **smallest reading set** that covers the current task. Never load all documentation at once—follow the 4-tier progressive loading protocol in [`subagent-and-context-policy.md`](subagent-and-context-policy.md).

---

## 1. Always Read (By Action Type)

- **Every non-trivial code task:** `codebase-health.md`, `testing-validation.md`, and `issue_execution_sop.md`
- **Before delegating searches, log scraping, or parallel subtasks:** `subagent-and-context-policy.md`
- **Before any Git branch, commit, or merge action:** `git_guidelines.md`
- **Before declaring an implementation merge-ready / done:** `thermonuclear_code-review.md`
- **Before editing any rule in `AGENTS.md`, `agent_docs/`, or `.agents/rules/`:** `policy_evolution_log.md`

---

## 2. Task Routing Matrix (Tier 1 Context)

| Task / Area | Required Guardrails to Read |
|---|---|
| **New feature, multi-step work, or Linear issue (`SUSHI-###`)** | `issue_execution_sop.md`, `git_guidelines.md`, `codebase-health.md` + area doc below |
| **UI revamp, Svelte 5 components, layout, styling, stores** | `frontend-rules.md`, `codebase-health.md`, `testing-validation.md` |
| **Python backend, note/vault/PDF/search/chat/agent services** | `backend-ipc-rules.md`, `storage-and-config-architecture.md`, `architecture-rules.md`, `testing-validation.md` |
| **File paths, SQLite (`sushi.db`), config, feature flags, media, caches, temp files** | `storage-and-config-architecture.md`, `backend-ipc-rules.md`, `testing-validation.md` |
| **IPC payloads, DTOs, or command names** | `backend-ipc-rules.md`, `frontend-rules.md`, `architecture-rules.md`, `testing-validation.md` |
| **Rust/Tauri shell, capabilities, build, bundling** | `backend-ipc-rules.md`, `architecture-rules.md`, `testing-validation.md` |
| **Canvas WASM engine (`Canvas/canvas-engine/`) or canvas UI** | `frontend-rules.md`, `architecture-rules.md`, `.agents/rules/rust-engine.md`, `testing-validation.md` |
| **Refactor, file decomposition, or module moves** | `architecture-rules.md`, `thermonuclear_code-review.md`, `codebase-health.md`, `testing-validation.md` |
| **Adding new files/folders, naming, docstrings, or subsystem docs** | `architecture-rules.md`, `codebase-health.md`, `documentation/README.md` |
| **Bug investigation or fix** | `codebase-health.md`, `testing-validation.md` + inspect `debug_trace.log` (via `flash_lite`/`flash` subagent) |
| **Code review or pre-merge audit** | `thermonuclear_code-review.md`, `codebase-health.md`, `git_guidelines.md` |
| **Post-task retrospective, `/ce-compound`, or rule updates** | `policy_evolution_log.md`, `build_docs/permanent/solutions/README.md` |

---

## 3. Local Context & Compound Memory to Inspect

Before editing unfamiliar code, check (or dispatch a `flash` `research` subagent to check):

- **Active Linear Issue:** Query `linear-mcp-server` (Team `Sushi` / `SUSHI-###`) for scope and acceptance criteria.
- **Compound Learnings Store:** `build_docs/permanent/solutions/` (configured via `.compound-engineering/config.yaml`) and `CONCEPTS.md` (if present).
- **Diagnostic Trace:** `debug_trace.log` at repo root (interleaved Svelte + Python logs; never ask the user to copy-paste DevTools logs).
- **Architecture & Product Docs (Tier 3 — on demand only):**
  - Project overview: `build_docs/permanent/project/PROJECT_OVERVIEW.md`
  - Target organization: `build_docs/permanent/architecture/target-code-organization.md`
  - Block plugin contract: `build_docs/permanent/architecture/block-plugin-contract.md`
  - Backend architecture: `documentation/backend-architecture.md`
  - Build memory rules: `build_docs/README.md`

---

## 4. Current Codebase Map

| Layer / Area | Primary Paths | Size / Boundary Guardrail |
|---|---|---|
| **App shell & routes** | `src/routes/`, `src/lib/app/` | Routes are thin shells; shell state in `src/lib/app/` |
| **Feature UI** | `src/lib/features/` | `.svelte` files <= 250 lines; no raw IPC `invoke` |
| **Shared frontend UI/state** | `src/lib/shared/` | App-neutral primitives only |
| **Typed IPC clients** | `src/lib/ipc/clients/` | Sole owner of Tauri/PyTauri command strings |
| **Canvas frontend & WASM** | `src/lib/canvas/`, `Canvas/canvas-engine/` | `engine.rs` methods <= 20 lines; canvas-space coords only |
| **Python IPC commands** | `src-tauri/src-python/sushi/ipc/commands/` | Thin: validate -> call 1 service -> `ok()`/`err()` envelope |
| **Python application services** | `src-tauri/src-python/sushi/application/` | Cross-domain orchestration and use cases |
| **Python domains** | `src-tauri/src-python/sushi/domains/` | Single-domain rules, models, and migrations |
| **Python infrastructure** | `src-tauri/src-python/sushi/infrastructure/` | `platformdirs` storage, `filesys.py`, SQLite, `structlog` |
| **Rust/Tauri shell** | `src-tauri/src/` | Bootstrap, windowing, capabilities, PyTauri embedding |
| **Tests** | `src-tauri/tests/` | Unit, contract, migration, and `test_architecture.py` |
