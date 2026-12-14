"""add mentor location

Revision ID: 733e4e78548d
Revises: 53c60aef1cb8
Create Date: 2026-12-14 17:43:25.477160+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geography

revision: str = "733e4e78548d"
down_revision: str | Sequence[str] | None = "53c60aef1cb8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECKS = {
    "location_complete": "num_nulls(city, latitude, longitude) IN (0, 3)",
    "location_range": "latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180",
}


def upgrade() -> None:
    op.add_column("mentor_profiles", sa.Column("city", sa.String(length=100), nullable=True))
    op.add_column("mentor_profiles", sa.Column("country", sa.String(length=100), nullable=True))
    op.add_column("mentor_profiles", sa.Column("latitude", sa.Double(), nullable=True))
    op.add_column("mentor_profiles", sa.Column("longitude", sa.Double(), nullable=True))
    op.add_column(
        "mentor_profiles",
        sa.Column(
            "geog",
            Geography("POINT", srid=4326, spatial_index=False),
            sa.Computed(
                "ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography", persisted=True
            ),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_mentor_profiles_geog",
        "mentor_profiles",
        ["geog"],
        unique=False,
        postgresql_using="gist",
    )
    op.create_index(
        "ix_mentor_profiles_latitude_longitude",
        "mentor_profiles",
        ["latitude", "longitude"],
        unique=False,
    )
    # Autogenerate does not detect new CHECK constraints on an existing table.
    for name, condition in CHECKS.items():
        op.create_check_constraint(op.f(f"ck_mentor_profiles_{name}"), "mentor_profiles", condition)


def downgrade() -> None:
    for name in CHECKS:
        op.drop_constraint(op.f(f"ck_mentor_profiles_{name}"), "mentor_profiles", type_="check")
    op.drop_index("ix_mentor_profiles_latitude_longitude", table_name="mentor_profiles")
    op.drop_index("ix_mentor_profiles_geog", table_name="mentor_profiles", postgresql_using="gist")
    op.drop_column("mentor_profiles", "geog")
    op.drop_column("mentor_profiles", "longitude")
    op.drop_column("mentor_profiles", "latitude")
    op.drop_column("mentor_profiles", "country")
    op.drop_column("mentor_profiles", "city")
