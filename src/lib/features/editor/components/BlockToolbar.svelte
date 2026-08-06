<script lang="ts">
    import {
        AlignLeft, ChevronLeft, ChevronRight, Code2, FileText,
        Image as ImageIcon, Link2, ListTodo, MoreVertical, Pencil,
        Search, Superscript, Table2,
    } from "lucide-svelte";
    import { onMount } from "svelte";
    import { featureFlags } from "$lib/app/state/featureFlagStore";

    type MenuState = "closed" | "menu" | "convert";

    let {
        visible = false,
        blockType = "text",
        ondelete,
        onduplicate,
        onconvert,
        oncopylink,
        onopenchange,
    }: {
        visible?: boolean;
        blockType?: string;
        ondelete?: () => void;
        onduplicate?: () => void;
        onconvert?: (type: string) => void;
        oncopylink?: () => void | Promise<void>;
        onopenchange?: (open: boolean) => void;
    } = $props();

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
    let menuState = $state<MenuState>("closed");
    let opensUp = $state(false);
    let query = $state("");
    let searchInput = $state<HTMLInputElement | null>(null);

    let enabledBlockTypes = $derived(
        blockTypes.filter((item) => !item.flagKey || $featureFlags[item.flagKey] !== false),
    );
    let filteredBlockTypes = $derived(
        enabledBlockTypes.filter((item) => {
            const needle = query.trim().toLowerCase();
            return !needle || item.label.toLowerCase().includes(needle) || item.description.toLowerCase().includes(needle);
        }),
    );

    function setState(next: MenuState, restoreFocus = false) {
        if (next !== "closed" && trigger) {
            const rect = trigger.getBoundingClientRect();
            const spaceBelow = window.innerHeight - rect.bottom;
            const requiredHeight = next === "convert" ? 336 : 136;
            opensUp = spaceBelow < requiredHeight && rect.top > spaceBelow;
        }
        const wasOpen = menuState !== "closed";
        menuState = next;
        const isOpen = next !== "closed";
        if (wasOpen !== isOpen) onopenchange?.(isOpen);
        if (next !== "convert") query = "";
        if (restoreFocus) queueMicrotask(() => trigger?.focus());
        if (next === "convert") queueMicrotask(() => searchInput?.focus());
    }

    function run(action?: () => void | Promise<void>) {
        setState("closed", true);
        void action?.();
    }

    function chooseType(type: string) {
        if (type !== blockType) onconvert?.(type);
        setState("closed", true);
    }

    function handleDocumentPointerDown(event: PointerEvent) {
        if (menuState !== "closed" && root && !root.contains(event.target as Node)) setState("closed");
    }

    function handleDocumentKeydown(event: KeyboardEvent) {
        if (event.key === "Escape" && menuState !== "closed") {
            event.preventDefault();
            setState("closed", true);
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

{#if visible}
    <div class="block-toolbar" class:opens-up={opensUp} bind:this={root} data-menu-open={menuState !== "closed"}>
        <button
            bind:this={trigger}
            class="menu-trigger"
            class:active={menuState !== "closed"}
            onclick={(event) => {
                event.stopPropagation();
                setState(menuState === "closed" ? "menu" : "closed");
            }}
            title="Block options"
            aria-label="Block options"
            aria-haspopup="menu"
            aria-expanded={menuState !== "closed"}
        >
            <MoreVertical size={11} strokeWidth={2} />
        </button>

        {#if menuState === "menu" || menuState === "convert"}
            <div class="block-menu" role="menu" aria-label="Block options">
                <button class="danger-action" role="menuitem" onclick={() => run(ondelete)}>Delete</button>
                <button role="menuitem" onclick={() => run(onduplicate)}>Duplicate</button>
                <button
                    class:active-action={menuState === "convert"}
                    role="menuitem"
                    aria-haspopup="menu"
                    aria-expanded={menuState === "convert"}
                    onclick={() => setState("convert")}
                >
                    <span>Convert to...</span>
                    <ChevronRight size={10} strokeWidth={1.75} />
                </button>
                <button role="menuitem" onclick={() => run(oncopylink)}>Copy link to block</button>
            </div>
        {/if}

        {#if menuState === "convert"}
            <div class="convert-menu" role="menu" aria-label="Convert block to">
                <div class="convert-heading">
                    <button class="back-button" onclick={() => setState("menu")} title="Back" aria-label="Back to block options">
                        <ChevronLeft size={13} strokeWidth={2} />
                    </button>
                    <span>Convert block to...</span>
                </div>
                <label class="convert-search">
                    <Search size={11} strokeWidth={2} />
                    <input bind:this={searchInput} bind:value={query} placeholder="Find a block type..." />
                </label>
                <div class="type-list">
                    {#each filteredBlockTypes as item (item.type)}
                        {@const TypeIcon = item.icon}
                        <button class="type-option" class:current-type={item.type === blockType} role="menuitem" onclick={() => chooseType(item.type)}>
                            <span class="type-icon"><TypeIcon size={11} strokeWidth={1.75} /></span>
                            <span class="type-copy">
                                <strong>{item.label}</strong>
                                <small>{item.description}</small>
                            </span>
                            {#if item.type === blockType}<FileText class="current-mark" size={10} />{/if}
                        </button>
                    {:else}
                        <p class="no-results">No matches</p>
                    {/each}
                </div>
            </div>
        {/if}
    </div>
{/if}

<style>
    .block-toolbar {
        position: relative;
        z-index: 12001;
        isolation: isolate;
        font-family: var(--sushi-font-ui);
    }

    .menu-trigger {
        width: 22px;
        height: 22px;
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 0;
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 4px;
        background-color: rgba(255, 255, 255, 0.05);
        color: #52525b;
        cursor: pointer;
        transition: background-color 0.1s ease, color 0.1s ease;
    }

    .menu-trigger:hover,
    .menu-trigger.active {
        background-color: rgba(255, 255, 255, 0.09);
        color: #a1a1aa;
    }

    .block-menu,
    .convert-menu {
        position: absolute;
        top: 26px;
        z-index: 12002;
        box-sizing: border-box;
        border: 1px solid rgba(255, 255, 255, 0.1);
        background-color: #1b1b1e;
        opacity: 1;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.58);
    }

    .block-menu {
        right: 0;
        width: 186px;
        padding: 4px;
        border-radius: 8px;
    }

    .block-menu button {
        width: 100%;
        min-height: 30px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 6px 10px;
        border: 0;
        border-radius: 5px;
        background-color: transparent;
        color: #a1a1aa;
        font: inherit;
        font-size: 12.5px;
        line-height: 1.25;
        text-align: left;
        cursor: pointer;
        transition: background-color 0.08s ease, color 0.08s ease;
    }

    .block-menu button:hover,
    .block-menu button:focus-visible {
        outline: none;
        background-color: rgba(255, 255, 255, 0.06);
        color: #d4d4d8;
    }

    .block-menu .danger-action { color: #ef4444; }
    .block-menu .danger-action:hover,
    .block-menu .danger-action:focus-visible {
        background-color: rgba(239, 68, 68, 0.1);
        color: #f87171;
    }
    .block-menu .active-action {
        background-color: rgba(249, 115, 22, 0.08);
        color: #f97316;
    }

    .convert-menu {
        right: 190px;
        width: 228px;
        overflow: hidden;
        border-radius: 9px;
    }

    .block-toolbar.opens-up .block-menu,
    .block-toolbar.opens-up .convert-menu {
        top: auto;
        bottom: 26px;
    }

    .convert-heading {
        height: 33px;
        display: flex;
        align-items: center;
        gap: 4px;
        padding: 0 6px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.07);
        background-color: #202023;
        color: #52525b;
        font-size: 11px;
        font-weight: 500;
    }

    .back-button {
        width: 22px;
        height: 22px;
        display: flex;
        flex-shrink: 0;
        align-items: center;
        justify-content: center;
        padding: 0;
        border: 0;
        border-radius: 4px;
        background: transparent;
        color: #52525b;
        cursor: pointer;
    }
    .back-button:hover,
    .back-button:focus-visible {
        outline: none;
        background-color: rgba(255, 255, 255, 0.06);
        color: #a1a1aa;
    }

    .convert-search {
        height: 34px;
        display: flex;
        align-items: center;
        gap: 7px;
        padding: 0 10px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.07);
        color: #52525b;
    }
    .convert-search input {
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
    .convert-search input::placeholder { color: #52525b; }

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
    .type-option:focus-visible,
    .type-option.current-type {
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
        line-height: 1.2;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .type-copy strong { color: #d4d4d8; font-size: 12.5px; font-weight: 500; }
    .type-copy small { color: #52525b; font-size: 10.5px; line-height: 1.3; }
    :global(.current-mark) { flex-shrink: 0; color: #f97316; }
    .no-results { margin: 0; padding: 14px 0; color: #52525b; font-size: 11.5px; text-align: center; }

</style>
