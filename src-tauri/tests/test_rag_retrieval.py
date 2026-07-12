"""Unit tests for typed RAG retrieval evidence."""

from __future__ import annotations

from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from sushi.domains.rag.commands import RAGPipeline
from sushi.domains.rag.context import AssembledContext
from sushi.domains.rag.router import RetrievalStrategy


def _routing(strategy: RetrievalStrategy) -> SimpleNamespace:
    return SimpleNamespace(
        strategy=strategy,
        optimized_query="optimized query",
    )


def _reranked(block_id: str, score: float = 0.8) -> SimpleNamespace:
    return SimpleNamespace(
        block_id=block_id,
        note_id=f"note-{block_id}",
        note_path=f"C:/vault/{block_id}.jnote",
        content=f"content for {block_id}",
        block_type="text",
        rerank_score=score,
    )


class RagRetrievalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.pipeline = object.__new__(RAGPipeline)
        self.pipeline.config = SimpleNamespace(
            retrieval_top_k=5,
            reranker_top_k=3,
            llm_model="test-model",
        )
        self.pipeline.hp = SimpleNamespace(traversal_entry_nodes_count=2)
        self.pipeline.router = Mock()
        self.pipeline.search = Mock()
        self.pipeline.reranker = Mock()
        self.pipeline.graph = Mock()
        self.pipeline.context_assembler = Mock()
        self.pipeline.embedding_manager = Mock()
        self.pipeline.db = Mock()

    def test_no_candidates_returns_no_evidence_without_reranking(self) -> None:
        self.pipeline.router.route.return_value = _routing(
            RetrievalStrategy.DIRECT_RECALL
        )
        self.pipeline.search.search.return_value = []

        result = self.pipeline.retrieve("question")

        self.assertEqual((), result.evidence)
        self.assertEqual([], result.context.block_ids)
        self.assertEqual(0, result.blocks_retrieved)
        self.pipeline.reranker.rerank.assert_not_called()

    def test_direct_recall_cites_only_blocks_in_model_context(self) -> None:
        self.pipeline.router.route.return_value = _routing(
            RetrievalStrategy.DIRECT_RECALL
        )
        self.pipeline.search.search.return_value = [Mock(), Mock()]
        first = _reranked("included", 0.9)
        second = _reranked("excluded", 0.7)
        self.pipeline.reranker.rerank.return_value = [first, second]
        self.pipeline.context_assembler.assemble_from_rerank.return_value = (
            AssembledContext(
                context_text="assembled",
                block_ids=["included"],
                total_tokens_est=10,
                truncated=True,
                metadata={"strategy": "direct_recall"},
            )
        )

        result = self.pipeline.retrieve("question")

        self.assertEqual(["included"], [item.block_id for item in result.evidence])
        self.assertEqual(2, result.blocks_retrieved)
        self.assertEqual(2, result.blocks_reranked)
        self.assertTrue(result.context.truncated)

    def test_graph_expansion_preserves_context_order_and_source(self) -> None:
        self.pipeline.router.route.return_value = _routing(
            RetrievalStrategy.CONTEXTUAL_TRAVERSAL
        )
        self.pipeline.search.search.return_value = [Mock()]
        entry = _reranked("entry", 0.9)
        self.pipeline.reranker.rerank.return_value = [entry]
        traversal = SimpleNamespace(
            node_scores={"entry": 0.9, "expanded": 0.65},
            paths=[["entry", "expanded"]],
            visited_nodes={"entry", "expanded"},
        )
        self.pipeline.graph.astar_traverse.return_value = traversal
        self.pipeline.context_assembler.assemble_from_traversal.return_value = (
            AssembledContext(
                context_text="assembled graph",
                block_ids=["expanded", "entry"],
                total_tokens_est=20,
                truncated=False,
                metadata={"strategy": "contextual_traversal"},
            )
        )
        self.pipeline.db.get_block.return_value = {
            "note_id": "note-expanded",
            "note_path": "C:/vault/expanded.jnote",
            "content": "expanded content",
            "block_type": "text",
        }

        result = self.pipeline.retrieve("connected question")

        self.assertEqual(
            ["expanded", "entry"],
            [item.block_id for item in result.evidence],
        )
        self.assertEqual(0.65, result.evidence[0].relevance_score)
        self.assertEqual("note-expanded", result.evidence[0].note_id)


if __name__ == "__main__":
    unittest.main()
