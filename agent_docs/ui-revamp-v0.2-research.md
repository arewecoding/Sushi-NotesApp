# Sushi UI v0.2 Research

This note is the working map for recreating the Figma Make UI in the Svelte app without copy-pasting the React export. Work through it one UI area at a time.

## Reference Source

Reference project:
`C:\Users\ADMIN\Development\PyTauri\test project\sushi.ui.v2`

Primary reference files:
- `src/app/App.tsx`
- `src/app/components/NavRail.tsx`
- `src/app/components/ExplorerPanel.tsx`
- `src/app/components/EditorToolbar.tsx`
- `src/app/components/NoteContent.tsx`
- `src/app/components/RightPanel.tsx`
- `src/app/components/CanvasWorkspace.tsx`
- `src/app/components/SearchModal.tsx`
- `src/app/components/SettingsModal.tsx`

Live reference capture:
- URL: `http://127.0.0.1:5180/`
- Screenshot: `tmp/reference-ui-5180.png`

## Reference Component Tree

```text
App
├─ NavRail
│  ├─ LogoToggle
│  ├─ NavItemButton(notes)
│  ├─ NavItemButton(projects)
│  ├─ NavItemButton(canvas)
│  ├─ NavItemButton(calendar)
│  ├─ NavItemButton(network)
│  └─ SettingsButton
├─ ExplorerPanel
│  ├─ Header
│  │  ├─ VaultLabel
│  │  ├─ NewNoteButton
│  │  ├─ NewFolderButton
│  │  └─ CloseSidebarButton
│  ├─ FilterSearchInput
│  ├─ FileTree
│  │  └─ FileRow(folder | note | canvas | pdf | book)
│  └─ NewNoteFooter
├─ MainContent
│  ├─ NoteContent
│  │  ├─ Title
│  │  ├─ BlockList
│  │  │  ├─ BlockShell
│  │  │  │  ├─ LeftGutter
│  │  │  │  │  ├─ DragHandle
│  │  │  │  │  └─ BlockTypeIcon
│  │  │  │  ├─ BlockCard
│  │  │  │  │  ├─ TextBlock
│  │  │  │  │  ├─ TodoBlock
│  │  │  │  │  ├─ ReferenceBar
│  │  │  │  │  ├─ CodeBlock
│  │  │  │  │  ├─ LatexBlock
│  │  │  │  │  ├─ TableBlock
│  │  │  │  │  ├─ CanvasBlock
│  │  │  │  │  ├─ ImageBlock
│  │  │  │  │  ├─ FailedBlock
│  │  │  │  │  └─ LoadingBlock
│  │  │  │  └─ RightGutter
│  │  │  │     └─ KebabMenu
│  │  │  ├─ BlockInserter
│  │  │  ├─ DragPlaceholder
│  │  │  └─ FloatingDragCard
│  │  └─ EmptyState
│  ├─ CanvasWorkspace
│  └─ SchedulingApp
├─ RightPanel
│  ├─ TabBar
│  ├─ DetailsPanel
│  └─ AiChatPanel
├─ SearchModal
├─ SettingsModal
└─ DeleteConfirmModal
```

## Reference Visual Rules

- Shell background: `#0f0f11`.
- Panels: `#111113`, with `1px rgba(255,255,255,0.06)` borders.
- Rail: `48px` wide, icon buttons `34px`, active orange `#f97316`.
- Explorer: `232px` wide, `44px` header, `27px` rows, `12.5px` row text.
- Right panel: `260px` wide, `44px` tab bar.
- Editor column: `800px` max width.
- Editor gutters: left `28px`, right `32px`.
- Note title: `28px`, bold, Atkinson Hyperlegible Mono, `#e4e4e7`.
- Prose block text: `13.5px`, Atkinson Hyperlegible Mono, line-height `1.75`, `#a1a1aa`.
- Block card border: `1px rgba(255,255,255,0.07)`, background `rgba(255,255,255,0.015)`, radius `8px`.
- Block hover: gutter controls fade in; block gets an outer light ring and subtle shadow.
- Prose blocks and artifact blocks share the same shell, but artifact internals define their own header/body treatment.

