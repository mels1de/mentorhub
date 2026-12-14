import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.pagination import PageParams
from app.modules.reviews.models import Moderation, Review

Comment = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2000, pattern=r"^[^\x00]+$"),
]


class ReviewWrite(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: Comment | None = None


class ReviewRead(BaseModel):
    """Public: no mentee identity, accounts have no display name and emails are personal data."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rating: int
    comment: str | None
    comment_hidden: bool = Field(description="Hidden by moderation; only the author sees it.")
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, review: Review, *, viewer_id: uuid.UUID | None = None) -> Self:
        read = cls.model_validate(review)
        if review.comment_hidden and review.mentee_id != viewer_id:
            read.comment = None
        return read


class ReviewAdminRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    mentor_id: uuid.UUID
    rating: int
    comment: str | None
    moderation: Moderation
    moderation_reason: str | None = Field(description="The problem the AI saw in the comment.")
    created_at: datetime


class ReviewAdminParams(PageParams):
    moderation: Moderation = Moderation.FLAGGED


class ModerationDecision(BaseModel):
    moderation: Literal[Moderation.APPROVED, Moderation.REJECTED]
