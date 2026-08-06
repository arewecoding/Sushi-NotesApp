# Phase 6 — Remove GraphRAG runtime

- Date: Friday, July 24, 2026
- Ticket: SUSHI-51
- Branch: `feat/sushi-36-basic-rag`

## Scope

Remove the legacy GraphRAG production runtime, compatibility wrappers,
prototype tree, and heavy Python dependencies now that the lexical baseline is
the active retrieval path.

## Completed file groups

- backend bootstrap and architecture assertions;
- Python packaging and lock data;
- retired GraphRAG runtime modules and wrappers;
- retired GraphRAG-only tests and prototype materials; and
- architecture/reference docs that still described FAISS, graph traversal, or
  embedding-driven search as active production behavior.

## Completed changes

- removed `sushi.domains.rag`, top-level `sushi.rag`, and `sushi.rag_service`;
- removed `src-tauri/rag_hyperparams.json`;
- removed the root `GraphRAG Pipeline/` prototype tree;
- stopped bootstrapping the retired runtime in `bootstrap.py`;
- removed GraphRAG compatibility checks and added negative architecture checks
  so the old runtime and deps cannot return silently;
- removed `faiss-cpu`, `networkx`, and direct `numpy` from
  `src-tauri/pyproject.toml`; and
- refreshed `uv.lock` to match the trimmed dependency set.

## Verification

- `python scripts/check_architecture.py`
  - result: `architecture check passed: 46 unique IPC command(s), no dependency violations`
- `uv run --project src-tauri python -m unittest src-tauri.tests.test_architecture src-tauri.tests.test_grounded_ipc_commands src-tauri.tests.test_knowledge_chat_adapter`
  - result: `Ran 13 tests in 0.528s — OK`
- `rg -n "sushi\\.domains\\.rag|sushi\\.rag_service|from sushi\\.rag|import sushi\\.rag|RAGService|RAGPipeline|faiss-cpu|networkx >=|numpy >=" src-tauri src uv.lock documentation build_docs/permanent/architecture build_docs/sessions/2026-07-24-phase6-remove-graphrag`
  - result: only intentional historical/session references remain
