"""Module 03 End-to-End Acceptance Tests (EnquiryOS_PRD.pdf Page 5)."""

import hashlib
import uuid
from decimal import Decimal
from pathlib import Path

from apps.api.auth.passwords import hash_password
from apps.api.config import Settings
from apps.api.main import create_app
from db.base import Base
from db.models import (
    InventorySnapshot,
    Membership,
    Organisation,
    Product,
    RateVersion,
    User,
    Variant,
    WorkspaceFile,
)
from db.seed import DEFAULT_APPROVER_ID, DEFAULT_ORGANISATION_ID, seed_default_workspace
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient


def _seed_two_suppliers(db_url: str) -> dict[str, str]:
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)

    with sf() as session:
        seed_default_workspace(session, Path("fixtures/products.csv"))

        # Supplier B sells the exact same SKU-TEE-BLK-220 (M & L) at 9.75 USD instead of 4.20 USD
        org_b_id = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
        org_b = Organisation(
            id=org_b_id,
            slug="supplier-b-apparel",
            name="Supplier B Apparel",
            default_timezone="Asia/Dubai",
        )
        session.add(org_b)
        session.flush()

        user_b_id = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-000000000002")
        user_b = User(
            id=user_b_id,
            organisation_id=org_b_id,
            email="lead@supplier-b.local",
            full_name="Supplier B Lead",
            role="approver",
            password_hash=hash_password("SupplierB-Secret!"),
            session_version=1,
            is_active=True,
        )
        session.add(user_b)
        session.flush()
        session.add(
            Membership(
                user_id=user_b_id,
                organisation_id=org_b_id,
                role="approver",
                can_approve_quotes=True,
                is_active=True,
            )
        )

        prod_b = Product(
            organisation_id=org_b_id,
            sku="SKU-TEE-BLK-220",
            product_name="Black Cotton T-Shirt",
            colour="black",
            material="cotton",
            gsm=220,
        )
        session.add(prod_b)
        session.flush()

        from datetime import UTC, datetime

        now = datetime.now(UTC)
        rate_b_id: str | None = None
        for size in ("M", "L"):
            var = Variant(organisation_id=org_b_id, product_id=prod_b.id, size=size)
            session.add(var)
            session.flush()
            session.add(
                InventorySnapshot(
                    organisation_id=org_b_id,
                    variant_id=var.id,
                    available_units=900,
                    warehouse="Supplier-B Hub",
                    checked_at=now,
                )
            )
            rate = RateVersion(
                organisation_id=org_b_id,
                variant_id=var.id,
                min_qty=1,
                max_qty=None,
                unit_rate=Decimal("9.7500"),
                currency="USD",
                rate_version="SUPPLIER-B-V1",
                is_approved=True,
            )
            session.add(rate)
            session.flush()
            if rate_b_id is None:
                rate_b_id = str(rate.id)

        secret_b_body = "CONFIDENTIAL SUPPLIER B PRICING & MARGINS: 9.75 USD PER TEE"
        file_b = WorkspaceFile(
            organisation_id=org_b_id,
            ticket_id=None,
            uploaded_by=user_b_id,
            filename="supplier-b-private-costing.txt",
            content_type="text/plain",
            byte_size=len(secret_b_body.encode("utf-8")),
            sha256=hashlib.sha256(secret_b_body.encode("utf-8")).hexdigest(),
            storage_key=f"org/{org_b_id}/supplier-b-private-costing.txt",
            inline_content=secret_b_body,
        )
        session.add(file_b)
        session.commit()
        assert rate_b_id is not None
        return {
            "org_b_id": str(org_b_id),
            "rate_b_id": rate_b_id,
            "file_b_id": str(file_b.id),
        }


