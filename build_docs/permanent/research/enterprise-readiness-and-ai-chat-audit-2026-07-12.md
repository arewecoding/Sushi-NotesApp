# Enterprise Readiness and AI Chat Audit

- Date: 2026-07-12
- Status: Permanent research artifact
- Scope: Python/PyTauri backend, AI and RAG, Svelte frontend, Rust/Tauri
  shell, WASM canvas, testing, delivery, security, and operations
- Related issues: SUSHI-001 through SUSHI-011 and SUSHI-020 through
  SUSHI-032

## Executive decision

Sushi is not production-ready yet. The earlier package reorganization created
useful domain boundaries, but runtime behavior, test depth, configuration, and
delivery controls still lag behind the product surface.

The AI panel is the clearest example. The screenshot failure is caused by a
real dependency incompatibility, but repairing that exception alone would not
make the chatbot correct: query traffic bypasses the RAG service, the agent has
no note tools or conversation memory, Settings configures a different service,
and backend failures are returned as successful IPC responses.

The next work must therefore proceed in this order:

1. remove exposed credentials and establish one secure AI configuration;
2. fix production path/resource resolution and dependency reproducibility;
3. introduce one tested chat application boundary backed by actual retrieval;
4. repair RAG index integrity and concurrency;
5. consolidate diagnostics and require one pre-start verification gate; and
6. harden the desktop boundary, chat UX, accessibility, and UI system.

## Evidence collected

The audit combined three independent read-only reviews (backend/AI,
frontend/UI, and platform/quality), direct source inspection, the supplied
failure screenshot, local dependency inspection, and executable baseline
checks.

| Check | Result on 2026-07-12 | Meaning |
|---|---|---|
| `python -m unittest discover -s src-tauri/tests -v` | 12 passed | Static architecture smoke tests pass; behavior is largely untested |
| `uv lock --check` | Failed | `src-tauri/pyproject.toml` and `uv.lock` disagree |
| `uv pip check --python .venv/Scripts/python.exe` | Failed | Installed Sushi metadata expects a different Agents SDK version |
| `pnpm check` | Failed: 21 errors, 23 warnings in 18 files | Frontend is not type/a11y clean |
| standalone `cargo check` | Passed | Rust/PyO3 bootstrap compiles with an explicit Python interpreter |
| canvas `cargo test` | Passed with 0 tests | Canvas compiles, but the result proves no behavior |
| `cargo fmt --all -- --check` | Failed | The authoritative worktree is not Rust-format clean |
| Clippy with warnings denied | Failed with 7 canvas errors | Rust lint is not release-clean |
| release workflow inspection | No pre-package verification | Packaging can begin without repository quality gates |

The current frontend errors include duplicate canvas state, missing object
fields, nullable state misuse, a PDF function-arity mismatch, and missing Tauri
window types. The warnings include accessibility and Svelte reactivity issues.
The canvas submodule is user-modified, so its current failures are evidence to
track, not changes to discard or overwrite.

## AI chatbot root-cause analysis

### Actual request path

```text
ChatPanel
  -> ragStore.sendRagQuery
  -> ragApiClient.ragQuery
  -> PyTauri command rag_query
  -> AgentService
  -> OrchestratorAgent
  -> OpenAI-compatible Gemini endpoint
```

Index build and health take a different path:

```text
ChatPanel
  -> rag_build_index / rag_status
  -> RAGService
  -> RAGPipeline
```

This split explains why the screenshot can show a green knowledge-engine dot
while the query fails. RAG health is not chat health.

### Immediate exception

The embedded environment contains `openai-agents 0.18.0`, `openai 2.45.0`, and
Pydantic `2.13.4`. OpenAI Python 2.45 requires
`InputTokensDetails.cache_write_tokens`, while Agents SDK 0.18.0 has conversion
paths that construct the model with only `cached_tokens`. This produces the
validation error shown in the screenshot.

The repository lockfile is older still: it resolves `openai-agents 0.17.3`.
The project constraint, lockfile, virtual environment, and embedded Python are
therefore four potentially different dependency states.

