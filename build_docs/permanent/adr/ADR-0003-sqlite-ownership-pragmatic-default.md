# ADR-0003: SQLite Stays Python-Owned (Pragmatic Default)

Status: Proposed — narrower and less certain than ADR-0001/0002; flag if this isn't the right call
Date: 2026-08-07
Deciders: Claude (proposed), pending Arew3y confirmation

## Context

SUSHI-8 leaves SQLite's final role explicitly TBD, and its own description names a second, related question that `open-questions.md` Q3 doesn't separately track: *where SQLite lives affects the Rust/JS IPC boundary.* Current state (per research): Rust/Tauri is a thin bootstrap/shell layer; all persistence, including two separate existing SQLite uses (in-memory vault index, persistent knowledge FTS database), is Python-owned.

Two questions are tangled here and shouldn't necessarily share one answer:
1. Does the new WAL-buffered durability layer (Part 2.5 of the foundation plan) get built in Python or Rust?
2. Do the two *existing* SQLite databases (vault index, knowledge FTS) get consolidated, or stay separate?

## Decision

**Proposed, not yet confirmed:** SQLite stays Python-owned, including any new WAL-buffered durability layer for `.vdp`. Rust remains a thin shell, consistent with its current role and with every other persistence path in the app.

**Separately proposed:** the two existing SQLite databases (vault index, knowledge FTS) stay separate. They solve different problems — a disposable, rebuild-from-manifest structural cache versus a persisted full-text search index — and the target's "WAL-buffered durability + disposable index" description reads as a *third* role, not a reason to merge the other two.

The Rust/JS IPC-boundary optimization question is deferred, not decided — revisit only if IPC overhead on the durability path is actually measured as a real problem, not preemptively.

## Alternatives Considered

- **Move SQLite/durability ownership to Rust now**, to reduce IPC round-trips on the autosave hot path. Rejected for now — no evidence yet that IPC overhead is actually a problem, and it would expand Rust's role beyond "thin shell" for every other persistence path, adding cross-language complexity with no measured benefit.
- **Consolidate the two existing SQLite databases into one.** Rejected — they serve different lifecycles (disposable vs. persisted) and merging them for tidiness risks coupling unrelated concerns for no functional gain.

## Consequences

- Foundation-phase work (SUSHI-238, 239, 240, 241) doesn't need to wait on this being fully settled — none of them touch the durability layer directly.
- Whoever picks up the actual object-store/checkpoint phase should treat this ADR's status (Proposed) as a signal to confirm with Arew3y before building against it, not as settled ground truth.
- If this is accepted as-is, update this file's Status to Accepted and close out the remaining part of SUSHI-8.
