<script lang="ts">
    /**
     * MainArea.svelte
     * ================
     * The core note editor component. Manages the note title, block list,
     * toolbar formatting dispatch, block CRUD operations (create, delete,
     * move, reorder), and content synchronisation with the backend via
     * debounced saves. Uses non-reactive plain JS (blockContents) for
     * editing performance, syncing to Svelte stores only on save.
     */
    import {
        Bold,
        Italic,
        List,
        Strikethrough,
        Code,
        Quote,
        Minus,
        Heading1,
        Heading2,
        Heading3,
        PanelRightOpen,
        PanelRightClose,
        PanelLeftOpen,
        PanelLeftClose,
        Loader2,
        ChevronLeft,
        ChevronRight,
        Plus,
        Maximize,
        Trash2,
        AlignLeft,
        AlignCenter,
        AlignRight,
        ArrowDownUp,
        Download,
        Rows,
        Columns,
        PaintBucket
    } from "lucide-svelte";
    import { isRightPanelOpen, isLeftPanelOpen } from "$lib/app/state/layoutStore";
    import { pdfNavState } from "$lib/features/pdf/pdfNavStore";
    import {
        activeNoteContent,
        isLoadingNote,
        activeNoteId,
        isSavingNote,
        saveNoteContentDebounced,
        noteContentVersion,
        notesList,
        loadNote,
    } from "$lib/features/notes/notesStore";
    import type { NoteBlock } from "$lib/ipc/clients/_apiTypes";
    import BlockToolbar from "$lib/features/editor/components/BlockToolbar.svelte";
    import BlockInserter from "$lib/features/editor/components/BlockInserter.svelte";
    import GhostBlock from "$lib/features/editor/components/GhostBlock.svelte";
    import RichTextBlock from "$lib/features/editor/components/RichTextBlock.svelte";
    import LaTeXBlock from "$lib/features/editor/components/LaTeXBlock.svelte";
    import CodeBlock from "$lib/features/editor/components/CodeBlock.svelte";
    import LinkModal from "$lib/features/editor/LinkModal.svelte";
    import ConfirmDialog from "$lib/shared/components/ConfirmDialog.svelte";
    import { openLinkModal } from "$lib/features/editor/linkModalStore";
    import {
        FOCUS_BLUR_DELAY_MS,
        NAVIGATE_SCROLL_DELAY_MS,
        latexSnippets,
    } from "$lib/features/editor/core/editorConstants";
    import { createBlockCmd } from "$lib/ipc/clients/apiClient";
    import {
        dragBlockIndex,
        dropTargetIndex,
        isBlockDragging,
        startBlockDrag,
        updateDropTarget,
        endBlockDrag,
    } from "$lib/features/editor/blockDragStore";
    import { currentView } from "$lib/app/state/viewStore";
    import { activeTableToolbar } from "$lib/features/editor/tableToolbarStore";
    import InfiniteCanvas from "$lib/features/canvas/components/InfiniteCanvas.svelte";
    import NotebookCanvasPlaceholder from "$lib/features/canvas/components/NotebookCanvasPlaceholder.svelte";
    import CanvasBlock from "$lib/features/editor/components/CanvasBlock.svelte";
    import TableBlock from "$lib/features/editor/components/TableBlock.svelte";
    import PDFViewer from "$lib/features/pdf/components/PDFViewer.svelte";

    // Track which note and version we've initialized for
    let initializedNoteId: string | null = null;
    let lastInitializedVersion: number = 0;

    // ── Non-reactive block contents ────────────────────────────────────────
    // This is PLAIN JS - not $state() - so mutations don't trigger re-renders
    let blockContents: Record<string, string> = {};
    let blockLanguages: Record<string, string> = {};
    let currentTitle: string = "";
    let currentBlocks: NoteBlock[] = $state([]);

    // Reactive flag to show blocks (but content is managed non-reactively)
    let showBlocks = $state(false);

    // Block interaction state
    let hoveredBlockId = $state<string | null>(null);
    let confirmDeleteOpen = $state(false);
    let pendingDeleteBlockId = $state<string | null>(null);

    // ── Context-aware toolbar ──────────────────────────────────────────────
    /** The block that currently has keyboard focus */
    let focusedBlock = $state<{ id: string; type: string } | null>(null);

    /** Component refs — keyed by blockId */
    let blockRefs: Record<
        string,
        {
            applyFormat?: (t: string) => void;
            insertSnippet?: (t: string) => void;
            insertLinkSyntax?: (s: string) => void;
            replaceSelectionWithLink?: (s: string) => void;
            getSelectedText?: () => string;
        } | null
    > = {};

    function handleBlockFocusIn(blockId: string, blockType: string) {
        focusedBlock = { id: blockId, type: blockType };
    }

    function handleBlockFocusOut() {
        // Small delay so clicking a toolbar button doesn't clear focusedBlock
        // before the button's onclick fires
        setTimeout(() => {
            // Only clear if nothing inside the editor area is newly focused
            if (!document.activeElement?.closest(".editor-content-area")) {
                focusedBlock = null;
            }
        }, FOCUS_BLUR_DELAY_MS);
    }

    /** Dispatch a format action to the currently focused text/todo block */
    function toolbarFormat(type: string) {
        if (!focusedBlock) return;
        const ref = blockRefs[focusedBlock.id];
        ref?.applyFormat?.(type);
    }

    /** Insert a LaTeX snippet into the currently focused latex block */
    function toolbarLatex(snippet: string) {
        if (!focusedBlock) return;
        const ref = blockRefs[focusedBlock.id];
        ref?.insertSnippet?.(snippet);
    }

    /**
     * Called by RichTextBlock when user types `[[`.
     * Opens the link modal with a callback to insert at cursor.
     */
    function handleLinkStart(blockId: string) {
        const ref = blockRefs[blockId];
        openLinkModal({
            displayText: "",
            blockId,
            insertionCallback: (syntax: string) => {
                ref?.insertLinkSyntax?.(syntax);
            },
        });
    }

    /**
     * Toolbar Link button — opens the link modal with the
     * current selection text, if any.
     */
    function handleToolbarLink() {
        if (!focusedBlock) return;
        const ref = blockRefs[focusedBlock.id];
        const selectedText = ref?.getSelectedText?.() ?? "";
        const blockId = focusedBlock.id;

        openLinkModal({
            displayText: selectedText,
            blockId,
            insertionCallback: (syntax: string) => {
                if (selectedText) {
                    // Replace selection with pill syntax (Issue 4)
                    ref?.replaceSelectionWithLink?.(syntax);
                } else {
                    // Insert at cursor
                    ref?.insertLinkSyntax?.(syntax);
                }
            },
        });
    }

    // Watch for note changes and initialize ONCE per note
    // Also handles external updates via noteContentVersion
    $effect(() => {
        const content = $activeNoteContent;
        const noteId = $activeNoteId;
        const version = $noteContentVersion;

        // IMPORTANT: Verify content.noteId matches activeNoteId to prevent
        // displaying stale content from a different note during async loading
        if (content && noteId && content.noteId === noteId) {
            // Detect: new note OR version change (external update)
            const isNewNote = noteId !== initializedNoteId;
            const isExternalUpdate =
                noteId === initializedNoteId &&
                version !== lastInitializedVersion;

            if (isNewNote || isExternalUpdate) {
                if (isExternalUpdate) {
                    console.log(
                        "Detected external update, reinitializing view...",
                    );
                }

                // Initialize our non-reactive state
                initializedNoteId = noteId;
                lastInitializedVersion = version;
                currentTitle = content.title;
                currentBlocks = content.blocks;

                // Build content and language maps for blocks
                blockContents = {};
                blockLanguages = {};
                for (const block of content.blocks) {
                    blockContents[block.blockId] =
                        block.data?.content || block.data?.code || "";
                    if (block.type === "code") {
                        blockLanguages[block.blockId] =
                            (block.data?.language as string) || "plaintext";
                    }
                }

                // Trigger re-render to show the new blocks
                rerenderBlocks();
            }
        }
    });

    // Svelte action to initialize contenteditable ONCE
    function initContent(node: HTMLElement, blockId: string) {
        // Set initial content - this only runs once when element is created
        node.textContent = blockContents[blockId] || "";

        return {
            // No update needed - we don't want reactivity
            destroy() {},
        };
    }

    function handleTitleInput(e: Event) {
        const target = e.target as HTMLTextAreaElement;
        currentTitle = target.value;
        // Auto-resize
        target.style.height = "auto";
        target.style.height = target.scrollHeight + "px";
        // Save
        triggerSave();
    }

    function handleBlockInput(blockId: string, e: Event) {
        const target = e.target as HTMLElement;
        blockContents[blockId] = target.innerText || "";
        triggerSave();
    }

    function convertBlock(blockId: string, targetType: string) {
        const block = currentBlocks.find(b => b.blockId === blockId);
        if (block) {
            block.type = targetType;
            if (targetType === "code") {
                blockLanguages[blockId] = "plaintext";
            }
            // Clear content for blocks that use the shortcut triggers
            blockContents[blockId] = "";
            triggerSave();
            rerenderBlocks();
        }
    }

    /** Called by LinkedBlock's onchange — receives plain text with [[links]] preserved. */
    function handleLinkedBlockChange(blockId: string, text: string) {
        blockContents[blockId] = text;
        triggerSave();
    }

    /** Called by CodeBlock on content change. */
    function handleCodeBlockChange(blockId: string, code: string) {
        blockContents[blockId] = code;
        triggerSave();
    }

    /** Called by CodeBlock when the user changes the language. */
    function handleCodeLanguageChange(blockId: string, lang: string) {
        blockLanguages[blockId] = lang;
        // Also update the block's data directly so triggerSave picks it up
        const block = currentBlocks.find((b) => b.blockId === blockId);
        if (block) {
            block.data = { ...block.data, language: lang };
        }
        triggerSave();
    }

    /** Called by CodeBlock when user presses Escape to exit the block. */
    function handleCodeBlockEscape(blockId: string) {
        // Move focus to the block wrapper so keyboard navigation works
        const wrapper = document.querySelector(
            `[data-block-id="${blockId}"]`,
        )?.closest(".block-wrapper");
        if (wrapper instanceof HTMLElement) {
            wrapper.focus();
        }
    }

    /**
     * Called by CanvasBlock on blur/save — updates block data and triggers note save.
     * The data arg carries { canvas_ref, thumbnail_ref, size } from the block.
     */
    function handleCanvasBlockChange(blockId: string, newData: object) {
        // SAFETY: ignore stale change callbacks from a previous note's CanvasBlock
        if ($activeNoteId !== initializedNoteId) return;

        const block = currentBlocks.find((b) => b.blockId === blockId);
        if (block) {
            block.data = { ...block.data, ...newData };
        }
        triggerSave();
    }

    function handleTableBlockChange(updatedBlock: any) {
        if ($activeNoteId !== initializedNoteId) return;
        const blockId = updatedBlock.blockId || updatedBlock.block_id;
        const index = currentBlocks.findIndex((b) => b.blockId === blockId);
        if (index !== -1) {
            currentBlocks[index] = { ...updatedBlock, blockId };
            blockContents[blockId] = "";
            triggerSave();
        } else {
            console.error("[TableBlock] handleTableBlockChange: block not found in currentBlocks", blockId);
        }
    }

    /** Navigate to a linked note (and optionally scroll to a block). */
    async function handleNavigate(noteId: string, blockId: string | null) {
        await loadNote(noteId);
        if (blockId) {
            // Wait for DOM then scroll to block
            await new Promise((r) => setTimeout(r, NAVIGATE_SCROLL_DELAY_MS));
            const el = document.querySelector(`[data-block-id="${blockId}"]`);
            if (el instanceof HTMLElement) {
                el.scrollIntoView({ behavior: "smooth", block: "center" });
                el.focus();
            }
        }
    }

    function triggerSave() {
        if (!initializedNoteId) return;
        
        // Build blocks array from our non-reactive storage
        const blocksToSave = currentBlocks.map((block) => {
            // Table and canvas blocks own their data completely —
            // don't inject content/code fields into them.
            if (block.type === "table" || block.type === "canvas") {
                return { ...block };
            }
            return {
                ...block,
                data: {
                    ...block.data,
                    content: blockContents[block.blockId] || block.data?.content,
                    code:
                        block.type === "code"
                            ? blockContents[block.blockId]
                            : block.data?.code,
                    ...(block.type === "code"
                        ? { language: blockLanguages[block.blockId] || "plaintext" }
                        : {}),
                },
            };
        });
        saveNoteContentDebounced(initializedNoteId, currentTitle, blocksToSave);
    }

    // ========== Block Operations ==========

    /** Force a Svelte re-render of the block list via a destroy/recreate cycle. */
    function rerenderBlocks() {
        showBlocks = false;
        queueMicrotask(() => {
            showBlocks = true;
        });
    }

    async function insertBlockAt(index: number, type: string = "text") {
        if (!$activeNoteId) return;
        
        const newBlock = await createBlockCmd($activeNoteId, type);
        if (!newBlock) return;

        currentBlocks = [
            ...currentBlocks.slice(0, index),
            newBlock,
            ...currentBlocks.slice(index),
        ];
        blockContents[newBlock.blockId] = "";

        // Let the keyed {#each} handle the surgical DOM insert — no rerenderBlocks()
        queueMicrotask(() => {
            // Focus the new block after render
            queueMicrotask(() => {
                const el = document.querySelector(
                    `[data-block-id="${newBlock.blockId}"]`,
                );
                if (el instanceof HTMLElement) {
                    el.focus();
                }
            });
        });
        triggerSave();
    }

    function appendBlock() {
        insertBlockAt(currentBlocks.length, "text");
    }

    function requestDeleteBlock(blockId: string) {
        // Check if user has suppressed the confirmation
        const suppressed =
            localStorage.getItem("sushi:confirmDelete") === "true";
        if (suppressed) {
            executeDeleteBlock(blockId);
        } else {
            pendingDeleteBlockId = blockId;
            confirmDeleteOpen = true;
        }
    }

    function executeDeleteBlock(blockId: string) {
        currentBlocks = currentBlocks.filter((b) => b.blockId !== blockId);
        delete blockContents[blockId];
        confirmDeleteOpen = false;
        pendingDeleteBlockId = null;
        hoveredBlockId = null;

        // Keyed {#each} handles DOM removal surgically — no rerenderBlocks()
        triggerSave();
    }

    function moveBlock(blockId: string, direction: "up" | "down") {
        const idx = currentBlocks.findIndex((b) => b.blockId === blockId);
        if (idx < 0) return;

        const targetIdx = direction === "up" ? idx - 1 : idx + 1;
        if (targetIdx < 0 || targetIdx >= currentBlocks.length) return;

        const copy = [...currentBlocks];
        [copy[idx], copy[targetIdx]] = [copy[targetIdx], copy[idx]];
        currentBlocks = copy;

        triggerSave();
    }

    function reorderBlock(fromIndex: number, toIndex: number) {
        if (fromIndex === toIndex) return;
        const copy = [...currentBlocks];
        const [moved] = copy.splice(fromIndex, 1);
        copy.splice(toIndex, 0, moved);
        currentBlocks = copy;

        triggerSave();
    }

    function handleBlockMouseUp() {
        const result = endBlockDrag();
        if (result) {
            const [from, to] = result;
            reorderBlock(from, to);
        }
    }

    // ── Global keyboard shortcuts ─────────────────────────────────────────

    function handleGlobalKeydown(e: KeyboardEvent): void {
        // Ctrl+Enter: insert a new text block below the focused block
        if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
            e.preventDefault();
            if (!focusedBlock) return;
            const idx = currentBlocks.findIndex(
                (b) => b.blockId === focusedBlock!.id,
            );
            if (idx < 0) return;
            insertBlockAt(idx + 1, "text");
        }
    }

    // ── Arrow key block navigation ────────────────────────────────────────

    function handleMoveToNext(blockId: string): void {
        const idx = currentBlocks.findIndex((b) => b.blockId === blockId);
        if (idx < 0 || idx >= currentBlocks.length - 1) return;

        const nextBlock = currentBlocks[idx + 1];
        const nextEl = document.querySelector<HTMLElement>(
            `[data-block-id="${nextBlock.blockId}"]`,
        );
        if (nextEl) {
            nextEl.focus();
            // Delay cursor placement: handleFocus rebuilds innerHTML first
            requestAnimationFrame(() => {
                const range = document.createRange();
                const sel = window.getSelection();
                range.selectNodeContents(nextEl);
                range.collapse(true);
                sel?.removeAllRanges();
                sel?.addRange(range);
            });
        }
    }

    function handleMoveToPrev(blockId: string): void {
        const idx = currentBlocks.findIndex((b) => b.blockId === blockId);
        if (idx <= 0) return;

        const prevBlock = currentBlocks[idx - 1];
        const prevEl = document.querySelector<HTMLElement>(
            `[data-block-id="${prevBlock.blockId}"]`,
        );
        if (prevEl) {
            prevEl.focus();
            // Delay cursor placement: handleFocus rebuilds innerHTML first
            requestAnimationFrame(() => {
                const range = document.createRange();
                const sel = window.getSelection();
                range.selectNodeContents(prevEl);
                range.collapse(false);
                sel?.removeAllRanges();
                sel?.addRange(range);
            });
        }
    }
