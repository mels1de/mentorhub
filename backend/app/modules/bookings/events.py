from enum import StrEnum


class BookingEvent(StrEnum):
    REQUESTED = "requested"  # -> mentor
    CONFIRMED = "confirmed"  # -> mentee
    DECLINED = "declined"  # -> mentee
    CANCELLED = "cancelled"  # -> the other side
    COMPLETED = "completed"  # -> mentee, asking for a review
