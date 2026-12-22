"""Module 03 schema: memberships, server sessions, workspace files, audit_events, RLS & indexes.

Revision ID: 0002_module03_auth_rls_audit
Revises: 0001_module02_initial
Create Date: 2026-12-22 20:30:00
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_module03_auth_rls_audit"
down_revision: str | Sequence[str] | None = "0001_module02_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TENANT_RLS_TABLES: tuple[str, ...] = (
    "users",
    "memberships",
    "user_sessions",
    "customers",
    "products",
    "variants",
    "inventory_snapshots",
    "rate_versions",
    "tickets",
    "messages",
    "field_history",
    "quotes",
    "quote_lines",
    "workspace_files",
    "audit_events",
)


def upgrade() -> None:
    op.add_column(
        "organisations",
        sa.Column(
            "retention_days",
            sa.Integer(),
            nullable=False,
            server_default="365",
        ),
    )
    op.add_column(
        "organisations",
        sa.Column(
            "external_sends_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.add_column(
        "users",
        sa.Column(
            "password_hash",
            sa.String(length=255),
            nullable=False,
            server_default="",
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "session_version",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )

    op.create_table(
        "memberships",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("can_approve_quotes", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_memberships_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_memberships_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_memberships")),
        sa.UniqueConstraint("user_id", "organisation_id", name="uq_memberships_user_org"),
    )
    op.create_index(
        "ix_memberships_org_role",
        "memberships",
        ["organisation_id", "role"],
        unique=False,
    )

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_user_sessions_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_user_sessions_token_hash")),
    )
    op.create_index("ix_user_sessions_user", "user_sessions", ["user_id"], unique=False)
    op.create_index("ix_user_sessions_org", "user_sessions", ["organisation_id"], unique=False)

    op.create_table(
        "workspace_files",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=True),
        sa.Column("uploaded_by", sa.Uuid(), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("inline_content", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_workspace_files_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name=op.f("fk_workspace_files_ticket_id_tickets"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"],
            ["users.id"],
            name=op.f("fk_workspace_files_uploaded_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workspace_files")),
    )
    op.create_index(
        "ix_workspace_files_org_ticket",
        "workspace_files",
        ["organisation_id", "ticket_id"],
        unique=False,
    )

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("actor_role", sa.String(length=32), nullable=False),
        sa.Column("actor_type", sa.String(length=32), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=40), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("diff_summary", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_audit_events_actor_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_audit_events_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name=op.f("fk_audit_events_ticket_id_tickets"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_events")),
    )
    op.create_index(
        "ix_audit_events_org_created",
        "audit_events",
        ["organisation_id", "created_at"],
        unique=False,
    )
    op.create_index("ix_audit_events_ticket", "audit_events", ["ticket_id"], unique=False)

    # Covering FK indexes for query performance
    op.create_index("ix_tickets_customer_id", "tickets", ["customer_id"], unique=False)
    op.create_index("ix_tickets_owner_id", "tickets", ["owner_id"], unique=False)
    op.create_index("ix_messages_ticket_id", "messages", ["ticket_id"], unique=False)
    op.create_index("ix_field_history_ticket_id", "field_history", ["ticket_id"], unique=False)
    op.create_index("ix_quotes_org_id", "quotes", ["organisation_id"], unique=False)
    op.create_index("ix_quote_lines_quote_id", "quote_lines", ["quote_id"], unique=False)
    op.create_index("ix_rate_versions_variant_id", "rate_versions", ["variant_id"], unique=False)
    op.create_index(
        "ix_inventory_snapshots_variant_id",
        "inventory_snapshots",
        ["variant_id"],
        unique=False,
    )
    op.create_index("ix_variants_product_id", "variants", ["product_id"], unique=False)

    # Backfill memberships for any pre-existing Module 02 users
    conn = op.get_bind()
    existing_users = conn.execute(
        sa.text("SELECT id, organisation_id, role, is_active, created_at FROM users")
    ).fetchall()
    for user_id, org_id, role, is_active, created_at in existing_users:
        existing_mem = conn.execute(
            sa.text(
                "SELECT id FROM memberships WHERE user_id = :uid AND organisation_id = :oid"
            ),
            {"uid": user_id, "oid": org_id},
        ).fetchone()
        if existing_mem is None:
            conn.execute(
                sa.text(
                    "INSERT INTO memberships "
                    "(id, user_id, organisation_id, role, can_approve_quotes, "
                    "is_active, created_at, updated_at) "
                    "VALUES (:id, :uid, :oid, :role, :can_approve, :is_active, :ts, :ts)"
                ),
                {
                    "id": str(uuid.uuid4()) if conn.dialect.name == "sqlite" else uuid.uuid4(),
                    "uid": user_id,
                    "oid": org_id,
                    "role": role,
                    "can_approve": role == "approver",
                    "is_active": bool(is_active),
                    "ts": created_at,
                },
            )

    if conn.dialect.name == "postgresql":
        tenant_check = (
            "organisation_id = NULLIF("
            "current_setting('app.current_organisation_id', true), ''"
            ")::uuid"
        )
        op.execute("ALTER TABLE organisations ENABLE ROW LEVEL SECURITY;")
        for tbl in _TENANT_RLS_TABLES:
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(
                f"CREATE POLICY tenant_isolation_{tbl} ON {tbl} "
                f"FOR ALL USING ({tenant_check}) WITH CHECK ({tenant_check});"
            )


def downgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        for tbl in _TENANT_RLS_TABLES:
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")

    op.drop_index("ix_variants_product_id", table_name="variants")
    op.drop_index("ix_inventory_snapshots_variant_id", table_name="inventory_snapshots")
    op.drop_index("ix_rate_versions_variant_id", table_name="rate_versions")
    op.drop_index("ix_quote_lines_quote_id", table_name="quote_lines")
    op.drop_index("ix_quotes_org_id", table_name="quotes")
    op.drop_index("ix_field_history_ticket_id", table_name="field_history")
    op.drop_index("ix_messages_ticket_id", table_name="messages")
    op.drop_index("ix_tickets_owner_id", table_name="tickets")
    op.drop_index("ix_tickets_customer_id", table_name="tickets")

    op.drop_index("ix_audit_events_ticket", table_name="audit_events")
    op.drop_index("ix_audit_events_org_created", table_name="audit_events")
    op.drop_table("audit_events")

    op.drop_index("ix_workspace_files_org_ticket", table_name="workspace_files")
    op.drop_table("workspace_files")

    op.drop_index("ix_user_sessions_org", table_name="user_sessions")
    op.drop_index("ix_user_sessions_user", table_name="user_sessions")
    op.drop_table("user_sessions")

    op.drop_index("ix_memberships_org_role", table_name="memberships")
    op.drop_table("memberships")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("session_version")
        batch_op.drop_column("password_hash")

    with op.batch_alter_table("organisations") as batch_op:
        batch_op.drop_column("external_sends_enabled")
        batch_op.drop_column("retention_days")
