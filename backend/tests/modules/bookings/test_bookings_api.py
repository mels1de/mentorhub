from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.models import Booking, BookingStatus, Party
from app.modules.bookings.service import BookingService
from app.modules.users.models import User, UserRole
from app.modules.users.service import UserService
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.mentors.test_mentors_api import create_skill, profile_body

pytestmark = pytest.mark.integration

BOOKINGS = "/api/v1/bookings"
ALL_DAY = {
    "timezone": "UTC",
    "weekly": [{"weekday": d, "start": "00:00", "end": "24:00"} for d in range(7)],
}

type Headers = dict[str, str]


def at(days: int, hour: int, minute: int = 0) -> datetime:
    """A time `days` from today, UTC, on the hour given."""
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    return today + timedelta(days=days, hours=hour, minutes=minute)


async def make_mentor(
    api: AsyncClient, session: AsyncSession, email: str, *, schedule: dict[str, Any] = ALL_DAY
) -> tuple[str, Headers]:
    mentor = await create_user(session, email, role=UserRole.MENTOR)
    await UserService(session).mark_email_verified(mentor)
    headers = bearer(await login(api, email))
    skill = await create_skill(session, f"Skill {email.split('@')[0]}")
    profile = await api.put("/api/v1/mentors/me", json=profile_body(skill), headers=headers)
    assert (await api.post("/api/v1/mentors/me/publish", headers=headers)).status_code == 200
    saved = await api.put("/api/v1/mentors/me/availability", json=schedule, headers=headers)
    assert saved.status_code == 200
    mentor_id: str = profile.json()["id"]
    return mentor_id, headers


@pytest.fixture
async def mentor(api: AsyncClient, db_session: AsyncSession) -> tuple[str, Headers]:
    return await make_mentor(api, db_session, "mentor@example.com")


@pytest.fixture
async def mentee(api: AsyncClient, db_session: AsyncSession) -> tuple[User, Headers]:
    user = await create_user(db_session, "mentee@example.com")
    return user, bearer(await login(api, "mentee@example.com"))


def body(mentor_id: str, start: datetime, minutes: int = 60, **extra: Any) -> dict[str, Any]:
    return {"mentor_id": mentor_id, "start": start.isoformat(), "duration_minutes": minutes} | extra