</script>

<svelte:window onmouseup={handleBlockMouseUp} onkeydown={handleGlobalKeydown} />

<div class="h-screen flex-grow bg-neutral-900 flex flex-col font-mono min-w-0">
    <!-- Editor Toolbar -->
    <div class="h-12 border-b border-neutral-800 flex items-center px-6 gap-2">
        <button
            class="p-1.5 text-neutral-400 hover:text-neutral-100 hover:bg-neutral-800 rounded transition-colors"
            onclick={() => ($isLeftPanelOpen = !$isLeftPanelOpen)}
            title={$isLeftPanelOpen ? "Close Explorer" : "Open Explorer"}
        >
            {#if $isLeftPanelOpen}
                <PanelLeftClose size={16} />
            {:else}
                <PanelLeftOpen size={16} />
            {/if}
        </button>
        <div class="w-px h-4 bg-neutral-800 mx-1"></div>

        {#if $currentView.type === 'pdf'}
            <!-- ── PDF toolbar ── -->
            {#if $pdfNavState}
                {@const nav = $pdfNavState}
                <div class="pdf-top-bar" style="display: flex; align-items: center; gap: 8px;">
                    <!-- Page navigation -->
                    <div class="page-nav" style="display: flex; align-items: center; gap: 4px;">
                        <button class="toolbar-fmt-btn" onclick={nav.goPrev} disabled={nav.pageNum === 0}>
                            <ChevronLeft size={16}/>
                        </button>
                        <input
                            type="number"
                            value={nav.pageNum + 1}
                            min="1"
                            max={nav.pageCount}
                            onchange={(e) => nav.goToPage(parseInt(e.currentTarget.value) - 1)}
                            class="font-mono text-xs"
                            style="width: 48px; height: 24px; text-align: center; background: #1a1a1a; border: 1px solid #333; color: white; border-radius: 4px;"
                        />
                        <span class="text-xs text-neutral-400">/ {nav.pageCount}</span>
                        <button class="toolbar-fmt-btn" onclick={nav.goNext} disabled={nav.pageNum === nav.pageCount - 1}>
                            <ChevronRight size={16}/>
                        </button>
                    </div>

                    <!-- Zoom controls -->
                    <div class="zoom-controls" style="display: flex; align-items: center; gap: 4px; margin-left: 12px;">
                        <button class="toolbar-fmt-btn" onclick={() => nav.setZoom(nav.zoomLevel * 0.9)}>
                            <Minus size={14}/>
                        </button>
                        
                        <div style="display: flex; align-items: center;">
                            <input
                                type="number"
                                value={Math.round(nav.zoomLevel * 100)}
                                min="10"
                                max="400"
                                onchange={(e) => nav.setZoom(parseInt(e.currentTarget.value) / 100)}
                                class="font-mono text-xs"
                                style="width: 48px; height: 24px; text-align: center; background: #1a1a1a; border: 1px solid #333; color: white; border-radius: 4px; border-right: none; border-top-right-radius: 0; border-bottom-right-radius: 0;"
                            />
                            <span class="font-mono" style="background: #1a1a1a; border: 1px solid #333; padding-right: 6px; font-size: 12px; height: 24px; line-height: 22px; color: #a3a3a3; border-left: none; border-top-right-radius: 4px; border-bottom-right-radius: 4px;">%</span>
                        </div>
                        
                        <select onchange={(e) => {
                            const val = e.currentTarget.value;
                            if (val === 'fit-page') nav.fitToPage();
                            else if (val === 'fit-width') nav.fitToWidth();
                            else nav.setZoom(parseFloat(val));
                            e.currentTarget.value = ''; // reset dropdown after selection
                        }} class="font-mono focus:outline-none" style="background: #1a1a1a; border: 1px solid #333; color: white; border-radius: 4px; height: 24px; padding: 0 4px; font-size: 12px;">
                            <option value="" disabled selected>Zoom</option>
                            <option value="fit-page">Fit Page</option>
                            <option value="fit-width">Fit Width</option>
                            <option value="2">200%</option>
                            <option value="1.5">150%</option>
                            <option value="1">100%</option>
                            <option value="0.75">75%</option>
                            <option value="0.5">50%</option>
                            <option value="0.25">25%</option>
                        </select>
                        
                        <button class="toolbar-fmt-btn" onclick={() => nav.setZoom(nav.zoomLevel * 1.1)}>
                            <Plus size={14}/>
                        </button>
                    </div>

                    <!-- View mode toggle (Phase 13.5) -->
                    {#if nav.toggleViewMode}
                        <div class="view-mode-toggle" role="group"
                             style="display: flex; gap: 2px; margin-left: 8px; border-left: 1px solid #333; padding-left: 8px;">
                            <button class="toolbar-fmt-btn"
                                    class:active-view-mode={nav.viewMode === 'single_page'}
                                    onclick={() => nav.toggleViewMode()}
                                    title="Single page">
                                <svg width="16" height="16" viewBox="0 0 16 16" fill="none"
                                     stroke="currentColor" stroke-width="1.5">
                                    <rect x="3" y="2" width="10" height="12" rx="1"/>
                                </svg>
                            </button>
                            <button class="toolbar-fmt-btn"
                                    class:active-view-mode={nav.viewMode === 'continuous'}
                                    onclick={() => nav.toggleViewMode()}
                                    title="Continuous scroll">
                                <svg width="16" height="16" viewBox="0 0 16 16" fill="none"
                                     stroke="currentColor" stroke-width="1.5">
                                    <rect x="3" y="1" width="10" height="6" rx="1"/>
                                    <rect x="3" y="9" width="10" height="6" rx="1"/>
                                </svg>
                            </button>
                        </div>
                    {/if}
                </div>
            {:else}
                <span class="text-xs text-neutral-500 italic select-none">Loading PDF...</span>
            {/if}
        {:else if focusedBlock?.type === "table" && $activeTableToolbar}
            {@const tb = $activeTableToolbar}
            <!-- ── Table toolbar ── -->
            <div class="table-toolbar flex items-center gap-1 overflow-x-auto w-full h-full text-neutral-300" onmousedown={(e) => {
                if ((e.target as HTMLElement).tagName !== 'SELECT') e.preventDefault();
            }}>
                <button class="px-2 py-1.5 flex items-center gap-1.5 hover:bg-neutral-800 font-medium text-xs rounded transition-colors whitespace-nowrap" onclick={() => tb.addRow('below')} title="Add Row Below"><Rows size={14} class="text-neutral-400" /> Row</button>
                <button class="px-2 py-1.5 flex items-center gap-1.5 hover:bg-neutral-800 font-medium text-xs rounded transition-colors whitespace-nowrap" onclick={() => tb.addCol('right')} title="Add Column Right"><Columns size={14} class="text-neutral-400" /> Col</button>
                
                <div class="w-px h-4 bg-neutral-800 mx-1 flex-shrink-0"></div>
                
                <button class="px-2 py-1.5 flex items-center gap-1.5 hover:bg-red-500/10 hover:text-red-400 text-xs rounded transition-colors disabled:opacity-50 whitespace-nowrap group" onclick={tb.deleteRow} disabled={!tb.canDeleteRow} title="Delete Row"><Trash2 size={14} class="text-neutral-500 group-hover:text-red-400 transition-colors" /> Row</button>
                <button class="px-2 py-1.5 flex items-center gap-1.5 hover:bg-red-500/10 hover:text-red-400 text-xs rounded transition-colors disabled:opacity-50 whitespace-nowrap group" onclick={tb.deleteCol} disabled={!tb.canDeleteCol} title="Delete Column"><Trash2 size={14} class="text-neutral-500 group-hover:text-red-400 transition-colors" /> Col</button>
                
                <div class="w-px h-4 bg-neutral-800 mx-1 flex-shrink-0"></div>
                
                <!-- Align group -->
                <div class="flex items-center gap-0.5 flex-shrink-0 bg-neutral-800/50 p-0.5 rounded-md">
                    <button class="w-6 h-6 flex items-center justify-center hover:bg-neutral-700 rounded-sm disabled:opacity-50 transition-colors" onclick={() => tb.setAlign('left')} disabled={!tb.hasSelectedCell} title="Align Left"><AlignLeft size={14} /></button>
                    <button class="w-6 h-6 flex items-center justify-center hover:bg-neutral-700 rounded-sm disabled:opacity-50 transition-colors" onclick={() => tb.setAlign('center')} disabled={!tb.hasSelectedCell} title="Align Center"><AlignCenter size={14} /></button>
                    <button class="w-6 h-6 flex items-center justify-center hover:bg-neutral-700 rounded-sm disabled:opacity-50 transition-colors" onclick={() => tb.setAlign('right')} disabled={!tb.hasSelectedCell} title="Align Right"><AlignRight size={14} /></button>
                </div>
                
                <div class="w-px h-4 bg-neutral-800 mx-1 flex-shrink-0"></div>
                
                <!-- Type Selector -->
                <select
                    class="bg-neutral-800/50 border border-neutral-700/50 px-2 py-1 min-w-[80px] outline-none text-xs rounded-md hover:bg-neutral-700 transition-colors cursor-pointer flex-shrink-0 focus:border-blue-500/50"
                    disabled={!tb.hasSelectedCell}
                    value={tb.selectedColType}
                    onchange={(e) => tb.setType(e.currentTarget.value as any)}
                    title="Column Type"
                >
                    <option value="text" class="bg-neutral-900 text-neutral-200">Text</option>
                    <option value="number" class="bg-neutral-900 text-neutral-200">Number</option>
                    <option value="checkbox" class="bg-neutral-900 text-neutral-200">Check</option>
                    <option value="select" class="bg-neutral-900 text-neutral-200">Select</option>
                </select>
                
                <div class="w-px h-4 bg-neutral-800 mx-1 flex-shrink-0"></div>
                
                <button class="px-2 py-1.5 flex items-center gap-1.5 text-xs hover:bg-neutral-800 rounded transition-colors disabled:opacity-50 whitespace-nowrap {tb.isSortColSelected ? 'text-blue-400 bg-blue-500/10' : ''}" onclick={tb.cycleSort} disabled={!tb.hasSelectedCell} title="Sort Column">
                    <ArrowDownUp size={14} class={tb.isSortColSelected ? 'text-blue-400' : 'text-neutral-400'} />
                    Sort {tb.isSortColSelected ? (tb.sortDir === 'asc' ? '↑' : '↓') : ''}
                </button>
                {#if tb.isSortActive}
                    <button class="px-2 py-1 text-xs text-blue-500 font-bold hover:bg-blue-500/10 rounded transition-colors whitespace-nowrap" onclick={tb.applySort} title="Apply Sort permanently">Apply</button>
                    <button class="px-1 text-xs text-neutral-500 hover:text-neutral-300 hover:bg-neutral-800 rounded transition-colors flex-shrink-0" onclick={tb.clearSort} title="Clear Sort">✕</button>
                {/if}
                
                <div class="w-px h-4 bg-neutral-800 mx-1 flex-shrink-0"></div>
                
                <div class="flex items-center gap-0.5 flex-shrink-0">
                    <button class="px-2 py-1.5 flex items-center gap-1 text-xs rounded transition-colors {tb.hasHeaderRow ? 'bg-blue-500/10 text-blue-400' : 'hover:bg-neutral-800 text-neutral-400'}" onclick={() => tb.toggleProp('has_header_row')} title="Toggle Header Row">
                        <Rows size={14} /> Head
                    </button>
                    <button class="px-2 py-1.5 flex items-center gap-1 text-xs rounded transition-colors {tb.stripeRows ? 'bg-blue-500/10 text-blue-400' : 'hover:bg-neutral-800 text-neutral-400'}" onclick={() => tb.toggleProp('stripe_rows')} title="Toggle Stripes">
                        <PaintBucket size={14} /> Stripe
                    </button>
                </div>
                
                <div class="flex-1"></div>
                
                <div class="flex items-center gap-1 mr-2">
                    <button class="px-2 py-1.5 flex items-center gap-1.5 text-xs hover:bg-neutral-800 text-neutral-400 hover:text-neutral-200 rounded transition-colors whitespace-nowrap" onclick={() => tb.exportTable('markdown')} title="Export Markdown"><Download size={14} /> MD</button>
                    <button class="px-2 py-1.5 flex items-center gap-1.5 text-xs hover:bg-neutral-800 text-neutral-400 hover:text-neutral-200 rounded transition-colors whitespace-nowrap" onclick={() => tb.exportTable('csv')} title="Export CSV"><Download size={14} /> CSV</button>
                </div>
            </div>

        {:else if focusedBlock?.type === "text" || focusedBlock?.type === "todo"}
            <!-- ── Text / Markdown toolbar ── -->
            <button
                class="toolbar-fmt-btn"
                title="Bold (wraps selection)"
                onmousedown={(e) => {
                    e.preventDefault();
                    toolbarFormat("bold");
                }}
            >
                <Bold size={14} />
            </button>
            <button
                class="toolbar-fmt-btn"
                title="Italic (wraps selection)"
                onmousedown={(e) => {
                    e.preventDefault();
                    toolbarFormat("italic");
                }}
            >
                <Italic size={14} />
            </button>
            <button
                class="toolbar-fmt-btn"
                title="Strikethrough"
                onmousedown={(e) => {
                    e.preventDefault();
                    toolbarFormat("strike");
                }}
            >
                <Strikethrough size={14} />
            </button>
            <button
                class="toolbar-fmt-btn"
                title="Inline code"
                onmousedown={(e) => {
                    e.preventDefault();
                    toolbarFormat("code");
                }}
            >
                <Code size={14} />
            </button>
            <div class="w-px h-4 bg-neutral-800 mx-1"></div>
            <button
                class="toolbar-fmt-btn"
                title="Heading 1"
                onmousedown={(e) => {
                    e.preventDefault();
                    toolbarFormat("h1");
                }}
            >
                <Heading1 size={14} />
            </button>
            <button
                class="toolbar-fmt-btn"
                title="Heading 2"
                onmousedown={(e) => {
                    e.preventDefault();
                    toolbarFormat("h2");
                }}
            >
                <Heading2 size={14} />
            </button>
            <button
                class="toolbar-fmt-btn"
                title="Heading 3"
                onmousedown={(e) => {
                    e.preventDefault();
                    toolbarFormat("h3");
                }}
            >
                <Heading3 size={14} />
            </button>
            <div class="w-px h-4 bg-neutral-800 mx-1"></div>
            <button
                class="toolbar-fmt-btn"
                title="Bullet list (new line)"
                onmousedown={(e) => {
                    e.preventDefault();
                    toolbarFormat("list");
                }}
            >
                <List size={14} />
            </button>
            <button
                class="toolbar-fmt-btn"
                title="Blockquote"
                onmousedown={(e) => {
                    e.preventDefault();
                    toolbarFormat("quote");
                }}
            >
                <Quote size={14} />
            </button>
            <button
                class="toolbar-fmt-btn"
                title="Horizontal rule"
                onmousedown={(e) => {
                    e.preventDefault();
                    toolbarFormat("hr");
                }}
            >
                <Minus size={14} />
            </button>
            <div class="w-px h-4 bg-neutral-800 mx-1"></div>
            <button
                class="toolbar-fmt-btn"
                title="Insert link ([[)"
                onmousedown={(e) => {
                    e.preventDefault();
                    handleToolbarLink();
                }}
            >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/>
                    <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>
                </svg>
            </button>
        {:else if focusedBlock?.type === "latex"}
            <!-- ── LaTeX toolbar ── -->
            <span
                class="text-[10px] font-semibold text-orange-500 font-mono tracking-widest mr-1"
                >LaTeX</span
            >
            <div class="w-px h-4 bg-neutral-800 mx-1"></div>
            {#each latexSnippets as item}
                {#if item.sep}
                    <div class="w-px h-4 bg-neutral-800 mx-1"></div>
                {:else}
                    <button
                        class="toolbar-fmt-btn font-mono text-xs"
                        title={item.title}
                        onmousedown={(e) => {
                            e.preventDefault();
                            toolbarLatex(item.snippet);
                        }}>{item.label}</button
                    >
                {/if}
            {/each}
        {:else}
            <!-- No block focused — subtle hint -->
            <span class="text-xs text-neutral-700 italic select-none"
                >Select a block to format</span
            >
        {/if}

        <div class="flex-grow"></div>
        {#if $isSavingNote}
            <span class="text-xs text-yellow-500 flex items-center gap-1">
                <Loader2 size={12} class="animate-spin" />
                Saving...
            </span>
        {:else if $activeNoteContent}
            <span class="text-xs text-neutral-600">Saved</span>
        {/if}

        <div class="w-px h-4 bg-neutral-800 mx-2"></div>
        <button
            class="p-1.5 text-neutral-400 hover:text-neutral-100 hover:bg-neutral-800 rounded transition-colors"
            onclick={() => ($isRightPanelOpen = !$isRightPanelOpen)}
            title={$isRightPanelOpen
                ? "Close Details Panel"
                : "Open Details Panel"}
        >
            {#if $isRightPanelOpen}
                <PanelRightClose size={16} />
            {:else}
                <PanelRightOpen size={16} />
            {/if}
        </button>
    </div>

    <!-- Editor Content -->
    {#if $currentView.type === "canvas"}
        <div class="flex-grow flex flex-col overflow-hidden w-full h-full">
            <InfiniteCanvas canvasId={$currentView.canvasId} filePath={$currentView.filePath} />
        </div>
    {:else if $currentView.type === "pdf"}
        <div class="flex-grow flex flex-col overflow-hidden w-full h-full">
            {#key $currentView.filePath}
                <PDFViewer filePath={$currentView.filePath} />
            {/key}
        </div>
    {:else}
        <div class="flex-grow overflow-y-auto editor-content-area">
        <div class="p-12 max-w-4xl mx-auto w-full">
            {#if $currentView.type === "book"}
                <NotebookCanvasPlaceholder bookId={$currentView.bookId} filePath={$currentView.filePath} />
            {:else if $isLoadingNote}
            <div class="flex items-center justify-center h-64 text-neutral-500">
                <Loader2 size={32} class="animate-spin" />
            </div>
        {:else if !$activeNoteId || $currentView.type === "empty"}
            <!-- No note selected — branded home -->
            <div
                class="flex flex-col items-center justify-center h-full text-neutral-500 gap-4"
            >
                <img
                    src="/logo2.png"
                    alt="Sushi"
                    class="w-20 h-20 object-contain opacity-40"
                />
                <p class="text-lg font-semibold text-neutral-400">Sushi</p>
                <p class="text-sm">
                    Select a note from the sidebar or create a new one
                </p>
            </div>
        {:else if showBlocks && initializedNoteId}
            <!-- Key on initializedNoteId to force full re-render when note changes -->
            {#key initializedNoteId}
                <!-- Title -->
                <textarea
                    class="text-4xl font-bold text-neutral-100 mb-8 outline-none bg-transparent w-full placeholder:text-neutral-600 resize-none overflow-hidden h-auto block"
                    maxlength="256"
                    rows="1"
                    placeholder="Untitled Note"
                    value={currentTitle}
                    oninput={handleTitleInput}
                    onkeydown={(e) => {
                        if (e.key === "Enter") {
                            e.preventDefault();
                            const firstBlock =
                                document.querySelector(".editor-block");
                            if (firstBlock instanceof HTMLElement) {
                                firstBlock.focus();
                            }
                        }
                    }}
                ></textarea>

                <!-- Blocks -->
                <div
                    class="blocks-container"
                    class:block-dragging-active={$isBlockDragging}
                >
                    {#if currentBlocks.length === 0}
                        <GhostBlock onadd={appendBlock} />
                    {:else}
                        {#each currentBlocks as block, i (block.blockId)}
                            <!-- Inserter between blocks -->
                            {#if i > 0}
                                <BlockInserter
                                    oninsert={(type: string) =>
                                        insertBlockAt(i, type)}
                                />
                            {/if}

                            <!-- Block wrapper with toolbar and drag handle -->
                            <!-- svelte-ignore a11y_no_static_element_interactions -->
                            <div
                                class="block-wrapper"
                                class:block-hovered={hoveredBlockId ===
                                    block.blockId}
                                class:block-dragging={$isBlockDragging &&
                                    $dragBlockIndex === i}
                                class:block-drop-above={$isBlockDragging &&
                                    $dropTargetIndex === i &&
                                    $dragBlockIndex > i}
                                class:block-drop-below={$isBlockDragging &&
                                    $dropTargetIndex === i &&
                                    $dragBlockIndex < i}
                                onmouseenter={() => {
                                    hoveredBlockId = block.blockId;
                                    if ($isBlockDragging) updateDropTarget(i);
                                }}
                                onmouseleave={() => (hoveredBlockId = null)}
                                onfocusin={() =>
                                    handleBlockFocusIn(
                                        block.blockId,
                                        block.type,
                                    )}
                                onfocusout={handleBlockFocusOut}
                            >
                                <!-- Drag handle -->
                                <!-- svelte-ignore a11y_no_static_element_interactions -->
                                <div
                                    class="drag-handle"
                                    onmousedown={(e) => {
                                        e.preventDefault();
                                        if (e.button === 0) startBlockDrag(i);
                                    }}
                                    title="Hold to drag"
                                >
                                    <div class="handle-dots">
                                        <span></span><span></span><span></span>
                                        <span></span><span></span><span></span>
                                    </div>
                                </div>
                                <BlockToolbar
                                    visible={hoveredBlockId === block.blockId}
                                    isFirst={i === 0}
                                    isLast={i === currentBlocks.length - 1}
                                    ondelete={() =>
                                        requestDeleteBlock(block.blockId)}
                                    onmoveup={() =>
                                        moveBlock(block.blockId, "up")}
                                    onmovedown={() =>
                                        moveBlock(block.blockId, "down")}
                                />

                                {#if block.type === "text"}
                                    <!-- RichTextBlock: markdown + KaTeX + links, Typora-style edit -->
                                    <RichTextBlock
                                        bind:this={blockRefs[block.blockId]}
                                        blockId={block.blockId}
                                        initialContent={blockContents[
                                            block.blockId
                                        ] || ""}
                                        notesList={$notesList}
                                        className="text-neutral-300 p-3"
                                        onchange={handleLinkedBlockChange}
                                        onconvert={convertBlock}
                                        onnavigate={handleNavigate}
                                        onlinkstart={handleLinkStart}
                                        onmovetonext={handleMoveToNext}
                                        onmovetoprev={handleMoveToPrev}
                                    />
                                {:else if block.type === "code"}
                                    <CodeBlock
                                        blockId={block.blockId}
                                        initialCode={blockContents[
                                            block.blockId
                                        ] || ""}
                                        initialLanguage={blockLanguages[
                                            block.blockId
                                        ] || "plaintext"}
                                        onchange={handleCodeBlockChange}
                                        onlanguagechange={handleCodeLanguageChange}
                                        onescape={handleCodeBlockEscape}
                                    />
                                {:else if block.type === "todo"}
                                    <div class="flex items-start gap-2 p-3">
                                        <input
                                            type="checkbox"
                                            checked={block.data?.checked ||
                                                false}
                                            class="accent-orange-500 mt-1 flex-shrink-0"
                                        />
                                        <RichTextBlock
                                            bind:this={blockRefs[block.blockId]}
                                            blockId={block.blockId}
                                            initialContent={blockContents[
                                                block.blockId
                                            ] || ""}
                                            notesList={$notesList}
                                            className="text-neutral-300 flex-1"
                                            onchange={handleLinkedBlockChange}
                                            onconvert={convertBlock}
                                            onnavigate={handleNavigate}
                                            onlinkstart={handleLinkStart}
                                        />
                                    </div>
                                {:else if block.type === "latex"}
                                    <LaTeXBlock
                                        bind:this={blockRefs[block.blockId]}
                                        blockId={block.blockId}
                                        initialContent={blockContents[
                                            block.blockId
                                        ] || ""}
                                        className="p-1"
                                        onchange={handleLinkedBlockChange}
                                    />
                                {:else if block.type === "canvas"}
                                    <CanvasBlock
                                        blockId={block.blockId}
                                        noteId={initializedNoteId!}
                                        initialData={block.data as any}
                                        onchange={handleCanvasBlockChange}
                                    />
                                {:else if block.type === "table"}
                                    <TableBlock 
                                        block={block as any} 
                                        noteId={initializedNoteId!} 
                                        on:change={(e) => handleTableBlockChange(e.detail)}
                                        on:focus={() => handleBlockFocusIn(block.blockId, block.type)}
                                        on:blur={handleBlockFocusOut}
                                        on:delete={() => requestDeleteBlock(block.blockId)}
                                    />
                                {:else}
                                    <div
                                        class="editor-block text-neutral-300 outline-none p-3 whitespace-pre-wrap"
                                        contenteditable="true"
                                        data-block-id={block.blockId}
                                        use:initContent={block.blockId}
                                        oninput={(e) =>
                                            handleBlockInput(block.blockId, e)}
                                    ></div>
                                {/if}
                            </div>
                        {/each}

                        <!-- Inserter after last block + ghost block -->
                        <BlockInserter
                            oninsert={(type: string) =>
                                insertBlockAt(currentBlocks.length, type)}
                        />
                        <GhostBlock onadd={appendBlock} />
                    {/if}
                </div>
            {/key}
        {:else}
            <div class="text-neutral-500 text-center py-8">Loading note...</div>
        {/if}
    </div>
    </div>
{/if}
</div>

<!-- Delete confirmation dialog -->
<ConfirmDialog
    open={confirmDeleteOpen}
    title="Delete Block"
    message="Are you sure you want to delete this block? This action cannot be undone."
    confirmLabel="Delete"
    localStorageKey="sushi:confirmDelete"
    onconfirm={() => {
        if (pendingDeleteBlockId) {
            executeDeleteBlock(pendingDeleteBlockId);
        }
    }}
    oncancel={() => {
        confirmDeleteOpen = false;
        pendingDeleteBlockId = null;
    }}
/>

<!-- Link modal -->
<LinkModal />

<style>
    /* Context-aware toolbar format buttons */
    .toolbar-fmt-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-width: 26px;
        height: 26px;
        padding: 0 4px;
        border-radius: 4px;
        background: none;
        border: none;
        color: #9ca3af;
        cursor: pointer;
        transition:
            background 0.1s,
            color 0.1s;
        line-height: 1;
    }
    .toolbar-fmt-btn:hover {
        background: #2d2d2d;
        color: #f3f4f6;
    }
    .toolbar-fmt-btn:active {
        background: rgba(249, 115, 22, 0.15);
        color: #f97316;
    }
    .toolbar-fmt-btn.active-view-mode {
        background: #2d2d2d;
        color: #f3f4f6;
        box-shadow: inset 0 0 0 1px #404040;
    }

    .blocks-container {
        display: flex;
        flex-direction: column;
        gap: 2px;
    }

    /* Prevent text selection while dragging blocks */
    :global(.block-dragging-active) {
        user-select: none !important;
        -webkit-user-select: none !important;
    }

    .block-wrapper {
        position: relative;
        border: 1px solid transparent;
        border-radius: 8px;
        transition:
            border-color 0.15s ease,
            margin 0.25s ease,
            opacity 0.2s ease;
        padding-left: 24px;
    }

    .block-wrapper.block-hovered {
        border-color: #404040;
    }

    /* Drag handle */
    .drag-handle {
        position: absolute;
        left: 0;
        top: 0;
        bottom: 0;
        width: 20px;
        display: flex;
        align-items: center;
        justify-content: center;
        cursor: grab;
        opacity: 0;
        transition: opacity 0.15s ease;
        border-radius: 4px 0 0 4px;
    }

    .block-wrapper.block-hovered .drag-handle,
    .block-wrapper:hover .drag-handle {
        opacity: 1;
    }

    .drag-handle:hover {
        background: #333;
    }

    .drag-handle:active {
        cursor: grabbing;
    }

    .handle-dots {
        display: grid;
        grid-template-columns: repeat(2, 4px);
        gap: 2px;
    }

    .handle-dots span {
        width: 4px;
        height: 4px;
        border-radius: 50%;
        background: #666;
    }

    /* Dragging state */
    .block-wrapper.block-dragging {
        opacity: 0.35;
        border-color: #525252;
        border-style: dashed;
    }

    /* Drop target ghost placeholder — translucent orange box */
    .block-wrapper.block-drop-above {
        margin-top: 56px;
    }

    .block-wrapper.block-drop-above::before {
        content: "";
        position: absolute;
        left: 24px;
        right: 0;
        top: -52px;
        height: 48px;
        border: 2px dashed rgba(249, 115, 22, 0.6);
        border-radius: 8px;
        background: rgba(249, 115, 22, 0.06);
        pointer-events: none;
    }

    .block-wrapper.block-drop-below {
        margin-bottom: 56px;
    }

    .block-wrapper.block-drop-below::after {
        content: "";
        position: absolute;
        left: 24px;
        right: 0;
        bottom: -52px;
        height: 48px;
        border: 2px dashed rgba(249, 115, 22, 0.6);
        border-radius: 8px;
        background: rgba(249, 115, 22, 0.06);
        pointer-events: none;
    }
</style>
