# Grounded Block/Plugin Contract

- Status: Implemented for `core.markdown`
- Ticket: SUSHI-238
- Decision: ADR-0004
- Persistence scope: current `.jnote` compatibility only

## Purpose and Boundary

SUSHI-238 establishes the first enforceable block/plugin seam from a block that
already works. It does not generalize every block or introduce `.vdp`. The
canonical registration authority is
`src-tauri/src-python/sushi/domains/notes/block-plugin-registry.json`; Python and
TypeScript load the same declarative Markdown entry and provide local executable
adapters keyed by `core.markdown`.

The entry fixes four responsibilities:

| Responsibility | Contract signature | Current adapter |
| --- | --- | --- |
| Render | `render(block, context) -> view` | Svelte `RichTextBlock` for full-page |
| Serialize | `serialize(block) -> persisted_block` | Python `TextBlock.serialize`; TypeScript save adapter |
| Deserialize | `deserialize(persisted_block) -> block` | Python `TextBlock.deserialize`; TypeScript load adapter |
| Version | `version() -> semantic_version` | Registry value `1.0` |

Full-page rendering is available. Small-mode rendering is explicitly planned
and has no adapter yet. That state is metadata, not a claim that the renderer is
implemented.

## Current Markdown Lifecycle

1. `create_block` dispatches through `UnifiedBlockFactory.build_block`. For type
   `text`, `TextBlock.create` uses the registry's type, version, and data defaults.
2. `ActiveNote` converts the factory mapping into `NoteBlock`, marks the note
   dirty, and the existing 2.5-second debounce eventually writes the `.jnote`.
3. `open_note` serializes Markdown through `UnifiedBlockFactory.serialize_block`
   before the existing snake-to-camel IPC conversion. Other block types retain
   their existing pass-through behavior.
4. The frontend deserializes Markdown at note load, selects it using the
   registry-backed `isMarkdownBlock`, and renders the existing `RichTextBlock`.
5. Edits remain in `MainArea`'s block-content state. The existing debounced save
   passes Markdown through `serializeBlockForPersistence`, then sends the same
   full-note IPC payload as before.
6. Backend `ActiveNote.update_content` deserializes registered blocks before
   Pydantic validation and persistence. Legacy Markdown blocks missing
   `format`, `version`, `tags`, or `backlinks` receive compatible defaults.
7. Deletion still removes the block from the note's block list and saves the
   note. Markdown has no sidecar cleanup hook.

## Compatibility Rules

- Persisted Markdown type remains `text`; data remains `content` plus
  `format: markdown`.
- Contract version `1.0` is canonical. The legacy version string `1` is
  normalized to `1.0`; other unsupported versions and non-string content are
  rejected at the Markdown adapter boundary.
- Unregistered and non-Markdown block types are not interpreted as Markdown;
  their existing payloads pass through serialization/deserialization unchanged.
- IPC command names and envelopes are unchanged.
- The JSON file is packaged with `sushi.domains.notes` so installed Python
  builds can load the same authority used by source frontend builds.

## Next Work

SUSHI-5 may generalize this proven seam across additional core block types.
SUSHI-6 later migrates Markdown persistence to the canonical `.vdp` object-store
pipeline. Neither ticket should silently change this versioned contract or
pretend that the planned small-mode renderer exists.
