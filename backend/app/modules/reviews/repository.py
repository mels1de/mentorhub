import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import CursorParams, PageParams
from app.db.pagination import paginate_keyset, paginate_offset
from app.modules.reviews.models import Moderation, Review


class ReviewRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, review_id: uuid.UUID) -> Review | None:
        return await self.session.get(Review, review_id)

    async def get_by_booking(self, booking_id: uuid.UUID) -> Review | None:
        return await self.session.scalar(select(Review).where(Review.booking_id == booking_id))

    def add(self, review: Review) -> None:
        self.session.add(review)

    async def delete(self, review: Review) -> None:
        await self.session.delete(review)

    async def aggregate(self, mentor_id: uuid.UUID) -> tuple[Decimal | None, int]:
        stmt = select(func.avg(Review.rating), func.count()).where(Review.mentor_id == mentor_id)
        average, count = (await self.session.execute(stmt)).one()
        return average, count

    async def distribution(self, mentor_id: uuid.UUID) -> dict[int, int]:
        stmt = (
            select(Review.rating, func.count())
            .where(Review.mentor_id == mentor_id)
            .group_by(Review.rating)
        )
        rows = await self.session.execute(stmt)
        return dict.fromkeys(range(1, 6), 0) | dict(rows.all())

    async def page(
        self, mentor_id: uuid.UUID, params: CursorParams
    ) -> tuple[list[Review], str | None]:
        stmt = select(Review).where(Review.mentor_id == mentor_id)
        return await paginate_keyset(
            self.session, stmt, params, order_by=[Review.created_at, Review.id]
        )

    async def by_moderation(
        self, status: Moderation, params: PageParams
    ) -> tuple[list[Review], int]:
        """The oldest first: they have waited the longest."""
        stmt = (
            select(Review)
            .where(Review.moderation == status, Review.comment.is_not(None))
            .order_by(Review.created_at, Review.id)
        )
        return await paginate_offset(self.session, stmt, params)
