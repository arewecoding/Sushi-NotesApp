# Sushi Architecture Rules

Use this when changing boundaries, moving files, touching IPC contracts, or
adding cross-feature behavior.

## Target Direction

Sushi is migrating incrementally toward this dependency flow:

```text
Frontend component -> typed IPC client -> Python IPC command
                                           |
                                           v
                                  application service
                                           |
                                           v
                                      domain module
                                           |
                                           v
                                     infrastructure
```

This is an incremental migration target. Do not do big-bang moves unless the
user explicitly asks.

## Boundary Rules

- Frontend routes should stay thin and delegate to app shell or features.
- Raw Tauri command names should stay in `src/lib/ipc/clients/`.
- Python command handlers should stay thin and delegate to services.
- Domain modules must not import `sushi.ipc` or `sushi.application`.
- Infrastructure must not import upper layers.
- Shared modules must be small, stable, and dependency-light.
- Cross-domain workflows belong in application services or coordinators, not in
  one domain reaching into another domain's internals.

## Compatibility Rules

Preserve these unless the task explicitly includes migration:

- IPC command names.
- IPC request and response payload shapes.
- `.jnote`, `.jcanvas`, settings, index, and annotation formats.
- Compatibility facades in `src-tauri/src-python/sushi/*.py`.
- Existing keyboard shortcuts and core editor/canvas interactions.

If a contract changes, update both sides and add/adjust tests in the same
change.

## Refactor Rules

- Separate mechanical moves from behavior changes.
- Move one domain or feature slice at a time.
- Keep compatibility imports until reference checks and tests prove removal is
  safe.
- Prefer characterization tests before risky moves.
- Run `scripts/check_architecture.py` after Python package boundary changes.

## Architecture Checks

Useful checks:

```powershell
uv run --project src-tauri python ../scripts/check_architecture.py
uv run --project src-tauri python -m unittest tests.test_architecture
```

If these fail because of pre-existing baseline issues, capture the exact failure
and do not claim the new change passed.

