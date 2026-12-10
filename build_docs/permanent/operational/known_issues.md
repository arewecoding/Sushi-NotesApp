# Known Issues & Backlog

## Canvas & Drawing Engine
- **Stroke Interrupt during Focus Change:** If a stroke is interrupted by switching windows (e.g. `Alt+Tab`) mid-stroke while the pen remains down on the tablet surface, a new ghost stroke will be synthesized when the app regains focus. This occurs because the OS/webview dispatches a brand-new `pointerdown` event unconditionally upon focus recovery while the pen contact is still active, bypassing the `active_points.is_empty()` rejection logic in Rust.
- **Stroke Thickness Recomputation:** Since stroke smoothing relies on raw input points dynamically calculating varying width polygons, thicknesses are permanently baked into outline geometry (CanvasObjectEnum). To preserve rapid canvas loading and file efficiency without polluting save states with point histories, retroactively altering a stroke's thickness algorithmically is disallowed.
- **Toolbar Pen Size Contrast:** In `CanvasToolbar.svelte`, stroke size preview dots use `displayColor` directly at `opacity: 0.42`. When the user selects a dark color (e.g. `#1a1a1a`), the dots are virtually invisible against the dark toolbar background (`#1c1c1f`). Needs an adaptive contrast border/outline.

## PDF Viewer & Canvas Overlay
- **Touchscreen & Stylus Scrolling Disambiguation:** 
  - In PDF mode with canvas overlay, mouse wheel scrolling works, but touchscreen scrolling fails because the overlay captures pointer events.
  - *Expected Input Behavior:*
    - **Stylus / Pen Mode:** Any touch by finger should act as pan/scroll. Stylus touches outside the page boundary should also trigger panning.
    - **Finger Touch Mode:** Two-finger drag should trigger scroll/pan. Single finger interacts/draws.
  - *Affected Files:* `PDFViewer.svelte`, `ContinuousScrollView.svelte`, `Canvas.svelte`, `GestureHandler.ts`.
- **Single Page Mode Blank White Screen (Argument Mismatch Crash):**
  - Opening any book/PDF in single-page mode renders an empty white rectangle without page contents.
  - *Root Cause:* In `src/lib/features/pdf/components/PDFViewer.svelte:789`, `injectPdfContent(pdfRenderLayer, result, w, h)` is called with 4 arguments instead of 6 (`injectPdfContent(container, result, pageWidthPts, pageHeightPts, pdfId, pageNum)`). `pdfId` is `undefined`, causing `pdfId.replace()` to throw `TypeError: Cannot read properties of undefined (reading 'replace')` in `pdfViewerLogic.ts:84`. This uncaught error aborts the render cycle.
- **Toolbar Zoom Percentage Typography:**
  - In `MainArea.svelte:736-745`, the zoom percentage input counter (`100%`) is disproportionately large/misaligned relative to surrounding toolbar controls.

## Application Shell & Lifecycle
- **App Startup Timeout & "Launch anyway" Modal:**
  - On application startup, the loading screen sometimes hangs on "Something went wrong during startup." and requires clicking "Launch anyway".
  - *Root Cause:* `SplashScreen.svelte:59-64` enforces a 15-second timeout (`CRASH_TIMEOUT_MS = 15_000`). If Python backend bootstrap, vault scanning, or RAG engine initialization takes longer than 15s or encounters an unhandled exception before emitting `startup_progress` with `done: true`, `isCrashed` triggers. Backend startup timing and error propagation need diagnosis and hardening.
- **Global Webview Zoom Shortcuts (`Ctrl` + `+` / `-` / `0`):**
  - Pressing `Ctrl + =` or `Ctrl + -` does not scale the application UI like typical desktop applications.
  - *Root Cause:* Default webview zoom accelerators are not mapped in `MainArea.svelte`'s `handleGlobalKeydown` or window webview configuration.

## Editor & Block System
- **Block Inserter Discovery & Hover Affordance:**
  - The gap and line between blocks in `BlockInserter.svelte` is thin (1px transparent/faint) with a tiny 10px plus button, making it difficult to find and click.
  - *Improvement:* Highlight the divider line on hover with an orange accent tint (`--sushi-accent`), expand the hover hit target/gap slightly, and enlarge the plus icon button on hover for intuitive interaction.