## Current Svelte Component Tree

```text
+layout.svelte
├─ SplashScreen
└─ AppShell
   ├─ NavRail
   ├─ LeftPanel
   │  └─ FileTreeNode
   ├─ MainArea
   │  ├─ TopToolbar
   │  ├─ NoteTitleTextarea
   │  ├─ BlocksContainer
   │  │  ├─ BlockInserter
   │  │  ├─ BlockWrapper
   │  │  │  ├─ DragHandle
   │  │  │  ├─ BlockToolbar
   │  │  │  ├─ RichTextBlock
   │  │  │  ├─ CodeBlock
   │  │  │  ├─ TodoBlock wrapper + RichTextBlock
   │  │  │  ├─ LaTeXBlock
   │  │  │  ├─ CanvasBlock
   │  │  │  └─ TableBlock
   │  │  └─ GhostBlock
   │  ├─ InfiniteCanvas
   │  └─ PDFViewer
   └─ RightPanel
      └─ ChatPanel
```

## Gaps Found

- The first pass updated the shell chrome, but `MainArea` still has an old editor mental model: one large `block-wrapper` with global padding and an always-present framed look.
- `RichTextBlock` defaults to app/body sizing via `className="text-neutral-300 p-3"`, so text can render closer to `16px` than the reference `13.5px` mono prose.
- Reference `BlockShell` separates left gutter, content card, and right gutter. Current Svelte puts the drag handle inside the bordered wrapper and places the toolbar as a floating legacy control.
- Reference block type icons appear in the left gutter on hover. Current block wrappers do not expose a type icon gutter.
- Reference prose blocks use `11px 14px` inner padding. Current text/todo/latex blocks use mixed `p-3`, `p-1`, and component-local defaults.
- Current `RichTextBlock` markdown styles still use older colors and sizes: large headings, amber bold background, purple italic background, blue web links, and larger inline code treatment.
- Current `CodeBlock` is functionally richer than the mock, but it keeps an older header/collapse treatment and `#171717`/neutral styling instead of the reference artifact frame with compact line-number gutter and top-right language pill.
- Current `CanvasBlock` uses nested borders: the outer Svelte block wrapper plus `.canvas-block-container`, which makes embedded canvas blocks look heavier than the reference.
- Current `TableBlock` still uses Tailwind `bg-background`, rounded-xl, blue selection, and larger spreadsheet styling. It is the clearest visual mismatch.
- Desktop logs show repeated `binding_property_non_reactive` warnings from `MainArea.svelte` at `bind:this={blockRefs[block.blockId]}`. This is not just polish; it can create noisy logs while editing.
- Desktop logs also show canvas block save/render errors around `canvasData` being `None` and WASM JSON deserialize failures. UI work should avoid increasing canvas block remounts or save churn until that is handled.

## Implementation Order

1. Editor block shell parity.
   Create the Svelte equivalent of the reference `BlockShell`: separate gutters, content card, hover-only drag/type/menu controls, and reference spacing.

2. Prose block typography.
   Bring `RichTextBlock`, todo text, links, inline code, quote/list/table markdown rendering into the reference scale and palette.

3. Artifact block styling.
   Restyle `CodeBlock`, `LaTeXBlock`, `TableBlock`, and `CanvasBlock` internals to sit inside the new shell without nested heavy borders.

4. Toolbar and inserter.
   Align top editor toolbar and `BlockInserter` behavior with the reference, then remove leftover large/legacy controls.

5. Side panels.
   Keep the current shell changes, but tighten right panel width to `260px` and audit the chat/details panels against the reference after the editor is correct.

6. Browser/Tauri validation.
   Use reference Vite plus Svelte/Tauri runs. Browser-only Svelte may need IPC mocks for clean screenshots; do not judge real note rendering from the empty browser shell alone.

## First Slice Target

Start with `MainArea.svelte` and the editor block shell. The acceptance target for the first slice:

- title remains `28px`;
- block content column is `800px` max;
- every block has left `28px` and right `32px` gutters outside the content card;
- text/todo/link blocks render at `13.5px` mono;
- block hover shows gutter controls without resizing layout;
- no nested border doubling for canvas/table/code blocks.

