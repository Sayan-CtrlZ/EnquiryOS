"""Module 12 schema: pilot rollout controls, kill switch, issue tracker & backup drills.

Revision ID: 0011_module12_pilot
Revises: 0010_module11_scale
Create Date: 2026-12-23 12:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_module12_pilot"
down_revision: str | Sequence[str] | None = "0010_module11_scale"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "pilot_controls",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("rollout_stage", sa.String(length=32), nullable=False),
        sa.Column("kill_switch_active", sa.Boolean(), nullable=False),
        sa.Column("revert_reason", sa.Text(), nullable=True),
        sa.Column("last_reverted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retention_policy_json", sa.JSON(), nullable=False),
        sa.Column("approved_providers_json", sa.JSON(), nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_pilot_controls_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name=op.f("fk_pilot_controls_updated_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pilot_controls")),
        sa.UniqueConstraint("organisation_id", name="uq_pilot_controls_org"),
    )

    op.create_table(
        "pilot_issues",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("issue_key", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("owner_name", sa.String(length=120), nullable=False),
        sa.Column("owner_role", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("trigger_revert", sa.Boolean(), nullable=False),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_pilot_issues_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pilot_issues")),
        sa.UniqueConstraint("organisation_id", "issue_key", name="uq_pilot_issues_org_key"),
    )
    op.create_index(
        "ix_pilot_issues_org_status",
        "pilot_issues",
        ["organisation_id", "status"],
        unique=False,
    )

    op.create_table(
        "backup_restore_drills",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("drill_id", sa.String(length=64), nullable=False),
        sa.Column("target_environment", sa.String(length=64), nullable=False),
        sa.Column("tickets_verified", sa.Integer(), nullable=False),
        sa.Column("messages_verified", sa.Integer(), nullable=False),
        sa.Column("quotes_verified", sa.Integer(), nullable=False),
        sa.Column("audit_events_verified", sa.Integer(), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("executed_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["executed_by"],
            ["users.id"],
            name=op.f("fk_backup_restore_drills_executed_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_backup_restore_drills_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_backup_restore_drills")),
    )
    op.create_index(
        "ix_backup_restore_drills_org_created",
        "backup_restore_drills",
        ["organisation_id", "created_at"],
        unique=False,
    )

    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        tenant_check = (
            "organisation_id = NULLIF("
            "current_setting('app.current_organisation_id', true), ''"
            ")::uuid"
        )
        for tbl in ("pilot_controls", "pilot_issues", "backup_restore_drills"):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(
                f"CREATE POLICY tenant_isolation_{tbl} ON {tbl} "
                f"FOR ALL USING ({tenant_check}) WITH CHECK ({tenant_check});"
            )


def downgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        for tbl in ("backup_restore_drills", "pilot_issues", "pilot_controls"):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")

    op.drop_index("ix_backup_restore_drills_org_created", table_name="backup_restore_drills")
    op.drop_table("backup_restore_drills")

    op.drop_index("ix_pilot_issues_org_status", table_name="pilot_issues")
    op.drop_table("pilot_issues")

    op.drop_table("pilot_controls")
