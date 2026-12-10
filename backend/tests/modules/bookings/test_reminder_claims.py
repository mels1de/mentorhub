"""Two workers sending reminders at once: SKIP LOCKED lets the second skip the rows the first
has claimed instead of waiting for them or claiming them again."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, insert
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.modules.bookings.models import Booking
from app.modules.bookings.repository import BookingRepository
from app.modules.mentors.models import MentorProfile
from app.modules.users.models import User

pytestmark = pytest.mark.integration

NOW = datetime.now(UTC).replace(second=0, microsecond=0)


@pytest.fixture
async def due(engine: AsyncEngine) -> AsyncIterator[set[uuid.UUID]]:
    """Five confirmed sessions starting in 20 hours, committed so both sessions see them."""
    mentor_user, mentee, profile = uuid.uuid7(), uuid.uuid7(), uuid.uuid7()
    ids = {uuid.uuid7() for _ in range(5)}
    async with engine.begin() as conn:
        await conn.execute(
            insert(User),
            [
                {
                    "id": mentor_user,
                    "email": f"{mentor_user}@t.test",
                    "password_hash": "x",
                    "role": "mentor",
                },
                {"id": mentee, "email": f"{mentee}@t.test", "password_hash": "x", "role": "mentee"},
            ],
        )
        await conn.execute(
            insert(MentorProfile).values(
                id=profile, user_id=mentor_user, display_name="R", headline="R", bio="R",
                hourly_rate=10, years_of_experience=1,
            )
        )  # fmt: skip
        start = NOW + timedelta(hours=20)
        await conn.execute(
            insert(Booking),
            [
                {
                    "id": booking_id,
                    "mentor_id": profile,
                    # Different mentees would be realistic; one is fine with spaced slots.
                    "mentee_id": mentee,
                    "slot": Range(
                        start + timedelta(hours=2 * i), start + timedelta(hours=2 * i + 1)
                    ),
                    "status": "confirmed",
                    "price": 10,
                }
                for i, booking_id in enumerate(ids)
            ],
        )
    try:
        yield ids
    finally:
        async with engine.begin() as conn:
            await conn.execute(delete(Booking).where(Booking.mentor_id == profile))
            await conn.execute(delete(MentorProfile).where(MentorProfile.id == profile))
            await conn.execute(delete(User).where(User.id.in_([mentor_user, mentee])))


async def test_a_concurrent_run_skips_claimed_rows_instead_of_waiting(
    engine: AsyncEngine, due: set[uuid.UUID]
) -> None:
    window = {"after": NOW + timedelta(hours=1), "until": NOW + timedelta(days=2)}
    async with AsyncSession(engine) as first, AsyncSession(engine) as second:
        claimed_first = await BookingRepository(first).claim_reminders(
            Booking.reminded_24h_at, **window
        )  # not committed: the rows stay locked

        claimed_second = await asyncio.wait_for(
            BookingRepository(second).claim_reminders(Booking.reminded_24h_at, **window),
            timeout=2,  # with FOR UPDATE alone this would block until `first` commits
        )
        await first.commit()
        await second.commit()

        again = await BookingRepository(second).claim_reminders(Booking.reminded_24h_at, **window)
        await second.commit()

    assert set(claimed_first) == due
    assert claimed_second == []
    assert again == []
