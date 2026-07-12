# Known Issues

## Canvas
- **Stroke Interrupt during Focus Change:** If a stroke is interrupted by switching windows (e.g. `Alt+Tab`) mid-stroke while the pen remains down on the tablet surface, a new ghost stroke will be synthesized when the app regains focus. This occurs because the OS/webview dispatches a brand-new `pointerdown` event unconditionally upon focus recovery while the pen contact is still active, bypassing the `active_points.is_empty()` rejection logic in Rust.
- **Stroke Thickness Recomputation:** Since stroke smoothing relies on raw input points dynamically calculating varying width polygons, thicknesses are permanently baked into outline geometry (CanvasObjectEnum). To preserve rapid canvas loading and file efficiency without polluting save states with point histories, retroactively altering a stroke's thickness algorithmically is disallowed.
