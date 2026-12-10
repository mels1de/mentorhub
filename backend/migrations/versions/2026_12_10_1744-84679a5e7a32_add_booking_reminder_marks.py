"""add booking reminder marks

Revision ID: 84679a5e7a32
Revises: 27b5b53907e1
Create Date: 2026-12-10 17:44:08.357291+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "84679a5e7a32"
down_revision: str | Sequence[str] | None = "27b5b53907e1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "bookings", sa.Column("reminded_24h_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "bookings", sa.Column("reminded_1h_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index(
        "ix_bookings_status_starts_at", "bookings", ["status", "starts_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_bookings_status_starts_at", table_name="bookings")
    op.drop_column("bookings", "reminded_1h_at")
    op.drop_column("bookings", "reminded_24h_at")
