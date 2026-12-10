"""What the periodic tasks do to bookings. Each step is one UPDATE ... RETURNING, so it is
safe to run twice or on two workers at once; emails go out after the commit."""

import uuid
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.events import BookingEvent, BookingNotifier
from app.modules.bookings.models import Booking
from app.modules.bookings.repository import BookingRepository

# Mentors get a quarter of an hour to overrun before a session counts as done.
COMPLETION_GRACE = timedelta(minutes=15)

logger = structlog.stdlib.get_logger(__name__)


class BookingMaintenance:
    def __init__(self, session: AsyncSession, notifier: BookingNotifier) -> None:
        self.session = session
        self.repo = BookingRepository(session)
        self.notifier = notifier

    async def expire_stale(self, now: datetime | None = None) -> int:
        ids = await self.repo.expire_pending(now or _now())
        return await self._commit_and_notify(ids, BookingEvent.EXPIRED)

    async def complete_finished(self, now: datetime | None = None) -> int:
        ids = await self.repo.complete_ended((now or _now()) - COMPLETION_GRACE)
        return await self._commit_and_notify(ids, BookingEvent.COMPLETED)

    async def send_reminders(self, now: datetime | None = None) -> int:
        now = now or _now()
        hour = timedelta(hours=1)
        # A session booked less than a day ahead gets only the 1-hour reminder if it is that close.
        day = await self.repo.claim_reminders(
            Booking.reminded_24h_at, after=now + hour, until=now + timedelta(hours=24)
        )
        sent = await self._commit_and_notify(day, BookingEvent.REMINDER_24H)
        soon = await self.repo.claim_reminders(Booking.reminded_1h_at, after=now, until=now + hour)
        return sent + await self._commit_and_notify(soon, BookingEvent.REMINDER_1H)

    async def _commit_and_notify(self, ids: list[uuid.UUID], event: BookingEvent) -> int:
        for booking_id in ids:
            self.notifier.record(booking_id, event)
        await self.session.commit()
        await self.notifier.flush()
        if ids:
            logger.info("bookings_maintained", booking_event=event.value, count=len(ids))
        return len(ids)


def _now() -> datetime:
    return datetime.now(UTC)
