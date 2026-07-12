/**
 * featureFlagStore.ts — General-purpose feature flag store
 * =========================================================
 * Single source of truth for all feature flags on the frontend.
 * Flags are fetched once from the Python backend at app startup via IPC.
 *
 * Usage:
 *   import { FLAG_BLOCK_TABLE, featureFlags } from "$lib/app/state/featureFlagStore";
 *   $FLAG_BLOCK_TABLE  // boolean — reactive
 *   $featureFlags      // full Record<string, boolean> — reactive
 */

import { writable, derived, type Readable } from "svelte/store";
import { getFeatureFlags } from "$lib/ipc/clients/apiClient";

// ── Raw flags store ─────────────────────────────────────────────────────

/** The full flags dict, exactly as returned by the backend. */
export const featureFlags = writable<Record<string, boolean>>({});

/** Whether flags have been loaded from the backend. */
export const flagsReady = writable(false);

// ── Initialization ──────────────────────────────────────────────────────

/**
 * Fetch feature flags from the Python backend and populate the store.
 * Call once at app startup (e.g. in +layout.svelte onMount).
 * Safe to call multiple times — subsequent calls refresh the store.
 */
export async function initFeatureFlags(): Promise<void> {
    try {
        const flags = await getFeatureFlags();
        featureFlags.set(flags);
        flagsReady.set(true);
    } catch (e) {
        console.error("[FeatureFlags] Failed to load from backend:", e);
        // Flags stay empty — all derived booleans default to false.
        // Features that default to true in the backend will be ungated
        // until the user restarts. This is the safe fallback.
        flagsReady.set(true);
    }
}

// ── Derived flag booleans ───────────────────────────────────────────────
// Naming convention: FLAG_<CATEGORY>_<NAME> matching the Python key.
// Each derived store is a single boolean, reactive in Svelte templates.

function flagDerived(key: string): Readable<boolean> {
    return derived(featureFlags, ($f) => $f[key] ?? false);
}

// Editor: Block types
export const FLAG_BLOCK_TEXT    = flagDerived("block_text_enabled");
export const FLAG_BLOCK_CODE    = flagDerived("block_code_enabled");
export const FLAG_BLOCK_TABLE   = flagDerived("block_table_enabled");
export const FLAG_BLOCK_TODO    = flagDerived("block_todo_enabled");
export const FLAG_BLOCK_LATEX   = flagDerived("block_latex_enabled");
export const FLAG_BLOCK_CANVAS  = flagDerived("block_canvas_enabled");
export const FLAG_BLOCK_IMAGE   = flagDerived("block_image_enabled");

// Editor: Features
export const FLAG_INLINE_LATEX_POPUP = flagDerived("inline_latex_popup_enabled");
export const FLAG_MARKDOWN_TABLES    = flagDerived("markdown_tables_enabled");
export const FLAG_SLASH_COMMANDS     = flagDerived("slash_commands_enabled");

// Canvas: Tools
export const FLAG_CANVAS_SELECT_TOOL  = flagDerived("canvas_select_tool_enabled");
export const FLAG_CANVAS_TEXT_TOOL    = flagDerived("canvas_text_tool_enabled");
export const FLAG_CANVAS_IMAGE_IMPORT = flagDerived("canvas_image_import_enabled");
export const FLAG_CANVAS_SHAPE_RECOG  = flagDerived("canvas_shape_recognition_enabled");
export const FLAG_CANVAS_BG_PATTERNS  = flagDerived("canvas_background_patterns_enabled");

// Modules
export const FLAG_JBOOK          = flagDerived("jbook_enabled");
export const FLAG_PDF_ANNOTATION = flagDerived("pdf_annotation_enabled");
export const FLAG_RAG            = flagDerived("rag_enabled");
