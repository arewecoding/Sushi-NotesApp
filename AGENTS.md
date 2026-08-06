# Sushi Agent Instructions

This file is the entry point for coding agents working in Sushi. Keep it short:
use it to route into the focused docs in `agent_docs/`.

## Prime Directive

Protect codebase health while making small, useful progress. Understand the
affected workflow, preserve local-first data safety, keep IPC contracts stable,
and validate changes with the narrowest meaningful checks before reporting done.

## Start Every Non-Trivial Task

1. Run `git status --short --branch` and preserve unrelated user changes.
2. Read `agent_docs/NAVIGATION.md`.
3. Read the task-specific docs it routes to.
4. Inspect the current code before proposing or editing.
5. Make the smallest coherent change in the right layer.
6. Run focused validation and report any skipped checks honestly.

## Project Shape

Sushi is a local-first notes app built with:

- SvelteKit/Svelte 5 and TypeScript in `src/`.
- Tauri v2/Rust shell in `src-tauri/src/`.
- Embedded Python backend in `src-tauri/src-python/sushi/`.
- WASM canvas engine in `Canvas/canvas-engine/`.
- Canonical product docs in `documentation/`.
- Engineering memory and architecture records in `build_docs/`.

## Hard Rules

- Do not discard, reset, clean, or overwrite user changes without explicit
  approval.
- Do not change persisted note, canvas, PDF, settings, or IPC payload formats
  casually. If a format changes, add migration and compatibility coverage.
- Keep Python IPC command handlers thin. Business logic belongs in application
  or domain services.
- Keep frontend routes thin. Feature behavior belongs under
  `src/lib/features/`, shell state under `src/lib/app/`, shared UI under
  `src/lib/shared/`, and command strings inside `src/lib/ipc/clients/`.
- Keep Rust/Tauri shell code thin unless the change is specifically about
  bootstrap, windowing, capabilities, or bundled runtime behavior.
- Treat filesystem paths, model output, note content, PDFs, and vault data as
  untrusted input at boundaries.
- Prefer existing dependencies, components, stores, IPC clients, and service
  patterns over introducing new abstractions.

## Validation Expectations

Use the focused validation matrix in `agent_docs/testing-validation.md`.
Common commands include:

```powershell
npm run check
npm run build
uv run --project src-tauri python ../scripts/check_architecture.py
uv run --project src-tauri python -m unittest discover -s tests
cargo check --manifest-path src-tauri/Cargo.toml
```

Run only what is relevant and practical for the change. If a command cannot run
because of environment, dependency, sandbox, or unrelated baseline failures,
state that clearly.

## Final Response

End with:

- What changed.
- Files or areas changed.
- Validation run and results.
- Skipped checks or remaining risk.

