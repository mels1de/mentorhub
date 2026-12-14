import uuid
from collections.abc import Collection
from datetime import timedelta
from decimal import Decimal
from typing import Annotated

import structlog
from fastapi import Depends
from pydantic import TypeAdapter
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import CacheDep, VersionedCache
from app.core.pagination import Page
from app.db.session import SessionDep
from app.integrations.dependencies import ObjectStorageDep
from app.integrations.exceptions import IntegrationError
from app.integrations.ports import ObjectStorage, PresignedUpload
from app.modules.auth.exceptions import EmailNotVerifiedError
from app.modules.mentors.exceptions import (
    InvalidAvatarError,
    MentorNotFoundError,
    MentorProfileConflictError,
    UnknownSkillsError,
)
from app.modules.mentors.images import EXTENSIONS, SIGNATURE_LENGTH, ImageType, detect_image_type
from app.modules.mentors.models import MentorProfile
from app.modules.mentors.repository import MentorRepository
from app.modules.mentors.schemas import (
    MAX_AVATAR_BYTES,
    MAX_MAP_POINTS,
    MapPoint,
    MapPoints,
    MentorCard,
    MentorFilters,
    MentorProfileWrite,
    MentorSearchParams,
)
from app.modules.skills.models import Skill
from app.modules.skills.service import SkillService, SkillServiceDep
from app.modules.users.models import User
from app.outbox import relay as outbox

UPLOAD_URL_TTL = timedelta(minutes=5)
AVATAR_URL_TTL = timedelta(hours=1)
# Cached pages hold presigned avatar URLs: the cache TTL must stay well below AVATAR_URL_TTL.
CATALOG_CACHE = "mentor-catalog"
_CATALOG_PAGE = TypeAdapter(Page[MentorCard])
_MAP_POINTS = TypeAdapter(MapPoints)

logger = structlog.stdlib.get_logger(__name__)


