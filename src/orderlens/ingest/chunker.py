"""Heading-aware document chunker with configurable overlap."""

import re
from dataclasses import dataclass

from orderlens.ingest.loaders import LoadedDocument


@dataclass
class DocumentChunk:
    id: str
    doc_id: str
    doc_title: str
    chunk_index: int
    heading: str
    content: str


def _split_into_paragraphs(text: str) -> list[str]:
    """Split text into distinct non-empty paragraphs."""
    raw = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return raw


def _chunk_text_with_overlap(
    text: str, max_chars: int = 700, overlap_chars: int = 120
) -> list[str]:
    """Split a block of text into sub-blocks respecting paragraph boundaries and overlap."""
    if len(text) <= max_chars:
        return [text]

    paragraphs = _split_into_paragraphs(text)
    if not paragraphs:
        return [text]

    chunks: list[str] = []
    current_parts: list[str] = []
    current_len = 0

    for p in paragraphs:
        # If a single paragraph is enormous, split by sentences
        if len(p) > max_chars:
            sentences = re.split(r"(?<=[.!?])\s+", p)
            for s in sentences:
                if current_len + len(s) + 1 > max_chars and current_parts:
                    chunk_str = "\n\n".join(current_parts).strip()
                    chunks.append(chunk_str)
                    # Keep overlap from the end
                    overlap_pool = chunk_str[-overlap_chars:]
                    current_parts = [overlap_pool, s] if overlap_pool else [s]
                    current_len = sum(len(x) for x in current_parts) + len(current_parts)
                else:
                    current_parts.append(s)
                    current_len += len(s) + 1
        else:
            if current_len + len(p) + 2 > max_chars and current_parts:
                chunk_str = "\n\n".join(current_parts).strip()
                chunks.append(chunk_str)
                # Overlap: keep the last paragraph if its length fits overlap
                last_p = current_parts[-1]
                if len(last_p) <= overlap_chars:
                    current_parts = [last_p, p]
                else:
                    current_parts = [p]
                current_len = sum(len(x) for x in current_parts) + 2
            else:
                current_parts.append(p)
                current_len += len(p) + 2

    if current_parts:
        final_str = "\n\n".join(current_parts).strip()
        if not chunks or final_str != chunks[-1]:
            chunks.append(final_str)

    return chunks


def chunk_document(
    doc: LoadedDocument, max_chunk_chars: int = 700, overlap_chars: int = 120
) -> list[DocumentChunk]:
    """Splits a LoadedDocument into heading-aware chunks with overlap."""
    lines = doc.content.split("\n")
    sections: list[tuple[str, list[str]]] = []
    current_heading = doc.title
    current_lines: list[str] = []

    heading_pattern = re.compile(r"^(#{1,4})\s+(.+)$")

    for line in lines:
        match = heading_pattern.match(line.strip())
        if match:
            # Check if previous section has content
            sec_text = "\n".join(current_lines).strip()
            if sec_text:
                sections.append((current_heading, current_lines))
            heading_text = match.group(2).strip()
            current_heading = heading_text
            current_lines = [line]
        else:
            current_lines.append(line)

    sec_text = "\n".join(current_lines).strip()
    if sec_text:
        sections.append((current_heading, current_lines))

    if not sections:
        sections = [(doc.title, [doc.content])]

    chunks: list[DocumentChunk] = []
    chunk_index = 0

    for heading, sec_lines in sections:
        section_body = "\n".join(sec_lines).strip()
        if not section_body:
            continue

        # Sub-divide if section is longer than max_chunk_chars
        sub_chunks = _chunk_text_with_overlap(
            section_body, max_chars=max_chunk_chars, overlap_chars=overlap_chars
        )
        for sub in sub_chunks:
            chunk_id = f"{doc.id}_c{chunk_index:03d}"
            chunks.append(
                DocumentChunk(
                    id=chunk_id,
                    doc_id=doc.id,
                    doc_title=doc.title,
                    chunk_index=chunk_index,
                    heading=heading,
                    content=sub,
                )
            )
            chunk_index += 1

    return chunks
