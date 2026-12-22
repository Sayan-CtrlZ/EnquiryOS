"""Module 07 schema: org rules, merge provenance & business-calendar reminders.

Revision ID: 0006_module07_workspace
Revises: 0005_module06_multimodal
Create Date: 2026-12-22 22:25:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_module07_workspace"
down_revision: str | Sequence[str] | None = "0005_module06_multimodal"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "organisations",
        sa.Column("required_fields_json", sa.JSON(), nullable=True),
    )
    op.add_column(
        "organisations",
        sa.Column(
            "reminder_delay_business_days",
            sa.Integer(),
            nullable=False,
            server_default="2",
        ),
    )
    op.add_column(
        "organisations",
        sa.Column("working_days_json", sa.JSON(), nullable=True),
    )
    op.add_column(
        "organisations",
        sa.Column(
            "auto_send_reminders",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    with op.batch_alter_table("tickets") as batch_op:
        batch_op.add_column(sa.Column("merged_into_ticket_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("merged_snapshot_json", sa.JSON(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_tickets_merged_into_ticket_id_tickets"),
            "tickets",
            ["merged_into_ticket_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "reminders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organisation_id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("quote_id", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("business_days_delay", sa.Integer(), nullable=False),
        sa.Column("suggested_reply", sa.Text(), nullable=False),
        sa.Column("cancel_reason", sa.String(length=200), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("buyer_opted_out", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_reminders_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisations.id"],
            name=op.f("fk_reminders_organisation_id_organisations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["quote_id"],
            ["quotes.id"],
            name=op.f("fk_reminders_quote_id_quotes"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name=op.f("fk_reminders_ticket_id_tickets"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reminders")),
    )
    op.create_index(
        "ix_reminders_org_status_due",
        "reminders",
        ["organisation_id", "status", "due_at"],
        unique=False,
    )
    op.create_index("ix_reminders_ticket", "reminders", ["ticket_id"], unique=False)

    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        tenant_check = (
            "organisation_id = NULLIF("
            "current_setting('app.current_organisation_id', true), ''"
            ")::uuid"
        )
        op.execute("ALTER TABLE reminders ENABLE ROW LEVEL SECURITY;")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_reminders ON reminders;")
        op.execute(
            "CREATE POLICY tenant_isolation_reminders ON reminders "
            f"FOR ALL USING ({tenant_check}) WITH CHECK ({tenant_check});"
        )


def downgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS tenant_isolation_reminders ON reminders;")

    op.drop_index("ix_reminders_ticket", table_name="reminders")
    op.drop_index("ix_reminders_org_status_due", table_name="reminders")
    op.drop_table("reminders")

    with op.batch_alter_table("tickets") as batch_op:
        batch_op.drop_constraint(
            op.f("fk_tickets_merged_into_ticket_id_tickets"),
            type_="foreignkey",
        )
        batch_op.drop_column("merged_snapshot_json")
        batch_op.drop_column("merged_into_ticket_id")

    with op.batch_alter_table("organisations") as batch_op:
        batch_op.drop_column("auto_send_reminders")
        batch_op.drop_column("working_days_json")
        batch_op.drop_column("reminder_delay_business_days")
        batch_op.drop_column("required_fields_json")
