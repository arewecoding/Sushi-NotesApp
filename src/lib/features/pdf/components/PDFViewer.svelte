<script lang="ts">
    /**
     * PDFViewer.svelte
     * =================
     * Embeds the exact `Canvas` and `CanvasToolbar` components to ensure 100% parity
     * with the standalone Canvas features (text selection, shapes, vectorized strokes, all tools).
     * 
     * The PDF page is rendered as an SVG layer sitting directly behind the canvas.
     * We synchronize the SVG layer's CSS transform with the Canvas engine's viewport
     * to keep it perfectly aligned during pan and zoom.
     */
    import { onMount, onDestroy, tick } from 'svelte';
    import Canvas from '$lib/canvas/Canvas.svelte';
    import CanvasToolbar from '$lib/canvas/CanvasToolbar.svelte';
    import type { Tool, BackgroundConfig } from '$lib/canvas/types';
    import { DEFAULTS } from '$lib/canvas/config';
    import {
        type PdfPageState,
        openPdfFile,
        renderPage,
        injectPdfContent,
        loadPageAnnotation,
    } from './pdfViewerLogic';
    import ContextMenu from '$lib/shared/components/ContextMenu.svelte';
    import ContinuousScrollView from './ContinuousScrollView.svelte';
    import { pdfNavState } from "$lib/features/pdf/pdfNavStore";
    import { registerBeforeSwitchHook, unregisterBeforeSwitchHook } from '$lib/app/state/viewStore';
    import { registerFlushStart, registerFlushComplete } from '$lib/app/state/flushRegistry';
    import { savePdfAnnotation, getPdfPageSizes, type PageSize } from '$lib/ipc/clients/pdfApi';
    import { setupShortcuts } from '$lib/canvas/shortcuts';

    let { filePath }: { filePath: string } = $props();

    // ── PDF State ───────────────────────────────────────────────────
    let pageState = $state<PdfPageState | null>(null);
    let isLoading = $state(true);
    let loadError = $state<string | null>(null);
    let isDirty = false; // Tracks whether annotations changed since last save
    let isInitialRenderComplete = false;
    let isLoadingPage = false; // Guard to prevent auto-save during page transitions
    let isPDFViewerMounted = false; // Guard for global event handlers
    let cleanupShortcuts: () => void;
    let currentZoom = 1; // Plain var — NOT $state to avoid reactivity loops
    const RESIZE_DEBOUNCE_MS = 150;

    // ── Phase 13.5: View Mode State ─────────────────────────────────
    let viewMode: 'single_page' | 'continuous' = $state('continuous');
    let pageSizes: PageSize[] = $state([]);
    let zoomScaleContinuous: number = $state(1.0);
    let continuousViewRef: ReturnType<typeof ContinuousScrollView> | null = null;
    
    // ── Canvas Parity State ─────────────────────────────────────────
    let tool: Tool = $state('pen');
    let color: string = $state(DEFAULTS.COLOR);
    let size: number = $state(DEFAULTS.STROKE_SIZE);
    let textFontSize: number = $state(DEFAULTS.FONT_SIZE);
    // Background is completely transparent inside the canvas to show the PDF underneath
    let bgConfig: BackgroundConfig = $state({ type: 'none', color: 'transparent', spacing: 20 });
    let activeTextStyle = $state({
        fontFamily: DEFAULTS.FONT_FAMILY as string,
        fontSize: DEFAULTS.FONT_SIZE as number,
        fontWeight: DEFAULTS.FONT_WEIGHT as number,
        fontStyle: DEFAULTS.FONT_STYLE as string,
        color: DEFAULTS.COLOR as string,
    });

    let canUndo = $state(false);
    let canRedo = $state(false);
    let selectedColor: string | null = $state(null);

    // ── Engine & Refs ───────────────────────────────────────────────
    let canvasComponent: ReturnType<typeof Canvas> | null = $state(null);
    let engine: any = null; // Plain variable — NOT $state (breaks rAF reads)
    
    let pdfRenderLayer = $state<HTMLDivElement>(undefined!);
    let pageWidthPts = $state(0);
    let pageHeightPts = $state(0);

    // Viewport sync
    let zoomLevel = $state(1.0);
    let panOffset = $state({ x: 0, y: 0 });
    let transformStr = $state('translate(0px, 0px) scale(1)');
    // Text Selection Overlays
    let workspaceNode = $state<HTMLDivElement | null>(null);
    let textSelectionLayer = $state<HTMLDivElement | null>(null);
    let selectionCanvas = $state<HTMLCanvasElement | null>(null);
    let debugMode = $state(false);

    // Selection State
    let isSelecting = false;
    let isDragging = false;
    let selectionAnchorPDF: [number, number] | null = null;
    let activeSelection = $state<import('$lib/ipc/clients/pdfApi').CharBBox[]>([]);
    let contextMenuParams = $state<{x: number, y: number} | null>(null);

    function getContextMenuItems() {
        if (!contextMenuParams) return [];
        return [
            {
                label: "Copy Text",
                icon: "📄",
                action: async () => {
                    if (activeSelection.length > 0) {
                        const text = activeSelection.map(c => c.char).join("");
                        await navigator.clipboard.writeText(text);
                        activeSelection = [];
                        renderSelectionHighlight();
                    }
                }
            },
            {
                label: "Highlight",
                icon: "🖍️",
                action: () => {
                    createHighlightStrokes(activeSelection);
                    activeSelection = [];
                    renderSelectionHighlight();
                }
            }
        ];
    }

    let highlightButtonPos = $state<{x: number, y: number} | null>(null);

    function showHighlightButton(selection: import('$lib/ipc/clients/pdfApi').CharBBox[]) {
        if (!engine || selection.length === 0) {
            highlightButtonPos = null;
            return;
        }
        const [tx, ty, scale] = engine.getViewport();
        const minX = Math.min(...selection.map(c => c.x));
        const minY = Math.min(...selection.map(c => c.y));
        const maxX = Math.max(...selection.map(c => c.x + c.w));
        
        highlightButtonPos = {
            x: ((minX + maxX) / 2) * scale + tx,
            y: minY * scale + ty
        };
    }

    function createHighlightStrokes(chars: import('$lib/ipc/clients/pdfApi').CharBBox[]) {
        if (chars.length === 0 || !engine) return;
        
        const lines = groupCharsByLine(chars);
        
        // Get existing highlight strokes to prevent double-highlighting
        const allObjects = engine.getAllObjects() ?? [];
        const existingHighlights: {x: number, y: number, w: number, h: number}[] = [];
        for (const obj of allObjects) {
            if (obj.object_type === 'stroke' && obj.tool === 'highlighter' && obj.outline_points?.length >= 4) {
                const pts = obj.outline_points;
                const minX = Math.min(...pts.map((p: number[]) => p[0]));
                const minY = Math.min(...pts.map((p: number[]) => p[1]));
                const maxX = Math.max(...pts.map((p: number[]) => p[0]));
                const maxY = Math.max(...pts.map((p: number[]) => p[1]));
                existingHighlights.push({ x: minX, y: minY, w: maxX - minX, h: maxY - minY });
            }
        }
        
        // Filter out lines that overlap substantially with existing highlights
        const OVERLAP_THRESHOLD = 0.7; // 70% overlap = already highlighted
        const newLines = lines.filter(line => {
            for (const existing of existingHighlights) {
                const overlapX = Math.max(0, Math.min(line.x + line.w, existing.x + existing.w) - Math.max(line.x, existing.x));
                const overlapY = Math.max(0, Math.min(line.y + line.h, existing.y + existing.h) - Math.max(line.y, existing.y));
                const overlapArea = overlapX * overlapY;
                const lineArea = line.w * line.h;
                if (lineArea > 0 && overlapArea / lineArea > OVERLAP_THRESHOLD) {
                    return false; // Already highlighted
                }
            }
            return true;
        });
        
        if (newLines.length === 0) return; // All already highlighted
        
        const rectsCoords = new Float64Array(newLines.length * 4);
        
        for (let i = 0; i < newLines.length; i++) {
            const line = newLines[i];
            rectsCoords[i * 4] = line.x;
            rectsCoords[i * 4 + 1] = line.y;
            rectsCoords[i * 4 + 2] = line.w;
            rectsCoords[i * 4 + 3] = line.h;
        }

        engine.addRectStrokes(rectsCoords, "highlighter", JSON.stringify({ immovable: true }));
        canvasComponent?.syncState();
        
        isDirty = true;
        flushAnnotationSave();
    }
    
    // Coordinate conversion
    function screenToPDFSpace(screenX: number, screenY: number): [number, number] {
        if (!engine || !workspaceNode) return [0, 0];
        const rect = workspaceNode.getBoundingClientRect();
        // Convert raw screen coords to canvas-local coords before applying inverted transform
        const localX = screenX - rect.left;
        const localY = screenY - rect.top;
        const [tx, ty, scale] = engine.getViewport();
        const pdfX = (localX - tx) / scale;
        const pdfY = (localY - ty) / scale;
        return [pdfX, pdfY];
    }

    // ── Flush helpers ────────────────────────────────────────────────
    async function flushAnnotationSave(force = false) {
        if (!isDirty && !force) return;
        if (!engine || !pageState) return;

        const annotationData = engine.serialize();
        if (!annotationData) return;

        const objCount = engine.getAllObjects()?.length ?? 0;
        registerFlushStart();
        try {
            console.log("[PDFViewer] Flushing annotation:", pageState.pdfId, "page", pageState.pageNum, "objects:", objCount, "dataLen:", annotationData.length);
            await savePdfAnnotation(pageState.pdfId, pageState.pageNum, annotationData);
            isDirty = false;
        } catch (e) {
            console.error("[PDFViewer] Flush annotation save failed:", e);
        } finally {
            registerFlushComplete();
        }
    }

    /** Called from both onEngineReady and onMount completion.
     *  Fires loadAndRenderPage exactly once when ALL dependencies are ready. */
    function tryInitialRender() {
        if (!engine || !pageState || isInitialRenderComplete) return;
        isInitialRenderComplete = true;
        loadAndRenderPage(pageState.pageNum, true);
    }

    function handleBeforeClose() {
        flushAnnotationSave(true);
    }

    // ── Lifecycle ───────────────────────────────────────────────────
    
    /** Push current page/zoom state to the shared Svelte store (non-reactive push). */
    function updateNavStore() {
        if (!pageState) {
            pdfNavState.set(null);
            return;
        }
        const isContinuous = viewMode === 'continuous';
        pdfNavState.set({
            pageNum: pageState.pageNum,
            pageCount: pageState.pageCount,
            goNext: nextPage,
            goPrev: prevPage,
            goToPage: isContinuous
                ? (n: number) => { if (pageState) { pageState = { ...pageState, pageNum: n }; } continuousViewRef?.scrollToPage(n); updateNavStore(); }
                : goToPage,
            fitToPage: isContinuous ? () => setZoomContinuous(fitToWidthContinuous()) : fitToPage,
            fitToWidth: isContinuous ? () => setZoomContinuous(fitToWidthContinuous()) : fitToWidth,
            zoomLevel: isContinuous ? zoomScaleContinuous : zoomLevel,
            setZoom: isContinuous ? setZoomContinuous : setZoomLevel,
            viewMode,
            toggleViewMode,
        });
    }

    function updateTransform() {
        transformStr = `translate(${panOffset.x}px, ${panOffset.y}px) scale(${zoomLevel})`;
        if (canvasComponent) {
            // Use the Canvas component's setViewport export — this atomically
            // updates the engine, the component's internal currentViewport,
            // and marks the render state dirty so annotations scale correctly.
            canvasComponent.setViewport(panOffset.x, panOffset.y, zoomLevel);
            canvasComponent.forceRender();
        }
        highlightButtonPos = null;
        contextMenuParams = null;
        pdfNavState.update(s => s ? { ...s, zoomLevel } : s);
    }

    function applyZoom(delta: number, originX: number, originY: number) {
        const newZoom = Math.min(4.0, Math.max(0.1, zoomLevel * delta));
        const factor = newZoom / zoomLevel;
        panOffset.x = originX - factor * (originX - panOffset.x);
        panOffset.y = originY - factor * (originY - panOffset.y);
        zoomLevel = newZoom;
        updateTransform();
    }

    function setZoomLevel(newZoom: number) {
        const clamped = Math.min(4.0, Math.max(0.1, newZoom));
        if (workspaceNode) {
            const centerX = workspaceNode.clientWidth / 2;
            const centerY = workspaceNode.clientHeight / 2;
            applyZoom(clamped / zoomLevel, centerX, centerY);
        }
    }

    function panBy(dx: number, dy: number) {
        panOffset.x += dx;
        panOffset.y += dy;
        updateTransform();
    }

    const wheelHandler = (e: WheelEvent) => {
        if (!isPDFViewerMounted) return;
        
        // Phase 13.5: In continuous mode, let the browser and ContinuousScrollView handle the scroll natively.
        if (viewMode === 'continuous') return;

        e.preventDefault();
        
        if (e.ctrlKey || e.metaKey) {
            // Zoom centered on cursor — trackpad pinch also fires this path
            const delta = e.deltaY > 0 ? 0.9 : 1.1;
            applyZoom(delta, e.clientX, e.clientY);
        } else {
            // Pan
            panBy(-e.deltaX, -e.deltaY);
        }
    };

    onMount(async () => {
        isPDFViewerMounted = true;
        // Global wheel handler intercept trackpad pinch and prevent default zooming
        window.addEventListener("wheel", wheelHandler, { passive: false });

        cleanupShortcuts = setupShortcuts(null as any, (actionEvent) => {
            const detail = (actionEvent as CustomEvent<any>).detail;
            if (detail && typeof detail.type === 'string') {
                if (detail.type === 'tool' && detail.tool) {
                    tool = detail.tool;
                } else {
                    // Forward types like undo, redo, clear to the string-based onAction
                    onAction(new CustomEvent('action', { detail: detail.type }));
                }
            } else if (typeof detail === 'string') {
                onAction(new CustomEvent('action', { detail }));
            }
        });

        window.addEventListener("keydown", (e) => {
            if (!isPDFViewerMounted) return;
            if (e.ctrlKey && e.key === "0") {
                e.preventDefault();
                fitToPage();
            }
            if (e.ctrlKey && e.key === "=") {
                e.preventDefault();
                setZoomLevel(zoomLevel * 1.1);
            }
            if (e.ctrlKey && e.key === "-") {
                e.preventDefault();
                setZoomLevel(zoomLevel * 0.9);
            }
        });

        // Register pre-switch hook so annotations save BEFORE the view changes
        registerBeforeSwitchHook(() => flushAnnotationSave(true));

        // Listen for app close signal from +layout.svelte
        window.addEventListener('sushi:beforeclose', handleBeforeClose);

        try {
            pageState = await openPdfFile(filePath);
            isLoading = false;

            // Phase 13.5: load page sizes for continuous scroll layout
            pageSizes = await getPdfPageSizes(pageState.pdfId);
            zoomScaleContinuous = fitToWidthContinuous();

            // Python finished — engine may or may not be ready yet
            if (viewMode === 'single_page') {
                tryInitialRender();
            }
            updateNavStore();
        } catch (e) {
            loadError = String(e);
            isLoading = false;
        }
    });

    onDestroy(() => {
        isPDFViewerMounted = false;
        window.removeEventListener("wheel", wheelHandler);
        window.removeEventListener('sushi:beforeclose', handleBeforeClose);
        if (cleanupShortcuts) cleanupShortcuts();
        unregisterBeforeSwitchHook();
        pdfNavState.set(null);
    });

    $effect(() => {
        if (!workspaceNode) return;
        
        let resizeTimer: ReturnType<typeof setTimeout> | null = null;
        const handleResize = () => {
            if (!isInitialRenderComplete) return;
            if (resizeTimer) clearTimeout(resizeTimer);
            resizeTimer = setTimeout(() => {
                fitToPage();
            }, RESIZE_DEBOUNCE_MS);
        };
        
        window.addEventListener('resize', handleResize);
        
        return () => {
            window.removeEventListener('resize', handleResize);
            if (resizeTimer) clearTimeout(resizeTimer);
        };
    });

    // ── Actions ─────────────────────────────────────────────────────
    function onAction(event: CustomEvent<string>) {
        const action = event.detail;
        if (
            action === 'undo' || action === 'redo' ||
            action.startsWith('color:') ||
            action.startsWith('select:') ||
            action.startsWith('textstyle:')
        ) {
            if (viewMode === 'continuous') {
                continuousViewRef?.doAction(action);
            } else {
                canvasComponent?.doAction(action);
            }
        }
    }

    function handleHistoryChange(e: CustomEvent<{canUndo: boolean, canRedo: boolean}>) {
        if (isLoadingPage) return;
        
        canUndo = e.detail.canUndo;
        canRedo = e.detail.canRedo;
        if (canvasComponent) {
            canvasComponent.syncState();
            canvasComponent.forceRender();
        }
        isDirty = true;
        flushAnnotationSave();
    }

    function onEngineReady(eng: any) {
        engine = eng;
        setupSelectionHandlers();
        // WASM finished — pageState may or may not be ready yet
        tryInitialRender();
    }

    function setupSelectionHandlers() {
        if (!textSelectionLayer) {
            requestAnimationFrame(setupSelectionHandlers);
            return;
        }
        
        let clickCount = 0;
        let clickTimer: ReturnType<typeof setTimeout> | null = null;
        let isPointerDown = false;
        let downAnchorPDF: [number, number] | null = null;
        let dragStarted = false;

        textSelectionLayer.addEventListener("wheel", (e) => {
            e.preventDefault();
            // Manually dispatch to the document handler logic since pointer-events:auto can intercept
            if (e.ctrlKey || e.metaKey) {
                const delta = e.deltaY > 0 ? 0.9 : 1.1;
                applyZoom(delta, e.clientX, e.clientY);
            } else {
                panBy(-e.deltaX, -e.deltaY);
            }
        }, { passive: false });

        textSelectionLayer.addEventListener("pointerdown", (e) => {
            if (tool !== "text_select" && tool !== "text_highlight") return;
            textSelectionLayer!.setPointerCapture(e.pointerId);
            
            isPointerDown = true;
            dragStarted = false;
            
            clickCount++;
            downAnchorPDF = [e.offsetX, e.offsetY];

            if (clickTimer) clearTimeout(clickTimer);

            clickTimer = setTimeout(() => {
                // If they are actively dragging, ignore the click timer!
                if (dragStarted || !downAnchorPDF) return;
                
                if (clickCount === 1) {
                    // Normal single click selects nothing immediately, but clears selection
                    activeSelection = [];
                    renderSelectionHighlight();
                } else if (clickCount === 2) {
                    activeSelection = [];
                    selectWord(downAnchorPDF[0], downAnchorPDF[1]);
                } else if (clickCount >= 3) {
                    activeSelection = [];
                    selectLineAt(downAnchorPDF[0], downAnchorPDF[1]);
                }
                clickCount = 0;
            }, 300);
            
            contextMenuParams = null;
            highlightButtonPos = null;
        });

        textSelectionLayer.addEventListener("pointermove", (e) => {
            if (!isPointerDown || !downAnchorPDF) return;
            if (tool !== "text_select" && tool !== "text_highlight") return;

            const pdfX = e.offsetX;
            const pdfY = e.offsetY;
            const ax = downAnchorPDF[0];
            const ay = downAnchorPDF[1];
            
            const dx = Math.abs(pdfX - ax);
            const dy = Math.abs(pdfY - ay);
            
            if (!dragStarted && dx < 5 && dy < 5) return;

            // They broke the threshold! It's a drag.
            if (!dragStarted) {
                dragStarted = true;
                if (clickTimer) {
                    clearTimeout(clickTimer);
                    clickTimer = null;
                }
                clickCount = 0;
            }

            const startChar = getClosestChar(ax, ay);
            const endChar = getClosestChar(pdfX, pdfY);
            
            if (startChar && endChar && pageState) {
                const s = Math.min(startChar.index, endChar.index);
                const e_id = Math.max(startChar.index, endChar.index);
                activeSelection = pageState.chars.slice(s, e_id + 1);
            }
            renderSelectionHighlight();
        });

        textSelectionLayer.addEventListener("pointerup", (e) => {
            textSelectionLayer!.releasePointerCapture(e.pointerId);
            isPointerDown = false;
            
            if (dragStarted) {
                dragStarted = false;
                
                if (activeSelection.length > 0) {
                    if (tool === "text_highlight") {
                        createHighlightStrokes(activeSelection);
                        activeSelection = [];
                        renderSelectionHighlight();
                    } else {
                        contextMenuParams = { x: e.clientX, y: e.clientY };
                        showHighlightButton(activeSelection);
                    }
                }
            } else {
                // Not a drag. Let the clickTimer handle the click count logic.
            }
        });

        textSelectionLayer.addEventListener("pointercancel", () => {
            isPointerDown = false;
            dragStarted = false;
            downAnchorPDF = null;
            if (clickTimer) {
                clearTimeout(clickTimer);
                clickTimer = null;
            }
            clickCount = 0;
        });
    }

    function selectWord(pdfX: number, pdfY: number) {
        if (!pageState) return;
        const bboxes = pageState.chars;
        const clicked = bboxes.find(c =>
            pdfX >= c.x && pdfX <= c.x + c.w &&
            pdfY >= c.y && pdfY <= c.y + c.h
        );
        if (!clicked) return;
        
        const lines = groupCharsByLine(bboxes);
        // Find the line segment containing the clicked char
        const line = lines.find(l => l.chars && l.chars.some((lc: any) => lc.index === clicked.index));
        if (!line || !line.chars) return;
        
        // Work within the line segment's chars only
        const sorted = [...line.chars].sort((a: any, b: any) => a.x - b.x);
        const clickedIdx = sorted.findIndex((c: any) => c.index === clicked.index);
        if (clickedIdx === -1) return;
        
        const avgWidth = sorted.reduce((sum: number, c: any) => sum + c.w, 0) / sorted.length;
        const gapThreshold = avgWidth * 2;
        
        let start = clickedIdx;
        while (start > 0) {
            const curr = sorted[start];
            const prev = sorted[start - 1];
            const gap = curr.x - (prev.x + prev.w);
            if (prev.char === " " || gap > gapThreshold) break;
            start--;
        }
        
        let end = clickedIdx;
        while (end < sorted.length - 1) {
            const curr = sorted[end];
            const next = sorted[end + 1];
            const gap = next.x - (curr.x + curr.w);
            if (curr.char === " " || gap > gapThreshold) break;
            end++;
        }
        
        activeSelection = sorted.slice(start, end + 1).filter((c: any) => c.char !== " ");
        renderSelectionHighlight();
        if (tool === "text_highlight") {
            createHighlightStrokes(activeSelection);
            activeSelection = [];
            renderSelectionHighlight();
        } else {
            showHighlightButton(activeSelection);
        }
    }

    function selectLineAt(pdfX: number, pdfY: number) {
        if (!pageState) return;
        const bboxes = pageState.chars;
        const lines = groupCharsByLine(bboxes);
        // Find the specific column-aware line segment at the click point
        const line = lines.find(l => {
            if (!l.chars || l.chars.length === 0) return false;
            return pdfX >= l.x && pdfX <= l.x + l.w && pdfY >= l.y - 2 && pdfY <= l.y + l.h + 2;
        });
        if (!line || !line.chars) return;
        
        activeSelection = line.chars.filter((c: any) => c.char !== " ");
        renderSelectionHighlight();
        if (tool === "text_highlight") {
            createHighlightStrokes(activeSelection);
            activeSelection = [];
            renderSelectionHighlight();
        } else {
            showHighlightButton(activeSelection);
        }
    }


    function getCharsAtPoint(pdfX: number, pdfY: number) {
        if (!pageState) return [];
        return pageState.chars.filter(c =>
            pdfX >= c.x &&
            pdfX <= c.x + c.w &&
            pdfY >= c.y &&
            pdfY <= c.y + c.h
        );
    }

    function getClosestChar(pdfX: number, pdfY: number) {
        if (!pageState || pageState.chars.length === 0) return null;
        
        let bestDist = Infinity;
        let bestChar = null;
        
        for (const c of pageState.chars) {
            let dx = 0;
            let dy = 0;
            
            if (pdfX < c.x) dx = c.x - pdfX;
            else if (pdfX > c.x + c.w) dx = pdfX - (c.x + c.w);
            
            if (pdfY < c.y) dy = c.y - pdfY;
            else if (pdfY > c.y + c.h) dy = pdfY - (c.y + c.h);
            
            // Apply a slight penalty to Y distance to favor horizontal text line snapping
            const dist = dx * dx + (dy * dy * 2.5);
            if (dist < bestDist) {
                bestDist = dist;
                bestChar = c;
            }
        }
        return bestChar;
    }

    const COLUMN_GAP_THRESHOLD = 20; // PDF points — expose for tuning

    function groupCharsByLine(chars: import('$lib/ipc/clients/pdfApi').CharBBox[], yThreshold = 3, xGapThreshold = COLUMN_GAP_THRESHOLD) {
        if (chars.length === 0) return [];

        // First pass — group by Y proximity
        const sorted = [...chars].sort((a, b) =>
            Math.abs(a.y - b.y) < yThreshold ? a.x - b.x : a.y - b.y
        );

        const yGroups: typeof chars[] = [[sorted[0]]];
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
        const result: typeof chars[] = [];
        for (const group of yGroups) {
            const sortedByX = [...group].sort((a, b) => a.x - b.x);
            const segments: typeof chars[] = [[sortedByX[0]]];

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

        // Convert grouped chars to standard Line objects for legacy compatibility
        return result.map(segment => {
            const minX = Math.min(...segment.map(c => c.x));
            const minY = Math.min(...segment.map(c => c.y));
            const maxX = Math.max(...segment.map(c => c.x + c.w));
            const maxY = Math.max(...segment.map(c => c.y + c.h));
            return {
                x: minX,
                y: minY,
                w: maxX - minX,
                h: maxY - minY,
                chars: segment
            };
        });
    }

    function renderSelectionHighlight() {
        if (!selectionCanvas) return;
        const ctx = selectionCanvas.getContext("2d")!;
        ctx.clearRect(0, 0, selectionCanvas.width, selectionCanvas.height);
        
        if (activeSelection.length === 0) return;
        
        const lines = groupCharsByLine(activeSelection);
        ctx.fillStyle = "rgba(59, 130, 246, 0.3)";
        for (const l of lines) {
            ctx.fillRect(l.x, l.y, l.w, l.h);
        }
    }

    function startViewportSync() {}

    // ── Page Loading ────────────────────────────────────────────────
    async function loadAndRenderPage(pageNum: number, isInitialLoad = false) {
        if (!pageState || !engine || !canvasComponent) {
            console.warn('[PDFViewer] loadAndRenderPage aborted — missing deps:',
                { pageState: !!pageState, engine: !!engine, canvasComponent: !!canvasComponent });
            return;
        }

        try {
            // 1. Force-save current page annotation before switching
            // Skip this if it's the very first time the component is rendering,
            // otherwise we will overwrite the existing page 0 annotations with our blank engine state!
            if (!isInitialLoad) {
                await flushAnnotationSave(true);
            }

            // 2. Load PDF page content (SVG/Bitmap)
            const result = await renderPage(pageState.pdfId, pageNum);
            const w = result.page_width_pts;
            const h = result.page_height_pts;

            pageState = {
                ...pageState,
                pageNum,
                chars: result.chars,
            };

            // Update page dimensions EARLY so the wrapper div gets sized
            pageWidthPts = w;
            pageHeightPts = h;

            // Inject SVG/Bitmap
            if (pdfRenderLayer) {
                injectPdfContent(pdfRenderLayer, result, w, h);
            }

            // Setup Selection Canvas
            if (selectionCanvas) {
                selectionCanvas.width = w;
                selectionCanvas.height = h;
                selectionCanvas.style.width = '100%';
                selectionCanvas.style.height = '100%';
            }

            // 3. Clear and load annotations
            isLoadingPage = true;
            canvasComponent.clearEngine();

            try {
                await loadPageAnnotation(engine, pageState.pdfId, pageNum);
            } catch (e) {
                console.error('[PDFViewer] Failed loading page annotations', e);
            }

            // 4. Re-apply finite mode AFTER deserialize — engine.deserialize()
            // overwrites self.mode with whatever was serialized. We must force
            // the mode back to Finite with THIS page's dimensions.
            canvasComponent.setModeFinite(w, h);

            // Re-sync tool state — engine.clear() + deserialize reset these
            engine.setTool(tool);
            engine.setColor(color);
            engine.setSize(size);

            // Wait for Svelte to apply the new pageWidthPts/pageHeightPts to the DOM
            // before fitToPage calculates the view scale via bounding rects.
            await tick();
            await tick(); // Double tick for Svelte + browser layout to settle

            // Center nicely — use rAF to guarantee the browser has laid out
            // the new page dimensions before we compute the centering transform.
            await new Promise<void>(resolve => requestAnimationFrame(() => resolve()));
            fitToPage(); 
            // no longer using canvasComponent.fitToPage() directly as JS syncs it
            canvasComponent.syncState();
            canvasComponent.forceRender();
            updateNavStore();

            console.log('[PDFViewer] Page rendered:', { pageNum, w, h });
        } catch (err) {
            console.error('[PDFViewer] loadAndRenderPage CRASHED:', err);
        } finally {
            isLoadingPage = false;
        }
    }

    async function goToPage(n: number) {
        if (!pageState || n < 0 || n >= pageState.pageCount) return;
        await loadAndRenderPage(n);
    }
    
    function prevPage() { if (pageState) goToPage(pageState.pageNum - 1); }
    function nextPage() { if (pageState) goToPage(pageState.pageNum + 1); }
    function fitToPage() {
        if (!workspaceNode) return;
        const padding = 48;
        const scaleX = (workspaceNode.clientWidth - padding * 2) / pageWidthPts;
        const scaleY = (workspaceNode.clientHeight - padding * 2) / pageHeightPts;
        const newZoom = Math.min(scaleX, scaleY);
        zoomLevel = newZoom;
        panOffset.x = (workspaceNode.clientWidth - pageWidthPts * newZoom) / 2;
        panOffset.y = padding;
        updateTransform();
        updateNavStore();
    }

    function fitToWidth() {
        if (!workspaceNode) return;
        const padding = 48;
        const newZoom = (workspaceNode.clientWidth - padding * 2) / pageWidthPts;
        zoomLevel = newZoom;
        panOffset.x = padding;
        panOffset.y = 32;
        updateTransform();
        updateNavStore();
    }

    // ── Phase 13.5: Continuous Mode Helpers ──────────────────────────

    function fitToWidthContinuous(): number {
        const containerWidth = (workspaceNode?.clientWidth ?? 800) - 48;
        const maxWidthPts = pageSizes.length > 0
            ? Math.max(...pageSizes.map(p => p.width_pts))
            : 595;
        return Math.max(0.25, Math.min(4.0, containerWidth / (maxWidthPts * (96 / 72))));
    }

    async function setZoomContinuous(newZoom: number) {
        const clamped = Math.max(0.25, Math.min(4.0, newZoom));
        continuousViewRef?.beforeZoomChange();
        zoomScaleContinuous = clamped;
        await tick();
        continuousViewRef?.afterZoomChange();
        updateNavStore();
    }

    function toggleViewMode() {
        if (viewMode === 'continuous') {
            // Reset state so the freshly mounted Canvas triggers a full render
            isInitialRenderComplete = false;
            engine = null;
            viewMode = 'single_page';
            // The new Canvas component will fire onEngineReady → tryInitialRender
            // automatically once Svelte mounts it, so no explicit call needed.
        } else {
            const pageToScrollTo = pageState?.pageNum ?? 0;
            viewMode = 'continuous';
            tick().then(() => continuousViewRef?.scrollToPage(pageToScrollTo));
        }
        updateNavStore();
    }

    function onCurrentPageChange(e: CustomEvent<number>) {
        if (pageState) {
            pageState = { ...pageState, pageNum: e.detail };
        }
        updateNavStore();
    }

    function onHistoryChangeFromView(e: CustomEvent) {
        const { canUndo: u, canRedo: r } = e.detail;
        canUndo = u;
        canRedo = r;
    }

    function onSelectionChangeFromView(e: CustomEvent) {
        selectedColor = e.detail.selectedColor;
    }

    function onZoomChangeFromView(e: CustomEvent<number>) {
        setZoomContinuous(e.detail);
    }

</script>

{#if loadError}
    <div class="pdf-error">
        <p>Failed to open PDF: {loadError}</p>
    </div>
{:else if isLoading}
    <div class="pdf-loading">
        <p>Loading PDF...</p>
    </div>
{:else if pageState}
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="pdf-viewer-shell" onmousedown={() => { highlightButtonPos = null; }}>
        <!-- Unified Toolbar Area -->
        <div class="toolbar-wrapper" style="flex-wrap: wrap;">
            <!-- Reuse CanvasToolbar for drawing/text state -->
            <div class="canvas-toolbar-host">
                <CanvasToolbar
                    bind:tool
                    bind:color
                    bind:size
                    bind:bgConfig
                    bind:activeTextStyle
                    {canUndo}
                    {canRedo}
                    {selectedColor}
                    disableBackgrounds={true}
                    on:action={onAction}
                />
            </div>
        </div>

        <!-- Main Workspace -->
        <div class="workspace-container" bind:this={workspaceNode}>

          {#if viewMode === 'single_page'}
            <!-- ═══ SINGLE-PAGE MODE (existing, unchanged) ═══ -->
            <div 
                class="pdf-page-wrapper"
                style="width: {pageWidthPts}px; height: {pageHeightPts}px; transform: {transformStr}; transform-origin: 0 0;"
            >
                <div bind:this={pdfRenderLayer} class="pdf-content-layer"></div>
                <canvas bind:this={selectionCanvas} style="position: absolute; top: 0; left: 0; pointer-events: none;"></canvas>
                <div bind:this={textSelectionLayer} style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; pointer-events: {(tool === 'text_select' || tool === 'text_highlight') ? 'auto' : 'none'}; touch-action: none; user-select: none;"></div>
            </div>
            <div class="canvas-overlay-container" class:pointer-events-none={tool === 'text_select' || tool === 'text_highlight'} style="touch-action: none; user-select: none;">
                <Canvas
                    bind:this={canvasComponent}
                    bind:tool
                    bind:color
                    bind:size
                    bind:selectedColor
                    bind:textFontSize
                    bind:bgConfig
                    bind:activeTextStyle
                    pageMargin={0}
                    transparentBackground={true}
                    disableWheel={true}
                    {onEngineReady}
                    on:historychange={handleHistoryChange}
                />
            </div>

          {:else}
            <!-- ═══ CONTINUOUS SCROLL MODE (Phase 13.5) ═══ -->
            {#if pageSizes.length > 0}
              <ContinuousScrollView
                  bind:this={continuousViewRef}
                  pdfId={pageState?.pdfId ?? ''}
                  {pageSizes}
                  zoomScale={zoomScaleContinuous}
                  {tool}
                  {color}
                  {size}
                  opacity={1.0}
                  {activeTextStyle}
                  {textFontSize}
                  initialPage={pageState?.pageNum ?? 0}
                  on:currentPageChange={onCurrentPageChange}
                  on:zoomChange={onZoomChangeFromView}
                  on:historychange={onHistoryChangeFromView}
                  on:selectionChange={onSelectionChangeFromView}
              />
            {:else}
              <div style="display:flex;align-items:center;justify-content:center;height:100%;color:#737373;">
                  Loading pages…
              </div>
            {/if}
          {/if}

        </div>
    </div>
{/if}

{#if contextMenuParams}
    <ContextMenu
        x={contextMenuParams.x}
        y={contextMenuParams.y}
        items={getContextMenuItems()}
        onclose={() => (contextMenuParams = null)}
    />
{/if}

{#if highlightButtonPos && activeSelection.length > 0 && tool === 'text_select'}
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div 
        role="button"
        tabindex="0"
        class="highlight-button"
        style="
            position: fixed;
            left: {highlightButtonPos.x}px;
            top: {highlightButtonPos.y - 10}px;
            transform: translate(-50%, -100%);
            z-index: 100;
        "
        onpointerdown={(e) => {
            e.stopPropagation();
            createHighlightStrokes(activeSelection);
            activeSelection = [];
            renderSelectionHighlight();
            highlightButtonPos = null;
            contextMenuParams = null; // Also clear context menu if open
        }}
    >
        <span style="font-size: 14px;">🖍️</span>
        Highlight
    </div>
{/if}

<style>
    .pdf-error, .pdf-loading {
        display: flex;
        align-items: center;
        justify-content: center;
        height: 100%;
        color: #737373;
        font-size: 0.875rem;
    }

    .pdf-viewer-shell {
        display: flex;
        flex-direction: column;
        width: 100%;
        height: 100%;
        overflow: hidden;
        background: #111111;
    }

    /* ── Toolbar Layout ── */
    .toolbar-wrapper {
        display: flex;
        align-items: center;
        background: #111;
        border-bottom: 1px solid #2a2a2a;
        padding-right: 12px;
        flex-shrink: 0;
        z-index: 50;
    }

    .canvas-toolbar-host {
        /* Encapsulate the CanvasToolbar (which assumes it stretches 100%) */
        display: flex;
        flex-shrink: 0;
    }

    :global(.canvas-toolbar-host .toolbar) {
        /* Override absolute positioning or borders if CanvasToolbar uses them */
        border-bottom: none !important;
        background: transparent !important;
    }




    /* ── Workspace ── */
    .workspace-container {
        flex-grow: 1;
        position: relative;
        overflow: hidden;
        background: #1a1a1a;
    }

    /* PDF Layer sits behind, visually manipulated via CSS but untouched by pointer */
    .pdf-page-wrapper {
        position: absolute;
        top: 0;
        left: 0;
        z-index: 1;
        pointer-events: none; /* Let pointer events go to Canvas layer */
        background: white;
        box-shadow: 0 2px 12px rgba(0,0,0,0.4);
    }

    .pdf-content-layer {
        width: 100%;
        height: 100%;
        pointer-events: none;
        overflow: hidden;
    }

    /* Canvas Layer takes up full viewport and handles ALL input */
    .canvas-overlay-container {
        position: absolute;
        inset: 0;
        z-index: 10;
        pointer-events: auto; /* Catch all inputs */
        transform: translateZ(0); /* GPU compositing layer */
        will-change: transform;
    }

    .pointer-events-none {
        pointer-events: none !important;
    }

    .highlight-button {
        display: flex;
        align-items: center;
        gap: 6px;
        background: #1e1e1e;
        border: 1px solid #404040;
        border-radius: 6px;
        padding: 6px 12px;
        color: #f5f5f5;
        font-size: 0.85rem;
        cursor: pointer;
        box-shadow: 0 4px 12px rgba(0,0,0,0.4);
        transition: background 0.1s;
    }
    .highlight-button:hover {
        background: #2a2a2a;
    }
</style>
