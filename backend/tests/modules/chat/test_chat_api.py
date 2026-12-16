from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.models import BookingStatus
from app.modules.chat.router import MESSAGES_PER_MINUTE
from app.modules.users.models import UserRole
from app.realtime.router import get_publisher
from tests.fakes import FakePublisher
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.bookings.test_bookings_api import at, insert, make_mentor

pytestmark = pytest.mark.integration

type Headers = dict[str, str]
URL = "/api/v1/chats"


class Chat:
    def __init__(
        self,
        api: AsyncClient,
        db: AsyncSession,
        publisher: FakePublisher,
        mentor_id: str,
        mentor: Headers,
        mentee: Headers,
    ) -> None:
        self.api, self.db, self.publisher = api, db, publisher
        self.mentor_id, self.mentor, self.mentee = mentor_id, mentor, mentee

    async def open(self) -> str:
        response = await self.api.post(URL, json={"mentor_id": self.mentor_id}, headers=self.mentee)
        assert response.status_code == 200, response.text
        chat_id: str = response.json()["id"]
        return chat_id

    async def send(self, chat_id: str, headers: Headers, body: str = "Hi!") -> Any:
        return await self.api.post(
            f"{URL}/{chat_id}/messages", json={"body": body}, headers=headers
        )

    async def unread(self, headers: Headers) -> int:
        count: int = (await self.api.get(f"{URL}/unread", headers=headers)).json()["count"]
        return count


@pytest.fixture
async def chat(app: FastAPI, api: AsyncClient, db_session: AsyncSession) -> Chat:
    publisher = FakePublisher()
    app.dependency_overrides[get_publisher] = lambda: publisher
    mentor_id, mentor = await make_mentor(api, db_session, "mentor@example.com")
    await create_user(db_session, "peter.k@example.com")
    mentee = bearer(await login(api, "peter.k@example.com"))
    return Chat(api, db_session, publisher, mentor_id, mentor, mentee)


async def test_a_mentee_and_a_mentor_talk_and_see_what_is_unread(chat: Chat) -> None:
    chat_id = await chat.open()
    assert await chat.open() == chat_id  # one thread per pair

    sent = await chat.send(chat_id, chat.mentee, "  Can we talk about system design?  ")
    assert sent.status_code == 201
    assert (sent.json()["body"], sent.json()["mine"]) == ("Can we talk about system design?", True)
    assert await chat.unread(chat.mentor) == 1
    assert await chat.unread(chat.mentee) == 0

    listed = (await chat.api.get(URL, headers=chat.mentor)).json()["items"]
    assert len(listed) == 1
    assert listed[0]["other_name"] == "peter.k"
    assert listed[0]["unread"] == 1
    assert listed[0]["last_message"]["mine"] is False

    await chat.send(chat_id, chat.mentor, "Sure, on Monday.")
    assert await chat.unread(chat.mentor) == 0  # answering means having read
    assert await chat.unread(chat.mentee) == 1

    read = await chat.api.put(f"{URL}/{chat_id}/read", headers=chat.mentee)
    assert read.status_code == 204
    assert await chat.unread(chat.mentee) == 0

    page = (await chat.api.get(f"{URL}/{chat_id}/messages", headers=chat.mentee)).json()
    assert [m["body"] for m in page["items"]] == [
        "Sure, on Monday.",
        "Can we talk about system design?",
    ]
    assert [m["mine"] for m in page["items"]] == [False, True]
    seen = (await chat.api.get(f"{URL}/{chat_id}", headers=chat.mentee)).json()
    assert seen["other_name"] != "peter.k"


async def test_a_chat_without_messages_is_not_listed(chat: Chat) -> None:
    chat_id = await chat.open()

    assert (await chat.api.get(URL, headers=chat.mentor)).json()["items"] == []
    assert (await chat.api.get(URL, headers=chat.mentee)).json()["items"] == []
    assert (await chat.api.get(f"{URL}/{chat_id}", headers=chat.mentor)).status_code == 200


async def test_both_people_get_a_push_for_a_new_message(chat: Chat) -> None:
    chat_id = await chat.open()
    await chat.send(chat_id, chat.mentee)

    pushed = [message for _, message in chat.publisher.messages]
    assert pushed == [{"type": "message", "chat_id": chat_id}] * 2
    assert len({user_id for user_id, _ in chat.publisher.messages}) == 2


