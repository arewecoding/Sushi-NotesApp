/**
 * PDF API Client
 * ================
 * Typed wrappers for all PDF-related IPC commands.
 * Components call these — never raw pyInvoke.
 */

import { canvasInvoke } from './canvasApi';

// ── Response Types ──────────────────────────────────────────────────

export interface PdfOpenResult {
    pdf_id: string;
    page_count: number;
    title: string;
}

export interface CharBBox {
    char: string;
    x: number;
    y: number;
    w: number;
    h: number;
    index: number;
}

/** SVG render result — resolution-independent, CSS-scalable. */
export interface PdfRenderSvg {
    render_type: "svg";
    svg_content: string;
    page_width_pts: number;
    page_height_pts: number;
    chars: CharBBox[];
}

/** Bitmap fallback for image-heavy pages. */
export interface PdfRenderBitmap {
    render_type: "bitmap";
    image_data: number[];
    page_width_pts: number;
    page_height_pts: number;
    chars: CharBBox[];
}

/** Discriminated union — check render_type to determine content format. */
export type PdfRenderResult = PdfRenderSvg | PdfRenderBitmap;

// ── IPC Wrappers ────────────────────────────────────────────────────

export async function openPdf(path: string): Promise<PdfOpenResult> {
    return canvasInvoke<PdfOpenResult>('open_pdf_cmd', { path });
}

/** Render a page — no scale parameter, SVG is resolution-independent. */
export async function renderPdfPage(
    pdfId: string,
    pageNum: number
): Promise<PdfRenderResult> {
    return canvasInvoke<PdfRenderResult>('render_pdf_page_cmd', {
        pdfId,
        pageNum,
    });
}

export async function savePdfAnnotation(
    pdfId: string,
    pageNum: number,
    annotationData: string
): Promise<void> {
    await canvasInvoke('save_pdf_annotation_cmd', {
        pdfId,
        pageNum,
        annotationData,
    });
}

export async function loadPdfAnnotation(
    pdfId: string,
    pageNum: number
): Promise<string | null> {
    const result = await canvasInvoke<{ annotation_data: string | null }>(
        'load_pdf_annotation_cmd',
        { pdfId, pageNum }
    );
    return result.annotation_data;
}

export async function closePdf(pdfId: string): Promise<void> {
    await canvasInvoke('close_pdf_cmd', { pdfId });
}

// ── Phase 13.5: Continuous Scroll Support ───────────────────────────

/** Page dimensions in PDF points (72pt/inch). */
export interface PageSize {
    page_num: number;
    width_pts: number;
    height_pts: number;
}

/** Return all page dimensions without rendering. Fast. */
export async function getPdfPageSizes(pdfId: string): Promise<PageSize[]> {
    const result = await canvasInvoke<{ sizes: PageSize[] }>(
        'get_pdf_page_sizes_cmd',
        { pdfId }
    );
    return result.sizes;
}
