from enum import StrEnum

from sqlalchemy import Enum, Text, true
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class SkillCategory(StrEnum):
    LANGUAGE = "language"
    FRONTEND = "frontend"
    BACKEND = "backend"
    MOBILE = "mobile"
    DATA = "data"
    AI_ML = "ai_ml"
    DEVOPS = "devops"
    DESIGN = "design"
    MANAGEMENT = "management"
    SOFT_SKILLS = "soft_skills"
    OTHER = "other"


class Skill(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "skills"

    name: Mapped[str] = mapped_column(CITEXT, unique=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    category: Mapped[SkillCategory] = mapped_column(
        Enum(
            SkillCategory,
            name="category",
            native_enum=False,
            create_constraint=True,
            length=32,
            values_callable=lambda categories: [category.value for category in categories],
        ),
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
