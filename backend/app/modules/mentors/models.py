import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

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
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    display_name: Mapped[str] = mapped_column(String(80))
    headline: Mapped[str] = mapped_column(String(120))
    bio: Mapped[str] = mapped_column(Text)
    # USD, the platform's only currency: filtering by price needs comparable numbers.
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    years_of_experience: Mapped[int] = mapped_column(SmallInteger)
    avatar_key: Mapped[str | None] = mapped_column(Text)
    # IANA name; weekly availability is stored in this zone's wall-clock time.
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", server_default="UTC")
    is_published: Mapped[bool] = mapped_column(default=False, server_default=false())

    # lazy="raise": a forgotten eager load fails loudly, instead of as an async I/O error.
    user: Mapped[User] = relationship(lazy="raise")
    skills: Mapped[list[Skill]] = relationship(
        secondary=mentor_skills, order_by=Skill.name, lazy="raise"
    )
