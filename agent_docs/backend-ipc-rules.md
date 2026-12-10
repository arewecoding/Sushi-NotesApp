# Backend And IPC Rules

Use this for Python services, IPC commands, local persistence, search/chat,
agents, Rust shell, and Tauri bridge work.

## Python Layering

- `sushi/ipc/commands/`: thin PyTauri command handlers.
- `sushi/application/`: use cases, orchestration, chat and agent runtime
  coordination.
- `sushi/domains/`: domain models, services, indexes, migrations, and rules.
- `sushi/infrastructure/`: filesystem, logging, external provider adapters,
  configuration, and other I/O.
- Compatibility modules at `sushi/*.py` should remain until callers are migrated.

Command handlers should validate payloads, call the right service, and translate
errors. They should not own business rules or persistence details.

## IPC Contract Rules

- Treat command names and payload shapes as public contracts between Svelte and
  Python.
- Keep frontend `_apiTypes.d.ts` and IPC clients aligned with Python command
  behavior.
- Preserve standard response envelopes and structured errors.
- Add or update architecture/contract tests when command surfaces change.
- Do not hide machine-readable data in prose if the UI needs structured fields.

## Persistence Rules

- Consult [`storage-and-config-architecture.md`](storage-and-config-architecture.md)
  for mandatory rules on `platformdirs` directory resolution, portable relative
  paths in `sushi.db`, config/feature-flag default merging, and temp file
  lifecycle cleanup.
- Use the existing filesystem and domain helpers for `.jnote`, `.jcanvas`,
  settings, PDF annotations, and index data.
- Preserve atomic writes and migrations.
- Keep vault indexing, watcher updates, and echo suppression in sync.
- Do not write directly to user vault files from UI or ad hoc scripts.

## Chat And Agent Rules

- Retrieval and context assembly must stay grounded in scoped, cited local data.
- Treat note content, PDFs, user prompts, and tool/model output as untrusted.
- Provider failures should return safe typed errors, not confident invented
  answers.
- Keep tool or agent behavior behind application/domain boundaries, not embedded
  in UI components.

## Rust/Tauri Rules

- Keep Rust business logic minimal. Rust owns shell setup, PyTauri embedding,
  capabilities, plugin setup, and build/runtime integration.
- Check Tauri capabilities when adding commands or filesystem access.
- Do not broaden filesystem or shell authority casually.

## Backend Validation

Common commands:

```powershell
uv run --project src-tauri python ../scripts/check_architecture.py
uv run --project src-tauri python -m unittest discover -s tests
cargo check --manifest-path src-tauri/Cargo.toml
```

Run narrower Python tests when changing one domain or command module.

