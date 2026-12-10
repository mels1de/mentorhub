import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.schemas import NewNotification
from app.modules.notifications.service import NotificationService
from app.modules.users.models import User
from tests.modules.auth.helpers import bearer, create_user, login

pytestmark = pytest.mark.integration

URL = "/api/v1/notifications"
type Headers = dict[str, str]


@pytest.fixture
async def user(db_session: AsyncSession) -> User:
    return await create_user(db_session, "user@example.com")


@pytest.fixture
async def headers(api: AsyncClient, user: User) -> Headers:
    return bearer(await login(api, "user@example.com"))


async def notify(session: AsyncSession, user: User, title: str, key: str | None = None) -> None:
    new = NewNotification(user.id, "test", title, "Body", "/bookings", key)
    await NotificationService(session).add(new)
    await session.commit()


async def count(api: AsyncClient, headers: Headers) -> int:
    value: int = (await api.get(f"{URL}/unread-count", headers=headers)).json()["count"]
    return value


async def test_newest_first_with_cursor_pages(
    api: AsyncClient, db_session: AsyncSession, user: User, headers: Headers
) -> None:
    for title in ("first", "second", "third"):
        await notify(db_session, user, title)

    page = (await api.get(URL, params={"limit": 2}, headers=headers)).json()
    rest = (
        await api.get(URL, params={"limit": 2, "cursor": page["next_cursor"]}, headers=headers)
    ).json()

    assert [n["title"] for n in page["items"] + rest["items"]] == ["third", "second", "first"]
    assert page["items"][0]["read_at"] is None
    assert rest["has_more"] is False


async def test_reading_one_and_all(
    api: AsyncClient, db_session: AsyncSession, user: User, headers: Headers
) -> None:
    for title in ("a", "b", "c"):
        await notify(db_session, user, title)
    assert await count(api, headers) == 3
    first_id = (await api.get(URL, headers=headers)).json()["items"][0]["id"]

    assert (await api.post(f"{URL}/{first_id}/read", headers=headers)).status_code == 204
    assert (await api.post(f"{URL}/{first_id}/read", headers=headers)).status_code == 204
    assert await count(api, headers) == 2
    unread = (await api.get(URL, params={"unread_only": True}, headers=headers)).json()["items"]
    assert first_id not in [n["id"] for n in unread]

    assert (await api.post(f"{URL}/read-all", headers=headers)).json() == {"marked": 2}
    assert await count(api, headers) == 0


async def test_same_dedupe_key_is_stored_once(
    api: AsyncClient, db_session: AsyncSession, user: User, headers: Headers
) -> None:
    await notify(db_session, user, "once", key="booking:1:confirmed")
    await notify(db_session, user, "once again", key="booking:1:confirmed")

    assert [n["title"] for n in (await api.get(URL, headers=headers)).json()["items"]] == ["once"]


async def test_other_peoples_notifications_are_invisible(
    api: AsyncClient, db_session: AsyncSession, user: User, headers: Headers
) -> None:
    other = await create_user(db_session, "other@example.com")
    await notify(db_session, other, "private")
    their_id = (await api.get(URL, headers=bearer(await login(api, "other@example.com")))).json()[
        "items"
    ][0]["id"]

    assert (await api.get(URL, headers=headers)).json()["items"] == []
    response = await api.post(f"{URL}/{their_id}/read", headers=headers)
    assert (response.status_code, response.json()["code"]) == (404, "notification_not_found")
    missing = await api.post(f"{URL}/{uuid.uuid4()}/read", headers=headers)
    assert missing.status_code == 404
    assert (await api.get(URL)).status_code == 401
