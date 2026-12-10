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
    """Two phases, so the event is stored with the change and sent only if it commits."""

    def record(self, booking_id: uuid.UUID, event: BookingEvent) -> None:
        """Inside the transaction, before the commit."""
        ...

    async def flush(self) -> None:
        """After the commit: get the recorded events on their way."""
        ...
