"""API route handlers for OrderLens."""

import os
import shutil
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from orderlens import __version__
from orderlens.api.schemas import (
    AskRequest,
    AskResponse,
    AutoFixRequest,
    AutoFixResponse,
    CitationItem,
    DocsListResponse,
    DocSummary,
    FixSuggestionsResponse,
    HealthResponse,
    IngestResponse,
    OrderCheckRequest,
    OrderCheckResponse,
)
from orderlens.config import settings
from orderlens.ingest.chunker import chunk_document
from orderlens.ingest.loaders import load_directory, load_file
from orderlens.llm.base import LLMProvider
from orderlens.orders.engine import OrderCheckEngine
from orderlens.retrieval.hybrid import HybridRetriever
from orderlens.store import Store

router = APIRouter()


def _get_dependencies(
    request: Request,
) -> tuple[Store, LLMProvider, HybridRetriever, OrderCheckEngine]:
    store: Store = request.app.state.store
    llm: LLMProvider = request.app.state.llm
    retriever: HybridRetriever = request.app.state.retriever
    engine: OrderCheckEngine = request.app.state.engine
    return store, llm, retriever, engine


def _refresh_retriever(request: Request) -> None:
    store: Store = request.app.state.store
    chunks = store.get_all_chunks()
    request.app.state.retriever = HybridRetriever(chunks)
    request.app.state.engine = OrderCheckEngine(
        store=store,
        llm=request.app.state.llm,
        retriever=request.app.state.retriever,
    )


@router.get("/healthz", response_model=HealthResponse)
async def healthz(request: Request) -> HealthResponse:
    store, llm, _, _ = _get_dependencies(request)
    docs = store.list_documents()
    chunks = store.get_all_chunks()
    llm_mode = "gemini" if settings.gemini_api_key else "mock_offline"

    return HealthResponse(
        status="ok",
        version=__version__,
        factory_name=settings.factory_name,
        documents_count=len(docs),
        chunks_count=len(chunks),
        llm_mode=llm_mode,
    )


@router.post("/api/kb/ingest", response_model=IngestResponse)
async def ingest_kb(
    request: Request,
    file: Annotated[UploadFile | None, File()] = None,
) -> IngestResponse:
    store, llm, _, _ = _get_dependencies(request)
    ingested_docs = 0
    created_chunks = 0

    if file is not None and file.filename:
        # Single file upload (multipart)
        suffix = Path(file.filename).suffix.lower()
        if suffix not in (".md", ".txt", ".pdf"):
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file extension '{suffix}'. Allowed: .md, .txt, .pdf",
            )

        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = Path(tmp.name)

        try:
            loaded_doc = load_file(tmp_path)
            loaded_doc.id = Path(file.filename).stem.lower().replace(" ", "_")
            loaded_doc.title = (
                loaded_doc.title or Path(file.filename).stem.replace("_", " ").title()
            )

            store.delete_document_chunks(loaded_doc.id)
            store.insert_document(
                doc_id=loaded_doc.id,
                title=loaded_doc.title,
                source_path=file.filename,
                file_type=loaded_doc.file_type,
            )

            chunks = chunk_document(loaded_doc)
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
                created_chunks += 1
            ingested_docs += 1
        finally:
            if tmp_path.exists():
                os.remove(tmp_path)
    else:
        # Bulk ingest from seed directory
        seed_path = settings.seed_dir_path
        if not seed_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Seed directory '{seed_path}' does not exist.",
            )

        loaded_docs = load_directory(seed_path)
        for doc in loaded_docs:
            store.delete_document_chunks(doc.id)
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
                created_chunks += 1
            ingested_docs += 1

    _refresh_retriever(request)

    return IngestResponse(
        message=f"Successfully ingested {ingested_docs} document(s) with {created_chunks} chunks.",
        documents_ingested=ingested_docs,
        chunks_created=created_chunks,
    )


@router.get("/api/kb/docs", response_model=DocsListResponse)
async def list_docs(request: Request) -> DocsListResponse:
    store, _, _, _ = _get_dependencies(request)
    docs = store.list_documents()
    total_chunks = sum(d.chunk_count for d in docs)
    return DocsListResponse(
        documents=[
            DocSummary(
                id=d.id,
                title=d.title,
                source_path=d.source_path,
                file_type=d.file_type,
                chunk_count=d.chunk_count,
                created_at=d.created_at,
            )
            for d in docs
        ],
        total_chunks=total_chunks,
    )


