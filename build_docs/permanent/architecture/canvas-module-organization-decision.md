# Canvas Module Organization Decision

- Date: 2026-07-12
- Status: Accepted
- Related issue: SUSHI-018

## Decision

Keep `Canvas/canvas-engine/src` as a flat Rust module set for now. Do not move
the existing modules into nested `model`, `tools`, `geometry`, and `persistence`
folders solely for visual symmetry with Python or TypeScript.

## Rationale

The canvas crate already separates drawing, erasing, history, selection,
serialization, shapes, smoothing, strokes, text, and viewport behavior into
focused modules. Rust's module system makes a moderately sized flat package
easy to navigate, and another directory layer would not currently remove
coupling or isolate independently released crates.

Introduce nested groups only when at least one of these conditions is met:

- a group contains multiple related modules with a stable public boundary;
- module-name collisions or navigation become a recurring problem;
- a group can be tested or reused independently;
- `engine.rs` accumulates logic that should move behind a clear subsystem API.

The Tauri shell is different: Python environment resolution and Tauri builder
configuration are separate bootstrap responsibilities, so those have been
extracted from `main.rs` and `lib.rs`.
