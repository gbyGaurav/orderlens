"""Document loaders for .md, .txt, and optional .pdf files."""

import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class LoadedDocument:
    id: str
    title: str
    content: str
    source_path: str
    file_type: str


def _clean_text(text: str) -> str:
    """Normalize line endings and multiple blank lines."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _extract_title_from_markdown(content: str, fallback: str) -> str:
    """Extract first top-level header or return fallback."""
    for line in content.split("\n"):
        line_s = line.strip()
        if line_s.startswith("# "):
            title = line_s.lstrip("# ").strip()
            # If the title is "SAMPLE - not real factory data", look for the next #
            if "SAMPLE" in title.upper():
                continue
            return title
    return fallback


def load_markdown_file(path: str | Path) -> LoadedDocument:
    p = Path(path)
    content = _clean_text(p.read_text(encoding="utf-8", errors="replace"))
    file_id = p.stem.lower().replace(" ", "_")
    title = _extract_title_from_markdown(content, fallback=p.stem.replace("_", " ").title())
    return LoadedDocument(
        id=file_id,
        title=title,
        content=content,
        source_path=str(p.as_posix()),
        file_type="markdown",
    )


def load_text_file(path: str | Path) -> LoadedDocument:
    p = Path(path)
    content = _clean_text(p.read_text(encoding="utf-8", errors="replace"))
    file_id = p.stem.lower().replace(" ", "_")
    first_line = content.split("\n", 1)[0].strip()
    title = first_line[:60] if first_line else p.stem.replace("_", " ").title()
    return LoadedDocument(
        id=file_id,
        title=title,
        content=content,
        source_path=str(p.as_posix()),
        file_type="text",
    )


def load_pdf_file(path: str | Path) -> LoadedDocument:
    p = Path(path)
    file_id = p.stem.lower().replace(" ", "_")
    text_chunks: list[str] = []
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(p))
        for page_idx, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            if page_text.strip():
                text_chunks.append(f"--- Page {page_idx + 1} ---\n" + page_text.strip())
        content = _clean_text("\n\n".join(text_chunks))
    except Exception as exc:
        content = f"[PDF extraction failed for {p.name}: {exc}]"

    title = p.stem.replace("_", " ").title()
    return LoadedDocument(
        id=file_id,
        title=title,
        content=content,
        source_path=str(p.as_posix()),
        file_type="pdf",
    )


def load_file(path: str | Path) -> LoadedDocument:
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in (".md", ".markdown"):
        return load_markdown_file(p)
    elif suffix in (".txt", ".text"):
        return load_text_file(p)
    elif suffix == ".pdf":
        return load_pdf_file(p)
    else:
        # Default to text loader
        return load_text_file(p)


def load_directory(dir_path: str | Path) -> list[LoadedDocument]:
    d = Path(dir_path)
    if not d.exists() or not d.is_dir():
        return []

    docs: list[LoadedDocument] = []
    for root, _, files in os.walk(d):
        for fname in sorted(files):
            ext = Path(fname).suffix.lower()
            if ext in (".md", ".markdown", ".txt", ".pdf"):
                docs.append(load_file(Path(root) / fname))
    return docs
