"""create leads

Revision ID: 53c60aef1cb8
Revises: 493409b8901b
Create Date: 2026-12-10 18:26:34.139166+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "53c60aef1cb8"
down_revision: str | Sequence[str] | None = "493409b8901b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "leads",
        sa.Column("email", postgresql.CITEXT(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("goal", sa.Text(), nullable=False),
        sa.Column("utm_source", sa.String(length=100), nullable=True),
        sa.Column("utm_medium", sa.String(length=100), nullable=True),
        sa.Column("utm_campaign", sa.String(length=100), nullable=True),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consent_version", sa.String(length=20), nullable=False),
        sa.Column("followups_sent", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("next_followup_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("unsubscribed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "followups_sent BETWEEN 0 AND 3", name=op.f("ck_leads_followups_sent_range")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_leads")),
        sa.UniqueConstraint("email", name=op.f("uq_leads_email")),
    )
    op.create_index("ix_leads_created_at", "leads", ["created_at"], unique=False)
    op.create_index(
        "ix_leads_next_followup_at",
        "leads",
        ["next_followup_at"],
        unique=False,
        postgresql_where=sa.text("next_followup_at IS NOT NULL AND unsubscribed_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "ix_leads_next_followup_at",
        table_name="leads",
        postgresql_where=sa.text("next_followup_at IS NOT NULL AND unsubscribed_at IS NULL"),
    )
    op.drop_index("ix_leads_created_at", table_name="leads")
    op.drop_table("leads")
