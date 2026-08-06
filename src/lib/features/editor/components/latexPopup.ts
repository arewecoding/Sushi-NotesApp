/**
 * latexPopup.ts — Inline LaTeX preview popup for text blocks
 * ===========================================================
 * When the cursor sits inside a $...$ or $$...$$ span in a contenteditable,
 * this module renders a floating KaTeX preview popup above (or below) the cursor.
 *
 * The popup is purely additive — it never modifies the source text or DOM of
 * the contenteditable. It lives outside the editor element to avoid interfering
 * with editing.
 *
 * Usage:
 *   const popup = createLatexPopup(containerEl);
 *   // call popup.update() on selectionchange when focused
 *   // call popup.hide() on blur
 *   // call popup.destroy() on component teardown
 */

import katex from "katex";

// ── Constants ───────────────────────────────────────────────────────────────

const POPUP_OFFSET_Y_PX = 8;
const POPUP_MIN_WIDTH_PX = 60;
const VIEWPORT_PADDING_PX = 12;

// ── Types ───────────────────────────────────────────────────────────────────

interface LatexSpan {
    /** Start index of the opening delimiter in the full text */
    start: number;
    /** End index (exclusive) of the closing delimiter */
    end: number;
    /** The raw LaTeX content between delimiters */
    content: string;
    /** Whether this is a display-mode ($$) span */
    display: boolean;
}

export interface LatexPopupController {
    /** Re-evaluate cursor position and show/hide the popup accordingly. */
    update: (editorEl: HTMLElement, plainText: string) => void;
    /** Hide the popup immediately. */
    hide: () => void;
    /** Remove the popup element from the DOM and clean up. */
    destroy: () => void;
}

// ── LaTeX span scanner ──────────────────────────────────────────────────────

/**
 * Scan `text` for all $...$ and $$...$$ spans.
 * Returns them sorted by start position.
 * Handles:
 *  - $$...$$ (display, greedy on the delimiter, non-greedy on content)
 *  - $...$ (inline, non-greedy, must not contain newlines)
 * Escaped dollars (\$) are ignored.
 */
function scanLatexSpans(text: string): LatexSpan[] {
    const spans: LatexSpan[] = [];
    // Combined regex: $$...$$ first (takes priority), then $...$
    // (?<!\\) negative lookbehind to skip escaped dollars
    const re = /(?<!\\)\$\$(.+?)(?<!\\)\$\$|(?<!\\)\$([^\n$]+?)(?<!\\)\$/gs;
    let m: RegExpExecArray | null;
    while ((m = re.exec(text)) !== null) {
        if (m[1] !== undefined) {
            // Display mode $$...$$
            spans.push({
                start: m.index,
                end: m.index + m[0].length,
                content: m[1],
                display: true,
            });
        } else if (m[2] !== undefined) {
            // Inline mode $...$
            spans.push({
                start: m.index,
                end: m.index + m[0].length,
                content: m[2],
                display: false,
            });
        }
    }
    return spans;
}

/**
 * Find the LaTeX span (if any) that contains the given cursor offset.
 * The cursor must be strictly inside the delimiters (not on them).
 */
function findSpanAtCursor(spans: LatexSpan[], cursorOffset: number): LatexSpan | null {
    for (const span of spans) {
        // Cursor should be after the opening delimiter and before the closing
        const contentStart = span.start + (span.display ? 2 : 1);
        const contentEnd = span.end - (span.display ? 2 : 1);
        if (cursorOffset >= contentStart && cursorOffset <= contentEnd) {
            return span;
        }
    }
    return null;
}

// ── Popup DOM ───────────────────────────────────────────────────────────────

function createPopupElement(): HTMLDivElement {
    const el = document.createElement("div");
    el.className = "latex-inline-popup";
    el.style.cssText = `
        position: fixed;
        z-index: 9999;
        pointer-events: none;
        opacity: 0;
        transition: opacity 0.15s ease, transform 0.15s ease;
        transform: translateY(4px);
        max-width: min(480px, 90vw);
        min-width: ${POPUP_MIN_WIDTH_PX}px;
    `;
    el.setAttribute("aria-hidden", "true");
    return el;
}

