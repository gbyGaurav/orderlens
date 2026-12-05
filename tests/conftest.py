"""Pytest fixtures for OrderLens test suite."""

import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from orderlens.config import settings
from orderlens.ingest.chunker import chunk_document
from orderlens.ingest.loaders import load_directory
from orderlens.llm.mock import MockProvider
from orderlens.main import create_app
from orderlens.orders.engine import OrderCheckEngine
from orderlens.retrieval.hybrid import HybridRetriever
from orderlens.store import Store


@pytest.fixture
def temp_db() -> Generator[Store, None, None]:
    """Provides a fresh isolated SQLite store in a temporary directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_orderlens.db"
        store = Store(db_path=db_path)
        yield store


@pytest.fixture
def seeded_store(temp_db: Store) -> Store:
    """Populates temporary store with data/seed documents."""
    seed_path = settings.seed_dir_path
    if seed_path.exists():
        docs = load_directory(seed_path)
        for doc in docs:
            temp_db.insert_document(
                doc_id=doc.id,
                title=doc.title,
                source_path=doc.source_path,
                file_type=doc.file_type,
            )
            chunks = chunk_document(doc)
            for c in chunks:
                temp_db.insert_chunk(
                    chunk_id=c.id,
                    doc_id=c.doc_id,
                    chunk_index=c.chunk_index,
                    heading=c.heading,
                    content=c.content,
                    embedding=None,
                )
    return temp_db


@pytest.fixture
def test_retriever(seeded_store: Store) -> HybridRetriever:
    """HybridRetriever built over all seeded chunks."""
    chunks = seeded_store.get_all_chunks()
    return HybridRetriever(chunks)


@pytest.fixture
def test_engine(seeded_store: Store, test_retriever: HybridRetriever) -> OrderCheckEngine:
    """OrderCheckEngine configured with MockProvider."""
    return OrderCheckEngine(
        store=seeded_store,
        llm=MockProvider(),
        retriever=test_retriever,
    )


@pytest.fixture
def client(
    seeded_store: Store, test_retriever: HybridRetriever, test_engine: OrderCheckEngine
) -> Generator[TestClient, None, None]:
    """FastAPI TestClient with injected mock dependencies."""
    app = create_app()
    app.state.store = seeded_store
    app.state.llm = MockProvider()
    app.state.retriever = test_retriever
    app.state.engine = test_engine

    with TestClient(app) as tc:
        yield tc
