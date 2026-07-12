"""Typed RAG failures for application adapters to classify safely."""


class RagError(RuntimeError):
    """Base class for RAG domain failures."""


class RagUnavailableError(RagError):
    """Raised when the knowledge engine is not configured or ready."""


class RagRetrievalError(RagError):
    """Raised when note evidence cannot be retrieved."""


class RagGenerationError(RagError):
    """Raised when the answer provider cannot synthesize a response."""
