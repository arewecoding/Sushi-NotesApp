# Agent Policy Evolution & Compounding Log

This log enforces **non-memoryless evolution** ("Chesterton's Fence") for all working policies in `AGENTS.md`, `agent_docs/`, and `.agents/rules/`.

---

## 1. The Dual Compounding Loop

At the end of every non-trivial issue (`SUSHI-###`), bug investigation, or multi-phase session, the agent performs a brief **Compound Retrospective** across two tracks:

1. **Codebase & Technical Learnings (`/ce-compound`):**
   - **Question:** Did this work uncover a non-obvious bug root cause, framework quirk, IPC/WASM boundary trap, or architectural pattern that a future engineer could repeat even after reading the final code and tests?
   - **Action:** Run `/ce-compound` to write or update a grounded solution doc under `build_docs/permanent/solutions/` (and update `CONCEPTS.md` when domain vocabulary is established). Run `/ce-compound-refresh` periodically when architecture shifts.
2. **Workflow & Policy Retrospective (This File):**
   - **Question:** Did the agent waste tokens, time, or tool calls, miss a regression, let scope creep, or hit friction caused by an ambiguous or overly rigid rule in `agent_docs/`?
   - **Action:** Propose and record a policy refinement below before editing `AGENTS.md` or `agent_docs/`.

---

## 2. Strict Rule for Modifying Agent Policies

**Never add, weaken, delete, or reverse a rule in `AGENTS.md`, `agent_docs/`, or `.agents/rules/` without first reading this log and appending a new entry.**

