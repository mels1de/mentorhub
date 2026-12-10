import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.pagination import CursorPage
from app.modules.auth.dependencies import CurrentUser, MenteeUser
from app.modules.availability.schemas import MentorAvailability, WindowsQuery
from app.modules.bookings.schemas import (
    BookingCreate,
    BookingListParams,
    BookingRead,
    BookingReason,
)
from app.modules.bookings.service import BookingServiceDep
from app.modules.bookings.states import Action

router = APIRouter(tags=["bookings"])


@router.get("/mentors/{mentor_id}/free-time")
async def read_free_time(
    mentor_id: uuid.UUID,
    query: Annotated[WindowsQuery, Query()],
    bookings: BookingServiceDep,
) -> MentorAvailability:
    """Bookable time of a published mentor in [start, end) (≤ 62 days), in UTC.

    Working hours minus active bookings, from one hour ahead up to 60 days ahead.
    Bounded by the range instead of paginated: one response is one calendar view.
    """
    return await bookings.free_time(mentor_id, query)


@router.post("/bookings", status_code=status.HTTP_201_CREATED)
async def create_booking(
    user: MenteeUser, data: BookingCreate, bookings: BookingServiceDep
) -> BookingRead:
    """Request a session; it holds the time while pending, until the mentor answers."""
    return BookingRead.of(await bookings.create(user, data))


@router.get("/bookings")
async def list_bookings(
    user: CurrentUser,
    params: Annotated[BookingListParams, Query()],
    bookings: BookingServiceDep,
) -> CursorPage[BookingRead]:
    """The caller's bookings: as the mentee, or on the caller's mentor profile."""
    return await bookings.page(user, params)


@router.get("/bookings/{booking_id}")
async def read_booking(
    booking_id: uuid.UUID, user: CurrentUser, bookings: BookingServiceDep
) -> BookingRead:
    return BookingRead.of(await bookings.get(user, booking_id))


@router.post("/bookings/{booking_id}/confirm")
async def confirm_booking(
    booking_id: uuid.UUID, user: CurrentUser, bookings: BookingServiceDep
) -> BookingRead:
    return BookingRead.of(await bookings.act(user, booking_id, Action.CONFIRM))


@router.post("/bookings/{booking_id}/decline")
async def decline_booking(
    booking_id: uuid.UUID, user: CurrentUser, data: BookingReason, bookings: BookingServiceDep
) -> BookingRead:
    return BookingRead.of(await bookings.act(user, booking_id, Action.DECLINE, data.reason))


@router.post("/bookings/{booking_id}/cancel")
async def cancel_booking(
    booking_id: uuid.UUID, user: CurrentUser, data: BookingReason, bookings: BookingServiceDep
) -> BookingRead:
    return BookingRead.of(await bookings.act(user, booking_id, Action.CANCEL, data.reason))


@router.post("/bookings/{booking_id}/complete")
async def complete_booking(
    booking_id: uuid.UUID, user: CurrentUser, bookings: BookingServiceDep
) -> BookingRead:
    return BookingRead.of(await bookings.act(user, booking_id, Action.COMPLETE))
