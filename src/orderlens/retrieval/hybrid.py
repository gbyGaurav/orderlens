"""Hybrid search merging BM25 and vector embedding scores with Reciprocal Rank Fusion."""

from dataclasses import dataclass
from typing import Any

import numpy as np

from orderlens.retrieval.bm25 import BM25Index
from orderlens.retrieval.embeddings import EmbeddingIndex
from orderlens.store import ChunkRecord


@dataclass
class ScoredChunk:
    chunk_id: str
    doc_id: str
    doc_title: str
    heading: str
    content: str
    score: float
    rank: int
    match_source: str

    def to_citation(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "doc_title": self.doc_title,
            "heading": self.heading,
            "snippet": self.content[:240].strip() + ("..." if len(self.content) > 240 else ""),
        }


class HybridRetriever:
    """Combines BM25 lexical search and dense vector search via Reciprocal Rank Fusion."""

    def __init__(
        self,
        chunks: list[ChunkRecord],
        rrf_k: int = 60,
    ) -> None:
        self.chunks = chunks
        self.rrf_k = rrf_k
        self.bm25_index = BM25Index(chunks)
        self.embed_index = EmbeddingIndex(chunks)

    def retrieve(
        self,
        query: str,
        query_embedding: np.ndarray | None = None,
        top_k: int = 5,
        bm25_weight: float = 1.0,
        vector_weight: float = 1.0,
    ) -> list[ScoredChunk]:
        """Performs hybrid search using RRF when embeddings exist, or BM25 fallback."""
        if not self.chunks:
            return []

        bm25_results = self.bm25_index.search(query, top_k=top_k * 3)

        has_vector = query_embedding is not None and not self.embed_index.is_empty()

        if not has_vector:
            # BM25 only ranking
            results: list[ScoredChunk] = []
            for rank, res in enumerate(bm25_results[:top_k], start=1):
                results.append(
                    ScoredChunk(
                        chunk_id=res.chunk.id,
                        doc_id=res.chunk.doc_id,
                        doc_title=res.chunk.doc_title,
                        heading=res.chunk.heading,
                        content=res.chunk.content,
                        score=res.score,
                        rank=rank,
                        match_source="bm25",
                    )
                )
            return results

        assert query_embedding is not None
        vector_results = self.embed_index.search(query_embedding, top_k=top_k * 3)

        # Reciprocal Rank Fusion
        rrf_scores: dict[str, float] = {}
        chunk_map: dict[str, ChunkRecord] = {}

        for rank, bres in enumerate(bm25_results, start=1):
            cid = bres.chunk.id
            chunk_map[cid] = bres.chunk
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (bm25_weight / (self.rrf_k + rank))

        for rank, vres in enumerate(vector_results, start=1):
            cid = vres.chunk.id
            chunk_map[cid] = vres.chunk
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (vector_weight / (self.rrf_k + rank))

        sorted_cids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)

        final_results: list[ScoredChunk] = []
        for rank, cid in enumerate(sorted_cids[:top_k], start=1):
            chunk = chunk_map[cid]
            final_results.append(
                ScoredChunk(
                    chunk_id=chunk.id,
                    doc_id=chunk.doc_id,
                    doc_title=chunk.doc_title,
                    heading=chunk.heading,
                    content=chunk.content,
                    score=round(rrf_scores[cid], 5),
                    rank=rank,
                    match_source="hybrid_rrf",
                )
            )

        return final_results

    def assess_confidence(self, chunks: list[ScoredChunk], query: str = "") -> str:
        """Determines confidence level: high, medium, or low based on retrieval quality."""
        if not chunks:
            return "low"
        top = chunks[0]

        if top.match_source == "bm25":
            if top.score >= 3.5:
                return "high"
            elif top.score >= 2.5:
                return "medium"
            return "low"
        else:
            if top.score >= 0.018:
                return "high"
            elif top.score >= 0.012:
                return "medium"
            return "low"
