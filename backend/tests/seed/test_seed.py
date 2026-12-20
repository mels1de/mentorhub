from decimal import Decimal

import pytest
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import VersionedCache
from app.core.security import verify_password
from app.modules.mentors.models import MentorProfile
from app.modules.reviews.models import Review
from app.modules.users.models import User, UserRole
from app.seed import data
from app.seed.run import MENTEES, MENTORS, Seeder, _email_name, _sentence_case
from tests.fakes import FakeStorage

pytestmark = pytest.mark.integration


def test_email_names_are_plain_ascii() -> None:
    assert _email_name("Łukasz Nowak-Wójcik") == "lukasz.nowak-wojcik"
    assert _email_name("José María García") == "maria.garcia"


def test_headlines_keep_acronyms_mid_sentence() -> None:
    assert _sentence_case("Senior Python engineer") == "senior Python engineer"
    assert _sentence_case("DevOps / SRE") == "DevOps / SRE"
    assert _sentence_case("QA lead") == "QA lead"


async def test_seed_creates_consistent_demo_data(db_session: AsyncSession, redis: Redis) -> None:
    storage = FakeStorage()
    seeder = Seeder(db_session, storage, VersionedCache(redis))

    counts = await seeder.run()

    assert (counts["mentors"], counts["mentees"], counts["admins"]) == (MENTORS, MENTEES, 1)
    assert counts["reviews"] > 0
    assert counts["upcoming bookings"] > 0
    assert await seeder.already_seeded()

    for local_part, role in [("admin", UserRole.ADMIN), ("mentor", UserRole.MENTOR)]:
        user = await db_session.scalar(
            select(User).where(User.email == f"{local_part}@example.com")
        )
        assert user is not None
        assert user.role is role
        assert user.is_email_verified
        valid, _ = verify_password(data.PASSWORD, user.password_hash)
        assert valid

    # The denormalised rating must equal what the reviews say, for every mentor.
    stats = select(Review.mentor_id, func.round(func.avg(Review.rating), 2), func.count()).group_by(
        Review.mentor_id
    )
    expected = {m: (Decimal(a), n) for m, a, n in await db_session.execute(stats)}
    for profile in await db_session.scalars(select(MentorProfile)):
        assert (profile.rating_avg, profile.reviews_count) == expected.get(profile.id, (None, 0))

    assert all(key.startswith("avatars/") for key in storage.objects)