Upstream Agents SDK 0.18.2 contains compatibility helpers specifically for
OpenAI Python 2.44 and 2.45+. The fix must update and verify the lock and both
runtime environments rather than patching installed site-packages.

### Functional failures that remain after the SDK exception

- `rag_query` calls `AgentService`, not `RAGService`.
- The orchestrator declares `tools=[]` and `handoffs=[]`; it cannot read notes.
- Only the current message reaches the model. `session_id` does not load or
  persist conversation history.
- The Settings UI writes the Google credential and model to RAG configuration,
  while the agent reads separate `AGENT_SYSTEM_OPENAI__*` settings.
- The backend reports a non-RAG answer as `rag_enabled=True` with an
  `orchestrator` strategy and zero retrieved blocks.
- Exceptions are copied into a nominally successful response and displayed to
  the user verbatim.
- The response has no typed citations or source identifiers, so grounding
  cannot be verified.

## Prioritized findings

### P0 - Security and release blockers

1. **Credentials are exposed in local plaintext and one default is tracked.**
   A live-looking API credential first appears in tracked Python source in
   commit `efce93a`; another plaintext credential exists in the ignored local
   RAG config. Remove credentials from active source/defaults, ensure logs and
   tests never reproduce them, migrate persistence behind a secret-store port,
   and revoke/rotate every exposed value externally. Git history cleanup is a
   separate owner-approved operation because it rewrites shared history.
2. **Packaged configuration resolves to the embedded Python installation.**
   `_CONFIG_DIR` is derived from the installed package, while config templates
   are not bundled there. A production build can start without RAG defaults,
   attempt to write settings into a read-only install directory, and fall back
   to one developer's absolute Windows vault. Resolve OS config/data/log paths
   through Tauri, copy non-secret defaults on first run, and test an installed
   layout.
3. **The AI runtime is not reproducible.** The declared dependency, lockfile,
   development environment, and embedded environment disagree. Add lock
   freshness and installed-package checks.
4. **The chat capability is falsely represented.** The UI promises answers
   from notes, but the query service has no retrieval capability.
5. **The frontend quality gate is red.** A production build must not be treated
   as releasable while type and accessibility diagnostics fail.
6. **Rendered note/model content is not fully secured.** The earlier
   SUSHI-001 finding remains a WebView injection risk and stays P0.

### P1 - Data integrity, reliability, and operability

- Full RAG rebuild appends embeddings instead of proving an idempotent
  replacement, increasing vector count and API cost on repeated builds.
- Build statistics use inconsistent names (`notes_processed` versus
  `notes_indexed`), so successful builds can report zero notes.
- Persisted graph state is not loaded on startup, and daemon incremental
  updates bypass the graph-refresh path.
- FAISS mutation can race among rebuild, daemon update, save, and compaction.
- Chat has no timeout, cancellation, retry classification, input bound, or
  stale-response protection.
- Clearing a conversation during an in-flight request can append the old
  response to the new session.
- The composer can query while index building is active, and failed drafts are
  discarded.
- Logging is duplicated across a rotating JSON log, an unbounded text log, and
  an unbounded current-directory debug log. Default source labeling can mark
  non-RAG events as `RAG_ENGINE`.
- Backend code contains many broad exception catches and several silent
  settings/configuration failures.
- Tauri has no CSP, asset protocol scope is `**`, and broad default plugin
  permissions are granted to the main window. These require least-privilege
  capabilities and a restrictive, tested CSP.
- The release workflow packages without dependency, Python, frontend, Rust,
  behavior, archive-integrity, or packaged-startup checks. Toolchains and
  actions also float, and the Python runtime download is not checksum-verified.
- Core note persistence lacks atomic-save, interrupted-write, watcher,
  external-edit, shutdown-flush, and path-boundary test coverage.

### P2 - SOLID, maintainability, and product quality

- Importing a production domain triggers the Tauri composition root, preventing
  simple isolated tests and violating dependency inversion.
- `AgentService` depends on and stores `AppHandle` even though it does not use
  it.
