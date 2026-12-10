import uuid
from datetime import datetime

from sqlalchemy import Select, func, select, update
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, joinedload

from app.core.pagination import CursorParams
from app.db.pagination import paginate_keyset
from app.modules.availability.slots import Interval
from app.modules.bookings.models import ACTIVE_STATUSES, Booking, BookingStatus
from app.modules.bookings.schemas import BookingListParams, Period


class BookingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, booking_id: uuid.UUID, *, for_update: bool = False) -> Booking | None:
        stmt = _with_mentor().where(Booking.id == booking_id)
        if for_update:
            # OF bookings: lock the booking row only, not the joined mentor profile.
            stmt = stmt.with_for_update(of=Booking).execution_options(populate_existing=True)
        return await self.session.scalar(stmt)

    def add(self, booking: Booking) -> None:
        self.session.add(booking)

    async def busy(self, mentor_id: uuid.UUID, start: datetime, end: datetime) -> list[Interval]:
        stmt = select(Booking.slot).where(
            Booking.mentor_id == mentor_id,
            Booking.status.in_(ACTIVE_STATUSES),
            Booking.slot.overlaps(Range(start, end)),
        )
        return [
            Interval(slot.lower, slot.upper)
            for slot in await self.session.scalars(stmt)
            if slot.lower is not None and slot.upper is not None
        ]

    async def page(
        self,
        *,
        mentor_id: uuid.UUID | None = None,
        mentee_id: uuid.UUID | None = None,
        params: BookingListParams,
        now: datetime,
    ) -> tuple[list[Booking], str | None]:
        stmt = _with_mentor()
        if mentor_id is not None:
            stmt = stmt.where(Booking.mentor_id == mentor_id)
        if mentee_id is not None:
            stmt = stmt.where(Booking.mentee_id == mentee_id)
        if params.status:
            stmt = stmt.where(Booking.status.in_(params.status))
        ends_at = func.upper(Booking.slot)
        past = params.period is Period.PAST
        stmt = stmt.where(ends_at <= now if past else ends_at > now)
        return await paginate_keyset(
            self.session,
            stmt,
            CursorParams(cursor=params.cursor, limit=params.limit),
            order_by=[Booking.starts_at, Booking.id],
            descending=past,
        )

    async def expire_pending(self, now: datetime) -> list[uuid.UUID]:
        """pending -> expired once the start has passed (the system move in states.py)."""
        stmt = (
            update(Booking)
            .where(Booking.status == BookingStatus.PENDING, Booking.starts_at <= now)
            .values(status=BookingStatus.EXPIRED)
            .returning(Booking.id)
            .execution_options(synchronize_session=False)
        )
        return list((await self.session.scalars(stmt)).all())

    async def complete_ended(self, cutoff: datetime) -> list[uuid.UUID]:
        """confirmed -> completed for sessions that ended before `cutoff`."""
        stmt = (
            update(Booking)
            .where(Booking.status == BookingStatus.CONFIRMED, func.upper(Booking.slot) <= cutoff)
            .values(status=BookingStatus.COMPLETED)
            .returning(Booking.id)
            .execution_options(synchronize_session=False)
        )
        return list((await self.session.scalars(stmt)).all())

    async def claim_reminders(
        self, mark: InstrumentedAttribute[datetime | None], *, after: datetime, until: datetime
    ) -> list[uuid.UUID]:
        """Mark confirmed sessions starting in (after, until] as reminded and return them.

        SKIP LOCKED: two concurrent runs split the rows instead of both claiming them, so
        every reminder is claimed exactly once.
        """
        due = (
            select(Booking.id)
            .where(
                Booking.status == BookingStatus.CONFIRMED,
                Booking.starts_at > after,
                Booking.starts_at <= until,
                mark.is_(None),
            )
            .with_for_update(skip_locked=True)
        )
        stmt = (
            update(Booking)
            .where(Booking.id.in_(due))
            .values({mark.key: func.now()})
            .returning(Booking.id)
            .execution_options(synchronize_session=False)
        )
        return list((await self.session.scalars(stmt)).all())


def _with_mentor() -> Select[Booking]:
    return select(Booking).options(joinedload(Booking.mentor, innerjoin=True))
