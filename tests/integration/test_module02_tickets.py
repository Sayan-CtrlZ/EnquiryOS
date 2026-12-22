"""Integration tests for Module 02 persistence, thread matching, locking, and lifecycle."""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from apps.api.config import Settings, get_settings
from apps.api.main import create_app
from db.base import Base
from db.session import create_db_engine
from fastapi.testclient import TestClient


@contextmanager
def _make_persistent_app(tmp_path: Path) -> Generator[TestClient, None, None]:
    db_path = tmp_path / "module02_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    app = create_app(
        Settings(model_provider="mock", database_url=db_url),
        db_engine=engine,
        auto_seed=True,
    )
    with TestClient(app) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "lead@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert login.status_code == 200
        yield client


def test_cross_channel_match_suggests_without_auto_merging(tmp_path: Path) -> None:
    with _make_persistent_app(tmp_path) as client:
        res1 = client.post(
            "/v1/messages",
            json={
                "channel": "web_chat",
                "external_id": "buyer-rashid-web",
                "provider_message_id": "web-101",
                "thread_reference": "thread-web-1",
                "sender_name": "Rashid Khan",
                "text": "Quote 500 black cotton T-shirts, 220 GSM, to Dubai before 15 January 2027",
            },
        )
        assert res1.status_code == 202
        ticket1_id = res1.json()["ticket_id"]

        res2 = client.post(
            "/v1/messages",
            json={
                "channel": "email",
                "external_id": "rashid@buyer.example",
                "provider_message_id": "eml-202",
                "thread_reference": "thread-email-2",
                "sender_name": "Rashid Khan",
                "text": (
                    "Need 200 white cotton T-shirts, 180 GSM, "
                    "to Sharjah before 28 January 2027"
                ),
            },
        )
        assert res2.status_code == 202
        body2 = res2.json()
        assert body2["ticket_id"] != ticket1_id
        assert body2["suggested_match_ticket_id"] == ticket1_id

        tickets = client.get("/v1/tickets").json()
        assert len(tickets) == 2

        detail2 = client.get(f"/v1/tickets/{body2['ticket_id']}").json()
        merged = client.patch(
            f"/v1/tickets/{body2['ticket_id']}",
            json={
                "expected_revision": detail2["revision"],
                "merge_action": "confirm",
            },
        )
        assert merged.status_code == 200
        merged_body = merged.json()
        assert merged_body["id"] == ticket1_id
        assert len(merged_body["messages"]) == 2


def test_optimistic_locking_409_and_invalid_lifecycle_422(tmp_path: Path) -> None:
    with _make_persistent_app(tmp_path) as client:
        ingest = client.post(
            "/v1/messages",
            json={
                "channel": "web_chat",
                "external_id": "buyer-lock",
                "provider_message_id": "lock-1",
                "thread_reference": "thr-lock",
                "text": "Quote 500 black cotton T-shirts, 220 GSM, to Dubai",
            },
        )
        ticket_id = ingest.json()["ticket_id"]
        detail = client.get(f"/v1/tickets/{ticket_id}").json()
        rev = detail["revision"]

        invalid_transition = client.patch(
            f"/v1/tickets/{ticket_id}",
            json={"expected_revision": rev, "stage": "sent"},
        )
        assert invalid_transition.status_code == 422

        close_missing_reason = client.patch(
            f"/v1/tickets/{ticket_id}",
            json={"expected_revision": rev, "stage": "closed"},
        )
        assert close_missing_reason.status_code == 422

        valid_edit = client.patch(
            f"/v1/tickets/{ticket_id}",
            json={
                "expected_revision": rev,
                "fields": {**detail["fields"], "printing_choice": "plain"},
                "correction_reason": "Confirmed plain via call",
            },
        )
        assert valid_edit.status_code == 200
        assert valid_edit.json()["revision"] == rev + 1

        stale_patch = client.patch(
            f"/v1/tickets/{ticket_id}",
            json={
                "expected_revision": rev,
                "fields": {**detail["fields"], "destination": "Abu Dhabi"},
            },
        )
        assert stale_patch.status_code == 409
        assert stale_patch.json()["error"]["code"] == "STALE_REVISION"


def test_closed_ticket_reply_triggers_reopen_prompt_and_ambiguous_edit(
    tmp_path: Path,
) -> None:
    with _make_persistent_app(tmp_path) as client:
        res1 = client.post(
            "/v1/messages",
            json={
                "channel": "web_chat",
                "external_id": "buyer-close",
                "provider_message_id": "cls-1",
                "thread_reference": "thr-cls",
                "text": (
                    "Quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, to Dubai before 15 January 2027"
                ),
            },
        )
        ticket_id = res1.json()["ticket_id"]

        ambig = client.post(
            "/v1/messages",
            json={
                "channel": "web_chat",
                "external_id": "buyer-close",
                "provider_message_id": "cls-2",
                "thread_reference": "thr-cls",
                "text": "Actually maybe 550 or 600 units?",
            },
        )
        assert ambig.status_code == 202
        after_ambig = client.get(f"/v1/tickets/{ticket_id}").json()
        assert after_ambig["fields"]["requested_total_units"] == 500
        assert after_ambig["stage"] == "clarifying"
        assert any(
            fh["confirmation_status"] == "ambiguous" for fh in after_ambig["field_history"]
        )

        closed = client.patch(
            f"/v1/tickets/{ticket_id}",
            json={
                "expected_revision": after_ambig["revision"],
                "stage": "closed",
                "closed_outcome": "withdrawn",
                "closed_reason": "Buyer paused project",
            },
        )
        assert closed.status_code == 200
        assert closed.json()["stage"] == "closed"

        reply_on_closed = client.post(
            "/v1/messages",
            json={
                "channel": "web_chat",
                "external_id": "buyer-close",
                "provider_message_id": "cls-3",
                "thread_reference": "thr-cls",
                "text": "We are ready again, please proceed with 500 units",
            },
        )
        assert reply_on_closed.status_code == 202
        assert reply_on_closed.json()["reopen_prompt_pending"] is True
        assert reply_on_closed.json()["stage"] == "closed"

        closed_detail = client.get(f"/v1/tickets/{ticket_id}").json()
        reopened = client.patch(
            f"/v1/tickets/{ticket_id}",
            json={
                "expected_revision": closed_detail["revision"],
                "reopen_action": "reopen",
            },
        )
        assert reopened.status_code == 200
        assert reopened.json()["stage"] != "closed"
        assert reopened.json()["reopen_prompt_pending"] is False


def test_alembic_migrations_upgrade_and_downgrade_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "alembic_smoke.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()
    try:
        cfg = Config("alembic.ini")
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "base")
        command.upgrade(cfg, "head")
    finally:
        get_settings.cache_clear()