## Shell Parity Audit (2026-08-05)

This audit compares the reference React components directly with the current
Svelte components. "Intentional" means Sushi's real behavior differs from the
static Figma Make fixture and should not be replaced with a fake control.

### Navigation Rail

| Element | Reference | Current Svelte | Status |
|---|---|---|---|
| Rail frame | `48px`, `#111113`, subtle right border | Same dimensions and tokens | Matched |
| Logo control | Compact top logo/home control | `38px` logo control with real asset | Close; asset differs intentionally |
| Navigation controls | `34px` icon buttons, 2px vertical rhythm | Same button geometry and lucide scale | Matched |
| Active state | Orange icon, soft orange fill, left marker | Same token treatment | Matched |
| Destinations | Notes, projects, canvas, calendar, network | Notes, canvas, daily board, calendar, graph | Product-level difference; preserve real destinations |
| Settings | Bottom icon button | Bottom icon button | Matched |

### Explorer Panel

| Element | Reference | Current Svelte | Status |
|---|---|---|---|
| Panel frame | `232px`, panel background, subtle right border | `232px` default and resizable | Matched; resize is a retained enhancement |
| Header | `44px`, 12px left padding | Same | Matched |
| Vault label | `10.5px`, uppercase, 0.08em tracking | Same | Matched |
| Header actions | New note, new folder, close | Previously added a duplicate search icon | Fixed; duplicate search action removed |
| Search surface | `28px`, `12px` inline filter input | `28px`, `12px` button opening global search | Visual match; inline file filtering remains missing |
| Divider/tree padding | 10px divider inset, 8px tree inset | Same | Matched |
| File rows | `27px`, `12.5px`, 5px gap | Same | Matched |
| Folder chevron | `11px`, 2.5 stroke | Previously `14px` | Fixed |
| File icons | `13px`, semantic file colors | Same sizes and semantic colors | Matched |
| Active row | Neutral fill, orange 2px left marker | Same | Matched |
| Nesting | 14px depth increments | Current recursive tree uses 12px child inset | Close; recheck with deep real vault data |
| Footer | `28px`, `12px` new-note command | Same | Matched |

### Right Panel And Agent

| Element | Reference | Current Svelte | Status |
|---|---|---|---|
| Panel frame | Fixed `260px` | `260px` default, resizable to `520px` | Matched default; resize retained |
| Tab bar | `44px`, text-only `12.5px` tabs | Previously icon + `12px` tabs | Fixed to reference structure and scale |
| Details labels | `10px`, uppercase | Previously `10.5px` | Fixed |
| Details values | `13px`, regular | Previously `14px` | Fixed |
| Empty tag | `11px`, 22px compact pill | Previously `12px` with larger padding | Fixed |
| Details tip | `11.5px`, quiet neutral text | Previously `12px` with bright code and emoji | Fixed |
| Agent status row | Compact 43px index/status strip | Real app identifies the direct agent and readiness | Compact scale matched; wording is intentional |
| Agent identity | Reference has no identity headline | Previously `14px` name and a large framed header | Reduced to `12px` name and `10px` capability |
| Message rows | 12px gap, 8px avatar gap | Same | Matched |
| Agent avatar | `24px` circular orange accent | Previously `20px` rounded square | Fixed |
| Message bubble | `12.5px`, 1.55 line height, 8x11px padding | Previously `14px`, larger padding | Fixed |
| Bubble width/radius | 82% max, asymmetric 12px corners | Previously 85%/full-width and 8px corners | Fixed |
| Metadata | Quiet `10px` supporting line | Same scale; retained runtime/model status | Matched |
| Composer | 38px minimum, `12.5px` input | Previously `14px` textarea in a heavier frame | Fixed; multiline behavior retained |
| Send control | `26px` icon button, 12px icon | Previously larger 16px icon | Fixed |
| Footer note | `10.5px` subdued provider/capability text | Same scale with truthful direct-chat status | Matched |
| Index controls | Build Index + Indexed in static reference | Current backend is direct agent chat without RAG | Intentional gap; do not fake unsupported behavior |

