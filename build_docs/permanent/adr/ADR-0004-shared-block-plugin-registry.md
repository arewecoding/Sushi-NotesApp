# ADR-0004: Shared Declarative Block/Plugin Registry

Status: Accepted
Date: 2026-08-07
Deciders: SUSHI-238 implementation, grounded in the existing Markdown block

## Context

The target requires one block/plugin contract covering render, serialize,
deserialize, and version, with core plugins supporting full-page and small-mode
rendering. Current Sushi has two disconnected dispatch mechanisms: Python's
`UnifiedBlockFactory` creates and lightly validates blocks, while
`MainArea.svelte` selects Svelte renderers with an `if/else-if` chain. Python and
Svelte cannot share one language-level interface, and choosing either runtime as
the sole owner would leave the other side dependent on duplicated metadata.

SUSHI-238 must ground the contract using only the existing Markdown block and
must not pre-empt SUSHI-5's later cross-plugin generalization.

## Decision

A packaged declarative JSON manifest is the canonical registration authority.
Each entry declares a stable plugin ID, persisted block type, contract version,
persisted data fields, concrete signatures for render/serialize/deserialize/
version, and full-page/small-mode renderer capability states.

Python and Svelte keep language-specific execution adapters keyed by the same
plugin ID. Both load and validate the canonical entry; neither maintains an
independent metadata registry. For SUSHI-238 the registry contains only
`core.markdown`, maps it to persisted type `text`, declares the existing
`RichTextBlock` full-page renderer available, and marks small-mode as planned.

## Alternatives Considered

- **Python-owned runtime registry exposed to Svelte over IPC.** Rejected for this
  phase because renderer selection would require a new runtime command and make
  local UI composition depend on asynchronous backend discovery.
- **Svelte-owned registry duplicated in Python.** Rejected because persistence
  validation and renderer metadata could drift with no canonical join point.
- **One cross-language class/interface.** Impossible in practice; Python and
  TypeScript need separate executable adapters even when they share a contract.
- **Generalize all existing block types now.** Rejected as abstract design and
  scope expansion. SUSHI-5/SUSHI-10 own generalization after Markdown proves the
  seam.

## Consequences

- Registry metadata has one source of truth and can later grow one reviewed
  plugin at a time.
- Python packaging must include the JSON manifest, and frontend builds must be
  able to import that packaged source file.
- Language adapters can differ internally but must validate against the same
  plugin ID, block type, version, data schema, and renderer declarations.
- The renderer key is declarative metadata, not arbitrary executable code; this
  does not solve third-party loading or sandboxing.
- Small-mode remains honestly marked as planned until a real constrained
  renderer exists; this phase does not confer core-plugin completeness by itself.
- SUSHI-5 may refine the schema after testing it against additional block types,
  but incompatible changes require an explicit contract-version change.
