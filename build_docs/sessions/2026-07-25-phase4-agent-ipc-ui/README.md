# Phase 4 — Agent IPC and chat UI wiring

Date: 2026-07-25

## Goal

Replace the legacy grounded-chat IPC path in the right-panel chat UI with the
new chat-first agent runtime surface, while preserving a simple, testable
integration seam.

## What changed

- Added dedicated Python IPC request/response/event models for agent chat.
- Added `agent_chat` for direct request/response agent turns.
- Added `agent_chat_stream` for streamed agent turns that emit normalized
  `agent_stream` events to the frontend.
- Registered the new agent IPC commands in the shared command facade.
- Added a frontend `agentApiClient` wrapper for the new commands.
- Added a new `agentStore` that:
  - creates per-turn correlation IDs;
  - listens for `agent_stream` events;
  - appends user/assistant messages to the UI store;
  - applies streaming deltas to the active assistant message; and
  - falls back to the terminal command response if stream events are missing.
- Replaced the old grounded/RAG chat panel UI with a simpler chat-first Sushi
  agent panel.

## Verification

### Python

Command:

```powershell
$env:PYTHONPATH='src-tauri/src-python'; python -m unittest src-tauri.tests.test_agent_runtime src-tauri.tests.test_agent_ipc_commands
```

Outcome:

- Passed: `Ran 12 tests ... OK`

Note:

- The test run prints `Failed to create log file at C:\Users\ADMIN\.sushi`
  before the test summary, but the suite still passes. This appears to be an
  environment-side logging path issue, not a phase regression.

### Frontend

Command:

```powershell
pnpm.cmd check
```

Outcome:

- Fails at repo baseline with existing `svelte-check` errors in unrelated
  canvas, table, PDF, and debug-route files.
- The reported failing files do not include:
  - `src/lib/features/chat/agentStore.ts`
  - `src/lib/features/chat/ChatPanel.svelte`
  - `src/lib/ipc/clients/agentApiClient.ts`

## Notes for the next phase

- This phase intentionally keeps the conversation store process-local. Durable
  persistence is still a later phase.
- The old `rag_*` IPC and grounded chat store remain in the codebase for now;
  this phase only re-routes the active chat UI to the new agent runtime.
