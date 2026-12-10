import { derived } from 'svelte/store';
import { featureFlags as unifiedFlags, initFeatureFlags } from '$lib/app/state/featureFlagStore';

/**
 * Canvas-specific feature flags — derived from the unified featureFlagStore.
 *
 * Maps the new unified flag names to the old canvas-specific keys that
 * the WASM engine and Canvas.svelte/Toolbar.svelte expect.
 */
export const featureFlags = derived(unifiedFlags, ($f) => ({
    enable_select_tool:         $f["canvas_select_tool_enabled"] ?? true,
    enable_text_tool:           $f["canvas_text_tool_enabled"] ?? false,
    enable_image_import:        $f["canvas_image_import_enabled"] ?? false,
    enable_shape_recognition:   $f["canvas_shape_recognition_enabled"] ?? false,
    enable_background_patterns: $f["canvas_background_patterns_enabled"] ?? true,
    enable_notebooks:           $f["jbook_enabled"] ?? false,
}));

/**
 * @deprecated Use `initFeatureFlags()` from `$lib/app/state/featureFlagStore` instead.
 * Kept for backward compatibility with CanvasView.svelte.
 */
export async function initFlags() {
    await initFeatureFlags();
}
