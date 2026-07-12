# Sushi Project Board

This is the canonical engineering work tracker. GitHub issues may mirror these
items later, but this file owns local project planning until that workflow is
adopted.

Last reviewed: 2026-07-12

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
| — | No untriaged items | — | — |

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
| SUSHI-014 | P1 | Code organization | Split Python IPC commands by domain | Preserve one registry, all command names, payloads, and generated frontend types |
| SUSHI-015 | P1 | Code organization | Extract self-contained Python domains | Migrate PDF, then RAG and agents with compatibility imports and tests |
| SUSHI-016 | P1 | Code organization | Extract notes and vault domains | First add data-integrity coverage; then separate models, services, repositories, watcher, and infrastructure |
| SUSHI-017 | P2 | Code organization | Reorganize frontend into vertical feature slices | Migrate search/settings first and notes editor last; preserve typed IPC boundary |
| SUSHI-018 | P2 | Code organization | Clean Rust shell and evaluate canvas grouping | Remove template command; keep shell thin; group canvas modules only where coupling supports it |

## In progress

| ID | Owner | Started | Project | Issue | Notes |
|---|---|---|---|---|---|
| — | — | — | No active items | — |

## Blocked

| ID | Blocker | Project | Issue | Next action |
|---|---|---|---|---|
| — | — | — | No blocked items | — |

## Done

| ID | Completed | Project | Issue | Verification / artifacts |
|---|---|---|---|---|
| SUSHI-012 | 2026-07-12 | Repository clarity | Establish engineering memory and official documentation structure | `build_docs/README.md`, `documentation/README.md`, and the permanent codebase assessment |
| SUSHI-013 | 2026-07-12 | Code organization | Establish architecture guardrails | Target architecture, static dependency checker, 46-command surface guard, and passing unittest smoke tests |
| SUSHI-014 | 2026-07-12 | Code organization | Split Python IPC commands by domain | Eleven domain modules, one registry, compatibility facade, and exact command-surface tests |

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
