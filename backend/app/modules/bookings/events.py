import uuid
from enum import StrEnum
from typing import Protocol


class BookingEvent(StrEnum):
    REQUESTED = "requested"  # -> mentor
    CONFIRMED = "confirmed"  # -> mentee
    DECLINED = "declined"  # -> mentee
    CANCELLED = "cancelled"  # -> the other side
    COMPLETED = "completed"  # -> mentee, asking for a review
    EXPIRED = "expired"  # -> mentee: the mentor didn't answer before the start
    REMINDER_24H = "reminder_24h"  # -> both
    REMINDER_1H = "reminder_1h"  # -> both


class BookingNotifier(Protocol):
    """Called after a booking change is committed; tests use a fake that records the calls."""

    async def booking_changed(self, booking_id: uuid.UUID, event: BookingEvent) -> None: ...