function showPopup(el: HTMLDivElement) {
    el.style.opacity = "1";
    el.style.transform = "translateY(0)";
}

function hidePopup(el: HTMLDivElement) {
    el.style.opacity = "0";
    el.style.transform = "translateY(4px)";
}

/**
 * Compute the plain-text offset of the cursor within the editor.
 * Walks from the start of the editor to the cursor using a Range.
 */
function getCursorOffset(editorEl: HTMLElement): number | null {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return null;

    const range = sel.getRangeAt(0);
    if (!range.collapsed) return null;

    // Ensure the selection is inside the editor
    if (!editorEl.contains(range.startContainer)) return null;

    const preRange = document.createRange();
    preRange.selectNodeContents(editorEl);
    preRange.setEnd(range.startContainer, range.startOffset);
    return preRange.toString().length;
}

/**
 * Position the popup above the cursor. If there's not enough space above,
 * flip it below.
 */
function positionPopup(popupEl: HTMLDivElement) {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return;

    const range = sel.getRangeAt(0);
    const rect = range.getBoundingClientRect();

    // If the rect has no dimensions (collapsed at end of empty line), bail
    if (rect.width === 0 && rect.height === 0) return;

    // Measure popup for flip calculation
    popupEl.style.visibility = "hidden";
    popupEl.style.opacity = "0";
    popupEl.style.display = "block";

    const popupHeight = popupEl.offsetHeight;
    const popupWidth = popupEl.offsetWidth;

    // Prefer above the cursor
    const spaceAbove = rect.top;
    const flipBelow = spaceAbove < popupHeight + POPUP_OFFSET_Y_PX + VIEWPORT_PADDING_PX;

    let top: number;
    if (flipBelow) {
        top = rect.bottom + POPUP_OFFSET_Y_PX;
    } else {
        top = rect.top - popupHeight - POPUP_OFFSET_Y_PX;
    }

    // Horizontal: center on the cursor, clamp to viewport
    let left = rect.left - popupWidth / 2 + rect.width / 2;
    left = Math.max(VIEWPORT_PADDING_PX, Math.min(left, window.innerWidth - popupWidth - VIEWPORT_PADDING_PX));

    popupEl.style.top = `${top}px`;
    popupEl.style.left = `${left}px`;
    popupEl.style.visibility = "visible";
}

// ── Public factory ──────────────────────────────────────────────────────────

/**
 * Create a LaTeX popup controller. Appends the popup element to `containerEl`.
 */
export function createLatexPopup(containerEl: HTMLElement): LatexPopupController {
    const popupEl = createPopupElement();
    containerEl.appendChild(popupEl);

    let currentContent: string | null = null;

    function update(editorEl: HTMLElement, plainText: string) {
        const cursorOffset = getCursorOffset(editorEl);
        if (cursorOffset === null) {
            hide();
            return;
        }

        const spans = scanLatexSpans(plainText);
        const hit = findSpanAtCursor(spans, cursorOffset);

        if (!hit || hit.content.trim() === "") {
            hide();
            return;
        }

        // Avoid re-rendering the same content
        if (hit.content === currentContent) {
            // Just reposition in case cursor moved within the same span
            positionPopup(popupEl);
            return;
        }

        currentContent = hit.content;

        // Render with KaTeX
        try {
            const html = katex.renderToString(hit.content, {
                displayMode: hit.display,
                throwOnError: true,
                output: "html",
            });
            popupEl.innerHTML = `<div class="latex-popup-content">${html}</div>`;
        } catch (e: any) {
            const msg = e?.message ?? "Invalid LaTeX";
            // Truncate long error messages
            const shortMsg = msg.length > 80 ? msg.slice(0, 77) + "…" : msg;
            popupEl.innerHTML = `<div class="latex-popup-error">${shortMsg}</div>`;
        }

        positionPopup(popupEl);
        showPopup(popupEl);
    }

    function hide() {
        hidePopup(popupEl);
        currentContent = null;
    }

    function destroy() {
        popupEl.remove();
    }

    return { update, hide, destroy };
}
