"""
commands.py — Pipeline orchestrator and IPC-ready command interface.

This is the main entry point that wires together all RAG components
into a single query pipeline. Designed to be called via PyTauri IPC
commands or directly from Python.
"""

import logging
import time
from pathlib import Path
from typing import Any

from .context import AssembledContext, ContextAssembler
from .edges import EdgeInference
from .embeddings import EmbeddingManager
from .graph import KnowledgeGraph, TraversalResult
from .indexer import Indexer, IndexerDaemon
from .llm import LLMClient, LLMResponse
from .reranker import Reranker
from .results import PipelineResult, RagEvidence, RagRetrievalResult
from .router import AgenticRouter, RetrievalStrategy
from .schema import HyperParams, RAGConfig, RAGDatabase
from .search import HybridSearch

logger = logging.getLogger(__name__)


class RAGPipeline:
    """
    Orchestrates the full RAG pipeline:
      1. Query Optimizer (LLM rewrites query)
      2. Hybrid Retrieval (SQLite FTS5 + FAISS)
      3. Reranking (API-based)
      4. Agentic Router (Direct Recall vs Graph Traversal)
      5. Context Assembly
      6. LLM Synthesis
    """

    def __init__(
        self, config: RAGConfig, data_dir: Path, hp: HyperParams | None = None
    ):
        self.config = config
        self.data_dir = data_dir
        self.hp = hp or HyperParams()
        data_dir.mkdir(parents=True, exist_ok=True)

        # Initialize all components
        self.db = RAGDatabase(data_dir / "rag.db")
        self.db.initialize()

        self.embedding_manager = EmbeddingManager(config, self.db, data_dir)
        self.edge_inference = EdgeInference(config, self.db, self.hp)
        self.search = HybridSearch(self.db, self.embedding_manager, self.hp)
        self.reranker = Reranker(config, self.hp)
        self.router = AgenticRouter(config, self.hp)
        self.graph = KnowledgeGraph(config, self.db, self.embedding_manager)
        self.context_assembler = ContextAssembler(config, self.db, self.hp)
        self.llm = LLMClient(config, self.hp)
        self.indexer = Indexer(
            config, self.db, self.embedding_manager, self.edge_inference, self.hp
        )
        self.daemon: IndexerDaemon | None = None

    def retrieve(self, query: str) -> RagRetrievalResult:
        """Retrieve and assemble the note evidence for one query."""
        latency: dict[str, float] = {}

        # ── Stage 1: Route and optimize the query ────────────────────────
        t0 = time.time()
        routing = self.router.route(query)
        latency["routing"] = time.time() - t0

        optimized_query = routing.optimized_query
        logger.info(
            f"Route: {routing.strategy.value} | "
            f"Original: '{query}' | Optimized: '{optimized_query}'"
        )

        # ── Stage 2: Hybrid retrieval ────────────────────────────────────
        t0 = time.time()
        candidates = self.search.search(
            optimized_query, top_k=self.config.retrieval_top_k
        )
        latency["retrieval"] = time.time() - t0

        if not candidates:
            context = AssembledContext(
                context_text="",
                block_ids=[],
                total_tokens_est=0,
                truncated=False,
                metadata={"strategy": routing.strategy.value, "nodes_included": 0},
            )
            latency["total"] = sum(latency.values())
            return RagRetrievalResult(
                strategy=routing.strategy.value,
                query_original=query,
                query_optimized=optimized_query,
                context=context,
                evidence=(),
                blocks_retrieved=0,
                blocks_reranked=0,
                latency=latency,
            )

        # ── Stage 3: Reranking ───────────────────────────────────────────
        t0 = time.time()
        reranked = self.reranker.rerank(
            optimized_query, candidates, top_k=self.config.reranker_top_k
        )
        latency["reranking"] = time.time() - t0

        # ── Stage 4: Strategy execution ──────────────────────────────────
        t0 = time.time()
        context: AssembledContext

        if routing.strategy == RetrievalStrategy.CONTEXTUAL_TRAVERSAL:
            # A* traversal from top reranked blocks
            entry_ids = [
                r.block_id for r in reranked[: self.hp.traversal_entry_nodes_count]
            ]
            query_embedding = self.embedding_manager.client.embed_single(
                optimized_query
            )
            traversal = self.graph.astar_traverse(entry_ids, query_embedding)
            latency["traversal"] = time.time() - t0

            t0 = time.time()
            context = self.context_assembler.assemble_from_traversal(
                traversal, optimized_query
            )
        else:
            # Direct recall — assemble from reranked results
            latency["traversal"] = 0.0
            t0 = time.time()
            context = self.context_assembler.assemble_from_rerank(
                reranked, optimized_query
            )

        latency["assembly"] = time.time() - t0

        reranked_by_id = {item.block_id: item for item in reranked}
        traversal_scores = (
            traversal.node_scores
            if routing.strategy == RetrievalStrategy.CONTEXTUAL_TRAVERSAL
            else {}
        )
        evidence = self._build_evidence(
            context.block_ids,
            reranked_by_id,
            traversal_scores,
        )
        latency["total"] = sum(latency.values())

        return RagRetrievalResult(
            query_original=query,
            query_optimized=optimized_query,
            strategy=routing.strategy.value,
            context=context,
            evidence=evidence,
            blocks_retrieved=len(candidates),
            blocks_reranked=len(reranked),
            latency=latency,
        )

    def synthesize(self, retrieval: RagRetrievalResult) -> LLMResponse:
        """Generate an answer from previously assembled note evidence."""
        return self.llm.synthesize(retrieval.context)

    def query(self, query: str) -> PipelineResult:
        """Compatibility wrapper that retrieves and synthesizes one answer."""
        retrieval = self.retrieve(query)

        if not retrieval.evidence:
            return PipelineResult(
                answer="No relevant notes found for your query.",
                strategy=retrieval.strategy,
                query_original=retrieval.query_original,
                query_optimized=retrieval.query_optimized,
                blocks_retrieved=retrieval.blocks_retrieved,
                blocks_reranked=retrieval.blocks_reranked,
                blocks_in_context=0,
                context_truncated=retrieval.context.truncated,
                llm_model=self.config.llm_model,
                llm_usage={},
                latency=retrieval.latency,
                evidence=(),
            )

        # ── Stage 5: LLM Synthesis ───────────────────────────────────────
        t0 = time.time()
        llm_response = self.synthesize(retrieval)
        latency = {
            key: value
            for key, value in retrieval.latency.items()
            if key != "total"
        }
        latency["llm"] = time.time() - t0
        latency["total"] = sum(latency.values())

        return PipelineResult(
            answer=llm_response.answer,
            strategy=retrieval.strategy,
            query_original=retrieval.query_original,
            query_optimized=retrieval.query_optimized,
            blocks_retrieved=retrieval.blocks_retrieved,
            blocks_reranked=retrieval.blocks_reranked,
            blocks_in_context=len(retrieval.evidence),
            context_truncated=retrieval.context.truncated,
            llm_model=llm_response.model,
            llm_usage=llm_response.usage,
            latency=latency,
            evidence=retrieval.evidence,
        )

    def _build_evidence(
        self,
        block_ids: list[str],
        reranked_by_id: dict[str, Any],
        traversal_scores: dict[str, float],
    ) -> tuple[RagEvidence, ...]:
        """Return evidence in the exact order used by the assembled context."""
        evidence: list[RagEvidence] = []

        for block_id in block_ids:
            reranked = reranked_by_id.get(block_id)
            if reranked is not None:
                evidence.append(
                    RagEvidence(
                        block_id=reranked.block_id,
                        note_id=reranked.note_id,
                        note_path=reranked.note_path,
                        content=reranked.content,
                        block_type=reranked.block_type,
                        relevance_score=float(reranked.rerank_score),
                    )
                )
                continue

            block = self.db.get_block(block_id)
            if block is None:
                continue
            evidence.append(
                RagEvidence(
                    block_id=block_id,
                    note_id=block["note_id"],
                    note_path=block["note_path"],
                    content=block["content"],
                    block_type=block["block_type"],
                    relevance_score=float(traversal_scores.get(block_id, 0.0)),
                )
            )

        return tuple(evidence)

    # ── Index management commands ──────────────────────────────────────────

    def build_index(self, notes_dir: Path) -> dict[str, Any]:
        """Full index rebuild. Scans all .jnote files in the directory."""
        stats = self.indexer.build_full_index(notes_dir)
        self.graph.build()
        return {
            "status": "ok",
            **stats,
            "graph_nodes": self.graph.num_nodes,
            "graph_edges": self.graph.num_edges,
        }

    def incremental_index(self, file_path: Path) -> dict[str, Any]:
        """Incrementally update the index for a single note."""
        stats = self.indexer.incremental_update(file_path)
        # Update graph edges for affected blocks
        for block_id in stats.get("affected_block_ids", []):
            self.graph.update_edges_for_block(block_id)
        return {"status": "ok", **stats}

    def status(self) -> dict[str, Any]:
        """Return index health status."""
        return {
            "status": "ok",
            "faiss_vectors": self.embedding_manager.faiss_index.total_vectors,
            "tombstone_ratio": self.db.get_tombstone_ratio(),
            "graph_nodes": self.graph.num_nodes,
            "graph_edges": self.graph.num_edges,
        }

    def start_daemon(self) -> None:
        """Start the background indexer daemon."""
        if self.daemon is None:
            self.daemon = IndexerDaemon(self.indexer, self.config, self.db, self.hp)
        self.daemon.start()

    def stop_daemon(self) -> None:
        """Stop the background indexer daemon."""
        if self.daemon:
            self.daemon.stop()

    def on_note_saved(self, note_path: str) -> None:
        """Notify the daemon that a note was saved (called by watchdog)."""
        if self.daemon:
            self.daemon.on_note_saved(note_path)
        else:
            # No daemon running — do synchronous incremental update
            self.indexer.incremental_update(Path(note_path))

    def shutdown(self) -> None:
        """Clean shutdown: stop daemon, save index, close DB."""
        self.stop_daemon()
        self.embedding_manager.save()
        self.db.close()


# ── Convenience factory ────────────────────────────────────────────────────


def create_pipeline(
    config_path: Path | None = None,
    data_dir: Path | None = None,
    hyperparams_path: Path | None = None,
) -> RAGPipeline:
    """
    Create a fully initialized RAG pipeline.

    Args:
        config_path:      Path to rag_config.json (defaults to cwd)
        data_dir:         Directory to store index data (defaults to cwd/.rag_data)
        hyperparams_path: Path to rag_hyperparams.json (defaults to cwd)
    """
    if config_path is None:
        config_path = Path("rag_config.json")
    if data_dir is None:
        data_dir = Path(".rag_data")
    if hyperparams_path is None:
        hyperparams_path = Path("rag_hyperparams.json")

    config = RAGConfig.load(config_path)
    hp = HyperParams.load(hyperparams_path)
    return RAGPipeline(config, data_dir, hp)
