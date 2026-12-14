import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionDep
from app.modules.bookings.events import BookingEvent, BookingNotifier
from app.outbox import relay as outbox
from app.outbox.kick import kick

TOPIC = "booking"


class OutboxBookingNotifier:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.recorded = False

    def record(self, booking_id: uuid.UUID, event: BookingEvent) -> None:
        # Only ids: names, emails and notes never reach the outbox, the broker or Flower.
        outbox.add(self.session, TOPIC, {"booking_id": str(booking_id), "event": event.value})
        self.recorded = True

    async def flush(self) -> None:
        if not self.recorded:
            return
        self.recorded = False
        await kick()


class NoNotifier:
    """For scripts such as the seed, which must not email anyone."""

    def record(self, booking_id: uuid.UUID, event: BookingEvent) -> None:
        return None

    async def flush(self) -> None:
        return None


def get_booking_notifier(session: SessionDep) -> BookingNotifier:
    return OutboxBookingNotifier(session)
