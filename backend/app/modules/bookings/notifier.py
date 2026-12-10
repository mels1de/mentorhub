import uuid

import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.db.session import SessionDep
from app.modules.bookings.events import BookingEvent, BookingNotifier
from app.outbox import relay as outbox

TOPIC = "booking"

logger = structlog.stdlib.get_logger(__name__)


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
        from app.outbox.tasks import relay

        try:
            # Best effort: without this kick beat publishes the event within seconds anyway.
            await run_in_threadpool(relay.delay)
        except Exception:
            logger.warning("outbox_kick_failed", exc_info=True)


class NoNotifier:
    """For scripts such as the seed, which must not email anyone."""

    def record(self, booking_id: uuid.UUID, event: BookingEvent) -> None:
        return None

    async def flush(self) -> None:
        return None


def get_booking_notifier(session: SessionDep) -> BookingNotifier:
    return OutboxBookingNotifier(session)
