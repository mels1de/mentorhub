import uuid

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.mentors.models import MentorProfile
from app.modules.users.models import User


class MentorRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_user(
        self, user_id: uuid.UUID, *, for_update: bool = False
    ) -> MentorProfile | None:
        stmt = _with_skills().where(MentorProfile.user_id == user_id)
        if for_update:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        return await self.session.scalar(stmt)

    async def get_published(self, mentor_id: uuid.UUID) -> MentorProfile | None:
        stmt = (
            _with_skills()
            .join(MentorProfile.user)
            .where(MentorProfile.id == mentor_id, MentorProfile.is_published, User.is_active)
        )
        return await self.session.scalar(stmt)

    def add(self, profile: MentorProfile) -> None:
        self.session.add(profile)


def _with_skills() -> Select[MentorProfile]:
    return select(MentorProfile).options(selectinload(MentorProfile.skills))
