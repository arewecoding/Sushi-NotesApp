/**
 * pdfTextSelection.ts
 * ====================
 * Pure computation functions for PDF text selection.
 * Extracted from PDFViewer.svelte to keep PageSlot under 250 lines.
 * All functions are stateless — no engine, no DOM references.
 */

import type { CharBBox } from '$lib/ipc/clients/pdfApi';

// ── Constants ───────────────────────────────────────────────────────

const COLUMN_GAP_THRESHOLD = 20; // PDF points — column detection gap

// ── Types ───────────────────────────────────────────────────────────

export interface LineSegment {
    x: number;
    y: number;
    w: number;
    h: number;
    chars: CharBBox[];
}

// ── Core Functions ──────────────────────────────────────────────────

/**
 * Group character bounding boxes into line segments.
 * Handles multi-column layouts by splitting Y-groups at large X gaps.
 */
export function groupCharsByLine(
    chars: CharBBox[],
    yThreshold = 3,
    xGapThreshold = COLUMN_GAP_THRESHOLD
): LineSegment[] {
    if (chars.length === 0) return [];

    // First pass — group by Y proximity
    const sorted = [...chars].sort((a, b) =>
        Math.abs(a.y - b.y) < yThreshold ? a.x - b.x : a.y - b.y
    );

    const yGroups: CharBBox[][] = [[sorted[0]]];
    for (let i = 1; i < sorted.length; i++) {
        const prev = sorted[i - 1];
        const curr = sorted[i];
        if (Math.abs(curr.y - prev.y) <= yThreshold) {
            yGroups[yGroups.length - 1].push(curr);
        } else {
            yGroups.push([curr]);
        }
    }

    // Second pass — split each Y group by X gaps
    const result: CharBBox[][] = [];
    for (const group of yGroups) {
        const sortedByX = [...group].sort((a, b) => a.x - b.x);
        const segments: CharBBox[][] = [[sortedByX[0]]];

        for (let i = 1; i < sortedByX.length; i++) {
            const prev = sortedByX[i - 1];
            const curr = sortedByX[i];
            const gap = curr.x - (prev.x + prev.w);
            if (gap > xGapThreshold) {
                segments.push([curr]);
            } else {
                segments[segments.length - 1].push(curr);
            }
        }
        result.push(...segments);
    }

    // Convert grouped chars to LineSegment objects
    return result.map(segment => {
        const minX = Math.min(...segment.map(c => c.x));
        const minY = Math.min(...segment.map(c => c.y));
        const maxX = Math.max(...segment.map(c => c.x + c.w));
        const maxY = Math.max(...segment.map(c => c.y + c.h));
        return { x: minX, y: minY, w: maxX - minX, h: maxY - minY, chars: segment };
    });
}

/**
 * Find the closest char bbox to a given PDF-point coordinate.
 * Uses weighted distance that favors horizontal line snapping.
 */
export function getClosestChar(
    chars: CharBBox[],
    pdfX: number,
    pdfY: number
): CharBBox | null {
    if (chars.length === 0) return null;

    let bestDist = Infinity;
    let bestChar: CharBBox | null = null;

    for (const c of chars) {
        let dx = 0;
        let dy = 0;

        if (pdfX < c.x) dx = c.x - pdfX;
        else if (pdfX > c.x + c.w) dx = pdfX - (c.x + c.w);

        if (pdfY < c.y) dy = c.y - pdfY;
        else if (pdfY > c.y + c.h) dy = pdfY - (c.y + c.h);

        // Slight penalty to Y distance to favor horizontal text line snapping
        const dist = dx * dx + (dy * dy * 2.5);
        if (dist < bestDist) {
            bestDist = dist;
            bestChar = c;
        }
    }
    return bestChar;
}

/**
 * Render selection highlight rectangles onto a canvas.
 * Canvas should have width/height in PDF points.
 */
export function renderSelectionHighlight(
    canvas: HTMLCanvasElement,
    selection: CharBBox[]
): void {
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (selection.length === 0) return;

    const lines = groupCharsByLine(selection);
    ctx.fillStyle = 'rgba(59, 130, 246, 0.3)';
    for (const l of lines) {
        ctx.fillRect(l.x, l.y, l.w, l.h);
    }
}

/**
 * Find the word at a given PDF-point coordinate.
 * Returns the selected char bboxes for the word.
 */
export function findWordAtPoint(
    allChars: CharBBox[],
    pdfX: number,
    pdfY: number
): CharBBox[] {
    const clicked = allChars.find(c =>
        pdfX >= c.x && pdfX <= c.x + c.w &&
        pdfY >= c.y && pdfY <= c.y + c.h
    );
    if (!clicked) return [];

    const lines = groupCharsByLine(allChars);
    const line = lines.find(l =>
        l.chars && l.chars.some(lc => lc.index === clicked.index)
    );
    if (!line || !line.chars) return [];

    const sorted = [...line.chars].sort((a, b) => a.x - b.x);
    const clickedIdx = sorted.findIndex(c => c.index === clicked.index);
    if (clickedIdx === -1) return [];

    const avgWidth = sorted.reduce((sum, c) => sum + c.w, 0) / sorted.length;
    const gapThreshold = avgWidth * 2;

    let start = clickedIdx;
    while (start > 0) {
        const curr = sorted[start];
        const prev = sorted[start - 1];
        const gap = curr.x - (prev.x + prev.w);
        if (prev.char === ' ' || gap > gapThreshold) break;
        start--;
    }

    let end = clickedIdx;
    while (end < sorted.length - 1) {
        const curr = sorted[end];
        const next = sorted[end + 1];
        const gap = next.x - (curr.x + curr.w);
        if (curr.char === ' ' || gap > gapThreshold) break;
        end++;
    }

    return sorted.slice(start, end + 1).filter(c => c.char !== ' ');
}

/**
 * Find all chars in the line segment at a given PDF-point coordinate.
 */
export function findLineAtPoint(
    allChars: CharBBox[],
    pdfX: number,
    pdfY: number
): CharBBox[] {
    const lines = groupCharsByLine(allChars);
    const line = lines.find(l => {
        if (!l.chars || l.chars.length === 0) return false;
        return pdfX >= l.x && pdfX <= l.x + l.w && pdfY >= l.y - 2 && pdfY <= l.y + l.h + 2;
    });
    if (!line || !line.chars) return [];
    return line.chars.filter(c => c.char !== ' ');
}
