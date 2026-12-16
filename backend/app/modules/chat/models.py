import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.mentors.models import MentorProfile
from app.modules.users.models import User

MAX_MESSAGE_LENGTH = 2000


class Chat(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One thread per mentor and mentee, whatever number of sessions they have."""

    __tablename__ = "chats"
    __table_args__ = (
        UniqueConstraint("mentor_id", "mentee_id"),
        Index("ix_chats_mentor_id_last_message_at", "mentor_id", "last_message_at"),
        Index("ix_chats_mentee_id_last_message_at", "mentee_id", "last_message_at"),
    )

    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mentor_profiles.id", ondelete="CASCADE")
    )
    mentee_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    last_message_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Messages created after this moment are unread for that side.
    mentor_read_at: Mapped[datetime | None]
    mentee_read_at: Mapped[datetime | None]

    mentor: Mapped[MentorProfile] = relationship(lazy="raise")
    mentee: Mapped[User] = relationship(lazy="raise")


class ChatMessage(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint(
            f"char_length(body) BETWEEN 1 AND {MAX_MESSAGE_LENGTH}", name="body_length"
        ),
        Index("ix_chat_messages_chat_id_created_at_id", "chat_id", "created_at", "id"),
    )

    chat_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"))
    sender_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    body: Mapped[str] = mapped_column(Text)
    # The clock at the INSERT, not at the start of the transaction: it runs after the
    # chat row is locked, so times in one chat follow the order of sending.
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
