"""Integration tests for Module 05 LangGraph intent routing, checkpoints & PDF endpoint."""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from apps.api.config import Settings
from apps.api.main import create_app
from db.base import Base
from db.session import create_db_engine
from fastapi.testclient import TestClient


@contextmanager
def _client_env(tmp_path: Path) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "langgraph_int.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    settings = Settings(
        model_provider="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
    )
    with TestClient(create_app(settings, db_engine=engine, auto_seed=True)) as client:
        yield client


def _login(client: TestClient, email: str = "lead@enquiryos.local") -> dict[str, str]:
    res = client.post(
        "/v1/auth/login",
        json={"email": email, "password": "enquiryos-dev-pass"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_langgraph_routes_quote_policy_and_complaints_with_checkpoints(
    tmp_path: Path,
) -> None:
    with _client_env(tmp_path) as client:
        hdr = _login(client, "lead@enquiryos.local")

        # 1) Upload shipping policy so policy_question intent cites RAG
        up = client.post(
            "/v1/documents",
            headers=hdr,
            data={
                "title": "Shipping Rules",
                "document_type": "policy",
                "chunk_strategy": "section",
            },
            files={
                "file": (
                    "rules.txt",
                    (
                        b"# International Shipping\n"
                        b"Orders under 100 pieces qualify for express air shipping."
                    ),
                    "text/plain",
                )
            },
        )
        assert up.status_code == 201

        # Policy question intent -> retrieve_policy node & paused_review
        pol_msg = client.post(
            "/v1/messages",
            headers=hdr,
            json={
                "channel": "web_chat",
                "external_id": "buyer-policy-1",
                "provider_message_id": "pol-m1",
                "thread_reference": "thr-pol-1",
                "text": "Do orders under 100 pieces qualify for international shipping policy?",
            },
        )
        assert pol_msg.status_code == 202
        pol_body = pol_msg.json()
        assert pol_body["intent"] == "policy_question"
        assert pol_body["workflow_run_id"] is not None

        pol_wf = client.get(f"/v1/workflows/{pol_body['workflow_run_id']}", headers=hdr).json()
        assert pol_wf["status"] == "paused_review"
        assert [c["tool_name"] for c in pol_wf["tool_calls"]] == ["search_knowledge"]
        assert len(pol_wf["checkpoints"]) == 2

        # 2) Complaint intent -> escalates to staff queue cleanly
        cmp_msg = client.post(
            "/v1/messages",
            headers=hdr,
            json={
                "channel": "email",
                "external_id": "buyer-cmp-1",
                "provider_message_id": "cmp-m1",
                "thread_reference": "thr-cmp-1",
                "text": "Our last shipment arrived damaged and defective; we need a refund.",
            },
        )
        assert cmp_msg.status_code == 202
        assert cmp_msg.json()["intent"] == "complaint"
        cmp_run_id = cmp_msg.json()["workflow_run_id"]
        cmp_wf = client.get(f"/v1/workflows/{cmp_run_id}", headers=hdr).json()
        assert cmp_wf["current_node"] == "route_complaint"
        assert cmp_wf["status"] == "paused_review"

        # 3) Valid quote request -> calculates quote, saves checkpoints & PDF draft works
        q_msg = client.post(
            "/v1/messages",
            headers=hdr,
            json={
                "channel": "web_chat",
                "external_id": "buyer-qt-1",
                "provider_message_id": "qt-m1",
                "thread_reference": "thr-qt-1",
                "text": (
                    "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027?"
                ),
            },
        )
        assert q_msg.status_code == 202
        q_body = q_msg.json()
        assert q_body["intent"] == "quote_request"
        detail = client.get(f"/v1/tickets/{q_body['ticket_id']}", headers=hdr).json()
        assert len(detail["workflow_runs"]) == 1
        assert detail["workflow_runs"][0]["status"] == "completed"
        assert detail["workflow_runs"][0]["tool_calls"][0]["tool_name"] == "calculate_quote"

        quote_res = client.post(
            "/v1/quotes",
            headers=hdr,
            json={"ticket_id": q_body["ticket_id"], "ticket_revision": detail["revision"]},
        )
        assert quote_res.status_code == 201
        quote = quote_res.json()
        assert quote["pdf_ready"] is True

        pdf_res = client.get(f"/v1/quotes/{quote['id']}/pdf", headers=hdr)
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"].startswith("application/pdf")
        assert pdf_res.content.startswith(b"%PDF-")
