# Sushi Agent Docs

These docs are the lightweight operating guide for coding agents working on
Sushi. They adapt broad engineering standards to this specific codebase instead
of copying a large generic documentation library wholesale.

Use this directory as a router plus checklists:

- Start with `../AGENTS.md`.
- Use `NAVIGATION.md` to choose the smallest relevant reading set.
- Revisit the relevant checklist before final response.

## Document Map

| Doc | Use When |
|---|---|
| `NAVIGATION.md` | Choosing what to read for a task |
| `codebase-health.md` | Any code change or review |
| `architecture-rules.md` | Moving code, changing layers, or touching domain boundaries |
| `frontend-rules.md` | Svelte UI, stores, layout, editor, PDF, canvas, or chat UI |
| `backend-ipc-rules.md` | Python services, IPC commands, persistence, search, agents, or Tauri bridge |
| `testing-validation.md` | Planning or reporting validation |
| `git_guidelines.md` | Branches, commits, PR prep, or any Git state change |
| `issue_execution_sop.md` | Larger tasks that need a visible plan and handoff |

## Documentation Split

- `agent_docs/`: how agents should work in this repository.
- `documentation/`: current product and developer documentation.
- `build_docs/permanent/`: durable engineering memory, architecture records,
  research, and operational notes.
- `build_docs/sessions/`: temporary session artifacts and handoffs.

Do not add permanent process rules to `build_docs/`. Do not add product
architecture details to `agent_docs/` unless they are needed as agent guardrails.
