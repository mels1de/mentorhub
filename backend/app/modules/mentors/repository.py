import uuid
from collections.abc import Collection, Sequence
from decimal import Decimal
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import ColumnElement, Row, Select, cast, func, select, text, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, with_expression

from app.core.pagination import PageParams
from app.db.pagination import paginate_offset
from app.modules.mentors.models import MentorProfile, mentor_skills
from app.modules.mentors.schemas import (
    MentorFilters,
    MentorSearchParams,
    MentorSort,
    SkillsMode,
)
from app.modules.skills.models import Skill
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

    async def list_published(self, mentor_ids: Collection[uuid.UUID]) -> Sequence[MentorProfile]:
        stmt = (
            _with_skills()
            .join(MentorProfile.user)
            .where(MentorProfile.id.in_(mentor_ids), MentorProfile.is_published, User.is_active)
        )
        return (await self.session.scalars(stmt)).all()

    def add(self, profile: MentorProfile) -> None:
        self.session.add(profile)

    async def search(self, params: MentorSearchParams) -> tuple[list[MentorProfile], int]:
        stmt = await self._filtered(_with_skills(), params)
        if (centre := _centre(params)) is not None:
            distance = func.ST_Distance(MentorProfile.geog, centre)
            stmt = stmt.options(with_expression(MentorProfile.distance_m, distance))
            # Without this a profile already in the session would keep its old distance.
            stmt = stmt.execution_options(populate_existing=True)
        stmt = stmt.order_by(*_ordering(params), MentorProfile.id)
        return await paginate_offset(
            self.session, stmt, PageParams(page=params.page, size=params.size)
        )

    async def totals(self) -> tuple[int, int, Decimal | None]:
        """Published mentors, their reviews, and the average over all those reviews."""
        reviews = func.sum(MentorProfile.reviews_count)
        stmt = (
            select(
                func.count(),
                func.coalesce(reviews, 0),
                func.sum(MentorProfile.rating_avg * MentorProfile.reviews_count)
                / func.nullif(reviews, 0),
            )
            .join(MentorProfile.user)
            .where(MentorProfile.is_published, User.is_active)
        )
        mentors, count, average = (await self.session.execute(stmt)).one()
        return mentors, count, average

    async def top_skills(self, limit: int) -> list[tuple[Skill, int]]:
        mentors = func.count()
        stmt = (
            select(Skill, mentors)
            .join(mentor_skills, mentor_skills.c.skill_id == Skill.id)
            .join(MentorProfile, MentorProfile.id == mentor_skills.c.mentor_id)
            .join(MentorProfile.user)
            .where(MentorProfile.is_published, User.is_active)
            .group_by(Skill.id)
            .order_by(mentors.desc(), Skill.name)
            .limit(limit)
        )
        return [(skill, count) for skill, count in await self.session.execute(stmt)]

    async def map_points(
        self, filters: MentorFilters, *, limit: int
    ) -> Sequence[Row[*tuple[Any, ...]]]:
        stmt = await self._filtered(
            select(
                MentorProfile.id,
                MentorProfile.display_name,
                MentorProfile.headline,
                MentorProfile.hourly_rate,
                MentorProfile.rating_avg,
                MentorProfile.reviews_count,
                MentorProfile.city,
                MentorProfile.latitude.label("lat"),
                MentorProfile.longitude.label("lng"),
            ),
            filters,
        )
        stmt = (
            stmt.where(MentorProfile.latitude.is_not(None))
            .order_by(MentorProfile.rating_avg.desc().nulls_last(), MentorProfile.id)
            .limit(limit)
        )
        return (await self.session.execute(stmt)).all()

    async def _filtered[S: Select[*tuple[Any, ...]]](self, stmt: S, params: MentorFilters) -> S:
        stmt = stmt.join(MentorProfile.user).where(MentorProfile.is_published, User.is_active)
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
        if params.radius_km is not None and (centre := _centre(params)) is not None:
            metres = params.radius_km * 1000
            stmt = stmt.where(func.ST_DWithin(MentorProfile.geog, centre, metres))
        if params.bbox is not None:
            stmt = stmt.where(_in_bounds(params))
        return stmt


def _with_skills() -> Select[MentorProfile]:
    return select(MentorProfile).options(selectinload(MentorProfile.skills))


def _matches(q: str) -> ColumnElement[bool]:
    """A substring, or a fuzzy match of some words; the GIN trigram index serves both."""
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    substring = MentorProfile.search_text.ilike(f"%{escaped}%", escape="\\")
    # text %> q is q <% text: word_similarity(q, text) above the threshold.
    fuzzy = MentorProfile.search_text.op("%>")(q)
    return substring | fuzzy


def _centre(params: MentorFilters) -> ColumnElement[Any] | None:
    if params.lat is None or params.lng is None:
        return None
    point = func.ST_SetSRID(func.ST_MakePoint(params.lng, params.lat), 4326)
    return cast(point, Geography("POINT", srid=4326))


def _in_bounds(params: MentorFilters) -> ColumnElement[bool]:
    """Plain numbers, as a map shows them: a geography box has great-circle edges, which bulge
    towards the poles and would match mentors outside the visible area."""
    bounds = params.bounds
    if bounds is None:
        return true()
    west, east = MentorProfile.longitude >= bounds.west, MentorProfile.longitude <= bounds.east
    return MentorProfile.latitude.between(bounds.south, bounds.north) & (
        west & east if bounds.west <= bounds.east else west | east
    )


def _with_skills_filter(params: MentorFilters) -> Select[tuple[uuid.UUID]]:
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
        case MentorSort.DISTANCE if (centre := _centre(params)) is not None:
            # The <-> operator, unlike ST_Distance, can read rows from the GiST index in order.
            return [MentorProfile.geog.op("<->")(centre)]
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
