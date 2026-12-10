# Sushi Git & Branching Guidelines

Use these rules for branch management, experimental isolation, atomic commits, merge gates, and any Git operation that changes repository state.

---

## 1. Before Any Git State Change

Always run:

```powershell
git status --short --branch
```

Verify:
- Current branch and its tracking base.
- Active Linear issue ID (`SUSHI-###`).
- Unrelated user changes in the worktree (must be preserved untouched).
- Whether the operation is local-only or remote-affecting.

### Safety Rules
- **Never discard user changes** without explicit approval (`git reset --hard`, `git clean -fd`, `git checkout -- <file>` are forbidden on user work).
- **Never push, force-push, merge into production, rebase shared history, delete branches, or tag** without explicit user confirmation or an explicit shipping workflow (`/ce-commit-push-pr`).
- Do not bundle unrelated workspace cleanup into feature or bugfix commits.

---

## 2. Branch Topology & Concern Separation

Separate stable production code, active feature delivery, and exploratory spikes using strict branch prefixes tied to Linear issue IDs (`SUSHI-###`). Use `/ce-worktree` when parallel isolated worktrees are needed.

| Branch Tier | Naming Pattern | Purpose & Rules |
|---|---|---|
| **Production Line** | `main` | Always buildable, all tests green, zero experimental or half-migrated code. **Never commit directly to `main`** for features, refactors, or experiments. |
| **Feature / Delivery** | `feat/SUSHI-###-<slug>`<br>`fix/SUSHI-###-<slug>`<br>`refactor/SUSHI-###-<slug>`<br>`perf/SUSHI-###-<slug>`<br>`docs/SUSHI-###-<slug>` | Scoped to a single Linear issue. Every commit on these branches must compile and pass focused tests. |
| **Experiment / Spike** | `exp/SUSHI-###-<hypothesis>` | Used when testing a new feature idea, algorithm, WASM interaction, or library (`ce-prototype`). **Never merge `exp/*` directly into `main`**. Once the spike proves the design, either cherry-pick/re-implement cleanly on a `feat/` branch with full tests, or refactor the branch until it passes the Production Merge Gate. |

---

## 3. Atomic Commit Standards & Sizing

Every commit must represent **one logical, reviewable unit of change** that leaves the repository in a working state. Use `/ce-commit` to craft commits.

### Commit Size Guidelines
- **Target Size:** **50–250 lines changed** across **<= 5–8 files** (excluding lockfiles, snapshots, or generated `_apiTypes.d.ts`).
- **Hard Ceiling (> 300 LOC):** If a task requires more than ~300 LOC, decompose it into **stacked atomic commits** in this order:
  1. `refactor(SUSHI-###): ...` — Mechanical file moves, interface definitions, or helper extractions with **zero behavior change**.
  2. `feat(SUSHI-###): ...` / `fix(SUSHI-###): ...` — Core domain/service implementation **plus its unit/regression tests** in the same commit.
  3. `feat(SUSHI-###): ...` — IPC command wiring, typed client wrapper, and Svelte UI integration.
  4. `docs(SUSHI-###): ...` — Architecture docs, `/ce-compound` solution capture, or policy updates.

### Pre-Commit Verification
Before staging and committing:
1. Run `git diff --cached` to confirm zero unintended edits, debug prints, or secrets are staged.
2. Run the narrowest meaningful validation check for the staged files (`agent_docs/testing-validation.md`).

### Commit Message Format
Use Conventional Commits with the Linear issue key:

```text
<type>(SUSHI-###): <concise imperative summary <= 72 chars>

- Why this change was needed and what invariant it establishes.
- For bug fixes: symptom, root cause, and how the test prevents recurrence.
```

Allowed `<type>` values: `feat`, `fix`, `refactor`, `test`, `docs`, `perf`, `ui`, `chore`.

---

## 4. Production Merge Gate (Definition of Merge-Ready)

A branch may only be merged into the production line (`main`) or marked `In Review` / `Done` in Linear when **all five gates** pass:

1. **Scope Alignment:** Changes strictly match the `SUSHI-###` acceptance criteria; out-of-scope discoveries are logged as separate Linear issues.
2. **Test Coverage Gate:** All new/modified behavior has automated unit, contract, or regression tests (`zero untested behavioral code`).
3. **Validation Matrix Green:** Relevant checks in `agent_docs/testing-validation.md` (`npm run check`, `check_architecture.py`, `unittest`, `cargo check`) pass with zero new warnings or errors.
4. **Thermo-Nuclear Code Review Gate:** The branch diff passes [`agent_docs/thermonuclear_code-review.md`](thermonuclear_code-review.md) (and `/ce-code-review` for substantial PRs):
   - No file pushed past 1,000 lines (Svelte components <= 250 lines, Rust `engine.rs` methods <= 20 lines).
   - No bolted-on spaghetti conditionals or layer leaks.
   - Any obvious "code judo" structural simplification has been applied.
5. **Storage & Data Safety Gate:** If touching file paths, SQLite (`sushi.db`), configs, flags, or temp files, [`agent_docs/storage-and-config-architecture.md`](storage-and-config-architecture.md) is 100% satisfied.
