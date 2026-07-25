import { pyInvoke } from "tauri-plugin-pytauri-api";
import type { InvokeOptions } from "@tauri-apps/api/core";

export interface AgentChatRequest {
    message: string;
    sessionId?: string;
    correlationId?: string | null;
    metadata?: Record<string, unknown>;
}

export interface AgentChatResponse {
    status: "ok" | "error";
    runId: string;
    sessionId: string;
    correlationId: string;
    assistantName: string;
    outputText: string;
    summary?: string | null;
    model?: string | null;
    errorCode?: string | null;
    metadata: Record<string, unknown>;
}

export interface AgentStreamEvent {
    type: "started" | "delta" | "completed" | "error";
    runId: string;
    sessionId: string;
    correlationId: string;
    assistantName: string;
    textDelta?: string;
    outputText?: string;
    model?: string | null;
    errorCode?: string | null;
    metadata: Record<string, unknown>;
}

export async function agentChat(
    request: AgentChatRequest,
    options?: InvokeOptions,
): Promise<AgentChatResponse> {
    return await pyInvoke("agent_chat", request, options);
}

export async function agentChatStream(
    request: AgentChatRequest,
    options?: InvokeOptions,
): Promise<AgentChatResponse> {
    return await pyInvoke("agent_chat_stream", request, options);
}
