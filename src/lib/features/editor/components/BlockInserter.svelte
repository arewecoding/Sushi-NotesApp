<script lang="ts">
    import {
        AlignLeft,
        Code2,
        Image as ImageIcon,
        Link2,
        ListTodo,
        Pencil,
        Plus,
        Search,
        Superscript,
        Table2,
    } from "lucide-svelte";
    import { onMount } from "svelte";
    import { featureFlags } from "$lib/app/state/featureFlagStore";

    let { oninsert }: { oninsert?: (type: string) => void } = $props();

    const blockTypes = [
        { type: "text", label: "Text", description: "Plain paragraph", icon: AlignLeft, flagKey: "block_text_enabled" },
        { type: "code", label: "Code", description: "Syntax-highlighted code block", icon: Code2, flagKey: "block_code_enabled" },
        { type: "todo", label: "Todo", description: "Checklist item", icon: ListTodo, flagKey: "block_todo_enabled" },
        { type: "latex", label: "LaTeX / Math", description: "Mathematical expression", icon: Superscript, flagKey: "block_latex_enabled" },
        { type: "table", label: "Table", description: "Data table with header row", icon: Table2, flagKey: "block_table_enabled" },
        { type: "canvas", label: "Canvas", description: "Freehand drawing surface", icon: Pencil, flagKey: "block_canvas_enabled" },
        { type: "image", label: "Image", description: "Embedded image or figure", icon: ImageIcon },
        { type: "link", label: "Link", description: "Note, resource, or directory", icon: Link2 },
    ];

    let root = $state<HTMLDivElement | null>(null);
    let trigger = $state<HTMLButtonElement | null>(null);
    let searchInput = $state<HTMLInputElement | null>(null);
    let hovered = $state(false);
    let open = $state(false);
    let opensUp = $state(false);
    let query = $state("");

    let enabledBlockTypes = $derived(
        blockTypes.filter((item) => !item.flagKey || $featureFlags[item.flagKey] !== false),
    );
    let filteredBlockTypes = $derived(
        enabledBlockTypes.filter((item) => {
            const needle = query.trim().toLowerCase();
            return !needle || item.label.toLowerCase().includes(needle) || item.description.toLowerCase().includes(needle);
        }),
    );

    function setOpen(next: boolean, restoreFocus = false) {
        if (next && trigger) {
            const rect = trigger.getBoundingClientRect();
            const spaceBelow = window.innerHeight - rect.bottom;
            opensUp = spaceBelow < 310 && rect.top > spaceBelow;
        }
        open = next;
        if (!next) query = "";
        if (next) queueMicrotask(() => searchInput?.focus());
        if (restoreFocus) queueMicrotask(() => trigger?.focus());
    }

    function handleInsert(type: string) {
        setOpen(false);
        hovered = false;
        oninsert?.(type);
    }

    function handleDocumentPointerDown(event: PointerEvent) {
        if (open && root && !root.contains(event.target as Node)) {
            setOpen(false);
            hovered = false;
        }
    }

    function handleDocumentKeydown(event: KeyboardEvent) {
        if (event.key === "Escape" && open) {
            event.preventDefault();
            setOpen(false, true);
        }
    }

    onMount(() => {
        document.addEventListener("pointerdown", handleDocumentPointerDown);
        document.addEventListener("keydown", handleDocumentKeydown);
        return () => {
            document.removeEventListener("pointerdown", handleDocumentPointerDown);
            document.removeEventListener("keydown", handleDocumentKeydown);
        };
    });
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
    class="block-inserter"
    class:open
    class:opens-up={opensUp}
    bind:this={root}
    onmouseenter={() => (hovered = true)}
    onmouseleave={() => {
        if (!open) hovered = false;
    }}
