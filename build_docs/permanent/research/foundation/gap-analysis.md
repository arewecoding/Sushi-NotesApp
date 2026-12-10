# Foundation Research: Gap Analysis

- Date: 2026-08-07
- Tracking: [SUSHI-237](https://linear.app/are-we-coding/issue/SUSHI-237/research-current-foundation-architecture-against-restructuring-target)
- Baseline: `current-state.md` in this directory

## Rating Method

- Size: `small` (localized), `medium` (several modules/contracts), `large`
  (cross-layer or migration program).
- Risk: `low` (little behavior/data exposure), `medium` (contract or operational
  change), `high` (persistence, security, or broad architectural blast radius).

Ratings describe the gap, not a pre-approved implementation phase.

## Target vs. Current State

| Target capability | Current state | Gap | Size | Risk |
|---|---|---|---|---|
| Shared kernel event bus | Tauri events and `VaultService` note-listener callbacks | No typed, owner-neutral bus, lifecycle policy, delivery semantics, or plugin-facing API | Medium | Medium |
| Kernel object store | Inline `.jnote` JSON plus `.sushi-resources/` sidecars | No immutable content-addressed objects, hash sharding, integrity boundary, or shared storage API | Large | High |
| Kernel scheduler | No scheduler found | Service contract, persistence/recovery semantics, lifecycle, and tests are absent | Medium | Medium |
| Agent gateway | Chat-first `AgentService` exists | No gateway aggregation, external connection surface, plugin tool discovery, or permission boundary | Large | High |
| One block/plugin contract | Backend factory and frontend render dispatch are separate hardcoded systems | No common render/serialize/deserialize/version contract or unified registry | Large | High |
| Full-page and small-mode rendering | Note editor has embedded block renderers; app views are shell-specific | No two-scale contract proving the same plugin can render both ways | Large | Medium |
| Optional diff/applyPatch | No generalized contract | Entirely absent; intentionally optional and should remain deferred unless justified | Medium | Medium |
| Core plugin classification | Block types and app features are not classified through a plugin model | Ownership and dependency rules cannot be enforced yet | Medium | High |
| Markdown/Text core plugin | Working rich-text/Markdown-like editor exists | Must be adapted and characterized against a future contract; it is not the SUSHI-6 `.vdp` slice | Medium | High |
| Tags/Graph/Backlinks core plugin | Tag/backlink fields and reference UI exist | No generalized graph identity, backlinks index, traversal API, or small/full renderers | Large | High |
| Timeline core plugin | Timestamps exist on notes and conversations | No universal block capture-time address, query model, or renderer | Medium | Medium |
| Capture core plugin | Not found | Entire feature absent; out of immediate restructuring scope | Large | Medium |
| Domain plugins depend only on core/kernel | Static guard allows domain-to-domain imports; knowledge imports notes | Plugin classification and dependency enforcement are absent | Medium | High |
| Per-plugin MCP contract | Only empty MCP package scaffolds exist | No local servers, shared schema, internal equivalent, aggregation, or tests | Large | High |
| External permission seam | No per-plugin/per-tool authorization model | Confidentiality boundary absent | Large | High |
| `.vdp` directory container | `.jnote` file plus loose sidecars | New format and no-loss migration are entirely absent | Large | High |
| Content-addressed block objects | Inline mutable block data | Hashing, deduplication, immutable writes, verification, and object lifecycle absent | Large | High |
| Manifest with stable ID/hash join | Stable block IDs exist, but no content hashes/manifest | Identity can be reused; manifest schema and atomic update protocol are absent | Large | High |
| Append-only snapshot log | No note-history system | Snapshot schema, checkpoint triggers, restore, retention, and recovery absent | Large | High |
| Mutable working copy in SQLite WAL | Note durability is atomic JSON save; `FileIndex` is in-memory | Ownership/schema/WAL/recovery design absent; SUSHI-8 still open | Large | High |
| Disposable SQLite index rebuilt from manifest | Vault index rebuilds from `.jnote`; FTS index also rebuilds from `.jnote` | Principle exists, but the target source and the two-index ownership model are unsettled | Medium | High |
| Squash/compress old checkpoints | No checkpoint objects | Not implementable until snapshot model exists | Medium | Medium |
| Reference-counted GC | No shared immutable objects | No reachability model, deletion transaction, repair, or tests | Large | High |
| User-controlled retention/restore | No snapshot UI or service | Complete browsing/deletion/restore flow absent | Large | High |
| Hash-mismatch policy | No content-addressed objects | Policy is decided in Linear SUSHI-9 (reject/flag), but cannot be enforced yet | Medium | High |
| Local transparency | `.jnote` is transparent and portable | Strength to preserve; `.vdp` migration must not regress direct inspectability | Medium | High |
| Separate local/cloud schemas | No cloud sync implementation | No immediate implementation gap; retain as a constraint | Small | Low |
| Thin IPC handlers | IPC split exists and handlers are mostly boundary-focused | Several handlers still reach directly into `VaultService`; application use-case seams are incomplete | Medium | Medium |
| Decomposed vault/application services | Domain-oriented files exist | `VaultService` still centralizes state, watcher, index, resources, saves, and events | Large | High |
| Reproducible backend test harness | Architecture/agent/knowledge tests exist | `pytest` tests are not runnable from declared environment; vault/persistence characterization is thin | Medium | High |
| Frontend component tests | No frontend test script or test files | Block contract/shell and save-path behavior lack automated frontend protection | Medium | High |
| Canvas/WASM tests | No test modules found | Persistence/serialization and integration behavior lack focused automated protection | Medium | High |
| Hard compile gates | Architecture check passes | `npm run check` has baseline type errors; a clean phase gate does not exist today | Medium | High |
| Accurate living docs | Multiple useful architecture docs exist | Masterplan, project overview, and backend architecture contain stale paths/counts or overstate layering | Medium | Medium |

## Existing Assets to Preserve and Reuse

These are not gaps and should be treated as migration anchors:

- Stable `note_id` and `block_id` values.
- Atomic temp-file-plus-replace writes.
- Autosave, external-edit hot swap, and watcher echo suppression.
- Rebuildable vault and knowledge indexes.
- Typed IPC payloads and the 48-command compatibility guard.
- Frontend feature organization and typed IPC clients.
- Working block renderers and canvas resources.
- The isolated agent runtime, typed streaming events, and conversation persistence.
- Thin Rust/Tauri shell ownership.

## Highest-Risk Boundaries

1. `.jnote`/sidecar to `.vdp` migration and rollback.
2. Splitting mutable working state from immutable checkpoint state without losing
   autosave or external-edit behavior.
3. Defining a plugin contract that spans Python persistence and Svelte rendering
   without turning into two loosely synchronized registries.
4. Introducing an external agent gateway before a permission seam exists.
5. Reclassifying domains/core plugins without creating new cross-domain coupling.

## Research Conclusion

The suggested phase skeleton in the foundation plan cannot be adopted literally
yet. It assumes a missing test harness, but the actual problem is a partial and
non-reproducible harness. It also places event bus and object store together even
though persistence migration carries much higher risk than a message-bus seam.
Stage 2 should re-sequence from the evidence above after the blocking decisions
in `open-questions.md` are answered.
