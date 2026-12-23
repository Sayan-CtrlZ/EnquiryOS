"""Module 11 per-org quotas, backpressure, retry/backoff/jitter, and job quarantine."""

from __future__ import annotations

import hashlib
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from db.models import JobExecution
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from apps.api.auth.context import bind_postgres_tenant_context
from apps.api.memory.redis_store import RedisMemoryStore


class TransientUpstreamError(RuntimeError):
    """Retryable upstream failure (429 rate limit, network timeout, S3 503)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class QuotaCheckResult:
    allowed: bool
    requests_in_window: int
    rpm_limit: int
    pending_jobs: int
    max_pending_jobs: int
    retry_after_seconds: int
    reason: str | None = None


def check_org_quota(
    session: Session | None,
    redis_store: RedisMemoryStore,
    *,
    organisation_id: uuid.UUID,
    rpm_limit: int = 300,
    max_pending_jobs: int = 100,
    window_seconds: int = 60,
    increment: bool = True,
) -> QuotaCheckResult:
    """Enforce per-organisation request-rate and pending-queue backpressure quotas."""
    bucket = int(time.time() // window_seconds)
    quota_key = f"quota:{bucket}"
    entry = redis_store.get_cache_entry(organisation_id, "rl", quota_key)
    current = int(entry.get("count", 0)) if entry is not None else 0

    pending = 0
    if session is not None:
        bind_postgres_tenant_context(session, organisation_id)
        pending = (
            session.scalar(
                select(func.count(JobExecution.id)).where(
                    JobExecution.organisation_id == organisation_id,
                    JobExecution.status.in_(("pending", "running", "retrying")),
                )
            )
            or 0
        )

    if current >= rpm_limit:
        return QuotaCheckResult(
            allowed=False,
            requests_in_window=current,
            rpm_limit=rpm_limit,
            pending_jobs=pending,
            max_pending_jobs=max_pending_jobs,
            retry_after_seconds=max(1, window_seconds - int(time.time() % window_seconds)),
            reason=f"Organisation rate limit exceeded ({current}/{rpm_limit} req/min).",
        )

    if pending >= max_pending_jobs:
        return QuotaCheckResult(
            allowed=False,
            requests_in_window=current,
            rpm_limit=rpm_limit,
            pending_jobs=pending,
            max_pending_jobs=max_pending_jobs,
            retry_after_seconds=5,
            reason=f"Worker backpressure active ({pending}/{max_pending_jobs} pending jobs).",
        )

    if increment:
        next_count = current + 1
        redis_store.set_cache_entry(
            organisation_id,
            "rl",
            quota_key,
            {"count": next_count},
            ttl_seconds=window_seconds + 5,
        )
        current = next_count

    return QuotaCheckResult(
        allowed=True,
        requests_in_window=current,
        rpm_limit=rpm_limit,
        pending_jobs=pending,
        max_pending_jobs=max_pending_jobs,
        retry_after_seconds=0,
        reason=None,
    )


def compute_backoff_with_jitter_ms(
    attempt: int,
    *,
    base_ms: int = 25,
    max_ms: int = 1000,
    jitter_seed: str = "",
) -> int:
    """Deterministic exponential backoff plus jitter in milliseconds."""
    exp_ms = min(max_ms, base_ms * (2 ** max(0, attempt - 1)))
    digest = hashlib.sha256(f"{jitter_seed}:{attempt}".encode()).digest()
    jitter = int.from_bytes(digest[:2], "little") % max(5, exp_ms // 2 + 1)
    return exp_ms + jitter


def record_acknowledged_job(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    job_id: str,
    task_name: str,
    queue_name: Literal["default", "media", "dlq"] = "default",
    idempotency_key: str,
    ticket_id: uuid.UUID | None = None,
    correlation_id: str | None = None,
    max_attempts: int = 3,
    payload_summary: dict[str, Any] | None = None,
) -> tuple[JobExecution, bool]:
    """Create or idempotently return an acknowledged JobExecution record."""
    bind_postgres_tenant_context(session, organisation_id)
    existing = session.scalar(
        select(JobExecution).where(
            JobExecution.organisation_id == organisation_id,
            JobExecution.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        return existing, False

    row = JobExecution(
        organisation_id=organisation_id,
        job_id=job_id,
        ticket_id=ticket_id,
        correlation_id=correlation_id,
        queue_name=queue_name,
        task_name=task_name,
        idempotency_key=idempotency_key,
        status="pending",
        attempt_count=0,
        max_attempts=max_attempts,
        last_backoff_ms=0,
        failure_reason=None,
        payload_summary_json=payload_summary or {},
        ack_at=datetime.now(UTC),
    )
    session.add(row)
    session.flush()
    return row, True


def run_job_with_retry_and_quarantine[T](
    session: Session,
    *,
    job_row: JobExecution,
    fn: Callable[[int], T],
    base_backoff_ms: int = 10,
    sleep_fn: Callable[[float], None] | None = None,
) -> tuple[bool, T | None]:
    """Execute job with up to max_attempts retries + backoff/jitter; quarantine on exhaustion."""
    total_backoff = 0
    for attempt in range(1, job_row.max_attempts + 1):
        job_row.attempt_count = attempt
        job_row.status = "running"
        if job_row.first_output_at is None:
            job_row.first_output_at = datetime.now(UTC)
        session.flush()

        try:
            result = fn(attempt)
            job_row.status = "completed"
            job_row.failure_reason = None
            job_row.last_backoff_ms = total_backoff
            job_row.completed_at = datetime.now(UTC)
            session.flush()
            return True, result
        except TransientUpstreamError as exc:
            if attempt < job_row.max_attempts:
                backoff_ms = compute_backoff_with_jitter_ms(
                    attempt,
                    base_ms=base_backoff_ms,
                    jitter_seed=job_row.idempotency_key,
                )
                total_backoff += backoff_ms
                job_row.status = "retrying"
                job_row.last_backoff_ms = total_backoff
                job_row.failure_reason = (
                    f"Attempt {attempt} transient error ({exc.code}): {exc.message}"
                )
                session.flush()
                if sleep_fn is not None:
                    sleep_fn(backoff_ms / 1000.0)
            else:
                # Exhausted retries -> quarantine to DLQ with explicit failure reason
                job_row.queue_name = "dlq"
                job_row.status = "failed"
                job_row.last_backoff_ms = total_backoff
                job_row.failure_reason = (
                    f"Quarantined after {attempt} failed attempts ({exc.code}): {exc.message}"
                )
                job_row.completed_at = datetime.now(UTC)
                session.flush()
                return False, None
        except Exception as exc:
            job_row.queue_name = "dlq"
            job_row.status = "failed"
            job_row.failure_reason = f"Non-retryable failure: {type(exc).__name__}: {exc}"
            job_row.completed_at = datetime.now(UTC)
            session.flush()
            return False, None

    return False, None
