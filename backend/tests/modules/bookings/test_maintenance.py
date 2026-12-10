from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.events import BookingEvent
from app.modules.bookings.maintenance import BookingMaintenance
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.users.models import User
from tests.fakes import FakeBookingNotifier
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.bookings.test_bookings_api import insert, make_mentor

pytestmark = pytest.mark.integration

NOW = datetime.now(UTC).replace(second=0, microsecond=0)
type Headers = dict[str, str]


@pytest.fixture
async def mentor(api: AsyncClient, db_session: AsyncSession) -> str:
    mentor_id, _ = await make_mentor(api, db_session, "mentor@example.com")
    return mentor_id


@pytest.fixture
async def mentee(api: AsyncClient, db_session: AsyncSession) -> User:
    user = await create_user(db_session, "mentee@example.com")
    bearer(await login(api, "mentee@example.com"))
    return user


@pytest.fixture
def notifier() -> FakeBookingNotifier:
    return FakeBookingNotifier()


@pytest.fixture
def maintenance(db_session: AsyncSession, notifier: FakeBookingNotifier) -> BookingMaintenance:
    return BookingMaintenance(db_session, notifier)


async def add(
    session: AsyncSession, mentor: str, mentee: User, starts_in: timedelta, status: BookingStatus
) -> Booking:
    return await insert(session, mentor, mentee, NOW + starts_in, status)


async def test_unanswered_requests_expire_at_their_start(
    db_session: AsyncSession,
    maintenance: BookingMaintenance,
    notifier: FakeBookingNotifier,
    mentor: str,
    mentee: User,
) -> None:
    stale = await add(db_session, mentor, mentee, -timedelta(minutes=5), BookingStatus.PENDING)
    future = await add(db_session, mentor, mentee, timedelta(hours=3), BookingStatus.PENDING)
    started = await add(db_session, mentor, mentee, -timedelta(days=1), BookingStatus.CONFIRMED)

    assert await maintenance.expire_stale(NOW) == 1
    assert await maintenance.expire_stale(NOW) == 0

    for booking in (stale, future, started):
        await db_session.refresh(booking)
    assert [b.status for b in (stale, future, started)] == [
        BookingStatus.EXPIRED,
        BookingStatus.PENDING,
        BookingStatus.CONFIRMED,
    ]
    assert notifier.events == [(stale.id, BookingEvent.EXPIRED)]


async def test_finished_sessions_complete_after_a_grace_period(
    api: AsyncClient,
    db_session: AsyncSession,
    maintenance: BookingMaintenance,
    notifier: FakeBookingNotifier,
    mentor: str,
    mentee: User,
) -> None:
    # One-hour slots that ended 20 and 5 minutes ago; they overlap, so other people.
    other_mentor, _ = await make_mentor(api, db_session, "other-mentor@example.com")
    other_mentee = await create_user(db_session, "other-mentee@example.com")
    done = await add(db_session, mentor, mentee, -timedelta(minutes=80), BookingStatus.CONFIRMED)
    just_ended = await add(
        db_session, other_mentor, other_mentee, -timedelta(minutes=65), BookingStatus.CONFIRMED
    )

    assert await maintenance.complete_finished(NOW) == 1

    await db_session.refresh(done)
    await db_session.refresh(just_ended)
    assert (done.status, just_ended.status) == (BookingStatus.COMPLETED, BookingStatus.CONFIRMED)
    assert notifier.events == [(done.id, BookingEvent.COMPLETED)]


async def test_reminders_go_out_once_a_day_and_an_hour_before(
    db_session: AsyncSession,
    maintenance: BookingMaintenance,
    notifier: FakeBookingNotifier,
    mentor: str,
    mentee: User,
) -> None:
    tomorrow = await add(db_session, mentor, mentee, timedelta(hours=20), BookingStatus.CONFIRMED)
    soon = await add(db_session, mentor, mentee, timedelta(minutes=30), BookingStatus.CONFIRMED)
    await add(db_session, mentor, mentee, timedelta(days=3), BookingStatus.CONFIRMED)
    await add(db_session, mentor, mentee, timedelta(hours=10), BookingStatus.PENDING)

    assert await maintenance.send_reminders(NOW) == 2
    assert await maintenance.send_reminders(NOW) == 0
    assert set(notifier.events) == {
        (tomorrow.id, BookingEvent.REMINDER_24H),
        (soon.id, BookingEvent.REMINDER_1H),
    }

    # 19 hours later "tomorrow" is 50 minutes away: now it gets the second reminder.
    notifier.events.clear()
    assert await maintenance.send_reminders(NOW + timedelta(hours=19, minutes=10)) == 1
    assert notifier.events == [(tomorrow.id, BookingEvent.REMINDER_1H)]
