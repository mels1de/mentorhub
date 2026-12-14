import uuid
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.modules.bookings.models import BookingStatus
from app.modules.notifications.models import Notification
from app.modules.session_notes.jobs import draft_summary
from app.modules.session_notes.models import NotesStatus, SessionNotes
from app.outbox.kick import get_kick
from app.outbox.models import OutboxEvent
from tests.fakes import FakeLLM
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.bookings.test_bookings_api import at, insert, make_mentor

pytestmark = pytest.mark.integration

type Headers = dict[str, str]

NOTES = {"notes": "CV is too long, cut it to one page. Honestly a bit lazy."}
DRAFT = {"summary": "You talked about your CV.", "action_items": ["Cut the CV to one page"]}


class Session:
    """A finished session with its two people."""

    def __init__(
        self, api: AsyncClient, db: AsyncSession, url: str, mentor: Headers, mentee: Headers
    ) -> None:
        self.api, self.db, self.url, self.mentor, self.mentee = api, db, url, mentor, mentee

    async def write(self, **changes: Any) -> Any:
        return await self.api.put(self.url, json=NOTES | changes, headers=self.mentor)

    async def share(self, **changes: Any) -> Any:
        return await self.api.put(f"{self.url}/summary", json=DRAFT | changes, headers=self.mentor)

    async def read(self, headers: Headers) -> Any:
        return await self.api.get(self.url, headers=headers)

    async def draft(self, llm: FakeLLM | None, *, last_try: bool = False) -> NotesStatus | None:
        notes_id = await self.db.scalar(select(SessionNotes.id))
        assert notes_id is not None
        return await draft_summary(notes_id, session=self.db, llm=llm, last_try=last_try)


@pytest.fixture
async def finished(app: FastAPI, api: AsyncClient, db_session: AsyncSession) -> Session:
    async def no_broker() -> None:
        return None

    app.dependency_overrides[get_kick] = lambda: no_broker
    mentor_id, mentor = await make_mentor(api, db_session, "mentor@example.com")
    user = await create_user(db_session, "mentee@example.com")
    booking = await insert(db_session, mentor_id, user, at(-2, 10), BookingStatus.COMPLETED)
    mentee = bearer(await login(api, "mentee@example.com"))
    url = f"/api/v1/bookings/{booking.id}/notes"
    return Session(api, db_session, url, mentor, mentee)


async def test_the_mentee_sees_the_summary_only_after_the_mentor_shares_it(
    finished: Session,
) -> None:
    saved = await finished.write()
    assert (saved.status_code, saved.json()["status"]) == (200, "pending")
    event = await finished.db.scalar(
        select(OutboxEvent).where(OutboxEvent.topic == "session_notes")
    )
    assert event is not None

    llm = FakeLLM(data=DRAFT)
    assert await finished.draft(llm) is NotesStatus.READY
    assert NOTES["notes"] in llm.calls[0][0].content
    draft = (await finished.read(finished.mentor)).json()
    assert (draft["summary"], draft["shared_at"]) == (DRAFT["summary"], None)
    hidden = await finished.read(finished.mentee)
    assert (hidden.status_code, hidden.json()["code"]) == (404, "notes_not_found")

    shared = await finished.share(summary="You talked about your CV and GitHub.")
    assert shared.status_code == 200
    seen = (await finished.read(finished.mentee)).json()
    assert seen["summary"] == "You talked about your CV and GitHub."
    assert seen["action_items"] == DRAFT["action_items"]
    assert seen["notes"] is None
    kinds = (await finished.db.scalars(select(Notification.kind))).all()
    assert kinds == ["session_summary"]


async def test_shared_notes_are_not_replaced_by_a_new_draft(finished: Session) -> None:
    await finished.write()
    await finished.share()

    again = await finished.write(notes="Completely different notes about the session.")
    assert (again.status_code, again.json()["code"]) == (409, "notes_shared")
    assert await finished.draft(FakeLLM(data=DRAFT | {"summary": "Other"})) is None

    # The summary itself can still be corrected, without another notification.
    assert (await finished.share(summary="Corrected.")).status_code == 200
    assert (await finished.read(finished.mentee)).json()["summary"] == "Corrected."
    assert len((await finished.db.scalars(select(Notification.id))).all()) == 1


async def test_new_notes_drop_the_old_draft(finished: Session) -> None:
    await finished.write()
    await finished.draft(FakeLLM(data=DRAFT))

    saved = (await finished.write(notes="New notes, long enough to be saved.")).json()

    assert (saved["status"], saved["summary"], saved["action_items"]) == ("pending", None, [])


async def test_without_an_ai_answer_the_mentor_writes_the_summary(finished: Session) -> None:
    await finished.write()
    down = FakeLLM(error=IntegrationUnavailableError("down"))
    with pytest.raises(IntegrationUnavailableError):
        await finished.draft(down)
    assert await finished.draft(down, last_try=True) is NotesStatus.FAILED

    await finished.write()
    assert await finished.draft(FakeLLM(error=IntegrationError("?"))) is NotesStatus.FAILED
    await finished.write()
    assert await finished.draft(None) is NotesStatus.FAILED

    assert (await finished.share()).json()["status"] == "ready"


async def test_who_may_write_notes(finished: Session) -> None:
    api, url = finished.api, finished.url
    await create_user(finished.db, "other@example.com")
    other = bearer(await login(api, "other@example.com"))

    assert (await api.put(url, json=NOTES)).status_code == 401
    assert (await api.put(url, json=NOTES, headers=finished.mentee)).status_code == 403
    assert (await api.put(url, json=NOTES, headers=other)).status_code == 404
    assert (await api.get(url, headers=other)).status_code == 404
    assert (await finished.write(notes="short")).status_code == 422
    assert (await finished.share()).status_code == 404


async def test_notes_need_a_completed_session(finished: Session) -> None:
    mentor_id, mentor = await make_mentor(finished.api, finished.db, "second@example.com")
    user = await create_user(finished.db, "third@example.com")
    booking = await insert(finished.db, mentor_id, user, at(3, 10), BookingStatus.CONFIRMED)

    response = await finished.api.put(
        f"/api/v1/bookings/{booking.id}/notes", json=NOTES, headers=mentor
    )

    assert (response.status_code, response.json()["code"]) == (422, "notes_not_allowed")


async def test_unknown_notes_are_skipped(db_session: AsyncSession) -> None:
    llm = FakeLLM(data=DRAFT)
    assert await draft_summary(uuid.uuid7(), session=db_session, llm=llm, last_try=True) is None
    assert llm.calls == []
