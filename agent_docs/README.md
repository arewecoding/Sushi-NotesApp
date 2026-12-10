# Sushi Agent Operating System (`agent_docs/`)

These documents define the high-discipline engineering system for coding agents working on **Sushi**. They are designed for fast, token-efficient context loading, strict architectural boundaries, Linear + Git traceability, subagent delegation, and continuous self-improvement via Compound Engineering (`/ce-*`).

## How to Use This Directory

1. Start at [`../AGENTS.md`](../AGENTS.md).
2. Read [`NAVIGATION.md`](NAVIGATION.md) to load **only** the Tier 1 docs needed for your task.
3. Follow [`subagent-and-context-policy.md`](subagent-and-context-policy.md) to delegate broad searches and menial work to `flash_lite` / `flash` subagents.
4. Audit your changes against [`thermonuclear_code-review.md`](thermonuclear_code-review.md) before committing or merging.
5. After solving non-obvious problems or encountering workflow friction, compound the learning via `/ce-compound` and [`policy_evolution_log.md`](policy_evolution_log.md).

## Document Map

| Document | Responsibility |
|---|---|
| [`NAVIGATION.md`](NAVIGATION.md) | O(1) task router, progressive context tiers, and codebase layer map |
| [`issue_execution_sop.md`](issue_execution_sop.md) | End-to-end execution loop: Linear (`SUSHI-###`) tracking, Mode selection (`Explore` / `Plan` / `Experiment` / `Execute` / `Review` / `Compound`), and `/ce-*` workflows |
| [`git_guidelines.md`](git_guidelines.md) | Branch topology (`main`, `feat/SUSHI-###-*`, `exp/SUSHI-###-*`), atomic commit sizing (50–250 LOC), and Production Merge Gates |
| [`codebase-health.md`](codebase-health.md) | SOLID principles, file/method size limits, cross-runtime naming symmetry, docstring standards, and Zero-Untested-Code policy |
| [`thermonuclear_code-review.md`](thermonuclear_code-review.md) | Strict maintainability audit rubric: "code judo" simplifications, 1k-line ceiling, anti-spaghetti rules |
| [`subagent-and-context-policy.md`](subagent-and-context-policy.md) | Progressive context loading and Subagent Model Tiering (`flash_lite`/`flash` vs. `inherit`/`pro`) |
| [`policy_evolution_log.md`](policy_evolution_log.md) | Non-memoryless ("Chesterton's Fence") causal log required before modifying any agent policy |
| [`storage-and-config-architecture.md`](storage-and-config-architecture.md) | Mandatory 4-zone `platformdirs` layout, relative SQLite paths, config default merging, and temp cleanup |
| [`architecture-rules.md`](architecture-rules.md) | Monorepo "Screaming Architecture" folder structure, 1:1 layer symmetry, downward dependencies, and subsystem documentation standards |
| [`backend-ipc-rules.md`](backend-ipc-rules.md) | Python service/command layering, IPC contracts, persistence, and Tauri bridge guardrails |
| [`frontend-rules.md`](frontend-rules.md) | Svelte 5 component ownership, UI state rules, and editor/canvas interaction safety |
| [`testing-validation.md`](testing-validation.md) | Risk-based validation matrix and required test commands |
| [`packs/sushi-engineering/`](packs/sushi-engineering/core-guardrails.md) | Local Compound Pack consumed by `/ce-*` skills (configured in `.compound-engineering/config.yaml`) |

## Repository Documentation Split

- `agent_docs/` & `.agents/rules/`: Agent operating system, architectural guardrails, and policy evolution log.
- `documentation/`: Canonical product and developer documentation reflecting the current implementation.
- `build_docs/permanent/`: Durable engineering memory, ADRs (`architecture/`), plans (`plans/`), and `/ce-compound` learnings (`solutions/`).
- `build_docs/sessions/`: Dated working notes and session handoffs (`YYYY-MM-DD-topic/`).