### Panel Font Boundary And Rendered Metrics

The first panel pass matched declared `font-size` values but treated that as
visual proof. It was not. The reference requests Google Inter, but its local
reference runtime falls through to `system-ui` when that remote face is not
available. The Svelte app instead bundled a static Inter face. At `12.5px`, a
representative chat sentence measured about `224.7px` with bundled Inter and
`194.8px` in the rendered reference. That roughly 15 percent width difference
made the explorer and agent UI look much larger even though DevTools reported
the same nominal size.

The corrected implementation:

- defines separate `--sushi-font-ui` and `--sushi-font-mono` boundaries;
- uses the rendered-reference `system-ui` stack for app chrome and panels;
- keeps bundled Atkinson Mono for note content, code, tables, LaTeX controls,
  and inline code/link syntax;
- sets file-tree rows to the reference `line-height: 1` instead of inheriting
  the button default of `1.5`;
- gives truthful `Direct chat` status the same compact framed geometry as the
  reference status action;
- hides routine successful message metadata, while retaining streaming and
  error metadata when it carries actionable state.

Playwright verification at `1440x900` confirmed `232px` and `260px` panel
widths, matching label/value/chat line heights, no agent metadata in the
steady state, and no horizontal document overflow. At `900x800`, both panels
remain fully bounded and the document still has no horizontal overflow.

### Verification Harness

`/debug-ui-revamp` now renders the real `NavRail`, `LeftPanel`, `MainArea`,
`RightPanel`, and `ChatPanel` together. The left tree accepts a dev-only harness
flag that prevents Tauri calls and supplies representative rows. The editor
continues to bypass persistence, and the chat uses fixed local messages, so
browser screenshots do not write note or canvas data.

### Remaining Shell Work

- Wire real note metadata into the Details tab; it is still placeholder content.
- Decide whether the explorer should gain inline filtering or continue routing
  to the richer global search experience.
- Validate deep file-tree indentation with a representative real vault.
- Continue the same source-level audit for toolbar, search modal, settings
  modal, canvas workspace, and scheduling surfaces before calling full UI v0.2
  parity complete.

## Editor Toolbar Audit (2026-08-05)

Reference source: `src/app/components/EditorToolbar.tsx`.
Current source: `src/lib/app/components/layout/MainArea.svelte`.

| Element | Reference | Current Svelte before audit | Result |
|---|---|---|---|
| Toolbar frame | `44px`, 20px horizontal padding, 10px gaps | `44px`, 16px padding, 8px gaps | Matched to reference |
| Primary content | Breadcrumb showing vault location | Explorer toggle followed by formatting controls | Breadcrumb restored as primary content |
| Explorer toggle | Owned by explorer/nav shell | Duplicated even while explorer was open | Hidden while open; compact restore control remains when closed |
| Empty toolbar state | Breadcrumb remains visible | `Select a block to format` instruction | Old instruction removed |
| Context formatting | Not represented in static mock | Real text, table, LaTeX, and PDF controls | Preserved as a compact scrolling contextual group |
| Mode state | `10px` uppercase editing/view badge | Missing | Added truthful `Editing` badge for an open note |
| Save state | 11px icon and `11.5px` label | Plain `12px` text; saving used bright yellow | Matched to quiet neutral reference treatment |
| Right panel toggle | `28px` button with 14px icon | Larger 16px icon with utility styling | Matched |
| Table commands | Not present in static mock | Dense legacy blue utility controls | Kept behavior, normalized to neutral 11.5px compact controls |
| Narrow layout | Fixed controls can shrink around breadcrumb | Formatting ribbon could crowd status controls | Breadcrumb/context groups now shrink and scroll; secondary labels hide below 720px |

The contextual group is an intentional product extension. Removing it to match
the static mock would regress formatting, table, LaTeX, and PDF workflows.

## Search Modal Audit (2026-08-05)

Reference source: `src/app/components/SearchModal.tsx`.
Current source: `src/lib/features/search/SearchModal.svelte` and
`src/lib/features/search/searchStore.ts`.

