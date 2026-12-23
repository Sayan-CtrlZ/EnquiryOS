"""Module 11 schema: durable job executions, scalability runs & tenant RLS.

Revision ID: 0010_module11_scale
Revises: 0009_module10_intent
Create Date: 2026-12-23 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_module11_scale"
down_revision: str | Sequence[str] | None = "0009_module10_intent"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "job_executions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.String(length=64), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("queue_name", sa.String(length=32), nullable=False),
        sa.Column("task_name", sa.String(length=120), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("last_backoff_ms", sa.Integer(), nullable=False),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("payload_summary_json", sa.JSON(), nullable=False),
        sa.Column("ack_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("first_output_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_job_executions_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name=op.f("fk_job_executions_ticket_id_tickets"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_executions")),
        sa.UniqueConstraint(
            "organisation_id",
            "idempotency_key",
            name="uq_job_executions_org_idemp",
        ),
    )
    op.create_index(
        "ix_job_executions_org_job",
        "job_executions",
        ["organisation_id", "job_id"],
        unique=False,
    )
    op.create_index(
        "ix_job_executions_org_status",
        "job_executions",
        ["organisation_id", "status"],
        unique=False,
    )

    op.create_table(
        "scalability_runs",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("run_type", sa.String(length=32), nullable=False),
        sa.Column("hardware", sa.String(length=200), nullable=False),
        sa.Column("provider_mode", sa.String(length=32), nullable=False),
        sa.Column("total_events", sa.Integer(), nullable=False),
        sa.Column("failed_events", sa.Integer(), nullable=False),
        sa.Column("duplicate_sends", sa.Integer(), nullable=False),
        sa.Column("p50_ms", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("p95_ms", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("p99_ms", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("report_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_scalability_runs_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_scalability_runs_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scalability_runs")),
    )
    op.create_index(
        "ix_scalability_runs_org_created",
        "scalability_runs",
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
        for tbl in ("job_executions", "scalability_runs"):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(
                f"CREATE POLICY tenant_isolation_{tbl} ON {tbl} "
                f"FOR ALL USING ({tenant_check}) WITH CHECK ({tenant_check});"
            )


def downgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        for tbl in ("scalability_runs", "job_executions"):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")

    op.drop_index("ix_scalability_runs_org_created", table_name="scalability_runs")
    op.drop_table("scalability_runs")

    op.drop_index("ix_job_executions_org_status", table_name="job_executions")
    op.drop_index("ix_job_executions_org_job", table_name="job_executions")
    op.drop_table("job_executions")
