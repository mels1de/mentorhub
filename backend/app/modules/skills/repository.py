import uuid
from collections.abc import Collection

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.pagination import paginate_offset
from app.modules.skills.models import Skill
from app.modules.skills.schemas import SkillListParams


class SkillRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, skill_id: uuid.UUID) -> Skill | None:
        return await self.session.get(Skill, skill_id)

    async def get_many(self, skill_ids: Collection[uuid.UUID]) -> list[Skill]:
        stmt = select(Skill).where(Skill.id.in_(skill_ids)).order_by(Skill.name)
        return list((await self.session.scalars(stmt)).all())

    async def find_by_name(self, name: str) -> Skill | None:
        return await self.session.scalar(select(Skill).where(Skill.name == name))

    async def find_by_name_or_slug(self, name: str, slug: str) -> Skill | None:
        stmt = select(Skill).where(or_(Skill.name == name, Skill.slug == slug)).limit(1)
        return await self.session.scalar(stmt)

    def add(self, skill: Skill) -> None:
        self.session.add(skill)

    async def page(self, params: SkillListParams) -> tuple[list[Skill], int]:
        # name is unique, so the order is deterministic without a tie-breaker.
        stmt = select(Skill).order_by(Skill.name)
        if not params.include_archived:
            stmt = stmt.where(Skill.is_active)
        if params.category is not None:
            stmt = stmt.where(Skill.category == params.category)
        if params.q:
            stmt = stmt.where(Skill.name.icontains(params.q, autoescape=True))
        return await paginate_offset(self.session, stmt, params)
