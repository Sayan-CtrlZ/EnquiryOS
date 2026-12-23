"""Module 10 schema: intent classifier experiments, routing logs & tenant RLS.

Revision ID: 0009_module10_intent
Revises: 0008_module09_evals
Create Date: 2026-12-23 11:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_module10_intent"
down_revision: str | Sequence[str] | None = "0008_module09_evals"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "intent_experiment_runs",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("dataset_name", sa.String(length=120), nullable=False),
        sa.Column("dataset_version", sa.String(length=64), nullable=False),
        sa.Column("dataset_hashes_json", sa.JSON(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("device", sa.String(length=64), nullable=False),
        sa.Column("frozen_threshold", sa.Numeric(precision=5, scale=4), nullable=False),
        sa.Column("selected_model", sa.String(length=64), nullable=False),
        sa.Column("negative_result", sa.Boolean(), nullable=False),
        sa.Column("decision", sa.String(length=64), nullable=False),
        sa.Column("summary_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_intent_experiment_runs_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_intent_experiment_runs_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_intent_experiment_runs")),
    )
    op.create_index(
        "ix_intent_experiments_org_created",
        "intent_experiment_runs",
        ["organisation_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "intent_routing_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("experiment_run_id", sa.String(length=64), nullable=True),
        sa.Column("ticket_id", sa.Uuid(), nullable=True),
        sa.Column("message_sha256", sa.String(length=64), nullable=False),
        sa.Column("predicted_intent", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Numeric(precision=6, scale=5), nullable=False),
        sa.Column("routed_tier", sa.String(length=40), nullable=False),
        sa.Column("escalated", sa.Boolean(), nullable=False),
        sa.Column("escalation_reason", sa.String(length=200), nullable=True),
        sa.Column("latency_ms", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("estimated_cost_usd", sa.Numeric(precision=10, scale=6), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["experiment_run_id"],
            ["intent_experiment_runs.id"],
            name=op.f("fk_intent_routing_logs_experiment_run_id_intent_experiment_runs"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_intent_routing_logs_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name=op.f("fk_intent_routing_logs_ticket_id_tickets"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_intent_routing_logs")),
    )
    op.create_index(
        "ix_intent_routing_org_created",
        "intent_routing_logs",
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
        for tbl in ("intent_experiment_runs", "intent_routing_logs"):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(
                f"CREATE POLICY tenant_isolation_{tbl} ON {tbl} "
                f"FOR ALL USING ({tenant_check}) WITH CHECK ({tenant_check});"
            )


def downgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        for tbl in ("intent_routing_logs", "intent_experiment_runs"):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")

    op.drop_index("ix_intent_routing_org_created", table_name="intent_routing_logs")
    op.drop_table("intent_routing_logs")

    op.drop_index("ix_intent_experiments_org_created", table_name="intent_experiment_runs")
    op.drop_table("intent_experiment_runs")
