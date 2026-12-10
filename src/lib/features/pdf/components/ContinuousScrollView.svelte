<script lang="ts">
    /**
     * ContinuousScrollView.svelte
     * =============================
     * Flow-layout container for all PDF pages in a vertical scroll strip.
     * Uses two IntersectionObservers:
     *   1. renderObserver: controls which PageSlots are rendered (300px buffer)
     *   2. currentPageObserver: tracks which page is most visible for the toolbar
     */
    import { onMount, onDestroy, tick, createEventDispatcher } from 'svelte';
    import PageSlot from './PageSlot.svelte';
    import type { PageSize } from '$lib/ipc/clients/pdfApi';
    import type { Tool } from '$lib/canvas/types';

    export let pdfId: string;
    export let pageSizes: PageSize[];
    export let zoomScale: number;
    export let tool: Tool;
    export let color: string;
    export let size: number;
    export let opacity: number = 1.0;
    export let activeTextStyle: any;
    export let textFontSize: number;
    export let initialPage: number = 0;

    const dispatch = createEventDispatcher<{
        currentPageChange: number;
        zoomChange: number;
        historychange: { pageNum: number; canUndo: boolean; canRedo: boolean };
        selectionChange: { pageNum: number; selectedColor: string | null };
    }>();

    const PAGE_GAP = 16;

    let scrollContainer: HTMLDivElement;
    let renderedPages = new Set<number>();
    let currentPage = initialPage;
    let renderObserver: IntersectionObserver;
    let currentPageObserver: IntersectionObserver;
    let savedScrollFraction = 0;
    let lastActivePageNum = initialPage;

    // Ref map for routing doAction to last-active page's PageSlot
    let pageSlotRefs: Record<number, ReturnType<typeof PageSlot>> = {};

    // ── Exported Methods ────────────────────────────────────────────

    export function scrollToPage(pageNum: number) {
        const el = scrollContainer?.querySelector(
            `[data-page-num="${pageNum}"]`
        ) as HTMLElement | null;
        if (!el) return;
        scrollContainer.scrollTop = el.offsetTop - PAGE_GAP;
    }

    export function beforeZoomChange() {
        if (!scrollContainer) return;
        const sh = scrollContainer.scrollHeight;
        savedScrollFraction = sh > 0 ? scrollContainer.scrollTop / sh : 0;
    }

    export function afterZoomChange() {
        tick().then(() => {
            if (!scrollContainer) return;
            scrollContainer.scrollTop = savedScrollFraction * scrollContainer.scrollHeight;
        });
    }

    // ── Global History Engine ───────────────────────────────────────
    let undoStack: number[] = [];
    let redoStack: number[] = [];
    let isExecutingUndoRedo = false;

    function onChildHistoryChange(e: CustomEvent<{ pageNum: number; canUndo: boolean; canRedo: boolean }>) {
        lastActivePageNum = e.detail.pageNum;
        
        if (!isExecutingUndoRedo) {
            undoStack.push(e.detail.pageNum);
            redoStack = []; // Clear redo stack on new action
        }
        
        dispatch('historychange', {
            pageNum: lastActivePageNum,
            canUndo: undoStack.length > 0,
            canRedo: redoStack.length > 0
        });
    }

    function onDestroyHistory(e: CustomEvent<{ pageNum: number }>) {
        const p = e.detail.pageNum;
        undoStack = undoStack.filter(x => x !== p);
        redoStack = redoStack.filter(x => x !== p);
        dispatch('historychange', {
            pageNum: lastActivePageNum,
            canUndo: undoStack.length > 0,
            canRedo: redoStack.length > 0
        });
    }

    export function doAction(action: string) {
        if (action === 'undo') {
            if (undoStack.length > 0) {
                const p = undoStack.pop()!;
                redoStack.push(p);
                isExecutingUndoRedo = true;
                pageSlotRefs[p]?.doAction('undo');
                tick().then(() => isExecutingUndoRedo = false);
            }
        } else if (action === 'redo') {
            if (redoStack.length > 0) {
                const p = redoStack.pop()!;
                undoStack.push(p);
                isExecutingUndoRedo = true;
                pageSlotRefs[p]?.doAction('redo');
                tick().then(() => isExecutingUndoRedo = false);
            }
        } else {
            // General tool broadcasts like clear/export should be captured by all active slots
            for (const ref of Object.values(pageSlotRefs)) {
                ref?.doAction(action);
            }
        }
    }

    // ── Event Handlers ──────────────────────────────────────────────

    function onWheel(e: WheelEvent) {
        if (!e.ctrlKey) return;
        e.preventDefault();
        const factor = e.deltaY > 0 ? 0.8 : 1.25;
        dispatch('zoomChange', Math.max(0.25, Math.min(4.0, zoomScale * factor)));
    }

    // ── Observer Setup ──────────────────────────────────────────────

    function setupObservers() {
        renderObserver = new IntersectionObserver(
            (entries) => {
                const next = new Set(renderedPages);
                for (const entry of entries) {
                    const n = parseInt((entry.target as HTMLElement).dataset.pageNum ?? '-1');
                    if (n < 0) continue;
                    entry.isIntersecting ? next.add(n) : next.delete(n);
                }
                renderedPages = next;
            },
            { root: scrollContainer, rootMargin: '300px 0px', threshold: 0 }
        );

        currentPageObserver = new IntersectionObserver(
            (entries) => {
                let best = { pageNum: currentPage, ratio: 0 };
                for (const entry of entries) {
                    if (entry.intersectionRatio > best.ratio) {
                        best = {
                            pageNum: parseInt((entry.target as HTMLElement).dataset.pageNum ?? '0'),
                            ratio: entry.intersectionRatio,
                        };
                    }
                }
                if (best.pageNum !== currentPage) {
                    currentPage = best.pageNum;
                    dispatch('currentPageChange', currentPage);
                }
            },
            { root: scrollContainer, threshold: [0, 0.25, 0.5, 0.75, 1.0] }
        );

        scrollContainer.querySelectorAll('[data-page-num]').forEach(el => {
            renderObserver.observe(el);
            currentPageObserver.observe(el);
        });
    }

    onMount(() => {
        setupObservers();
        scrollContainer.addEventListener('wheel', onWheel, { passive: false });
        if (initialPage > 0) tick().then(() => scrollToPage(initialPage));
    });

    onDestroy(() => {
        renderObserver?.disconnect();
        currentPageObserver?.disconnect();
        scrollContainer?.removeEventListener('wheel', onWheel);
    });
</script>

<div class="continuous-scroll-container"
     bind:this={scrollContainer}>

    <div style="padding: {PAGE_GAP}px 0;">
        {#each pageSizes as pageSize, i}
            <div class="page-wrapper"
                 data-page-num={i}
                 style="margin: 0 auto {PAGE_GAP}px; width: fit-content;
                        box-shadow: 0 2px 8px rgba(0,0,0,0.2);">

                <PageSlot
                    bind:this={pageSlotRefs[i]}
                    {pdfId}
                    pageNum={i}
                    widthPts={pageSize.width_pts}
                    heightPts={pageSize.height_pts}
                    {zoomScale}
                    {tool}
                    {color}
                    {size}
                    {opacity}
                    {activeTextStyle}
                    {textFontSize}
                    rendered={renderedPages.has(i)}
                    on:historychange={onChildHistoryChange}
                    on:destroyhistory={onDestroyHistory}
                    on:selectionChange
                />
            </div>
        {/each}
    </div>
</div>

<style>
    .continuous-scroll-container {
        overflow-y: scroll;
        overflow-x: auto;
        background: #e8e8e8;
        width: 100%;
        height: 100%;
        box-sizing: border-box;
    }
</style>
