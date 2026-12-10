# Foundation Research: Open Questions

- Date: 2026-08-07
- Tracking: [SUSHI-237](https://linear.app/are-we-coding/issue/SUSHI-237/research-current-foundation-architecture-against-restructuring-target)
- Status: Research complete; questions 1-4 resolved, later questions tracked

## Blocking Before Stage 2

### 1. Which target architecture has authority?

The accepted July 12 target in
`build_docs/permanent/architecture/target-code-organization.md` describes an
incremental domain/application/infrastructure migration around current formats.
The newer foundation plan requires kernel/core/domain plugins, per-plugin MCP,
and `.vdp` persistence. These can be reconciled, but the repository does not say
whether the foundation model supersedes, extends, or sits above the July 12
model.

Decision needed from Arew3y: declare the relationship before Stage 2. This is an
ADR-worthy choice because it determines ownership and dependency direction for
every phase.

### 2. Is `.vdp` the approved canonical local format or still a proposal?

The foundation plan calls `.vdp` decided. SUSHI-6 and SUSHI-234 also assume it,
but both remain Backlog and no implementation exists. SUSHI-12 separately says a
portable single-file note package is unsettled. That issue may concern export
rather than canonical storage, but the distinction is not documented.

Decision needed: confirm canonical working format, export/package format, and
whether `.vdp` means a directory only. Record the answer before designing a
migration.

### 3. What owns mutable note durability?

Current notes are durably saved through atomic `.jnote` replacement. The target
says SQLite WAL buffers the mutable working copy and manifests are checkpointed
less frequently. SUSHI-8 says SQLite's final role is still TBD. The existing
code also has two SQLite uses: an in-memory vault index and a persistent knowledge
FTS database.

Decision needed: define source-of-truth boundaries, crash-recovery authority,
database placement, and whether vault metadata and knowledge search remain
separate databases. This requires an ADR before `.vdp` planning.

### 4. What is the first enforceable plugin boundary?

The target names a contract spanning render, serialize, deserialize, and version,
but Python and Svelte cannot literally implement one language-level interface.
The current code has a Python creation registry and a separate Svelte dispatch
chain.

Resolved by SUSHI-238 and ADR-0004. A packaged declarative JSON registry owns
cross-runtime registration metadata. Python and Svelte keep executable adapters
keyed by the same plugin ID. The grounded `core.markdown` entry declares
render/serialize/deserialize/version responsibilities, the existing full-page
`RichTextBlock` renderer as available, and small-mode as planned. SUSHI-5 can now
consume working evidence without assuming SUSHI-6 exists.

### 5. What does “plugin” mean for current domains?

Notes, vault, knowledge/search, PDF, canvas, and agents are currently code domains,
not runtime plugins. The foundation plan classifies Markdown, Tags/Graph,
Timeline, Calendar, and Capture as core plugins, while Canvas is a domain plugin.

Decision needed: map existing domains/features to kernel, core plugin, domain
plugin, application coordinator, or infrastructure. Without this map, the
domain-to-domain dependency rule cannot be evaluated consistently.

### 6. What is the external-agent threat and permission model?

The internal agent runtime is operational, but external gateway access is absent.
The target requires a permission seam now even if enforcement comes later.

Decision needed before gateway design: default deny/allow policy, user consent
scope, per-plugin vs. per-tool grants, path/content redaction, audit logging, and
revocation semantics. This is security-sensitive and requires an ADR.

## Blocking Before Persistence Implementation

### 7. What is the exact `.jnote` migration/rollback contract?

Open details include sidecar resource relocation, stable block/note identity,
partially migrated vaults, external tools editing `.jnote`, downgrade behavior,
and verification against real user data without exposing it. Research found no
characterization suite for the current vault save/watch/resource workflow.

### 8. How is object reachability and GC made crash-safe?

The target requires reference-counted GC but does not choose stored reference
counts, mark-and-sweep reachability, transaction journaling, or repair behavior.
The algorithm must account for the current manifest, all retained snapshots,
failed checkpoint writes, and concurrent reads.

### 9. What are checkpoint trigger semantics?

“Idle,” “end of day,” “manual save,” and before/after agent edits need exact
definitions across process restart, sleep/wake, timezone changes, and failed
agent operations. The scheduler should provide wake-up mechanics without owning
these policies.

### 10. How do external edits work after content addressing?

This is partly resolved: Linear SUSHI-9 is newer and explicitly chooses reject +
flag + fallback by default, with auto-adopt deferred. Still open are the user
recovery flow, whether a modified object is quarantined, and how a note loads when
only one block fails integrity.

### 11. Eager root validation or lazy subtree validation?

The target deliberately leaves this open. The first implementation needs a
correctness baseline and measurable performance threshold before optimizing.

### 12. What is the snapshot-log concurrency/HEAD model?

Cloud sync is out of scope, but local concurrent processes, external copies, and
crash recovery can still create competing heads. Define the single-device rule
now without prematurely choosing multi-device merge.

## Testing and Delivery Questions

### 13. What is the supported Python test command and dependency set?

Two test modules use `pytest`, but `pytest` is not available in the current local
environment or declared in `src-tauri/pyproject.toml`. `unittest discover` imports
those modules and fails after 56 successful tests. Decide whether pytest is the
canonical runner or the suite must remain standard-library compatible.

### 14. Must baseline frontend diagnostics be cleared before foundation phases?

`npm run check` currently has real Canvas/PDF/table type errors, plus sandbox-only
style preprocessing errors in this research environment. A hard compile gate is
not meaningful until repository errors are separated from environment errors and
the supported check is clean.

### 15. What minimum characterization suite protects current local-first behavior?

Before persistence work, coverage is needed for create/edit/save/reload,
autosave flush, watcher echo suppression, external hot swap, resource sidecars,
move/rename/duplicate, malformed files, and crash/interrupted writes. Decide the
unit/integration/E2E split and supported temp-vault harness.

## Non-Blocking or Explicitly Deferred

- Third-party block sandboxing: future requirement, not foundation blocker.
- Multi-device snapshot merge: known future problem; do not solve in baseline.
- Per-block delta tracking: optional and out unless a block-specific ADR requires
  it.
- Cross-platform single-icon/bundle presentation: deferred.
- Bring-your-own cloud storage and cloud schema: out of scope.
- Calendar storage on a general kernel object store: revisit when Calendar work
  resumes, after the kernel object-store contract is concrete.

## Resolved During Research

- **What runs today?** `.jnote` + `VaultService`/`ActiveNote`, not `.vdp`.
- **Was SUSHI-6 implemented?** No; it remains Backlog and no matching commit or
  source path exists.
- **Are there automated tests?** Yes, but the harness is partial and currently
  not reproducible from declared dependencies.
- **Does an agent runtime exist?** Yes; it is internal chat infrastructure, not
  the master/per-plugin MCP gateway.
- **Hash mismatch default?** Linear SUSHI-9 chooses reject/flag/fallback;
  auto-adopt remains deferred.
- **Target authority?** ADR-0001 makes the kernel/core/domain-plugin foundation
  target authoritative while retaining the July package structure as substrate.
- **Canonical working format?** ADR-0002 defines `.vdp` as a directory; SUSHI-12
  remains export packaging rather than local working storage.
- **Mutable durability default?** ADR-0003 adopts SQLite WAL as the pragmatic
  working-state default with checkpointed manifests.
- **First plugin boundary?** ADR-0004 and SUSHI-238 ground the shared registry on
  the current Markdown path.

## Research Stop Point

Stage 1 is complete and questions 1 through 4 now have explicit decisions.
Stage 2 may proceed ticket by ticket. Questions 5 and 6 remain inputs to their
affected later phase documents; they do not reopen the settled target authority,
`.vdp` working format, SQLite default, or grounded Markdown boundary.
