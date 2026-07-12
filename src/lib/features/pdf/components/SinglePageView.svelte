<script lang="ts">
    /**
     * SinglePageView.svelte
     * ======================
     * Wraps a single PageSlot with rendered=true always.
     * Handles page navigation and routes toolbar actions to the active slot.
     */
    import { createEventDispatcher } from 'svelte';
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
    export let currentPage: number = 0;

    const dispatch = createEventDispatcher<{
        currentPageChange: number;
        historychange: { pageNum: number; canUndo: boolean; canRedo: boolean };
        selectionChange: { pageNum: number; selectedColor: string | null };
    }>();

    let pageSlotRef: ReturnType<typeof PageSlot> | null = null;

    export function doAction(action: string) {
        pageSlotRef?.doAction(action);
    }

    export function goToPage(n: number) {
        currentPage = Math.max(0, Math.min(pageSizes.length - 1, n));
        dispatch('currentPageChange', currentPage);
    }

    function prevPage() { goToPage(currentPage - 1); }
    function nextPage() { goToPage(currentPage + 1); }

    function onKeydown(e: KeyboardEvent) {
        if (e.key === 'ArrowRight' || e.key === 'PageDown') nextPage();
        if (e.key === 'ArrowLeft' || e.key === 'PageUp') prevPage();
    }
</script>

<svelte:window on:keydown={onKeydown} />

<div class="single-page-view">
    {#if pageSizes[currentPage]}
        <div class="page-shadow">
            <PageSlot
                bind:this={pageSlotRef}
                {pdfId}
                pageNum={currentPage}
                widthPts={pageSizes[currentPage].width_pts}
                heightPts={pageSizes[currentPage].height_pts}
                {zoomScale}
                {tool}
                {color}
                {size}
                {opacity}
                {activeTextStyle}
                {textFontSize}
                rendered={true}
                on:historychange
                on:selectionChange
            />
        </div>
    {/if}
</div>

<style>
    .single-page-view {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 100%;
        height: 100%;
        background: #e8e8e8;
        overflow: hidden;
    }
    .page-shadow {
        box-shadow: 0 2px 12px rgba(0, 0, 0, 0.25);
    }
</style>
