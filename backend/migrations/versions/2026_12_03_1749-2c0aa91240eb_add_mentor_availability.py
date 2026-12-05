"""add mentor availability

Revision ID: 2c0aa91240eb
Revises: b04aae58e36b
Create Date: 2026-12-03 17:49:01.337340+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "2c0aa91240eb"
down_revision: str | Sequence[str] | None = "b04aae58e36b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "availability_overrides",
        sa.Column("mentor_id", sa.Uuid(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("start_minute", sa.SmallInteger(), nullable=True),
        sa.Column("end_minute", sa.SmallInteger(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "(start_minute IS NULL) = (end_minute IS NULL)",
            name=op.f("ck_availability_overrides_window_complete"),
        ),
        sa.CheckConstraint(
            "end_minute <= 1440 AND end_minute % 15 = 0",
            name=op.f("ck_availability_overrides_end_minute_valid"),
        ),
        sa.CheckConstraint(
            "start_minute < end_minute", name=op.f("ck_availability_overrides_window_not_empty")
        ),
        sa.CheckConstraint(
            "start_minute >= 0 AND start_minute % 15 = 0",
            name=op.f("ck_availability_overrides_start_minute_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["mentor_id"],
            ["mentor_profiles.id"],
            name=op.f("fk_availability_overrides_mentor_id_mentor_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_availability_overrides")),
        sa.UniqueConstraint(
            "mentor_id",
            "date",
            "start_minute",
            name=op.f("uq_availability_overrides_mentor_id_date_start_minute"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "availability_rules",
        sa.Column("mentor_id", sa.Uuid(), nullable=False),
        sa.Column("weekday", sa.SmallInteger(), nullable=False),
        sa.Column("start_minute", sa.SmallInteger(), nullable=False),
        sa.Column("end_minute", sa.SmallInteger(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "end_minute <= 1440 AND end_minute % 15 = 0",
            name=op.f("ck_availability_rules_end_minute_valid"),
        ),
        sa.CheckConstraint(
            "start_minute < end_minute", name=op.f("ck_availability_rules_window_not_empty")
        ),
        sa.CheckConstraint(
            "start_minute >= 0 AND start_minute % 15 = 0",
            name=op.f("ck_availability_rules_start_minute_valid"),
        ),
        sa.CheckConstraint(
            "weekday BETWEEN 0 AND 6", name=op.f("ck_availability_rules_weekday_range")
        ),
        sa.ForeignKeyConstraint(
            ["mentor_id"],
            ["mentor_profiles.id"],
            name=op.f("fk_availability_rules_mentor_id_mentor_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_availability_rules")),
    )
    op.create_index(
        op.f("ix_availability_rules_mentor_id"), "availability_rules", ["mentor_id"], unique=False
    )
    op.add_column(
        "mentor_profiles",
        sa.Column("timezone", sa.String(length=64), server_default="UTC", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("mentor_profiles", "timezone")
    op.drop_index(op.f("ix_availability_rules_mentor_id"), table_name="availability_rules")
    op.drop_table("availability_rules")
    op.drop_table("availability_overrides")
