# Phase 5 — agent hardening

- Date: July 25, 2026
- Parent issue: `SUSHI-228`
- Child issue: `SUSHI-232`

## Goal

Harden the chat-first Sushi agent baseline so it behaves intentionally when
configuration is missing or invalid, keeps local conversation continuity across
restarts, and leaves enough diagnostics to debug a failed turn.

## What changed

- added `FileBackedAgentConversationStore` for durable per-session turn history
  under `~/.sushi/agent_conversations`;
- wired the bootstrap-managed `AgentService` to use the durable store instead of
  process-only in-memory history;
- normalized degraded-mode behavior for:
  - missing API key (`agent_api_key_missing`)
  - missing model (`agent_model_missing`)
  - invalid saved configuration (`agent_config_invalid`)
- made the runtime return typed degraded responses before attempting provider
  execution;
- added runtime/service logging around `session_id`, `correlation_id`,
  terminal `run_id`, status, and error code;
- persisted the active frontend chat session and visible messages in browser
  storage so the chat surface survives reload/app-switch scenarios.

## Verification

Backend tests:

```powershell
$env:PYTHONPATH='src-tauri/src-python'
python -m unittest src-tauri.tests.test_agent_runtime src-tauri.tests.test_agent_ipc_commands src-tauri.tests.test_agent_settings
```

Result:

- `Ran 21 tests`
- `OK`

## Notes

- The existing `Failed to create log file at C:\Users\ADMIN\.sushi` message still
  appears in this environment during test startup. The phase passed despite that
  environment-side logging warning.
- Final repo-wide verification and issue closeout are left for Phase 6.
