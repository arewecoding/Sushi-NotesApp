import { listen } from "@tauri-apps/api/event";
import { get, writable } from "svelte/store";

import {
    agentChatStream,
    type AgentChatResponse,
    type AgentStreamEvent,
} from "$lib/ipc/clients/agentApiClient";
import { addToast } from "$lib/shared/state/toastStore";

const STORAGE_KEY = "sushi.agent-chat.v1";

export interface ChatMessage {
    id: string;
    role: "user" | "assistant";
    content: string;
    timestamp: number;
    isError?: boolean;
    metadata?: {
        status: "ok" | "error" | "streaming";
        assistantName?: string;
        runId?: string;
        correlationId?: string;
        model?: string | null;
        errorCode?: string | null;
    };
}

type PersistedAgentChatState = {
    sessionId: string;
    chatHistory: ChatMessage[];
};

function newId(prefix: string): string {
    if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
        return crypto.randomUUID();
    }

    return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function loadPersistedState(): PersistedAgentChatState | null {
    if (typeof window === "undefined") return null;

    try {
        const raw = window.localStorage.getItem(STORAGE_KEY);
        if (!raw) return null;
        const parsed = JSON.parse(raw) as Partial<PersistedAgentChatState>;
        if (
            !parsed ||
            typeof parsed.sessionId !== "string" ||
            !Array.isArray(parsed.chatHistory)
        ) {
            return null;
        }
        return {
            sessionId: parsed.sessionId,
            chatHistory: parsed.chatHistory as ChatMessage[],
        };
    } catch {
        return null;
    }
}

function persistState(): void {
    if (typeof window === "undefined") return;

    const payload: PersistedAgentChatState = {
        sessionId: get(currentSessionId),
        chatHistory: get(chatHistory),
    };
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
}

const persistedState = loadPersistedState();

export const chatHistory = writable<ChatMessage[]>(
    persistedState?.chatHistory ?? [],
);
export const isAgentLoading = writable(false);
export const currentSessionId = writable<string>(
    persistedState?.sessionId ?? newId("session"),
);

if (typeof window !== "undefined") {
    chatHistory.subscribe(() => persistState());
    currentSessionId.subscribe(() => persistState());
}

function updateMessage(
    messageId: string,
    updater: (message: ChatMessage) => ChatMessage,
): void {
    chatHistory.update((history) =>
        history.map((message) =>
            message.id === messageId ? updater(message) : message,
        ),
    );
}

function applyFinalResponse(
    messageId: string,
    response: AgentChatResponse,
): void {
    updateMessage(messageId, (message) => ({
        ...message,
        content:
            response.outputText?.trim() ||
            "I couldn't produce a response for that message.",
        isError: response.status === "error",
        metadata: {
            status: response.status,
            assistantName: response.assistantName,
            runId: response.runId,
            correlationId: response.correlationId,
            model: response.model,
            errorCode: response.errorCode,
        },
    }));
}

export async function sendAgentMessage(userMessage: string): Promise<void> {
    const trimmed = userMessage.trim();
    if (!trimmed || get(isAgentLoading)) return;

    const sessionId = get(currentSessionId);
    const correlationId = newId("correlation");
    const userMessageId = newId("message");
    const assistantMessageId = newId("message");
    let sawTerminalEvent = false;

    chatHistory.update((history) => [
        ...history,
        {
            id: userMessageId,
            role: "user",
            content: trimmed,
            timestamp: Date.now(),
        },
        {
            id: assistantMessageId,
            role: "assistant",
            content: "",
            timestamp: Date.now(),
            metadata: {
                status: "streaming",
                assistantName: "sushi",
                correlationId,
            },
        },
    ]);

    isAgentLoading.set(true);

    const unlisten = await listen<AgentStreamEvent>("agent_stream", (event) => {
        const payload = event.payload;
        if (
            payload.sessionId !== sessionId ||
            payload.correlationId !== correlationId
        ) {
            return;
        }

        if (payload.type === "started") {
            updateMessage(assistantMessageId, (message) => ({
                ...message,
                metadata: {
                    status: "streaming",
                    assistantName: payload.assistantName,
                    runId: payload.runId,
                    correlationId: payload.correlationId,
                    model: payload.model,
                    errorCode: payload.errorCode,
                },
            }));
            return;
        }

        if (payload.type === "delta") {
            updateMessage(assistantMessageId, (message) => ({
                ...message,
                content: `${message.content}${payload.textDelta ?? ""}`,
                metadata: {
                    status: "streaming",
                    assistantName: payload.assistantName,
                    runId: payload.runId,
                    correlationId: payload.correlationId,
                    model: payload.model,
                    errorCode: payload.errorCode,
                },
            }));
            return;
        }

        sawTerminalEvent = true;

        updateMessage(assistantMessageId, (message) => ({
            ...message,
            content:
                payload.outputText?.trim() ||
                message.content ||
                "I couldn't produce a response for that message.",
            isError: payload.type === "error",
            metadata: {
                status: payload.type === "error" ? "error" : "ok",
                assistantName: payload.assistantName,
                runId: payload.runId,
                correlationId: payload.correlationId,
                model: payload.model,
                errorCode: payload.errorCode,
            },
        }));
    });

    try {
        const result = await agentChatStream({
            message: trimmed,
            sessionId,
            correlationId,
            metadata: { source: "chat-panel" },
        });

        if (!sawTerminalEvent) {
            applyFinalResponse(assistantMessageId, result);
        }
    } catch (error) {
        updateMessage(assistantMessageId, (message) => ({
            ...message,
            content: `Failed to reach the Sushi agent: ${error}`,
            isError: true,
            metadata: {
                status: "error",
                assistantName: "sushi",
                correlationId,
                errorCode: "invoke_failed",
            },
        }));
        addToast("error", "Sushi agent request failed");
    } finally {
        unlisten();
        isAgentLoading.set(false);
    }
}

export function clearChat(): void {
    chatHistory.set([]);
    currentSessionId.set(newId("session"));
}
