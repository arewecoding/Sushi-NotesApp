# Sushi Git Guidelines

Use these rules for branches, commits, PR prep, and any Git operation that
changes repository state.

## Before Git State Changes

Run:

```powershell
git status --short --branch
```

Know:

- current branch;
- target branch or base branch;
- whether the worktree has unrelated user changes;
- whether the operation is local-only or remote-affecting.

## Safety Rules

- Never discard user changes without explicit approval.
- Never run destructive commands such as `git reset --hard`, `git clean -fd`,
  or `git checkout -- <file>` on user changes unless explicitly requested.
- Never push, force-push, merge, rebase, delete branches, or create tags unless
  the user asks for that Git action.
- Do not commit unrelated workspace cleanup with the task.
- If a conflict is unclear, stop and ask.

## Branch Names

Use short lowercase names with a grouping prefix:

```text
ui/sushi-ui-v0-2
feat/local-search
fix/pdf-selection
refactor/ipc-commands
docs/agent-docs
chore/build-cleanup
```

Existing branch names do not need to be renamed unless the user asks.

## Commit Discipline

Each commit should represent one coherent idea:

- behavior plus its test;
- refactor without behavior change;
- docs-only update;
- validation or tooling change.

Before committing:

```powershell
git diff --cached
```

Confirm only intended files are staged.

## Commit Messages

Use concise imperative subjects:

```text
ui: Refresh editor shell
fix: Preserve PDF selection after zoom
refactor: Split vault IPC commands
docs: Add Sushi agent guardrails
```

For bug fixes, include a short body with issue, cause, and resolution when the
cause is non-obvious.

## PR / Handoff Notes

For UI changes, include screenshots or note that visual validation still needs
to happen. For contract, persistence, or architecture changes, include the
validation commands and any compatibility risk.

