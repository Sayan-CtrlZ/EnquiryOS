"""Integration tests for Module 07 overview filters, unmerge, CSV import, opt-out & RBAC."""

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from apps.api.auth.passwords import hash_password
from apps.api.config import Settings
from apps.api.main import create_app
from db.base import Base
from db.models import Membership, Organisation, Ticket, User
from db.session import create_db_engine, create_session_factory
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker


@contextmanager
def _workspace_client(
    tmp_path: Path,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    db_file = tmp_path / "m7_int.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    Base.metadata.create_all(engine)
    settings = Settings(
        model_provider="mock",
        database_url=db_url,
        local_storage_dir=tmp_path / "storage",
    )
    with TestClient(create_app(settings, db_engine=engine, auto_seed=True)) as client:
        yield client, create_session_factory(engine)


def test_overview_filters_unmerge_csv_import_and_policy_config(tmp_path: Path) -> None:
    with _workspace_client(tmp_path) as (client, sf):
        rep_tok = client.post(
            "/v1/auth/login",
            json={"email": "rep@enquiryos.local", "password": "enquiryos-dev-pass"},
        ).json()["access_token"]
        adm_tok = client.post(
            "/v1/auth/login",
            json={"email": "admin@enquiryos.local", "password": "enquiryos-dev-pass"},
        ).json()["access_token"]
        hdr_rep = {"Authorization": f"Bearer {rep_tok}"}
        hdr_adm = {"Authorization": f"Bearer {adm_tok}"}

        # Create 2 cross-channel tickets for the same request -> merge then undo mistaken merge
        m1 = client.post(
            "/v1/messages",
            headers=hdr_rep,
            json={
                "channel": "voice",
                "external_id": "+971500007777",
                "sender_name": "Zainab Textiles",
                "provider_message_id": "m7-v-1",
                "thread_reference": "m7-vthr-1",
                "text": (
                    "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027?"
                ),
            },
        )
        assert m1.status_code == 202
        t1 = m1.json()["ticket_id"]

        m2 = client.post(
            "/v1/messages",
            headers=hdr_rep,
            json={
                "channel": "email",
                "external_id": "zainab@buyer.example",
                "sender_name": "Zainab Textiles",
                "provider_message_id": "m7-e-1",
                "thread_reference": "m7-ethr-1",
                "text": (
                    "Can you quote 500 black cotton T-shirts, 220 GSM, 200 M, 300 L, "
                    "plain, delivered to Dubai before 15 January 2027?"
                ),
            },
        )
        assert m2.status_code == 202
        t2 = m2.json()["ticket_id"]
        assert m2.json()["suggested_match_ticket_id"] == t1

        d2 = client.get(f"/v1/tickets/{t2}", headers=hdr_rep).json()
        merged = client.patch(
            f"/v1/tickets/{t2}",
            headers=hdr_rep,
            json={"expected_revision": d2["revision"], "merge_action": "confirm"},
        )
        assert merged.status_code == 200
        assert merged.json()["id"] == t1
        assert len(merged.json()["messages"]) == 2
        assert len(merged.json()["merged_sources"]) == 1

        # Undo mistaken merge -> restores t2 cleanly with its original message
        unmerged = client.post(
            f"/v1/tickets/{t1}/unmerge",
            headers=hdr_rep,
            json={"source_ticket_id": t2, "reason": "Separate buyer division"},
        )
        assert unmerged.status_code == 200
        assert unmerged.json()["id"] == t2
        assert len(unmerged.json()["messages"]) == 1
        assert client.get(f"/v1/tickets/{t1}", headers=hdr_rep).json()["merged_sources"] == []

        # Customer detail route returns linked enquiries cleanly
        cust_id = client.get(f"/v1/tickets/{t1}", headers=hdr_rep).json()["customer_id"]
        cust = client.get(f"/v1/customers/{cust_id}", headers=hdr_rep)
        assert cust.status_code == 200
        assert len(cust.json()["enquiries"]) >= 1

        # Overview counts & filters
        ov = client.get("/v1/dashboard/overview?channel=voice", headers=hdr_rep)
        assert ov.status_code == 200
        assert all(row["channel"] == "voice" for row in ov.json()["items"])

        # CSV Catalog preview + commit
        bad_csv = (
            "sku,product_name,colour,material,gsm,size,available_units,unit_rate,currency,"
            "rate_version\nBAD-1,Tee,Black,Cotton,0,M,10,0,USD,v1\n"
        )
        bad_prev = client.post(
            "/v1/admin/products/import/preview",
            headers=hdr_adm,
            json={"csv_content": bad_csv},
        )
        assert bad_prev.status_code == 200
        assert bad_prev.json()["can_commit"] is False
        assert (
            client.post(
                "/v1/admin/products/import/commit",
                headers=hdr_adm,
                json={"csv_content": bad_csv},
            ).status_code
            == 422
        )

        good_csv = (
            "sku,product_name,colour,material,gsm,size,available_units,unit_rate,currency,"
            "rate_version,min_qty,max_qty,warehouse\n"
            "HDY-GRY-320,Fleece Hoodie,Heather Grey,Cotton Fleece,320,M,400,12.50,USD,"
            "v2027-m7,1,499,Dubai-WH2\n"
        )
        good_commit = client.post(
            "/v1/admin/products/import/commit",
            headers=hdr_adm,
            json={"csv_content": good_csv},
        )
        assert good_commit.status_code == 201
        cat = client.get("/v1/catalog/overview", headers=hdr_rep).json()
        assert any(p["sku"] == "HDY-GRY-320" for p in cat["products"])

        # Configure required fields & reminder calendar rules
        pol = client.patch(
            "/v1/admin/policies",
            headers=hdr_adm,
            json={
                "required_fields": ["product", "colour", "material", "gsm", "quantities_by_size"],
                "reminder_delay_business_days": 3,
                "working_days": [6, 0, 1, 2, 3],
            },
        )
        assert pol.status_code == 200
        assert pol.json()["reminder_delay_business_days"] == 3
        assert pol.json()["auto_send_reminders"] is False

        # Buyer opt-out auto-cancels reminder & blocks re-scheduling
        rem = client.post(f"/v1/tickets/{t1}/reminders", headers=hdr_rep, json={})
        assert rem.status_code == 201
        opt_reply = client.post(
            "/v1/messages",
            headers=hdr_rep,
            json={
                "channel": "voice",
                "external_id": "+971500007777",
                "provider_message_id": "m7-optout-1",
                "thread_reference": "m7-vthr-1",
                "text": "Please opt out of reminders going forward.",
            },
        )
        assert opt_reply.status_code == 202
        rems = client.get(f"/v1/tickets/{t1}/reminders", headers=hdr_rep).json()
        assert rems[0]["status"] == "cancelled"
        assert rems[0]["buyer_opted_out"] is True
        assert (
            client.post(f"/v1/tickets/{t1}/reminders", headers=hdr_rep, json={}).status_code == 422
        )

        # Cross-tenant check for Org B on customers
        with sf() as s:
            org_b = Organisation(slug="org-b-m7", name="Tenant B M7", default_timezone="UTC")
            s.add(org_b)
            s.flush()
            ub = User(
                id=uuid.uuid4(),
                organisation_id=org_b.id,
                email="rep_b@m7.local",
                full_name="Rep B",
                role="admin",
                password_hash=hash_password("pass-b-123"),
            )
            s.add(ub)
            s.flush()
            s.add(
                Membership(
                    user_id=ub.id,
                    organisation_id=org_b.id,
                    role="admin",
                    can_approve_quotes=True,
                    is_active=True,
                )
            )
            s.commit()

        tok_b = client.post(
            "/v1/auth/login",
            json={"email": "rep_b@m7.local", "password": "pass-b-123"},
        ).json()["access_token"]
        assert (
            client.get(
                f"/v1/customers/{cust_id}",
                headers={"Authorization": f"Bearer {tok_b}"},
            ).status_code
            == 404
        )
        # Ensure past due_date ticket marks overdue properly
        with sf() as s:
            t_row = s.get(Ticket, uuid.UUID(t1))
            assert t_row is not None
            t_row.due_date = (datetime.now(UTC) - timedelta(days=5)).date()
            s.commit()
        ov_overdue = client.get("/v1/dashboard/overview?bucket=overdue", headers=hdr_rep).json()
        assert any(row["id"] == t1 for row in ov_overdue["items"])
