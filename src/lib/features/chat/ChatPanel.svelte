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
                        "Hey, I'm Sushi.\n\nRight now this chat is focused on the core agent conversation loop, so we can talk directly without note retrieval or RAG in the middle.",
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

<div class="chat-panel" data-ui="agent-panel">
    <header class="agent-status" style="border-color: var(--sushi-border);">
        <div
            class="agent-mode"
            style="background: var(--sushi-surface); border-color: var(--sushi-border-strong);"
        >
            <Bot size={11} strokeWidth={2} />
            <span>Direct chat</span>
        </div>

        <div class="status-spacer"></div>

        <div class="agent-presence">
            <span
                class:loading={$isAgentLoading}
                class="presence-dot"
            ></span>
            <span>{$isAgentLoading ? "Responding" : "Ready"}</span>
        </div>

        <button
            class="clear-button"
            onclick={clearChat}
            title="Clear chat"
            aria-label="Clear chat"
        >
            <Trash2 size={12} />
        </button>
    </header>

    <div bind:this={messagesEl} class="messages">
        {#each $chatHistory as message (message.id)}
            <article class:user={message.role === "user"} class="message-row">
                {#if message.role === "assistant"}
                    <div class="message-avatar">
                        <Bot size={12} strokeWidth={2} />
                    </div>
                {/if}

                <div class="message-stack">
                    <div
                        class:user={message.role === "user"}
                        class:error={message.isError}
                        class="chat-bubble"
                    >
                        {#if message.content}
                            {@html formatMessage(message.content)}
                        {:else if $isAgentLoading}
                            <div class="typing-indicator" aria-label="Sushi is responding">
                                <span></span>
                                <span></span>
                                <span></span>
                            </div>
                        {/if}
                    </div>

                    {#if message.role === "assistant" &&
                    (message.metadata?.status === "streaming" ||
                        message.metadata?.errorCode)}
                        <div class="message-metadata">
                            {#if message.metadata.status === "streaming"}
                                Streaming
                            {/if}
                            {#if message.metadata.errorCode}
                                {message.metadata.errorCode}
                            {/if}
                        </div>
                    {/if}
                </div>
            </article>
        {/each}
    </div>

    <footer class="composer-area" style="border-color: var(--sushi-border);">
        <div
            class="composer"
            style="background: var(--sushi-surface); border-color: var(--sushi-border-strong);"
        >
            <textarea
                placeholder="Talk to Sushi..."
                rows="1"
                bind:value={input}
                onkeydown={handleKeyDown}
                oninput={(event) => {
                    const target = event.target as HTMLTextAreaElement;
                    target.style.height = "auto";
                    target.style.height = Math.min(target.scrollHeight, 112) + "px";
                }}
                disabled={$isAgentLoading}
            ></textarea>

            <button
                class:enabled={!!input.trim() && !$isAgentLoading}
                class="send-button"
                onclick={handleSend}
                disabled={!input.trim() || $isAgentLoading}
                title="Send (Enter)"
                aria-label="Send message"
            >
                <Send size={12} strokeWidth={2} />
            </button>
        </div>

        <p class="composer-note">Direct agent chat without note retrieval yet</p>
    </footer>
</div>

<style>
    .chat-panel {
        display: flex;
        min-height: 0;
        flex: 1;
        flex-direction: column;
        overflow: hidden;
        font-family: var(--sushi-font-ui);
    }

    .agent-status {
        min-height: 43px;
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 14px;
        border-bottom: 1px solid;
        flex-shrink: 0;
    }

    .message-avatar {
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        color: var(--sushi-accent);
        background: rgba(249, 115, 22, 0.12);
        border: 1px solid rgba(249, 115, 22, 0.2);
    }

    .agent-mode {
        height: 26px;
        display: flex;
        align-items: center;
        gap: 5px;
        flex-shrink: 0;
        padding: 0 10px;
        border: 1px solid;
        border-radius: 5px;
        color: #71717a;
        font-size: 11.5px;
        font-weight: 500;
        white-space: nowrap;
    }

    .status-spacer {
        min-width: 0;
        flex: 1;
    }

    .agent-mode :global(svg) {
        flex-shrink: 0;
        color: var(--sushi-accent);
    }

    .agent-presence {
        display: flex;
        align-items: center;
        gap: 5px;
        color: #4ade80;
        font-size: 10.5px;
        font-weight: 500;
        white-space: nowrap;
    }

    .presence-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: #4ade80;
        box-shadow: 0 0 6px rgba(74, 222, 128, 0.5);
    }

    .presence-dot.loading {
        background: #fbbf24;
        box-shadow: 0 0 6px rgba(251, 191, 36, 0.4);
    }

    .clear-button,
    .send-button {
        width: 26px;
        height: 26px;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        padding: 0;
        border: 0;
        border-radius: 6px;
        background: transparent;
    }

    .clear-button {
        color: #3a3a40;
        cursor: pointer;
        transition: background 150ms ease, color 150ms ease;
    }

    .clear-button:hover {
        color: #71717a;
        background: rgba(255, 255, 255, 0.05);
    }

    .messages {
        display: flex;
        min-height: 0;
        flex: 1;
        flex-direction: column;
        gap: 12px;
        overflow-y: auto;
        padding: 12px 14px;
        scroll-behavior: smooth;
    }

    .message-row {
        display: flex;
        align-items: flex-start;
        gap: 8px;
    }

    .message-row.user {
        flex-direction: row-reverse;
    }

    .message-avatar {
        width: 24px;
        height: 24px;
        margin-top: 2px;
        border-radius: 50%;
    }

    .message-stack {
        min-width: 0;
        max-width: 82%;
    }

    .message-row.user .message-stack {
        display: flex;
        justify-content: flex-end;
    }

    .chat-bubble {
        padding: 8px 11px;
        border: 1px solid rgba(255, 255, 255, 0.07);
        border-radius: 12px 12px 12px 3px;
        background: rgba(255, 255, 255, 0.04);
        color: #a1a1aa;
        font-size: 12.5px;
        font-weight: 400;
        line-height: 1.55;
        overflow-wrap: anywhere;
    }

    .chat-bubble.user {
        border-color: rgba(249, 115, 22, 0.2);
        border-radius: 12px 12px 3px 12px;
        background: rgba(249, 115, 22, 0.12);
        color: #e4c9b0;
    }

    .chat-bubble.error {
        border-color: rgba(239, 68, 68, 0.2);
        background: rgba(239, 68, 68, 0.1);
        color: #fca5a5;
    }

    .message-metadata {
        margin-top: 4px;
        padding: 0 6px;
        color: #3a3a40;
        font-size: 10px;
        line-height: 1.4;
    }

    .typing-indicator {
        display: flex;
        align-items: center;
        gap: 4px;
        min-height: 19px;
    }

    .typing-indicator span {
        width: 5px;
        height: 5px;
        border-radius: 50%;
        background: #52525b;
        animation: typing-bounce 1s infinite ease-in-out;
    }

    .typing-indicator span:nth-child(2) {
        animation-delay: 150ms;
    }

    .typing-indicator span:nth-child(3) {
        animation-delay: 300ms;
    }

    .composer-area {
        padding: 10px 14px 12px;
        border-top: 1px solid;
        flex-shrink: 0;
    }

    .composer {
        min-height: 38px;
        display: flex;
        align-items: flex-end;
        gap: 8px;
        padding: 0 6px 0 12px;
        border: 1px solid;
        border-radius: 8px;
    }

    .composer textarea {
        min-height: 36px;
        max-height: 112px;
        flex: 1;
        resize: none;
        padding: 9px 0 8px;
        border: 0;
        outline: 0;
        background: transparent;
        color: #d4d4d8;
        font: inherit;
        font-size: 12.5px;
        font-weight: 400;
        line-height: 1.45;
        overflow-y: auto;
    }

    .composer textarea::placeholder {
        color: #3a3a40;
    }

    .send-button {
        margin: 5px 0;
        color: #3a3a40;
        cursor: default;
        transition: background 150ms ease, color 150ms ease;
    }

    .send-button.enabled {
        color: var(--sushi-accent);
        cursor: pointer;
    }

    .send-button.enabled:hover {
        background: rgba(249, 115, 22, 0.12);
    }

    .composer-note {
        margin: 6px 0 0;
        color: #27272a;
        font-size: 10.5px;
        line-height: 1.4;
        text-align: center;
    }

    :global(.chat-bubble .inline-code) {
        padding: 1px 4px;
        border-radius: 3px;
        background: rgba(255, 255, 255, 0.08);
        color: #fb923c;
        font-family: var(--sushi-font-mono);
        font-size: 0.85em;
    }

    @keyframes typing-bounce {
        0%,
        60%,
        100% {
            transform: translateY(0);
        }
        30% {
            transform: translateY(-3px);
        }
    }
</style>
