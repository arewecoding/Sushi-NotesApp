<script lang="ts">
    import { Image as ImageIcon } from "lucide-svelte";

    let {
        src = "",
        alt = "",
        caption = "",
    } = $props<{ src?: string; alt?: string; caption?: string }>();

    let failed = $state(false);
</script>

<figure class="image-block">
    <div class="image-surface">
        {#if src && !failed}
            <img {src} {alt} onerror={() => (failed = true)} />
        {:else}
            <ImageIcon size={26} strokeWidth={1} />
        {/if}
    </div>

    {#if caption}
        <figcaption>{caption}</figcaption>
    {/if}
</figure>

<style>
    .image-block {
        margin: 0;
        overflow: hidden;
    }

    .image-surface {
        height: 156px;
        display: flex;
        align-items: center;
        justify-content: center;
        background: rgba(255, 255, 255, 0.015);
        color: #27272a;
    }

    img {
        width: 100%;
        height: 100%;
        display: block;
        object-fit: contain;
    }

    figcaption {
        padding: 7px 14px;
        border-top: 1px solid rgba(255, 255, 255, 0.05);
        color: #52525b;
        font-family: var(--sushi-font-ui);
        font-size: 11.5px;
        font-style: italic;
        line-height: 1.5;
    }
</style>
