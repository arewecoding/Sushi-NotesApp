# Sushi Issue Execution SOP & Mode Discipline

Use this SOP for all non-trivial tasks. It binds **Linear** (work and scope tracking), **Compound Engineering (`/ce-*`)** (structured workflows), **Git** (code history), and **Compounding** (continuous learning) into a single disciplined loop.

---

## 1. Source of Truth Hierarchy

1. Explicit user instructions in the current conversation.
2. Root `AGENTS.md` and `agent_docs/` guardrails.
3. Active Linear issue (`SUSHI-###`) via `linear-mcp-server` (Team: `Sushi`).
4. Prior solved learnings in `build_docs/permanent/solutions/` and vocabulary in `CONCEPTS.md`.
5. Canonical docs in `documentation/` and architecture records in `build_docs/permanent/architecture/`.
6. Current code and tests (when code and docs disagree, flag the drift and align them).

---

## 2. Linear Work-Tracking Discipline (`linear-mcp-server`)

Linear tracks **what** we are building and **why**; Git tracks **how** the code evolved.

1. **No Ghost Work:** Every non-trivial feature, bugfix, refactor, or spike must correspond to a Linear issue (`SUSHI-###`) in the **Sushi** team.
   - At task start, query Linear (`get_issue` or `list_issues`) if an issue exists, or create one (`save_issue`) when starting approved new work.
2. **Status Hygiene:**
   - Transition issue to **In Progress** when creating/switching to the working branch (`<type>/SUSHI-###-<slug>`).
   - Transition to **In Review** or **Done** only after validation passes and commits are recorded.
3. **Strict Scope Firewall:**
   - The Linear issue defines **In Scope** vs. **Out of Scope**.
   - **Never scope-creep an active branch.** If you discover an unrelated bug, tech-debt item, or feature idea while coding, do **not** fix it inline unless it is a 2-line blocker for the current task. Instead, create a follow-up Linear issue (`save_issue`) or note it in the final response.
4. **Traceability:** Record the branch name, key architectural decisions, and validation summary on the Linear issue when completing substantial work.

---

## 3. Execution Modes: Know When to Plan, Experiment, Code, or Review

Never jump straight into writing production code when requirements or technical feasibility are unclear. Select the explicit mode that matches the task's uncertainty:

| Mode | Trigger Condition | Skill / Branch | Expected Output |
|---|---|---|---|
| **1. Explore** | Requirements, UX flow, or scope are vague or ambitious. | `/ce-brainstorm` | Requirements-only plan with clear scope boundaries and non-goals. |
| **2. Plan** | Requirements are clear, but work touches multiple layers (Svelte <-> IPC <-> Python <-> SQLite/Rust) or >1 commit. | `/ce-plan` | Durable plan in `build_docs/permanent/plans/` + public service/IPC interfaces defined first (`Interface Before Implementation`). |
| **3. Experiment (Spike)** | Unknown feasibility (e.g., WASM stroke math, new algorithm, performance bottleneck). | `/ce-prototype` or `/ce-bakeoff` on `exp/SUSHI-###-<slug>` | Throwaway or isolated proof-of-concept. **Never merged directly to `main`.** |
| **4. Execute (Code)** | Approved scope and clear design. | `/ce-work` on `feat\|fix\|refactor/SUSHI-###-<slug>` | Clean, SOLID, tested code committed in small atomic units (50–250 LOC) via `/ce-commit`. |
| **5. Review** | Implementation complete, prior to merge or handoff. | [`thermonuclear_code-review.md`](thermonuclear_code-review.md) + `/ce-code-review` | Ruthless structural audit: eliminate spaghetti branching, enforce file-size caps, and apply "code judo" simplifications. |
| **6. Compound** | Verified solution to a non-obvious problem or session friction discovered. | `/ce-compound` + [`policy_evolution_log.md`](policy_evolution_log.md) | Durable learning in `build_docs/permanent/solutions/` and/or causal policy refinement in `policy_evolution_log.md`. |

---

## 4. Standard Step-by-Step Workflow

### Step 1: Orient & Load Progressive Context
1. Run `git status --short --branch` and preserve any unrelated user changes.
2. Read `agent_docs/NAVIGATION.md` and load **only** the Tier 1 docs for the task (`subagent-and-context-policy.md`).
3. Check the active `SUSHI-###` Linear issue and scan `build_docs/permanent/solutions/` for prior learnings in the target domain.
4. Delegate broad file/symbol searches or log scraping (`debug_trace.log`) to a `flash_lite` or `flash` subagent (`subagent-and-context-policy.md`).

### Step 2: Design Interfaces Before Implementation
- For any new or modified service, IPC command, or block plugin, define the public method signatures, Pydantic models / TypeScript types, and docstrings **first**.
- Wait for user review on non-trivial architectural contracts before implementing method bodies.

### Step 3: Implement with TDD & Atomic Commits
- **Bug Fixes:** Reproduce the failure first via a unit test or `debug_trace.log` instrumentation; fix the root cause; keep the regression test.
- **Refactors:** Separate mechanical moves/extractions into their own commit before changing behavior.
- **Features:** Gate phase-boundary features behind `flag("feature_name")` (Python) and `FLAG_*` (Svelte). Write unit/contract tests in the same commit as the service/domain logic.

### Step 4: Thermo-Nuclear Self-Review & Validation
- Audit your own diff against [`agent_docs/thermonuclear_code-review.md`](thermonuclear_code-review.md):
  - Did any file cross 250 lines (Svelte) or 1,000 lines (repo-wide)?
  - Can a "code judo" reframing delete branches, wrappers, or state flags?
  - Are all layers strictly downward (`Components -> IPC Clients -> Commands -> Services -> Domains -> Infrastructure`)?
- Run the focused validation commands from `agent_docs/testing-validation.md`.

### Step 5: Handoff & Compounding Retrospective
- Update the Linear issue status/comments.
- For multi-session work, update `build_docs/sessions/YYYY-MM-DD-topic/README.md` or run `/ce-handoff`.
- Run `/ce-compound` if non-obvious technical reasoning was discovered.
- If agent workflow friction or token waste occurred, log a causal entry in [`agent_docs/policy_evolution_log.md`](policy_evolution_log.md) before refining `agent_docs/`.
