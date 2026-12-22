"""Module 08 schema: tiered memory, customer preferences, rolling summaries & recovery checkpoints.

Revision ID: 0007_module08_memory
Revises: 0006_module07_workspace
Create Date: 2026-12-22 23:20:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_module08_memory"
down_revision: str | Sequence[str] | None = "0006_module07_workspace"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("messages") as batch_op:
        batch_op.add_column(
            sa.Column(
                "is_redacted",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch_op.add_column(
            sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True)
        )

    with op.batch_alter_table("workflow_runs") as batch_op:
        batch_op.add_column(
            sa.Column("ticket_revision", sa.Integer(), nullable=False, server_default="1")
        )
        batch_op.add_column(
            sa.Column("error_count", sa.Integer(), nullable=False, server_default="0")
        )
        batch_op.add_column(
            sa.Column(
                "pending_approval",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch_op.add_column(sa.Column("quote_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("pending_outbox_id", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column("resumed_from_checkpoint_id", sa.Uuid(), nullable=True)
        )
        batch_op.add_column(sa.Column("open_questions_json", sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column("evidence_ids_json", sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column("tool_results_json", sa.JSON(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_workflow_runs_quote_id_quotes"),
            "quotes",
            ["quote_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            op.f("fk_workflow_runs_pending_outbox_id_outbox"),
            "outbox",
            ["pending_outbox_id"],
            ["id"],
            ondelete="SET NULL",
        )

    with op.batch_alter_table("checkpoints") as batch_op:
        batch_op.add_column(sa.Column("ticket_id", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "checkpoint_phase",
                sa.String(length=32),
                nullable=False,
                server_default="node_complete",
            )
        )
        batch_op.add_column(sa.Column("idempotency_key", sa.String(length=128), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_checkpoints_ticket_id_tickets"),
            "tickets",
            ["ticket_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "customer_preferences",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("pref_key", sa.String(length=80), nullable=False),
        sa.Column("pref_value", sa.Text(), nullable=False),
        sa.Column("confirmation_status", sa.String(length=24), nullable=False),
        sa.Column("source_message_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.id"],
            name=op.f("fk_customer_preferences_customer_id_customers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_customer_preferences_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_message_id"],
            ["messages.id"],
            name=op.f("fk_customer_preferences_source_message_id_messages"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name=op.f("fk_customer_preferences_updated_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_customer_preferences")),
        sa.UniqueConstraint(
            "organisation_id",
            "customer_id",
            "pref_key",
            name="uq_customer_prefs_org_cust_key",
        ),
    )
    op.create_index(
        "ix_customer_prefs_org_cust",
        "customer_preferences",
        ["organisation_id", "customer_id"],
        unique=False,
    )

    op.create_table(
        "conversation_summaries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("message_count_covered", sa.Integer(), nullable=False),
        sa.Column("first_message_id", sa.Uuid(), nullable=True),
        sa.Column("last_message_id", sa.Uuid(), nullable=True),
        sa.Column("cited_message_ids_json", sa.JSON(), nullable=False),
        sa.Column("confirmed_facts_json", sa.JSON(), nullable=False),
        sa.Column("superseded_facts_json", sa.JSON(), nullable=False),
        sa.Column("packed_input_tokens", sa.Integer(), nullable=False),
        sa.Column("full_history_tokens", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_conversation_summaries_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name=op.f("fk_conversation_summaries_ticket_id_tickets"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_conversation_summaries")),
        sa.UniqueConstraint("ticket_id", name="uq_conversation_summaries_ticket"),
    )
    op.create_index(
        "ix_conversation_summaries_org_ticket",
        "conversation_summaries",
        ["organisation_id", "ticket_id"],
        unique=False,
    )

    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        tenant_check = (
            "organisation_id = NULLIF("
            "current_setting('app.current_organisation_id', true), ''"
            ")::uuid"
        )
        for tbl in ("customer_preferences", "conversation_summaries"):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(
                f"CREATE POLICY tenant_isolation_{tbl} ON {tbl} "
                f"FOR ALL USING ({tenant_check}) WITH CHECK ({tenant_check});"
            )


def downgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        for tbl in ("conversation_summaries", "customer_preferences"):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")

    op.drop_index("ix_conversation_summaries_org_ticket", table_name="conversation_summaries")
    op.drop_table("conversation_summaries")

    op.drop_index("ix_customer_prefs_org_cust", table_name="customer_preferences")
    op.drop_table("customer_preferences")

    with op.batch_alter_table("checkpoints") as batch_op:
        batch_op.drop_constraint(
            op.f("fk_checkpoints_ticket_id_tickets"),
            type_="foreignkey",
        )
        batch_op.drop_column("idempotency_key")
        batch_op.drop_column("checkpoint_phase")
        batch_op.drop_column("ticket_id")

    with op.batch_alter_table("workflow_runs") as batch_op:
        batch_op.drop_constraint(
            op.f("fk_workflow_runs_pending_outbox_id_outbox"),
            type_="foreignkey",
        )
        batch_op.drop_constraint(
            op.f("fk_workflow_runs_quote_id_quotes"),
            type_="foreignkey",
        )
        batch_op.drop_column("tool_results_json")
        batch_op.drop_column("evidence_ids_json")
        batch_op.drop_column("open_questions_json")
        batch_op.drop_column("resumed_from_checkpoint_id")
        batch_op.drop_column("pending_outbox_id")
        batch_op.drop_column("quote_id")
        batch_op.drop_column("pending_approval")
        batch_op.drop_column("error_count")
        batch_op.drop_column("ticket_revision")

    with op.batch_alter_table("messages") as batch_op:
        batch_op.drop_column("retention_expires_at")
        batch_op.drop_column("is_redacted")