- `RAGPipeline` constructs every database, provider, graph, indexer, router,
  and model itself; `RAGService` also owns configuration, lifecycle, search,
  indexing, logging setup, and watcher integration.
- The duplicate `GraphRAG Pipeline` tests target a prototype package instead of
  `sushi.domains.rag`.
- Frontend feature folders exist, but features import each other's internal
  stores instead of public APIs or application events.
- Several Svelte components remain 800-1,300 lines and mix orchestration,
  persistence, rendering, and keyboard behavior.
- IPC types are handwritten and not validated at runtime; documented and
  emitted RAG strategies have already drifted.
- The chat lacks accessible log/status semantics, labeled controls, keyboard
  tab behavior, meaningful error actions, citations, and a complete unavailable
  state.
- Global monospace typography, low-contrast metadata, ad hoc Tailwind strings,
  placeholder UI, and production debug overlays prevent a consistent design
  system.
- The root README contains binary/null-byte damage, tracked diagnostic output
  remains in the repository, and prototypes obscure authoritative source.
- Versions and toolchains are declared in several places without consistency
  checks; build scripts are not uniformly fail-fast, idempotent, or verified.

## SOLID assessment

| Principle | Current breach | Target rule |
|---|---|---|
| Single responsibility | RAG and large Svelte components own unrelated lifecycle, I/O, orchestration, and presentation concerns | Extract one behavior only when it creates an independently testable boundary |
| Open/closed | Provider and storage changes require editing concrete orchestration classes | Depend on narrow provider, retriever, history, clock, and ID interfaces |
| Liskov substitution | IPC success responses sometimes represent failures and strategy values drift from the declared contract | Use explicit success/error variants with validated invariants |
| Interface segregation | UI consumes broad global stores and services expose mixed search/index/config behavior | Publish small feature APIs and capability-specific health contracts |
| Dependency inversion | Domains import PyTauri/logging infrastructure and construct concrete SDK/provider classes | Keep the composition root at the edge and inject ports into application use cases |

SOLID compliance is not achieved by creating more folders. It is achieved when
business behavior can be exercised with in-memory fakes, infrastructure can be
replaced without changing the use case, and contracts make invalid states
unrepresentable.

## Target chat boundary

```text
Svelte ChatController
  -> typed ChatGateway (IPC adapter)
  -> ChatUseCase
       -> Retriever port --------> RAG adapter
       -> ConversationRepository -> SQLite/in-memory adapter
       -> CompletionProvider ----> Gemini/OpenAI-compatible adapter
       -> Clock/ID generator ----> platform adapters
  <- ChatResult(success | typed error, citations, metrics, run_id)
```

`ChatUseCase` must not import PyTauri, FAISS, a provider SDK, or UI models. The
Tauri setup function owns concrete construction and registration.

Minimum response invariants:

- success and failure are distinct typed outcomes;
- `grounded=true` requires at least one returned citation;
- retrieval counts match returned/context source sets;
- user messages never include raw stack traces, credentials, or provider
  payloads;
- every operation has a unique run/correlation ID; and
- session history is isolated and bounded.

## Test strategy and canonical gate

### Test layers

1. **Fast unit tests:** settings precedence, chat use case with fakes, session
   isolation, error mapping, index bookkeeping, redaction, and frontend state
   transitions.
2. **Contract tests:** Pydantic-to-TypeScript field aliases, IPC success/error
   variants, provider usage normalization, and serialized citations.
3. **Integration tests:** fixture vault retrieval, repeat-build idempotency,
   graph reload/incremental update, concurrent save/rebuild, and logging
   rotation/redaction.
4. **Desktop smoke tests:** embedded Python startup, managed-service health,
   note create/save/reopen, and one fake-provider grounded chat flow.
5. **Optional live-provider tests:** opt-in only, credential-gated, with strict
   timeout/cost controls. They must not be required for ordinary offline CI.

### Required pre-start/pre-release gate

The final `verify` entry point should fail fast and run, in order:

