# Frontend Rules

Use this for Svelte, TypeScript, layout, editor, PDF, canvas, search, settings,
chat, and UI revamp work.

## File Ownership

- `src/routes/`: route shells only.
- `src/lib/app/`: global app shell, layout state, view state, feature flags.
- `src/lib/features/<feature>/`: feature components, stores, and local behavior.
- `src/lib/shared/`: reusable UI primitives and app-neutral state.
- `src/lib/ipc/clients/`: typed IPC clients and command payload translation.
- `src/lib/canvas/`: canvas UI integration and WASM engine adapter.

Do not place feature behavior in routes just because it is visible on the page.

## UI Implementation Rules

- Follow existing Svelte 5, TypeScript, Tailwind, and lucide-svelte patterns.
- Keep components focused: presentational UI, feature coordination, and IPC
  calls should be separated when complexity grows.
- Use semantic elements and keyboard-accessible controls.
- Handle loading, empty, error, disabled, and partial-data states where the
  workflow can reach them.
- Use existing stores and IPC clients; do not call raw `invoke` from random
  components.
- Do not trust frontend validation as data safety. Backend validation still
  owns persisted data integrity.

## UI Revamp Guardrails

- Preserve core workflows while changing visuals: open vault, select notes,
  edit blocks, save, search, view PDFs, use canvas, and chat.
- Keep dense work surfaces usable. Sushi is an editor app, not a marketing page.
- Avoid decorative redesigns that reduce scanability, keyboard flow, or text
  editing comfort.
- Check responsive behavior for the changed shell or panel.
- For visual changes, capture before/after screenshots or note why screenshots
  were not practical.

## Canvas And Editor Safety

- Preserve stable dimensions for toolbars, panels, canvas surfaces, block
  controls, and editor rows so hover/focus states do not shift layout.
- Be careful with pointer, wheel, selection, drag, and keyboard handlers.
- Do not mix editor persistence logic with visual-only component changes.
- If changing canvas engine integration, verify the WASM build path still works.

## Frontend Validation

Common commands:

```powershell
npm run check
npm run build
```

Use browser/manual validation for visual work when practical. For Tauri-specific
flows, prefer `npm run tauri dev` when the environment allows opening the app.

