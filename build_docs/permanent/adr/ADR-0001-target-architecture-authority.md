# ADR-0001: Target Architecture Authority

Status: Accepted
Date: 2026-08-07
Deciders: Arew3y

## Context

Research (SUSHI-237) surfaced two target architectures with no documented relationship between them:

1. **The July 12 target** (`build_docs/permanent/architecture/target-code-organization.md`) — accepted and already partially executed (commits `ac5f438`, `8ed9184`, `0cfb4b8`, `2556f40`): an incremental domain/application/infrastructure migration that keeps current formats (`.jnote` family) and cleans up layering and IPC boundaries around them.
2. **The foundation restructuring plan's target** (`sushi-foundation-implementation-plan.md`) — kernel services, core/domain plugin tiers, per-plugin MCP, `.vdp` content-addressed persistence. Written later, with zero implementation as of this research.

Neither document states whether the second supersedes, extends, or sits above the first.

## Decision

The kernel/core/domain-plugin + `.vdp` architecture is the target. Build it.

The July 12 reorganization (domain-oriented package locations, thin IPC split, compatibility facades, the static upward-dependency guard) is **retained as the working substrate**, not reverted. Kernel-service and core/domain-plugin classification gets applied *to* the existing domain-oriented packages (see SUSHI-241) rather than requiring that structure to be undone first. Where the two targets genuinely conflict on a specific point, the kernel/plugin/`.vdp` target wins.

## Alternatives Considered

- **Treat July 12 as the standing target, fold in kernel/plugin ideas incrementally as extensions.** Rejected — this is explicitly not what was asked for; the direction is to build the new architecture, not incrementally adjust the old one.
- **Revert July 12's reorganization and start the new architecture from the pre-July-12 state.** Not chosen and not necessary — nothing about kernel services or plugin tiers requires undoing directory reorganization or IPC thinning that's already working. Rejected as unnecessary risk (violates the "restructure, don't rewrite" principle for no benefit).

## Consequences

- Every phase from here forward targets kernel/core/domain-plugin/`.vdp`, not the July 12 model.
- SUSHI-241 (domain classification map) becomes the concrete mechanism for reconciling the two documents in code, not a parallel decision.
- `target-code-organization.md` should be marked superseded-in-direction (not deleted — its layering work is still real and still in use) once this ADR lands in the repo.
- This does not by itself resolve `.vdp`'s canonical status or SQLite's durability role — see ADR-0002 and ADR-0003.
