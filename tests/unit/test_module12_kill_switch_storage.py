"""Unit tests for Module 12 kill-switch outbox gate, storage deletion & cache purge."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from apps.api.config import Settings
from apps.api.integrations.outbox import OutboxService
from apps.api.knowledge.storage import PrivateObjectStore
from apps.api.memory.redis_store import RedisMemoryStore
from db.base import Base
from db.models import Organisation, PilotControl
from db.session import create_db_engine, create_session_factory
from pydantic_settings import SettingsConfigDict


def test_private_object_delete_enforces_tenant_prefix(tmp_path: Path) -> None:
    store = PrivateObjectStore(tmp_path / "storage", "enquiryos-private")
    org_a = uuid.uuid4()
    org_b = uuid.uuid4()
    att_id = uuid.uuid4()

    key_a = store.save_attachment_bytes(
        organisation_id=org_a,
        attachment_id=att_id,
        filename="voice_note.wav",
        raw_bytes=b"RIFFdemo",
    )
    assert store.read_tenant_object(organisation_id=org_a, storage_key=key_a) == b"RIFFdemo"

    # Cross-tenant delete MUST fail and keep object intact
    assert store.delete_tenant_object(organisation_id=org_b, storage_key=key_a) is False
    assert store.read_tenant_object(organisation_id=org_a, storage_key=key_a) == b"RIFFdemo"

    # Same-tenant delete removes object cleanly
    assert store.delete_tenant_object(organisation_id=org_a, storage_key=key_a) is True
    assert store.read_tenant_object(organisation_id=org_a, storage_key=key_a) is None


def test_redis_namespace_purge_is_tenant_scoped() -> None:
    store = RedisMemoryStore("")
    org_a = uuid.uuid4()
    org_b = uuid.uuid4()

    store.set_cache_entry(org_a, "emb_vec", "k1", {"vec": [1.0]})
    store.set_cache_entry(org_a, "rl", "quota:1", {"count": 2})
    store.set_cache_entry(org_b, "emb_vec", "k1", {"vec": [2.0]})

    purged = store.invalidate_namespace(org_a, "emb_vec")
    assert purged == 1
    assert store.get_cache_entry(org_a, "emb_vec", "k1") is None
    assert store.get_cache_entry(org_a, "rl", "quota:1") == {"count": 2}
    assert store.get_cache_entry(org_b, "emb_vec", "k1") == {"vec": [2.0]}


def test_pilot_kill_switch_overrides_env_external_sends(tmp_path: Path) -> None:
    db_file = tmp_path / "kill_switch_unit.db"
    settings = Settings(
        app_env="test",
        database_url=f"sqlite+pysqlite:///{db_file.as_posix()}",
        enable_external_sends=True,
        gmail_client_id="cid",
        gmail_client_secret="csec",
        gmail_refresh_token="rtok",
    )
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)
    outbox_svc = OutboxService(settings)

    org_id = uuid.uuid4()
    with sf() as session:
        org = Organisation(
            id=org_id,
            slug="pilot-unit",
            name="Pilot Unit Org",
            external_sends_enabled=True,
        )
        session.add(org)
        ctrl = PilotControl(
            organisation_id=org_id,
            rollout_stage="limited_approved_sends",
            kill_switch_active=False,
        )
        session.add(ctrl)
        session.commit()

        ready, _ = outbox_svc._is_channel_live_ready(org, "email", session=session)
        assert ready is True

        # Engaging kill switch immediately blocks external send even with env override
        ctrl.kill_switch_active = True
        session.flush()
        blocked, reason = outbox_svc._is_channel_live_ready(org, "email", session=session)
        assert blocked is False
        assert "kill switch" in reason.lower()

        # Draft-only rollout stage also holds external sends in manual queue
        ctrl.kill_switch_active = False
        ctrl.rollout_stage = "draft_only"
        session.flush()
        blocked_stage, reason_stage = outbox_svc._is_channel_live_ready(
            org, "email", session=session
        )
        assert blocked_stage is False
        assert "draft_only" in reason_stage


def test_vercel_serverless_runtime_defaults_and_asgi_entrypoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _VercelEnvSettings(Settings):
        model_config = SettingsConfigDict(env_file=None, extra="ignore")

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("SESSION_COOKIE_SECURE", raising=False)
    monkeypatch.delenv("DB_USE_NULLPOOL", raising=False)
    monkeypatch.delenv("LOCAL_STORAGE_DIR", raising=False)
    vercel_cfg = _VercelEnvSettings()
    assert vercel_cfg.db_use_nullpool is True
    assert vercel_cfg.session_cookie_secure is True
    assert str(vercel_cfg.local_storage_dir).replace("\\", "/").endswith("/tmp/enquiryos_storage")

    from api.index import app as vercel_app

    assert vercel_app.title == "EnquiryOS API"
