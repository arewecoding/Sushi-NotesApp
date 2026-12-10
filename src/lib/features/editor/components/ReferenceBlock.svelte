<script lang="ts">
    import { ChevronRight, File, FileText, Folder } from "lucide-svelte";

    let {
        title,
        path,
        meta = "",
        refType = "note",
        onclick,
    } = $props<{
        title: string;
        path: string;
        meta?: string;
        refType?: "note" | "resource" | "directory";
        onclick?: () => void;
    }>();

    let metaLine = $derived(
        refType === "resource"
            ? meta || path
            : refType === "directory" && meta
              ? `${path} / ${meta}`
              : path,
    );
</script>

<button class="reference-bar" type="button" {onclick}>
    <span class="reference-icon" aria-hidden="true">
        {#if refType === "note"}
            <FileText size={13} strokeWidth={1.5} />
        {:else if refType === "directory"}
            <Folder size={13} strokeWidth={1.5} />
        {:else}
            <File size={13} strokeWidth={1.5} />
        {/if}
    </span>

    <span class="reference-copy">
        <span class="reference-title">{title}</span>
        <span class="reference-meta">{metaLine}</span>
    </span>

    <ChevronRight class="reference-chevron" size={12} strokeWidth={1.5} />
</button>

<style>
    .reference-bar {
        width: 100%;
        height: 48px;
        display: flex;
        align-items: center;
        gap: 11px;
        padding: 0 14px;
        border: 0;
        background: transparent;
        color: inherit;
        text-align: left;
        cursor: pointer;
    }

    .reference-icon {
        width: 28px;
        height: 28px;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        border: 1px solid rgba(255, 255, 255, 0.07);
        border-radius: 6px;
        background: rgba(255, 255, 255, 0.05);
        color: #71717a;
    }

    .reference-copy {
        display: flex;
        min-width: 0;
        flex: 1;
        flex-direction: column;
    }

    .reference-title,
    .reference-meta {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    .reference-title {
        color: #d4d4d8;
        font-family: var(--sushi-font-mono);
        font-size: 12.5px;
        font-weight: 500;
        line-height: 1.25;
    }

    .reference-meta {
        margin-top: 1px;
        color: #3a3a40;
        font-family: var(--sushi-font-ui);
        font-size: 10.5px;
        line-height: 1.3;
    }

    :global(.reference-chevron) {
        flex-shrink: 0;
        color: #27272a;
    }

    .reference-bar:hover .reference-icon {
        border-color: rgba(255, 255, 255, 0.11);
        background: rgba(255, 255, 255, 0.07);
    }
</style>
