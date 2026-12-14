import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.modules.mentors.schemas import MentorCard, Rate

Goal = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=10, max_length=1000, pattern=r"^[^\x00]+$"),
]


class MatchRequest(BaseModel):
    goal: Goal = Field(examples=["I know Python basics and want my first backend job."])
    max_price: Rate | None = None


class MatchesFound(BaseModel):
    type: Literal["matches"] = "matches"
    mentors: list[MentorCard]


class MatchExplained(BaseModel):
    type: Literal["reason"] = "reason"
    mentor_id: uuid.UUID
    reason: str | None = Field(description="Written by the AI; null if it was unavailable.")


MatchEvent = Annotated[MatchesFound | MatchExplained, Field(discriminator="type")]
