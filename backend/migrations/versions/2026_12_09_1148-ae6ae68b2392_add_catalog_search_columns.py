"""add catalog search columns

Revision ID: ae6ae68b2392
Revises: 2c0aa91240eb
Create Date: 2026-12-09 11:48:38.811891+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "ae6ae68b2392"
down_revision: str | Sequence[str] | None = "2c0aa91240eb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


CHECKS = {
    "rating_avg_range": "rating_avg BETWEEN 1 AND 5",
    "reviews_count_not_negative": "reviews_count >= 0",
    "rating_matches_count": "(reviews_count = 0) = (rating_avg IS NULL)",
}


def upgrade() -> None:
    op.add_column(
        "mentor_profiles", sa.Column("rating_avg", sa.Numeric(precision=3, scale=2), nullable=True)
    )
    op.add_column(
        "mentor_profiles",
        sa.Column("reviews_count", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "mentor_profiles",
        sa.Column(
            "search_text",
            sa.Text(),
            sa.Computed("display_name || ' ' || headline", persisted=True),
            nullable=False,
        ),
    )
    op.create_index(
        op.f("ix_mentor_profiles_hourly_rate"), "mentor_profiles", ["hourly_rate"], unique=False
    )
    op.create_index(
        op.f("ix_mentor_profiles_rating_avg"), "mentor_profiles", ["rating_avg"], unique=False
    )
    op.create_index(
        "ix_mentor_profiles_search_text_trgm",
        "mentor_profiles",
        ["search_text"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"search_text": "gin_trgm_ops"},
    )
    op.create_index(
        op.f("ix_mentor_profiles_created_at"), "mentor_profiles", ["created_at"], unique=False
    )
    # Autogenerate does not detect new CHECK constraints on an existing table.
    for name, condition in CHECKS.items():
        op.create_check_constraint(op.f(f"ck_mentor_profiles_{name}"), "mentor_profiles", condition)


def downgrade() -> None:
    for name in CHECKS:
        op.drop_constraint(op.f(f"ck_mentor_profiles_{name}"), "mentor_profiles", type_="check")
    op.drop_index(op.f("ix_mentor_profiles_created_at"), table_name="mentor_profiles")
    op.drop_index(
        "ix_mentor_profiles_search_text_trgm",
        table_name="mentor_profiles",
        postgresql_using="gin",
        postgresql_ops={"search_text": "gin_trgm_ops"},
    )
    op.drop_index(op.f("ix_mentor_profiles_rating_avg"), table_name="mentor_profiles")
    op.drop_index(op.f("ix_mentor_profiles_hourly_rate"), table_name="mentor_profiles")
    op.drop_column("mentor_profiles", "search_text")
    op.drop_column("mentor_profiles", "reviews_count")
    op.drop_column("mentor_profiles", "rating_avg")
