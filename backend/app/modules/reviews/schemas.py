import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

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
    created_at: datetime
    updated_at: datetime