| Element | Reference | Current Svelte before audit | Result |
|---|---|---|---|
| Overlay position | 128px top offset, 55% black overlay | 15vh offset with strong backdrop blur | Matched fixed offset; blur removed |
| Modal frame | 640px, `#18181b`, `#404040` border, 16px radius | Same width but translucent frame and extra ring | Matched reference frame |
| Search header | 72px, 20px padding, 20px glyph, 18px input | Shorter header with 22px icon | Matched |
| Search mode | `Deep Search` chip | Missing; backend only supports lexical search | Added truthful `Lexical vault search` chip |
| Section labels | `10px`, compact uppercase | About `10.9px` with larger internal padding | Matched |
| Note rows | 28px, 12px title, 13px-scale icon | Roughly 40px, 14.4px title, 16px icon | Compacted to reference scale |
| Content rows | Single compact mock row | Real note title plus block snippet | Retained snippet at 10.5px; row expands only when needed |
| Active row | `#262626`, 4px radius | Softer neutral fill, 10px radius | Matched |
| Empty/recent/loading | Static reference does not cover all states | Real recent, empty, loading, and error-message states | Preserved and normalized to 11-12px |
| Footer | Centered 10px keyboard guidance | Right-aligned segmented hints | Centered and compacted |
| Keyboard behavior | Up/down, Enter, Escape | Same plus hover selection | Preserved |

The reference's Tab-to-deep-search behavior remains unsupported because there
is no deep-search mode or IPC contract in the current implementation. The UI
does not claim that capability.

## Settings Modal Audit (2026-08-05)

Reference source: `src/app/components/SettingsModal.tsx`.
Current source: `src/lib/features/settings/SettingsModal.svelte`.

| Element | Reference | Current Svelte before audit | Result |
|---|---|---|---|
| Modal frame | 620px, 90vh max, `#18181b`, `#404040` border | 620px, 85vh, translucent frame and blur | Matched reference frame and height |
| Header | 24px top/side padding, 20px title | 20px top padding, same title scale | Matched |
| Tabs | 13px labels, compact underline navigation | 13.6px labels with wider button padding | Compacted to 13px; lucide icons retained |
| Content padding | 24px horizontal, 16px vertical | 24px horizontal, 20px vertical | Matched |
| Section heading | 15px bold | About 15.2px with 18px icons | Set to 15px with 15px icons |
| Field label | 12px bold | 12.8px medium | Matched |
| Inputs | 42px high, 12px text, solid neutral surface | Variable height, 13.6px text, translucent surface | Matched |
| Hints/status | 10.5-11.5px support text | 11.2-12px | Compacted |
| Slider | 6px track, 18px thumb, 13px value | Geometry matched; value was 13.6px | Value matched; real autosave behavior preserved |
| About | 64px logo, 13px tagline, 92px stats | Same structure with larger tagline and variable card height | Matched |
| Footer actions | 32px high, 12px text, orange primary | Taller 13.6px purple-soft buttons | Matched dimensions; primary uses Sushi orange |
| Real behavior | Static fields and mock RAG stats | Vault picker, API key, model config, lexical index state | Real functionality preserved |

The current app correctly describes its lexical knowledge index rather than the
reference mock's retired graph metrics. That content difference is intentional.

## Canvas Workspace Audit (2026-08-05)

Reference source: `src/app/components/CanvasWorkspace.tsx`.
Current sources: `src/lib/app/components/layout/CanvasView.svelte`,
`src/lib/features/canvas/components/InfiniteCanvas.svelte`, and
`src/lib/canvas/CanvasToolbar.svelte`.

