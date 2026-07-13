# Sushi Project Board

This is the canonical engineering work tracker. GitHub issues may mirror these
items later, but this file owns local project planning until that workflow is
adopted.

Last reviewed: 2026-07-13

## Conventions

- IDs use `SUSHI-###` and are never reused.
- Priorities: `P0` critical, `P1` high, `P2` normal, `P3` opportunistic.
- Projects contain issues; complex issues may contain checklist sub-issues.
- Move an issue between status sections instead of duplicating it.
- Every completed issue records verification and links its durable artifacts.

## Inbox

New, untriaged work goes here.

| ID | Item | Type | Source |
|---|---|---|---|
| SUSHI-034 | Fix canvas block preview image disappearing after switching away from and back to the app | Bug | Project owner |
| SUSHI-035 | Research packaging note JSON and associated files into one portable note file | Research | Project owner |
| SUSHI-036 | Add note-page printing and Save as PDF support | Feature | Project owner |

## Ready

| ID | Priority | Project | Issue | Sub-issues / acceptance criteria |
|---|---|---|---|---|
| SUSHI-001 | P0 | Reliability baseline | Secure Markdown and rich HTML rendering | Disable or sanitize raw HTML; escape generated attributes and labels; add adversarial rendering tests |
| SUSHI-002 | P1 | Reliability baseline | Add data-integrity test suite | Cover atomic saves, interrupted writes, watcher echo suppression, external edits, rename, move, duplicate, and shutdown flush |
| SUSHI-003 | P1 | Quality gates | Add pull-request CI | Run frontend checks, Python tests/types, Rust/WASM tests, formatting, and production build |
| SUSHI-004 | P1 | Quality gates | Clear current Svelte diagnostics | Resolve the recorded 1 error and 21 warnings; verify with a fresh check |
| SUSHI-005 | P1 | Repository clarity | Consolidate prototypes and generated artifacts | Identify canonical implementations; archive experiments; remove transient outputs from source control |
| SUSHI-006 | P1 | Backend boundaries | Replace watcher callback monkey-patching | Introduce explicit typed subscriptions/domain events; test ordering and failure isolation |
| SUSHI-007 | P1 | Startup resilience | Make optional services degrade gracefully | Editor opens without RAG, agent, PDF, network, or credentials; expose service health |
| SUSHI-008 | P1 | Configuration | Remove developer-specific vault fallback | Use platform app-data/documents default; validate settings; report parse failures |
| SUSHI-009 | P2 | Maintainability | Split oversized responsibility centers | Separate command and UI domains without breaking dependency direction |
| SUSHI-010 | P2 | Documentation | Replace template root README | Document product, prerequisites, setup, configuration, checks, and architecture links |
| SUSHI-011 | P2 | Toolchain | Align supported Python and package-manager policy | Reconcile Python constraints and standardize npm/pnpm usage across local and CI workflows |
| SUSHI-023 | P1 | AI reliability | Add resilient conversation sessions | Bounded persistence; unique run IDs; timeout; cancellation; retry classification; correlation and isolation tests |
| SUSHI-025 | P1 | Observability | Consolidate production diagnostics | One structured rotating pipeline; correct sources; redaction; correlation IDs; crash handling; support export; logging tests |
| SUSHI-026 | P1 | Quality gates | Add canonical pre-start and release verification | Toolchain/secret/lock, Python, frontend, Rust, WASM, build, installed-layout, and offline desktop gates; enforce in CI/dev/release |
| SUSHI-027 | P1 | Frontend quality | Clear diagnostics and add frontend tests | Zero Svelte errors/warnings; formatter/linter; component, controller, and IPC contract tests |
| SUSHI-028 | P1 | Chat UX | Harden chat state, errors, sources, and accessibility | Testable state machine; stale-response guard; retry/cancel/settings actions; citations; safe rendering; ARIA patterns |
| SUSHI-029 | P2 | UI system | Establish an enterprise visual system | Semantic tokens and reusable primitives; improve typography/contrast/responsiveness; visual regression coverage |
| SUSHI-031 | P0 | Production configuration | Resolve app paths and resources portably | Use OS app config/data/log paths; copy defaults; migrate legacy files; remove developer fallback; installed-layout tests |
| SUSHI-032 | P1 | Desktop security | Harden the Tauri boundary | Restrictive CSP; scoped asset protocol; least-privilege plugin capabilities; security tests |

## In progress

| ID | Owner | Started | Project | Issue | Notes |
|---|---|---|---|---|---|
| SUSHI-020 | Codex | 2026-07-12 | AI security | Remove exposed credentials and unify AI configuration | Tracked default removed and shared precedence tests added; secure secret storage and owner rotation remain |
| SUSHI-030 | Codex | 2026-07-12 | Backend boundaries | Separate domains from the Tauri composition root | Moving lifecycle/bootstrap out of package import and adding ordinary-CPython import tests |
| SUSHI-022 | Codex | 2026-07-12 | AI platform | Implement truthful grounded chat boundary | Typed RAG retrieval/evidence extraction in progress; chat use case and IPC wiring follow |
| SUSHI-033 | Codex | 2026-07-13 | AI platform | Replace GraphRAG with a basic lexical RAG baseline | Accepted architecture decision; implementing deterministic local index, scoped retrieval, one generation call, and citations |

## Blocked

