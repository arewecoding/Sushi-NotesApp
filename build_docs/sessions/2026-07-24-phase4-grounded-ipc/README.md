# Phase 4 — Replace the IPC contract

Date: July 24, 2026
Issue: SUSHI-49
Parent: SUSHI-36
Branch: `feat/sushi-36-basic-rag`

## Summary

This phase moved the Python IPC surface from the legacy GraphRAG/orchestrator
shape to the grounded lexical runtime.

Implemented:

- replaced the legacy `rag_query` transport with a typed grounded chat result
  carrying discriminated `status`, ordered citations, retrieval metadata, safe
  error payloads, and latency serialized in milliseconds;
- routed `rag_query`, `rag_build_index`, and `rag_status` to
  `KnowledgeRuntimeService`;
- changed rebuild and status responses to lexical-only fields
  (`state`, note/block counts, failed note count, last rebuild time, message);
- migrated `search_fast` to combine vault title hits with lexical block hits;
- made `search_deep` return an explicit unsupported lexical-baseline response
  instead of silently preserving semantic/embedding behavior; and
- switched settings backend reads/writes from `RAGService` to
  `KnowledgeRuntimeService` so search/config transport no longer depends on the
  legacy runtime.

## Files changed

- `src-tauri/src-python/sushi/models.py`
- `src-tauri/src-python/sushi/application/chat/runtime_service.py`
- `src-tauri/src-python/sushi/ipc/commands/rag.py`
- `src-tauri/src-python/sushi/ipc/commands/search.py`
- `src-tauri/src-python/sushi/ipc/commands/settings.py`
- `src-tauri/tests/test_grounded_ipc_commands.py`

## Focused verification

```powershell
$env:PYTHONPATH=(Resolve-Path 'src-tauri/src-python').Path
uv run --project src-tauri --frozen pytest --basetemp .tmp_pytest `
  src-tauri/tests/test_knowledge_index.py `
  src-tauri/tests/test_knowledge_chat_adapter.py `
  src-tauri/tests/test_chat_use_case.py `
  src-tauri/tests/test_direct_chat_adapter.py `
  src-tauri/tests/test_knowledge_runtime_service.py `
  src-tauri/tests/test_grounded_ipc_commands.py -q
```

Result:

- `36 passed, 5 warnings`

## Notes

- `search_deep` is now intentionally unsupported at the backend contract level.
  The frontend still needs to be migrated in Phase 5 to render that state
  explicitly.
- Settings UI labels still use legacy graph/vector wording. The backend data
  source is lexical now, but the copy cleanup remains a Phase 5 task.