| Element | Reference | Current Svelte before audit | Result |
|---|---|---|---|
| Workspace shell | Full-bleed canvas with two compact top bars | Full-bleed canvas with one 48px toolbar | Added 40px breadcrumb bar plus 44px tool bar |
| Breadcrumb | Vault/path/name at 11.5px | Missing from standalone canvas tab | Added truthful Vault / Canvas / Canvas workspace path |
| Tool buttons | 30px buttons, 14px icons | 32px buttons, 16px icons | Matched |
| Active tool | Soft orange fill and orange icon | Neutral gray fill/ring | Matched Sushi orange state |
| Dividers | 18px, subtle white border token | 20px solid neutral | Matched |
| Color swatches | 13px visual size, 17px active | 20px circles | Compacted with stable 18px layout boxes and transform-only emphasis |
| Size controls | 11px label, orange slider | 11px label using Inter and gray slider | Matched mono inheritance and orange accent |
| Background menu | Compact 12px popover options | Tailwind `text-sm` 14px options | Compacted and neutralized |
| Undo/redo | 30px controls, disabled state | 32px controls | Matched |
| Narrow layout | Toolbar remains horizontally usable | Fixed toolbar could overflow | Added horizontal scrolling below 720px |
| Debug instrumentation | None | Lime serialized-length overlay and console serialization | Removed from production UI and action path |
| Drawing engine | Static mock canvas implementation | Real WASM canvas, autosave, fullscreen, image/text tools | Preserved; no engine/persistence contract changes |

The reference's recent-canvas dropdown and tap-and-hold pen settings are not
implemented in the standalone Sushi canvas tab. The real toolbar has richer
text styling, background patterns, and engine-backed history instead.

## Link And Confirmation Dialog Audit (2026-08-05)

Reference sources: `src/app/components/LinkModal.tsx` and
`src/app/components/DeleteConfirmModal.tsx`.
Current sources: `src/lib/features/editor/LinkModal.svelte` and
`src/lib/shared/components/ConfirmDialog.svelte`.

| Element | Reference | Current Svelte before audit | Result |
|---|---|---|---|
| Link frame | 600px, solid `#18181b`, 14px radius | Translucent frame, extra ring/shadow and blurred overlay | Matched reference frame; blur removed |
| Link header | 68px, 16px input, 20px padding | Shorter variable header, about 16.8px input | Matched |
| Link rows | 28px, 12px titles, 4px radius | About 40px, 14px titles, 8px radius | Compacted to reference scale |
| Link metadata | Static mock shows title only | Real result type, note context, snippets and drill-down | Preserved at 10px support scale |
| Link modes | Note and block mock results | Notes, blocks, scoped blocks, URLs, loading and empty states | Real behavior preserved |
| Link footer | Centered 10px keyboard guidance | Right-aligned segmented hints | Centered and compacted |
| Confirm frame | 380px, `#262626`, 12px radius | Same width but Tailwind-heavy shadow and blurred backdrop | Matched solid reference treatment |
| Confirm copy | 14px title, 13px body, 11px checkbox | 14px throughout most of the dialog | Matched reference hierarchy |
| Confirm actions | 30px high, 12px bold | Taller 14px buttons | Matched |
| Confirm keyboard | Escape cancels, Enter confirms | Missing | Added |
| Don't ask | 14px orange checkbox | Native checkbox with larger surrounding typography | Matched dimensions; local-storage behavior retained |

## Scheduling And Remaining Surface Audit (2026-08-05)

The active reference tree imports `SchedulingApp` from
`src/app/components/scheduling/SchedulingApp.tsx`. That is not a decorative
calendar screen: it is a separate feature subsystem with about 64 KB of source
across scheduling state/data, draggable day/week grids, month and year views,
appointment details, and a POS screen. The Svelte application has no scheduling
feature directory or calendar route; its calendar rail button is currently a
placeholder. Recreating that subsystem is product implementation work and is
outside an editor-first visual restyle.

| Reference surface | Current Svelte surface | Classification |
|---|---|---|
| Notes/editor shell | Real notes, blocks, links, PDF/canvas integrations | In revamp scope; audited component by component |
| Canvas workspace | Real WASM-backed canvas | In revamp scope; shell and toolbar audited |
| Calendar `SchedulingApp` | Non-functional calendar rail button | Missing product feature, not a CSS parity issue |
| Projects | Reference coming-soon state | Daily Board placeholder | Product navigation differs |
| Network | Reference coming-soon state | Graph View placeholder | Equivalent placeholder status |
| `CalendarView.tsx` | No equivalent | Unused by the reference `App`; not an authoritative target |
| `PdfAnnotationView.tsx` | Real `PDFViewer.svelte` | Reference component is unused; Sushi's working viewer takes precedence |

