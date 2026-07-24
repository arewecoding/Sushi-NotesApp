<script lang="ts">
    /**
     * ChatPanel.svelte
     * ================
     * Grounded knowledge chat panel for the right sidebar.
     */

    import { onMount, tick } from "svelte";
    import {
        Bot,
        Send,
        Trash2,
        ChevronDown,
        ChevronUp,
        BookOpen,
        Database,
    } from "lucide-svelte";
    import {
        chatHistory,
        isRagLoading,
        isIndexBuilding,
        ragStatusData,
        sendRagQuery,
        buildRagIndex,
        refreshRagStatus,
        clearChat,
    } from "$lib/features/chat/ragStore";
    import type { ChatMessage } from "$lib/features/chat/ragStore";
    import { activeNoteContent, loadNote } from "$lib/features/notes/notesStore";

    let input = $state("");
    let messagesEl = $state<HTMLElement | null>(null);
    let expandedMetaIds = $state<Set<string>>(new Set());
    let scope = $state<"vault" | "note">("vault");

    function formatMessage(text: string): string {
        return text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
            .replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>')
            .replace(/\n/g, "<br>");
    }

    onMount(async () => {
        await refreshRagStatus();
        if ($chatHistory.length === 0) {
            chatHistory.update((h) => [
                ...h,
                {
                    id: "welcome",
                    role: "assistant",
                    content:
                        $ragStatusData?.state === "ready"
                            ? "👋 Hi! I can answer questions grounded in your notes.\n\nChoose whether to search your whole vault or just the current note, then ask away."
                            : "👋 Hi! Your knowledge index is not ready yet.\n\nOnce your API key is configured, click **Build Index** and I’ll answer from your notes.",
                    timestamp: Date.now(),
                } satisfies ChatMessage,
            ]);
        }
    });

    $effect(() => {
        const _ = $chatHistory;
        tick().then(() => {
            if (messagesEl) messagesEl.scrollTop = messagesEl.scrollHeight;
        });
    });

    $effect(() => {
        if (!$activeNoteContent && scope === "note") {
            scope = "vault";
        }
    });

    async function handleSend() {
        const query = input.trim();
        if (!query || $isRagLoading) return;
        input = "";
        await sendRagQuery(
            query,
            scope,
            scope === "note" ? ($activeNoteContent?.noteId ?? null) : null,
        );
    }

    function handleKeyDown(e: KeyboardEvent) {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    }

    function toggleMeta(id: string) {
        expandedMetaIds = new Set(
            expandedMetaIds.has(id)
                ? [...expandedMetaIds].filter((x) => x !== id)
                : [...expandedMetaIds, id],
        );
    }

    function formatLatency(latency: Record<string, number>): string {
        const total =
            latency.total ?? Object.values(latency).reduce((a, b) => a + b, 0);
        return total ? `${Math.round(total)}ms` : "–";
    }

    function strategyLabel(strategy: string): string {
        const map: Record<string, string> = {
            direct_recall: "Direct recall",
            lexical_grounded: "Lexical grounded",
            note_scope: "Current note",
            vault_scope: "Vault",
            error: "Error",
        };
        return map[strategy] ?? strategy;
    }

    function scopeLabel(value: "vault" | "note"): string {
        return value === "note" ? "This note" : "Whole vault";
    }

    async function openCitation(noteId: string) {
        await loadNote(noteId);
    }
</script>

