# Codebase Health Rules

Use this for every code change. The goal is a small, maintainable local-first
app, not a generic framework.

## Working Style

- Read the current code path before editing.
- Prefer small, coherent changes over broad rewrites.
- Preserve public behavior unless the user explicitly asks to change it.
- Keep unrelated cleanup out of feature and bugfix work.
- Match existing naming, file layout, state patterns, and test style.
- Add abstraction only when it removes real duplication or protects a real
  boundary.

## Layer Ownership

- UI components own rendering and direct interaction behavior.
- Frontend stores own client-side UI state and coordination.
- IPC clients own Tauri command names and payload translation.
- Python IPC commands own validation and boundary error translation.
- Application services own use-case orchestration.
- Domain modules own business rules, persistence models, and invariants.
- Infrastructure owns filesystem, database, logging, and external providers.
- Rust/Tauri shell owns application bootstrap, capabilities, and embedding.

Do not move business rules into UI conditionals, raw command handlers, generic
helpers, or prompts.

## Local-First Data Safety

Sushi stores user data locally. Treat data integrity as a product feature.

- Preserve atomic file writes.
- Preserve migrations for persisted note and canvas formats.
- Preserve watcher echo suppression and external-change behavior.
- Do not expose private local paths in user-facing UI or model output unless the
  feature explicitly requires it.
- Do not add writes to vault files without understanding save, index, and watcher
  side effects.

## Error Handling

- Validate input at IPC, file, config, and model/tool boundaries.
- Return safe user-facing errors; keep diagnostics in structured logs.
- Do not swallow exceptions and continue with ambiguous state.
- Fail closed when vault path, note identity, settings, or permission-like
  context is missing.
- Keep model/provider failures explicit. Do not invent fallback answers.

## Dependencies

- Use existing dependencies before adding new ones.
- Do not add a package for trivial helpers.
- If a dependency is necessary, update the relevant lockfile and explain why it
  is needed in the final response.
- Keep provider SDKs and external services behind adapters or application
  boundaries.

## Review Checklist

Before final response, check:

- Is the change in the right layer?
- Are contracts and persisted formats preserved or intentionally migrated?
- Are user data, local paths, secrets, and logs handled safely?
- Are edge states covered: loading, empty, error, missing file, malformed data,
  provider failure, or disabled feature flag?
- Did validation run, or is skipped validation clearly explained?
