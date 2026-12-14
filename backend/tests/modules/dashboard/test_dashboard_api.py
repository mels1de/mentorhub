from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.models import BookingStatus
from app.modules.bookings.stats import WEEKS, fill_weeks
from app.modules.users.models import User, UserRole
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.bookings.test_bookings_api import at, insert, make_mentor
from tests.modules.reviews.test_reviews_api import review

DASHBOARD = "/api/v1/dashboard"

type Headers = dict[str, str]


def test_weeks_without_sessions_are_filled() -> None:
    # Sunday evening still belongs to the week that began on Monday the 7th.
    weeks = fill_weeks({}, datetime(2026, 12, 13, 23, 30, tzinfo=UTC))

    assert len(weeks) == WEEKS
    assert weeks[-1].start.isoformat() == "2026-12-07"
    assert weeks[0].start.isoformat() == "2026-09-21"
    assert all(week.sessions == 0 for week in weeks)


@pytest.fixture
async def mentor(api: AsyncClient, db_session: AsyncSession) -> tuple[str, Headers]:
    return await make_mentor(api, db_session, "mentor@example.com")


@pytest.fixture
async def mentee(api: AsyncClient, db_session: AsyncSession) -> tuple[User, Headers]:
    user = await create_user(db_session, "mentee@example.com")
    return user, bearer(await login(api, "mentee@example.com"))


@pytest.fixture
async def history(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    """Two people with the same mentor, and one session of the mentee with someone else."""
    other = await create_user(db_session, "other@example.com")
    second, _ = await make_mentor(api, db_session, "second@example.com")
    done = await insert(db_session, mentor[0], mentee[0], at(-8, 10), BookingStatus.COMPLETED)
    await insert(db_session, mentor[0], mentee[0], at(-200, 10), BookingStatus.COMPLETED)
    await insert(db_session, mentor[0], mentee[0], at(2, 10), BookingStatus.CONFIRMED)
    await insert(db_session, mentor[0], mentee[0], at(-1, 10), BookingStatus.CANCELLED)
    await insert(db_session, mentor[0], other, at(-9, 10), BookingStatus.COMPLETED)
    await insert(db_session, second, mentee[0], at(3, 10), BookingStatus.PENDING)
    await review(api, mentee[1], str(done.id), 4)


@pytest.mark.integration
@pytest.mark.usefixtures("history")
async def test_mentee(api: AsyncClient, mentee: tuple[User, Headers]) -> None:
    stats = (await api.get(f"{DASHBOARD}/mentee", headers=mentee[1])).json()

    assert stats["by_status"] == {
        "pending": 1,
        "confirmed": 1,
        "completed": 2,
        "cancelled": 1,
        "expired": 0,
    }
    assert (stats["upcoming"], stats["minutes"], stats["people"]) == (1, 120, 1)
    assert stats["amount"] == "20.00"
    # The session of 200 days ago is in the totals but not in the chart.
    assert sum(week["sessions"] for week in stats["weeks"]) == 1
    monday = (at(-8, 10) - timedelta(days=at(-8, 10).weekday())).date()
    [week] = [week for week in stats["weeks"] if week["sessions"]]
    assert week == {"start": monday.isoformat(), "sessions": 1, "amount": "10.00"}


@pytest.mark.integration
@pytest.mark.usefixtures("history")
async def test_mentor(api: AsyncClient, mentor: tuple[str, Headers]) -> None:
    stats = (await api.get(f"{DASHBOARD}/mentor", headers=mentor[1])).json()

    assert stats["sessions"]["by_status"]["completed"] == 3
    assert stats["sessions"]["by_status"]["pending"] == 0
    assert stats["sessions"]["people"] == 2
    assert stats["ratings"] == {"1": 0, "2": 0, "3": 0, "4": 1, "5": 0}
    assert (stats["rating_avg"], stats["reviews_count"]) == ("4.00", 1)
    assert stats["is_published"] is True


@pytest.mark.integration
@pytest.mark.usefixtures("history")
async def test_admin_and_platform(api: AsyncClient, db_session: AsyncSession) -> None:
    await create_user(db_session, "admin@example.com", role=UserRole.ADMIN)
    admin = bearer(await login(api, "admin@example.com"))

    stats = (await api.get(f"{DASHBOARD}/admin", headers=admin)).json()
    public = (await api.get(f"{DASHBOARD}/platform")).json()

    assert stats["users"] == {"mentee": 2, "mentor": 2, "admin": 1}
    assert stats["published_mentors"] == public["mentors"] == 2
    assert stats["sessions"]["by_status"]["completed"] == public["sessions"] == 3
    assert (public["reviews"], public["rating_avg"]) == (1, "4.00")
    assert [skill["mentors"] for skill in public["top_skills"]] == [1, 1]


@pytest.mark.integration
async def test_nothing_yet(api: AsyncClient, mentee: tuple[User, Headers]) -> None:
    stats = (await api.get(f"{DASHBOARD}/mentee", headers=mentee[1])).json()
    public = (await api.get(f"{DASHBOARD}/platform")).json()

    assert (stats["minutes"], stats["people"], len(stats["weeks"])) == (0, 0, WEEKS)
    assert float(stats["amount"]) == 0
    assert (public["mentors"], public["rating_avg"], public["top_skills"]) == (0, None, [])


@pytest.mark.integration
async def test_who_sees_what(
    api: AsyncClient, db_session: AsyncSession, mentee: tuple[User, Headers]
) -> None:
    for role in ("mentee", "mentor", "admin"):
        assert (await api.get(f"{DASHBOARD}/{role}")).status_code == 401
    for role in ("mentor", "admin"):
        assert (await api.get(f"{DASHBOARD}/{role}", headers=mentee[1])).status_code == 403
    # A mentor who has not filled in a profile yet.
    await create_user(db_session, "new@example.com", role=UserRole.MENTOR)
    new = bearer(await login(api, "new@example.com"))
    assert (await api.get(f"{DASHBOARD}/mentor", headers=new)).status_code == 404
