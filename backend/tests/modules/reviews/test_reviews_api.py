import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.models import BookingStatus
from app.modules.reviews.models import Review
from app.modules.users.models import User
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.bookings.test_bookings_api import at, insert, make_mentor

pytestmark = pytest.mark.integration

type Headers = dict[str, str]


@pytest.fixture
async def mentor(api: AsyncClient, db_session: AsyncSession) -> tuple[str, Headers]:
    return await make_mentor(api, db_session, "mentor@example.com")


@pytest.fixture
async def mentee(api: AsyncClient, db_session: AsyncSession) -> tuple[User, Headers]:
    user = await create_user(db_session, "mentee@example.com")
    return user, bearer(await login(api, "mentee@example.com"))


async def completed(session: AsyncSession, mentor_id: str, mentee: User, days_ago: int = 2) -> str:
    booking = await insert(session, mentor_id, mentee, at(-days_ago, 10), BookingStatus.COMPLETED)
    return str(booking.id)


async def review(
    api: AsyncClient, headers: Headers, booking_id: str, rating: int, comment: str | None = None
) -> Any:
    body = {"rating": rating, "comment": comment}
    response = await api.post(f"/api/v1/bookings/{booking_id}/review", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def rating(api: AsyncClient, mentor_id: str) -> tuple[str | None, int]:
    mentor = (await api.get(f"/api/v1/mentors/{mentor_id}")).json()
    return mentor["rating_avg"], mentor["reviews_count"]


async def test_mentee_reviews_a_completed_session(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    booking_id = await completed(db_session, mentor[0], mentee[0])

    created = await review(api, mentee[1], booking_id, 5, "  Clear and helpful.  ")

    assert (created["rating"], created["comment"]) == (5, "Clear and helpful.")
    assert "mentee_id" not in created
    assert await rating(api, mentor[0]) == ("5.00", 1)


async def test_one_review_per_booking(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    booking_id = await completed(db_session, mentor[0], mentee[0])
    await review(api, mentee[1], booking_id, 5)

    response = await api.post(
        f"/api/v1/bookings/{booking_id}/review", json={"rating": 1}, headers=mentee[1]
    )

    assert (response.status_code, response.json()["code"]) == (409, "review_exists")
    assert await rating(api, mentor[0]) == ("5.00", 1)


async def test_who_and_when_may_review(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    mentor_id, mentor_headers = mentor
    done = await completed(db_session, mentor_id, mentee[0])
    upcoming = await insert(db_session, mentor_id, mentee[0], at(3, 10), BookingStatus.CONFIRMED)
    await create_user(db_session, "stranger@example.com")
    stranger = bearer(await login(api, "stranger@example.com"))

    async def post(booking_id: str, headers: Headers | None) -> tuple[int, str | None]:
        response = await api.post(
            f"/api/v1/bookings/{booking_id}/review", json={"rating": 4}, headers=headers
        )
        return response.status_code, response.json().get("code")

    assert await post(done, None) == (401, "invalid_token")
    assert await post(done, mentor_headers) == (403, "permission_denied")
    assert await post(done, stranger) == (404, "booking_not_found")
    assert await post(str(upcoming.id), mentee[1]) == (422, "review_not_allowed")


@pytest.mark.parametrize(
    "body", [{"rating": 0}, {"rating": 6}, {"rating": 3, "comment": "x" * 2001}]
)
async def test_invalid_review_is_422(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
    body: dict[str, Any],
) -> None:
    booking_id = await completed(db_session, mentor[0], mentee[0])

    response = await api.post(f"/api/v1/bookings/{booking_id}/review", json=body, headers=mentee[1])

    assert (response.status_code, response.json()["code"]) == (422, "validation_error")


async def test_rating_follows_creates_updates_and_deletes(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    mentor_id, headers = mentor[0], mentee[1]
    first = await review(api, headers, await completed(db_session, mentor_id, mentee[0], 2), 5)
    second = await review(api, headers, await completed(db_session, mentor_id, mentee[0], 4), 2)
    assert await rating(api, mentor_id) == ("3.50", 2)

    response = await api.put(f"/api/v1/reviews/{second['id']}", json={"rating": 4}, headers=headers)
    assert response.json()["rating"] == 4, response.text
    assert await rating(api, mentor_id) == ("4.50", 2)

    assert (await api.delete(f"/api/v1/reviews/{second['id']}", headers=headers)).status_code == 204
    assert await rating(api, mentor_id) == ("5.00", 1)

    await api.delete(f"/api/v1/reviews/{first['id']}", headers=headers)
    assert await rating(api, mentor_id) == (None, 0)


async def test_a_third_of_a_point_is_rounded(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    for days, stars in [(2, 5), (3, 4), (4, 4)]:
        await review(api, mentee[1], await completed(db_session, mentor[0], mentee[0], days), stars)

    assert await rating(api, mentor[0]) == ("4.33", 3)


async def test_only_the_author_edits_and_only_for_a_week(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    created = await review(api, mentee[1], await completed(db_session, mentor[0], mentee[0]), 5)
    url = f"/api/v1/reviews/{created['id']}"
    await create_user(db_session, "other@example.com")
    other = bearer(await login(api, "other@example.com"))

    assert (await api.put(url, json={"rating": 1}, headers=other)).status_code == 403
    assert (await api.delete(url, headers=other)).status_code == 403
    missing = await api.put(
        f"/api/v1/reviews/{uuid.uuid4()}", json={"rating": 1}, headers=mentee[1]
    )
    assert missing.status_code == 404

    week_ago = datetime.now(UTC) - timedelta(days=8)
    await db_session.execute(
        update(Review).where(Review.id == created["id"]).values(created_at=week_ago)
    )
    response = await api.put(url, json={"rating": 1}, headers=mentee[1])
    assert (response.status_code, response.json()["code"]) == (422, "review_locked")


async def test_reviews_are_public_newest_first_and_paged(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    mentor_id = mentor[0]
    ids = [
        (await review(api, mentee[1], await completed(db_session, mentor_id, mentee[0], d), 5))[
            "id"
        ]
        for d in (2, 3, 4)
    ]
    url = f"/api/v1/mentors/{mentor_id}/reviews"

    first = (await api.get(url, params={"limit": 2})).json()
    second = (await api.get(url, params={"limit": 2, "cursor": first["next_cursor"]})).json()

    assert [r["id"] for r in first["items"] + second["items"]] == ids[::-1]
    assert second["has_more"] is False


async def test_reviews_of_a_hidden_mentor_are_404(
    api: AsyncClient, mentor: tuple[str, Headers]
) -> None:
    await api.post("/api/v1/mentors/me/unpublish", headers=mentor[1])

    response = await api.get(f"/api/v1/mentors/{mentor[0]}/reviews")

    assert (response.status_code, response.json()["code"]) == (404, "mentor_not_found")


async def test_both_parties_can_read_the_review_of_their_booking(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    booking_id = await completed(db_session, mentor[0], mentee[0])
    url = f"/api/v1/bookings/{booking_id}/review"

    response = await api.get(url, headers=mentee[1])
    assert (response.status_code, response.json()["code"]) == (404, "review_not_found")

    created = await review(api, mentee[1], booking_id, 4)
    for headers in (mentee[1], mentor[1]):
        assert (await api.get(url, headers=headers)).json() == created


async def test_new_rating_reaches_the_cached_catalog(
    api: AsyncClient,
    db_session: AsyncSession,
    mentor: tuple[str, Headers],
    mentee: tuple[User, Headers],
) -> None:
    catalog = "/api/v1/mentors"
    assert (await api.get(catalog, params={"min_rating": "4"})).json()["total"] == 0

    await review(api, mentee[1], await completed(db_session, mentor[0], mentee[0]), 5)

    assert (await api.get(catalog, params={"min_rating": "4"})).json()["total"] == 1
