import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import Depends
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, PermissionDeniedError
from app.core.pagination import CursorPage
from app.db.errors import violated_constraint
from app.db.session import SessionDep
from app.modules.availability.schemas import AvailableWindow, MentorAvailability, WindowsQuery
from app.modules.availability.service import AvailabilityService, AvailabilityServiceDep
from app.modules.availability.slots import Interval, subtract
from app.modules.bookings.events import BookingEvent, BookingNotifier
from app.modules.bookings.exceptions import (
    BookingNotFoundError,
    BookingStateError,
    BookingTimeError,
    MenteeBusyError,
    SlotTakenError,
    SlotUnavailableError,
)
from app.modules.bookings.models import Booking, BookingStatus, Party
from app.modules.bookings.notifier import NoNotifier, get_booking_notifier
from app.modules.bookings.repository import BookingRepository
from app.modules.bookings.schemas import (
    BOOKING_HORIZON,
    LEAD_TIME,
    BookingCreate,
    BookingListParams,
    BookingRead,
)
from app.modules.bookings.states import (
    Action,
    Actor,
    WrongActorError,
    WrongStateError,
    WrongTimeError,
    apply,
)
from app.modules.bookings.stats import BookingStats
from app.modules.mentors.exceptions import MentorNotFoundError
from app.modules.mentors.service import MentorService, MentorServiceDep
from app.modules.users.models import User, UserRole

EVENTS = {
    Action.CONFIRM: BookingEvent.CONFIRMED,
    Action.DECLINE: BookingEvent.DECLINED,
    Action.CANCEL: BookingEvent.CANCELLED,
    Action.COMPLETE: BookingEvent.COMPLETED,
}

CONFLICTS: dict[str, tuple[type[AppError], str]] = {
    "ex_bookings_mentor_slot": (SlotTakenError, "The mentor is already booked at this time."),
    "ex_bookings_mentee_slot": (MenteeBusyError, "You already have a session at this time."),
}


class BookingService:
    def __init__(
        self,
        session: AsyncSession,
        mentors: MentorService,
        availability: AvailabilityService,
        notifier: BookingNotifier | None = None,
    ) -> None:
        self.session = session
        self.repo = BookingRepository(session)
        self.mentors = mentors
        self.availability = availability
        self.notifier = notifier or NoNotifier()

    async def free_time(self, mentor_id: uuid.UUID, query: WindowsQuery) -> MentorAvailability:
        """Working hours minus active bookings, limited to what can be booked now."""
        profile = await self.mentors.get_published(mentor_id)
        now = _now()
        start = max(query.start, now + LEAD_TIME)
        end = min(query.end, now + BOOKING_HORIZON)
        windows: list[Interval] = []
        if start < end:
            hours = await self.availability.working_hours(profile, start, end)
            windows = subtract(hours, await self.repo.busy(profile.id, start, end))
        return MentorAvailability(
            timezone=profile.timezone,
            windows=[AvailableWindow(start=w.start, end=w.end) for w in windows],
        )

    async def create(self, user: User, data: BookingCreate) -> Booking:
        profile = await self.mentors.get_published(data.mentor_id)
        start = data.start.astimezone(UTC)
        end = start + timedelta(minutes=data.duration_minutes)
        now = _now()
        if not now + LEAD_TIME <= start <= now + BOOKING_HORIZON:
            raise SlotUnavailableError(
                "Book at least an hour ahead and at most 60 days ahead.",
            )
        # Fully inside one window: expanding exactly [start, end) gives back that one interval.
        if await self.availability.working_hours(profile, start, end) != [Interval(start, end)]:
            raise SlotUnavailableError("The mentor doesn't work at this time.")

        booking = Booking(
            id=uuid.uuid7(),  # known before the INSERT, so the event can name it
            mentor_id=profile.id,
            mentee_id=user.id,
            slot=Range(start, end),
            status=BookingStatus.PENDING,
            price=(profile.hourly_rate * data.duration_minutes / 60).quantize(Decimal("0.01")),
            note=data.note,
        )
        booking.mentor = profile
        self.repo.add(booking)
        self.notifier.record(booking.id, BookingEvent.REQUESTED)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            # Overlaps are checked by exclusion constraints, so concurrent requests can't both win.
            await self.session.rollback()
            conflict = CONFLICTS.get(violated_constraint(exc) or "")
            if conflict is None:
                raise
            error, message = conflict
            raise error(message) from exc
        await self.notifier.flush()
        return booking

    async def stats(
        self, *, mentor_id: uuid.UUID | None = None, mentee_id: uuid.UUID | None = None
    ) -> BookingStats:
        return await self.repo.stats(_now(), mentor_id=mentor_id, mentee_id=mentee_id)

    async def page(self, user: User, params: BookingListParams) -> CursorPage[BookingRead]:
        if user.role is UserRole.MENTOR:
            try:
                profile = await self.mentors.get_own(user)
            except MentorNotFoundError:
                return CursorPage(items=[], next_cursor=None, has_more=False)
            items, cursor = await self.repo.page(mentor_id=profile.id, params=params, now=_now())
        elif user.role is UserRole.MENTEE:
            items, cursor = await self.repo.page(mentee_id=user.id, params=params, now=_now())
        else:
            raise PermissionDeniedError("Only mentors and mentees have bookings.")
        return CursorPage(
            items=[BookingRead.of(b) for b in items], next_cursor=cursor, has_more=bool(cursor)
        )

    async def get(self, user: User, booking_id: uuid.UUID) -> Booking:
        booking = await self.repo.get(booking_id)
        if booking is None or _actor(user, booking) is None:
            # 404, not 403: other people's bookings don't exist as far as the caller can tell.
            raise BookingNotFoundError("Booking not found.")
        return booking

    async def act(
        self, user: User, booking_id: uuid.UUID, action: Action, reason: str | None = None
    ) -> Booking:
        # The row lock makes "mentor confirms" and "mentee cancels" at once run one after the other.
        booking = await self.repo.get(booking_id, for_update=True)
        actor = _actor(user, booking) if booking else None
        if booking is None or actor is None:
            raise BookingNotFoundError("Booking not found.")
        try:
            status = apply(
                booking.status, action, actor, start=booking.start, end=booking.end, now=_now()
            )
        except WrongStateError as exc:
            raise BookingStateError(str(exc)) from exc
        except WrongActorError as exc:
            raise PermissionDeniedError(str(exc)) from exc
        except WrongTimeError as exc:
            raise BookingTimeError(str(exc)) from exc

        booking.status = status
        if status is BookingStatus.CANCELLED:
            booking.cancelled_by = Party(actor)
            booking.cancel_reason = reason
        if event := EVENTS.get(action):
            self.notifier.record(booking.id, event)
        await self.session.commit()
        await self.notifier.flush()
        return booking


def _actor(user: User, booking: Booking) -> Actor | None:
    if booking.mentee_id == user.id:
        return Actor.MENTEE
    if booking.mentor.user_id == user.id:
        return Actor.MENTOR
    return None


def _now() -> datetime:
    return datetime.now(UTC)


def get_booking_service(
    session: SessionDep,
    mentors: MentorServiceDep,
    availability: AvailabilityServiceDep,
    notifier: Annotated[BookingNotifier, Depends(get_booking_notifier)],
) -> BookingService:
    return BookingService(session, mentors, availability, notifier)


BookingServiceDep = Annotated[BookingService, Depends(get_booking_service)]
