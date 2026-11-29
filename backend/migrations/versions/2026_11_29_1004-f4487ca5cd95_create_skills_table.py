"""create skills table

Revision ID: f4487ca5cd95
Revises: 9b0ea0e65889
Create Date: 2026-11-29 10:04:44.065318+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f4487ca5cd95"
down_revision: str | Sequence[str] | None = "9b0ea0e65889"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "skills",
        sa.Column("name", postgresql.CITEXT(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column(
            "category",
            sa.Enum(
                "language",
                "frontend",
                "backend",
                "mobile",
                "data",
                "ai_ml",
                "devops",
                "design",
                "management",
                "soft_skills",
                "other",
                name="category",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_skills")),
        sa.UniqueConstraint("name", name=op.f("uq_skills_name")),
        sa.UniqueConstraint("slug", name=op.f("uq_skills_slug")),
    )
    op.create_index(op.f("ix_skills_category"), "skills", ["category"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_skills_category"), table_name="skills")
    op.drop_table("skills")
