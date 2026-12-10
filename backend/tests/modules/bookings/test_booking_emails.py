import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.bookings.email_jobs import SUBJECTS, deliver_booking_event
from app.modules.bookings.events import BookingEvent
from app.modules.bookings.models import BookingStatus, Party
from app.modules.mentors.models import MentorProfile
from app.modules.notifications.models import Notification
from app.modules.users.models import User
from tests.fakes import FakeBookingNotifier, FakeEmailSender, FakePublisher
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.bookings.test_bookings_api import at, book, insert, make_mentor

pytestmark = pytest.mark.integration

KYIV_WEEK = {
    "timezone": "Europe/Kyiv",
    "weekly": [{"weekday": d, "start": "00:00", "end": "24:00"} for d in range(7)],
}

type Headers = dict[str, str]


async def mentor_user(session: AsyncSession, mentor_id: str) -> User:
    profile = await session.get_one(MentorProfile, uuid.UUID(mentor_id))
    return await session.get_one(User, profile.user_id)


@pytest.fixture
async def mentor(api: AsyncClient, db_session: AsyncSession) -> tuple[str, Headers]:
    return await make_mentor(api, db_session, "mentor@example.com", schedule=KYIV_WEEK)


@pytest.fixture
async def mentee(api: AsyncClient, db_session: AsyncSession) -> tuple[User, Headers]:
    user = await create_user(db_session, "mentee@example.com")
    return user, bearer(await login(api, "mentee@example.com"))


async def test_booking_changes_are_announced(
    api: AsyncClient,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
    notifier: FakeBookingNotifier,
) -> None:
    first = await book(api, mentee[1], mentor[0], at(2, 10))
    second = await book(api, mentee[1], mentor[0], at(3, 10))
    await api.post(f"/api/v1/bookings/{first['id']}/confirm", headers=mentor[1])
    await api.post(f"/api/v1/bookings/{first['id']}/cancel", json={}, headers=mentee[1])
    await api.post(f"/api/v1/bookings/{second['id']}/decline", json={}, headers=mentor[1])
    refused = await api.post(f"/api/v1/bookings/{second['id']}/confirm", headers=mentor[1])

    assert refused.status_code == 409
    assert [(str(b), e) for b, e in notifier.events] == [
        (first["id"], BookingEvent.REQUESTED),
        (second["id"], BookingEvent.REQUESTED),
        (first["id"], BookingEvent.CONFIRMED),
        (first["id"], BookingEvent.CANCELLED),
        (second["id"], BookingEvent.DECLINED),
    ]


@pytest.mark.parametrize(
    ("event", "status", "cancelled_by", "recipient"),
    [
        (BookingEvent.REQUESTED, BookingStatus.PENDING, None, "mentor"),
        (BookingEvent.CONFIRMED, BookingStatus.CONFIRMED, None, "mentee"),
        (BookingEvent.DECLINED, BookingStatus.CANCELLED, Party.MENTOR, "mentee"),
        (BookingEvent.CANCELLED, BookingStatus.CANCELLED, Party.MENTEE, "mentor"),
        (BookingEvent.CANCELLED, BookingStatus.CANCELLED, Party.MENTOR, "mentee"),
        (BookingEvent.COMPLETED, BookingStatus.COMPLETED, None, "mentee"),
    ],
)
async def test_the_right_person_gets_the_email(
    db_session: AsyncSession,
    settings: Settings,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
    event: BookingEvent,
    status: BookingStatus,
    cancelled_by: Party | None,
    recipient: str,
) -> None:
    booking = await insert(db_session, mentor[0], mentee[0], at(2, 8), status)
    booking.cancelled_by, booking.note = cancelled_by, "Code review"
    await db_session.flush()
    sender = FakeEmailSender()

    publisher = FakePublisher()
    sent = await deliver_booking_event(
        booking.id, event, session=db_session, sender=sender, settings=settings, publisher=publisher
    )

    assert sent
    [message] = sender.outbox
    assert (message.to, message.subject) == (f"{recipient}@example.com", SUBJECTS[event])
    # 08:00 UTC is 10:00 in Kyiv in winter: times are shown in the mentor's zone.
    assert "10:00-11:00 (Europe/Kyiv time)" in message.text
    assert "Olena K." in message.text
    assert [m["type"] for _, m in publisher.messages] == ["notification"] * len(sender.outbox)


async def test_nothing_is_sent_for_a_missing_booking_or_inactive_recipient(
    db_session: AsyncSession,
    settings: Settings,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    sender = FakeEmailSender()
    booking = await insert(db_session, mentor[0], mentee[0], at(2, 8), BookingStatus.CONFIRMED)
    mentee[0].is_active = False
    await db_session.flush()

    kwargs: dict[str, Any] = {
        "session": db_session,
        "sender": sender,
        "settings": settings,
        "publisher": FakePublisher(),
    }
    assert not await deliver_booking_event(uuid.uuid4(), BookingEvent.CONFIRMED, **kwargs)
    assert not await deliver_booking_event(booking.id, BookingEvent.CONFIRMED, **kwargs)
    assert sender.outbox == []


async def test_delivery_also_notifies_in_app_and_a_retry_adds_nothing(
    db_session: AsyncSession,
    settings: Settings,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    booking = await insert(db_session, mentor[0], mentee[0], at(2, 8), BookingStatus.CONFIRMED)
    kwargs: dict[str, Any] = {
        "session": db_session,
        "sender": FakeEmailSender(),
        "settings": settings,
        "publisher": FakePublisher(),
    }

    await deliver_booking_event(booking.id, BookingEvent.REMINDER_1H, **kwargs)
    await deliver_booking_event(booking.id, BookingEvent.REMINDER_1H, **kwargs)  # a Celery retry

    rows = (await db_session.scalars(select(Notification).order_by(Notification.title))).all()
    assert [(n.title, n.link) for n in rows] == [
        ("Session in an hour", "/bookings"),
        ("Session with Olena K. in an hour", "/bookings"),
    ]
    assert {n.user_id for n in rows} == {
        mentee[0].id,
        (await mentor_user(db_session, mentor[0])).id,
    }
