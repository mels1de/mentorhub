import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.core.pagination import PageParams
from app.modules.leads.classification import Intent, Topic

CONSENT_VERSION = "2026-12"

Line = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00-\x1f\x7f]+$")
]
Utm = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None


class LeadCreate(BaseModel):
    name: Annotated[Line, Field(max_length=80)]
    email: EmailStr
    goal: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)
    ] = Field(description="What the person wants to learn or achieve.")
    consent: Literal[True] = Field(description="Agreement to be emailed about mentoring.")
    utm_source: Utm = None
    utm_medium: Utm = None
    utm_campaign: Utm = None


class LeadReceived(BaseModel):
    status: Literal["received"] = "received"


class Unsubscribe(BaseModel):
    lead: uuid.UUID
    token: Annotated[str, StringConstraints(min_length=32, max_length=64)]


class LeadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    goal: str
    utm_source: str | None
    utm_medium: str | None
    utm_campaign: str | None
    consent_at: datetime
    topic: Topic | None = Field(description="What they want to learn, sorted by the AI.")
    intent: Intent | None = Field(description="How close they are to booking, by the AI.")
    followups_sent: int
    unsubscribed_at: datetime | None
    created_at: datetime


class LeadListParams(PageParams):
    q: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = Field(
        None, description="Part of the name or email."
    )
    intent: Intent | None = None
