import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, StringConstraints

from app.core.pagination import CursorParams
from app.modules.bookings.models import Booking, BookingStatus, Party

LEAD_TIME = timedelta(hours=1)
BOOKING_HORIZON = timedelta(days=60)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00]+$")]


def _on_quarter_hour(value: datetime) -> datetime:
    # Real UTC offsets are whole quarter hours, so this holds in every zone.
    if value.minute % 15 or value.second or value.microsecond:
        raise ValueError("Sessions start on the quarter hour (:00, :15, :30, :45).")
    return value


class BookingCreate(BaseModel):
    mentor_id: uuid.UUID
    start: Annotated[AwareDatetime, AfterValidator(_on_quarter_hour)]
    duration_minutes: int = Field(ge=30, le=120, multiple_of=30)
    note: Annotated[Text, Field(max_length=1000)] | None = Field(
        None, description="What the mentee wants to discuss."
    )


class BookingReason(BaseModel):
    reason: Annotated[Text, Field(max_length=500)] | None = None


class MentorSummary(BaseModel):
    id: uuid.UUID
    display_name: str


class BookingRead(BaseModel):
    id: uuid.UUID
    mentor: MentorSummary
    mentee_id: uuid.UUID
    start: datetime
    end: datetime
    duration_minutes: int
    status: BookingStatus
    price: Decimal = Field(description="USD, fixed when the booking was made.")
    note: str | None
    cancelled_by: Party | None
    cancel_reason: str | None
    created_at: datetime

    @classmethod
    def of(cls, booking: Booking) -> Self:
        start, end = booking.start, booking.end
        return cls(
            id=booking.id,
            mentor=MentorSummary(id=booking.mentor.id, display_name=booking.mentor.display_name),
            mentee_id=booking.mentee_id,
            start=start,
            end=end,
            duration_minutes=int((end - start).total_seconds() // 60),
            status=booking.status,
            price=booking.price,
            note=booking.note,
            cancelled_by=booking.cancelled_by,
            cancel_reason=booking.cancel_reason,
            created_at=booking.created_at,
        )


class Period(StrEnum):
    UPCOMING = "upcoming"
    PAST = "past"


class BookingListParams(CursorParams):
    period: Period = Field(
        Period.UPCOMING, description="upcoming: not ended yet, soonest first; past: latest first."
    )
    status: list[BookingStatus] = Field([], description="Any of these; empty = all.")
