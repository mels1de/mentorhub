import uuid

from fastapi import APIRouter

from app.modules.ai.dependencies import AIQuota
from app.modules.auth.dependencies import CurrentUser
from app.modules.session_notes.schemas import NotesWrite, SessionNotesRead, SummaryWrite
from app.modules.session_notes.service import SessionNotesServiceDep

router = APIRouter(prefix="/bookings/{booking_id}/notes", tags=["session notes"])


@router.get("")
async def read_notes(
    booking_id: uuid.UUID, user: CurrentUser, notes: SessionNotesServiceDep
) -> SessionNotesRead:
    """The mentor sees everything, the mentee only a shared summary."""
    return await notes.read(user, booking_id)


@router.put("", dependencies=[AIQuota])
async def write_notes(
    booking_id: uuid.UUID, user: CurrentUser, data: NotesWrite, notes: SessionNotesServiceDep
) -> SessionNotesRead:
    """Save private notes; the AI drafts a summary from them in the background."""
    return await notes.write(user, booking_id, data)


@router.put("/summary")
async def share_summary(
    booking_id: uuid.UUID, user: CurrentUser, data: SummaryWrite, notes: SessionNotesServiceDep
) -> SessionNotesRead:
    """Share the checked summary with the mentee, or change a shared one."""
    return await notes.share(user, booking_id, data)
