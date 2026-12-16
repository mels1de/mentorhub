import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.modules.chat.models import MAX_MESSAGE_LENGTH, ChatMessage

PREVIEW_LENGTH = 120


class ChatOpen(BaseModel):
    """A mentee opens a chat from a mentor's page; either side from a booking they share."""

    mentor_id: uuid.UUID | None = None
    booking_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def exactly_one(self) -> Self:
        if (self.mentor_id is None) == (self.booking_id is None):
            raise ValueError("Give either mentor_id or booking_id.")
        return self


class ChatMessageWrite(BaseModel):
    body: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=MAX_MESSAGE_LENGTH,
            pattern=r"^[^\x00]+$",
        ),
    ]


class ChatMessageRead(BaseModel):
    id: uuid.UUID
    chat_id: uuid.UUID
    sender_id: uuid.UUID
    mine: bool
    body: str
    created_at: datetime

    @classmethod
    def of(cls, message: ChatMessage, viewer_id: uuid.UUID) -> Self:
        return cls(
            id=message.id,
            chat_id=message.chat_id,
            sender_id=message.sender_id,
            mine=message.sender_id == viewer_id,
            body=message.body,
            created_at=message.created_at,
        )


class ChatLastMessage(BaseModel):
    body: str = Field(description=f"The first {PREVIEW_LENGTH} characters.")
    mine: bool
    created_at: datetime


class ChatRead(BaseModel):
    id: uuid.UUID
    mentor_id: uuid.UUID
    other_name: str = Field(description="The mentor's name, or the mentee's for the mentor.")
    last_message: ChatLastMessage | None
    last_message_at: datetime
    unread: int


class ChatUnread(BaseModel):
    count: int = Field(description="Unread messages in all of the user's chats.")