The navigation rail frame and controls match the reference. Its logo action was
corrected to toggle the explorer, matching its tooltip and the reference
behavior; it no longer clears the active note unexpectedly.

## Validation Checkpoint (2026-08-05)

- `git diff --check`: passed. Git reported only the repository's expected
  LF-to-CRLF notices.
- Direct production build (`vite build`): passed; adapter-static wrote `dist`
  and included `/debug-ui-revamp`.
- Font packaging: the editor's Atkinson Mono faces are bundled locally. App
  chrome intentionally uses the platform `system-ui` stack to reproduce the
  rendered reference metrics without a remote Google Fonts dependency.
- `npm run check`: baseline remains at 20 errors. No error is reported in the
  panels, toolbar, search/settings/link dialogs, confirmation dialog, canvas
  toolbar, or debug revamp route. Existing failures remain in canvas types and
  renderer contracts, nullable table selection, PDF signatures, and the old
  `/debug-canvas` mocks.
- WASM: the live frontend startup rebuilt the canvas engine successfully before
  this checkpoint.
- Browser comparison: completed with the available Playwright runtime and its
  installed Chromium executable. Desktop and narrow screenshots plus computed
  styles were checked against the live reference. The default Playwright
  executable lookup is mismatched on this machine, so verification explicitly
  uses cached Chromium revision 1234.

The generated static fixture is available at
`http://127.0.0.1:4183/debug-ui-revamp` for the current visual checkpoint. The
development server on 5177 is not the authoritative target for this checkpoint
because its SSR request path stalled after dependency re-optimization; the
production build and static preview are healthy.

## Reference Frontend File Status (2026-08-05)

Legend: `[done]` is source-audited and represented in Svelte, `[verified]` also
has rendered Playwright evidence, `[gap]` is a separate product capability,
and `[unused]` is not imported by the active reference app.

```text
sushi.ui.v2/src/
|-- app/
|   |-- App.tsx                              [verified: notes shell]
|   `-- components/
|       |-- NavRail.tsx                      [verified]
|       |-- ExplorerPanel.tsx                [verified]
|       |-- RightPanel.tsx                   [verified]
|       |-- EditorToolbar.tsx                [verified]
|       |-- NoteContent.tsx                  [verified]
|       |-- CanvasWorkspace.tsx              [verified: canvas shell]
|       |-- SearchModal.tsx                  [done]
|       |-- SettingsModal.tsx                [done]
|       |-- LinkModal.tsx                    [done]
|       |-- DeleteConfirmModal.tsx           [done]
|       |-- CalendarView.tsx                 [unused]
|       |-- PdfAnnotationView.tsx            [unused]
|       |-- figma/ImageWithFallback.tsx      [unused utility]
|       |-- scheduling/                      [gap: product subsystem]
|       `-- ui/                              [generated primitives]
|-- imports/
|   |-- AppShellEmptyState/index.tsx         [unused old export]
|   |-- CanvasWorkspace/index.tsx            [unused old export]
|   `-- PdfAnnotationView/index.tsx          [unused old export]
`-- styles/
    |-- fonts.css                            [done]
    |-- globals.css                          [done]
    |-- theme.css                            [done]
    |-- tailwind.css                         [done]
    `-- index.css                            [done]