>
    <div class="inserter-line" class:visible={hovered || open}></div>
    <button
        bind:this={trigger}
        class="inserter-button"
        class:active={open}
        class:visible={hovered || open}
        onclick={() => setOpen(!open)}
        title="Add a block"
        aria-label="Add a block"
        aria-haspopup="menu"
        aria-expanded={open}
    >
        <Plus size={10} strokeWidth={2.5} />
    </button>
    <div class="inserter-line" class:visible={hovered || open}></div>

    {#if open}
        <div class="inserter-dropdown" role="menu" aria-label="Add block">
            <label class="type-search">
                <Search size={11} strokeWidth={2} />
                <input bind:this={searchInput} bind:value={query} placeholder="Search block types..." />
            </label>

            <div class="type-list">
                {#each filteredBlockTypes as item (item.type)}
                    {@const TypeIcon = item.icon}
                    <button class="type-option" role="menuitem" onclick={() => handleInsert(item.type)}>
                        <span class="type-icon"><TypeIcon size={11} strokeWidth={1.75} /></span>
                        <span class="type-copy">
                            <strong>{item.label}</strong>
                            <small>{item.description}</small>
                        </span>
                    </button>
                {:else}
                    <p class="no-results">No matches</p>
                {/each}
            </div>
        </div>
    {/if}
</div>

<style>
    .block-inserter {
        position: relative;
        z-index: 5;
        display: flex;
        align-items: center;
        height: 14px;
        cursor: default;
        font-family: var(--sushi-font-ui);
    }

    .block-inserter.open {
        z-index: 12000;
    }

    .inserter-line {
        height: 1px;
        flex: 1;
        background-color: transparent;
        transition: background-color 0.1s ease;
    }

    .inserter-line.visible {
        background-color: rgba(255, 255, 255, 0.07);
    }

    .inserter-button {
        position: relative;
        z-index: 1;
        width: 18px;
        height: 18px;
        display: flex;
        flex-shrink: 0;
        align-items: center;
        justify-content: center;
        margin: 0 6px;
        padding: 0;
        border: 1px solid rgba(255, 255, 255, 0.09);
        border-radius: 50%;
        background-color: #141417;
        color: #3a3a40;
        opacity: 0;
        cursor: pointer;
        transition: opacity 0.1s ease, background-color 0.12s ease, border-color 0.12s ease, color 0.12s ease;
    }

    .inserter-button.visible {
        opacity: 1;
    }

    .inserter-button:hover,
    .inserter-button.active {
        border-color: rgba(255, 255, 255, 0.16);
        background-color: rgba(255, 255, 255, 0.08);
        color: #a1a1aa;
    }

    .inserter-dropdown {
        position: absolute;
        top: 22px;
        left: 50%;
        z-index: 12001;
        width: 228px;
        overflow: hidden;
        box-sizing: border-box;
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 9px;
        background-color: #1b1b1e;
        opacity: 1;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.55);
        transform: translateX(-50%);
    }

    .block-inserter.opens-up .inserter-dropdown {
        top: auto;
        bottom: 22px;
    }

    .type-search {
        height: 34px;
        display: flex;
        align-items: center;
        gap: 7px;
        padding: 0 10px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.07);
        color: #3a3a40;
    }

    .type-search input {
        min-width: 0;
        flex: 1;
        padding: 0;
        border: 0;
        outline: 0;
        background: transparent;
        color: #d4d4d8;
        font: inherit;
        font-size: 12px;
    }

    .type-search input::placeholder {
        color: #3a3a40;
    }

    .type-list {
        max-height: 260px;
        overflow-y: auto;
        padding: 4px;
    }

    .type-option {
        width: 100%;
        min-height: 42px;
        display: flex;
        align-items: center;
        gap: 9px;
        padding: 6px 9px;
        border: 0;
        border-radius: 6px;
        background: transparent;
        color: inherit;
        text-align: left;
        cursor: pointer;
    }

    .type-option:hover,
    .type-option:focus-visible {
        outline: none;
        background-color: rgba(255, 255, 255, 0.06);
    }

    .type-icon {
        width: 26px;
        height: 26px;
        display: flex;
        flex-shrink: 0;
        align-items: center;
        justify-content: center;
        border: 1px solid rgba(255, 255, 255, 0.07);
        border-radius: 5px;
        background-color: rgba(255, 255, 255, 0.05);
        color: #71717a;
    }

    .type-copy {
        min-width: 0;
        display: flex;
        flex: 1;
        flex-direction: column;
        gap: 2px;
    }

    .type-copy strong,
    .type-copy small {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    .type-copy strong {
        color: #d4d4d8;
        font-size: 12.5px;
        font-weight: 500;
        line-height: 1.2;
    }

    .type-copy small {
        color: #3a3a40;
        font-size: 10.5px;
        line-height: 1.3;
    }

    .no-results {
        margin: 0;
        padding: 14px 0;
        color: #3a3a40;
        font-size: 11.5px;
        text-align: center;
    }

</style>
