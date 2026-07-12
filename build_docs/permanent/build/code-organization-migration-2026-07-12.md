# Code Organization Migration

- Date: 2026-07-12
- Status: Complete
- Issues: SUSHI-013 through SUSHI-018
- Branch: `refactor/sushi-code-organization`

## Outcome

The backend now separates IPC, business domains, and infrastructure. The
frontend groups application state, feature-local components/stores, shared UI,
and typed IPC clients explicitly. The Rust desktop shell separates Tauri
builder configuration from embedded-Python environment resolution.

## Commits

| Commit | Change |
|---|---|
| `ac5f438` | Split 46 IPC commands into eleven domain modules and add architecture guardrails |
| `69d3487` | Extract the PDF domain |
| `b0d4964` | Extract the RAG domain |
| `efce93a` | Integrate and extract the agent domain across backend and frontend |
| `8ed9184` | Extract notes, vault, and filesystem packages |
| `0cfb4b8` | Reorganize the frontend into feature slices |
| `b5e447a` | Separate Rust bootstrap modules and record the canvas decision |

## Compatibility strategy

Historical Python modules remain as small import facades. This keeps existing
imports stable while new work can import domain implementations directly. The
facades should be removed only after a repository-wide migration and an
explicit deprecation period.

Frontend imports were updated atomically because Svelte components do not have
an equally safe transparent-module facade. Static tests prevent reintroducing
the old `components`, `stores`, `client`, and `editor` import paths.

## Verification

- Static architecture checker: 46 unique IPC commands and no dependency-rule
  violations.
- Python unittest discovery: 10 tests passing after the frontend migration.
- Python bytecode compilation: passing for production and test packages.
- Cargo check with `pytauri/standalone`: passing with the workspace virtual
  environment supplied to PyO3.
- Svelte check: every moved module resolves. The remaining result is 25 errors
  and 23 warnings in pre-existing canvas typings, debug-route globals, and UI
  accessibility/reactivity diagnostics. These remain tracked by SUSHI-004.

## Follow-up boundaries

- New backend code belongs directly in its domain package; compatibility
  facades receive no new behavior.
- Cross-domain workflows belong in application coordinators or typed events.
- New frontend feature state stays with its feature unless it is genuinely
  application-wide or shared.
- The canvas crate remains flat until a nested group creates a meaningful API or
  test boundary.
