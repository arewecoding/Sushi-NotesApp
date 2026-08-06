<script lang="ts">
    import { AlertTriangle, Loader2 } from "lucide-svelte";

    let {
        state,
        blockType = "content",
        error = "Content integrity check failed - stored data may be corrupted.",
        onretry,
    } = $props<{
        state: "loading" | "failed";
        blockType?: string;
        error?: string;
        onretry?: () => void;
    }>();
</script>

{#if state === "failed"}
    <div class="failed-state">
        <AlertTriangle size={13} strokeWidth={1.75} />
        <div class="failed-copy">
            <div class="failed-title">{blockType} block couldn't load</div>
            <div class="failed-message">{error}</div>
        </div>
        <button type="button" onclick={onretry}>Retry</button>
    </div>
{:else}
    <div class="loading-state" class:canvas-loading={blockType === "canvas"}>
        {#if blockType === "code"}
            <div class="code-skeleton">
                <div class="line-number-skeleton">
                    {#each [1, 2, 3, 4, 5] as line}
                        <span aria-hidden="true"></span>
                    {/each}
                </div>
                <div class="code-line-skeleton">
                    {#each [72, 91, 84, 60, 45] as width}
                        <span style:width={`${width}%`} aria-hidden="true"></span>
                    {/each}
                </div>
            </div>
        {:else if blockType === "canvas"}
            <div class="canvas-skeleton">
                <Loader2 size={18} strokeWidth={1.5} />
                <span>Loading canvas...</span>
            </div>
        {:else}
            <div class="text-skeleton">
                {#each [85, 68, 52] as width}
                    <span style:width={`${width}%`} aria-hidden="true"></span>
                {/each}
            </div>
        {/if}
        <div class="loading-footer">
            <span></span><i></i><span></span>
        </div>
    </div>
{/if}

<style>
    .failed-state {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 11px 14px;
        background: rgba(239, 68, 68, 0.04);
    }

    .failed-state > :global(svg) {
        flex-shrink: 0;
        color: #ef4444;
    }

    .failed-copy {
        min-width: 0;
        flex: 1;
    }

    .failed-title {
        margin-bottom: 2px;
        color: #71717a;
        font-family: var(--sushi-font-ui);
        font-size: 12px;
        font-weight: 500;
        line-height: 1.3;
    }

    .failed-message {
        color: #3a3a40;
        font-family: var(--sushi-font-mono);
        font-size: 11px;
        line-height: 1.55;
    }

    .failed-state button {
        flex-shrink: 0;
        padding: 3px 9px;
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 4px;
        background: transparent;
        color: #52525b;
        font-size: 11px;
        font-weight: 500;
        cursor: pointer;
    }

    .failed-state button:hover {
        border-color: rgba(255, 255, 255, 0.15);
        color: #a1a1aa;
    }

    .loading-state {
        overflow: hidden;
        animation: state-pulse 1.8s ease-in-out infinite;
    }

    .code-skeleton {
        display: flex;
        padding: 14px 0;
        background: #0a0a0c;
    }

    .line-number-skeleton,
    .code-line-skeleton {
        display: flex;
        flex-direction: column;
        gap: 11px;
    }

    .line-number-skeleton {
        width: 40px;
        align-items: flex-end;
        flex-shrink: 0;
        padding-right: 8px;
        border-right: 1px solid rgba(255, 255, 255, 0.05);
    }

    .code-line-skeleton {
        flex: 1;
        padding: 0 14px;
    }

    .line-number-skeleton span,
    .code-line-skeleton span,
    .text-skeleton span {
        height: 7px;
        display: block;
        border-radius: 3px;
        background: rgba(255, 255, 255, 0.08);
    }

    .line-number-skeleton span {
        width: 12px;
        background: rgba(255, 255, 255, 0.07);
    }

    .canvas-skeleton {
        height: 140px;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-direction: column;
        gap: 9px;
        background-color: #0c0c0e;
        background-image: radial-gradient(circle, rgba(255, 255, 255, 0.03) 1px, transparent 1px);
        background-size: 22px 22px;
        color: #3a3a40;
    }

    .canvas-skeleton > :global(svg) {
        animation: state-spin 1.2s linear infinite;
    }

    .canvas-skeleton span {
        color: #27272a;
        font-family: var(--sushi-font-mono);
        font-size: 10.5px;
    }

    .text-skeleton {
        display: flex;
        flex-direction: column;
        gap: 10px;
        padding: 14px 14px 12px;
    }

    .loading-footer {
        height: 30px;
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 0 14px;
        border-top: 1px solid rgba(255, 255, 255, 0.04);
    }

    .loading-footer i {
        flex: 1;
    }

    .loading-footer span {
        width: 72px;
        height: 6px;
        border-radius: 3px;
        background: rgba(255, 255, 255, 0.06);
    }

    .loading-footer span:last-child {
        width: 38px;
        background: rgba(255, 255, 255, 0.04);
    }

    @keyframes state-pulse {
        0%, 100% { opacity: 0.3; }
        50% { opacity: 0.55; }
    }

    @keyframes state-spin {
        to { transform: rotate(360deg); }
    }
</style>