Every policy change MUST prevent pendulum swings (where Session $N$ adds a rule, Session $N+1$ removes it because of friction, and Session $N+2$ repeats Session $N$'s bug). Each entry requires:

- **ID & Date:** `POL-YYYYMMDD-##` and associated Linear issue (`SUSHI-###`) or session.
- **Target Files & Rule:** Exact document(s) and section(s) changed.
- **Prior State & Why It Existed:** What the rule was before, and what failure mode it was originally protecting against.
- **Observed Friction / Failure Evidence:** Concrete inefficiency (token bloat, slow validation, false-positive blocker) or escaped defect observed in practice.
- **Compelling Argument & Nuanced Synthesis:** Why the updated rule resolves the new friction *while still preventing the original failure mode*.
- **Validation Signal:** How future sessions will verify the refinement improved efficiency or quality.

---

## 3. Policy Evolution History

### `POL-20261022-01` — Local Storage & `platformdirs` Architecture Guardrails
- **Date:** 2026-10-22
- **Target Files:** `AGENTS.md`, `agent_docs/storage-and-config-architecture.md`, `agent_docs/NAVIGATION.md`, `agent_docs/backend-ipc-rules.md`
- **Prior State & Why It Existed:** Persistence rules in `backend-ipc-rules.md` stated only to "use existing filesystem helpers and preserve atomic writes," without specifying OS directory resolution, SQLite path portability, config default merging, or temp directory cleanup.
- **Observed Friction / Failure Evidence:** Without explicit directory zone rules, agents risk writing configs, SQLite files, or temp artifacts relative to `os.getcwd()` / `__file__` (which breaks in write-protected OS install directories like `C:\Program Files\Sushi`), storing non-portable absolute paths in `sushi.db`, or leaving orphaned session temp files on crash.
- **Compelling Argument & Nuanced Synthesis:** Codifying the 4-zone `platformdirs` layout (`APP_NAME = "Sushi"`, `APP_AUTHOR = "are.we"`), relative-only DB paths, Defaults + Merge Override config loading, and `Sushi_Session` startup temp sweeps makes portability and crash-safe cleanup a deterministic checklist item rather than an ad-hoc decision.
- **Validation Signal:** Zero occurrences of `os.getcwd()` / `__file__` for mutable data, zero absolute paths written into `sushi.db`, and resilient config loading on schema additions.

### `POL-20261022-02` — High-Discipline Engineering System, Linear/Git Rigor, SOLID/Thermo-Nuclear Gates, Subagent Tiering & Compounding Loop
- **Date:** 2026-10-22
- **Target Files:** `AGENTS.md`, `agent_docs/NAVIGATION.md`, `agent_docs/README.md`, `agent_docs/issue_execution_sop.md`, `agent_docs/git_guidelines.md`, `agent_docs/codebase-health.md`, `agent_docs/subagent-and-context-policy.md`, `agent_docs/policy_evolution_log.md`, `.compound-engineering/config.yaml`
- **Prior State & Why It Existed:** `agent_docs/` provided lightweight checklists for basic layering and safety, while `build_docs/PROJECT_BOARD.md` noted Linear migration. However, there was no unified contract connecting Linear issue lifecycles, Git branch topology (`main` vs. `feat/*` vs. `exp/*`), commit sizing, SOLID/file-size caps (`thermonuclear_code-review.md`), `/ce-*` workflows, subagent model tiering, or non-memoryless policy evolution.
- **Observed Friction / Failure Evidence:** As Sushi scales across Svelte 5, Rust WASM, and Python, loose workflow boundaries lead to: (1) untracked scope creep and mixed refactors/features in large commits, (2) spaghetti branching and >1k-line files, (3) orchestrator context bloat from reading too many files directly instead of delegating to `flash_lite`/`flash` subagents, and (4) memoryless rule tweaks across sessions.
- **Compelling Argument & Nuanced Synthesis:**
  1. **Progressive Context Routing** keeps initial context under ~150 lines (`AGENTS.md` + `NAVIGATION.md`) and loads only task-relevant guardrails.
  2. **Linear + Git Coupling** separates work tracking (`SUSHI-###` states and scope boundaries) from code history (branch isolation for `exp/*` vs. `feat/*`, 50–250 LOC atomic commits, strict merge gates).
  3. **Clean Code + Thermo-Nuclear Review** enforces hard structural ceilings (Svelte <= 250 LOC, Rust `engine.rs` methods <= 20 LOC, repo-wide <= 1,000 LOC, SOLID boundaries, mandatory tests) *before* code is considered merge-ready.
  4. **Subagent Tiering** routes menial search/log/boilerplate work to `flash_lite`/`flash` with strict output contracts, preserving primary reasoning capacity.
  5. **Dual Compounding (`/ce-compound` + this log)** ensures technical discoveries land in `build_docs/permanent/solutions/` and workflow adjustments record their full historical rationale here.
- **Validation Signal:** Every commit maps to a `SUSHI-###` issue and stays atomic; zero files cross size caps without decomposition; menial searches use `flash`/`flash_lite` subagents; future policy edits append to this log with counterfactual justification.

### `POL-20261022-03` — Monorepo Directory Storytelling, Cross-Runtime Naming Symmetry, and Multi-Level Documentation Standards
- **Date:** 2026-10-22
- **Target Files:** `AGENTS.md`, `agent_docs/architecture-rules.md`, `agent_docs/codebase-health.md`, `agent_docs/NAVIGATION.md`, `agent_docs/packs/sushi-engineering/core-guardrails.md`
- **Prior State & Why It Existed:** `architecture-rules.md` defined downward dependency flow and migration safety, while `.agents/rules/architecture-and-standards.md` had brief naming bullets. However, there were no explicit guidelines for monorepo folder storytelling (how directory trees guide navigation across Svelte, Rust, and Python), no comprehensive docstring contract explaining cross-module dependencies, and no standard requiring general subsystem documentation to explain component connections.
- **Observed Friction / Failure Evidence:** In a polyglot monorepo (`src/`, `src-tauri/src/`, `src-tauri/src-python/sushi/`, `Canvas/canvas-engine/`), inconsistent folder nesting, catch-all `utils/`/`helpers/` folders, asymmetric naming across IPC boundaries, and missing dependency docstrings cause developers and new agents to get lost when tracing how a UI component connects to Python services, SQLite, or the Rust WASM engine.
- **Compelling Argument & Nuanced Synthesis:**
  1. **Screaming Monorepo Structure & 1:1 Layer Symmetry (`architecture-rules.md`):** Enforcing domain-sliced directories (`features/<domain>` $\leftrightarrow$ `ipc/clients/<domain>.ts` $\leftrightarrow$ `ipc/commands/<domain>.py` $\leftrightarrow$ `domains/<domain>/`) and banning catch-all folders makes the file tree self-navigating before any майбутній folder restructuring.
  2. **Intent-Revealing Cross-Runtime Naming (`codebase-health.md`):** Standardizing symmetric names across TypeScript, Python, and Rust (`saveCanvasBlock` $\leftrightarrow$ `save_canvas_block_cmd` $\leftrightarrow$ `CanvasService`) eliminates cognitive translation cost when jumping across layers.
  3. **Dependency-Aware Docstrings & Living Component Docs (`codebase-health.md` & `architecture-rules.md`):** Requiring module header docstrings (role + upstream/downstream connections), rich public interface docstrings (inputs, outputs, side effects, coordinate spaces, failure modes), and same-PR updates to `documentation/` guarantees both code-level and high-level architectural legibility.
- **Validation Signal:** New files and moves follow vertical domain symmetry with zero new `misc/`/`helpers/` dumping grounds; all new modules and public methods include dependency-aware docstrings; subsystem changes update `documentation/` with clear component connection maps.
