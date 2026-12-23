"""Integration tests for Module 12 RBAC, isolation, verifiable deletion & restore."""

from __future__ import annotations

import uuid
from pathlib import Path

from apps.api.auth.passwords import hash_password
from apps.api.config import PROJECT_ROOT, Settings
from apps.api.main import create_app
from db.base import Base
from db.models import (
    Customer,
    Document,
    DocumentChunk,
    Membership,
    Organisation,
    RagAnswerCache,
    Ticket,
    User,
)
from db.seed import DEFAULT_ORGANISATION_ID, seed_default_workspace
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_module12_rbac_cross_tenant_isolation_and_verifiable_erasure(tmp_path: Path) -> None:
    db_file = tmp_path / "module12_integration.db"
    storage_dir = tmp_path / "storage"
    settings = Settings(
        app_env="test",
        database_url=f"sqlite+pysqlite:///{db_file.as_posix()}",
        model_provider="mock",
        rag_backend="deterministic",
        local_storage_dir=storage_dir,
        products_csv_path=PROJECT_ROOT / "fixtures" / "products.csv",
    )
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)
    with sf() as session:
        seed_default_workspace(session, settings.products_csv_path, dev_password="dev-password-123")
        other_org_id = uuid.uuid4()
        other_user_id = uuid.uuid4()
        session.add(Organisation(id=other_org_id, slug="other-org-12", name="Other 12"))
        session.add(
            User(
                id=other_user_id,
                organisation_id=other_org_id,
                email="admin@other12.local",
                full_name="Other 12 Admin",
                role="admin",
                password_hash=hash_password("dev-password-123"),
                session_version=1,
                is_active=True,
            )
        )
        session.flush()
        session.add(
            Membership(
                user_id=other_user_id,
                organisation_id=other_org_id,
                role="admin",
                can_approve_quotes=True,
                is_active=True,
            )
        )
        session.commit()

    app = create_app(settings=settings, db_engine=engine, auto_seed=False)
    with TestClient(app) as client:
        assert client.get("/v1/pilot/controls").status_code == 401
        assert client.get("/v1/pilot/readiness").status_code == 401

        hdr_admin = _login(client, "admin@enquiryos.local", "dev-password-123")
        hdr_rep = _login(client, "rep@enquiryos.local", "dev-password-123")
        hdr_approver = _login(client, "lead@enquiryos.local", "dev-password-123")
        hdr_other = _login(client, "admin@other12.local", "dev-password-123")

        # 1) Sales rep blocked from admin/approver pilot governance routes (403)
        assert client.get("/v1/pilot/controls", headers=hdr_rep).status_code == 403
        assert (
            client.post(
                "/v1/pilot/kill-switch", headers=hdr_rep, json={"reason": "test"}
            ).status_code
            == 403
        )
        assert client.post("/v1/pilot/backup-restore-rehearsal", headers=hdr_rep).status_code == 403
        # Approver blocked from admin-only erase & kill-switch
        assert (
            client.post(
                "/v1/pilot/kill-switch", headers=hdr_approver, json={"reason": "approver try"}
            ).status_code
            == 403
        )

        # 2) Ingest a document + search (populates RagAnswerCache, S3 object, chunks) & test erase
        up = client.post(
            "/v1/documents",
            headers=hdr_admin,
            files={"file": ("pilot_terms.txt", b"Standard air cargo tolerance 5%.", "text/plain")},
            data={
                "title": "Pilot Deletable Policy",
                "document_type": "policy",
                "access_scope": "all_staff",
                "chunk_strategy": "section",
            },
        )
        assert up.status_code == 201, up.text
        doc_id = up.json()["document_id"]
        srch = client.post(
            "/v1/search",
            headers=hdr_admin,
            json={"query": "Standard air cargo tolerance", "top_k": 3},
        )
        assert srch.status_code == 200

        # Cross-tenant erase attempt must 404
        assert (
            client.post(
                "/v1/pilot/erase",
                headers=hdr_other,
                json={"target_type": "document", "target_id": doc_id, "confirm": True},
            ).status_code
            == 404
        )

        # Admin erases document across DB rows, private files, chunks & caches
        erase_doc = client.post(
            "/v1/pilot/erase",
            headers=hdr_admin,
            json={"target_type": "document", "target_id": doc_id, "confirm": True},
        )
        assert erase_doc.status_code == 200, erase_doc.text
        ed = erase_doc.json()
        assert ed["verified_absent"] is True
        assert ed["storage_objects_deleted"] >= 1
        assert ed["embedding_chunks_deleted"] >= 1
        assert ed["db_rows_deleted"] >= 2

        with sf() as check_sess:
            assert check_sess.get(Document, uuid.UUID(doc_id)) is None
            assert (
                check_sess.query(DocumentChunk)
                .filter(DocumentChunk.document_id == uuid.UUID(doc_id))
                .count()
                == 0
            )
            assert (
                check_sess.query(RagAnswerCache)
                .filter(RagAnswerCache.organisation_id == DEFAULT_ORGANISATION_ID)
                .count()
                == 0
            )

        # 3) Customer + ticket + attachment erasure verification
        msg_res = client.post(
            "/v1/messages",
            headers=hdr_rep,
            json={
                "channel": "web_chat",
                "external_id": "gdpr-cust-01",
                "sender_name": "Erasable Buyer",
                "provider_message_id": "gdpr-msg-01",
                "text": "Need 200 black cotton t-shirts 220gsm size M",
                "buyer_timezone": "Asia/Dubai",
            },
        )
        assert msg_res.status_code == 202, msg_res.text
        ticket_id = msg_res.json()["ticket_id"]
        att = client.post(
            "/v1/attachments",
            headers=hdr_rep,
            files={"file": ("sample.jpg", b"\xff\xd8\xff\xe0demo", "image/jpeg")},
        )
        assert att.status_code == 201, att.text
        att_id = att.json()["id"]
        attach_msg = client.post(
            "/v1/messages",
            headers=hdr_rep,
            json={
                "channel": "web_chat",
                "external_id": "gdpr-cust-01",
                "sender_name": "Erasable Buyer",
                "provider_message_id": "gdpr-msg-02",
                "text": "Uploaded sample image too.",
                "file_ids": [att_id],
            },
        )
        assert attach_msg.status_code == 202, attach_msg.text
        t_detail = client.get(f"/v1/tickets/{ticket_id}", headers=hdr_rep).json()
        customer_id = t_detail["customer_id"]

        erase_cust = client.post(
            "/v1/pilot/erase",
            headers=hdr_admin,
            json={"target_type": "customer", "target_id": customer_id, "confirm": True},
        )
        assert erase_cust.status_code == 200, erase_cust.text
        ec = erase_cust.json()
        assert ec["verified_absent"] is True
        assert ec["storage_objects_deleted"] >= 1
        assert ec["db_rows_deleted"] >= 2
        with sf() as check_sess:
            assert check_sess.get(Customer, uuid.UUID(customer_id)) is None
            assert check_sess.get(Ticket, uuid.UUID(ticket_id)) is None
