# Sushi Issue Execution SOP

Use this for substantial tasks. Tiny edits can use the same spirit without a
formal plan.

## Goal

Leave the codebase healthier and easier to continue than it was before the
task. Understand first, work in phases, validate each meaningful boundary, and
record only durable context.

## Source Order

1. User instructions in the current conversation.
2. Root `AGENTS.md` and `agent_docs/`.
3. Canonical docs in `documentation/`.
4. Architecture and engineering memory in `build_docs/permanent/`.
5. Session notes in `build_docs/sessions/`.
6. Current code and tests.

Current code wins over stale docs. When docs disagree with code, say so and
either update the docs or ask before making a broad correction.

## Standard Workflow

### 1. Orient

- Check branch and worktree state.
- Identify unrelated changes and leave them alone.
- Read `agent_docs/NAVIGATION.md` and the task-specific docs.
- Inspect existing code, tests, and related docs before editing.

### 2. Plan

For substantial work, write a short plan in the conversation or a session
artifact:

- goal and non-goals;
- affected files/modules;
- contracts at risk;
- implementation phases;
- validation plan;
- rollback or abandonment path.

### 3. Implement

- Work in small coherent phases.
- Keep behavior changes separate from structural moves where practical.
- Update tests and docs in the same phase as the behavior they protect.
- Preserve IPC and persisted data compatibility unless migration is explicit.

### 4. Validate

- Run focused checks for the changed area.
- Run broader checks when the blast radius justifies it.
- Distinguish current-change failures from unrelated baseline failures.
- Capture exact commands and outcomes in the final response.

### 5. Handoff

For large or multi-turn tasks, create or update a dated session note under
`build_docs/sessions/YYYY-MM-DD-topic/README.md` when it will help a future
session resume. Do not create session notes for every small edit.

## When To Update Docs

Update `agent_docs/` when agent workflow rules change.
Update `documentation/` when current product/developer behavior changes.
Update `build_docs/permanent/` when architecture, research, or operational
knowledge becomes durable.
Use `build_docs/sessions/` for temporary phase notes and handoffs.

## Definition Of Done

- The requested behavior or documentation exists.
- Unrelated user changes were preserved.
- Relevant tests/checks were run or skipped with a clear reason.
- Contract, persistence, security, and architecture risks were reviewed.
- Final response names changed areas, validation, and remaining risks.

