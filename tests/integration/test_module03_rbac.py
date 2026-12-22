"""Integration tests for Module 03 RBAC, sales rep ticket isolation, and admin controls."""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from apps.api.config import Settings
from apps.api.main import create_app
from db.base import Base
from db.session import create_db_engine
from fastapi.testclient import TestClient


@contextmanager
def _app_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "rbac.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    app = create_app(
        Settings(model_provider="mock", database_url=db_url),
        db_engine=engine,
        auto_seed=True,
    )
    with TestClient(app) as client:
        yield client


def _login(client: TestClient, email: str, password: str = "enquiryos-dev-pass") -> str:
    res = client.post("/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    assert isinstance(token, str) and token.startswith("eos_")
    return token


def test_unauthenticated_requests_rejected_401(tmp_path: Path) -> None:
    with _app_client(tmp_path) as client:
        assert client.get("/v1/tickets").status_code == 401
        assert client.get("/v1/rates").status_code == 401
        assert client.get("/v1/files").status_code == 401
        assert client.get("/v1/audit-events").status_code == 401
        assert client.get("/v1/admin/users").status_code == 401


def test_sales_rep_isolation_and_admin_explicit_approval_permission(tmp_path: Path) -> None:
    with _app_client(tmp_path) as client:
        # Admin creates a second sales rep and inspects policies
        admin_tok = _login(client, "admin@enquiryos.local")
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        rep2_res = client.post(
            "/v1/admin/users",
            headers=admin_hdr,
            json={
                "email": "rep2@enquiryos.local",
                "full_name": "Omar Hassan",
                "password": "RepTwoPassword!2026",
                "role": "sales_rep",
            },
        )
        assert rep2_res.status_code == 201, rep2_res.text

        # Rep 1 ingests ticket A (assigned to rep 1)
        rep1_tok = _login(client, "rep@enquiryos.local")
        rep1_hdr = {"Authorization": f"Bearer {rep1_tok}"}
        msg_res = client.post(
            "/v1/messages",
            headers=rep1_hdr,
            json={
                "channel": "web_chat",
                "external_id": "buyer-rep1",
                "provider_message_id": "rep1-m1",
                "thread_reference": "thr-rep1",
                "text": (
                    "Quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027"
                ),
            },
        )
        assert msg_res.status_code == 202
        ticket_id = msg_res.json()["ticket_id"]

        # Rep 2 cannot view or edit Rep 1's assigned ticket
        rep2_tok = _login(client, "rep2@enquiryos.local", "RepTwoPassword!2026")
        rep2_hdr = {"Authorization": f"Bearer {rep2_tok}"}
        assert client.get("/v1/tickets", headers=rep2_hdr).json() == []
        assert client.get(f"/v1/tickets/{ticket_id}", headers=rep2_hdr).status_code == 403

        # Rep 1 creates quote draft, but CANNOT approve or view audit logs / admin routes
        detail = client.get(f"/v1/tickets/{ticket_id}", headers=rep1_hdr).json()
        assert "approve_quote" not in detail["permitted_actions"]
        quote = client.post(
            "/v1/quotes",
            headers=rep1_hdr,
            json={"ticket_id": ticket_id, "ticket_revision": detail["revision"]},
        )
        assert quote.status_code == 201
        q_id = quote.json()["id"]

        assert (
            client.post(
                f"/v1/quotes/{q_id}/approve",
                headers=rep1_hdr,
                json={"quote_revision": 1, "decision": "approve"},
            ).status_code
            == 403
        )
        assert client.get("/v1/audit-events", headers=rep1_hdr).status_code == 403
        assert client.get("/v1/admin/users", headers=rep1_hdr).status_code == 403

        # Administrator WITHOUT explicit can_approve_quotes ALSO gets 403 on approve
        assert (
            client.post(
                f"/v1/quotes/{q_id}/approve",
                headers=admin_hdr,
                json={"quote_revision": 1, "decision": "approve"},
            ).status_code
            == 403
        )

        # Grant admin explicit can_approve_quotes permission via admin endpoint
        me_admin = client.get("/v1/auth/me", headers=admin_hdr).json()
        grant = client.patch(
            f"/v1/admin/users/{me_admin['user']['id']}",
            headers=admin_hdr,
            json={"can_approve_quotes": True},
        )
        assert grant.status_code == 200
        assert grant.json()["can_approve_quotes"] is True

        # Now admin with explicitly assigned permission can approve and send
        approved = client.post(
            f"/v1/quotes/{q_id}/approve",
            headers=admin_hdr,
            json={"quote_revision": 1, "decision": "approve"},
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "approved"

        # Policies can be managed by admin cleanly
        pol = client.patch(
            "/v1/admin/policies",
            headers=admin_hdr,
            json={"retention_days": 180, "external_sends_enabled": False},
        )
        assert pol.status_code == 200
        assert pol.json()["retention_days"] == 180
