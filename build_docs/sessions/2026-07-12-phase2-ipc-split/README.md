# Session: Phase 2 IPC split

- Date: 2026-07-12
- Related issue: SUSHI-014
- Goal: Split the flat Python IPC module by domain without changing behavior.
- Outcome: The legacy command module was split into eleven domain modules while
  retaining a compatibility facade and one shared registry.
- Decisions:
  - Keep one registry in `sushi.ipc.registry`.
  - Keep `sushi.commands` as a compatibility facade.
  - Group handlers by product domain, not by request/response type.
- Verification:
  - Exact 46-command surface snapshot.
  - Static compatibility-facade registration test. A normal Python import is
    not a valid standalone test because PyTauri requires the in-memory Rust
    extension module supplied by the Tauri process.
  - Static dependency checks and Python bytecode compilation.
- Follow-ups: Extract domain services only in later phases.
