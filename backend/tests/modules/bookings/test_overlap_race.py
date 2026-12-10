"""Two transactions booking the same time: the exclusion constraint makes the second one wait
for the first and then fail. A "SELECT, then INSERT if free" check in Python would let both
through, because neither sees the other's uncommitted row.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, insert
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.db.errors import violated_constraint
from app.modules.bookings.models import Booking
from app.modules.mentors.models import MentorProfile
from app.modules.users.models import User

pytestmark = pytest.mark.integration

START = datetime(2030, 1, 7, 10, tzinfo=UTC)


@pytest.fixture
async def people(engine: AsyncEngine) -> AsyncIterator[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]:
    """A mentor profile and two mentees, committed so that both connections see them."""
    mentor_user, mentee_a, mentee_b, profile = (uuid.uuid7() for _ in range(4))
    users = [
        {"id": i, "email": f"{i}@race.test", "password_hash": "x", "role": role}
        for i, role in ((mentor_user, "mentor"), (mentee_a, "mentee"), (mentee_b, "mentee"))
    ]
    async with engine.begin() as conn:
        await conn.execute(insert(User), users)
        await conn.execute(
            insert(MentorProfile).values(
                id=profile,
                user_id=mentor_user,
                display_name="Race",
                headline="Race",
                bio="Race",
                hourly_rate=10,
                years_of_experience=1,
            )
        )
    try:
        yield profile, mentee_a, mentee_b
    finally:
        async with engine.begin() as conn:
            await conn.execute(delete(Booking).where(Booking.mentor_id == profile))
            await conn.execute(delete(MentorProfile).where(MentorProfile.id == profile))
            await conn.execute(delete(User).where(User.id.in_([u["id"] for u in users])))


async def book(conn: AsyncConnection, mentor: uuid.UUID, mentee: uuid.UUID, offset: int) -> None:
    start = START + timedelta(minutes=offset)
    await conn.execute(
        insert(Booking).values(
            id=uuid.uuid7(),
            mentor_id=mentor,
            mentee_id=mentee,
            slot=Range(start, start + timedelta(hours=1)),
            status="pending",
            price=10,
        )
    )


async def test_second_overlapping_insert_waits_then_fails(
    engine: AsyncEngine, people: tuple[uuid.UUID, uuid.UUID, uuid.UUID]
) -> None:
    mentor, mentee_a, mentee_b = people
    async with engine.connect() as a, engine.connect() as b:
        await a.begin()
        await book(a, mentor, mentee_a, offset=0)  # not committed yet

        await b.begin()
        second = asyncio.create_task(book(b, mentor, mentee_b, offset=30))
        await asyncio.sleep(0.3)
        assert not second.done(), "B must wait for A: the outcome depends on A's commit"

        await a.commit()
        with pytest.raises(IntegrityError) as caught:
            await second
        assert violated_constraint(caught.value) == "ex_bookings_mentor_slot"
        await b.rollback()


async def test_second_insert_succeeds_if_the_first_rolls_back(
    engine: AsyncEngine, people: tuple[uuid.UUID, uuid.UUID, uuid.UUID]
) -> None:
    mentor, mentee_a, mentee_b = people
    async with engine.connect() as a, engine.connect() as b:
        await a.begin()
        await book(a, mentor, mentee_a, offset=0)

        await b.begin()
        second = asyncio.create_task(book(b, mentor, mentee_b, offset=30))
        await asyncio.sleep(0.3)
        await a.rollback()

        await second
        await b.commit()
