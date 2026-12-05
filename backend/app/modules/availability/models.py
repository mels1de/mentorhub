import uuid
from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin


# Times of day are minutes since local midnight: 1440 is a valid end, unlike time(24, 0).
# A function, because a constraint object can belong to only one table.
def _window_checks() -> tuple[CheckConstraint, ...]:
    return (
        CheckConstraint("start_minute >= 0 AND start_minute % 15 = 0", name="start_minute_valid"),
        CheckConstraint("end_minute <= 1440 AND end_minute % 15 = 0", name="end_minute_valid"),
        CheckConstraint("start_minute < end_minute", name="window_not_empty"),
    )


class AvailabilityRule(UUIDPrimaryKeyMixin, Base):
    """A weekly window in the mentor's time zone, e.g. Monday 18:00-21:00."""

    __tablename__ = "availability_rules"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        *_window_checks(),
    )

    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mentor_profiles.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int] = mapped_column(SmallInteger)  # 0 = Monday, as date.weekday()
    start_minute: Mapped[int] = mapped_column(SmallInteger)
    end_minute: Mapped[int] = mapped_column(SmallInteger)


class AvailabilityOverride(UUIDPrimaryKeyMixin, Base):
    """Replaces the weekly rules on one date. A row without minutes marks a day off."""

    __tablename__ = "availability_overrides"
    __table_args__ = (
        # NULLS NOT DISTINCT: a date can't get two day-off rows.
        UniqueConstraint("mentor_id", "date", "start_minute", postgresql_nulls_not_distinct=True),
        CheckConstraint("(start_minute IS NULL) = (end_minute IS NULL)", name="window_complete"),
        *_window_checks(),
    )

    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mentor_profiles.id", ondelete="CASCADE")
    )
    date: Mapped[date]
    start_minute: Mapped[int | None] = mapped_column(SmallInteger)
    end_minute: Mapped[int | None] = mapped_column(SmallInteger)
