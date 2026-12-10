# Context Hygiene & Subagent Delegation Policy

This document governs how coding agents collect context without wasting tokens and how they delegate bounded or menial tasks to subagents across model tiers.

---

## 1. Progressive Context Loading (Zero-Bloat Protocol)

Never load the entire `agent_docs/`, `documentation/`, or `build_docs/` tree into context. Collect context in four strict tiers:

| Tier | What to Load | Token Budget / Constraint |
|---|---|---|
| **Tier 0: Entry & Routing** | `AGENTS.md` + `agent_docs/NAVIGATION.md` + `git status --short --branch` | Mandatory on task start. Identifies changed files and routes to Tier 1. |
| **Tier 1: Guardrails & Prior Learnings** | Only the 1–3 task-specific files from `NAVIGATION.md` + matching learnings in `build_docs/permanent/solutions/` + active Linear issue (`SUSHI-###`) | Read before proposing or editing. Do not read unrelated guardrail docs. |
| **Tier 2: Target Code Slice** | Exact files under modification, their direct callers/callees, and their unit/contract test files | Prefer targeted line reads (`StartLine`/`EndLine`) or delegate wide searches to a `flash` subagent. |
| **Tier 3: Deep Reference** | `documentation/backend-architecture.md`, ADRs in `build_docs/permanent/architecture/`, or historical session logs | Load **only** when changing cross-domain architecture, persistence schemas, or unresolved historical bugs. |

### Context Preservation Rules
- **Never dump raw logs into main context:** When inspecting `debug_trace.log` or long test outputs, either filter with narrow shell commands (`Select-String`, `Get-Content -Tail 80`) or delegate log extraction to a `flash_lite` / `flash` subagent.
- **Compact early:** If a session accumulates heavy exploration history before implementation, summarize findings into a task/plan artifact or recommend `/compact`.

---

## 2. Subagent Model Tiering Policy (`invoke_subagent`)

The primary agent acts as the **Architect & Orchestrator**. Offload menial, repetitive, or high-volume read tasks to lighter subagents (`flash_lite` / `flash`) so the primary context remains sharp and token-efficient.

### Model Selection Matrix

| Model Tier | Subagent Type | When to Use | Examples |
|---|---|---|---|
| **`flash_lite`** | `research` | Fast, mechanical, single-hop lookups or log/text extraction with zero architectural judgment. | - Scraping `debug_trace.log` for a specific error/timestamp.<br>- Counting file lines or checking for forbidden patterns (`os.getcwd()`, `any`, magic numbers).<br>- Listing all IPC command names or test files in a folder. |
| **`flash`** | `research` or `self` | Multi-file reconnaissance, symbol usage tracing, mechanical test/fixture drafting, or doc cross-checking. | - Tracing a command from Svelte Component -> IPC Client -> Python Command -> Service.<br>- Scanning `build_docs/permanent/solutions/` and `documentation/` for prior context.<br>- Writing repetitive unit test cases or Pydantic DTOs from an explicit spec. |
| **`inherit`** (Default) | `self` or `research` | Tasks requiring standard codebase reasoning in an isolated context window. | - Implementing a well-scoped sub-feature or refactoring a module in an isolated workspace.<br>- Investigating a subtle bug across two layers. |
| **`pro`** | `self` or `research` | High-complexity architectural analysis, cross-runtime debugging (Svelte + Rust WASM + Python), or harsh quality reviews. | - Running a full [`thermonuclear_code-review.md`](thermonuclear_code-review.md) audit on a branch diff.<br>- Designing complex state machines, GraphRAG pipelines, or WASM coordinate geometry. |

---

## 3. Subagent Prompting Contract (Mandatory for `flash_lite` / `flash`)

Weaker models excel when given tight constraints and fail when given vague, open-ended goals. Every `invoke_subagent` call MUST include:

1. **Concrete Objective:** One sentence stating the exact question to answer or artifact to produce.
2. **Bounded Search Scope:** Explicit directories, file paths, or glob patterns to inspect (and what to ignore, e.g., `node_modules`, `.svelte-kit`, `target`).
3. **Strict Output Contract:** Ask for a compact, structured return (e.g., *"Return at most 25 bullet lines with exact `path:line` citations and 1-line summaries; do not paste whole files"*).
4. **Write Boundary:** Explicitly state `READ-ONLY` unless the subagent is intentionally assigned an isolated write slice.

### Workspace Isolation for Write Subagents
- When delegating parallel code edits to `self` subagents, use `Workspace: "share"` or `Workspace: "branch"` if changes touch overlapping areas, or assign strictly disjoint file sets in `Workspace: "inherit"`.
- **Reactive Wakeup:** Never poll subagents in a loop. Launch parallel subagents, continue independent local work (or end the turn), and let the system wake you on completion.
