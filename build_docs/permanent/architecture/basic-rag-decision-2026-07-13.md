# Basic RAG Baseline Decision

- Date: 2026-07-13
- Status: Accepted
- Decision owner: Project owner
- Tracking: SUSHI-033
- Supersedes: the GraphRAG implementation and SUSHI-024

## Context

The current RAG implementation combines remote query routing, remote
reranking, embeddings, FAISS persistence, graph inference/traversal, SQLite
metadata, an incremental daemon, and final generation. This complexity has
created correctness and operational problems before the core note-chat
experience is reliable:

- building the index can duplicate embeddings and API cost;
- graph and vector state can diverge from the vault;
- concurrent rebuild and incremental mutation are unsafe;
- status fields expose implementation details instead of useful capability;
- several provider calls are required before an answer can be produced; and
- the implementation is difficult to exercise with small deterministic tests.

The product owner has chosen to remove this design and establish a basic,
reliable RAG baseline that can be improved later.

## Decision

Sushi will use a small local lexical RAG implementation:

1. Scan `.jnote` files and extract searchable text blocks.
2. Store blocks in a new, versioned SQLite database with an FTS5 index.
3. Rank blocks deterministically using FTS5 BM25, title weighting, and stable
   tie-breaking.
4. Support vault-wide and current-note scopes.
5. Assemble a bounded prompt from the highest-ranked blocks.
6. Return citations for exactly the blocks placed in the prompt.
7. Make one optional answer-generation call using the configured model.
8. Reconcile the local index at startup and transactionally update it after
   create, save, move, and delete events.

Indexing and retrieval require no network, API key, vector database, or model.
When generation is unavailable, the API returns a typed safe error without
invalidating the local index.

## Target flow

```text
.jnote files
  -> note/block parser
  -> versioned SQLite FTS5 index
  -> deterministic top-k retrieval
  -> bounded context + citations
  -> ChatUseCase
  -> optional single model generation call
  -> typed IPC result
  -> ChatPanel answer + source list
```

## Public contracts

The command names remain stable during migration:

- `rag_build_index`
- `rag_status`
- `rag_query`

Their payloads will stop exposing FAISS, tombstones, graph nodes/edges,
agentic strategies, and latency dictionaries. They will instead expose:

- index state: `not_built | building | ready | failed`;
- notes and blocks indexed;
- lexical retrieval state and counts;
- discriminated success/error results;
- bounded citations containing note ID, block ID, title, and snippet; and
- latency in milliseconds.

`rag_query` adds explicit `vault` or `note` scope. A note-scoped request must
include a note ID and must never cite a different note.

## Modules retained

- `sushi.application.chat` contracts, ports, and use case
- typed RAG errors and result primitives where still relevant
- one OpenAI-compatible generation client behind `AnswerGeneratorPort`
- the existing PyTauri command names and frontend feature boundary

## Modules and dependencies to remove

After the simple implementation and migration tests are green, remove the
production GraphRAG router, reranker, embeddings/FAISS manager, graph,
edge-inference engine, context assembler, complex database, indexer daemon,
evaluation harness, hyperparameter file, compatibility copies, and prototype
`GraphRAG Pipeline` tree.

Remove `faiss-cpu`, `networkx`, and direct NumPy requirements when no remaining
production feature uses them. Refresh the frozen Python lock and embedded
environment afterward.

The replacement uses a new database and schema; it never imports the existing
graph, embedding, or queue rows. The legacy `.rag_data` directory is not read
by the new implementation and is left untouched initially to avoid destructive
migration. A later explicit cleanup command may archive or delete it with user
consent.

## Non-goals for this baseline

- semantic/vector search;
- graph traversal or relationship reasoning;
- remote query rewriting or reranking;
- multi-agent orchestration;
- streaming responses;
- cross-device conversation persistence; and
- automatic deletion of legacy index data.

These may return only when product evidence justifies their complexity and
each addition has isolated contracts, tests, observability, and migration
behavior.

## Required tests

- parse supported note block types without indexing empty or binary data;
- deterministic rank order and stable tie-breaking;
- title weighting and exact-phrase ranking;
- vault and note scope isolation;
- transactional rebuild replaces rather than appends state and is idempotent;
- note-save update replaces all prior blocks for that note;
- malformed notes are reported without aborting a full rebuild;
- no-result retrieval skips generation;
- citations match prompt blocks exactly and contain no filesystem paths;
- provider failures return safe typed errors;
- status/build/query contracts serialize to camelCase; and
- frontend renders index state, typed errors, and ordered sources accurately.

## Consequences

The baseline will be less capable than semantic GraphRAG for paraphrases and
relationship questions. In exchange, it will be deterministic, cheap,
portable, testable, understandable, and much easier to operate. That is the
correct tradeoff until the basic chat experience is proven reliable.
