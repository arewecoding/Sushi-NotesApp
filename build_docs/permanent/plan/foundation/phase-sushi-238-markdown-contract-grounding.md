# Phase SUSHI-238 — Ground the Markdown Block/Plugin Contract

Depends on: SUSHI-237; ADR-0001; ADR-0002
Unblocks: SUSHI-5; contributes contract evidence required by SUSHI-6

## Goal

Extract a concrete block/plugin contract from Sushi's existing Markdown/text
block without changing `.jnote` persistence. Establish one declarative registry
entry that Python and Svelte validate and consume, then prove the four required
responsibilities—render, serialize, deserialize, and version—against the working
Markdown path.

## Dependency Reasoning

SUSHI-5 needs evidence from a real block before it can formalize the general
contract. The existing Markdown block already exercises creation, editing,
rendering, save/reload, and deletion, so this phase can supply that evidence
without waiting for the Large/High-risk object-store and `.vdp` work. SUSHI-6 is
therefore downstream: it migrates this grounded Markdown contract onto the later
object-store/manifest/checkpoint pipeline.

## Explicit Non-Goals

- Do not introduce `.vdp`, an object store, manifests, checkpoints, snapshots,
  SQLite WAL durability, or any persisted-format migration.
- Do not generalize the contract to todo, code, LaTeX, canvas, table, image, or
  reference blocks.
- Do not build the small-mode renderer; declare its capability state only.
- Do not build a shared Block Shell, third-party plugin loading, sandboxing,
  MCP exposure, permissions, or dynamic runtime discovery.
- Do not rename IPC commands or change existing request/response envelopes.
- Do not rewrite `MainArea.svelte`, `VaultService`, or the note-save pipeline.

## Tasks

1. Document the current Markdown lifecycle end to end with concrete source
   references: creation, rendering, editing/save, validation/deserialization,
   and deletion.
2. Define a canonical declarative registry schema and a single Markdown entry
   carrying its plugin ID, block type, contract version, persisted data shape,
   four responsibility signatures, and renderer capability states.
3. Add a Python contract loader/validator and ground `TextBlock` creation,
   validation, serialization, deserialization, and version reporting on the
   Markdown descriptor while preserving legacy `.jnote` defaults.
4. Add a Svelte/TypeScript adapter that imports the same registry entry, exposes
   typed Markdown serialization/deserialization helpers, and binds the declared
   full-page renderer key to the existing `RichTextBlock` path.
5. Route only the current Markdown initialization, render selection, and save
   serialization through that adapter; leave all other blocks on their current
   paths.
6. Add focused contract tests that fail on registry drift, invalid descriptors,
   incompatible Markdown payloads, or disagreement between the Python factory
   and frontend adapter.
7. Update living architecture documentation and close the obsolete Q4 stop
   condition in the research record.

## Test Plan

- Unit:
  - load and validate the packaged shared registry;
  - prove plugin IDs/block types are unique and the four responsibilities are
    present with concrete signatures;
  - verify Markdown create/serialize/deserialize/version behavior, including
    legacy missing `format`/version defaults and invalid payload rejection;
  - statically verify the frontend adapter imports the canonical registry and
    `MainArea.svelte` uses the Markdown adapter at load/render/save seams.
- Integration:
  - round-trip a Markdown block through backend factory creation, contract
    serialization, contract deserialization, and the unchanged `.jnote` block
    shape;
  - run the architecture checker and existing architecture/frontend-structure
    tests to protect package and IPC boundaries.
- E2E:
  - None. This phase does not change a user-visible workflow or persistence
    format; existing Markdown behavior is deliberately preserved.

## Documentation Updates Required

- Add `build_docs/permanent/architecture/block-plugin-contract.md` as the
  grounded current-contract record.
- Update `documentation/backend-architecture.md` to identify the shared
  declarative registry and its current one-plugin scope.
- Update `build_docs/permanent/research/foundation/open-questions.md` to mark Q4
  resolved by SUSHI-238/ADR-0004, without changing the still-open later
  persistence and security questions.

## ADRs Referenced / Required

- ADR-0001: target architecture authority.
- ADR-0002: `.vdp` canonical local format; explicitly not implemented here.
- ADR-0004: shared declarative registry owns block/plugin registration metadata;
  language-specific adapters own execution.

## Definition of Done

- One canonical registry entry describes Markdown and all four contract
  responsibilities.
- Python and Svelte consume and validate that same entry.
- The existing Markdown creation/render/save/reload/delete behavior and `.jnote`
  payload remain compatible.
- Small-mode capability is declared as planned, not falsely implemented.
- Focused contract, architecture, and applicable compile checks pass, or an
  unrelated pre-existing gate failure is isolated with exact evidence.
- Architecture and research documentation describe the implemented state.
- Only SUSHI-238 changes are committed in one independently revertible commit.

## Commit

Message format: `foundation(phase-sushi-238): ground markdown plugin contract`
