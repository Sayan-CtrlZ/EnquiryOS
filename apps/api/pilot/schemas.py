"""Pydantic v2 contracts for Module 12 pilot governance, kill-switch, tracing & erasure."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

RolloutStage = Literal["shadow", "draft_only", "limited_approved_sends", "manual_revert"]
AlertStatus = Literal["ok", "warning", "critical"]


class RetentionPolicySpec(BaseModel):
    messages_days: int = Field(default=365, ge=7, le=3650)
    audio_days: int = Field(default=90, ge=1, le=3650)
    files_days: int = Field(default=365, ge=7, le=3650)
    logs_days: int = Field(default=365, ge=30, le=3650)
    backups_days: int = Field(default=30, ge=7, le=365)


class ProviderDataFlowRecord(BaseModel):
    provider: str
    purpose: str
    data_sent: str
    raw_pii_restricted: bool = True
    retention_term: str


class PilotControlState(BaseModel):
    organisation_id: uuid.UUID
    rollout_stage: RolloutStage
    kill_switch_active: bool
    external_sends_permitted: bool
    revert_reason: str | None = None
    last_reverted_at: datetime | None = None
    retention_policy: RetentionPolicySpec
    approved_providers: list[ProviderDataFlowRecord]
    updated_at: datetime


class UpdatePilotControlRequest(BaseModel):
    rollout_stage: RolloutStage | None = None
    kill_switch_active: bool | None = None
    revert_reason: str | None = Field(default=None, max_length=500)
    retention_policy: RetentionPolicySpec | None = None
    approved_providers: list[ProviderDataFlowRecord] | None = None


class KillSwitchRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)
    revert_to_manual: bool = True


class RevertTriggerRequest(BaseModel):
    trigger_type: Literal["duplicate_delivery", "data_exposure", "incorrect_pricing", "manual"]
    description: str = Field(..., min_length=5, max_length=500)
    owner_name: str = Field(..., min_length=2, max_length=120)
    owner_role: str = Field(default="ops_owner", min_length=2, max_length=64)


class OperationalAlertItem(BaseModel):
    key: str
    label: str
    status: AlertStatus
    observed_value: str
    threshold: str
    detail: str


class PilotReadinessReport(BaseModel):
    database_ready: bool
    https_enforced_recommended: bool
    session_cookie_secure: bool
    kill_switch_active: bool
    rollout_stage: RolloutStage
    external_sends_permitted: bool
    pending_jobs: int
    quarantined_dlq_jobs: int
    outbox_failed_or_reconcile: int
    open_critical_issues: int
    alerts: list[OperationalAlertItem]


class BackupRestoreDrillRecord(BaseModel):
    id: uuid.UUID
    drill_id: str
    target_environment: str
    tickets_verified: int
    messages_verified: int
    quotes_verified: int
    audit_events_verified: int
    checksum_sha256: str
    passed: bool
    notes: str | None = None
    created_at: datetime


class PilotIssueRecord(BaseModel):
    id: uuid.UUID
    issue_key: str
    title: str
    severity: Literal["critical", "high", "medium", "low"]
    category: Literal["delivery", "pricing", "rag", "isolation", "ops", "ux"]
    owner_name: str
    owner_role: str
    status: Literal["open", "in_progress", "resolved"]
    trigger_revert: bool
    resolution_note: str | None = None
    created_at: datetime
    updated_at: datetime


class CreatePilotIssueRequest(BaseModel):
    issue_key: str = Field(..., min_length=2, max_length=32)
    title: str = Field(..., min_length=5, max_length=240)
    severity: Literal["critical", "high", "medium", "low"] = "medium"
    category: Literal["delivery", "pricing", "rag", "isolation", "ops", "ux"] = "ops"
    owner_name: str = Field(..., min_length=2, max_length=120)
    owner_role: str = Field(default="ops_owner", min_length=2, max_length=64)
    trigger_revert: bool = False


class UpdatePilotIssueRequest(BaseModel):
    status: Literal["open", "in_progress", "resolved"] | None = None
    owner_name: str | None = Field(default=None, min_length=2, max_length=120)
    resolution_note: str | None = Field(default=None, max_length=500)


class EraseTenantTargetRequest(BaseModel):
    target_type: Literal["customer", "document"]
    target_id: uuid.UUID
    confirm: bool = Field(..., description="Must be true to execute permanent purge.")


class VerifiableDeletionReport(BaseModel):
    target_type: Literal["customer", "document"]
    target_id: uuid.UUID
    db_rows_deleted: int
    storage_objects_deleted: int
    embedding_chunks_deleted: int
    cache_keys_purged: int
    verified_absent: bool
    detail: str


class QuoteTraceLineItem(BaseModel):
    sku: str
    size: str
    quantity: int
    available_units: int
    shortfall_units: int
    unit_rate: Decimal
    line_total: Decimal
    currency: str
    rate_version: str


class QuoteEvidenceFieldTrace(BaseModel):
    field_name: str
    value: Any
    source_message_id: uuid.UUID | None = None
    evidence_span: str | None = None
    author_type: str
    confirmation_status: str


class QuoteEvidenceTraceResponse(BaseModel):
    quote_id: uuid.UUID
    ticket_id: uuid.UUID
    quote_revision: int
    ticket_revision: int
    status: str
    is_valid: bool
    matched_sku: str | None = None
    goods_subtotal: Decimal
    discount_total: Decimal
    currency: str
    approval_snapshot_hash: str | None = None
    pdf_object_key: str | None = None
    lines: list[QuoteTraceLineItem] = Field(default_factory=list)
    field_evidence: list[QuoteEvidenceFieldTrace] = Field(default_factory=list)
    approvals: list[dict[str, Any]] = Field(default_factory=list)
    outbox_records: list[dict[str, Any]] = Field(default_factory=list)
    knowledge_citations: list[dict[str, Any]] = Field(default_factory=list)
    workflow_tool_calls: list[dict[str, Any]] = Field(default_factory=list)
