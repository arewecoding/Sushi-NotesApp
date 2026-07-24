/**
 * ragStore.ts
 * ===========
 * Svelte store for the grounded knowledge chat panel.
 */

import { writable, get } from "svelte/store";
import { ragQuery, ragBuildIndex, ragStatus } from "$lib/ipc/clients/ragApiClient";
import type { RagQueryResponse, RagStatusResponse } from "$lib/ipc/clients/ragApiClient";
import { addToast } from "$lib/shared/state/toastStore";

export interface ChatMessage {
    id: string;
    role: "user" | "assistant";
    content: string;
    metadata?: {
        scope: "vault" | "note";
        status: "ok" | "error";
        grounded?: boolean | null;
        strategy?: string | null;
        citationsCount: number;
        blocksRetrieved: number;
        blocksInContext: number;
        blocksReranked: number;
        contextTruncated: boolean;
        citations: NonNullable<RagQueryResponse["citations"]>;
        latency: Record<string, number>;
        model?: string | null;
        errorCode?: string | null;
    };
    timestamp: number;
    isError?: boolean;
}

export const chatHistory = writable<ChatMessage[]>([]);
export const isRagLoading = writable(false);
export const isIndexBuilding = writable(false);
export const ragStatusData = writable<RagStatusResponse | null>(null);
export const currentSessionId = writable<string>(crypto.randomUUID());

function emptyAssistantMetadata(scope: "vault" | "note"): ChatMessage["metadata"] {
    return {
        scope,
        status: "error",
        grounded: false,
        strategy: null,
        citationsCount: 0,
        blocksRetrieved: 0,
        blocksInContext: 0,
        blocksReranked: 0,
        contextTruncated: false,
        citations: [],
        latency: {},
        model: null,
        errorCode: null,
    };
}

/**
 * Send a query to the grounded knowledge backend and append the response.
 */
export async function sendRagQuery(
    userMessage: string,
    scope: "vault" | "note" = "vault",
    noteId?: string | null,
): Promise<void> {
    if (!userMessage.trim()) return;

    const userMsg: ChatMessage = {
        id: crypto.randomUUID(),
        role: "user",
        content: userMessage.trim(),
        timestamp: Date.now(),
    };

    chatHistory.update((h) => [...h, userMsg]);
    isRagLoading.set(true);

    try {
        const sessionId = get(currentSessionId);
        const result: RagQueryResponse = await ragQuery({
            query: userMessage.trim(),
            sessionId,
            scope,
            noteId: scope === "note" ? (noteId ?? null) : null,
        });
        const retrieval = result.retrieval;
        const isError = result.status === "error";
        const content =
            result.answer?.trim() ||
            result.error?.message ||
            "I couldn't produce a grounded answer for that request.";

        const assistantMsg: ChatMessage = {
            id: crypto.randomUUID(),
            role: "assistant",
            content,
            metadata: {
                scope,
                status: result.status,
                grounded: result.grounded,
                strategy: result.strategy,
                citationsCount: result.citations.length,
                blocksRetrieved: retrieval?.blocksRetrieved ?? 0,
                blocksInContext: retrieval?.blocksInContext ?? 0,
                blocksReranked: retrieval?.blocksReranked ?? 0,
                contextTruncated: retrieval?.contextTruncated ?? false,
                citations: result.citations,
                latency: result.latency,
                model: result.model,
                errorCode: result.error?.code ?? null,
            },
            timestamp: Date.now(),
            isError,
        };

        chatHistory.update((h) => [...h, assistantMsg]);
    } catch (err) {
        const errMsg: ChatMessage = {
            id: crypto.randomUUID(),
            role: "assistant",
            content: `Failed to reach the knowledge backend: ${err}`,
            metadata: emptyAssistantMetadata(scope),
            timestamp: Date.now(),
            isError: true,
        };
        chatHistory.update((h) => [...h, errMsg]);
        addToast("error", "Knowledge query failed");
    } finally {
        isRagLoading.set(false);
    }
}

/**
 * Rebuild the lexical knowledge index from the vault.
 */
export async function buildRagIndex(): Promise<void> {
    isIndexBuilding.set(true);

    const buildingMsg: ChatMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content:
            "🔄 Building the knowledge index over your vault… This may take a minute. I'll let you know when it's ready.",
        timestamp: Date.now(),
    };
    chatHistory.update((h) => [...h, buildingMsg]);

    try {
        const result = await ragBuildIndex();
        const doneMsg: ChatMessage = {
            id: crypto.randomUUID(),
            role: "assistant",
            content:
                result.status === "ok"
                    ? `✅ Index built! Indexed **${result.notesIndexed}** notes and **${result.blocksIndexed}** blocks.`
                    : `⚠️ Indexing failed: ${result.message}`,
            timestamp: Date.now(),
            isError: result.status !== "ok",
        };
        chatHistory.update((h) => [...h, doneMsg]);

        await refreshRagStatus();
    } catch (err) {
        const failMsg: ChatMessage = {
            id: crypto.randomUUID(),
            role: "assistant",
            content: `❌ Index build failed: ${err}`,
            timestamp: Date.now(),
            isError: true,
        };
        chatHistory.update((h) => [...h, failMsg]);
        addToast("error", "Knowledge index build failed");
    } finally {
        isIndexBuilding.set(false);
    }
}

/**
 * Fetch and refresh the knowledge index status from the backend.
 */
export async function refreshRagStatus(): Promise<void> {
    try {
        const status = await ragStatus();
        ragStatusData.set(status);
    } catch (err) {
        console.error("Failed to fetch knowledge status:", err);
        ragStatusData.set(null);
    }
}

/**
 * Clear all chat history.
 */
export function clearChat(): void {
    chatHistory.set([]);
    currentSessionId.set(crypto.randomUUID());
}