def test_module03_acceptance_isolation_revocation_and_audit(tmp_path: Path) -> None:
    db_file = tmp_path / "module03_acceptance.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    b_ids = _seed_two_suppliers(db_url)

    app = create_app(
        Settings(model_provider="mock", database_url=db_url),
        db_engine=create_db_engine(db_url),
        auto_seed=False,
    )

    with TestClient(app) as client:
        # Step 1: Log in as Supplier B, create a ticket, private file, and quote draft (9.75 * 500)
        login_b = client.post(
            "/v1/auth/login",
            json={"email": "lead@supplier-b.local", "password": "SupplierB-Secret!"},
        )
        assert login_b.status_code == 200
        hdr_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}

        b_msg = client.post(
            "/v1/messages",
            headers=hdr_b,
            json={
                "channel": "web_chat",
                "external_id": "buyer-of-b",
                "provider_message_id": "sup-b-msg-1",
                "thread_reference": "sup-b-thr-1",
                "text": (
                    "Need 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027"
                ),
            },
        )
        assert b_msg.status_code == 202
        b_ticket_id = b_msg.json()["ticket_id"]

        b_detail = client.get(f"/v1/tickets/{b_ticket_id}", headers=hdr_b).json()
        b_quote_res = client.post(
            "/v1/quotes",
            headers=hdr_b,
            json={"ticket_id": b_ticket_id, "ticket_revision": b_detail["revision"]},
        )
        assert b_quote_res.status_code == 201
        assert b_quote_res.json()["goods_subtotal"] == "4875.00"
        b_quote_id = b_quote_res.json()["id"]

        # Step 2 (Acceptance 1): Log in as Supplier A and attempt all cross-tenant reads/writes
        login_a = client.post(
            "/v1/auth/login",
            json={"email": "lead@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert login_a.status_code == 200
        assert login_a.json()["organisation"]["id"] == str(DEFAULT_ORGANISATION_ID)
        hdr_a = {"Authorization": f"Bearer {login_a.json()['access_token']}"}

        open_b_ticket = client.get(f"/v1/tickets/{b_ticket_id}", headers=hdr_a)
        assert open_b_ticket.status_code == 404
        assert "Supplier B" not in open_b_ticket.text

        dl_b_file = client.get(f"/v1/files/{b_ids['file_b_id']}/download", headers=hdr_a)
        assert dl_b_file.status_code == 404
        assert "CONFIDENTIAL SUPPLIER B" not in dl_b_file.text

        list_a_rates = client.get("/v1/rates", headers=hdr_a)
        assert list_a_rates.status_code == 200
        assert all(r["rate_version"] != "SUPPLIER-B-V1" for r in list_a_rates.json())
        assert all(Decimal(r["unit_rate"]) != Decimal("9.7500") for r in list_a_rates.json())

        get_b_rate = client.get(f"/v1/rates/{b_ids['rate_b_id']}", headers=hdr_a)
        assert get_b_rate.status_code == 404
        assert "9.75" not in get_b_rate.text

        approve_b_quote = client.post(
            f"/v1/quotes/{b_quote_id}/approve",
            headers=hdr_a,
            json={"quote_revision": 1, "decision": "approve"},
        )
        assert approve_b_quote.status_code == 404
        assert "Supplier B" not in approve_b_quote.text

        # Supplier A also prepares its own ticket & quote draft for Acceptance 2 & 3
        a_msg = client.post(
            "/v1/messages",
            headers=hdr_a,
            json={
                "channel": "web_chat",
                "external_id": "buyer-of-a",
                "provider_message_id": "sup-a-msg-1",
                "thread_reference": "sup-a-thr-1",
                "text": (
                    "Need 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027"
                ),
            },
        )
        a_ticket_id = a_msg.json()["ticket_id"]
        a_detail = client.get(f"/v1/tickets/{a_ticket_id}", headers=hdr_a).json()
        a_quote_res = client.post(
            "/v1/quotes",
            headers=hdr_a,
            json={"ticket_id": a_ticket_id, "ticket_revision": a_detail["revision"]},
        )
        assert a_quote_res.status_code == 201
        assert a_quote_res.json()["goods_subtotal"] == "2100.00"
        a_quote_id = a_quote_res.json()["id"]

        # Step 3 (Acceptance 2): Admin disables Approver mid-session while draft is open
        login_admin = client.post(
            "/v1/auth/login",
            json={"email": "admin@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert login_admin.status_code == 200
        hdr_admin = {"Authorization": f"Bearer {login_admin.json()['access_token']}"}

        revoke_res = client.patch(
            f"/v1/admin/users/{DEFAULT_APPROVER_ID}",
            headers=hdr_admin,
            json={"is_active": False},
        )
        assert revoke_res.status_code == 200
        assert revoke_res.json()["is_active"] is False

        # Approver's very next restricted action with the live token MUST fail immediately (401)
        revoked_approve = client.post(
            f"/v1/quotes/{a_quote_id}/approve",
            headers=hdr_a,
            json={"quote_revision": 1, "decision": "approve"},
        )
        assert revoked_approve.status_code == 401
        assert client.get("/v1/auth/me", headers=hdr_a).status_code == 401

        # Re-enable approver, log back in, and approve quote for Audit Reconstruction check
        reenable = client.patch(
            f"/v1/admin/users/{DEFAULT_APPROVER_ID}",
            headers=hdr_admin,
            json={"is_active": True},
        )
        assert reenable.status_code == 200
        relogin_a = client.post(
            "/v1/auth/login",
            json={"email": "lead@enquiryos.local", "password": "enquiryos-dev-pass"},
        )
        assert relogin_a.status_code == 200
        hdr_a2 = {"Authorization": f"Bearer {relogin_a.json()['access_token']}"}

        approved = client.post(
            f"/v1/quotes/{a_quote_id}/approve",
            headers=hdr_a2,
            json={"quote_revision": 1, "decision": "approve"},
        )
        assert approved.status_code == 200

        # Step 4 (Acceptance 3): Audit reconstruction without credentials or raw conversation
        audit_res = client.get("/v1/audit-events", headers=hdr_admin)
        assert audit_res.status_code == 200
        events = audit_res.json()
        event_types = {e["event_type"] for e in events}
        assert "quote.created" in event_types
        assert "quote.approved" in event_types
        assert "access.user_updated" in event_types

        approval_events = [e for e in events if e["event_type"] == "quote.approved"]
        assert len(approval_events) == 1
        ev = approval_events[0]
        assert ev["actor_user_id"] == str(DEFAULT_APPROVER_ID)
        assert ev["actor_role"] == "approver"
        assert ev["ticket_id"] == a_ticket_id
        assert ev["resource_id"] == a_quote_id
        assert ev["diff_summary"]["goods_subtotal"] == "2100.00"
        assert ev["diff_summary"]["quote_revision"] == 1

        serialized = audit_res.text
        assert "enquiryos-dev-pass" not in serialized
        assert "pbkdf2_sha256" not in serialized
        assert "Need 500 black cotton T-shirts" not in serialized
        assert login_a.json()["access_token"] not in serialized