```

The active reference imports `SchedulingApp`; Sushi currently exposes a
calendar placeholder instead. That directory contains scheduling state, day,
week, month and year views, appointment details, drag behavior, and POS. It is
feature implementation rather than an unfinished visual port and remains the
only active reference subsystem not represented by equivalent product behavior.

## Complete Note Block Matrix (2026-08-05)

The browser fixture and `MainArea` now cover every block renderer declared by
the reference `NoteContent.tsx`:

| Reference renderer | Svelte renderer | Browser fixture |
|---|---|---|
| TextBlock | RichTextBlock | yes |
| TodoBlock | todo shell + RichTextBlock | yes |
| ReferenceBar | ReferenceBlock | yes |
| CodeBlock | CodeBlock | yes |
| LatexBlock | LaTeXBlock | yes |
| TableBlock | TableBlock | yes |
| CanvasBlock | CanvasBlock / safe harness preview | yes |
| ImageBlockComp | ImageBlock | yes |
| FailedBlock | BlockState failed mode | yes |
| LoadingBlock | BlockState loading modes | yes |

The production fixture rendered 11 blocks, including all four previously
missing reference/image/loading/failed states. It retained the `28px` title,
`13.5px` prose, `28px` left gutter, `32px` right gutter, `232px` explorer, and
`260px` right panel. Hovering a block did not change its bounding box.

## Block Control Layout Invariant (2026-08-06)

Block controls must never participate in a block row's intrinsic height. The
left drag/type controls and right option controls are overlays inside fixed
width gutters. The right side uses one `22px` kebab trigger. Its reference-style
menu contains Delete, Duplicate, Convert to..., and Copy link to block. Convert
opens a searchable block-type flyout to the left.

An open menu pins its block chrome and stacking layer until an action,
outside-click, or Escape closes it. It therefore remains interactive when the
pointer leaves a thin block for menu content outside the block perimeter. Both
popover surfaces use the opaque `#1b1b1e` background.

Playwright measured the shortest fixture block at `50px`, the menu at `186px`
wide, and the conversion flyout at `228px` wide. The complete list of block
heights and `y` positions remained unchanged before hover and while both menus
were open. Pointer traversal across every menu item succeeded, and action smoke
tests covered duplicate, convert, and clipboard link generation with no browser
errors.

## Block Inserter And Overlay Layering (2026-08-06)

The between-block inserter now follows the reference `14px` row and `18px`
circular plus control. Opening it reveals an opaque `228px` searchable picker
with icons and descriptions for Text, Code, Todo, LaTeX / Math, Table, Canvas,
Image, and Link. The picker remains interactive outside the inserter row and
closes on selection, outside-click, or Escape.

Editor popovers use an isolated overlay layer above CodeMirror's internal
stacking contexts. Playwright hit-testing confirmed that both the block kebab
menu and add-block picker receive pointer events where they overlap a code
block. At short viewport heights, both menus flip upward instead of extending
below the visible editor. Desktop and narrow checks measured opacity `1`, no
block geometry changes, no horizontal document overflow, and no browser errors.

## Standalone Canvas Tab (2026-08-06)

The active reference canvas is `src/app/components/CanvasWorkspace.tsx`, backed
by `src/imports/pasted_text/canvas-plugin-design-brief.md`. It is a direct
scratchpad workspace rather than a gallery: a `40px` breadcrumb row, `44px`
single-row clustered toolbar, and full remaining drawing surface. The canvas
nav icon is the active rail item.

The Svelte canvas tab now represents the reference states and controls:

- breadcrumb canvas-name trigger with an opaque recent-canvases menu;
- draw, erase, selection, text, and history clusters separated by hairlines;
- compact color swatches, editable hex value, and discrete stroke sizes;
- long-press draw-tool settings with thinning and streamline wired to the
  existing WASM `StrokeConfig`, plus a clamped opacity setter for new strokes;
- explicit dark, light, and transparent surface modes plus canvas patterns;
- reference-style blank-canvas card and a deterministic browser-only drawing
  surface at `/debug-ui-revamp?view=canvas`.

Standalone-only settings are feature-scoped on the shared toolbar so canvas
blocks and PDF annotation retain their existing background-pattern behavior.
No IPC command, persisted canvas payload, or WASM serialization format changed.

Playwright verified `40px`/`44px` bar heights, active canvas navigation, opaque
popover stacking (`z-index` 14000-15000), long-press settings, recent items,
all three surface modes, nonblank canvas pixels, zero document overflow, and a
horizontally scrollable toolbar at `760px`. The final browser pass reported no
console or page errors. The recent menu's New canvas action also restores the
blank state and clears the live engine through its public reset method. Desktop
and narrow captures are in
`.artifacts/canvas-revamp/`.
