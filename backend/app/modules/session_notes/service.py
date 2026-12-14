import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import PermissionDeniedError
from app.db.session import SessionDep
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.bookings.service import BookingService, BookingServiceDep
from app.modules.notifications.schemas import NewNotification
from app.modules.notifications.service import NotificationService
from app.modules.session_notes.exceptions import (
    NotesNotAllowedError,
    NotesNotFoundError,
    NotesSharedError,
)
from app.modules.session_notes.models import NotesStatus, SessionNotes
from app.modules.session_notes.schemas import NotesWrite, SessionNotesRead, SummaryWrite
from app.modules.users.models import User
from app.outbox import relay as outbox
from app.outbox.kick import Kick, KickDep

TOPIC = "session_notes"


class SessionNotesService:
    def __init__(self, session: AsyncSession, bookings: BookingService, kick: Kick) -> None:
        self.session = session
        self.bookings = bookings
        self.kick = kick

    async def read(self, user: User, booking_id: uuid.UUID) -> SessionNotesRead:
        booking = await self.bookings.get(user, booking_id)
        notes = await self._find(booking_id)
        for_mentor = booking.mentor.user_id == user.id
        # The same answer for "none" and "not shared": a draft is not the mentee's business.
        if notes is None or not (for_mentor or notes.shared_at):
            raise NotesNotFoundError("There are no notes for this session.")
        return SessionNotesRead.of(notes, for_mentor=for_mentor)

    async def write(self, user: User, booking_id: uuid.UUID, data: NotesWrite) -> SessionNotesRead:
        """Save the notes and have a draft of the summary written from them."""
        await self._taught(user, booking_id)
        values: dict[str, Any] = {
            "notes": data.notes,
            "status": NotesStatus.PENDING,
            "summary": None,
            "action_items": [],
        }
        notes = await self.session.scalar(
            insert(SessionNotes)
            .values(id=uuid.uuid7(), booking_id=booking_id, **values)
            .on_conflict_do_update(
                index_elements=[SessionNotes.booking_id],
                set_=values,
                # Otherwise the mentee would see a draft that nobody has read.
                where=SessionNotes.shared_at.is_(None),
            )
            .returning(SessionNotes)
            .execution_options(populate_existing=True)
        )
        if notes is None:
            raise NotesSharedError("The summary is already shared. Change the summary instead.")
        outbox.add(self.session, TOPIC, {"notes_id": str(notes.id)})
        await self.session.commit()
        await self.kick()
        return SessionNotesRead.of(notes, for_mentor=True)

    async def share(
        self, user: User, booking_id: uuid.UUID, data: SummaryWrite
    ) -> SessionNotesRead:
        """Show the summary to the mentee, in the words the mentor has approved."""
        booking = await self._taught(user, booking_id)
        notes = await self._find(booking_id, for_update=True)
        if notes is None:
            raise NotesNotFoundError("Write the notes first.")
        notes.summary, notes.action_items = data.summary, data.action_items
        notes.status = NotesStatus.READY
        notes.shared_at = notes.shared_at or datetime.now(UTC)
        await NotificationService(self.session).add(
            NewNotification(
                user_id=booking.mentee_id,
                kind="session_summary",
                title="Your session has a summary",
                body=f"{booking.mentor.display_name} shared what you discussed and what is next.",
                link="/bookings?period=past",
                dedupe_key=f"session_summary:{notes.id}",
            )
        )
        await self.session.commit()
        return SessionNotesRead.of(notes, for_mentor=True)

    async def _taught(self, user: User, booking_id: uuid.UUID) -> Booking:
        booking = await self.bookings.get(user, booking_id)
        if booking.mentor.user_id != user.id:
            raise PermissionDeniedError("Only the mentor writes notes.")
        if booking.status is not BookingStatus.COMPLETED:
            raise NotesNotAllowedError("Notes can be written only for a completed session.")
        return booking

    async def _find(
        self, booking_id: uuid.UUID, *, for_update: bool = False
    ) -> SessionNotes | None:
        stmt = select(SessionNotes).where(SessionNotes.booking_id == booking_id)
        return await self.session.scalar(stmt.with_for_update() if for_update else stmt)


def get_session_notes_service(
    session: SessionDep, bookings: BookingServiceDep, kick: KickDep
) -> SessionNotesService:
    return SessionNotesService(session, bookings, kick)


SessionNotesServiceDep = Annotated[SessionNotesService, Depends(get_session_notes_service)]
