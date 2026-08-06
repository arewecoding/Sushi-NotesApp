# Testing And Validation

Use validation that matches the risk. Sushi does not need ceremony for every
small edit, but behavior changes need evidence.

## Risk Matrix

| Change | Minimum Useful Validation |
|---|---|
| Svelte component styling only | `npm run check`; screenshot/manual visual check when practical |
| Frontend state or interaction | `npm run check`; targeted manual flow; `npm run build` for broad UI changes |
| IPC client or command payload | frontend check plus Python command/architecture tests |
| Python service/domain behavior | focused `unittest`; architecture check if imports or commands changed |
| Persisted file format | migration/regression test plus manual sample-file check |
| Search/chat/agent behavior | focused tests for retrieval/context/error paths; note provider caveats |
| Rust/Tauri shell | `cargo check --manifest-path src-tauri/Cargo.toml`; Tauri dev/build if practical |
| Canvas engine | `npm run build:wasm`; frontend check/build; manual canvas interaction |
| Refactor/move | tests before/after when practical; architecture check; reference search |
| Documentation only | inspect links and make sure docs do not conflict |

## Common Commands

```powershell
npm run check
npm run build
npm run build:wasm
uv run --project src-tauri python ../scripts/check_architecture.py
uv run --project src-tauri python -m unittest discover -s tests
uv run --project src-tauri python -m unittest tests.test_architecture
cargo check --manifest-path src-tauri/Cargo.toml
```

## Testing Rules

- Add regression coverage for bug fixes when practical.
- Add or update contract tests when IPC, command names, response envelopes, or
  persisted schemas change.
- Test failure paths for file-not-found, malformed data, provider failure, and
  invalid input when touching those paths.
- Prefer focused tests first, then broader checks if the change has wider blast
  radius.
- Do not claim a check passed unless it ran in this session.

## Baseline Failures

If a validation command fails:

1. Identify whether the failure is caused by the current change.
2. Fix failures caused by the current change.
3. Report unrelated baseline failures with enough detail to reproduce.
4. Do not hide or normalize failing checks in final summaries.

## Final Validation Report

Final responses should include:

- Commands run.
- Pass/fail result.
- Relevant manual checks or screenshots.
- Checks skipped and why.
- Remaining risk.

