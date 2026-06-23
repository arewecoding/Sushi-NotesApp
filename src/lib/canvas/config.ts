/** Sync: must match EngineConstants::text_line_height in canvas-engine/src/config.rs */
export const RENDER = {
  CANVAS_BACKGROUND: '#f0f0f0',
  TEXT_LINE_HEIGHT: 1.4,
  TEXT_INDICATOR_COLOR: '#4A90E2',
  SELECTION_COLOR: '#0099ff',
  ROTATE_HANDLE_OFFSET_PX: 24,
  /** Color used for the area outside the page boundary in Finite mode */
  PAGE_OUTSIDE_COLOR: 'rgba(0, 0, 0, 0.06)',
  PAGE_SHADOW_COLOR: 'rgba(0, 0, 0, 0.18)',
  PAGE_BORDER_COLOR: 'rgba(0, 0, 0, 0.15)',
  PAGE_SHADOW_BLUR: 12,
  PAGE_SHADOW_OFFSET_Y: 3,
} as const;

/** Sync: must match EngineConstants defaults in canvas-engine/src/config.rs */
export const DEFAULTS = {
  COLOR: '#1a1a1a',
  FONT_FAMILY: 'system-ui',
  FONT_SIZE: 16,
  FONT_WEIGHT: 400,
  FONT_STYLE: 'normal',
  STROKE_SIZE: 8,
} as const;

export const INTERACTION = {
  HANDLE_HIT_THRESHOLD_PX: 12,
  ROTATE_HIT_THRESHOLD_PX: 12,
  SELECTION_EDGE_MARGIN_PX: 12,
  MARQUEE_DRAG_THRESHOLD_PX: 4,
  BLUR_SUPPRESS_MS: 200,
  EDITOR_FOCUS_DELAY_MS: 50,
  BLUR_COMMIT_DELAY_MS: 100,
} as const;

// ── Page Size Presets ─────────────────────────────────────────────────────────

/** 1 canvas unit = 1px at 96 DPI. 25.4 mm per inch. */
export const MM_TO_CANVAS_SCALE = 96 / 25.4;

/** Margin (px) around the page when computing fit-to-page zoom */
export const PAGE_FIT_MARGIN_PX = 40;

/** Convert millimetres to canvas-space units */
export function mmToCanvasUnits(mm: number): number {
  return mm * MM_TO_CANVAS_SCALE;
}

export const PAGE_SIZE_PRESETS = {
  A4:        { width_mm: 210,  height_mm: 297 },
  A5:        { width_mm: 148,  height_mm: 210 },
  US_LETTER: { width_mm: 216,  height_mm: 279 },
  US_HALF:   { width_mm: 140,  height_mm: 216 },
  SQUARE:    { width_mm: 150,  height_mm: 150 },
} as const;

/** Default canvas-space page dimensions for bounded canvases.
 *  Not hardcoded in components — always passed as parameters. */
export const DEFAULT_PAGE_WIDTH = 612.4;
export const DEFAULT_PAGE_HEIGHT = 320;
