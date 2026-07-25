<script lang="ts">
    import { onMount, tick } from "svelte";
    import { Bot, Send, Trash2 } from "lucide-svelte";

    import {
        chatHistory,
        clearChat,
        isAgentLoading,
        sendAgentMessage,
    } from "$lib/features/chat/agentStore";
    import type { ChatMessage } from "$lib/features/chat/agentStore";

    let input = $state("");
    let messagesEl = $state<HTMLElement | null>(null);

    function formatMessage(text: string): string {
        return text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
            .replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>')
            .replace(/\n/g, "<br>");
    }

    onMount(() => {
        if ($chatHistory.length === 0) {
            chatHistory.update((history) => [
                ...history,
                {
                    id: "welcome",
                    role: "assistant",
                    content:
                        "Hey, I’m Sushi.\n\nRight now this chat is focused on the core agent conversation loop, so we can talk directly without note retrieval or RAG in the middle.",
                    timestamp: Date.now(),
                    metadata: {
                        status: "ok",
                        assistantName: "sushi",
                    },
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

    async function handleSend() {
        const message = input.trim();
        if (!message || $isAgentLoading) return;
        input = "";
        await sendAgentMessage(message);
    }

    function handleKeyDown(event: KeyboardEvent) {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            handleSend();
        }
    }
</script>

<div class="flex h-full flex-col">
    <div
        class="flex items-center gap-2 border-b border-neutral-800 px-3 py-2 flex-shrink-0"
    >
        <div class="flex items-center gap-2">
            <div
                class="flex h-6 w-6 items-center justify-center rounded-full bg-orange-500/10"
            >
                <Bot size={13} class="text-orange-400" />
            </div>
            <div class="min-w-0">
                <div class="text-sm text-neutral-200">Sushi agent</div>
                <div class="text-[10px] text-neutral-500">
                    Basic chat runtime baseline
                </div>
            </div>
        </div>

        <div class="flex-grow"></div>

        <div
            class="h-2 w-2 rounded-full {$isAgentLoading
                ? 'bg-amber-400'
                : 'bg-green-500'}"
            title={$isAgentLoading ? "Responding" : "Ready"}
        ></div>

        <button
            class="p-1 text-neutral-500 transition-colors hover:text-neutral-300"
            onclick={clearChat}
            title="Clear chat"
        >
            <Trash2 size={13} />
        </button>
    </div>

    <div
        bind:this={messagesEl}
        class="flex-grow space-y-3 overflow-y-auto px-3 py-3 scroll-smooth"
    >
        {#each $chatHistory as message (message.id)}
            <div
                class="flex flex-col {message.role === 'user'
                    ? 'items-end'
                    : 'items-start'}"
            >
                {#if message.role === "user"}
                    <div
                        class="max-w-[85%] rounded-2xl rounded-tr-sm bg-orange-500/20 px-3 py-2 text-sm leading-relaxed text-orange-100"
                    >
                        {message.content}
                    </div>
                {:else}
                    <div class="flex max-w-full items-start gap-1.5">
                        <div
                            class="mt-0.5 flex h-5 w-5 flex-shrink-0 items-center justify-center rounded-full bg-neutral-700"
                        >
                            <Bot size={11} class="text-orange-400" />
                        </div>

                        <div class="min-w-0 flex-1">
                            <div
                                class="rounded-2xl rounded-tl-sm px-3 py-2.5 text-sm leading-relaxed {message.isError
                                    ? 'border border-red-500/20 bg-red-500/10 text-red-300'
                                    : 'bg-neutral-800 text-neutral-200'}"
                            >
                                {#if message.content}
                                    {@html formatMessage(message.content)}
                                {:else if $isAgentLoading}
                                    <div class="flex items-center gap-1">
                                        <span
                                            class="h-1.5 w-1.5 animate-bounce rounded-full bg-neutral-500 [animation-delay:-0.3s]"
                                        ></span>
                                        <span
                                            class="h-1.5 w-1.5 animate-bounce rounded-full bg-neutral-500 [animation-delay:-0.15s]"
                                        ></span>
                                        <span
                                            class="h-1.5 w-1.5 animate-bounce rounded-full bg-neutral-500"
                                        ></span>
                                    </div>
                                {/if}
                            </div>

                            {#if message.metadata}
                                <div class="mt-1 px-1.5 text-[10px] text-neutral-500">
                                    {message.metadata.assistantName ?? "sushi"}
                                    {#if message.metadata.model}
                                        · {message.metadata.model}
                                    {/if}
                                    {#if message.metadata.status === "streaming"}
                                        · streaming
                                    {/if}
                                    {#if message.metadata.errorCode}
                                        · {message.metadata.errorCode}
                                    {/if}
                                </div>
                            {/if}
                        </div>
                    </div>
                {/if}
            </div>
        {/each}
    </div>

    <div class="border-t border-neutral-800 p-3 flex-shrink-0">
        <div class="flex items-end gap-2 rounded-xl bg-neutral-800 px-3 py-2">
            <textarea
                class="max-h-32 flex-grow resize-none bg-transparent text-sm leading-relaxed text-neutral-200 outline-none placeholder:text-neutral-600"
                placeholder="Talk to Sushi…"
                rows="1"
                bind:value={input}
                onkeydown={handleKeyDown}
                oninput={(event) => {
                    const target = event.target as HTMLTextAreaElement;
                    target.style.height = "auto";
                    target.style.height = Math.min(target.scrollHeight, 128) + "px";
                }}
                disabled={$isAgentLoading}
            ></textarea>

            <button
                class="flex-shrink-0 rounded-lg p-1.5 transition-colors {input.trim() &&
                !$isAgentLoading
                    ? 'text-orange-400 hover:bg-orange-500/10 hover:text-orange-300'
                    : 'cursor-not-allowed text-neutral-600'}"
                onclick={handleSend}
                disabled={!input.trim() || $isAgentLoading}
                title="Send (Enter)"
            >
                <Send size={16} />
            </button>
        </div>

        <p class="mt-1.5 text-center text-[10px] text-neutral-700">
            Direct agent chat without note retrieval yet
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
