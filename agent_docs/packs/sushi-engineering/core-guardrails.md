---
title: "Sushi Engineering Discipline & Architecture Guardrails"
applies_when:
  - "implementing features, bug fixes, or refactors across Svelte, Rust WASM, or Python"
  - "planning multi-step tasks, creating commits, organizing folders, or reviewing code"
---

# Sushi Core Engineering Pack

- **Downward Layering & 1:1 Folder Symmetry:** Follow strict downward dependencies (`Components -> Typed IPC Clients -> IPC Commands -> Application Services -> Domain Modules -> Infrastructure`) and vertical domain slicing (`src/lib/features/<domain>` <-> `src/lib/ipc/clients/<domain>.ts` <-> `sushi/ipc/commands/<domain>.py` <-> `sushi/domains/<domain>/`). Never create catch-all `misc/` or `helpers/` folders (`agent_docs/architecture-rules.md`).
- **Naming & Docstrings:** Use symmetric, intent-revealing names across TypeScript, Python, and Rust (`saveCanvasBlock` <-> `save_canvas_block_cmd` <-> `CanvasService`). Document module headers (responsibility + upstream/downstream connections) and public interfaces (`Interface Before Implementation`: inputs, outputs, side effects, coordinate spaces, failure modes), and keep `documentation/` in sync (`agent_docs/codebase-health.md`).
- **Size & Maintainability Ceilings:** Keep Svelte components <= 250 lines, Rust `engine.rs` dispatchers <= 20 lines per method, and never push any file over 1,000 lines (`agent_docs/thermonuclear_code-review.md`).
- **Local-First Storage Hygiene:** Resolve all mutable paths via `platformdirs` (`APP_NAME = "Sushi"`, `APP_AUTHOR = "are.we"`) and store only relative paths in `sushi.db` (`agent_docs/storage-and-config-architecture.md`).
- **Linear + Atomic Git Commits:** Track all non-trivial work against a `SUSHI-###` Linear issue and commit in small, atomic, tested units (`agent_docs/git_guidelines.md`).
