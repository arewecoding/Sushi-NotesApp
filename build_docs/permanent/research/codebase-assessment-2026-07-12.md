# Codebase Assessment and Improvement Recommendations

- Date: 2026-07-12
- Status: Permanent research artifact
- Related issues: SUSHI-001 through SUSHI-011
- Scope: Svelte frontend, PyTauri/Python backend, Rust/Tauri shell, WASM
  canvas, repository organization, documentation, and build workflow

## Executive assessment

Sushi is an ambitious local-first notes application with a sound high-level
direction. Its frontend-to-backend dependency flow is understandable, the
`.jnote` storage model is transparent, and the separation among Svelte, Python,
Rust, and WASM is defensible. The largest risk is that feature breadth has grown
faster than testing, security controls, and repository discipline.

The next phase should prioritize reliability and consolidation before adding
major features.

## Strengths

- Clear intended layering: components → IPC clients → commands → services →
  filesystem/database.
- Local-first, portable note files rather than opaque application storage.
- Thoughtful handling of autosave, filesystem watching, external edits, and
  self-write echo suppression.
- Intentional DOM ownership for `contenteditable` blocks to avoid caret loss
  and keystroke-driven rerenders.
- Useful product capabilities already represented by distinct subsystems:
  notes, PDF, canvas, search/RAG, and agents.
- Substantial internal architecture and implementation documentation.

## Prioritized findings

### P0 — Secure rendered Markdown and model output

User-controlled note content is processed by `marked` and assigned to
`innerHTML`. Chat output is also rendered with Svelte's raw HTML mechanism.
Generated link spans interpolate display and attribute values that are not all
consistently escaped. This creates a WebView HTML-injection risk.

Recommended work:

1. Disable raw Markdown HTML unless it is an explicit product requirement.
2. Sanitize the final HTML with an allowlist-based, maintained sanitizer.
3. Escape every value inserted into generated HTML text and attributes.
4. Validate URL schemes for external links.
5. Add adversarial tests for event-handler attributes, dangerous URLs,
   malformed HTML, link labels, KaTeX input, and model responses.

Tracking: SUSHI-001.

### P1 — Protect user data with automated tests

Production frontend and backend paths lack a sufficient colocated automated
test suite. For a notes application, persistence failures are more damaging
than ordinary visual defects.

Start with tests for atomic save/recovery, interrupted writes, note switching
during debounce, shutdown flush, watcher echo suppression, external edits,
move/rename/duplicate operations, ID collisions, and vault-boundary/path
validation.

Tracking: SUSHI-002.

### P1 — Add pull-request quality gates

The current GitHub workflow focuses on packaging releases. It does not first
enforce frontend checking, backend tests/types, Rust/WASM tests, or formatting.
Recorded Svelte output reports one error and twenty-one warnings across ten
files. A fresh frontend check during this assessment was prevented by the
managed execution sandbox failing to resolve the host workspace path, so those
saved results still require local regeneration.

Tracking: SUSHI-003 and SUSHI-004.

### P1 — Clarify repository boundaries

Production source lives alongside prototype implementations, exported frontend
copies, patch scripts, diagnostic output, temporary replicas, and generated
environments. This makes broad tooling slow and makes the authoritative
implementation less obvious.

Classify every top-level area as production, test fixture, documentation,
experiment, generated artifact, or archive. Remove or isolate duplicates after
confirming that no unique behavior is lost.

Tracking: SUSHI-005.

### P1 — Replace runtime callback monkey-patching

Application startup replaces the vault watcher's callback to attach RAG
incremental indexing. This hides coupling and makes ordering, exception
isolation, shutdown, and unit testing harder.

Introduce an explicit subscriber interface or typed domain events such as
`NoteSaved`, with VaultService remaining responsible for publishing changes.

Tracking: SUSHI-006.

### P1 — Isolate optional startup services

Vault, RAG, PDF, and agent services are initialized on the startup path before
the application reports readiness. Core editing should remain usable when an
embedding provider, credentials, FAISS, PDF support, network access, or agent
initialization fails.

Initialize the vault/editor first, start optional services independently, and
expose typed health states to the frontend.

Tracking: SUSHI-007.

### P1 — Make configuration portable and observable

The Python entry point retains an absolute developer-machine vault fallback,
duplicates `_CONFIG_DIR` assignment, and silently ignores settings parsing
failures. Use a platform-appropriate data/documents directory, a typed settings
model, explicit validation, and visible but non-fatal error reporting.

Tracking: SUSHI-008.

### P2 — Reduce responsibility concentration

The command module, vault orchestration, large Svelte editing components, and
interacting global stores concentrate many responsibilities. Split by behavior
and domain—notes, tree, search, PDF, canvas, RAG, agents—where each extraction
creates an independently testable boundary. Avoid line-count-only refactors.

Tracking: SUSHI-009.

### P2 — Improve documentation and toolchain consistency

The root README remains mostly template content and contains encoding damage.
Python version requirements differ between workspace configuration, the Tauri
package, and release CI. Local scripts use npm terminology while CI installs
with pnpm.

Document one supported development workflow and make constraints consistent.

Tracking: SUSHI-010 and SUSHI-011.

## Recommended execution order

1. SUSHI-001 — rendering security.
2. SUSHI-002 — data-integrity tests.
3. SUSHI-003 and SUSHI-004 — CI and current diagnostics.
4. SUSHI-005 and SUSHI-010 — repository and documentation clarity.
5. SUSHI-006 and SUSHI-007 — backend events and startup resilience.
6. SUSHI-008, SUSHI-009, and SUSHI-011 — configuration, boundaries, and
   toolchain consolidation.

## Verification performed during assessment

- Read the architecture and repository standards.
- Inspected core frontend rendering, stores, Python startup, command/service
  organization, package manifests, ignore rules, and release workflow.
- Reviewed tracked files and existing working-tree state without modifying the
  user's in-progress code.
- Compiled the Python package with `compileall` successfully.
- Attempted `npm run check`; execution was blocked by the managed filesystem
  sandbox before Svelte tooling could start.

This document records the initial assessment. Implementation status belongs in
`build_docs/PROJECT_BOARD.md`; completed work should update or supersede the
relevant findings here rather than silently making this record inaccurate.