async def book(
    api: AsyncClient, headers: Headers, mentor_id: str, start: datetime, minutes: int = 60
) -> Any:
    response = await api.post(BOOKINGS, json=body(mentor_id, start, minutes), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def act(api: AsyncClient, headers: Headers, booking_id: str, action: str) -> Any:
    return await api.post(f"{BOOKINGS}/{booking_id}/{action}", json={}, headers=headers)


async def insert(
    session: AsyncSession, mentor_id: str, mentee: User, start: datetime, status: BookingStatus
) -> Booking:
    """A booking in any state and time, bypassing the API rules (e.g. one in the past)."""
    booking = Booking(
        mentor_id=mentor_id,
        mentee_id=mentee.id,
        slot=Range(start, start + timedelta(hours=1)),
        status=status,
        price=Decimal("10.00"),
        cancelled_by=Party.MENTEE if status is BookingStatus.CANCELLED else None,
    )
    session.add(booking)
    await session.flush()
    return booking


# --- creating ---------------------------------------------------------------------------


async def test_mentee_books_a_session(
    api: AsyncClient, mentor: tuple[str, Headers], mentee: tuple[User, Headers]
) -> None:
    mentor_id, _ = mentor
    user, headers = mentee
    start = at(2, 10)

    response = await api.post(
        BOOKINGS, json=body(mentor_id, start, 90, note="Code review"), headers=headers
    )

    assert response.status_code == 201
    booking = response.json()
    assert booking["status"] == "pending"
    assert booking["mentor"]["display_name"] == "Olena K."
    assert booking["mentee_id"] == str(user.id)
    assert booking["start"] == start.isoformat().replace("+00:00", "Z")
    assert booking["duration_minutes"] == 90
    assert booking["price"] == "68.25"  # 45.50 per hour x 1.5 h
    assert booking["note"] == "Code review"


async def test_only_mentees_can_book(api: AsyncClient, mentor: tuple[str, Headers]) -> None:
    mentor_id, mentor_headers = mentor

    assert (await api.post(BOOKINGS, json=body(mentor_id, at(2, 10)))).status_code == 401
    response = await api.post(BOOKINGS, json=body(mentor_id, at(2, 10)), headers=mentor_headers)
    assert response.status_code == 403


async def test_draft_mentor_cannot_be_booked(
    api: AsyncClient, mentor: tuple[str, Headers], mentee: tuple[User, Headers]
) -> None:
    mentor_id, mentor_headers = mentor
    await api.post("/api/v1/mentors/me/unpublish", headers=mentor_headers)

    response = await api.post(BOOKINGS, json=body(mentor_id, at(2, 10)), headers=mentee[1])

    assert response.status_code == 404
    assert response.json()["code"] == "mentor_not_found"


@pytest.mark.parametrize(
    "changes",
    [
        {"start": "2030-01-01T10:10:00Z"},
        {"start": "2030-01-01T10:00:00"},
        {"duration_minutes": 45},
        {"duration_minutes": 150},
        {"note": "x" * 1001},
    ],
)
async def test_invalid_booking_is_422(
    api: AsyncClient,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
    changes: dict[str, Any],
) -> None:
    response = await api.post(
        BOOKINGS, json=body(mentor[0], at(2, 10)) | changes, headers=mentee[1]
    )

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_booking_must_fit_working_hours_and_the_booking_window(
    api: AsyncClient, db_session: AsyncSession, mentee: tuple[User, Headers]
) -> None:
    schedule = {
        "timezone": "UTC",
        "weekly": [{"weekday": d, "start": "09:00", "end": "12:00"} for d in range(7)],
    }
    mentor_id, _ = await make_mentor(api, db_session, "hours@example.com", schedule=schedule)
    headers = mentee[1]
    now = datetime.now(UTC).replace(second=0, microsecond=0)
    soon = now.replace(minute=now.minute - now.minute % 15) + timedelta(minutes=30)

    for start, minutes in [
        (at(2, 11, 30), 60),  # runs past 12:00
        (at(2, 8, 30), 60),  # starts before 09:00
        (at(2, 13), 60),  # outside the hours
        (soon, 30),  # less than an hour ahead
        (at(-1, 10), 60),  # in the past
        (at(61, 10), 60),  # beyond 60 days
    ]:
        response = await api.post(BOOKINGS, json=body(mentor_id, start, minutes), headers=headers)
        assert response.status_code == 422, start
        assert response.json()["code"] == "slot_unavailable"

    await book(api, headers, mentor_id, at(2, 11), 60)


# --- overlaps ---------------------------------------------------------------------------


async def test_overlapping_booking_is_409_but_back_to_back_is_fine(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    mentor_id, _ = mentor
    await book(api, mentee[1], mentor_id, at(2, 10), 60)
    await create_user(db_session, "other@example.com")
    other = bearer(await login(api, "other@example.com"))

    response = await api.post(BOOKINGS, json=body(mentor_id, at(2, 10, 30)), headers=other)

    assert response.status_code == 409
    assert response.json()["code"] == "slot_taken"
    await book(api, other, mentor_id, at(2, 11), 60)
    await book(api, other, mentor_id, at(2, 9), 60)


async def test_mentee_cannot_be_in_two_sessions_at_once(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    second_mentor, _ = await make_mentor(api, db_session, "second@example.com")
    await book(api, mentee[1], mentor[0], at(2, 10), 60)

    response = await api.post(BOOKINGS, json=body(second_mentor, at(2, 10, 30)), headers=mentee[1])

    assert response.status_code == 409
    assert response.json()["code"] == "mentee_busy"


async def test_cancelled_booking_frees_the_time(
    api: AsyncClient, mentor: tuple[str, Headers], mentee: tuple[User, Headers]
) -> None:
    mentor_id, _ = mentor
    booking = await book(api, mentee[1], mentor_id, at(2, 10))

    assert (await act(api, mentee[1], booking["id"], "cancel")).status_code == 200
    await book(api, mentee[1], mentor_id, at(2, 10))


async def test_free_time_excludes_active_bookings(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    mentor_id, _ = mentor
    user = mentee[0]
    await insert(db_session, mentor_id, user, at(3, 10), BookingStatus.CONFIRMED)
    await insert(db_session, mentor_id, user, at(3, 11), BookingStatus.CANCELLED)
    params = {"start": at(3, 9).isoformat(), "end": at(3, 12).isoformat()}

    response = await api.get(f"/api/v1/mentors/{mentor_id}/free-time", params=params)

    assert [(w["start"][11:16], w["end"][11:16]) for w in response.json()["windows"]] == [
        ("09:00", "10:00"),
        ("11:00", "12:00"),
    ]


# --- state changes ----------------------------------------------------------------------


async def test_mentor_confirms_and_mentee_cancels_with_a_reason(
    api: AsyncClient, mentor: tuple[str, Headers], mentee: tuple[User, Headers]
) -> None:
    mentor_id, mentor_headers = mentor
    booking = await book(api, mentee[1], mentor_id, at(2, 10))

    confirmed = await act(api, mentor_headers, booking["id"], "confirm")
    assert confirmed.json()["status"] == "confirmed"

    response = await api.post(
        f"{BOOKINGS}/{booking['id']}/cancel", json={"reason": "Sick"}, headers=mentee[1]
    )
    cancelled = response.json()
    assert (cancelled["status"], cancelled["cancelled_by"], cancelled["cancel_reason"]) == (
        "cancelled",
        "mentee",
        "Sick",
    )


async def test_mentor_declines_a_request(
    api: AsyncClient, mentor: tuple[str, Headers], mentee: tuple[User, Headers]
) -> None:
    booking = await book(api, mentee[1], mentor[0], at(2, 10))

    declined = (await act(api, mentor[1], booking["id"], "decline")).json()

    assert (declined["status"], declined["cancelled_by"]) == ("cancelled", "mentor")


async def test_refused_state_changes(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    mentor_id, mentor_headers = mentor
    booking = await book(api, mentee[1], mentor_id, at(2, 10))
    await create_user(db_session, "stranger@example.com")
    stranger = bearer(await login(api, "stranger@example.com"))

    wrong_party = await act(api, mentee[1], booking["id"], "confirm")
    assert (wrong_party.status_code, wrong_party.json()["code"]) == (403, "permission_denied")

    not_theirs = await act(api, stranger, booking["id"], "cancel")
    assert (not_theirs.status_code, not_theirs.json()["code"]) == (404, "booking_not_found")

    await act(api, mentor_headers, booking["id"], "confirm")
    twice = await act(api, mentor_headers, booking["id"], "confirm")
    assert (twice.status_code, twice.json()["code"]) == (409, "booking_state_conflict")

    too_early = await act(api, mentor_headers, booking["id"], "complete")
    assert (too_early.status_code, too_early.json()["code"]) == (422, "booking_time_rule")


async def test_mentor_completes_a_finished_session(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    past = await insert(db_session, mentor[0], mentee[0], at(-2, 10), BookingStatus.CONFIRMED)

    response = await act(api, mentor[1], str(past.id), "complete")

    assert response.json()["status"] == "completed"


async def test_stale_pending_bookings_expire(
    db_session: AsyncSession, mentor: tuple[str, Headers], mentee: tuple[User, Headers]
) -> None:
    stale = await insert(db_session, mentor[0], mentee[0], at(-1, 10), BookingStatus.PENDING)
    future = await insert(db_session, mentor[0], mentee[0], at(3, 10), BookingStatus.PENDING)
    service = BookingService(db_session, None, None)  # type: ignore[arg-type]

    assert await service.expire_stale() == 1

    await db_session.refresh(stale)
    await db_session.refresh(future)
    assert (stale.status, future.status) == (BookingStatus.EXPIRED, BookingStatus.PENDING)


# --- reading ----------------------------------------------------------------------------


async def test_each_party_sees_only_its_bookings(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    mentor_id, mentor_headers = mentor
    booking = await book(api, mentee[1], mentor_id, at(2, 10))
    await create_user(db_session, "stranger@example.com")
    stranger = bearer(await login(api, "stranger@example.com"))

    for headers in (mentee[1], mentor_headers):
        assert [b["id"] for b in (await api.get(BOOKINGS, headers=headers)).json()["items"]] == [
            booking["id"]
        ]
        assert (await api.get(f"{BOOKINGS}/{booking['id']}", headers=headers)).status_code == 200
    assert (await api.get(BOOKINGS, headers=stranger)).json()["items"] == []
    assert (await api.get(f"{BOOKINGS}/{booking['id']}", headers=stranger)).status_code == 404
    assert (await api.get(BOOKINGS)).status_code == 401


async def test_list_filters_and_pages(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    mentor_id, user, headers = mentor[0], mentee[0], mentee[1]
    old = await insert(db_session, mentor_id, user, at(-3, 10), BookingStatus.COMPLETED)
    older = await insert(db_session, mentor_id, user, at(-5, 10), BookingStatus.EXPIRED)
    soon = await insert(db_session, mentor_id, user, at(1, 10), BookingStatus.PENDING)
    later = await insert(db_session, mentor_id, user, at(4, 10), BookingStatus.CONFIRMED)

    async def ids(**params: Any) -> list[str]:
        response = await api.get(BOOKINGS, params=params, headers=headers)
        assert response.status_code == 200, response.text
        return [b["id"] for b in response.json()["items"]]

    assert await ids() == [str(soon.id), str(later.id)]
    assert await ids(period="past") == [str(old.id), str(older.id)]
    assert await ids(period="past", status="expired") == [str(older.id)]

    first = (await api.get(BOOKINGS, params={"limit": 1}, headers=headers)).json()
    assert [b["id"] for b in first["items"]] == [str(soon.id)]
    assert first["has_more"] is True
    second = await ids(limit=1, cursor=first["next_cursor"])
    assert second == [str(later.id)]