class MentorService:
    def __init__(
        self,
        session: AsyncSession,
        skills: SkillService,
        storage: ObjectStorage,
        cache: VersionedCache,
    ) -> None:
        self.session = session
        self.repo = MentorRepository(session)
        self.skills = skills
        self.storage = storage
        self.cache = cache

    async def search(self, params: MentorSearchParams) -> Page[MentorCard]:
        async def load() -> Page[MentorCard]:
            profiles, total = await self.repo.search(params)
            cards = []
            for profile in profiles:
                card = MentorCard.model_validate(profile)
                card.avatar_url = await self.avatar_url(profile)
                cards.append(card)
            return Page.create(cards, total, params)

        return await self.cache.get_or_load(CATALOG_CACHE, params, _CATALOG_PAGE, load)

    async def cards(self, mentor_ids: Collection[uuid.UUID]) -> dict[uuid.UUID, MentorCard]:
        """Catalog cards of the published ones among these mentors."""
        cards = {}
        for profile in await self.repo.list_published(mentor_ids):
            card = MentorCard.model_validate(profile)
            card.avatar_url = await self.avatar_url(profile)
            cards[profile.id] = card
        return cards

    async def map_points(self, filters: MentorFilters) -> MapPoints:
        async def load() -> MapPoints:
            # One extra row tells whether anything was left out.
            rows = await self.repo.map_points(filters, limit=MAX_MAP_POINTS + 1)
            return MapPoints(
                points=[MapPoint.model_validate(row) for row in rows[:MAX_MAP_POINTS]],
                truncated=len(rows) > MAX_MAP_POINTS,
            )

        # The prefix keeps map answers apart from list pages with the same filters.
        return await self.cache.get_or_load(CATALOG_CACHE, ("map", filters), _MAP_POINTS, load)

    async def totals(self) -> tuple[int, int, Decimal | None]:
        """Published mentors, their reviews, and the average over all those reviews."""
        return await self.repo.totals()

    async def top_skills(self, limit: int) -> list[tuple[Skill, int]]:
        return await self.repo.top_skills(limit)

    async def get_published(self, mentor_id: uuid.UUID) -> MentorProfile:
        profile = await self.repo.get_published(mentor_id)
        if profile is None:
            raise MentorNotFoundError("Mentor not found.")
        return profile

    async def lock_for_rating(self, mentor_id: uuid.UUID) -> MentorProfile:
        """Lock the profile so concurrent reviews update its rating one after another."""
        profile = await self.repo.lock(mentor_id)
        if profile is None:
            raise MentorNotFoundError("Mentor not found.")
        return profile

    def set_rating(self, profile: MentorProfile, average: Decimal | None, count: int) -> None:
        """Store the review aggregate; the caller commits, then calls `rating_committed`."""
        profile.rating_avg = None if average is None else average.quantize(Decimal("0.01"))
        profile.reviews_count = count

    async def rating_committed(self) -> None:
        await self.cache.invalidate(CATALOG_CACHE)

    async def get_own(self, user: User, *, for_update: bool = False) -> MentorProfile:
        profile = await self.repo.get_by_user(user.id, for_update=for_update)
        if profile is None:
            raise MentorNotFoundError("Create your mentor profile first.")
        return profile

    async def save(self, user: User, data: MentorProfileWrite) -> MentorProfile:
        profile = await self.repo.get_by_user(user.id, for_update=True)
        current = {skill.id for skill in profile.skills} if profile else set()
        skills = await self._resolve_skills(data.skill_ids, current)
        fields = data.model_dump(exclude={"skill_ids", "location"})
        place = data.location
        fields |= {
            "city": place.city if place else None,
            "country": place.country if place else None,
            "latitude": place.lat if place else None,
            "longitude": place.lng if place else None,
        }

        if profile is None:
            profile = MentorProfile(
                id=uuid.uuid7(), user_id=user.id, is_published=False, skills=skills, **fields
            )
            self.repo.add(profile)
        else:
            for field, value in fields.items():
                setattr(profile, field, value)
            profile.skills = skills
        # The AI index follows the profile; the relay picks this up within seconds.
        outbox.add(self.session, "mentor_saved", {"mentor_id": str(profile.id)})
        try:
            await self.session.commit()
        except IntegrityError as exc:
            # Two first saves at once: user_id is unique.
            await self.session.rollback()
            raise MentorProfileConflictError("The profile was just created. Reload it.") from exc
        await self.cache.invalidate(CATALOG_CACHE)
        return profile

    async def publish(self, user: User) -> MentorProfile:
        if not user.is_email_verified:
            raise EmailNotVerifiedError("Confirm your email before publishing the profile.")
        return await self._set_published(user, published=True)

    async def unpublish(self, user: User) -> MentorProfile:
        return await self._set_published(user, published=False)

    async def start_avatar_upload(
        self, user: User, *, content_type: ImageType, content_length: int
    ) -> tuple[uuid.UUID, PresignedUpload]:
        await self.get_own(user)
        upload_id = uuid.uuid4()
        upload = await self.storage.presign_upload(
            _upload_key(user.id, upload_id),
            content_type=content_type,
            content_length=content_length,
            expires_in=UPLOAD_URL_TTL,
        )
        return upload_id, upload

    async def confirm_avatar(self, user: User, upload_id: uuid.UUID) -> MentorProfile:
        # The key contains the caller's id, so nobody can claim someone else's upload.
        source = _upload_key(user.id, upload_id)
        preview = await self.storage.preview(source, length=SIGNATURE_LENGTH)
        if preview is None:
            raise InvalidAvatarError("The file was not uploaded, or the upload has expired.")
        image_type = detect_image_type(preview.head)
        if image_type is None or preview.size > MAX_AVATAR_BYTES:
            await self._discard(source)
            raise InvalidAvatarError("Upload a JPEG, PNG or WebP image up to 2 MB.")

        profile = await self.get_own(user, for_update=True)
        # The upload URL stays writable until it expires: copy the checked version elsewhere.
        key = f"avatars/{profile.id}/{uuid.uuid4()}.{EXTENSIONS[image_type]}"
        if not await self.storage.copy(source, key, etag=preview.etag, content_type=image_type):
            raise InvalidAvatarError("The file changed during the upload. Try again.")
        previous, profile.avatar_key = profile.avatar_key, key
        await self.session.commit()
        await self.cache.invalidate(CATALOG_CACHE)
        await self._discard(source, previous)
        return profile

    async def remove_avatar(self, user: User) -> None:
        profile = await self.get_own(user, for_update=True)
        previous, profile.avatar_key = profile.avatar_key, None
        await self.session.commit()
        await self.cache.invalidate(CATALOG_CACHE)
        await self._discard(previous)

    async def avatar_url(self, profile: MentorProfile) -> str | None:
        if profile.avatar_key is None:
            return None
        return await self.storage.presign_download(profile.avatar_key, expires_in=AVATAR_URL_TTL)

    async def _set_published(self, user: User, *, published: bool) -> MentorProfile:
        profile = await self.get_own(user, for_update=True)
        profile.is_published = published
        await self.session.commit()
        await self.cache.invalidate(CATALOG_CACHE)
        return profile

    async def _resolve_skills(
        self, wanted: Collection[uuid.UUID], current: Collection[uuid.UUID]
    ) -> list[Skill]:
        # An archived skill can stay on a profile that already has it, but can't be added.
        skills = [
            skill
            for skill in await self.skills.get_many(wanted)
            if skill.is_active or skill.id in current
        ]
        missing = set(wanted) - {skill.id for skill in skills}
        if missing:
            raise UnknownSkillsError(
                "Some skills do not exist or are archived.",
                extensions={"skill_ids": sorted(str(skill_id) for skill_id in missing)},
            )
        return skills

    async def _discard(self, *keys: str | None) -> None:
        """Best effort: a leftover object is harmless, a failed request after commit is not."""
        for key in keys:
            if key is None:
                continue
            try:
                await self.storage.delete(key)
            except IntegrationError:
                logger.warning("object_delete_failed", key=key, exc_info=True)


def _upload_key(user_id: uuid.UUID, upload_id: uuid.UUID) -> str:
    return f"uploads/avatars/{user_id}/{upload_id}"


def get_mentor_service(
    session: SessionDep, skills: SkillServiceDep, storage: ObjectStorageDep, cache: CacheDep
) -> MentorService:
    return MentorService(session, skills, storage, cache)


MentorServiceDep = Annotated[MentorService, Depends(get_mentor_service)]
