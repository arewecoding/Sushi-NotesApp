# Phase 3 — Wire lexical knowledge lifecycle

Date: July 24, 2026

What changed:

- added `KnowledgeRuntimeService` as the managed lexical runtime for the local
  knowledge index and grounded chat use case;
- reconciled the lexical index during startup in `bootstrap.py` and registered
  it as managed state without removing the legacy GraphRAG service yet;
- replaced the GraphRAG-only watcher monkey patch with explicit vault note
  lifecycle listeners that notify the lexical runtime for app-originated saves,
  creates, moves, renames, deletes, directory rescans, and watcher rescan
  sentinels; and
- added focused lifecycle tests covering restart idempotency plus app/external
  note synchronization.

Why this phase:

- the lexical pipeline already existed, but the live app was still not keeping
  its index synchronized with startup, autosave, or filesystem changes;
- app-originated note saves are intentionally watcher-suppressed, so lexical
  synchronization needed a direct hook in the save path; and
- directory moves and watcher rescan sentinels needed a rebuild path so the
  lexical index would converge after structural filesystem changes.

Target verification:

- restart startup rebuild remains idempotent;
- create/save/external edit/rename/move/delete flows update search results; and
- directory move plus explicit rescan rebuild converges to on-disk truth.
