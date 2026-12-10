# Phase 5 — grounded UI migration

Date: July 24, 2026

Scope:

- migrate the frontend TypeScript chat contract to the grounded lexical IPC shape;
- expose explicit vault-vs-note chat scope in the sidebar chat panel;
- render retrieval metadata and ordered citations in chat responses;
- update search and link modals to remove the deprecated deep-search path; and
- retitle settings copy and stats away from graph/vector wording.

Files changed:

- `src/lib/ipc/clients/ragApiClient.ts`
- `src/lib/ipc/clients/_apiTypes.d.ts`
- `src/lib/features/chat/ragStore.ts`
- `src/lib/features/chat/ChatPanel.svelte`
- `src/lib/features/search/searchStore.ts`
- `src/lib/features/search/SearchModal.svelte`
- `src/lib/features/editor/LinkModal.svelte`
- `src/lib/features/settings/SettingsModal.svelte`

What changed:

- `ragApiClient.ts` now models the discriminated grounded-chat response, retrieval stats, citations, typed errors, and lexical build/status payloads.
- `ragStore.ts` now sends explicit `scope` and `noteId`, handles typed success/error results, and stores ordered citations plus retrieval metadata for rendering.
- `ChatPanel.svelte` now:
  - lets the user switch between whole-vault and current-note scope;
  - uses the lexical index readiness state in the header;
  - shows retrieval counts, latency, model name, and ordered sources in expandable metadata;
  - lets source rows open the cited note as a safe fallback while block-level focusing remains unavailable; and
  - removes graph/semantic wording from the default chat experience.
- `SearchModal.svelte`, `searchStore.ts`, and `LinkModal.svelte` now use lexical search only and stop offering the deprecated deep-search path.
- `SettingsModal.svelte` now presents the feature as AI + knowledge indexing and only shows block-count/index readiness stats instead of graph/vector counters.

Verification:

- `pnpm.cmd check`

Result:

- the project still has pre-existing diagnostics outside this phase in canvas, PDF, and debug-route files;
- no new phase-specific type errors remained in the touched grounded-chat/search/settings files after the final pass; and
- the check still reports the pre-existing missing `Canvas/node_modules/@sveltejs/adapter-static` environment issue.

Notes:

- Phase 5 intentionally did not add a new frontend test runner because the repository still lacks one; verification stayed at `svelte-check` plus phase-local cleanup.
- Citation clicks now reopen the cited note; richer block-level focusing remains for a later phase if needed.
