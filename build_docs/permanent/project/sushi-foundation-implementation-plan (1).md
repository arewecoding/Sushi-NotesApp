# Sushi — Foundation Restructuring Plan
### Research → Plan → Implement — A Process Guide for Codex

> Companion to `sushi-project-masterplan.md`, `sushi-canvas-implementation-plan.md`, and `sushi-calendar-implementation-plan.md`. This document is different in kind from those three: it does not specify code, schemas, or file-level tasks. It gives Codex the target-state context and the operating discipline needed to safely bring the *actual current codebase* — which this document's author has no visibility into — toward the architecture that's already been decided. Everything below Part 2 is process; everything in Part 2 is the context Codex needs to run that process correctly.

---

## How to Read This Document

Claude wrote this without repo access. Everything about *what exists today* is a hypothesis for Codex to verify, not a fact to build on. Everything about *what the target looks like* comes from actual product decisions (Arew3y's architecture sessions) and should be treated as reliable — but even that has one live inconsistency flagged in Part 3, which is itself the proof this discipline matters.

Three things this document is not:
- **Not a spec.** No Rust structs, no Pydantic models, no IPC payload shapes. Codex designs those during Stage 2, grounded in real research.
- **Not a task list.** The phase skeleton in Part 8 is a starting hypothesis for sequencing, not a checklist to execute literally.
- **Not optional to deviate from.** The *process* (Research → Plan → Implement, documentation at every stage, phase-sized commits) is the one thing that isn't up for revision without talking to Arew3y first.

---

## Part 1 — Operating Principles

These apply across all three stages, not just Implement.

1. **Restructure, don't rewrite.** Whatever currently works — SUSHI-6's Markdown vertical slice, at minimum — keeps working throughout. A rewrite of any specific piece needs an ADR explicitly justifying why restructuring in place isn't viable for that piece. Default assumption is always "adapt existing code," never "start over."
2. **Research before planning; plan before implementing.** This mirrors the diagnose-before-fix discipline already established for canvas work — don't skip a stage because the answer feels obvious. It usually isn't, and the cost of being wrong here is architectural, not a single bug.
3. **Every implementation phase is small, singular, tested, documented, and independently committed.** If a phase doesn't fit that shape, it's not one phase — split it.
4. **No silent architectural judgment calls.** Any nontrivial decision — including which of two conflicting docs is right — gets an ADR. Not a comment in code, not a Slack-style aside in a commit message. A real ADR, per the Part 7 template.
5. **Compile gates remain hard stops.** `svelte-check`, `py_compile`, `wasm-pack` where applicable, plus whatever test suites this plan establishes — all pass between phases, no exceptions.
6. **When research surfaces something Codex can't confidently resolve alone, it stops and documents the decision point instead of guessing.** Part 3 is a live example of exactly this kind of stop-point.

---

## Part 2 — Target State: What "Foundation" Means

This is the context. It's dense on purpose — trim it and Codex loses the reasoning behind the decisions, not just the decisions themselves.

### 2.1 — Kernel Services Layer

The kernel is pure plumbing — no UI, no page, no block, nothing plugin-facing beyond the services it exposes. Four kernel services are named in current architecture:

- **Event bus** — the shared internal messaging substrate plugins and kernel services communicate through.
- **Object store** — the content-addressed storage primitive underlying `.vdp` (see 2.5). Whether this is *the same* mechanism Calendar or other plugins should use for their own data, or a note-specific instance of a more general pattern, is explicitly open — flagged again in Part 10.
- **Scheduler** — reliably fires a registered callback at time T. Nothing more. It does not decide *when* things should fire (that's scheduling *policy*, owned by whichever plugin needs it — Calendar's reminders, Anki's spaced-repetition algorithm) — it only guarantees the wake-up happens. This was an explicit correction from an earlier "Resurfacing plugin" pitch that conflated policy with plumbing; don't reintroduce that conflation while implementing.
- **Agent Gateway** — the master/gateway MCP surface aggregating all plugin-level MCP servers, which the user can optionally connect external tools (Claude, GPT) to. See 2.4.

Nothing about these four should end up owned by a specific plugin. If research finds Scheduler-like or event-bus-like logic embedded inside a plugin, that's a gap to close, not a pattern to extend.

### 2.2 — Core Plugins & the Block/Plugin Contract

**The core-plugin bar** (refined, current version): a plugin is core if it (a) has a small, stable data model, (b) is generic enough that unrelated domain plugins would plausibly need it, and (c) *ships a working small-mode/block renderer* — not just a data model that's theoretically small enough to embed. Point (c) is the load-bearing one. A plugin doesn't earn core status by being simple; it earns it by proving it can render itself constrained to block size, in addition to its full-page view.

**One registry, not two systems.** Blocks (embedded in notes) and plugin pages/apps (full-screen, sidebar-launched) are the *same* underlying plugin contract at two render scales — not two mechanisms that need reconciling later. Every core plugin implements both.

**Current core plugin set:** Markdown/Text, Calendar, Tags/Graph, Timeline, Capture. (Capture and Timeline are both decided/adopted, not speculative — see 2.2.1 and 2.2.2. Neither is in this restructuring's immediate scope; both are named here because Calendar's own plan already assumes Tags/Graph and Timeline exist, and Codex should know they're coming even if not building them yet in every phase.)

**The block contract itself is explicitly not fully designed yet.** The agreed minimum shape is four responsibilities: **render, serialize, deserialize, version**. An optional second contract — `diff`/`applyPatch` — exists for block types that want finer-than-checkpoint history tracking (see 2.5); types that skip it just get whole-object snapshots, which is the default, not a degraded fallback. Beyond this minimum shape, the concrete interface (exact method signatures, how a block's data maps into `.vdp` resources without every block author needing to understand the container format, and the sandboxing/trust-boundary question for arbitrary block code) is open design work — this restructuring is likely where that gets nailed down, and it should produce an ADR, not just code.

**Sandboxing is named as a future requirement, not blocking now.** Third-party/custom blocks are an explicit later objective — for this restructuring, a small fixed set of first-party blocks is fine, and solving arbitrary-code sandboxing is out of scope. Don't let it creep in.

#### 2.2.1 — Timeline (core plugin, decided)
Distinct from Calendar: Calendar is *scheduled future time*; Timeline is *when something was actually captured*. Every block carries an implicit temporal address regardless of which plugin created it — this is what makes "what did I write on July 15th" a native cross-plugin query, and it's the thing that makes the diary framing literal rather than marketing.

#### 2.2.2 — Tags/Graph/Backlinks (core plugin, decided)
The mechanism that actually does the "notes are the place these ecosystems get pulled together" job, rather than just describing it. Kanban cards, calendar events, flashcards, and notes should all be graph-addressable with backlinks — zettelkasten-style traversal for both the user and an agent. Calendar's linked-note feature (already planned) depends on this directly.

#### 2.2.3 — Capture (core plugin, decided, out of immediate scope)
Frictionless, format-agnostic raw capture, with structuring deferred to a periodic agent review pass rather than real-time triage (real-time intervention would break the frictionless-writing ethos). Named here for completeness; not part of this restructuring's phase skeleton.

### 2.3 — Domain Plugins & the Dependency Rule

Domain plugins (Kanban, Anki-style flashcards, Project Management, Canvas) hold rich, plugin-specific data models that aren't required to expose a block-renderer until third-party blocks land. **Hard rule: domain plugins may depend only on core plugins and the kernel — never on each other directly.** Cross-domain needs get routed through, or promoted into, a core plugin. This turns what could be an arbitrary dependency mesh into two strict layers. If research finds a domain-to-domain dependency anywhere, that's a violation to flag, not a pattern to preserve.

### 2.4 — The Agentic/MCP Layer

Every plugin exposes a local MCP server to a shared contract. Internal plugin-to-plugin calls and external agent calls go through the same interface *where their needs overlap* — but this isn't full symmetry:

- MCP is the **lowest-common-denominator contract shape**. It's fine for coarse asks; it's likely too heavy (schema validation, IPC overhead) for latency-sensitive internal calls like live canvas sync. Internal calls can use a faster transport implementing the same contract shape.
- The **custom-built internal agent harness** (Arew3y is building this from scratch — not a third-party coding-agent product, and this is about Sushi's own in-app agent, unrelated to whatever tool is executing this restructuring) can have privileged capabilities beyond MCP — event-bus access, UI orchestration — with no ceiling imposed by external-agent compatibility.
- The **master gateway MCP**, exposed to external agents, is broad read/write access to very personal data, journal content included. A per-plugin/per-tool permission seam needs to be **designed now, even if not enforced yet.** This is a confidentiality mechanism, and it's independent of how capable the internal harness becomes — capability breadth and external visibility are separate axes, don't conflate them.

### 2.5 — The `.vdp` Persistence Model

This is the most detailed and most load-bearing part of the target architecture. Preserve all of it — trimming this section is where a restructuring plan would go wrong in a way that's expensive to unwind later.

**Container shape:** `.vdp` is a plain pseudo-directory — a real folder on disk, not a zip, not compressed. Everything for a note (blocks, canvas data, resources, manifest/metadata) lives inside it as one self-contained unit, specifically to avoid the "loose images and separate canvas files scattered elsewhere" problem. Only Sushi needs to understand `.vdp` as a coherent unit; on disk it's just a folder. Export, for now, is a direct folder copy — no zip step. Cross-platform single-icon appearance (macOS bundle UTI has native support; Windows/Linux don't) is explicitly deferred, not needed now.

**Core storage model — content-addressed objects + manifest + snapshot log** (this supersedes an earlier three-tier draft that had separate merkle-tree validation; don't resurrect that earlier draft if research finds traces of it):

- `objects/` — immutable, content-addressed blob store, native (uncompressed) formats, sharded by hash prefix to avoid flat-directory bloat. The filename *is* the content hash — integrity checking and deduplication both fall out for free, no separate mechanism needed.
- `manifest.json` — the current tree: a flat list of block entries, each carrying a stable `block_id` (identity across time) and a `content_hash` (current content). Both fields matter — plain git only infers renames after the fact via similarity heuristics; Sushi has explicit block IDs already and should keep using them as the join key across manifest, objects, and the SQLite index.
- **Snapshot log** — append-only, each entry pointing to a `tree_hash` (a historical `manifest.json` copy, itself just another content-addressed object — same mechanism, reused). Time travel = load an old tree hash, resolve its block entries against `objects/`, which are still valid because objects are immutable and only removed by explicit action (see retention below).
- This structure is inherently a merkle tree the moment content is hash-addressed. No separate validation tree is needed — hashing the tree *is* the validation.

**Checkpoint-only freezing, not per-edit.** During a session, edits happen against a mutable working copy. Crash durability during that window is SQLite WAL's job, not content-addressing's. Freezing into `objects/` (hash, write, update manifest, append one snapshot-log entry) happens only at: session-idle timeout, end of day, explicit manual save, or before/after an agent-driven edit. This gives session/day-granularity restore — the actual target granularity — with no delta-tracking machinery required to get there.

**SQLite's role — three distinct frequencies, one pipeline, always disposable:**
1. Durability of current state — WAL-mode buffering, constant and cheap.
2. Checkpoint (manifest rewrite) — atomic temp-file-plus-rename, periodic, decoupled from per-edit frequency.
3. Snapshot log entry — only at the coarser checkpoint triggers above.

SQLite is rebuildable from `manifest.json` at any time. It is a cache/index, never a source of truth — this is the same principle already established for `FileIndex` in the existing (possibly superseded — see Part 3) notes architecture, and it should hold everywhere this pattern is reused, including for any new SQLite index this restructuring introduces.

**Squash+compress is baseline; delta-tracking is not.** These solve different problems — squash+compress is pure space savings (pack old checkpoints, git-packfile style), content-agnostic. Delta-tracking requires a per-block-type unit-of-change definition (line-diff for text, add/move/remove for canvas, essentially-undiffable for images) — a genuinely harder, type-specific problem. Given the target is session/day-granularity restore, not per-edit undo, delta-tracking is not a baseline requirement. Don't build it unless a specific block type's own architecture doc calls for it via the optional `diff`/`applyPatch` contract.

**Retention is entirely user-controlled:**
- View and manually delete any specific old snapshot.
- Optional auto-cleanup: threshold-based deletion, or none at all (rely on squash+compress for space).
- Snapshot creation is both automatic (idle/end-of-day/agent-edit triggers) and manual (explicit button).
- **Deletion must be reference-counted GC, never naive file deletion** — because objects are deduplicated and shared across snapshots, an object is only safe to remove once *no* remaining snapshot or the current manifest references its hash. This is flagged in source material as an implementation note rather than a fully specified algorithm — the concrete reference-counting mechanism is still open design work for this restructuring to resolve, likely via its own ADR.

**Explicitly still open — do not treat these as decided, and do not silently pick an answer while implementing:**
- Whether an external edit to an object file (hash mismatch on load) is auto-adopted (re-hash, rename, update manifest — like `git add` on a dirty file) or rejected as corruption.
- The concrete GC/reference-counting implementation.
- Eager-root-hash vs. lazy-subtree revalidation split on load.
- Multi-device merge strategy at the snapshot-log ("which snapshot is HEAD") level — demoted to a known problem category, not yet a chosen approach.
- Per-block-type serialization details (e.g., canvas thumbnail/placeholder loading strategy) — deliberately deferred as a runtime detail, not architecture.

Each of these that this restructuring actually needs to touch should get its own ADR rather than an implicit decision buried in code.

### 2.6 — Local-First, Cloud-Later

Local and cloud storage use **different schemas connected by a sync layer** — not one shared/CRDT-style schema replicated both places. Local must stay transparent and portable: a user can understand and extract their own data (open the file, run a simple script) without needing Sushi itself to do the extraction. Cloud is opaque and backend-optimized, an implementation detail of the (not-yet-built) cloud service, not part of the user's data-ownership contract. User-controlled cloud storage (bring-your-own-bucket) is explicitly out of scope for now. None of this restructuring should need to touch cloud sync directly — it's context for why the local format is shaped the way it is, not a task.

---

## Part 3 — A Documentation Conflict Codex Must Resolve First

`sushi-project-masterplan.md`, an existing project file, describes a `.jnote` JSON format with a single monolithic `VaultService` owning an in-memory `FileIndex`, a `VaultWatcher`, and a registry of `ActiveNote` instances. That model has **no kernel/core/domain tiering, no `.vdp` content-addressed object store, no per-plugin MCP layer** — it's a different architecture from everything in Part 2.

This is a genuine conflict between two artifacts, not an error in this document. A plausible (unverified) explanation: SUSHI-6, the current singular execution focus, is a "Markdown block vertical slice" — plausibly built as a minimal proof-of-concept against a simplified backend structure, before or without the fuller kernel scaffold from Part 2 being implemented. The masterplan document may describe that pre-kernel state, or it may be stale documentation from an earlier product iteration entirely. **Codex cannot assume which without checking actual code.**

One more data point, worth internalizing rather than just noting: the brainstorm document Part 2 is drawn from lists Dexie.js as part of "the existing stack" as of its own write date — but more recent product decisions have since dropped Dexie.js in favor of SQLite. Even a single dated source document isn't reliably current by itself. **This is the reason Stage 1 exists at all** — no document, including this one, should be trusted over what the actual repository shows. Where this document and the real code disagree, the code (and the most recent explicit decision, if that's discoverable — commit history, Linear ticket descriptions, recent ADRs if any already exist) wins, and the disagreement gets documented, not silently overridden in either direction.

**This resolution is Research Task #1**, ahead of anything else in Stage 1. Its output should be an explicit finding in `current-state.md` (Part 4) plus an ADR (Part 7) if the resolution involves a genuine architectural choice rather than a simple factual finding.

> **Resolved, 2026-08-07 (SUSHI-237):** Factual finding, no ADR required. The live app is `.jnote` + `VaultService`/`ActiveNote` throughout — the July 12 migration reorganized directory structure and thinned the IPC layer, but did not change persistence or runtime ownership. SUSHI-6 (the `.vdp` vertical slice) is unimplemented Backlog. `sushi-project-masterplan.md` is stale on paths/IPC-count/test-claims but substantially correct about live persistence; this foundation plan is target-state only. Full detail in `docs/foundation/research/current-state.md`. **This did not resolve which target has authority going forward — see the new Part 3.5.**

---

## Part 3.5 — A Second Conflict Research Surfaced (This One Wasn't in Scope When This Doc Was Written)

Research found a document this plan's author had no visibility into: `build_docs/permanent/architecture/target-code-organization.md`, described as an already-*accepted* July 12 target — an incremental domain/application/infrastructure migration around the *current* formats (`.jnote` family), not the kernel/core/domain-plugin/`.vdp` model this document describes. The July 12 commits (`ac5f438`, `8ed9184`, `0cfb4b8`, `2556f40`) are real, executed work against that accepted target, not abandoned exploration.

This means there are now two target architectures with unclear seniority, not one target plus one stale legacy doc:

1. **July 12 target** — accepted, partially implemented, keeps current formats, cleans up layering.
2. **This foundation plan's target** — kernel/core/domain plugins, `.vdp`, per-plugin MCP — written later, never explicitly reconciled with (1) in any doc research could find.

**This is now the actual Research Task #1**, superseding the narrower masterplan-vs-target framing above. It is explicitly an Arew3y decision, not something Research or Stage 2 planning should resolve unilaterally — see Open Question 1 in `docs/foundation/research/open-questions.md`. Stage 2 cannot proceed until it's answered.

> **Resolved, 2026-08-07 — ADR-0001:** the kernel/core/domain-plugin + `.vdp` architecture is the target. July 12's reorganization is retained as the working substrate the plugin classification gets applied to (see SUSHI-241), not reverted. Two direct consequences, also written up as ADRs: `.vdp` is confirmed as the canonical local working format (ADR-0002 — SUSHI-12's single-file package question turned out to be about export packaging, a separate and non-blocking concern), and a pragmatic default on SQLite/durability ownership (ADR-0003, status Proposed — narrower and less certain than the other two, flagged as such). Q5 (domain classification) is no longer blocking Stage 2 start; it's tracked as SUSHI-241 and should land early. Full ADRs: `ADR-0001-target-architecture-authority.md`, `ADR-0002-vdp-canonical-local-format.md`, `ADR-0003-sqlite-ownership-pragmatic-default.md`.

---

## Part 4 — Stage 1: RESEARCH

**Goal:** produce an accurate, evidence-based picture of what the codebase actually is today, mapped against the target in Part 2, without assuming either this document or `sushi-project-masterplan.md` is correct about current state.

**Method — read real things, not summaries of real things:**
- Actual source files: backend service structure, IPC command set, current file format(s) in use, current block system, whether anything resembling an event bus / object store / scheduler / agent gateway exists in any form (even partial or differently-named).
- Git history — commit messages and dates around SUSHI-6 and any architecture-adjacent commits, for evidence of *when* and *why* current state diverged from (or matches) Part 2.
- Existing tests, if any. `sushi-project-masterplan.md` lists "no automated tests — manual smoke testing only" as a known limitation — **treat this as unverified, not fact**, but if confirmed, it has a direct consequence for Stage 3: testing infrastructure itself becomes an early phase, since "every phase has proper tests" isn't satisfiable without a harness to write them in.
- Linear (team: Sushi) — what SUSHI-6 and adjacent tickets actually scoped, versus what got built, if there's daylight between the two.

**Deliverables** (suggested location: `docs/foundation/research/` — adjust if the repo already has a docs convention; check for one before inventing a new one):

- `current-state.md` — inventory of what exists, with concrete file/path references, not impressions.
- `gap-analysis.md` — Part 2's target vs. actual current state, itemized, each gap tagged with a rough size/risk estimate (small/medium/large, low/medium/high risk).
- `open-questions.md` — anything Research surfaces that it can't resolve with evidence, including the Part 3 conflict's resolution (or the finding that it remains genuinely ambiguous and needs Arew3y's input).

Research is not implementation. Nothing gets restructured during this stage — only observed and documented.

---

## Part 5 — Stage 2: PLAN

**Goal:** convert Stage 1's gap analysis into a phased, incremental roadmap that closes the gaps without a rewrite.

**Principles:**
- **Dependency-ordered.** Kernel services before core plugins; core plugins before the domain plugins or feature work that needs them. Part 8 gives a starting hypothesis for this ordering.
- **Each phase is independently revertible and shippable.** If a phase can't stand on its own — tested, documented, working — it's not sized correctly yet.
- **Explicit non-goals per phase**, stated as plainly as the goals. This is the same scope-discipline principle already established for this project generally (the existing "singular near-term execution focus" pattern) — applied here at the phase level so restructuring work doesn't balloon into a rewrite one "while I'm in here" change at a time.
- **No big-bang rewrite, ever**, per Part 1's first principle. If Stage 2 finds itself wanting to replace a whole subsystem at once, that's a signal to break it into smaller phases, not a green light for a rewrite phase.

**Deliverables** (suggested location: `docs/foundation/plan/` — one overview doc plus one doc per phase):

Each phase doc should cover, at minimum: goal, dependency reasoning (why this phase is sequenced where it is), explicit non-goals, a task list at the outcome level ("what," not "how" — save the "how" for actual implementation), a test plan (what needs unit/integration/e2e coverage and why, not literal test code), which docs need updating as a result, which ADRs are anticipated or required, and a definition of done.

**ADRs get written during this stage for any nontrivial decision** — including the open `.vdp` questions from Part 2.5 that a given phase actually needs to resolve to proceed. Use the Part 7 template.

---

## Part 6 — Stage 3: IMPLEMENT

Only begins once Stage 1 and Stage 2 deliverables exist. Recommended (not imposed) checkpoint: pause for Arew3y's review after Stage 2 completes and before Stage 3 begins, especially given the Part 3 conflict — and again after each phase's commit, consistent with the existing working pattern of reviewing agent output before approving the next step.

**Per-phase loop:**
1. Implement the phase's tasks.
2. Write and run tests appropriate to what changed:
   - **Unit** — core logic in isolation (object store operations, manifest diffing, event bus dispatch, scheduler firing, etc., as applicable to the phase).
   - **Integration** — IPC command flows end-to-end against a temp vault, i.e., the Python↔frontend contract actually working, not just each side mocked.
   - **E2E** — only where a real user-facing flow changes as a result of the phase (e.g., if a phase touches the note save path, an e2e "create → edit → save → relaunch → verify" test earns its cost; don't add e2e coverage for purely internal restructuring that has no user-visible flow).
3. Update `docs/` so it reflects the new actual state — not a batch job at the end, every phase leaves documentation accurate. This directly closes the loop on the Part 3 problem: stale docs are exactly how that conflict happened in the first place.
4. Confirm compile gates pass (`svelte-check`, `py_compile`, `wasm-pack` where relevant, plus whatever test suites now exist).
5. Commit — one commit per phase, message referencing the phase doc and any ADRs it touched.
6. Move to the next phase.

If a phase turns out to need a test type or tooling that doesn't exist yet in the repo (e.g., no e2e framework at all), bootstrapping that tooling is itself phase-worthy work — don't skip tests because the harness is missing; add the harness.

---

## Part 7 — Documentation Standards & Templates

### ADR Template

```
# ADR-XXXX: <Decision Title>

Status: Proposed | Accepted | Superseded by ADR-YYYY
Date: YYYY-MM-DD

## Context
What situation, tension, or research finding prompted this decision?

## Decision
Stated plainly, one or two sentences.

## Alternatives Considered
What else was on the table, and why it wasn't chosen.

## Consequences
What this makes easier, what it makes harder, what it forecloses,
what follow-up work (including other ADRs) it implies.
```

### Research Doc Template

```
# Research: <Topic>

Date:

## Scope
What was investigated, and why.

## Method
What was actually read/run/checked — file paths, git log ranges,
tickets consulted.

## Findings
Current state, itemized, with concrete references.

## Gap vs. Target
Part 2's target vs. actual, itemized.

## Open Questions / Conflicts
Anything unresolved, especially disagreements between source docs.

## Recommendation
Non-binding input to Stage 2 — Plan may take a different approach.
```

### Phase Plan Template

```
# Phase <id> — <Title>

Depends on:
Unblocks:

## Goal

## Explicit Non-Goals

## Tasks
(Outcome-level — "what," not "how.")

## Test Plan
- Unit:
- Integration:
- E2E:

## Documentation Updates Required

## ADRs Referenced / Required

## Definition of Done

## Commit
Message format: foundation(phase-<id>): <summary>
```

### Suggested `docs/` Layout

```
docs/
├── adr/
│   └── 0001-<title>.md, 0002-..., etc. — numbered, never renumbered or deleted
├── foundation/
│   ├── research/
│   │   ├── current-state.md
│   │   ├── gap-analysis.md
│   │   └── open-questions.md
│   └── plan/
│       ├── overview.md
│       └── phase-<id>-<title>.md   (one per phase)
└── architecture.md   — living summary of current actual architecture,
                         updated every phase, not just at the end
```

If the repo already has a `docs/` convention that conflicts with this, follow the existing one and note the deviation in `current-state.md` rather than introducing a second competing convention.

---

## Part 8 — Suggested Phase Skeleton (Non-Binding)

> **Superseded, 2026-08-07:** research confirmed this skeleton isn't adoptable as written — the testing-harness phase assumed zero tests where a partial, non-reproducible harness actually exists (different fix), and bundling event bus with object store hid a large risk gap between the two (Medium/Medium vs. Large/High per `gap-analysis.md`). Left below for its reasoning, not as the sequencing Stage 2 should follow. Real re-sequencing happens in Stage 2, after the Part 3.5 / open-questions.md blockers are answered.

This is a starting hypothesis for Stage 2 to validate, reorder, split, or discard based on actual research — not a plan Codex should treat as pre-approved. Ordering follows the dependency logic in Part 2: kernel before core, core before the things that need it.

### Part 8.1 — Actual First Phases (Ticketed, 2026-08-07)

With ADR-0001 resolving target authority, four phases are now open, sequenced by risk per `gap-analysis.md` rather than by the hypothesis below. Deliberately excludes the object store / `.vdp` migration itself (Large/High risk) — these are the lower-risk pieces everything else needs first.

| Phase | Ticket | Why it's early |
|---|---|---|
| Ground the block/plugin contract using the *existing* Markdown block, no `.vdp` dependency | SUSHI-238 | Blocks SUSHI-5, which SUSHI-5 itself calls the highest-priority blocker — but doesn't need persistence work to exist first |
| Kernel event bus, minimal | SUSHI-239 | Medium/Medium risk, real substrate for Scheduler/Agent Gateway later; parallelizable with SUSHI-238 |
| Fix test-suite reproducibility + persistence characterization coverage | SUSHI-240 | Data-safety net the eventual object-store/`.vdp` migration depends on — not "bootstrap from zero," 13 test files and 56 passing tests already exist |
| Map current domains to kernel/core/domain-plugin classification | SUSHI-241 | Cheap design/doc task, resolves Open Question 5, makes the no-domain-to-domain-dependency rule evaluable |

SUSHI-6 (the `.vdp` migration of Markdown) is resequenced behind SUSHI-238 and the not-yet-ticketed object-store work. SUSHI-5 now points at SUSHI-238 as its build-order evidence instead of SUSHI-6.

Object store, `.vdp` migration, scheduler, agent gateway, and MCP layer remain future phases — not started, deliberately, until the above land.

### Original Hypothesis (Superseded, Kept for Its Reasoning)

- **Testing harness bootstrap** — if Research confirms the "no automated tests" limitation is real and current, this has to come before anything else can honestly claim "proper tests."
- **Kernel event bus + object store, minimal** — the substrate the rest of the kernel and every core plugin sits on.
- **`.vdp` container format + migration path** — from whatever format Research finds actually in use today, with an explicit, tested, no-data-loss migration — this is the highest-risk phase in the whole restructuring, since it touches persistence directly.
- **Block/plugin contract formalization** — the registry, and the render/serialize/deserialize/version interface at a concrete (not just conceptual) level, likely requiring its own ADR per Part 2.2's note that this isn't fully designed yet.
- **Kernel scheduler + agent gateway, minimal/stubbed** — doesn't need to be feature-complete, needs to exist as a real seam other work can build against.
- **Retrofit existing Markdown/Text functionality onto the new contract** — the first real core plugin proving the pattern end-to-end (full-page and small-mode), not a fresh scaffold with no working functionality behind it.
- **Tags/Graph core plugin, minimal** — Calendar's linked-note feature depends on this directly.
- **Timeline core plugin, minimal**.
- **MCP layer — per-plugin local server + master gateway scaffold** — can be intentionally thin at first; the permission-gating seam from Part 2.4 needs to exist even if not fully enforced yet.

Only after this is Calendar (already planned in `sushi-calendar-implementation-plan.md`) safely buildable as a genuine core plugin rather than something bolted onto whatever currently exists.

---

## Part 9 — Definition of Done for Foundation Work

- Kernel services (event bus, object store, scheduler, agent gateway) operational and tested, each doing only what Part 2.1 assigns it — no policy logic leaking into Scheduler, no plugin-specific logic leaking into the object store.
- `.vdp` format in place — or, if a specific piece of it was deliberately deferred or modified, an ADR documenting exactly why — with migration from whatever preceded it verified against real data, no loss.
- At least one core plugin (Markdown/Text) fully working against the finalized contract, both full-page and small-mode rendering — this is the proof the contract actually works, not just documentation claiming it does.
- Tags/Graph and Timeline minimally operational, since Calendar's own plan assumes both exist.
- `docs/` accurately reflects real code state — checked, not assumed.
- Existing functionality is regression-free per the test suite established during this work.
- No architectural decision made during this restructuring is left undocumented — every nontrivial call has an ADR.

---

## Part 10 — Relationship to the Calendar Plan

`sushi-calendar-implementation-plan.md` was written before this document existed, and its Phase 0 made a pragmatic, Calendar-specific storage call: plain `.jcal` JSON files as source of truth, plus a disposable SQLite index — deliberately *not* routed through the `.vdp` content-addressed model, on the reasoning that events are relational records, not document blocks.

That reasoning still holds on its own terms, but it was made without knowing what the kernel object store (Part 2.1) would actually look like once real. Once this foundation work lands, that choice should be **explicitly revisited**, not just left as-is by default: does Calendar's event storage belong on a general-purpose kernel object store instead of a bespoke format? This deserves its own research pass and likely its own ADR when Calendar work resumes — flagging it here so it isn't lost between documents.

More directly, Calendar cannot really start until three things from this restructuring exist: the kernel event bus and object store (Calendar's reminder flow depends on the Scheduler, which depends on the event bus), the Tags/Graph core plugin (Calendar's note-linking feature depends on it directly, not optionally), and a formalized block/plugin contract (Calendar's own Phase 10 — the small-mode renderer — needs a real contract to implement against, not a hypothetical one it has to guess at).

---

*This document is the process authority for foundation-level restructuring work. Update Part 3's conflict-resolution status and Part 9's checklist as Stage 1 and Stage 2 deliverables land.*
