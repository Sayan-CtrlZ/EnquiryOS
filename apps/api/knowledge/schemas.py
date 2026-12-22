"""Pydantic v2 schemas for Module 04 knowledge documents, jobs, citations, and search."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

DocumentType = Literal["policy", "faq", "shipping_rule", "catalogue", "other"]
AccessScope = Literal["all_staff", "approvers_only", "admin_only"]
ChunkStrategy = Literal["fixed_400", "section"]
JobStatus = Literal["queued", "processing", "ready", "failed"]
SearchStatus = Literal["answered", "needs_review"]


class DocumentVersionSummary(BaseModel):
    """Summary of an immutable indexed document version."""

    id: uuid.UUID
    version_number: int
    filename: str
    content_type: str
    byte_size: int
    status: JobStatus
    parser_backend: str
    chunk_strategy: ChunkStrategy
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    is_active: bool
    chunk_count: int
    reused_chunk_count: int
    embedded_chunk_count: int
    retired_chunk_count: int
    created_at: datetime


class DocumentSummary(BaseModel):
    """Workspace document and version history."""

    id: uuid.UUID
    title: str
    document_type: DocumentType
    access_scope: AccessScope
    active_version_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime
    versions: list[DocumentVersionSummary] = []


class DocumentUploadResponse(BaseModel):
    """Response returned by POST /v1/documents."""

    document_id: uuid.UUID
    version_id: uuid.UUID
    job_id: str
    title: str
    version_number: int
    status: JobStatus
    parser_backend: str
    chunk_strategy: ChunkStrategy
    chunk_count: int
    reused_chunk_count: int
    embedded_chunk_count: int
    retired_chunk_count: int


class IngestionJobResponse(BaseModel):
    """Ingestion pipeline job status returned by GET /v1/jobs/{id}."""

    id: str
    document_id: uuid.UUID
    version_id: uuid.UUID
    job_type: str
    status: JobStatus
    progress_pct: int
    details: dict[str, Any] | None = None
    error_summary: str | None = None
    created_at: datetime
    updated_at: datetime


class ChunkExcerptResponse(BaseModel):
    """Full passage excerpt returned for click-to-view citations."""

    id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    version_id: uuid.UUID
    version_number: int
    section_id: str
    section_title: str | None = None
    page_number: int | None = None
    row_reference: str | None = None
    chunk_strategy: str
    token_count: int
    content: str
    content_hash: str
    ocr_uncertain: bool
    reused_embedding: bool
    effective_from: datetime | None = None
    effective_to: datetime | None = None


class SearchRequest(BaseModel):
    """Input payload for POST /v1/search."""

    query: str = Field(min_length=2, max_length=1000)
    document_type: DocumentType | None = None
    top_k: int = Field(default=5, ge=1, le=20)
    include_answer: bool = True
    provider: Literal["mock", "groq"] | None = None

    @field_validator("query")
    @classmethod
    def _clean_query(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("Search query must be at least 2 characters.")
        return stripped


class SearchCitation(BaseModel):
    """Ranked passage citation produced by hybrid search + RRF + reranking."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    version_id: uuid.UUID
    version_number: int
    section_id: str
    section_title: str | None = None
    page_number: int | None = None
    row_reference: str | None = None
    excerpt: str
    content: str
    content_hash: str
    ocr_uncertain: bool
    is_expired: bool
    vector_score: float
    bm25_score: float
    rrf_score: float
    rerank_score: float


class SearchResponse(BaseModel):
    """Grounded policy answer, verification status, citations, and metrics."""

    query: str
    status: SearchStatus
    needs_review_reason: str | None = None
    answer: str
    citations: list[SearchCitation] = []
    cache_hit: bool = False
    elapsed_ms: int
    candidates_considered: int
    embedding_model: str
    embedding_dim: int
    warning: str | None = None
