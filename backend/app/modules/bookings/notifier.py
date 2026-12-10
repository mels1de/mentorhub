import uuid

import structlog
from starlette.concurrency import run_in_threadpool

from app.modules.bookings import tasks
from app.modules.bookings.events import BookingEvent, BookingNotifier

logger = structlog.stdlib.get_logger(__name__)


class CeleryBookingNotifier:
    async def booking_changed(self, booking_id: uuid.UUID, event: BookingEvent) -> None:

        try:
            # Only ids travel through the broker: no names, emails or notes in RabbitMQ/Flower.
            await run_in_threadpool(tasks.deliver_booking_event.delay, str(booking_id), event.value)
        except Exception:
            # The booking is committed; a lost email must not turn it into a 500. The
            # transactional outbox (Phase 3) removes this gap.
            logger.exception("booking_email_enqueue_failed", booking_id=str(booking_id))


class NoNotifier:
    """For scripts such as the seed, which must not email anyone."""

    async def booking_changed(self, booking_id: uuid.UUID, event: BookingEvent) -> None:
        return None


def get_booking_notifier() -> BookingNotifier:
    return CeleryBookingNotifier()
