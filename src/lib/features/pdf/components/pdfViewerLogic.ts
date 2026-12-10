/**
 * PDF Viewer Logic Module
 * ========================
 * Extracted logic for the PDFViewer component.
 * Handles PDF loading, SVG rendering, viewport math, and annotation persistence.
 *
 * Annotation rendering uses engine.exportSvg() for committed strokes (vector)
 * and a thin canvas overlay for the in-progress active stroke only.
 */

import type { DrawingEngine } from '$lib/canvas/engine';
import type { CharBBox, PdfRenderResult } from '$lib/ipc/clients/pdfApi';
import type { Tool, RenderState } from '$lib/canvas/types';
import { renderActiveLayer } from '$lib/canvas/renderer';
import {
    openPdf,
    renderPdfPage,
    savePdfAnnotation,
    loadPdfAnnotation,
} from '$lib/ipc/clients/pdfApi';

// ── Constants ───────────────────────────────────────────────────────
export const PAGE_FIT_PADDING_PX = 48;
export const MIN_ZOOM = 0.25;
export const MAX_ZOOM = 4.0;
export const ZOOM_SENSITIVITY = 0.002;
export const BITMAP_RENDER_SCALE = 3.0;

export type PdfInteractionMode = 'draw' | 'cursor';

export interface PdfPageState {
    pdfId: string;
    pageNum: number;
    pageCount: number;
    title: string;
    pageWidthPts: number;
    pageHeightPts: number;
    chars: CharBBox[];
    renderType: 'svg' | 'bitmap';
}

export interface PdfViewport {
    offsetX: number;
    offsetY: number;
    scale: number;
}

// ── PDF Lifecycle ───────────────────────────────────────────────────

export async function openPdfFile(filePath: string): Promise<PdfPageState> {
    const meta = await openPdf(filePath);
    return {
        pdfId: meta.pdf_id,
        pageNum: 0,
        pageCount: meta.page_count,
        title: meta.title,
        pageWidthPts: 0,
        pageHeightPts: 0,
        chars: [],
        renderType: 'svg',
    };
}

export async function renderPage(
    pdfId: string,
    pageNum: number
): Promise<PdfRenderResult> {
    return renderPdfPage(pdfId, pageNum);
}

// ── Layer 1: PDF Content Injection ──────────────────────────────────

export function injectPdfContent(
    container: HTMLDivElement,
    result: PdfRenderResult,
    pageWidthPts: number,
    pageHeightPts: number,
    pdfId: string,
    pageNum: number
): void {
    container.innerHTML = '';

    if (result.render_type === 'svg') {
        const cleanPdfId = pdfId.replace(/[^a-zA-Z0-9]/g, '');
        const uid = `${cleanPdfId}-p${pageNum}-`;
        const scopedSvg = result.svg_content
            .replace(/id="([^"]+)"/g, `id="${uid}$1"`)
            .replace(/href="#([^"]+)"/g, `href="#${uid}$1"`)
            .replace(/url\(#([^)]+)\)/g, `url(#${uid}$1)`);
        
        container.innerHTML = scopedSvg;
        const svgEl = container.querySelector('svg');
        if (svgEl) {
            svgEl.style.width = '100%';
            svgEl.style.height = '100%';
            // Force viewBox to match our page dimensions so char bboxes align exactly.
            // PyMuPDF's default viewBox + xMidYMid can introduce centering offset.
            svgEl.setAttribute('viewBox', `0 0 ${pageWidthPts} ${pageHeightPts}`);
            svgEl.setAttribute('preserveAspectRatio', 'none');
        }
    } else {
        const canvas = document.createElement('canvas');
        canvas.width = pageWidthPts * BITMAP_RENDER_SCALE;
        canvas.height = pageHeightPts * BITMAP_RENDER_SCALE;
        canvas.style.width = '100%';
        canvas.style.height = '100%';
        canvas.style.display = 'block';

        const blob = new Blob([new Uint8Array(result.image_data)], { type: 'image/png' });
        const url = URL.createObjectURL(blob);
        const img = new Image();
        img.onload = () => {
            const ctx = canvas.getContext('2d');
            if (ctx) ctx.drawImage(img, 0, 0);
            URL.revokeObjectURL(url);
        };
        img.src = url;
        container.appendChild(canvas);
    }
}

// ── Layer 2: SVG Annotation (Committed Strokes) ─────────────────────

/**
 * Re-exports committed strokes as SVG from the engine and injects into the DOM div.
 * This gives resolution-independent vector strokes that scale with CSS transform.
 */
export function renderCommittedAnnotations(
    container: HTMLDivElement,
    engine: DrawingEngine,
    pageWidthPts: number,
    pageHeightPts: number
): void {
    const svgStr = engine.exportSvg(pageWidthPts, pageHeightPts);
    container.innerHTML = svgStr;
    const svgEl = container.querySelector('svg');
    if (svgEl) {
        svgEl.style.width = '100%';
        svgEl.style.height = '100%';
        svgEl.style.pointerEvents = 'none';
    }
}

