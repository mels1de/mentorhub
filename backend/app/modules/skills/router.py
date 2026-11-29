import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.exceptions import PermissionDeniedError
from app.core.pagination import Page
from app.modules.auth.dependencies import AdminUser, OptionalUser
from app.modules.auth.exceptions import InvalidTokenError
from app.modules.skills.schemas import SkillCreate, SkillListParams, SkillRead, SkillUpdate
from app.modules.skills.service import SkillServiceDep
from app.modules.users.models import UserRole

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get("")
async def list_skills(
    skills: SkillServiceDep, user: OptionalUser, params: Annotated[SkillListParams, Query()]
) -> Page[SkillRead]:
    if params.include_archived:
        if user is None:
            raise InvalidTokenError("Not authenticated.")
        if user.role is not UserRole.ADMIN:
            raise PermissionDeniedError("Only admins can list archived skills.")
    items, total = await skills.page(params)
    return Page.create([SkillRead.model_validate(s) for s in items], total, params)


@router.get("/{skill_id}")
async def read_skill(skill_id: uuid.UUID, skills: SkillServiceDep, user: OptionalUser) -> SkillRead:
    is_admin = user is not None and user.role is UserRole.ADMIN
    return SkillRead.model_validate(await skills.get(skill_id, include_archived=is_admin))


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_skill(_: AdminUser, data: SkillCreate, skills: SkillServiceDep) -> SkillRead:
    return SkillRead.model_validate(await skills.create(data))


@router.patch("/{skill_id}")
async def update_skill(
    _: AdminUser, skill_id: uuid.UUID, data: SkillUpdate, skills: SkillServiceDep
) -> SkillRead:
    return SkillRead.model_validate(await skills.update(skill_id, data))


@router.delete("/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_skill(_: AdminUser, skill_id: uuid.UUID, skills: SkillServiceDep) -> None:
    """Archive the skill. Existing references stay valid; `PATCH is_active=true` restores it."""
    await skills.archive(skill_id)
