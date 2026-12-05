"""Unit tests for cosine similarity and pure numpy vector indexing."""

import numpy as np

from orderlens.retrieval.embeddings import EmbeddingIndex, cosine_similarity
from orderlens.store import ChunkRecord


def test_cosine_similarity() -> None:
    v1 = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    v2 = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    v3 = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    v4 = np.array([-1.0, 0.0, 0.0], dtype=np.float32)

    # Identical
    assert pytest_approx(cosine_similarity(v1, v2), 1.0)
    # Orthogonal
    assert pytest_approx(cosine_similarity(v1, v3), 0.0)
    # Opposite
    assert pytest_approx(cosine_similarity(v1, v4), -1.0)
    # Zero vector
    assert cosine_similarity(v1, np.zeros(3, dtype=np.float32)) == 0.0


def pytest_approx(a: float, b: float, tol: float = 1e-4) -> bool:
    return abs(a - b) < tol


def test_embedding_index_search() -> None:
    c1 = ChunkRecord(
        id="c1",
        doc_id="d1",
        doc_title="Doc1",
        chunk_index=0,
        heading="Head1",
        content="Text 1",
        embedding=np.array([1.0, 0.0, 0.0], dtype=np.float32),
    )
    c2 = ChunkRecord(
        id="c2",
        doc_id="d1",
        doc_title="Doc1",
        chunk_index=1,
        heading="Head2",
        content="Text 2",
        embedding=np.array([0.0, 1.0, 0.0], dtype=np.float32),
    )

    index = EmbeddingIndex([c1, c2])
    assert not index.is_empty()

    q = np.array([0.9, 0.1, 0.0], dtype=np.float32)
    results = index.search(q, top_k=2)

    assert len(results) == 2
    assert results[0].chunk.id == "c1"
    assert results[0].score > results[1].score
