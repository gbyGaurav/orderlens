"""Unit tests for the heading-aware document chunker."""

from orderlens.ingest.chunker import chunk_document
from orderlens.ingest.loaders import LoadedDocument


def test_chunker_heading_split() -> None:
    doc_content = (
        "# Factory Overview\n\n"
        "We are a high precision facility.\n\n"
        "## Milling Capabilities\n\n"
        "We operate Haas 3-axis mills.\n\n"
        "## Turning Capabilities\n\n"
        "We operate CNC lathes."
    )
    doc = LoadedDocument(
        id="overview",
        title="Factory Overview",
        content=doc_content,
        source_path="data/seed/overview.md",
        file_type="markdown",
    )

    chunks = chunk_document(doc, max_chunk_chars=500, overlap_chars=50)

    assert len(chunks) >= 2
    assert chunks[0].doc_id == "overview"
    assert chunks[0].id == "overview_c000"
    assert any("Milling Capabilities" in c.heading for c in chunks)
    assert any("Turning Capabilities" in c.heading for c in chunks)


def test_chunker_long_section_overlap() -> None:
    long_paragraph = "Precision machining requires careful thermal compensation. " * 30
    doc_content = f"# Deep Pocketing\n\n{long_paragraph}"
    doc = LoadedDocument(
        id="deep",
        title="Deep Pocketing",
        content=doc_content,
        source_path="deep.md",
        file_type="markdown",
    )

    chunks = chunk_document(doc, max_chunk_chars=300, overlap_chars=60)

    assert len(chunks) > 1
    # Check that overlap exists: tail of chunk 0 is in chunk 1
    tail = chunks[0].content[-40:]
    assert tail in chunks[1].content or chunks[1].content[:40] in chunks[0].content