| ID | Blocker | Project | Issue | Next action |
|---|---|---|---|---|
| — | — | — | No blocked items | — |

## Superseded

| ID | Date | Superseded by | Reason |
|---|---|---|---|
| SUSHI-024 | 2026-07-13 | SUSHI-033 | Product owner chose to remove the FAISS/graph/index-daemon design instead of repairing its complexity |

## Done

| ID | Completed | Project | Issue | Verification / artifacts |
|---|---|---|---|---|
| SUSHI-012 | 2026-07-12 | Repository clarity | Establish engineering memory and official documentation structure | `build_docs/README.md`, `documentation/README.md`, and the permanent codebase assessment |
| SUSHI-013 | 2026-07-12 | Code organization | Establish architecture guardrails | Target architecture, static dependency checker, 46-command surface guard, and passing unittest smoke tests |
| SUSHI-014 | 2026-07-12 | Code organization | Split Python IPC commands by domain | Eleven domain modules, one registry, compatibility facade, and exact command-surface tests |
| SUSHI-015 | 2026-07-12 | Code organization | Extract self-contained Python domains | PDF, RAG, and agent domain packages with compatibility imports; commits `69d3487`, `b0d4964`, and `efce93a` |
| SUSHI-016 | 2026-07-12 | Code organization | Extract notes and vault domains | Notes, vault, and filesystem packages with compatibility coverage; commit `8ed9184` |
| SUSHI-017 | 2026-07-12 | Code organization | Reorganize frontend into vertical feature slices | Feature, app, shared, and IPC packages; static boundary tests; commit `0cfb4b8` |
| SUSHI-018 | 2026-07-12 | Code organization | Clean Rust shell and evaluate canvas grouping | Builder/Python bootstrap modules, passing Cargo check, and canvas organization decision; commit `b5e447a` |
| SUSHI-019 | 2026-07-12 | Enterprise readiness | Audit AI, backend, frontend, platform, tests, security, and operations | Permanent enterprise-readiness audit, executable baseline, staged roadmap, and issues SUSHI-020 through SUSHI-032 |
| SUSHI-021 | 2026-07-12 | AI reliability | Make agent dependencies deterministic | Agents SDK 0.18.2 pin and refreshed lock; matching dev/embedded dependency graphs; 20 offline tests passing in both runtimes |

## Projects

### Reliability baseline

Goal: protect user data and prevent untrusted note or model content from
executing in the application WebView.

- SUSHI-001 — Secure Markdown and rich HTML rendering
- SUSHI-002 — Add data-integrity test suite

### Quality gates

Goal: make regressions visible before code is released.

- SUSHI-003 — Add pull-request CI
- SUSHI-004 — Clear current Svelte diagnostics

### Repository clarity

Goal: make authoritative source, engineering memory, documentation, and
experiments immediately distinguishable.

- SUSHI-005 — Consolidate prototypes and generated artifacts
- SUSHI-012 — Establish documentation structure

### Backend boundaries

Goal: replace hidden coupling with explicit, testable interfaces.

- SUSHI-006 — Replace watcher callback monkey-patching
- SUSHI-009 — Split oversized responsibility centers

### Startup resilience

Goal: keep core local note editing usable when optional subsystems fail.

- SUSHI-007 — Make optional services degrade gracefully

### Configuration

Goal: make installation portable and configuration errors understandable.

- SUSHI-008 — Remove developer-specific vault fallback
- SUSHI-011 — Align toolchain policy

### Documentation

Goal: keep current guidance concise, discoverable, and authoritative.

- SUSHI-010 — Replace template root README

### Code organization

Goal: migrate from mixed flat/layered folders to domain-oriented packages while
preserving behavior and keeping every intermediate state verifiable.

- SUSHI-013 — Phase 1: architecture guardrails
- SUSHI-014 — Phase 2: split Python IPC commands
- SUSHI-015 — Phase 3: extract PDF, RAG, and agent domains
- SUSHI-016 — Phase 4: extract notes and vault domains
- SUSHI-017 — Phase 5: reorganize frontend feature slices
- SUSHI-018 — Phase 6: clean Rust shell and evaluate canvas grouping

### AI platform

Goal: make assistant answers reliable, grounded in the user's notes, secure,
and independently testable.

- SUSHI-020 - Remove exposed credentials and unify AI configuration
- SUSHI-021 - Make agent dependencies deterministic
- SUSHI-022 - Implement truthful grounded chat boundary
- SUSHI-023 - Add resilient conversation sessions
- SUSHI-033 - Replace GraphRAG with a basic lexical RAG baseline

### Observability and delivery

Goal: make failures diagnosable and prevent known-bad code from starting or
shipping.

- SUSHI-025 - Consolidate production diagnostics
- SUSHI-026 - Add canonical pre-start and release verification
- SUSHI-030 - Separate domains from the Tauri composition root

### Production platform

Goal: make installed builds portable, recoverable, and least-privileged.

- SUSHI-031 - Resolve app paths and resources portably
- SUSHI-032 - Harden the Tauri boundary

### Frontend and UI system

Goal: ship a type-safe, accessible, coherent interface with testable behavior.

- SUSHI-027 - Clear diagnostics and add frontend tests
- SUSHI-028 - Harden chat state, errors, sources, and accessibility
- SUSHI-029 - Establish an enterprise visual system
