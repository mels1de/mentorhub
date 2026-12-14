import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, Field, StringConstraints

from app.modules.session_notes.models import NotesStatus, SessionNotes
from app.modules.session_notes.summary import MAX_ITEMS, Line


class NotesWrite(BaseModel):
    notes: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=20, max_length=5000, pattern=r"^[^\x00]+$"
        ),
    ]


class SummaryWrite(BaseModel):
    summary: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=2000, pattern=r"^[^\x00]+$"
        ),
    ]
    action_items: list[Line] = Field([], max_length=MAX_ITEMS)


class SessionNotesRead(BaseModel):
    booking_id: uuid.UUID
    notes: str | None = Field(description="The mentor's own notes; null for the mentee.")
    status: NotesStatus
    summary: str | None
    action_items: list[str]
    shared_at: datetime | None

    @classmethod
    def of(cls, notes: SessionNotes, *, for_mentor: bool) -> Self:
        return cls(
            booking_id=notes.booking_id,
            notes=notes.notes if for_mentor else None,
            status=notes.status,
            summary=notes.summary,
            action_items=notes.action_items,
            shared_at=notes.shared_at,
        )
