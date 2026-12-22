"""Unit tests for Module 03 password hashing, audit redaction, and scoped worker runner."""

import uuid
from pathlib import Path

import pytest
from apps.api.auth.audit import record_audit_event, redact_value
from apps.api.auth.passwords import hash_password, verify_password
from apps.api.auth.worker import ScopedToolRunner, WorkerContext
from apps.api.enquiries.errors import ForbiddenError
from db.base import Base
from db.models import AuditEvent, Ticket
from db.seed import DEFAULT_ORGANISATION_ID, seed_default_workspace
from db.session import create_db_engine, create_session_factory
from sqlalchemy import select


def test_password_hashing_and_constant_time_verification() -> None:
    hashed = hash_password("SuperSecretPass!2026")
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password("SuperSecretPass!2026", hashed) is True
    assert verify_password("WrongPass", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password("SuperSecretPass!2026", "malformed") is False


def test_audit_redaction_strips_secrets_and_raw_messages() -> None:
    payload = {
        "password": "secret-password",
        "token": "eos_abc123",
        "api_key": "gsk_super_secret",
        "raw_text": "Confidential buyer conversation details",
        "nested": {
            "authorization": "Bearer xyz",
            "goods_subtotal": "2100.00",
        },
        "inline_token": "gsk_leaked_string_value",
    }
    sanitized = redact_value(payload)
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["token"] == "[REDACTED]"
    assert sanitized["api_key"] == "[REDACTED]"
    assert sanitized["raw_text"] == "[REDACTED]"
    assert sanitized["nested"]["authorization"] == "[REDACTED]"
    assert sanitized["nested"]["goods_subtotal"] == "2100.00"
    assert sanitized["inline_token"] == "[REDACTED]"


def test_scoped_worker_enforces_allowlist_and_tenant_bounds(tmp_path: Path) -> None:
    db_file = tmp_path / "worker_test.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)

    with sf() as session:
        seed_default_workspace(session, Path("fixtures/products.csv"))
        ticket = Ticket(
            organisation_id=DEFAULT_ORGANISATION_ID,
            stage="new",
            buyer_timezone="Asia/Dubai",
        )
        session.add(ticket)
        session.commit()

        ctx = WorkerContext(
            organisation_id=DEFAULT_ORGANISATION_ID,
            job_id="job_worker_01",
            ticket_id=ticket.id,
            correlation_id="corr_w01",
        )
        runner = ScopedToolRunner(ctx)

        # Allowed read-only catalog lookup succeeds and writes redacted audit entry
        rows = runner.check_stock_and_rates(
            session,
            target_organisation_id=DEFAULT_ORGANISATION_ID,
            target_ticket_id=ticket.id,
        )
        assert len(rows) == 18

        # Disallowed tools fail immediately at tool execution
        for blocked_tool in ("raw_sql", "approve_quote", "send_quote", "read_secrets", "shell"):
            with pytest.raises(ForbiddenError):
                runner.execute_arbitrary_tool(session, tool_name=blocked_tool)

        # Cross-tenant target fails even with an allowed tool name
        foreign_org = uuid.uuid4()
        with pytest.raises(ForbiddenError):
            runner.check_stock_and_rates(
                session,
                target_organisation_id=foreign_org,
                target_ticket_id=ticket.id,
            )

        record_audit_event(
            session,
            organisation_id=DEFAULT_ORGANISATION_ID,
            actor_user_id=None,
            actor_role="worker",
            actor_type="worker",
            event_type="model.action",
            resource_type="ticket",
            resource_id=str(ticket.id),
            diff_summary={"api_key": "gsk_123", "status": "ok"},
        )
        session.commit()

        events = session.scalars(select(AuditEvent)).all()
        denied = [e for e in events if e.event_type == "model.tool_denied"]
        blocked = [e for e in events if e.event_type == "model.cross_tenant_blocked"]
        assert len(denied) == 5
        assert len(blocked) == 1
        assert all("gsk_123" not in str(e.diff_summary) for e in events)
