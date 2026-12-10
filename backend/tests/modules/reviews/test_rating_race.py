"""Two reviews of one mentor at once. Under READ COMMITTED each transaction's AVG/COUNT sees
only its own new review, so without the profile row lock both would store reviews_count = 1.
"""

import asyncio
import contextlib
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from redis.asyncio import Redis
from sqlalchemy import delete, insert, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.cache import VersionedCache
from app.modules.availability.service import AvailabilityService
from app.modules.bookings.models import Booking
from app.modules.bookings.service import BookingService
from app.modules.mentors.models import MentorProfile
from app.modules.mentors.service import MentorService
from app.modules.reviews.models import Review
from app.modules.reviews.repository import ReviewRepository
from app.modules.reviews.schemas import ReviewWrite
from app.modules.reviews.service import ReviewService
from app.modules.skills.service import SkillService
from app.modules.users.models import User
from tests.fakes import FakeStorage

pytestmark = pytest.mark.integration

type Setup = tuple[uuid.UUID, uuid.UUID, list[uuid.UUID]]


@pytest.fixture
async def setup(engine: AsyncEngine) -> AsyncIterator[Setup]:
    """A published mentor, a mentee and two completed bookings, committed for both sessions."""
    mentor_user, mentee, profile = uuid.uuid7(), uuid.uuid7(), uuid.uuid7()
    bookings = [uuid.uuid7(), uuid.uuid7()]
    start = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) - timedelta(days=3)
    async with engine.begin() as conn:
        await conn.execute(
            insert(User),
            [
                {
                    "id": mentor_user,
                    "email": f"{mentor_user}@race.test",
                    "password_hash": "x",
                    "role": "mentor",
                },
                {
                    "id": mentee,
                    "email": f"{mentee}@race.test",
                    "password_hash": "x",
                    "role": "mentee",
                },
            ],
        )
        await conn.execute(
            insert(MentorProfile).values(
                id=profile, user_id=mentor_user, display_name="R", headline="R", bio="R",
                hourly_rate=10, years_of_experience=1, is_published=True,
            )
        )  # fmt: skip
        await conn.execute(
            insert(Booking),
            [
                {
                    "id": booking_id,
                    "mentor_id": profile,
                    "mentee_id": mentee,
                    "slot": Range(start + timedelta(days=i), start + timedelta(days=i, hours=1)),
                    "status": "completed",
                    "price": 10,
                }
                for i, booking_id in enumerate(bookings)
            ],
        )
    try:
        yield profile, mentee, bookings
    finally:
        async with engine.begin() as conn:
            await conn.execute(delete(Review).where(Review.mentor_id == profile))
            await conn.execute(delete(Booking).where(Booking.mentor_id == profile))
            await conn.execute(delete(MentorProfile).where(MentorProfile.id == profile))
            await conn.execute(delete(User).where(User.id.in_([mentor_user, mentee])))


def reviews_in(session: AsyncSession, redis: Redis) -> ReviewService:
    mentors = MentorService(session, SkillService(session), FakeStorage(), VersionedCache(redis))
    bookings = BookingService(session, mentors, AvailabilityService(session, mentors))
    return ReviewService(session, bookings, mentors)


async def test_concurrent_reviews_both_count(
    engine: AsyncEngine, redis: Redis, setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    profile_id, mentee_id, bookings = setup
    # Hold each transaction right before AVG/COUNT until the other one gets there too, so
    # both would count at the same time. With the profile lock the second one never gets
    # there in time: it waits for the lock, the first one times out here and commits.
    barrier = asyncio.Barrier(2)
    aggregate = ReviewRepository.aggregate

    async def meet_then_aggregate(
        self: ReviewRepository, mentor_id: uuid.UUID
    ) -> tuple[Decimal | None, int]:
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(barrier.wait(), timeout=0.5)
        return await aggregate(self, mentor_id)

    monkeypatch.setattr(ReviewRepository, "aggregate", meet_then_aggregate)

    async def write(booking_id: uuid.UUID, stars: int) -> None:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            user = await session.get_one(User, mentee_id)
            await reviews_in(session, redis).create(user, booking_id, ReviewWrite(rating=stars))

    await asyncio.gather(write(bookings[0], 5), write(bookings[1], 2))

    async with AsyncSession(engine) as session:
        profile = await session.scalar(select(MentorProfile).where(MentorProfile.id == profile_id))
        assert profile is not None
        assert (profile.reviews_count, profile.rating_avg) == (2, Decimal("3.50"))
