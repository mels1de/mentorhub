import uuid
from decimal import Decimal

from geoalchemy2 import Geography, WKBElement
from sqlalchemy import (
    CheckConstraint,
    Column,
    Computed,
    Double,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, query_expression, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.skills.models import Skill
from app.modules.users.models import User

mentor_skills = Table(
    "mentor_skills",
    Base.metadata,
    Column("mentor_id", ForeignKey("mentor_profiles.id", ondelete="CASCADE"), primary_key=True),
    # RESTRICT: skills are archived, never deleted while a mentor lists them.
    # The primary key starts with mentor_id, so lookups by skill need their own index.
    Column("skill_id", ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True, index=True),
)


class MentorProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "mentor_profiles"
    __table_args__ = (
        CheckConstraint("hourly_rate >= 0", name="hourly_rate_not_negative"),
        CheckConstraint("years_of_experience BETWEEN 0 AND 60", name="years_of_experience_range"),
        CheckConstraint("rating_avg BETWEEN 1 AND 5", name="rating_avg_range"),
        CheckConstraint("reviews_count >= 0", name="reviews_count_not_negative"),
        CheckConstraint("(reviews_count = 0) = (rating_avg IS NULL)", name="rating_matches_count"),
        CheckConstraint("num_nulls(city, latitude, longitude) IN (0, 3)", name="location_complete"),
        CheckConstraint(
            "latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180", name="location_range"
        ),
        Index("ix_mentor_profiles_created_at", "created_at"),
        Index("ix_mentor_profiles_geog", "geog", postgresql_using="gist"),
        Index("ix_mentor_profiles_latitude_longitude", "latitude", "longitude"),
        Index(
            "ix_mentor_profiles_search_text_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    display_name: Mapped[str] = mapped_column(String(80))
    headline: Mapped[str] = mapped_column(String(120))
    bio: Mapped[str] = mapped_column(Text)
    # USD, the platform's only currency: filtering by price needs comparable numbers.
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(8, 2), index=True)
    years_of_experience: Mapped[int] = mapped_column(SmallInteger)
    # Kept by the reviews module in the same transaction as the review; NULL = no reviews yet.
    rating_avg: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), index=True)
    reviews_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Generated, so the trigram index and the search query can't use different expressions.
    search_text: Mapped[str] = mapped_column(
        Text, Computed("display_name || ' ' || headline", persisted=True)
    )
    avatar_key: Mapped[str | None] = mapped_column(Text)
    # IANA name; weekly availability is stored in this zone's wall-clock time.
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", server_default="UTC")
    # An area, not an address: rounded to ~1 km before it is stored (ADR-0027).
    city: Mapped[str | None] = mapped_column(String(100))
    country: Mapped[str | None] = mapped_column(String(100))
    latitude: Mapped[float | None] = mapped_column(Double)
    longitude: Mapped[float | None] = mapped_column(Double)
    geog: Mapped[WKBElement | None] = mapped_column(
        Geography("POINT", srid=4326, spatial_index=False),
        Computed("ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography", persisted=True),
    )
    # Filled only by searches with a centre point.
    distance_m: Mapped[float | None] = query_expression()
    is_published: Mapped[bool] = mapped_column(default=False, server_default=false())

    # lazy="raise": a forgotten eager load fails loudly, instead of as an async I/O error.
    user: Mapped[User] = relationship(lazy="raise")
    skills: Mapped[list[Skill]] = relationship(
        secondary=mentor_skills, order_by=Skill.name, lazy="raise"
    )

    @property
    def location(self) -> dict[str, object] | None:
        if self.latitude is None:
            return None
        return {
            "city": self.city,
            "country": self.country,
            "lat": self.latitude,
            "lng": self.longitude,
        }

    @property
    def distance_km(self) -> float | None:
        return None if self.distance_m is None else round(self.distance_m / 1000, 1)
