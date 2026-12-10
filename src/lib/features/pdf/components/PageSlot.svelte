<script lang="ts">
    /**
     * PageSlot.svelte
     * ================
     * Encapsulates one PDF page's three-layer stack:
     *   Layer 1: PDF render (SVG/bitmap injection)
     *   Layer 2: Text selection pointer capture + highlight canvas
     *   Layer 3: Annotation Canvas (WASM drawing engine)
     *
     * Used by both SinglePageView and ContinuousScrollView.
     * The `rendered` prop controls whether content is active or placeholder-only.
     */
    import { tick, createEventDispatcher } from 'svelte';
    import Canvas from '$lib/canvas/Canvas.svelte';
    import type { Tool, BackgroundConfig } from '$lib/canvas/types';
    import {
        renderPage,
        injectPdfContent,
        loadPageAnnotation,
        saveCurrentAnnotation,
    } from './pdfViewerLogic';
    import {
        groupCharsByLine,
        getClosestChar,
        renderSelectionHighlight,
        findWordAtPoint,
        findLineAtPoint,
    } from './pdfTextSelection';
    import type { CharBBox } from '$lib/ipc/clients/pdfApi';

    // ── Props ───────────────────────────────────────────────────────
    export let pdfId: string;
    export let pageNum: number;
    export let widthPts: number;
    export let heightPts: number;
    export let zoomScale: number;
    export let rendered: boolean = false;

    // Tool state — one-way down from parent
    export let tool: Tool;
    export let color: string;
    export let size: number;
    export let opacity: number = 1.0;
    export let activeTextStyle: any;
    export let textFontSize: number;

    // ── Computed ────────────────────────────────────────────────────
    const BASE_PX_PER_PT = 96 / 72;
    $: widthPx = widthPts * BASE_PX_PER_PT * zoomScale;
    $: heightPx = heightPts * BASE_PX_PER_PT * zoomScale;

    // ── Internal State ─────────────────────────────────────────────
    let canvasComponent: ReturnType<typeof Canvas> | null = null;
    let pdfRenderLayer: HTMLDivElement;
    let selectionCanvas: HTMLCanvasElement;
    let engine: any = null;
    let isDirty = false;
    let charBboxes: CharBBox[] = [];
    let activeSelection: CharBBox[] = [];
    let highlightButtonPos: { x: number; y: number } | null = null;

    // Canvas write-backs — held locally, dispatched as events
    let localSelectedColor: string | null = null;
    let localTextFontSize: number = textFontSize;

    const bgConfig: BackgroundConfig = { type: 'none', color: 'transparent', spacing: 20 };

    const dispatch = createEventDispatcher<{
        historychange: { pageNum: number; canUndo: boolean; canRedo: boolean };
        selectionChange: { pageNum: number; selectedColor: string | null };
    }>();

    // ── Exported Methods ────────────────────────────────────────────
    export function doAction(action: string) {
        canvasComponent?.doAction(action);
    }

    // ── Lifecycle: rendered toggle ──────────────────────────────────
    let prevRendered = false;

    $: if (!rendered && prevRendered && engine !== null) {
        prevRendered = false;
        tick().then(async () => {
            if (isDirty) {
                await saveCurrentAnnotation(engine, pdfId, pageNum, true);
            }
            engine = null;
            isDirty = false;
            charBboxes = [];
            activeSelection = [];
            highlightButtonPos = null;
            localSelectedColor = null;
            dispatch('destroyhistory', { pageNum });
        });
    }
    $: if (rendered && !prevRendered) {
        prevRendered = true;
    }

    // ── Engine Ready + PDF Layer ────────────────────────────────────
    function onEngineReady(eng: any) {
        engine = eng;
        canvasComponent!.setModeFinite(widthPts, heightPts);
        renderPdfLayer().then(async () => {
            try { await loadPageAnnotation(engine, pdfId, pageNum); } catch (e) { console.error('[PageSlot] annotation load failed', e); }
            engine.setTool(tool);
            engine.setColor(color);
            engine.setSize(size);
            await tick();
            canvasComponent!.fitToPage();
            canvasComponent!.syncState();
            canvasComponent!.forceRender();
        });
    }

    async function renderPdfLayer() {
        if (!pdfRenderLayer) return;
        const result = await renderPage(pdfId, pageNum);
        charBboxes = result.chars ?? [];
        injectPdfContent(pdfRenderLayer, result, widthPts, heightPts, pdfId, pageNum);
        // Setup selection canvas dimensions (PDF-point coordinate space)
        if (selectionCanvas) {
            selectionCanvas.width = widthPts;
            selectionCanvas.height = heightPts;
        }
    }

    // ── Tool State Sync ─────────────────────────────────────────────
    $: if (engine) {
        engine.setTool(tool);
        engine.setColor(color);
        engine.setSize(size);
    }

    // ── Zoom State Sync ─────────────────────────────────────────────
    $: if (engine && zoomScale) {
        tick().then(() => {
            if (canvasComponent) {
                canvasComponent.fitToPage();
                canvasComponent.syncState();
                canvasComponent.forceRender();
            }
        });
    }

    // ── History Change ──────────────────────────────────────────────
    function onHistoryChange(e: CustomEvent<{ canUndo: boolean; canRedo: boolean }>) {
        isDirty = true;
        dispatch('historychange', {
            pageNum,
            canUndo: e.detail.canUndo,
            canRedo: e.detail.canRedo,
        });
    }

    // ── Selection Color Forward ─────────────────────────────────────
    $: dispatch('selectionChange', { pageNum, selectedColor: localSelectedColor });

    // ── Text Selection Handlers ─────────────────────────────────────
    let clickCount = 0;
    let clickTimer: ReturnType<typeof setTimeout> | null = null;
    let isPointerDown = false;
    let downAnchorPDF: [number, number] | null = null;
    let dragStarted = false;

    /** Convert CSS-pixel offsetX/Y to PDF points. */
    function toPdfPt(el: HTMLElement, ox: number, oy: number): [number, number] {
        return [ox * widthPts / el.clientWidth, oy * heightPts / el.clientHeight];
    }

    function onTextPointerDown(e: PointerEvent) {
        if (tool !== 'text_select' && tool !== 'text_highlight') return;
        (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        isPointerDown = true;
        dragStarted = false;
        clickCount++;
        downAnchorPDF = toPdfPt(e.currentTarget as HTMLElement, e.offsetX, e.offsetY);
        if (clickTimer) clearTimeout(clickTimer);
        clickTimer = setTimeout(() => {
            if (dragStarted || !downAnchorPDF) return;
            if (clickCount === 1) { activeSelection = []; renderHighlight(); }
            else if (clickCount === 2) { selectWord(downAnchorPDF[0], downAnchorPDF[1]); }
            else if (clickCount >= 3) { selectLine(downAnchorPDF[0], downAnchorPDF[1]); }
            clickCount = 0;
        }, 300);
        highlightButtonPos = null;
    }

    function onTextPointerMove(e: PointerEvent) {
        if (!isPointerDown || !downAnchorPDF) return;
        if (tool !== 'text_select' && tool !== 'text_highlight') return;
        const [pdfX, pdfY] = toPdfPt(e.currentTarget as HTMLElement, e.offsetX, e.offsetY);
        const [ax, ay] = downAnchorPDF;
        if (!dragStarted && Math.abs(pdfX - ax) < 5 && Math.abs(pdfY - ay) < 5) return;
        if (!dragStarted) {
            dragStarted = true;
            if (clickTimer) { clearTimeout(clickTimer); clickTimer = null; }
            clickCount = 0;
        }
        const startChar = getClosestChar(charBboxes, ax, ay);
        const endChar = getClosestChar(charBboxes, pdfX, pdfY);
        if (startChar && endChar) {
            const s = Math.min(startChar.index, endChar.index);
            const eIdx = Math.max(startChar.index, endChar.index);
            activeSelection = charBboxes.filter(c => c.index >= s && c.index <= eIdx);
        }
        renderHighlight();
    }

    function onTextPointerUp(e: PointerEvent) {
        (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
        isPointerDown = false;
        if (dragStarted) {
            dragStarted = false;
            if (activeSelection.length > 0) {
                if (tool === 'text_highlight') {
                    createHighlightStrokes(activeSelection);
                    activeSelection = [];
                    renderHighlight();
                } else {
                    showHighlightBtn(activeSelection, e.currentTarget as HTMLElement);
                }
            }
        }
    }

    function selectWord(pdfX: number, pdfY: number) {
        activeSelection = findWordAtPoint(charBboxes, pdfX, pdfY);
        renderHighlight();
        if (activeSelection.length > 0 && tool === 'text_highlight') {
            createHighlightStrokes(activeSelection);
            activeSelection = [];
            renderHighlight();
        }
    }

    function selectLine(pdfX: number, pdfY: number) {
        activeSelection = findLineAtPoint(charBboxes, pdfX, pdfY);
        renderHighlight();
        if (activeSelection.length > 0 && tool === 'text_highlight') {
            createHighlightStrokes(activeSelection);
            activeSelection = [];
            renderHighlight();
        }
    }

    function renderHighlight() {
        if (selectionCanvas) renderSelectionHighlight(selectionCanvas, activeSelection);
    }

    function createHighlightStrokes(chars: CharBBox[]) {
        if (chars.length === 0 || !engine) return;
        const lines = groupCharsByLine(chars);
        const allObjects = engine.getAllObjects() ?? [];
        const existing: { x: number; y: number; w: number; h: number }[] = [];
        for (const obj of allObjects) {
            if (obj.object_type === 'stroke' && obj.tool === 'highlighter' && obj.outline_points?.length >= 4) {
                const pts = obj.outline_points;
                const minX = Math.min(...pts.map((p: number[]) => p[0]));
                const minY = Math.min(...pts.map((p: number[]) => p[1]));
                const maxX = Math.max(...pts.map((p: number[]) => p[0]));
                const maxY = Math.max(...pts.map((p: number[]) => p[1]));
                existing.push({ x: minX, y: minY, w: maxX - minX, h: maxY - minY });
            }
        }
        const OVERLAP_THRESHOLD = 0.7;
        const newLines = lines.filter(line => {
            for (const ex of existing) {
                const ox = Math.max(0, Math.min(line.x + line.w, ex.x + ex.w) - Math.max(line.x, ex.x));
                const oy = Math.max(0, Math.min(line.y + line.h, ex.y + ex.h) - Math.max(line.y, ex.y));
                if (line.w * line.h > 0 && (ox * oy) / (line.w * line.h) > OVERLAP_THRESHOLD) return false;
            }
            return true;
        });
        if (newLines.length === 0) return;
        const rectsCoords = new Float64Array(newLines.length * 4);
        for (let i = 0; i < newLines.length; i++) {
            rectsCoords[i * 4] = newLines[i].x;
            rectsCoords[i * 4 + 1] = newLines[i].y;
            rectsCoords[i * 4 + 2] = newLines[i].w;
            rectsCoords[i * 4 + 3] = newLines[i].h;
        }
        engine.addRectStrokes(rectsCoords, 'highlighter', JSON.stringify({ immovable: true }));
        canvasComponent?.syncState();
        isDirty = true;
        dispatch('historychange', { pageNum, canUndo: true, canRedo: false });
    }

    function showHighlightBtn(selection: CharBBox[], el: HTMLElement) {
        if (selection.length === 0) { highlightButtonPos = null; return; }
        const minX = Math.min(...selection.map(c => c.x));
        const minY = Math.min(...selection.map(c => c.y));
        const maxX = Math.max(...selection.map(c => c.x + c.w));
        const scaleX = el.clientWidth / widthPts;
        const scaleY = el.clientHeight / heightPts;
        highlightButtonPos = {
            x: ((minX + maxX) / 2) * scaleX,
            y: minY * scaleY - 8,
        };
    }

    function onHighlightBtnClick(e: PointerEvent) {
        e.stopPropagation();
        createHighlightStrokes(activeSelection);
        activeSelection = [];
        renderHighlight();
        highlightButtonPos = null;
    }
</script>

<div class="page-slot"
     style="width: {widthPx}px; height: {heightPx}px; position: relative; overflow: hidden;"
     data-page-num={pageNum}>

    {#if rendered}
        <!-- Layer 1: PDF render (SVG/bitmap injection target) -->
        <div bind:this={pdfRenderLayer} class="pdf-render-layer"
             style="width: {widthPx}px; height: {heightPx}px;"></div>

        <!-- Selection highlight canvas (PDF-point coords, CSS-scaled) -->
        <canvas bind:this={selectionCanvas} class="selection-canvas"
                style="width: {widthPx}px; height: {heightPx}px;"></canvas>

        <!-- Layer 2: Text selection pointer capture -->
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div class="text-selection-layer"
             style="width: {widthPx}px; height: {heightPx}px;
                    pointer-events: {(tool === 'text_select' || tool === 'text_highlight') ? 'auto' : 'none'};"
             on:pointerdown={onTextPointerDown}
             on:pointermove={onTextPointerMove}
             on:pointerup={onTextPointerUp}></div>

        <!-- Layer 3: Annotation Canvas -->
        <div class="canvas-layer"
             style="width: {widthPx}px; height: {heightPx}px;
                    pointer-events: {(tool === 'text_select' || tool === 'text_highlight') ? 'none' : 'auto'};">
            <Canvas
                bind:this={canvasComponent}
                {tool}
                {color}
                {size}
                {opacity}
                {activeTextStyle}
                bind:textFontSize={localTextFontSize}
                bind:selectedColor={localSelectedColor}
                pageMargin={0}
                transparentBackground={true}
                disableWheel={true}
                disableShortcuts={true}
                {bgConfig}
                {onEngineReady}
                on:historychange={onHistoryChange}
            />
        </div>

        <!-- Highlight button overlay -->
        {#if highlightButtonPos && activeSelection.length > 0 && tool === 'text_select'}
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div class="highlight-button"
                 style="left: {highlightButtonPos.x}px; top: {highlightButtonPos.y}px;"
                 on:pointerdown={onHighlightBtnClick}>
                <span style="font-size: 14px;">🖍️</span> Highlight
            </div>
        {/if}
    {/if}
</div>

<style>
    .page-slot { background: white; }
    .pdf-render-layer {
        position: absolute; top: 0; left: 0;
        pointer-events: none; overflow: hidden;
    }
    .selection-canvas {
        position: absolute; top: 0; left: 0;
        pointer-events: none;
    }
    .text-selection-layer {
        position: absolute; top: 0; left: 0;
        touch-action: none; user-select: none; z-index: 2;
    }
    .canvas-layer {
        position: absolute; top: 0; left: 0; z-index: 3;
    }
    .highlight-button {
        position: absolute;
        transform: translate(-50%, -100%);
        z-index: 100;
        display: flex; align-items: center; gap: 6px;
        background: #1e1e1e; border: 1px solid #404040;
        border-radius: 6px; padding: 6px 12px;
        color: #f5f5f5; font-size: 0.85rem;
        cursor: pointer; box-shadow: 0 4px 12px rgba(0,0,0,0.4);
    }
    .highlight-button:hover { background: #2a2a2a; }
</style>
