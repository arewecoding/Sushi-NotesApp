<script lang="ts">
    /** Right sidebar with note details and the agent conversation. */
    import {
        isRightPanelOpen,
        rightPanelWidth,
        rightPanelTab,
        isMobileMode,
    } from "$lib/app/state/layoutStore";
    import ChatPanel from "$lib/features/chat/ChatPanel.svelte";
    import { fade, fly } from "svelte/transition";

    let isDragging = false;

    function startDrag() {
        isDragging = true;
        document.body.style.cursor = "col-resize";
        document.body.style.userSelect = "none";
    }

    function stopDrag() {
        isDragging = false;
        document.body.style.cursor = "";
        document.body.style.userSelect = "";
    }

    function handleDrag(event: MouseEvent) {
        if (!isDragging) return;
        const newWidth = window.innerWidth - event.clientX;
        $rightPanelWidth = Math.max(260, Math.min(520, newWidth));
    }
</script>

<svelte:window onmousemove={handleDrag} onmouseup={stopDrag} />

{#if $isRightPanelOpen}
    {#if $isMobileMode}
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div
            class="fixed inset-y-0 right-0 left-12 z-40 bg-black/40"
            transition:fade={{ duration: 200 }}
            onclick={() => ($isRightPanelOpen = false)}
        ></div>
    {/if}

    <aside
        data-ui="right-panel"
        class="right-panel h-screen border-l flex flex-col {$isMobileMode
            ? 'fixed right-0 top-0 z-[60] shadow-2xl'
            : 'relative z-[60]'}"
        style="width: {$rightPanelWidth}px; min-width: 260px; background: var(--sushi-panel); border-color: var(--sushi-border);"
        transition:fly={{ x: 250, duration: 250, opacity: 1 }}
        aria-label="Note information and agent"
    >
        <button
            class="absolute top-0 left-0 z-50 -ml-0.5 h-full w-1 cursor-col-resize border-0 bg-transparent p-0 transition-colors hover:bg-orange-500/40"
            onmousedown={startDrag}
            aria-label="Resize panel"
            title="Drag to resize"
        ></button>

        <div class="panel-tabs" style="border-color: var(--sushi-border);">
            <button
                class="panel-tab"
                class:active={$rightPanelTab === "details"}
                onclick={() => ($rightPanelTab = "details")}
            >
                Details
            </button>
            <button
                class="panel-tab"
                class:active={$rightPanelTab === "chat"}
                onclick={() => ($rightPanelTab = "chat")}
            >
                Ask AI
            </button>
        </div>

        <div class="flex min-h-0 flex-1 flex-col overflow-hidden">
            {#if $rightPanelTab === "details"}
                <div class="details-panel">
                    <section class="details-section">
                        <div class="details-label">Created</div>
                        <div class="details-value">-</div>
                    </section>

                    <section class="details-section">
                        <div class="details-label">Tags</div>
                        <div class="tag-list">
                            <span
                                class="empty-tag"
                                style="background: var(--sushi-surface); border-color: var(--sushi-border);"
                            >
                                No tags yet
                            </span>
                        </div>
                    </section>

                    <section class="details-section">
                        <div class="details-label">Backlinks</div>
                        <div class="details-value muted">None</div>
                    </section>

                    <div
                        class="details-tip"
                        style="border-color: var(--sushi-border);"
                    >
                        Tip: Use <code
                            class="details-code"
                            style="background: var(--sushi-surface-strong);"
                            >[[Link Text|note_id]]</code
                        > to link notes together.
                    </div>
                </div>
            {:else}
                <ChatPanel />
            {/if}
        </div>
    </aside>
{/if}

<style>
    .right-panel {
        font-family: var(--sushi-font-ui);
    }

    .panel-tabs {
        height: 44px;
        display: flex;
        align-items: stretch;
        gap: 2px;
        padding: 0 14px;
        border-bottom: 1px solid;
        flex-shrink: 0;
    }

    .panel-tab {
        position: relative;
        height: 44px;
        padding: 0 10px;
        border: 0;
        background: transparent;
        color: #3a3a40;
        font-size: 12.5px;
        font-weight: 400;
        cursor: pointer;
        transition: color 150ms ease;
    }

    .panel-tab:hover {
        color: #71717a;
    }

    .panel-tab.active {
        color: #d4d4d8;
        font-weight: 500;
    }

    .panel-tab.active::after {
        content: "";
        position: absolute;
        right: 10px;
        bottom: 0;
        left: 10px;
        height: 2px;
        border-radius: 2px 2px 0 0;
        background: var(--sushi-accent);
    }

    .details-panel {
        flex: 1;
        overflow-y: auto;
        padding: 16px;
    }

    .details-section {
        margin: 0 0 20px;
    }

    .details-label {
        margin-bottom: 6px;
        color: #3a3a40;
        font-size: 10px;
        font-weight: 600;
        line-height: 1;
        text-transform: uppercase;
        letter-spacing: 0.08em;
    }

    .details-value {
        color: #a1a1aa;
        font-size: 13px;
        font-weight: 400;
        line-height: 1.4;
    }

    .details-value.muted {
        color: #52525b;
    }

    .tag-list {
        display: flex;
        flex-wrap: wrap;
        gap: 5px;
    }

    .empty-tag {
        display: inline-flex;
        align-items: center;
        min-height: 22px;
        padding: 0 8px;
        border: 1px solid;
        border-radius: 11px;
        color: #71717a;
        font-size: 11px;
        font-weight: 500;
    }

    .details-tip {
        margin-top: 16px;
        padding-top: 16px;
        border-top: 1px solid;
        color: #3a3a40;
        font-size: 11.5px;
        font-weight: 400;
        line-height: 1.6;
    }

    .details-code {
        padding: 1px 5px;
        border-radius: 3px;
        color: #52525b;
        font-family: var(--sushi-font-mono);
        font-size: 10.5px;
    }
</style>