async def test_older_messages_come_page_by_page(chat: Chat) -> None:
    chat_id = await chat.open()
    for number in range(5):
        await chat.send(chat_id, chat.mentee, f"message {number}")

    url = f"{URL}/{chat_id}/messages"
    first = (await chat.api.get(url, params={"limit": 3}, headers=chat.mentor)).json()
    rest = (
        await chat.api.get(
            url, params={"limit": 3, "cursor": first["next_cursor"]}, headers=chat.mentor
        )
    ).json()

    bodies = [m["body"] for m in first["items"] + rest["items"]]
    assert bodies == [f"message {n}" for n in (4, 3, 2, 1, 0)]
    assert (first["has_more"], rest["has_more"]) == (True, False)


async def test_a_booking_opens_the_same_conversation_for_both(
    chat: Chat, db_session: AsyncSession
) -> None:
    mentee = await create_user(db_session, "other@example.com")
    headers = bearer(await login(chat.api, "other@example.com"))
    booking = await insert(db_session, chat.mentor_id, mentee, at(2, 10), BookingStatus.CONFIRMED)

    body = {"booking_id": str(booking.id)}
    by_mentor = await chat.api.post(URL, json=body, headers=chat.mentor)
    by_mentee = await chat.api.post(URL, json=body, headers=headers)

    assert by_mentor.status_code == by_mentee.status_code == 200
    assert by_mentor.json()["id"] == by_mentee.json()["id"]
    assert by_mentor.json()["other_name"] == "other"


async def test_strangers_and_outsiders_see_no_conversation(
    chat: Chat, db_session: AsyncSession
) -> None:
    chat_id = await chat.open()
    await create_user(db_session, "stranger@example.com")
    stranger = bearer(await login(chat.api, "stranger@example.com"))

    for response in (
        await chat.api.get(f"{URL}/{chat_id}", headers=stranger),
        await chat.api.get(f"{URL}/{chat_id}/messages", headers=stranger),
        await chat.send(chat_id, stranger),
        await chat.api.put(f"{URL}/{chat_id}/read", headers=stranger),
    ):
        assert (response.status_code, response.json()["code"]) == (404, "chat_not_found")
    assert (await chat.api.get(URL, headers=stranger)).json()["items"] == []
    assert (await chat.api.get(f"{URL}/{chat_id}")).status_code == 401


async def test_a_mentor_cannot_start_a_conversation_out_of_nowhere(
    chat: Chat, db_session: AsyncSession
) -> None:
    started = await chat.api.post(URL, json={"mentor_id": chat.mentor_id}, headers=chat.mentor)
    assert started.status_code == 403

    await create_user(db_session, "admin@example.com", role=UserRole.ADMIN)
    admin = bearer(await login(chat.api, "admin@example.com"))
    assert (await chat.api.get(URL, headers=admin)).status_code == 403


async def test_bad_requests_are_rejected(chat: Chat) -> None:
    chat_id = await chat.open()
    both = {"mentor_id": chat.mentor_id, "booking_id": chat.mentor_id}

    assert (await chat.api.post(URL, json={}, headers=chat.mentee)).status_code == 422
    assert (await chat.api.post(URL, json=both, headers=chat.mentee)).status_code == 422
    assert (await chat.send(chat_id, chat.mentee, "   ")).status_code == 422
    assert (await chat.send(chat_id, chat.mentee, "x" * 2001)).status_code == 422
    unknown = {"mentor_id": "01900000-0000-7000-8000-000000000000"}
    missing = await chat.api.post(URL, json=unknown, headers=chat.mentee)
    assert missing.status_code == 404


async def test_a_flood_of_messages_is_slowed_down(chat: Chat) -> None:
    chat_id = await chat.open()
    for _ in range(MESSAGES_PER_MINUTE):
        assert (await chat.send(chat_id, chat.mentee)).status_code == 201

    flood = await chat.send(chat_id, chat.mentee)

    assert (flood.status_code, flood.json()["code"]) == (429, "rate_limited")
