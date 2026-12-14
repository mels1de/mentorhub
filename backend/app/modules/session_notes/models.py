import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Text, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class NotesStatus(StrEnum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


class SessionNotes(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The mentor's private notes and the summary made from them for the mentee."""

    __tablename__ = "session_notes"
    __table_args__ = (
        CheckConstraint("shared_at IS NULL OR summary IS NOT NULL", name="shared_has_summary"),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), unique=True
    )
    notes: Mapped[str] = mapped_column(Text)
    status: Mapped[NotesStatus] = mapped_column(
        Enum(
            NotesStatus,
            name="session_notes_status",
            native_enum=False,
            create_constraint=True,
            length=16,
            values_callable=lambda members: [m.value for m in members],
        ),
        default=NotesStatus.PENDING,
    )
    # A draft by the AI until the mentor has read it and shared it.
    summary: Mapped[str | None] = mapped_column(Text)
    action_items: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default=text("'{}'")
    )
    shared_at: Mapped[datetime | None]
