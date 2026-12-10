# Sushi Canvas — Complete Implementation Plan
### A Living Engineering Document for Antigravity

> This document is the single source of truth for all canvas development work. Each phase is self-contained and written as a direct engineering brief. Phases must be executed in order unless explicitly noted as parallelizable. Every section includes the exact files to touch, the exact data structures to define, the exact contracts to maintain, and the known pitfalls to avoid.

---

## Status Legend
- ✅ Complete
- 🔄 In Progress
- ⬜ Not Started

---

## Table of Contents

### Completed
1. [Phase 0 — Foundation & Infrastructure](#phase-0--foundation--infrastructure) ✅
2. [Phase 6 — Image Import](#phase-6--image-import) ✅
3. [Phase 7 — .jbook Format (Named Pages)](#phase-7--jbook-format-named-pages) ✅
4. [Phase 8 — Straight Line & Shape Recognition](#phase-8--straight-line--shape-recognition) ✅
5. [Phase 11 — Canvas-as-a-Block Integration](#phase-11--canvas-as-a-block-integration) ✅
6. [Architectural Refactor — Resource Manager, Block Factory, File Models](#architectural-refactor) ✅

### Remaining
7. [Phase 2 — Select Tool](#phase-2--select-tool) ⬜
8. [Phase 3 — Color Change for Selected Objects](#phase-3--color-change-for-selected-objects) ⬜
9. [Phase 4 — Config Struct & ML Calibration Readiness](#phase-4--config-struct--ml-calibration-readiness) ⬜
10. [Phase 5 — Text Tool](#phase-5--text-tool) ⬜
11. [Phase 9 — Background Patterns](#phase-9--background-patterns) ⬜
12. [Phase 10 — Gesture & Input Expansion](#phase-10--gesture--input-expansion) ✅
13. [Phase 12 — Infinite Canvas as Vault File](#phase-12--infinite-canvas-as-vault-file) ⬜
14. [Phase 13 — PDF Annotation Canvas](#phase-13--pdf-annotation-canvas) ⬜
15. [Phase 14 — Canvas Snippets & Deep Linking](#phase-14--canvas-snippets--deep-linking) ⬜
16. [Phase 15 — ML Calibration System](#phase-15--ml-calibration-system) ⬜
17. [Phase 16 — Quality of Life Polish](#phase-16--quality-of-life-polish) ⬜

### Reference
18. [Appendix A — Rust Engine Architecture Reference](#appendix-a--rust-engine-architecture-reference)
19. [Appendix B — IPC Command Reference](#appendix-b--ipc-command-reference)
20. [Appendix C — File Format Schemas](#appendix-c--file-format-schemas)

---

## Completed Phases

---

## Phase 0 — Foundation & Infrastructure ✅

All infrastructure is in place:

- `structlog` configured with rotating file handler at `~/.sushi/logs/sushi-canvas.log`
- `models.py` with `ok()` / `err()` envelope and `canvasInvoke` wrapper on the frontend
- `atomic_write` in `filesys.py` using `os.replace()` for crash-safe writes
- `migrations.py` with `migrate_canvas()` called on every canvas file load
- `flags.py` with `load_flags()` called at startup
- `Stroke` struct has `metadata: Option<HashMap<String, Value>>`
- WASM `get_last_error` / `clear_last_error` error forwarding
- `exit_app_cmd` for fallback app termination

**Log level discipline — never log inside hot paths:**
- Never inside the pointer event handler
- Never inside the stroke rendering loop
- Never inside WASM calls
- Log at stroke commit, save, load, and error only

---

## Phase 6 — Image Import ✅

Complete. Images are drag-and-dropped onto the canvas, stored as `ImageObject` in the engine, persisted in `.sushi-resources/` via `ResourceManager`, and rendered on the base canvas layer. Aspect ratio lock on corner resize handles is implemented.

---

## Phase 7 — .jbook Format (Named Pages) ✅

Complete. `.jbook` files are supported with per-page undo/redo via Rust `HashMap`, thumbnail pre-generation, and page reordering via mouse-event-based drag (HTML5 drag API is not used — it fails in Tauri's webview).

---

## Phase 8 — Straight Line & Shape Recognition ✅

Complete. Scoped and staged. Shift+draw snaps to 45° angle increments. Hold-to-recognize triggers after 800ms for closed shapes. Recognized shapes: line, rectangle, circle, triangle, arrow. User confirms or dismisses replacement via toast.

---

## Phase 11 — Canvas-as-a-Block Integration ✅

Complete. `CanvasBlock.svelte` is a live block type in Sushi Notes. The full save pipeline and blur snapshot architecture are implemented and tested.

**Architecture summary (critical — do not deviate from this):**

**Single shared engine instance.** There is one WASM engine instance shared across all canvas blocks in a note. Only the active (focused) block has its data loaded into the engine. All idle blocks show a static in-memory snapshot image.

**Block lifecycle:**

- **Block created:** `create_block_cmd` is called via IPC. `BlockFactory.CanvasBlock.create()` provisions a `.jcanvas` file in `.sushi-resources/` via `ResourceManager.create_resource()`. `thumbnail_ref` is `null` at creation — no thumbnail file is written. The frontend shows a static `click-to-draw.png` asset from `static/` when `thumbnail_ref` is null.

- **Block focused (clicked):** If `snapshotDataUrl` is cached in memory, hide the `<img>` and show canvas DOM elements. Call `engine.load(latestCanvasData)` from the in-memory cache. If no cache (cold load / app restart), call `load_canvas_block_cmd` to fetch from disk, then `engine.load()`. Call `rerenderAll()`.

- **Drawing:** Every stroke commit fires `historychange`. This sets `isDirty = true` and restarts a 2000ms debounce. When the debounce fires, `flushSave(false, false)` serializes the engine, generates a thumbnail, and sends both to `save_canvas_block_cmd`. `latestCanvasData` is kept current on every flush.

- **Block blurred:** `snapshotDataUrl = await canvasComponent.generateThumbnail()` is awaited **first** before anything else. Then `flushSave(true, true)` is called with `force=true`. Then `engine.clear()` is called. Then the canvas DOM elements are hidden and the `<img>` is shown with `snapshotDataUrl`.

- **`onDestroy`:** Uses `emergencyFlush()` which is synchronous — reads from `latestCanvasData` cache, no call to `canvasComponent.serialize()`, no dependency on child DOM. Sends JSON only, `thumbnail_data_url: null`. Python backend retains the last written thumbnail.

- **App close:** `+layout.svelte` intercepts `onCloseRequested`, broadcasts `sushi:beforeclose`, races a 800ms timeout against `allFlushesComplete()` (tracked via `flushRegistry.ts`), then calls `getCurrentWindow().destroy()` with `exit_app_cmd` as fallback.

**Key rules:**
- Snapshot capture always happens before `engine.clear()`
- `engine.clear()` uses the dedicated Rust `clear()` method — never deserialize an empty object to clear state
- `save_canvas_block_cmd` always overwrites the existing file at the path derived from `canvas_ref` — never creates a new UUID
- `insertBlockAt()` directly splices into `currentBlocks` — never calls `rerenderBlocks()` for block mutations
- `rerenderBlocks()` is only called on note switch (full structural reset)

---

## Architectural Refactor ✅

The following modules were introduced as part of a structural refactor. All new development must use these modules. Do not revert to the old patterns.

### `resource_manager.py`

Single owner of all resource lifecycle. No other module creates, deletes, or validates resource files directly.

**Classes:** `Resource` (base), `CanvasResource` (`.jcanvas`), `ThumbnailResource` (`-thumb.png`)

**`ResourceManager` interface:**
- `create_resource(block_id, resource_type) -> Resource` — only place a new resource UUID is ever generated
- `get_resource(resource_id, check_exists=True) -> Resource` — lazy recovery on missing files
- `resolve_resource_path(resource_id, note_dir, block_data) -> path` — single entry point for any path lookup; handles lazy regeneration
- `get_resources_for_block(block_id) -> list[Resource]`
- `update_resource(resource_id, content)` — atomic overwrite only, never changes UUID
- `delete_resources_for_block(block_id)` — called only on block deletion

**Lazy regeneration:**
- Thumbnail missing, `.jcanvas` exists → return `{"status": "regeneration_required", "canvas_data": ..., "last_viewport": ...}` to frontend. Frontend renders offscreen, captures snapshot, calls `update_resource`.
- `.jcanvas` missing → write blank canvas JSON, return it.
- Neither in DB → `create_resource()`, return new resource.

**Startup:** `_is_ready` flag gates all public methods. `scan_vault_incremental()` populates in-memory registry by scanning `.jnote` files, checking `last_modified` timestamps to skip unchanged files. All public methods raise `RuntimeError` if called before scan completes. Uses `:memory:` SQLite — rebuilt on every launch, ground truth is always the `.jnote` block data on disk.

### `block_factory.py`

Single point of truth for block instantiation. Frontend never constructs block schemas.

**`UnifiedBlockFactory`** with concrete implementations: `TextBlock`, `TodoBlock`, `CodeBlock`, `LatexBlock`, `ImageBlock`, `CanvasBlock`.

**Interface every subclass implements:**
- `create(note_id) -> dict` — provisions resources, returns fully formed block dict
- `validate(block_data) -> bool`
- `on_delete(block_data) -> None` — triggers ResourceManager cleanup

**IPC entry point:** `create_block_cmd(note_id, block_type)` — the only way a block is created. Calls factory, inserts into ActiveNote, saves, returns complete block dict.

### `file_models.py`

Typed abstractions for all vault file types. No raw dict manipulation outside these classes.

**Classes:** `NoteFile`, `CanvasFile`, `BookFile`

Each implements `.create(title, vault_path)` classmethod — the only place a new file of that type is created on disk.

`ActiveNote` is a runtime session wrapper around `NoteFile`. It owns dirty tracking, debounce, echo suppression, and hot-swap detection. `NoteFile` owns schema and serialization.

`note_schema.py` has been deleted. All schema logic lives in `file_models.py`.

### Canvas block schema (current)

```json
{
  "block_id": "short-hex",
  "type": "canvas",
  "data": {
    "canvas_ref": "uuid.jcanvas",
    "thumbnail_ref": "uuid-thumb.png | null",
    "last_viewport": {
      "offset_x": 0.0,
      "offset_y": 0.0,
      "scale": 1.0
    }
  },
  "version": "1.0",
  "tags": [],
  "backlinks": []
}
```

`thumbnail_ref` is `null` until the user draws something and blurs for the first time. `last_viewport` is written on every blur and used for lazy thumbnail regeneration if the thumbnail file goes missing.

---

## Remaining Phases

---

## Phase 2 — Select Tool ⬜

**Goal:** A complete, professional-grade select tool. This is the largest single remaining feature in the canvas engine. Color change, transform, and image manipulation all depend on it.

### 2.1 — Rust Engine Changes

**New fields on the engine struct:**

```rust
pub struct CanvasEngine {
    pub selected_ids: HashSet<u64>,
    pub selection_bbox: Option<BoundingBox>,
    stroke_bboxes: HashMap<u64, BoundingBox>, // cached, invalidated on mutation
    transform_start_positions: HashMap<u64, Vec<[f32; 2]>>,
}
```

**New structs:**

```rust
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BoundingBox {
    pub x: f32, pub y: f32, pub w: f32, pub h: f32,
}

impl BoundingBox {
    pub fn union(a: &BoundingBox, b: &BoundingBox) -> BoundingBox
    pub fn contains_point(&self, x: f32, y: f32) -> bool
    pub fn contains_bbox(&self, other: &BoundingBox) -> bool
    pub fn center(&self) -> (f32, f32)
    pub fn expanded_by(&self, margin: f32) -> BoundingBox
}
```

**New history entries:**

```rust
pub enum HistoryEntry {
    TranslateStrokes { ids: HashSet<u64>, dx: f32, dy: f32 },
    ScaleStrokes { ids: HashSet<u64>, cx: f32, cy: f32, sx: f32, sy: f32 },
    RotateStrokes { ids: HashSet<u64>, cx: f32, cy: f32, angle_rad: f32 },
    DuplicateStrokes { original_ids: HashSet<u64>, new_ids: HashSet<u64> },
    DeleteStrokes { strokes: Vec<Stroke> }, // store full strokes for undo
}
```

**New WASM-exported methods:**

```rust
pub fn hit_test_point(&self, x: f32, y: f32, threshold: f32) -> Option<u64>
pub fn hit_test_marquee(&self, x: f32, y: f32, w: f32, h: f32) -> Vec<u64>
pub fn select_stroke(&mut self, id: u64)
pub fn deselect_stroke(&mut self, id: u64)
pub fn select_strokes(&mut self, ids: Vec<u64>)
pub fn select_all(&mut self)
pub fn deselect_all(&mut self)
pub fn get_selection_bbox(&self) -> Option<BoundingBox>
pub fn translate_selected(&mut self, dx: f32, dy: f32)
pub fn scale_selected(&mut self, cx: f32, cy: f32, sx: f32, sy: f32)
pub fn rotate_selected(&mut self, cx: f32, cy: f32, angle_rad: f32)
pub fn begin_transform(&mut self)
pub fn commit_transform(&mut self)
pub fn delete_selected(&mut self)
pub fn duplicate_selected(&mut self) -> Vec<u64>
pub fn get_selected_ids(&self) -> Vec<u64>
```

**`hit_test_point`:** Test against actual stroke outline polygon using point-in-polygon, with polyline distance fallback for thin strokes. Test in reverse order (topmost first). Use AABB pre-filter before precise test.

**`hit_test_marquee`:** A stroke is included only if its entire bounding box is within the marquee. Partial overlap does not select.

**Bounding box caching:** `stroke_bboxes: HashMap<u64, BoundingBox>`. Invalidated when stroke is modified. Computed lazily on first access.

### 2.2 — JS Pointer State Machine

```typescript
type SelectState =
    | "idle"
    | "marquee"
    | "dragging"
    | "resizing"
    | "rotating"
    | "hover_selected"
    | "hover_handle"
```

**Two-phase transform — strictly enforced:**

- `pointermove` during drag/resize/rotate: JS visual transform only. Do NOT call Rust.
- `pointerup`: call `engine.commit_transform()` once. Then `rerenderAll()`.

All transform deltas passed to Rust must be in canvas space, not screen space:

```typescript
function screenToCanvas(dx: number, dy: number): [number, number] {
    const scale = engine.get_viewport_scale();
    return [dx / scale, dy / scale];
}
```

### 2.3 — Bounding Box UI

8 resize handles (N, NE, E, SE, S, SW, W, NW) + 1 rotate handle 24px above the top edge. Rendered on the active layer. Dashed blue selection rect. White square handles with blue border. Circle for rotate handle.

Handle hit testing in screen space only, with 10px hit radius.

### 2.4 — Marching Ants

```typescript
let marchingAntsOffset = 0;
// Increment by 0.5 per frame, modulo 10
// Draw two overlapping dashed rects with offset lineDashOffset for the black/white ant effect
```

### 2.5 — Keyboard Shortcuts (select mode only)

| Key | Action |
|-----|--------|
| `Delete` / `Backspace` | Delete selected |
| `Ctrl+D` | Duplicate |
| `Arrow` | Nudge 1px in canvas space |
| `Shift+Arrow` | Nudge 10px |
| `Escape` | Deselect all |
| `Ctrl+A` | Select all |

Nudge converts 1 screen pixel to canvas space: `1 / engine.get_viewport_scale()`.

### Phase 2 Checklist

- [ ] `BoundingBox` struct with all methods
- [ ] `selected_ids`, `stroke_bboxes`, `transform_start_positions` on engine
- [ ] All select/deselect WASM methods
- [ ] `hit_test_point` with polygon + polyline fallback
- [ ] `hit_test_marquee` with full-containment semantics
- [ ] `begin_transform` / `commit_transform` for undo grouping
- [ ] `translate_selected`, `scale_selected`, `rotate_selected` in Rust
- [ ] `delete_selected` with `DeleteStrokes` history (stores full strokes)
- [ ] `duplicate_selected` with `DuplicateStrokes` history
- [ ] JS pointer state machine with all select states
- [ ] Two-phase transform: JS visual on `pointermove`, Rust commit on `pointerup`
- [ ] `screenToCanvas` used for all transform deltas
- [ ] 8 resize handles + 1 rotate handle rendering
- [ ] `hitTestHandle` in screen space
- [ ] Marching ants marquee animation
- [ ] All keyboard shortcuts
- [ ] Shift+click to add/remove from selection
- [ ] Select tool button in toolbar

---

## Phase 3 — Color Change for Selected Objects ⬜

**Goal:** After selecting strokes, changing the color updates them immediately with full undo support.

### 3.1 — Rust Engine Changes

```rust
pub fn set_selected_color(&mut self, r: f32, g: f32, b: f32, a: f32)
// Stores original colors per stroke, applies new color, pushes RecolorStrokes history entry

pub fn set_selected_color_preview(&mut self, r: f32, g: f32, b: f32, a: f32)
// Like above but does NOT push to history — used during picker drag

pub fn get_selected_color(&self) -> Option<Vec<f32>>
// Returns [r, g, b, a] if all selected strokes share one color, None if mixed
```

New history entry:
```rust
RecolorStrokes {
    original_colors: HashMap<u64, [f32; 4]>,
    new_color: [f32; 4],
}
```

### 3.2 — Toolbar Behavior

- No selection: color picker controls the active pen color (unchanged)
- Active selection: color picker shows selected stroke color (or mixed indicator). Changing it calls `set_selected_color_preview` on every `input` event. On `change` (release), store pre-drag original colors in JS and call `commit_color_change` which pushes the single undo entry.
- Mixed color: checkerboard swatch. Picker still works — applies uniform color to all selected.

### Phase 3 Checklist

- [ ] `set_selected_color` with `RecolorStrokes` undo entry
- [ ] `set_selected_color_preview` (no undo push)
- [ ] `get_selected_color` (None for mixed)
- [ ] `RecolorStrokes` undo/redo
- [ ] Toolbar shows selection color when selection active
- [ ] Mixed color indicator
- [ ] `input` event calls preview, `change` event commits with original colors

---

## Phase 4 — Config Struct & ML Calibration Readiness ⬜

**Goal:** All tunable drawing parameters in a single serializable config struct. Per-tool, per-device profiles. Unblocks the ML calibration system.

### 4.1 — Rust `StrokeConfig`

```rust
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StrokeConfig {
    pub max_velocity: f32,
    pub min_pressure: f32,
    pub pressure_lerp: f32,
    pub streamline_factor: f32,
    pub catmullrom_alpha: f32,
    pub thinning: f32,
    pub smoothing: f32,
    pub tapered_start: f32,
    pub tapered_end: f32,
    pub easing_start: EasingType,
    pub easing_end: EasingType,
}

pub struct ToolConfigs {
    pub pen: StrokeConfig,
    pub highlighter: StrokeConfig,
    pub marker: StrokeConfig,
}
```

Each tool uses its own `StrokeConfig`. Engine selects the active config based on active tool.

### 4.2 — Device Profiles (Python)

`device_profiles.py` with `load_profile(pointer_type)` and `save_profile(pointer_type, config)`. Profiles stored at `~/.sushi/device_profiles.json`. Three profiles: `mouse`, `pen`, `touch`.

IPC commands: `get_stroke_config_cmd`, `save_stroke_config_cmd`.

### 4.3 — Device Change Detection (Svelte)

On `pointerdown`, compare `e.pointerType` to `lastPointerType`. On change, load the profile for the new type via IPC and call `engine.set_tool_configs()`. If no profile exists and `ml_calibration_enabled` flag is set, offer calibration.

### 4.4 — Replay API (for ML Calibration)

```rust
pub fn replay_stroke(raw_points_json: &str, config_json: &str) -> Result<JsValue, JsValue>
pub fn get_last_stroke_raw_points(&self) -> JsValue
```

Engine stores raw `InputPoints` for the last committed stroke. `replay_stroke` is a pure function — no engine state mutation.

### Phase 4 Checklist

- [ ] `StrokeConfig` struct with `Default` impl
- [ ] `EasingType` enum
- [ ] `ToolConfigs` with per-tool defaults
- [ ] Engine uses active tool config per stroke
- [ ] `replay_stroke` WASM method
- [ ] `get_last_stroke_raw_points` WASM method
- [ ] `device_profiles.py` with load/save
- [ ] `get_stroke_config_cmd` and `save_stroke_config_cmd`
- [ ] Device change detection in JS pointer handler
- [ ] Config applied on device change

---

## Phase 5 — Text Tool ⬜

**Goal:** Click anywhere to place a text object. Text objects are editable, selectable, resizable, stored as structured data.

### 5.1 — Rust Data Model

```rust
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TextObject {
    pub id: u64,
    pub x: f32, pub y: f32, pub w: f32,
    pub content: String,
    pub font_family: String,
    pub font_size: f32,
    pub color: [f32; 4],
    pub bold: bool,
    pub italic: bool,
    pub align: TextAlign,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub metadata: Option<HashMap<String, Value>>,
}
```

History entries: `AddTextObject`, `DeleteTextObject`, `EditTextObject`, `TranslateTextObject`.

WASM methods: `add_text_object`, `get_text_objects`, `update_text_content`, `update_text_style`, `delete_text_object`, `hit_test_text_point`, `get_text_object`.

### 5.2 — DOM Overlay Pattern

Text editing uses a `contenteditable` div overlaid on the canvas — never drawn directly on the canvas element during editing. This is required for IME support, accessibility, and correct cursor behavior.

**Critical:** use one `buildFontString()` function shared between the overlay div styling and the canvas `ctx.font` draw call. `textBaseline = 'top'`. Strict world vs screen coordinate discipline — convert text object canvas-space position to screen space for overlay positioning.

```typescript
function showTextEditor(textObj: TextObject) {
    const [sx, sy] = canvasToScreen(textObj.x, textObj.y, viewport);
    textOverlayPos = { x: sx, y: sy, w: textObj.w * viewport.scale };
    editingTextId = textObj.id;
    tick().then(() => textEditorEl?.focus());
}
```

When not editing, text objects render on the base canvas layer via JS — Rust returns the data, JS draws it.

### 5.3 — Select Tool Integration

Extend `hitTestPoint` to check text objects after strokes. Double-click a selected text object to enter edit mode. Color picker changes text color when text object is selected. Empty text objects are auto-deleted on blur.

### Phase 5 Checklist

- [ ] `TextObject` struct in Rust
- [ ] `text_objects: Vec<TextObject>` on engine
- [ ] All text WASM methods
- [ ] Text history entries with undo/redo
- [ ] Text overlay div in `Canvas.svelte`
- [ ] `canvasToScreen` used for overlay positioning
- [ ] One shared `buildFontString()` for overlay and canvas render
- [ ] `textBaseline = 'top'` enforced
- [ ] Text rendered on base layer when not editing
- [ ] Select tool hit-tests text objects
- [ ] Double-click selected text opens editor
- [ ] Empty text auto-deleted on blur

---

## Phase 9 — Background Patterns ⬜

**Goal:** Canvas background can be set to dots, grid, lines, ruled, Cornell, isometric, music staff, or none. Rendered in JS only — never in stroke data, never exported unless explicitly requested.

### 9.1 — Three Canvas Layer Architecture

`Canvas.svelte` has three canvas elements:

```svelte
<!-- Layer 0: Background pattern -->
<canvas bind:this={bgCanvas} style="position: absolute; pointer-events: none;"/>
<!-- Layer 1: Base layer (committed strokes, text, images) -->
<canvas bind:this={baseCanvas} style="position: absolute; pointer-events: none;"/>
<!-- Layer 2: Active layer (in-progress stroke, selection UI) — captures pointer events -->
<canvas bind:this={activeCanvas} style="position: absolute;"/>
```

Background re-renders on viewport change only — not on every stroke.

### 9.2 — Data Model

```typescript
interface BackgroundConfig {
    type: "none" | "dots" | "grid" | "lines" | "ruled" | "dotted" |
          "cornell" | "music_staff" | "isometric" | "custom";
    color: string;
    spacing: number;
    tile_ref?: string;
}
```

Stored in `.jcanvas` metadata. `last_viewport` in canvas block also updated when background changes.

### 9.3 — Rendering

Only render elements visible in the current viewport. Snap start coordinates to the grid before iterating. Skip rendering entirely if spacing < 4px on screen (prevents performance degradation at high zoom).

### Phase 9 Checklist

- [ ] Three-layer canvas architecture
- [ ] `BackgroundConfig` interface
- [ ] `renderBackground` with dot, grid, line, ruled, isometric, music staff renderers
- [ ] Minimum 4px spacing threshold
- [ ] Background re-renders on viewport change only
- [ ] Config stored in `.jcanvas` metadata
- [ ] Background picker UI panel with color and spacing controls
- [ ] Background excluded from SVG export by default

---

## Phase 10 — Gesture & Input Expansion ✅

**Goal:** Complete the input layer for all edge cases and hardware inputs.

**Architecture decision (confirmed):** Palm rejection and hardware button logic live in `Canvas.svelte` at raw DOM event level. Pressure interpolation lives in `input.ts` inside `getCoalescedPoints`. Tool switching via Svelte prop/reactive mechanism — not direct engine calls.

**Three-finger and four-finger gestures are explicitly excluded.** Windows system-level conflicts cause zigzag patterns and window management interference.

### 10.1 — Palm Rejection

```typescript
let stylusActive = false;
const PALM_REJECT_TIMEOUT = 500; // ms after stylus up before fingers accepted

// On pointerdown: if pen → set stylusActive. If touch and stylusActive → preventDefault, return.
// On pointerup: if pen → setTimeout(() => stylusActive = false, PALM_REJECT_TIMEOUT)
```

### 10.2 — Stylus Hardware Button Support

```typescript
// On pointerdown with pen:
// e.buttons === 32 → eraser end → activateTemporaryEraser()
// e.buttons === 2 → barrel button → activateTemporaryPan()
// On pointerup → deactivateTemporaryTool()
```

Temporary tool switches use a Svelte prop/reactive mechanism. They do not call engine methods directly.

### 10.3 — Coalesced Events Pressure Interpolation

In `input.ts`, inside `getCoalescedPoints`:

```typescript
function processCoalescedEvents(e: PointerEvent) {
    const coalesced = e.getCoalescedEvents();
    const events = coalesced.length > 0 ? coalesced : [e];
    const startPressure = events[0].pressure;
    const endPressure = e.pressure;

    events.forEach((ce, i) => {
        const t = i / Math.max(events.length - 1, 1);
        const pressure = ce.pressure > 0 ? ce.pressure : lerp(startPressure, endPressure, t);
        // process point with interpolated pressure
    });
}
```

### 10.4 — `pointercancel` Handler

```typescript
canvas.addEventListener("pointercancel", (e) => {
    activePointers.delete(e.pointerId);
    if (isDrawing) {
        engine.cancel_active_stroke();
        isDrawing = false;
        clearActiveLayer();
    }
});
```

### Phase 10 Checklist

- [x] Palm rejection: touch ignored when stylus active, with 500ms timeout
- [x] Eraser end (`e.buttons === 32`) → temporary eraser via Svelte prop
- [x] Barrel button (`e.buttons === 2`) → temporary pan via Svelte prop
- [x] Coalesced events pressure interpolation for zero-pressure events
- [x] `pointercancel` handler cleans up all in-flight state
- [x] `cancel_active_stroke` in Rust engine

---

## Phase 12 — Infinite Canvas as Vault File ⬜

**Goal:** `.jcanvas` files appear in the Sushi Notes sidebar as first-class vault items. Opening one shows a full-screen canvas view.

### 12.1 — FileIndex Changes

`CanvasFile` and `BookFile` are already defined in `file_models.py`. Add them to `FileIndex`:

```sql
CREATE TABLE IF NOT EXISTS canvas_files (
    file_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    path TEXT NOT NULL,
    file_type TEXT NOT NULL,  -- 'jcanvas' or 'jbook'
    created_at TEXT,
    last_modified TEXT,
    last_known_path TEXT
);
```

`VaultService.rebuild_index()` scans for `.jcanvas` and `.jbook` alongside `.jnote`. `VaultWatcher` fires tree-changed events when canvas files change.

### 12.2 — IPC Commands

```python
create_canvas_file_cmd(title, mode)   # uses CanvasFile.create()
open_canvas_file_cmd(path)
save_canvas_file_cmd(file_id, canvas_data)   # uses ResourceManager.update_resource()
delete_canvas_file_cmd(file_id)       # uses ResourceManager.delete_resources_for_block()
```

All file creation routes through `CanvasFile.create()` — never hardcoded dict construction.

### 12.3 — Main Area Router

```typescript
type MainAreaView =
    | { type: "note"; noteId: string }
    | { type: "canvas"; canvasId: string; filePath: string }
    | { type: "book"; bookId: string; filePath: string }
    | { type: "empty" }
```

Sidebar file click routes to the correct view type. `InfiniteCanvas.svelte` for `.jcanvas`, `NotebookCanvas.svelte` for `.jbook`.

**Note:** The shared engine instance pattern applies here too. If a canvas block is active in a note and the user opens an infinite canvas, the engine state must be flushed from the block before being loaded with the infinite canvas data.

### 12.4 — Tile-Based Bitmap Cache (Infinite Canvas Only)

For infinite canvas performance, implement a tile-based bitmap cache with LRU eviction. This does NOT apply to canvas blocks embedded in notes — only to standalone infinite canvas files.

Divide the infinite canvas into fixed tiles (e.g. 512×512 canvas-space units). Cache rendered tiles as `OffscreenCanvas` bitmaps. On pan/zoom, only re-render tiles that are newly visible or dirty. Evict least-recently-used tiles when cache exceeds a memory budget.

### Phase 12 Checklist

- [ ] `canvas_files` table in FileIndex
- [ ] `rebuild_index` scans `.jcanvas` and `.jbook`
- [ ] All canvas file CRUD IPC commands routing through `CanvasFile.create()`
- [ ] `VaultWatcher` handles canvas file events
- [ ] Sidebar renders canvas/book files with distinct icons
- [ ] Main area router handles canvas and book views
- [ ] `InfiniteCanvas.svelte` component
- [ ] `NotebookCanvas.svelte` component
- [ ] Engine flush before switching from block to infinite canvas
- [ ] Auto-save on 30s timer for open canvas files
- [ ] Tile-based bitmap cache for infinite canvas
- [ ] "New Canvas" / "New Notebook" in sidebar context menu

---

## Phase 13 — PDF Annotation Canvas ⬜

**Goal:** PDFs open in Sushi. Each page has a finite canvas annotation overlay.

### 13.1 — Layer Architecture

Three layers, `position: absolute`, same dimensions, routed via CSS `pointer-events` only:

```
Layer 3 — Sushi Canvas WASM (finite mode, page-locked)
Layer 2 — Text Selection (per-character bbox hit testing)
Layer 1 — pdfium-render WASM (always visible, pointer-events: none)
```

Mode switching:
```typescript
function setActiveLayer(mode: "draw" | "text_select" | "cursor") {
    layer3Canvas.style.pointerEvents = mode === "draw" ? "auto" : "none";
    layer2El.style.pointerEvents = mode === "text_select" ? "auto" : "none";
}
```

**Why pdfium-render and not PDF.js:** PDF.js uses two independent pipelines (canvas renderer + text layer) with different font measurement systems. The `scaleX` approximation it applies to the text layer fails with embedded fonts and custom character spacing — this is structural, not fixable. `pdfium-render` uses a single pipeline for both rendering and text extraction via `FPDFText_GetCharBox`, guaranteeing coordinate consistency.

### 13.2 — Python: PDF Service

```python
class PDFService:
    def open_pdf(self, path: str) -> dict:
        # Assigns UUID on first import, stores in pdf_registry.json at vault root
        # Returns: {pdf_id, page_count, title}

    def render_page(self, pdf_id: str, page_num: int, scale: float) -> dict:
        # Returns: {image_data: bytes, page_width_pts, page_height_pts, chars: [{char, x, y, w, h}]}
```

PDF bytes are read by Python and passed to WASM — WASM cannot access the filesystem directly.

PDF UUID system: UUID assigned on first import, stored in `pdf_registry.json` at vault root. Annotation sidecars: `.sushi-resources/pdf-annotations/{pdf-uuid}/page-{n}.jcanvas`. ResourceManager owns these resources — `CanvasResource` subtype for PDF annotations.

### 13.3 — Finite Canvas Mode

```rust
pub enum CanvasMode {
    Infinite,
    Finite { width: f32, height: f32 }, // PDF user-space (72 pts/inch)
}
```

Viewport clamped to page bounds. 1 canvas unit = 1 PDF point. Strokes stored in PDF user-space — zoom-independent.

### 13.4 — Text Selection Flow

```
pointerdown in text_select mode
  → build selection from char bbox map as user drags
  → on pointerup: show action menu (Copy / Highlight / Quote)
  → Highlight: creates semi-transparent canvas stroke on Layer 3
     (participates in undo/redo, erasable)
  → Quote: creates a canvas-snippet block in the active note
```

### Phase 13 Checklist

- [ ] `pdfium-render` crate added to workspace
- [ ] `PDFService` with open/render/close
- [ ] `pdf_registry.json` UUID assignment
- [ ] PDF annotation resources owned by ResourceManager
- [ ] All PDF IPC commands
- [ ] Three-layer PDF viewer component
- [ ] CSS `pointer-events` routing between layers
- [ ] `CanvasMode::Finite` in Rust with viewport clamping
- [ ] `render_pdf_page_cmd` returns PNG bytes + char bboxes
- [ ] Text selection pointer handler
- [ ] Highlight as canvas stroke on Layer 3
- [ ] Annotation saves/loads from sidecar `.jcanvas`
- [ ] PDF appears in vault sidebar with PDF icon
- [ ] Page navigation (keyboard + thumbnail strip)

---

## Phase 14 — Canvas Snippets & Deep Linking ⬜

**Goal:** Select a region of any canvas (block, infinite canvas, PDF page) and embed it as a live-linked snapshot block in a note.

### 14.1 — Region Select Tool

Available in all canvas modes when a note is also in context. Drags a dashed selection rectangle. On release, shows an action menu if region is > 10×10 canvas units.

### 14.2 — Snapshot Generation

```typescript
async function createSnippet(region: RegionRect) {
    // 1. Render region to offscreen canvas → dataUrl
    // 2. canvasInvoke("create_canvas_snippet_cmd", { source_type, source_id, region, snapshot_data_url, ... })
    // Python inserts canvas-snippet block into active note
    // Filesystem watcher picks it up, note reloads
}
```

### 14.3 — Python: Snippet Handler

`create_canvas_snippet_cmd` must:
1. Generate snippet UUID
2. Save snapshot PNG via `ResourceManager.create_resource(block_id, "snippet")`
3. Construct `canvas-snippet` block dict with `backlinks`
4. Call `ActiveNote.add_block()` via `BlockFactory` — no hardcoded block construction

### 14.4 — Change Detection

After every canvas save, check if any snippets reference that canvas. Per snippet's `update_mode`:
- `auto_silent` → regenerate snapshot silently
- `notify` → mark stale, show badge in `CanvasSnippetBlock.svelte`
- `manual` → do nothing

### 14.5 — Deep Link Navigation

Click snippet → `navigate_to_canvas_region_cmd` → open source file (or focus if already open) → scroll to region and highlight it.

Broken link (source deleted): preserve snapshot image, show "source deleted" indicator. User chooses: keep as static image (type changes to `image`, backlinks cleared) or delete snippet.

### Phase 14 Checklist

- [ ] Region select tool in canvas toolbar
- [ ] Region action menu
- [ ] `renderRegionToDataUrl` — offscreen canvas render
- [ ] `create_canvas_snippet_cmd` using BlockFactory + ResourceManager
- [ ] `find_snippets_by_source` in VaultService
- [ ] `on_canvas_saved` hook checks for stale snippets
- [ ] `CanvasSnippetBlock.svelte` with stale badge
- [ ] Click navigates to source
- [ ] Source deleted → broken link dialog
- [ ] `navigate_to_canvas_region_cmd`

---

## Phase 15 — ML Calibration System ⬜

**Goal:** Per-device, per-user stroke parameter optimization via preference-based Bayesian optimization. ~20 A/B comparisons converge on optimal parameters.

Depends on Phase 4 (Config Struct) being complete first.

### 15.1 — Rust: Replay API

Already specified in Phase 4. `replay_stroke(raw_points_json, config_json) -> outline` is a pure function. `get_last_stroke_raw_points()` returns the raw `InputPoints` for the last committed stroke.

### 15.2 — Python: Bayesian Optimization

```python
from skopt import Optimizer
from skopt.space import Real

PARAM_SPACE = [
    Real(500.0, 5000.0, name="max_velocity"),
    Real(0.05, 0.5, name="min_pressure"),
    Real(0.05, 0.5, name="pressure_lerp"),
    Real(0.1, 0.9, name="streamline_factor"),
    Real(0.0, 1.0, name="catmullrom_alpha"),
    Real(-0.5, 1.0, name="thinning"),
    Real(0.1, 0.9, name="smoothing"),
]

class CalibrationSession:
    def get_next_pair(self) -> tuple[dict, dict]
    def record_preference(self, preferred: int) -> None  # 0=A, 1=B
    def get_optimal_config(self) -> dict
```

IPC commands: `start_calibration_cmd`, `get_calibration_pair_cmd`, `record_calibration_preference_cmd`, `finish_calibration_cmd`. Optimal config saved to `device_profiles.json` via `save_profile()` — reusing the device profile system from Phase 4.

### 15.3 — Calibration UX

`Calibration.svelte` — three phases:
1. **Record:** User draws 3 reference strokes. Raw points saved.
2. **Compare:** 20 A/B rounds. Each round replays the reference stroke through two configs via `engine.replay_stroke()`, renders both side by side.
3. **Done:** Config saved, "Start drawing" button.

First-launch trigger: check for missing device profile on startup. Device change trigger: offer recalibration when `pointerType` changes.

### Phase 15 Checklist

- [ ] `replay_stroke` and `get_last_stroke_raw_points` WASM methods (from Phase 4)
- [ ] `scikit-optimize` added to Python dependencies
- [ ] `CalibrationSession` class
- [ ] All calibration IPC commands
- [ ] `Calibration.svelte` with record / compare / done phases
- [ ] First-launch calibration trigger
- [ ] `TOTAL_ROUNDS = 20`
- [ ] Device change offer
- [ ] Result saved via `save_profile()` from Phase 4
- [ ] Settings panel "Recalibrate" button

---

## Phase 16 — Quality of Life Polish ⬜

**Goal:** The details that make the app feel professional.

### 16.1 — Minimap (Infinite Canvas only)
Small thumbnail in corner showing full canvas extent. Viewport indicator box. Clickable to teleport. Fades to 50% opacity when not hovered. Updates on every base layer rerender.

### 16.2 — Zoom Level HUD
Percentage indicator, appears on zoom, fades after 2 seconds via `setTimeout`.

### 16.3 — Recent Colors
Last 8 colors used, rendered as swatches in toolbar. Persisted via `save_user_preference_cmd`.

### 16.4 — Eyedropper
Click anywhere on base canvas to sample pixel color via `getImageData`. Sets active pen color.

### 16.5 — Stroke Smoothing Slider
Exposes `streamline_factor` from the active tool's `StrokeConfig` as a live slider. Updates take effect on the next stroke — no WASM rebuild required.

### 16.6 — Canvas Background Toggle
Dark / Light / Transparent. Changes container `backgroundColor` and `bgConfig.color` together.

### 16.7 — Keyboard Shortcut Sheet
`Ctrl+?` opens a modal listing all shortcuts. No dynamic generation — static map.

### 16.8 — Grid Snapping (Optional)
Snap only the first and last point of a stroke to the nearest grid intersection. Never intermediate points.

### Phase 16 Checklist

- [ ] Minimap (infinite canvas only, not canvas block)
- [ ] Zoom HUD with 2s fade
- [ ] Recent colors (8 swatches, persisted)
- [ ] Eyedropper from base canvas pixel
- [ ] Smoothing slider (live, next stroke)
- [ ] Background toggle (dark/light/transparent)
- [ ] `Ctrl+?` shortcut sheet modal
- [ ] Grid snapping (first/last point only)

---

## Appendix A — Rust Engine Architecture Reference

### File Structure

```
canvas-engine/src/
├── lib.rs              — wasm_bindgen exports, CanvasEngine public API
├── engine.rs           — Engine struct, core state, method dispatch
├── stroke.rs           — Stroke, InputPoint, StrokeConfig, ToolType
├── text_object.rs      — TextObject struct
├── image_object.rs     — ImageObject struct
├── smoother.rs         — Input smoothing (Catmull-Rom, streamline filter)
├── freehand.rs         — Outline generation (pressure → polygon)
├── viewport.rs         — Pan/zoom transform, coordinate conversion
├── history.rs          — HistoryEntry enum, undo/redo stack
├── eraser.rs           — Hit testing for erase, AABB pre-filter
├── selection.rs        — Selection state, marquee, transform
├── geometry.rs         — BoundingBox, point-in-polygon, snap-to-angle
├── shapes.rs           — Shape recognition, shape-to-outline generation
├── export.rs           — SVG export
├── calibration.rs      — replay_stroke API for ML calibration
└── config.rs           — StrokeConfig, ToolConfigs, EasingType
```

### Performance Rules

- Never allocate inside the per-point hot path (`add_point_internal`)
- Pre-allocate `Vec` capacities: `Vec::with_capacity(expected_points)`
- Cache bounding boxes — invalidate on mutation only
- WASM boundary crossings cheap for scalars, expensive for large byte arrays
- Return flat `Vec<f32>` for outlines (better JS interop than `Vec<[f32; 2]>`)
- Use `serde_wasm_bindgen` for complex return types

### Coordinate Space Convention

- All Rust engine state: **canvas space** (not pixels)
- All JS screen coordinates converted before calling Rust
- Conversion: `canvas_x = (screen_x - viewport.offset_x) / viewport.scale`
- Viewport starts at offset (0,0) scale 1.0
- Positive Y downward (matches Canvas 2D)

### Engine Instance Rules

- One shared engine instance per note session
- Only the active (focused) canvas block has its data loaded
- `engine.clear()` via dedicated Rust method — never deserialize empty object
- `engine.load()` is a full state replace, not a merge

---

## Appendix B — IPC Command Reference

All commands follow `{verb}_{noun}_cmd` pattern. All return `ok(data)` or `err(code, message)`. All canvas IPC calls go through `canvasInvoke` wrapper — never raw `pyInvoke`.

### Block Commands

| Command | Payload | Response |
|---------|---------|----------|
| `create_block_cmd` | `{note_id, block_type}` | `{block_data}` |
| `save_canvas_block_cmd` | `{note_id, block_id, canvas_ref, canvas_data, thumbnail_data_url}` | `{thumbnail_ref}` |
| `load_canvas_block_cmd` | `{note_id, block_id, canvas_ref}` | `{canvas_data, last_viewport}` |

### Resource Commands

| Command | Payload | Response |
|---------|---------|----------|
| `get_resource_path_cmd` | `{resource_id, note_dir, block_data}` | `{path}` or `{status: "regeneration_required", canvas_data, last_viewport}` |
| `import_canvas_image_cmd` | `{block_id, image_data, filename}` | `{resource_id, width, height}` |
| `get_resource_bytes_cmd` | `{resource_id}` | `{data: number[]}` |

### Canvas File Commands

| Command | Payload | Response |
|---------|---------|----------|
| `create_canvas_file_cmd` | `{title, mode}` | `{file_id, path}` |
| `open_canvas_file_cmd` | `{path}` | `{file_id, data}` |
| `save_canvas_file_cmd` | `{file_id, canvas_data}` | `{}` |
| `delete_canvas_file_cmd` | `{file_id}` | `{}` |

### Book Commands

| Command | Payload | Response |
|---------|---------|----------|
| `create_book_cmd` | `{title, page_size_preset}` | `{book_id, path, first_page_id}` |
| `open_book_cmd` | `{path}` | `{book_id, metadata, page_size, pages[]}` |
| `get_page_cmd` | `{book_id, page_id}` | `{page_data}` |
| `update_page_cmd` | `{book_id, page_id, page_data}` | `{}` |
| `add_page_cmd` | `{book_id, after_page_id, name}` | `{page}` |
| `delete_page_cmd` | `{book_id, page_id}` | `{}` |
| `reorder_page_cmd` | `{book_id, page_id, new_order}` | `{}` |

### PDF Commands

| Command | Payload | Response |
|---------|---------|----------|
| `open_pdf_cmd` | `{path}` | `{pdf_id, page_count, title}` |
| `render_pdf_page_cmd` | `{pdf_id, page_num, scale}` | `{image_data, page_width_pts, page_height_pts, chars[]}` |
| `save_pdf_annotation_cmd` | `{pdf_id, page_num, annotation_data}` | `{}` |
| `load_pdf_annotation_cmd` | `{pdf_id, page_num}` | `{annotation_data}` |

### Calibration Commands

| Command | Payload | Response |
|---------|---------|----------|
| `start_calibration_cmd` | `{pointer_type}` | `{session_id}` |
| `get_calibration_pair_cmd` | `{session_id}` | `{config_a, config_b}` |
| `record_calibration_preference_cmd` | `{session_id, preferred}` | `{}` |
| `finish_calibration_cmd` | `{session_id}` | `{optimal_config}` |

### Utility Commands

| Command | Payload | Response |
|---------|---------|----------|
| `log_error_cmd` | `{source, message, stack?, timestamp}` | `{}` |
| `save_user_preference_cmd` | `{key, value}` | `{}` |
| `get_user_preference_cmd` | `{key}` | `{value}` |
| `get_stroke_config_cmd` | `{pointer_type}` | `{config, is_default}` |
| `save_stroke_config_cmd` | `{pointer_type, config}` | `{}` |
| `create_canvas_snippet_cmd` | `{source_type, source_id, region, ...}` | `{snippet_block_id}` |
| `navigate_to_canvas_region_cmd` | `{source_type, source_id, region}` | `{}` |
| `exit_app_cmd` | `{}` | never returns |

---

## Appendix C — File Format Schemas

### Canvas block in .jnote

```json
{
  "block_id": "short-hex",
  "type": "canvas",
  "data": {
    "canvas_ref": "uuid.jcanvas",
    "thumbnail_ref": "uuid-thumb.png | null",
    "last_viewport": {
      "offset_x": 0.0,
      "offset_y": 0.0,
      "scale": 1.0
    }
  },
  "version": "1.0",
  "tags": [],
  "backlinks": []
}
```

`thumbnail_ref` is `null` until first blur after drawing. `last_viewport` written on every blur.

### .jcanvas (Infinite Canvas)

```json
{
  "metadata": {
    "file_id": "uuid-v4",
    "title": "string",
    "created_at": "ISO-8601",
    "last_modified": "ISO-8601",
    "version": "1.0",
    "mode": "canvas"
  },
  "background": {
    "type": "none|dots|grid|lines|ruled|dotted|cornell|music_staff|isometric|custom",
    "color": "#hex",
    "spacing": 20,
    "tile_ref": null
  },
  "viewport": {
    "offset_x": 0.0,
    "offset_y": 0.0,
    "scale": 1.0
  },
  "strokes": [
    {
      "id": 12345,
      "points": [{"x": 0.0, "y": 0.0, "pressure": 0.5, "timestamp": 1234.5}],
      "outline": [[0.0, 0.0], [1.0, 0.0]],
      "color": [0.0, 0.0, 0.0, 1.0],
      "width": 4.0,
      "tool": "pen|highlighter|marker",
      "opacity": 1.0,
      "metadata": null
    }
  ],
  "text_objects": [],
  "image_objects": [],
  "resources": {
    "uuid": "relative/path/to/image.png"
  }
}
```

### .jbook (Notebook)

```json
{
  "metadata": {
    "file_id": "uuid-v4",
    "title": "string",
    "created_at": "ISO-8601",
    "last_modified": "ISO-8601",
    "version": "1.0",
    "mode": "notebook"
  },
  "page_size": {
    "preset": "A4|A5|US_LETTER|US_HALF|SQUARE|CUSTOM",
    "width_mm": 210,
    "height_mm": 297
  },
  "pages": [
    {
      "page_id": "uuid-v4",
      "name": "Page 1",
      "order": 0,
      "background": {
        "type": "none",
        "color": "#e0e0e0",
        "spacing": 20
      },
      "strokes": [],
      "text_objects": [],
      "image_objects": []
    }
  ],
  "resources": {
    "uuid": "relative/path/to/image.png"
  }
}
```

### canvas-snippet block in .jnote

```json
{
  "block_id": "short-hex",
  "type": "canvas-snippet",
  "data": {
    "source_type": "canvas_block|infinite_canvas|pdf_annotation",
    "source_id": "uuid",
    "source_block_id": "block_id or null",
    "source_page": 0,
    "region": {"x": 100.0, "y": 80.0, "w": 400.0, "h": 200.0},
    "snapshot_ref": "snippet-uuid.png",
    "snapshot_version": 1,
    "update_mode": "auto_silent|notify|manual"
  },
  "version": "1.0",
  "tags": [],
  "backlinks": [
    {"type": "canvas_region_ref", "target_id": "source-canvas-uuid"}
  ]
}
```

---

*This document is the implementation authority for all Sushi Canvas development. Each phase is a self-contained brief. Update this document as decisions are made and phases are completed.*
