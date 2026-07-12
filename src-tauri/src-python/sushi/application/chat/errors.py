"""Classified failures raised by chat infrastructure ports."""

from __future__ import annotations

from sushi.application.chat.contracts import ChatErrorCode


class ChatPortError(RuntimeError):
    """Base error carrying safe user-facing classification only."""

    code = ChatErrorCode.INTERNAL_ERROR
    safe_message = "The assistant is temporarily unavailable."
    retryable = True


class KnowledgeUnavailable(ChatPortError):
    code = ChatErrorCode.KNOWLEDGE_UNAVAILABLE
    safe_message = "Configure AI and build the note index before asking questions."
    retryable = False


class RetrievalFailed(ChatPortError):
    code = ChatErrorCode.RETRIEVAL_FAILED
    safe_message = "The note index could not be searched. Please try again."


class GenerationFailed(ChatPortError):
    code = ChatErrorCode.GENERATION_FAILED
    safe_message = "The answer provider did not complete the request. Please try again."