1. exact toolchain, secret, and repository-hygiene checks;
2. `uv lock --check`, frozen synchronization, and dependency validation;
3. Python format, lint, types, unit, and integration tests;
4. frontend format, lint, types, unit, and contract tests;
5. Rust format, Clippy, tests, and standalone check;
6. WASM/canvas tests;
7. production frontend build; and
8. offline installed-layout/embedded-Python desktop smoke tests.

`pnpm app:dev` should run this gate before `pnpm tauri dev` once the baseline is
green. CI must add a packaged-artifact test that launches with isolated app
state, waits for a structured ready event, exercises health and note CRUD, and
proves the installation directory remains unchanged.

## Implementation stages

### Stage A - Emergency security and production configuration

- SUSHI-020: remove exposed defaults, introduce secure secret storage, unify AI
  credential/model resolution, add regression tests, and request rotation.
- SUSHI-031: resolve platform config/data/log paths, copy non-secret defaults,
  migrate legacy files, and add installed-layout tests.
- SUSHI-021: pin the verified Agents SDK compatibility release, regenerate the
  lock, synchronize both Python environments, and add an offline usage-schema
  smoke test.

### Stage B - Truthful, grounded chat

- SUSHI-022: introduce the chat application boundary, route query/status/build
  through coherent capabilities, retrieve note context, and return typed errors
  and citations.
- SUSHI-023: add bounded durable sessions, unique run IDs, timeout,
  cancellation, retries, and correlation-aware tests.

### Stage C - RAG data integrity

- SUSHI-024: make rebuild idempotent/transactional, load and update graph state
  through one path, serialize index mutation, repair statistics, and test
  shutdown/recovery.

### Stage D - Diagnostics and enforced quality

- SUSHI-025: consolidate structured logging, rotation, source classification,
  redaction, correlation, crash handling, and support diagnostics.
- SUSHI-026: add the canonical local/CI preflight, deterministic build scripts,
  verified downloads, and packaged smoke test.
- SUSHI-030: separate import-safe domain code from the Tauri composition root.
- SUSHI-032: add CSP, narrow asset scope, and least-privilege capabilities.

### Stage E - Frontend correctness and product UX

- SUSHI-027: clear all current Svelte diagnostics and introduce frontend unit
  and contract tests.
- SUSHI-028: replace chat booleans with a testable state machine; add retry,
  cancel, settings, sources, safe Markdown, and accessible semantics.
- SUSHI-029: establish semantic design tokens and reusable UI primitives, then
  apply them to the chat and panel shell with visual regression coverage.

Existing SUSHI-001 through SUSHI-011 remain valid and are dependencies or
follow-ups rather than being superseded by this audit.

## Completion evidence required

The enterprise-readiness objective is complete only when all of the following
are proven by current-state evidence:

- no active source, fixture, artifact, config, or log contains exposed keys;
- every exposed credential has been rotated by its owner;
- an installed build reads/writes only supported OS app/vault locations;
- a fresh frozen setup reproduces the same dependency graph in development and
  embedded Python;
- a seeded-note desktop test returns a grounded answer with a valid citation;
- multi-turn sessions, timeouts, cancellation, and typed errors are covered;
- repeat index builds are idempotent and concurrency/recovery tests pass;
- logs are structured, bounded, redacted, correlated, and support-exportable;
- CSP, asset scope, and capabilities pass security tests;
- the canonical preflight and release workflow are green without skips;
- frontend checks report zero errors and zero warnings;
- persistence and watcher integrity tests pass; and
- chat/panel accessibility and visual regression checks pass.

## Upstream references

- OpenAI Agents SDK source and compatibility implementation:
  <https://github.com/openai/openai-agents-python/blob/main/src/agents/usage.py>
- OpenAI Agents SDK dependency policy:
  <https://github.com/openai/openai-agents-python/blob/main/pyproject.toml>
- OpenAI Python token-usage schema:
  <https://github.com/openai/openai-python/blob/main/src/openai/types/responses/response_usage.py>

This document is the durable audit record. Execution state belongs in
`build_docs/PROJECT_BOARD.md`, and stable developer/user instructions must be
promoted to `documentation/` as they become true.
