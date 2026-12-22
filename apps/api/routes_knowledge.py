"""Module 04 knowledge endpoints (/v1/documents, /v1/jobs/{id}, /v1/search)."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile, status

from apps.api.auth.dependencies import (
    CorrelationId,
    CurrentPrincipal,
    DbSession,
    RuntimeSettings,
)
from apps.api.knowledge.schemas import (
    AccessScope,
    ChunkExcerptResponse,
    ChunkStrategy,
    DocumentSummary,
    DocumentType,
    DocumentUploadResponse,
    IngestionJobResponse,
    SearchRequest,
    SearchResponse,
)
from apps.api.knowledge.service import KnowledgeService

router = APIRouter(prefix="/v1", tags=["module04-knowledge"])


@router.post(
    "/documents",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
    file: Annotated[UploadFile, File(...)],
    title: Annotated[str, Form()] = "",
    document_type: Annotated[DocumentType, Form()] = "policy",
    access_scope: Annotated[AccessScope, Form()] = "all_staff",
    chunk_strategy: Annotated[ChunkStrategy, Form()] = "fixed_400",
    document_id: Annotated[uuid.UUID | None, Form()] = None,
    effective_from: Annotated[datetime | None, Form()] = None,
    effective_to: Annotated[datetime | None, Form()] = None,
) -> DocumentUploadResponse:
    """Validate, scan, privately store, parse, and incrementally index an uploaded document."""
    raw_bytes = await file.read()
    service = KnowledgeService(settings)
    return service.ingest_document(
        db,
        principal=principal,
        filename=file.filename or "upload.txt",
        content_type=file.content_type,
        raw_bytes=raw_bytes,
        title=title or (file.filename or "Untitled Document"),
        document_type=document_type,
        access_scope=access_scope,
        chunk_strategy=chunk_strategy,
        document_id=document_id,
        effective_from=effective_from,
        effective_to=effective_to,
        correlation_id=correlation_id,
    )


@router.get("/documents", response_model=list[DocumentSummary])
def list_documents(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> list[DocumentSummary]:
    """List workspace documents and versions visible to the authenticated staff role."""
    return KnowledgeService(settings).list_documents(db, principal=principal)


@router.get("/documents/{document_id}/chunks/{chunk_id}", response_model=ChunkExcerptResponse)
def get_chunk_excerpt(
    document_id: uuid.UUID,
    chunk_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> ChunkExcerptResponse:
    """Retrieve an exact passage excerpt for clickable citations."""
    return KnowledgeService(settings).get_chunk_excerpt(
        db,
        principal=principal,
        document_id=document_id,
        chunk_id=chunk_id,
    )


@router.get("/jobs", response_model=list[IngestionJobResponse])
def list_ingestion_jobs(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> list[IngestionJobResponse]:
    """List recent document ingestion jobs and any failure summaries within workspace."""
    return KnowledgeService(settings).list_jobs(db, principal=principal)


@router.get("/jobs/{job_id}", response_model=IngestionJobResponse)
def get_ingestion_job(
    job_id: str,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
) -> IngestionJobResponse:
    """Return ingestion job progress and redacted error summary if failed."""
    return KnowledgeService(settings).get_job(
        db,
        principal=principal,
        job_id=job_id,
    )


@router.post("/search", response_model=SearchResponse)
def search_knowledge(
    payload: SearchRequest,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: RuntimeSettings,
    correlation_id: CorrelationId,
) -> SearchResponse:
    """Run tenant-scoped hybrid search (pgvector + BM25 + RRF + reranker) with citations."""
    return KnowledgeService(settings).search(
        db,
        principal=principal,
        req=payload,
        correlation_id=correlation_id,
    )
