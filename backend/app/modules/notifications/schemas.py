import uuid
from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.pagination import CursorParams


@dataclass(frozen=True, slots=True)
class NewNotification:
    user_id: uuid.UUID
    kind: str
    title: str
    body: str
    link: str | None = None
    dedupe_key: str | None = None


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    title: str
    body: str
    link: str | None = Field(description="A path inside the app, e.g. /bookings.")
    read_at: datetime | None
    created_at: datetime


class NotificationListParams(CursorParams):
    unread_only: bool = False


class UnreadCount(BaseModel):
    count: int


class MarkedRead(BaseModel):
    marked: int
