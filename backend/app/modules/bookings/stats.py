from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.modules.bookings.models import BookingStatus

WEEKS = 12


@dataclass(frozen=True)
class Week:
    start: date
    sessions: int = 0
    amount: Decimal = Decimal(0)


@dataclass(frozen=True)
class BookingStats:
    """Completed sessions are counted by when they took place, not by when they were closed."""

    by_status: dict[BookingStatus, int]
    upcoming: int
    minutes: int
    amount: Decimal
    people: int
    weeks: list[Week] = field(default_factory=list)


def week_start(moment: datetime) -> date:
    day = moment.astimezone(UTC).date()
    return day - timedelta(days=day.weekday())


def fill_weeks(found: dict[date, Week], now: datetime) -> list[Week]:
    """The last 12 weeks, oldest first: SQL returns no row for a week without sessions."""
    current = week_start(now)
    starts = [current - timedelta(weeks=n) for n in reversed(range(WEEKS))]
    return [found.get(start, Week(start)) for start in starts]
