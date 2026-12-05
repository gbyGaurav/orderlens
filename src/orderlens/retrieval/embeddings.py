"""Cosine similarity calculation and vector search using pure numpy."""

from dataclasses import dataclass

import numpy as np

from orderlens.store import ChunkRecord


@dataclass
class EmbeddingResult:
    chunk: ChunkRecord
    score: float


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """Calculate cosine similarity between two 1D float arrays."""
    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return float(np.dot(vec_a, vec_b) / (norm_a * norm_b))


class EmbeddingIndex:
    """Numpy-based vector index for float32 embeddings."""

    def __init__(self, chunks: list[ChunkRecord]) -> None:
        self.chunks: list[ChunkRecord] = []
        vectors: list[np.ndarray] = []

        for chunk in chunks:
            if chunk.embedding is not None and len(chunk.embedding) > 0:
                self.chunks.append(chunk)
                vectors.append(chunk.embedding.astype(np.float32))

        if vectors:
            self.matrix = np.vstack(vectors)  # shape (N, D)
            # Pre-normalize rows for fast cosine dot products
            norms = np.linalg.norm(self.matrix, axis=1, keepdims=True)
            norms[norms == 0] = 1e-9
            self.matrix_norm = self.matrix / norms
        else:
            self.matrix = np.empty((0, 0), dtype=np.float32)
            self.matrix_norm = np.empty((0, 0), dtype=np.float32)

    def is_empty(self) -> bool:
        return len(self.chunks) == 0

    def search(self, query_vector: np.ndarray, top_k: int = 5) -> list[EmbeddingResult]:
        """Search nearest chunks to query_vector using cosine similarity."""
        if self.is_empty():
            return []

        q = query_vector.astype(np.float32)
        q_norm_val = np.linalg.norm(q)
        if q_norm_val == 0:
            return []
        q_unit = q / q_norm_val

        # Vectorized dot product gives cosine similarities
        scores = np.dot(self.matrix_norm, q_unit)  # shape (N,)

        top_indices = np.argsort(scores)[::-1][:top_k]
        results: list[EmbeddingResult] = []
        for idx in top_indices:
            sim = float(scores[idx])
            results.append(
                EmbeddingResult(
                    chunk=self.chunks[idx],
                    score=round(sim, 4),
                )
            )
        return results