// ── Layer 3: Active Stroke Canvas (In-Progress Only) ────────────────

/**
 * Sets up the active stroke canvas to match page dimensions.
 */
export function setupActiveCanvas(
    canvas: HTMLCanvasElement,
    widthPts: number,
    heightPts: number
): CanvasRenderingContext2D | null {
    const dpr = window.devicePixelRatio ?? 1;
    canvas.width = widthPts * dpr;
    canvas.height = heightPts * dpr;
    canvas.style.width = `${widthPts}px`;
    canvas.style.height = `${heightPts}px`;
    return canvas.getContext('2d');
}

/**
 * Renders only the in-progress active stroke on the overlay canvas.
 * Uses the same renderActiveLayer from the canvas renderer for consistency.
 */
export function renderActiveStroke(
    ctx: CanvasRenderingContext2D,
    activeOutline: Float64Array | null,
    activeColor: string,
    activeOpacity: number,
    activeTool: Tool,
    pageWidthPts: number,
    pageHeightPts: number,
    eraserPos: { x: number; y: number; radius: number } | null = null
): void {
    const dpr = window.devicePixelRatio ?? 1;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, pageWidthPts, pageHeightPts);

    if (!activeOutline || activeOutline.length < 4) return;

    ctx.save();
    ctx.globalAlpha = activeOpacity;
    ctx.globalCompositeOperation = activeTool === 'highlighter' ? 'multiply' : 'source-over';
    ctx.fillStyle = activeColor;
    ctx.beginPath();
    ctx.moveTo(activeOutline[0], activeOutline[1]);
    for (let i = 2; i < activeOutline.length; i += 2) {
        ctx.lineTo(activeOutline[i], activeOutline[i + 1]);
    }
    ctx.closePath();
    ctx.fill();
    ctx.restore();
}

// ── Viewport Math ───────────────────────────────────────────────────

export function computeFitScale(
    pageW: number, pageH: number,
    vpW: number, vpH: number
): number {
    const availW = vpW - PAGE_FIT_PADDING_PX * 2;
    const availH = vpH - PAGE_FIT_PADDING_PX * 2;
    if (availW <= 0 || availH <= 0) return 1;
    return Math.min(availW / pageW, availH / pageH, MAX_ZOOM);
}

export function centerPage(
    pageW: number, pageH: number,
    containerW: number, containerH: number
): PdfViewport {
    const scale = computeFitScale(pageW, pageH, containerW, containerH);
    const visW = pageW * scale;
    const visH = pageH * scale;
    return {
        offsetX: (containerW - visW) / 2,
        offsetY: (containerH - visH) / 2,
        scale,
    };
}

export function zoomAt(vp: PdfViewport, factor: number, cx: number, cy: number): PdfViewport {
    const newScale = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, vp.scale * factor));
    if (newScale === vp.scale) return vp;
    const ratio = newScale / vp.scale;
    return {
        scale: newScale,
        offsetX: cx - ratio * (cx - vp.offsetX),
        offsetY: cy - ratio * (cy - vp.offsetY),
    };
}

export function panBy(vp: PdfViewport, dx: number, dy: number): PdfViewport {
    return { ...vp, offsetX: vp.offsetX + dx, offsetY: vp.offsetY + dy };
}

export function screenToPdfPt(
    clientX: number, clientY: number,
    containerRect: DOMRect, vp: PdfViewport
): { x: number; y: number } {
    const cx = clientX - containerRect.left;
    const cy = clientY - containerRect.top;
    return {
        x: (cx - vp.offsetX) / vp.scale,
        y: (cy - vp.offsetY) / vp.scale,
    };
}

// ── Annotation Persistence ──────────────────────────────────────────

export async function saveCurrentAnnotation(
    engine: DrawingEngine | null,
    pdfId: string,
    pageNum: number,
    forceSave: boolean = false
): Promise<void> {
    if (!engine) return;
    const serialized = engine.serialize();
    if (forceSave || serialized) {
        try {
            console.log("Saving annotation for", pdfId, "page", pageNum);
            await savePdfAnnotation(pdfId, pageNum, serialized);
        } catch (e) {
            console.error('Failed to save PDF annotation:', e);
        }
    }
}

export async function loadPageAnnotation(
    engine: DrawingEngine,
    pdfId: string,
    pageNum: number
): Promise<void> {
    try {
        const data = await loadPdfAnnotation(pdfId, pageNum);
        console.log('[PDFViewerLogic] loadPageAnnotation:', { pdfId, pageNum, hasData: !!data, dataLength: data?.length ?? 0 });
        if (data) {
            engine.deserialize(data);
            const objCount = engine.getAllObjects()?.length ?? 0;
            console.log('[PDFViewerLogic] After deserialize:', { objCount });
        }
    } catch (e) {
        console.error('Failed to load PDF annotation:', e);
    }
}