<div class="flex flex-col h-full">
    <div
        class="flex items-center gap-1 px-3 py-2 border-b border-neutral-800 flex-shrink-0"
    >
        <button
            class="flex items-center gap-1.5 px-2.5 py-1.5 text-xs rounded
                   bg-orange-500/10 text-orange-400 hover:bg-orange-500/20
                   transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
            onclick={buildRagIndex}
            disabled={$isIndexBuilding || $isRagLoading}
            title="Rebuild the knowledge index from all vault notes"
        >
            <Database size={12} />
            {$isIndexBuilding ? "Indexing…" : "Build Index"}
        </button>

        <div class="flex items-center gap-1 p-0.5 rounded-lg bg-neutral-900/80">
            <button
                class="px-2.5 py-1.5 text-xs rounded-md transition-colors
                    {scope === 'vault'
                    ? 'bg-neutral-700 text-neutral-100'
                    : 'text-neutral-400 hover:text-neutral-200'}"
                onclick={() => (scope = "vault")}
                title="Search across the whole vault"
            >
                Whole vault
            </button>

            <button
                class="flex items-center gap-1 px-2.5 py-1.5 text-xs rounded-md transition-colors disabled:opacity-40 disabled:cursor-not-allowed
                    {scope === 'note'
                    ? 'bg-neutral-700 text-neutral-100'
                    : 'text-neutral-400 hover:text-neutral-200'}"
                onclick={() => (scope = "note")}
                disabled={!$activeNoteContent}
                title={$activeNoteContent
                    ? `Only use blocks from ${$activeNoteContent.title}`
                    : "Open a note to use note-only scope"}
            >
                <BookOpen size={12} />
                This note
            </button>
        </div>

        {#if $activeNoteContent && scope === "note"}
            <button
                class="flex items-center gap-1.5 px-2.5 py-1.5 text-xs rounded
                       bg-neutral-800 text-neutral-400 hover:text-neutral-200
                       hover:bg-neutral-700 transition-colors"
                onclick={() => (input = `Summarize "${$activeNoteContent?.title}"`)}
                title="Insert a note-focused prompt"
            >
                <BookOpen size={12} />
                Prompt
            </button>
        {/if}

        <div class="flex-grow"></div>

        <div
            class="w-2 h-2 rounded-full {$ragStatusData?.state === 'ready'
                ? 'bg-green-500'
                : $ragStatusData?.state === 'building'
                  ? 'bg-amber-400'
                  : 'bg-neutral-600'}"
            title={$ragStatusData
                ? `${$ragStatusData.blocksIndexed} indexed blocks`
                : "Knowledge index unavailable"}
        ></div>

        <button
            class="p-1 text-neutral-500 hover:text-neutral-300 transition-colors"
            onclick={clearChat}
            title="Clear chat"
        >
            <Trash2 size={13} />
        </button>
    </div>

    <div
        bind:this={messagesEl}
        class="flex-grow overflow-y-auto px-3 py-3 space-y-3 scroll-smooth"
    >
        {#each $chatHistory as msg (msg.id)}
            <div
                class="flex flex-col {msg.role === 'user'
                    ? 'items-end'
                    : 'items-start'}"
            >
                {#if msg.role === "user"}
                    <div
                        class="max-w-[85%] px-3 py-2 rounded-2xl rounded-tr-sm
                                bg-orange-500/20 text-orange-100 text-sm leading-relaxed"
                    >
                        {msg.content}
                    </div>
                {:else}
                    <div class="flex items-start gap-1.5 max-w-full">
                        <div
                            class="w-5 h-5 rounded-full bg-neutral-700 flex items-center
                                    justify-center flex-shrink-0 mt-0.5"
                        >
                            <Bot size={11} class="text-orange-400" />
                        </div>
                        <div class="flex-1 min-w-0">
                            <div
                                class="px-3 py-2.5 rounded-2xl rounded-tl-sm text-sm leading-relaxed
                                        {msg.isError
                                    ? 'bg-red-500/10 text-red-300 border border-red-500/20'
                                    : 'bg-neutral-800 text-neutral-200'}"
                            >
                                {@html formatMessage(msg.content)}
                            </div>

                            {#if msg.metadata}
                                <button
                                    class="flex items-center gap-1 mt-1 px-1.5 py-0.5 text-[10px]
                                           text-neutral-500 hover:text-neutral-400 transition-colors"
                                    onclick={() => toggleMeta(msg.id)}
                                >
                                    {#if expandedMetaIds.has(msg.id)}
                                        <ChevronUp size={10} />
                                    {:else}
                                        <ChevronDown size={10} />
                                    {/if}
                                    {scopeLabel(msg.metadata.scope)} · {strategyLabel(
                                        msg.metadata.strategy ?? "unknown",
                                    )} · {formatLatency(msg.metadata.latency)} · {msg.metadata.citationsCount}
                                    sources
                                </button>

                                {#if expandedMetaIds.has(msg.id)}
                                    <div
                                        class="mt-1 px-2 py-1.5 bg-neutral-800/50 rounded-lg
                                                border border-neutral-700/50 text-[11px]
                                                text-neutral-500 space-y-0.5"
                                    >
                                        <div>
                                            <span class="text-neutral-400"
                                                >Strategy:</span
                                            >
                                            {strategyLabel(
                                                msg.metadata.strategy ??
                                                    "unknown",
                                            )}
                                        </div>
                                        <div>
                                            <span class="text-neutral-400"
                                                >Grounded:</span
                                            >
                                            {msg.metadata.grounded === false
                                                ? "No"
                                                : "Yes"}
                                        </div>
                                        <div>
                                            <span class="text-neutral-400"
                                                >Retrieved:</span
                                            >
                                            {msg.metadata.blocksRetrieved} blocks
                                        </div>
                                        <div>
                                            <span class="text-neutral-400"
                                                >In context:</span
                                            >
                                            {msg.metadata.blocksInContext} blocks
                                        </div>
                                        <div>
                                            <span class="text-neutral-400"
                                                >Reranked:</span
                                            >
                                            {msg.metadata.blocksReranked} blocks
                                        </div>
                                        <div>
                                            <span class="text-neutral-400"
                                                >Context truncated:</span
                                            >
                                            {msg.metadata.contextTruncated
                                                ? "Yes"
                                                : "No"}
                                        </div>
                                        <div>
                                            <span class="text-neutral-400"
                                                >Latency:</span
                                            >
                                            {formatLatency(
                                                msg.metadata.latency,
                                            )}
                                        </div>
                                        {#if msg.metadata.model}
                                            <div>
                                                <span class="text-neutral-400"
                                                    >Model:</span
                                                >
                                                {msg.metadata.model}
                                            </div>
                                        {/if}
                                        {#if msg.metadata.errorCode}
                                            <div>
                                                <span class="text-neutral-400"
                                                    >Error:</span
                                                >
                                                {msg.metadata.errorCode}
                                            </div>
                                        {/if}
                                        {#if msg.metadata.citations.length > 0}
                                            <div class="pt-1 space-y-1">
                                                <div
                                                    class="text-neutral-400"
                                                >
                                                    Sources:
                                                </div>
                                                {#each msg.metadata.citations as citation}
                                                    <button
                                                        class="w-full text-left rounded border border-neutral-700/60 bg-neutral-900/40 px-2 py-1 hover:border-neutral-600 hover:bg-neutral-900/70 transition-colors"
                                                        onclick={() =>
                                                            openCitation(
                                                                citation.noteId,
                                                            )}
                                                        title="Open cited note"
                                                    >
                                                        <div
                                                            class="text-neutral-300"
                                                        >
                                                            [{citation.index}] {citation.noteTitle}
                                                        </div>
                                                        <div
                                                            class="text-neutral-500"
                                                        >
                                                            {citation.excerpt}
                                                        </div>
                                                    </button>
                                                {/each}
                                            </div>
                                        {/if}
                                    </div>
                                {/if}
                            {/if}
                        </div>
                    </div>
                {/if}
            </div>
        {/each}

        {#if $isRagLoading}
            <div class="flex items-center gap-1.5">
                <div
                    class="w-5 h-5 rounded-full bg-neutral-700 flex items-center justify-center"
                >
                    <Bot size={11} class="text-orange-400" />
                </div>
                <div
                    class="bg-neutral-800 px-3 py-2.5 rounded-2xl rounded-tl-sm flex gap-1 items-center"
                >
                    <span
                        class="w-1.5 h-1.5 bg-neutral-500 rounded-full animate-bounce [animation-delay:-0.3s]"
                    ></span>
                    <span
                        class="w-1.5 h-1.5 bg-neutral-500 rounded-full animate-bounce [animation-delay:-0.15s]"
                    ></span>
                    <span
                        class="w-1.5 h-1.5 bg-neutral-500 rounded-full animate-bounce"
                    ></span>
                </div>
            </div>
        {/if}
    </div>

    <div class="border-t border-neutral-800 p-3 flex-shrink-0">
        <div class="flex items-end gap-2 bg-neutral-800 rounded-xl px-3 py-2">
            <textarea
                class="flex-grow bg-transparent text-sm text-neutral-200
                       placeholder:text-neutral-600 outline-none resize-none
                       max-h-32 leading-relaxed"
                placeholder={`Ask about ${scope === "note" ? "this note" : "your notes"}…`}
                rows="1"
                bind:value={input}
                onkeydown={handleKeyDown}
                oninput={(e) => {
                    const t = e.target as HTMLTextAreaElement;
                    t.style.height = "auto";
                    t.style.height = Math.min(t.scrollHeight, 128) + "px";
                }}
                disabled={$isRagLoading}
            ></textarea>
            <button
                class="p-1.5 rounded-lg transition-colors flex-shrink-0
                       {input.trim() && !$isRagLoading
                    ? 'text-orange-400 hover:text-orange-300 hover:bg-orange-500/10'
                    : 'text-neutral-600 cursor-not-allowed'}"
                onclick={handleSend}
                disabled={!input.trim() || $isRagLoading}
                title="Send (Enter)"
            >
                <Send size={16} />
            </button>
        </div>
        <p class="text-[10px] text-neutral-700 text-center mt-1.5">
            Grounded answers drawn from your notes
        </p>
    </div>
</div>

<style>
    :global(.inline-code) {
        font-family: monospace;
        font-size: 0.85em;
        background: rgba(255, 255, 255, 0.08);
        padding: 1px 4px;
        border-radius: 3px;
        color: #fb923c;
    }
</style>
