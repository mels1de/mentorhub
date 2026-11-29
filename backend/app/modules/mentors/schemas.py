import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.modules.mentors.images import ImageType
from app.modules.skills.schemas import SkillRead

MAX_SKILLS = 15
MAX_AVATAR_BYTES = 2 * 1024 * 1024

# Postgres text can't hold NUL; single-line fields take no control characters at all.
Line = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00-\x1f\x7f]+$"),
]
Paragraphs = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00]+$")
]

# Always two decimals, so a response right after saving equals a later read from the database.
Rate = Annotated[
    Decimal,
    Field(ge=0, max_digits=8, decimal_places=2),
    AfterValidator(lambda rate: rate.quantize(Decimal("0.01"))),
]


class MentorProfileWrite(BaseModel):
    display_name: Annotated[Line, Field(max_length=80)]
    headline: Annotated[Line, Field(max_length=120)]
    bio: Annotated[Paragraphs, Field(max_length=4000)]
    hourly_rate: Rate = Field(description="USD per hour.")
    years_of_experience: int = Field(ge=0, le=60)
    skill_ids: set[uuid.UUID] = Field(min_length=1, max_length=MAX_SKILLS)


class MentorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    display_name: str
    headline: str
    bio: str
    hourly_rate: Decimal
    years_of_experience: int
    skills: list[SkillRead]
    created_at: datetime
    avatar_url: str | None = Field(None, description="Presigned, valid for a limited time.")


class OwnMentorRead(MentorRead):
    is_published: bool


class AvatarUploadRequest(BaseModel):
    content_type: ImageType
    content_length: int = Field(ge=1, le=MAX_AVATAR_BYTES)


class AvatarUpload(BaseModel):
    upload_id: uuid.UUID
    url: str = Field(description="PUT the file here, with exactly these headers.")
    headers: dict[str, str]


class AvatarConfirm(BaseModel):
    upload_id: uuid.UUID
