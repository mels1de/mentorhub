from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.notifier import get_booking_notifier
from app.outbox import tasks as outbox_tasks
from app.outbox.models import OutboxEvent
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.bookings.test_bookings_api import at, body, make_mentor

pytestmark = pytest.mark.integration

type Headers = dict[str, str]


@pytest.fixture
def kicks(monkeypatch: pytest.MonkeyPatch, app: FastAPI) -> list[object]:
    """Use the real outbox notifier; record the after-commit kicks instead of enqueueing."""
    calls: list[object] = []
    monkeypatch.setattr(outbox_tasks.relay, "delay", lambda: calls.append("kick"))
    return calls


async def events(session: AsyncSession) -> list[dict[str, Any]]:
    stmt = select(OutboxEvent).where(OutboxEvent.topic == "booking")
    rows = await session.scalars(stmt.order_by(OutboxEvent.created_at))
    return [row.payload for row in rows]


async def test_the_event_is_stored_with_the_booking_or_not_at_all(
    api: AsyncClient, app: FastAPI, db_session: AsyncSession, kicks: list[object]
) -> None:
    app.dependency_overrides.pop(get_booking_notifier)
    mentor_id, mentor_headers = await make_mentor(api, db_session, "mentor@example.com")
    await create_user(db_session, "first@example.com")
    await create_user(db_session, "second@example.com")
    a = bearer(await login(api, "first@example.com"))
    b = bearer(await login(api, "second@example.com"))

    created = await api.post("/api/v1/bookings", json=body(mentor_id, at(2, 10)), headers=a)
    refused = await api.post("/api/v1/bookings", json=body(mentor_id, at(2, 10)), headers=b)
    await api.post(f"/api/v1/bookings/{created.json()['id']}/confirm", headers=mentor_headers)

    assert (created.status_code, refused.status_code) == (201, 409)
    booking_id = created.json()["id"]
    # The refused booking was rolled back together with its event: no orphan email.
    assert await events(db_session) == [
        {"booking_id": booking_id, "event": "requested"},
        {"booking_id": booking_id, "event": "confirmed"},
    ]
    assert kicks == ["kick", "kick"]
