/**
 * ragApiClient.ts
 * ===============
 * Type-safe wrappers for the grounded knowledge IPC commands:
 *   rag_query, rag_build_index, rag_status
 */

import { pyInvoke } from "tauri-plugin-pytauri-api";
import type { InvokeOptions } from "@tauri-apps/api/core";

export interface RagQueryRequest {
    query: string;
    sessionId?: string;
    scope?: "vault" | "note";
    noteId?: string | null;
    correlationId?: string | null;
}

export interface RagCitation {
    index: number;
    noteId: string;
    blockId: string;
    noteTitle: string;
    excerpt: string;
    relevanceScore: number;
}

export interface RagRetrievalStats {
    blocksRetrieved: number;
    blocksReranked: number;
    blocksInContext: number;
    contextTruncated: boolean;
}

export interface RagUsage {
    promptTokens?: number | null;
    completionTokens?: number | null;
    totalTokens?: number | null;
}

export interface RagError {
    code: string;
    message: string;
    retryable: boolean;
}

export interface RagQueryResponse {
    status: "ok" | "error";
    runId: string;
    sessionId: string;
    correlationId: string;
    answer?: string | null;
    grounded?: boolean | null;
    strategy?: string | null;
    queryOriginal?: string | null;
    queryOptimized?: string | null;
    citations: RagCitation[];
    retrieval?: RagRetrievalStats | null;
    model?: string | null;
    usage?: RagUsage | null;
    latency: Record<string, number>;
    error?: RagError | null;
}

export interface RagBuildIndexResponse {
    status: "ok" | "error";
    state: "not_built" | "building" | "ready" | "failed";
    notesIndexed: number;
    blocksIndexed: number;
    failedNotes: number;
    lastRebuiltAt?: string | null;
    message: string;
}

export interface RagStatusResponse {
    state: "not_built" | "building" | "ready" | "failed";
    notesIndexed: number;
    blocksIndexed: number;
    failedNotes: number;
    lastRebuiltAt?: string | null;
    message: string;
}

/**
 * Run a grounded chat query over the whole vault or the active note.
 */
export async function ragQuery(
    request: RagQueryRequest,
    options?: InvokeOptions
): Promise<RagQueryResponse> {
    return await pyInvoke("rag_query", request, options);
}

/**
 * Trigger a full rebuild of the lexical knowledge index over the vault.
 */
export async function ragBuildIndex(
    options?: InvokeOptions
): Promise<RagBuildIndexResponse> {
    return await pyInvoke("rag_build_index", {}, options);
}

/**
 * Return a health snapshot of the lexical knowledge index.
 */
export async function ragStatus(
    options?: InvokeOptions
): Promise<RagStatusResponse> {
    return await pyInvoke("rag_status", {}, options);
}
