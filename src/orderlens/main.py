"""FastAPI application factory, lifespan management, and startup seed ingestion."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from orderlens import __version__
from orderlens.api.middleware import RequestIdAndLoggingMiddleware, SimpleRateLimiterMiddleware
from orderlens.api.routes import router as api_router
from orderlens.config import settings
from orderlens.ingest.chunker import chunk_document
from orderlens.ingest.loaders import load_directory
from orderlens.llm import get_llm_provider
from orderlens.orders.engine import OrderCheckEngine
from orderlens.retrieval.hybrid import HybridRetriever
from orderlens.store import Store

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("orderlens")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup: initialize database, auto-ingest seed files if empty, load retriever and engine."""
    logger.info("Initializing OrderLens v%s...", __version__)
    store = Store(db_path=settings.db_path)
    llm = get_llm_provider()

    # Check if database has documents; if not, auto-ingest from seed directory
    existing_docs = store.list_documents()
    if not existing_docs and settings.seed_dir_path.exists():
        logger.info("Auto-ingesting seed documents from %s...", settings.seed_dir)
        loaded = load_directory(settings.seed_dir_path)
        for doc in loaded:
            store.insert_document(
                doc_id=doc.id,
                title=doc.title,
                source_path=doc.source_path,
                file_type=doc.file_type,
            )
            chunks = chunk_document(doc)
            for c in chunks:
                emb = await llm.embed(c.content)
                store.insert_chunk(
                    chunk_id=c.id,
                    doc_id=c.doc_id,
                    chunk_index=c.chunk_index,
                    heading=c.heading,
                    content=c.content,
                    embedding=emb,
                )
        logger.info("Seed ingestion complete: %d documents ingested.", len(loaded))

    # Initialize hybrid retriever with all stored chunks
    all_chunks = store.get_all_chunks()
    retriever = HybridRetriever(all_chunks)
    engine = OrderCheckEngine(store=store, llm=llm, retriever=retriever)

    # Attach to app state for dependency injection in routes
    app.state.store = store
    app.state.llm = llm
    app.state.retriever = retriever
    app.state.engine = engine

    yield

    logger.info("OrderLens shutdown completed.")


def create_app() -> FastAPI:
    """Builds and configures the FastAPI application."""
    app = FastAPI(
        title="OrderLens",
        description="CNC Machining Order Pre-Check Assistant",
        version=__version__,
        lifespan=lifespan,
    )

    # Middleware
    app.add_middleware(RequestIdAndLoggingMiddleware)
    app.add_middleware(
        SimpleRateLimiterMiddleware,
        requests_limit=settings.rate_limit_requests,
        window_seconds=settings.rate_limit_window_seconds,
    )

    # Mount API routes
    app.include_router(api_router)

    # Web static directory
    web_dir = Path(__file__).parent / "web"
    if web_dir.exists():
        app.mount("/static", StaticFiles(directory=str(web_dir)), name="static")

        @app.get("/", include_in_schema=False)
        async def serve_index() -> FileResponse:
            return FileResponse(web_dir / "index.html")

    return app


app = create_app()
