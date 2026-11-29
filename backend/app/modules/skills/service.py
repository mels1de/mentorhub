import uuid
from collections.abc import Collection
from typing import Annotated

from fastapi import Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionDep
from app.modules.skills.exceptions import SkillExistsError, SkillNotFoundError
from app.modules.skills.models import Skill
from app.modules.skills.repository import SkillRepository
from app.modules.skills.schemas import SkillCreate, SkillListParams, SkillUpdate
from app.modules.skills.slug import slugify


class SkillService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = SkillRepository(session)

    async def get(self, skill_id: uuid.UUID, *, include_archived: bool = False) -> Skill:
        skill = await self.repo.get(skill_id)
        if skill is None or not (skill.is_active or include_archived):
            raise SkillNotFoundError("Skill not found.")
        return skill

    async def get_many(self, skill_ids: Collection[uuid.UUID]) -> list[Skill]:
        """Existing skills among the ids, archived ones included."""
        return await self.repo.get_many(skill_ids)

    async def page(self, params: SkillListParams) -> tuple[list[Skill], int]:
        return await self.repo.page(params)

    async def create(self, data: SkillCreate) -> Skill:
        slug = slugify(data.name)
        existing = await self.repo.find_by_name_or_slug(data.name, slug)
        if existing is not None:
            raise _exists(existing)
        skill = Skill(name=data.name, slug=slug, category=data.category, is_active=True)
        self.repo.add(skill)
        await self._commit()
        return skill

    async def update(self, skill_id: uuid.UUID, data: SkillUpdate) -> Skill:
        skill = await self.get(skill_id, include_archived=True)
        if data.name is not None:
            existing = await self.repo.find_by_name(data.name)
            if existing is not None and existing.id != skill.id:
                raise _exists(existing)
        # The slug stays as created, so links survive a rename.
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(skill, field, value)
        await self._commit()
        return skill

    async def archive(self, skill_id: uuid.UUID) -> None:
        skill = await self.get(skill_id, include_archived=True)
        skill.is_active = False
        await self._commit()

    async def _commit(self) -> None:
        try:
            await self.session.commit()
        except IntegrityError as exc:
            # A concurrent request took the name or slug after our check.
            await self.session.rollback()
            raise SkillExistsError("A skill with this name already exists.") from exc


def _exists(skill: Skill) -> SkillExistsError:
    hint = "" if skill.is_active else " It is archived: restore it instead."
    return SkillExistsError(f"This name is already used by “{skill.name}”.{hint}")


def get_skill_service(session: SessionDep) -> SkillService:
    return SkillService(session)


SkillServiceDep = Annotated[SkillService, Depends(get_skill_service)]
