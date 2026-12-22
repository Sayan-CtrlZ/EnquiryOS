"""Module 04 End-to-End Acceptance Test (EnquiryOS_PRD.pdf Page 6).

Acceptance requirement:
1. Ask whether orders under 100 pieces qualify for international shipping -> retrieve
   correct policy citation.
2. Update only that shipping policy section and re-index -> confirm citation updates
   to the new version, old policy text disappears from results, and unrelated sections
   retain their existing embeddings untouched.
3. Remove the rule completely -> confirm response explicitly flags "needs review"
   instead of guessing.
"""

import uuid
from pathlib import Path

from apps.api.config import Settings
from apps.api.main import create_app
from db.base import Base
from db.models import DocumentChunk
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient
from sqlalchemy import select


def test_module04_acceptance_incremental_index_citation_and_missing_rule(tmp_path: Path) -> None:
    db_file = tmp_path / "module04_acceptance.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)

    settings = Settings(
        model_provider="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
    )

    policy_v1 = (
        b"# International Shipping Policy\n"
        b"Orders under 100 pieces qualify for international shipping via express air courier.\n\n"
        b"# Sample Lead Times\n"
        b"Pre-production strike-offs dispatch within 5 working days after deposit.\n\n"
        b"# Payment Terms\n"
        b"Quotations are issued in USD excluding ocean freight and import duty.\n"
    )

    # Only the International Shipping Policy section changes in v2
    policy_v2 = (
        b"# International Shipping Policy\n"
        b"Updated 2027 Rule: Orders under 100 pieces qualify for international shipping ONLY via "
        b"consolidated hub forwarding with USD 45 handling.\n\n"
        b"# Sample Lead Times\n"
        b"Pre-production strike-offs dispatch within 5 working days after deposit.\n\n"
        b"# Payment Terms\n"
        b"Quotations are issued in USD excluding ocean freight and import duty.\n"
    )

    # International shipping rule is removed entirely in v3
    policy_v3 = (
        b"# Sample Lead Times\n"
        b"Pre-production strike-offs dispatch within 5 working days after deposit.\n\n"
        b"# Payment Terms\n"
        b"Quotations are issued in USD excluding ocean freight and import duty.\n"
    )

    question = "Do orders under 100 pieces qualify for international shipping?"

    with TestClient(create_app(settings, db_engine=engine, auto_seed=True)) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "rep@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert login.status_code == 200
        hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # Step 1: Upload v1 and query shipping eligibility
        up1 = client.post(
            "/v1/documents",
            headers=hdr,
            data={
                "title": "Company Export Policy",
                "document_type": "policy",
                "chunk_strategy": "section",
            },
            files={"file": ("export_policy_v1.txt", policy_v1, "text/plain")},
        )
        assert up1.status_code == 201, up1.text
        up1_body = up1.json()
        doc_id = up1_body["document_id"]
        assert up1_body["version_number"] == 1
        assert up1_body["chunk_count"] == 3
        assert up1_body["embedded_chunk_count"] == 3

        job1 = client.get(f"/v1/jobs/{up1_body['job_id']}", headers=hdr)
        assert job1.status_code == 200
        assert job1.json()["status"] == "ready"

        res1 = client.post("/v1/search", headers=hdr, json={"query": question, "top_k": 3})
        assert res1.status_code == 200
        b1 = res1.json()
        assert b1["status"] == "answered"
        assert b1["citations"][0]["version_number"] == 1
        assert "express air courier" in b1["citations"][0]["content"]

        # Click-to-view excerpt endpoint resolves exact chunk cleanly
        chunk_id_1 = b1["citations"][0]["chunk_id"]
        excerpt_1 = client.get(
            f"/v1/documents/{doc_id}/chunks/{chunk_id_1}",
            headers=hdr,
        )
        assert excerpt_1.status_code == 200
        assert excerpt_1.json()["section_id"] == "sec-international-shipping-policy"

        # Step 2: Update only International Shipping Policy -> verify incremental reuse
        up2 = client.post(
            "/v1/documents",
            headers=hdr,
            data={
                "title": "Company Export Policy",
                "document_type": "policy",
                "chunk_strategy": "section",
                "document_id": doc_id,
            },
            files={"file": ("export_policy_v2.txt", policy_v2, "text/plain")},
        )
        assert up2.status_code == 201, up2.text
        up2_body = up2.json()
        assert up2_body["version_number"] == 2
        assert up2_body["chunk_count"] == 3
        assert up2_body["embedded_chunk_count"] == 1
        assert up2_body["reused_chunk_count"] == 2
        assert up2_body["retired_chunk_count"] == 3

        # Verify at DB level that unrelated sections kept identical embeddings untouched
        sf = create_session_factory(engine)
        v1_id = uuid.UUID(up1_body["version_id"])
        v2_id = uuid.UUID(up2_body["version_id"])
        with sf() as session:
            v1_chunks = {
                c.section_id: c
                for c in session.scalars(
                    select(DocumentChunk).where(DocumentChunk.version_id == v1_id)
                ).all()
            }
            v2_chunks = {
                c.section_id: c
                for c in session.scalars(
                    select(DocumentChunk).where(DocumentChunk.version_id == v2_id)
                ).all()
            }
            assert all(not c.is_active for c in v1_chunks.values())
            assert all(c.is_active for c in v2_chunks.values())
            assert v2_chunks["sec-international-shipping-policy"].reused_embedding is False
            for unchanged_sec in ("sec-sample-lead-times", "sec-payment-terms"):
                assert v2_chunks[unchanged_sec].reused_embedding is True
                assert v2_chunks[unchanged_sec].reused_from_chunk_id == v1_chunks[unchanged_sec].id
                assert v2_chunks[unchanged_sec].embedding == v1_chunks[unchanged_sec].embedding

        res2 = client.post("/v1/search", headers=hdr, json={"query": question, "top_k": 3})
        assert res2.status_code == 200
        b2 = res2.json()
        assert b2["status"] == "answered"
        assert b2["citations"][0]["version_number"] == 2
        assert "consolidated hub forwarding" in b2["citations"][0]["content"]
        assert all("express air courier" not in c["content"] for c in b2["citations"])

        # Step 3: Remove shipping rule completely -> verify explicit "needs review"
        up3 = client.post(
            "/v1/documents",
            headers=hdr,
            data={
                "title": "Company Export Policy",
                "document_type": "policy",
                "chunk_strategy": "section",
                "document_id": doc_id,
            },
            files={"file": ("export_policy_v3.txt", policy_v3, "text/plain")},
        )
        assert up3.status_code == 201
        assert up3.json()["version_number"] == 3
        assert up3.json()["reused_chunk_count"] == 2
        assert up3.json()["embedded_chunk_count"] == 0

        res3 = client.post("/v1/search", headers=hdr, json={"query": question, "top_k": 3})
        assert res3.status_code == 200
        b3 = res3.json()
        assert b3["status"] == "needs_review"
        assert b3["needs_review_reason"] == "missing_evidence"
        assert "needs human review" in b3["answer"].lower()
