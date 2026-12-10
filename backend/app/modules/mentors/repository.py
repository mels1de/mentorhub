import uuid
from typing import Any

from sqlalchemy import ColumnElement, Select, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.pagination import PageParams
from app.db.pagination import paginate_offset
from app.modules.mentors.models import MentorProfile, mentor_skills
from app.modules.mentors.schemas import MentorSearchParams, MentorSort, SkillsMode
from app.modules.users.models import User

# word_similarity of "olna" to "Olena K. ..." is 0.4; the default threshold of 0.6 misses it.
WORD_SIMILARITY_THRESHOLD = 0.4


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

    async def lock(self, mentor_id: uuid.UUID) -> MentorProfile | None:
        stmt = (
            select(MentorProfile)
            .where(MentorProfile.id == mentor_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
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

    async def search(self, params: MentorSearchParams) -> tuple[list[MentorProfile], int]:
        stmt = (
            _with_skills()
            .join(MentorProfile.user)
            .where(MentorProfile.is_published, User.is_active)
        )
        if params.q is not None:
            # SET LOCAL lasts until the end of this transaction only.
            await self.session.execute(
                text("SELECT set_config('pg_trgm.word_similarity_threshold', :t, true)"),
                {"t": str(WORD_SIMILARITY_THRESHOLD)},
            )
            stmt = stmt.where(_matches(params.q))
        if params.skill_ids:
            stmt = stmt.where(MentorProfile.id.in_(_with_skills_filter(params)))
        if params.min_price is not None:
            stmt = stmt.where(MentorProfile.hourly_rate >= params.min_price)
        if params.max_price is not None:
            stmt = stmt.where(MentorProfile.hourly_rate <= params.max_price)
        if params.min_rating is not None:
            stmt = stmt.where(MentorProfile.rating_avg >= params.min_rating)
        stmt = stmt.order_by(*_ordering(params), MentorProfile.id)
        return await paginate_offset(
            self.session, stmt, PageParams(page=params.page, size=params.size)
        )


def _with_skills() -> Select[MentorProfile]:
    return select(MentorProfile).options(selectinload(MentorProfile.skills))


def _matches(q: str) -> ColumnElement[bool]:
    """A substring, or a fuzzy match of some words; the GIN trigram index serves both."""
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    substring = MentorProfile.search_text.ilike(f"%{escaped}%", escape="\\")
    # text %> q is q <% text: word_similarity(q, text) above the threshold.
    fuzzy = MentorProfile.search_text.op("%>")(q)
    return substring | fuzzy


def _with_skills_filter(params: MentorSearchParams) -> Select[tuple[uuid.UUID]]:
    stmt = select(mentor_skills.c.mentor_id).where(mentor_skills.c.skill_id.in_(params.skill_ids))
    if params.skills_mode is SkillsMode.ALL:
        # skill_ids are distinct, so a mentor with every one of them has that many rows.
        stmt = stmt.group_by(mentor_skills.c.mentor_id).having(
            func.count() == len(params.skill_ids)
        )
    return stmt


def _ordering(params: MentorSearchParams) -> list[ColumnElement[Any]]:
    match params.order:
        case MentorSort.RELEVANCE if params.q is not None:
            return [func.word_similarity(params.q, MentorProfile.search_text).desc()]
        case MentorSort.PRICE_ASC:
            return [MentorProfile.hourly_rate.asc()]
        case MentorSort.PRICE_DESC:
            return [MentorProfile.hourly_rate.desc()]
        case MentorSort.RATING:
            return [
                MentorProfile.rating_avg.desc().nulls_last(),
                MentorProfile.reviews_count.desc(),
            ]
        case _:
            return [MentorProfile.created_at.desc()]
