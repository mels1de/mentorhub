import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.core.pagination import PageParams
from app.modules.skills.models import SkillCategory

NAME_CHARS = r"[A-Za-z0-9 .+#/&()'-]"

SkillName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=64,
        # At least one letter or digit, otherwise the slug would be empty.
        pattern=rf"^{NAME_CHARS}*[A-Za-z0-9]{NAME_CHARS}*$",
    ),
    AfterValidator(lambda name: " ".join(name.split())),
]


class SkillCreate(BaseModel):
    name: SkillName
    category: SkillCategory


class SkillUpdate(BaseModel):
    """Omitted fields stay unchanged; an explicit `null` is rejected."""

    name: SkillName | None = None
    category: SkillCategory | None = None
    is_active: bool | None = Field(None, description="`true` restores an archived skill.")

    @model_validator(mode="after")
    def reject_null(self) -> Self:
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Fields can be omitted but not null.")
        return self


class SkillRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    category: SkillCategory
    is_active: bool
    created_at: datetime


class SkillListParams(PageParams):
    # Postgres text can't hold NUL, so control characters are rejected here instead of a 500.
    q: str | None = Field(
        None,
        max_length=64,
        pattern=r"^[^\x00-\x1f]*$",
        description="Case-insensitive substring of the name.",
    )
    category: SkillCategory | None = None
    include_archived: bool = Field(False, description="Admins only.")
