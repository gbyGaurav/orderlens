"""Unit tests for the custom BM25 index and tokenization."""

from orderlens.retrieval.bm25 import BM25Index, tokenize
from orderlens.store import ChunkRecord


def test_tokenize_normalization() -> None:
    tokens = tokenize("Aluminium 6061-T6 with ±0.025mm tolerance and 3-axis milling!")
    assert "6061-t6" in tokens or "6061" in tokens
    assert "tolerance" in tokens
    assert "milling" in tokens
    # Common stop words like 'with', 'and' should be removed
    assert "with" not in tokens
    assert "and" not in tokens


def test_bm25_ranking() -> None:
    chunks = [
        ChunkRecord(
            id="c1",
            doc_id="d1",
            doc_title="Materials",
            chunk_index=0,
            heading="Aluminium 6061",
            content="Aluminium 6061 is highly machinable with excellent anodizing capabilities.",
        ),
        ChunkRecord(
            id="c2",
            doc_id="d1",
            doc_title="Materials",
            chunk_index=1,
            heading="Stainless 304",
            content="Stainless 304 has good corrosion resistance but work-hardens rapidly.",
        ),
        ChunkRecord(
            id="c3",
            doc_id="d2",
            doc_title="Machines",
            chunk_index=0,
            heading="Haas VF-4SS",
            content="Large work envelope with 12000 RPM spindle for high speed aluminium cutting.",
        ),
    ]

    index = BM25Index(chunks)

    # Query for stainless
    results = index.search("stainless work-hardening corrosion", top_k=3)
    assert len(results) > 0
    assert results[0].chunk.id == "c2"

    # Query for anodizing
    results_al = index.search("anodizing aluminium", top_k=3)
    assert len(results_al) > 0
    assert results_al[0].chunk.id == "c1"


def test_bm25_empty_query() -> None:
    chunks = [
        ChunkRecord(
            id="c1", doc_id="d1", doc_title="Title", chunk_index=0, heading="H", content="Content"
        )
    ]
    index = BM25Index(chunks)
    assert index.search("") == []
    assert index.search("the and is") == []
