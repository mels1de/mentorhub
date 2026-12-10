"""create bookings

Revision ID: 2acb63cb39aa
Revises: ae6ae68b2392
Create Date: 2026-12-09 11:59:09.640122+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "2acb63cb39aa"
down_revision: str | Sequence[str] | None = "ae6ae68b2392"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # GiST operator classes for "=" on plain columns, needed by the exclusion constraints.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        "bookings",
        sa.Column("mentor_id", sa.Uuid(), nullable=False),
        sa.Column("mentee_id", sa.Uuid(), nullable=False),
        sa.Column("slot", postgresql.TSTZRANGE(), nullable=False),
        sa.Column(
            "starts_at",
            sa.DateTime(timezone=True),
            sa.Computed("lower(slot)", persisted=True),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "confirmed",
                "completed",
                "cancelled",
                "expired",
                name="booking_status",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            nullable=False,
        ),
        sa.Column("price", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "cancelled_by",
            sa.Enum(
                "mentee",
                "mentor",
                name="booking_party",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            nullable=True,
        ),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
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
        postgresql.ExcludeConstraint(
            (sa.column("mentee_id"), "="),
            (sa.column("slot"), "&&"),
            where=sa.text("status IN ('pending', 'confirmed')"),
            using="gist",
            name="ex_bookings_mentee_slot",
        ),
        postgresql.ExcludeConstraint(
            (sa.column("mentor_id"), "="),
            (sa.column("slot"), "&&"),
            where=sa.text("status IN ('pending', 'confirmed')"),
            using="gist",
            name="ex_bookings_mentor_slot",
        ),
        sa.CheckConstraint(
            "(status = 'cancelled') = (cancelled_by IS NOT NULL)",
            name=op.f("ck_bookings_cancelled_by_set"),
        ),
        sa.CheckConstraint(
            "NOT isempty(slot) AND lower_inc(slot) AND NOT upper_inc(slot)"
            " AND NOT lower_inf(slot) AND NOT upper_inf(slot)",
            name=op.f("ck_bookings_slot_bounded"),
        ),
        sa.CheckConstraint("price >= 0", name=op.f("ck_bookings_price_not_negative")),
        sa.ForeignKeyConstraint(
            ["mentee_id"],
            ["users.id"],
            name=op.f("fk_bookings_mentee_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["mentor_id"],
            ["mentor_profiles.id"],
            name=op.f("fk_bookings_mentor_id_mentor_profiles"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bookings")),
    )
    op.create_index(
        "ix_bookings_mentee_id_starts_at", "bookings", ["mentee_id", "starts_at"], unique=False
    )
    op.create_index(
        "ix_bookings_mentor_id_starts_at", "bookings", ["mentor_id", "starts_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_bookings_mentor_id_starts_at", table_name="bookings")
    op.drop_index("ix_bookings_mentee_id_starts_at", table_name="bookings")
    op.drop_table("bookings")
    op.execute("DROP EXTENSION IF EXISTS btree_gist")
