import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.ai.models import PlanStatus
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


class ChatRequest(BaseModel):
    question: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=2, max_length=1000, pattern=r"^[^\x00]+$"
        ),
    ] = Field(examples=["How do I cancel a session?"])
    conversation_id: uuid.UUID | None = Field(None, description="Omit to start a new one.")


class Source(BaseModel):
    number: int = Field(description="The [n] used in the answer.")
    title: str
    content: str


class TurnRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    position: int
    question: str
    answer: str
    sources: list[Source] = Field(description="Only those the answer cites.")
    created_at: datetime


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    updated_at: datetime


class ConversationDetail(ConversationRead):
    turns: list[TurnRead] = Field(description="Oldest first, at most 50.")


class AnswerDelta(BaseModel):
    type: Literal["delta"] = "delta"
    text: str


class AnswerDone(BaseModel):
    type: Literal["done"] = "done"
    conversation_id: uuid.UUID
    turn: TurnRead


class AnswerFailed(BaseModel):
    type: Literal["failed"] = "failed"
    detail: str


ChatEvent = Annotated[AnswerDelta | AnswerDone | AnswerFailed, Field(discriminator="type")]


PLAN_WEEKS = 8
type Level = Literal["beginner", "intermediate", "advanced"]


class PlanWeek(BaseModel):
    topic: str = Field(min_length=3, max_length=150)
    tasks: list[Annotated[str, Field(min_length=3, max_length=300)]] = Field(
        min_length=2, max_length=3
    )
    result: str = Field(min_length=3, max_length=300)


class PlanDraft(BaseModel):
    """What the model has to return. Anything else counts as a failed answer."""

    weeks: list[PlanWeek] = Field(min_length=PLAN_WEEKS, max_length=PLAN_WEEKS)


class PlanRequest(BaseModel):
    goal: Goal
    level: Level = "beginner"
    hours_per_week: int = Field(5, ge=1, le=40)


class PlanSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    goal: str
    level: Level
    hours_per_week: int
    status: PlanStatus
    done_weeks: list[int] = Field(description="Numbers of finished weeks, 1 to 8.")
    created_at: datetime


class PlanRead(PlanSummary):
    weeks: list[PlanWeek] | None = Field(description="Eight weeks, or null until it is ready.")


class WeekUpdate(BaseModel):
    done: bool