@router.post("/api/ask", response_model=AskResponse)
async def ask_knowledge_base(request: Request, body: AskRequest) -> AskResponse:
    _, llm, retriever, _ = _get_dependencies(request)
    query = body.question.strip()

    # Generate query embedding if available
    query_emb = await llm.embed(query)
    scored_chunks = retriever.retrieve(query, query_embedding=query_emb, top_k=4)
    confidence = retriever.assess_confidence(scored_chunks, query=query)

    # Check for grounding: if retrieval finds nothing relevant, do not invent answers
    if not scored_chunks or confidence == "low":
        return AskResponse(
            question=query,
            answer=(
                "I could not find this in the knowledge base. "
                "This inquiry requires factory engineer review or custom engineering assessment."
            ),
            confidence="low",
            citations=[],
        )

    # Grounded answer generation using retrieved context
    context_blocks: list[str] = []
    citations: list[CitationItem] = []
    for sc in scored_chunks:
        context_blocks.append(
            f"[{sc.chunk_id}] Document: {sc.doc_title} | Section: {sc.heading}\n{sc.content}"
        )
        citations.append(
            CitationItem(
                chunk_id=sc.chunk_id,
                doc_title=sc.doc_title,
                heading=sc.heading,
                snippet=sc.content[:240].strip() + ("..." if len(sc.content) > 240 else ""),
            )
        )

    prompt = (
        "Answer the user's question about CNC machining capabilities strictly using the following factory context.\n"
        "Hard rules:\n"
        "- Ground every statement in the context.\n"
        "- Append citations in brackets like [document_chunk_id].\n"
        "- If the context does not answer the question, state: 'I could not find this in the knowledge base.'\n\n"
        f"Context:\n{chr(10).join(context_blocks)}\n\n"
        f"Question: {query}\n"
    )

    answer = await llm.generate_text(
        prompt=prompt,
        system_instruction="You are OrderLens, an assistant answering questions about factory capabilities strictly grounded in knowledge base chunks.",
    )

    if not answer.strip():
        answer = "I could not find this in the knowledge base. This inquiry requires factory engineer review."
        confidence = "low"

    return AskResponse(
        question=query,
        answer=answer,
        confidence=confidence,
        citations=citations,
    )


@router.post("/api/orders/check", response_model=OrderCheckResponse)
async def check_order(request: Request, body: OrderCheckRequest) -> OrderCheckResponse:
    desc = body.description.strip()
    if len(desc) < 5:
        raise HTTPException(
            status_code=400,
            detail="Order description must be at least 5 characters.",
        )

    _, _, _, engine = _get_dependencies(request)
    result = await engine.run_precheck(desc)

    return OrderCheckResponse(**result)


@router.post("/api/orders/suggest-fixes", response_model=FixSuggestionsResponse)
async def suggest_order_fixes(request: Request, body: OrderCheckRequest) -> FixSuggestionsResponse:
    desc = body.description.strip()
    if len(desc) < 5:
        raise HTTPException(
            status_code=400,
            detail="Order description must be at least 5 characters.",
        )

    _, _, _, engine = _get_dependencies(request)
    result = await engine.suggest_fixes(desc)
    return FixSuggestionsResponse(**result)


@router.post("/api/orders/autofix", response_model=AutoFixResponse)
async def autofix_order(request: Request, body: AutoFixRequest) -> AutoFixResponse:
    desc = body.description.strip()
    if len(desc) < 5:
        raise HTTPException(
            status_code=400,
            detail="Order description must be at least 5 characters.",
        )

    _, _, _, engine = _get_dependencies(request)
    result = await engine.run_autofix(desc, change_ids=body.change_ids)

    return AutoFixResponse(**result)


@router.get("/api/orders/{order_id}", response_model=OrderCheckResponse)
async def get_order_result(request: Request, order_id: str) -> OrderCheckResponse:
    store, _, _, _ = _get_dependencies(request)
    rec = store.get_order(order_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Order check '{order_id}' not found.")

    # Reconstruct citations from checks
    all_citations: list[dict] = []
    seen = set()
    for chk in rec.checks:
        for cit in chk.get("citations", []):
            cid = cit.get("chunk_id")
            if cid and cid not in seen:
                seen.add(cid)
                all_citations.append(cit)

    return OrderCheckResponse(
        order_id=rec.id,
        overall_status=rec.overall_status,
        confidence=rec.confidence,
        confidence_reason=rec.engineer_view.get("confidence_reason", ""),
        structured_fields=rec.structured_fields,
        checks=rec.checks,  # type: ignore[arg-type]
        customer_view=rec.customer_view,  # type: ignore[arg-type]
        engineer_view=rec.engineer_view,  # type: ignore[arg-type]
        citations=all_citations,  # type: ignore[arg-type]
    )
