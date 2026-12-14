import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.pagination import Page
from app.core.rate_limit import rate_limit
from app.modules.auth.dependencies import MentorUser
from app.modules.mentors.models import MentorProfile
from app.modules.mentors.schemas import (
    AvatarConfirm,
    AvatarUpload,
    AvatarUploadRequest,
    MapPoints,
    MentorCard,
    MentorFilters,
    MentorProfileWrite,
    MentorRead,
    MentorSearchParams,
    OwnMentorRead,
)
from app.modules.mentors.service import MentorService, MentorServiceDep

router = APIRouter(prefix="/mentors", tags=["mentors"])

LIMIT_UPLOAD = Depends(rate_limit("avatar", limit=20, window=timedelta(hours=1)))


async def _own(profile: MentorProfile, mentors: MentorService) -> OwnMentorRead:
    read = OwnMentorRead.model_validate(profile)
    read.avatar_url = await mentors.avatar_url(profile)
    return read


@router.get("")
async def search_mentors(
    params: Annotated[MentorSearchParams, Query()], mentors: MentorServiceDep
) -> Page[MentorCard]:
    """Published mentors. Results may be up to a few minutes old after an admin change."""
    return await mentors.search(params)


@router.get("/map")
async def mentors_on_map(
    filters: Annotated[MentorFilters, Query()], mentors: MentorServiceDep
) -> MapPoints:
    """Light markers for every match with a location; the same filters as the list."""
    return await mentors.map_points(filters)


@router.get("/me")
async def read_own_profile(user: MentorUser, mentors: MentorServiceDep) -> OwnMentorRead:
    return await _own(await mentors.get_own(user), mentors)


@router.put("/me")
async def save_own_profile(
    user: MentorUser, data: MentorProfileWrite, mentors: MentorServiceDep
) -> OwnMentorRead:
    """Create the profile, or replace all its fields."""
    return await _own(await mentors.save(user, data), mentors)


@router.post("/me/publish")
async def publish_own_profile(user: MentorUser, mentors: MentorServiceDep) -> OwnMentorRead:
    return await _own(await mentors.publish(user), mentors)


@router.post("/me/unpublish")
async def unpublish_own_profile(user: MentorUser, mentors: MentorServiceDep) -> OwnMentorRead:
    return await _own(await mentors.unpublish(user), mentors)


@router.post("/me/avatar/upload", dependencies=[LIMIT_UPLOAD])
async def start_avatar_upload(
    user: MentorUser, data: AvatarUploadRequest, mentors: MentorServiceDep
) -> AvatarUpload:
    """Get a short-lived URL to upload the file straight to storage, then confirm it."""
    upload_id, upload = await mentors.start_avatar_upload(
        user, content_type=data.content_type, content_length=data.content_length
    )
    return AvatarUpload(upload_id=upload_id, url=upload.url, headers=upload.headers)


@router.put("/me/avatar")
async def confirm_avatar(
    user: MentorUser, data: AvatarConfirm, mentors: MentorServiceDep
) -> OwnMentorRead:
    return await _own(await mentors.confirm_avatar(user, data.upload_id), mentors)


@router.delete("/me/avatar", status_code=status.HTTP_204_NO_CONTENT)
async def remove_avatar(user: MentorUser, mentors: MentorServiceDep) -> None:
    await mentors.remove_avatar(user)


@router.get("/{mentor_id}")
async def read_mentor(mentor_id: uuid.UUID, mentors: MentorServiceDep) -> MentorRead:
    profile = await mentors.get_published(mentor_id)
    read = MentorRead.model_validate(profile)
    read.avatar_url = await mentors.avatar_url(profile)
    return read
