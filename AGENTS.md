# Sushi Agent Instructions

This file is the entry point for all coding agents working in **Sushi**. Keep it in active memory and use [`agent_docs/NAVIGATION.md`](agent_docs/NAVIGATION.md) to load only the narrowest task-relevant guardrails.

## Prime Directive

Scale Sushi with strict engineering discipline, zero spaghetti growth, and high token efficiency. Understand the affected workflow, track every change against Linear (`SUSHI-###`) and atomic Git commits, preserve local-first data safety, enforce SOLID and [`thermonuclear_code-review.md`](agent_docs/thermonuclear_code-review.md) standards, and compound durable learnings.

## Start Every Non-Trivial Task (Progressive Context Protocol)

1. **Check Git & Worktree:** Run `git status --short --branch` and preserve any unrelated user changes.
2. **Route Context (No Bloat):** Read [`agent_docs/NAVIGATION.md`](agent_docs/NAVIGATION.md) and load **only** the 1–3 Tier 1 guardrails for your task ([`agent_docs/subagent-and-context-policy.md`](agent_docs/subagent-and-context-policy.md)).
3. **Align on Linear & Prior Learnings:** Check or create/update the active `SUSHI-###` Linear issue (`linear-mcp-server`, Team `Sushi`) and scan `build_docs/permanent/solutions/` for prior learnings ([`agent_docs/issue_execution_sop.md`](agent_docs/issue_execution_sop.md)).
4. **Delegate Menial Reconnaissance:** Use `flash_lite` / `flash` subagents for wide file searches, log scraping (`debug_trace.log`), or mechanical checks so the main context stays lean ([`agent_docs/subagent-and-context-policy.md`](agent_docs/subagent-and-context-policy.md)).
5. **Select Execution Mode:** Choose explicitly between **Explore** (`/ce-brainstorm`), **Plan** (`/ce-plan` + `Interface Before Implementation`), **Experiment** (`exp/SUSHI-###-*` + `/ce-prototype`), **Execute** (`/ce-work`), **Review** ([`thermonuclear_code-review.md`](agent_docs/thermonuclear_code-review.md) + `/ce-code-review`), and **Compound** (`/ce-compound`).
6. **Validate, Self-Review & Compound:** Run focused validation ([`agent_docs/testing-validation.md`](agent_docs/testing-validation.md)), pass the Thermo-Nuclear review bar, commit atomically ([`agent_docs/git_guidelines.md`](agent_docs/git_guidelines.md)), and record non-obvious technical learnings (`/ce-compound`) or policy refinements ([`agent_docs/policy_evolution_log.md`](agent_docs/policy_evolution_log.md)).

## Project Shape

Sushi is a local-first notes app built with:

- **SvelteKit / Svelte 5 + TypeScript** in `src/`.
- **Tauri v2 / Rust shell** in `src-tauri/src/`.
- **Embedded Python backend** in `src-tauri/src-python/sushi/`.
- **WASM canvas engine** in `Canvas/canvas-engine/`.
- **Canonical product docs** in `documentation/`.
- **Engineering memory, plans & `/ce-compound` solutions** in `build_docs/permanent/` (configured in `.compound-engineering/config.yaml`).

## Hard Rules

- **User Work Protection:** Never discard, reset, clean, or overwrite user changes without explicit approval.
- **Linear + Git Discipline:** Track work in Linear (`SUSHI-###`) and code history in Git ([`agent_docs/git_guidelines.md`](agent_docs/git_guidelines.md)). Never commit directly to `main` for features or experiments; isolate spikes on `exp/SUSHI-###-*` and features on `feat|fix|refactor/SUSHI-###-*`. Keep commits atomic (~50–250 LOC) with `<type>(SUSHI-###): <summary>` messages. Never scope-creep an active branch—log out-of-scope discoveries as separate Linear issues.
- **SOLID, Clean Code & Size Ceilings:** Enforce strict downward dependencies (`Components -> Typed IPC Clients -> IPC Commands -> Application Services -> Domain Modules -> Infrastructure`). Keep Svelte components <= 250 lines, Rust `engine.rs` methods <= 20 lines, Python IPC command handlers thin (zero business logic), and **never push any file past 1,000 lines** ([`agent_docs/codebase-health.md`](agent_docs/codebase-health.md), [`agent_docs/thermonuclear_code-review.md`](agent_docs/thermonuclear_code-review.md)).
- **Monorepo Folder Symmetry, Naming & Documentation:** Organize directories by vertical domain slice (`src/lib/features/<domain>` $\leftrightarrow$ `src/lib/ipc/clients/<domain>.ts` $\leftrightarrow$ `sushi/ipc/commands/<domain>.py` $\leftrightarrow$ `sushi/domains/<domain>/`) so the folder tree tells a clear story and never uses catch-all `misc/`/`helpers/` folders ([`agent_docs/architecture-rules.md`](agent_docs/architecture-rules.md)). Use symmetric, intent-revealing names across TypeScript, Python, and Rust, write dependency-aware module and interface docstrings (`Interface Before Implementation`), and keep `documentation/` updated when component connections change ([`agent_docs/codebase-health.md`](agent_docs/codebase-health.md)).
- **Zero Untested Behavioral Code:** Every new service method, domain rule, migration, or bug fix must ship with automated unit/regression tests covering happy and failure/boundary paths in the same commit.
- **Storage, Paths & Configs:** Whenever touching file paths, SQLite (`sushi.db`), `config.json`, `feature_flags.json`, media attachments, caches, or temp files, obey [`agent_docs/storage-and-config-architecture.md`](agent_docs/storage-and-config-architecture.md): never write mutable data to the installation/working directory (`os.getcwd()` / `__file__`), resolve OS paths via `platformdirs` (`APP_NAME = "Sushi"`, `APP_AUTHOR = "are.we"`), store only relative paths in `sushi.db`, use the Defaults + Merge Override pattern for configs/flags, and enforce automatic/startup temp cleanup.
- **Contract & Format Stability:** Do not change persisted note, canvas, PDF, settings, or IPC payload formats casually. If a format changes, add migration and compatibility coverage.
- **Subagent Model Tiering:** Offload bounded searches, `debug_trace.log` filtering, and repetitive boilerplate to `flash_lite` or `flash` subagents with strict output contracts; reserve `inherit` / `pro` for complex multi-layer reasoning and Thermo-Nuclear reviews ([`agent_docs/subagent-and-context-policy.md`](agent_docs/subagent-and-context-policy.md)).
- **Non-Memoryless Policy Evolution:** Never modify `AGENTS.md`, `agent_docs/`, or `.agents/rules/` without first reading [`agent_docs/policy_evolution_log.md`](agent_docs/policy_evolution_log.md) and appending a causal entry explaining why the prior rule existed, what friction occurred, and why the refinement solves both.

## Validation Expectations

Use the focused validation matrix in [`agent_docs/testing-validation.md`](agent_docs/testing-validation.md). Common commands include:

```powershell
npm run check
npm run build
uv run --project src-tauri python ../scripts/check_architecture.py
uv run --project src-tauri python -m unittest discover -s tests
cargo check --manifest-path src-tauri/Cargo.toml
```

Run only what is relevant and practical for the change. If a command cannot run because of environment, dependency, sandbox, or unrelated baseline failures, state that clearly.

## Final Response

End with:

- What changed (and associated `SUSHI-###` Linear issue if applicable).
- Files or areas changed.
- Validation and Thermo-Nuclear self-review results.
- Compound learnings captured (`/ce-compound` / `policy_evolution_log.md`) or skipped reason.
- Skipped checks or remaining risk.
