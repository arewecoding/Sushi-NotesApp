# Agent Docs Navigation

Read the smallest set that covers the task. Do not load every doc by default.

## Always Read

For any non-trivial code change:

- `codebase-health.md`
- `testing-validation.md`

For Git operations:

- `git_guidelines.md`

For substantial or multi-phase work:

- `issue_execution_sop.md`

## Task Routing

| Task | Read |
|---|---|
| UI revamp, layout, components, styling, stores | `frontend-rules.md`, `codebase-health.md`, `testing-validation.md` |
| Python backend, note/vault/PDF/search/chat/agent behavior | `backend-ipc-rules.md`, `architecture-rules.md`, `testing-validation.md` |
| IPC payloads or command names | `backend-ipc-rules.md`, `frontend-rules.md`, `architecture-rules.md`, `testing-validation.md` |
| Rust/Tauri shell, capabilities, build, bundling | `backend-ipc-rules.md`, `architecture-rules.md`, `testing-validation.md` |
| Canvas engine or WASM canvas UI | `frontend-rules.md`, `architecture-rules.md`, `testing-validation.md` |
| Refactor or file moves | `architecture-rules.md`, `codebase-health.md`, `testing-validation.md` |
| Bug fix | `codebase-health.md`, `testing-validation.md`, plus the area doc |
| Documentation-only change | `README.md`, this file, and the target documentation area |

## Local Context To Inspect

Before editing, inspect the closest relevant code and current docs:

- Project overview: `build_docs/permanent/project/PROJECT_OVERVIEW.md`
- Target organization: `build_docs/permanent/architecture/target-code-organization.md`
- Backend architecture: `documentation/backend-architecture.md`
- Build memory rules: `build_docs/README.md`
- Package scripts: `package.json`
- Python package config: `src-tauri/pyproject.toml`
- Rust crate config: `src-tauri/Cargo.toml`

## Current Code Areas

| Area | Primary Paths |
|---|---|
| App shell | `src/lib/app/`, `src/routes/` |
| Feature UI | `src/lib/features/` |
| Shared frontend UI/state | `src/lib/shared/` |
| IPC clients | `src/lib/ipc/clients/` |
| Canvas frontend/WASM integration | `src/lib/canvas/`, `Canvas/canvas-engine/` |
| Python IPC commands | `src-tauri/src-python/sushi/ipc/commands/` |
| Python application services | `src-tauri/src-python/sushi/application/` |
| Python domains | `src-tauri/src-python/sushi/domains/` |
| Python infrastructure | `src-tauri/src-python/sushi/infrastructure/` |
| Rust shell | `src-tauri/src/` |
| Tests | `src-tauri/tests/` |

