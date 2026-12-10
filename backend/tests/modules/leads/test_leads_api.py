import csv
import io
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.leads.email_jobs import SUBJECTS, deliver_followup
from app.modules.leads.models import Lead
from app.modules.leads.service import LeadService, unsubscribe_token
from app.modules.users.models import UserRole
from app.outbox.models import OutboxEvent
from tests.fakes import FakeEmailSender
from tests.modules.auth.helpers import bearer, create_user, login

pytestmark = pytest.mark.integration

URL = "/api/v1/leads"


def form(**changes: Any) -> dict[str, Any]:
    return {
        "name": "Ann Lee",
        "email": "ann@example.com",
        "goal": "Get my first backend job with Python",
        "consent": True,
        "utm_source": "linkedin",
        "utm_campaign": "winter",
    } | changes


async def lead(session: AsyncSession, email: str = "ann@example.com") -> Lead:
    found = await session.scalar(select(Lead).where(Lead.email == email))
    assert found is not None
    return found


async def staged(session: AsyncSession) -> list[dict[str, Any]]:
    rows = await session.scalars(
        select(OutboxEvent).where(OutboxEvent.topic == "lead_followup").order_by(OutboxEvent.id)
    )
    return [row.payload for row in rows]


async def test_a_lead_is_stored_with_consent_and_the_welcome_email_staged(
    api: AsyncClient, db_session: AsyncSession
) -> None:
    response = await api.post(URL, json=form())

    assert (response.status_code, response.json()) == (202, {"status": "received"})
    stored = await lead(db_session)
    assert (stored.name, stored.utm_source, stored.utm_medium) == ("Ann Lee", "linkedin", None)
    assert stored.consent_version == "2026-12"
    assert stored.followups_sent == 1
    assert stored.next_followup_at is not None
    assert stored.next_followup_at - stored.consent_at == timedelta(days=3)
    assert await staged(db_session) == [{"lead_id": str(stored.id), "step": 0}]


async def test_a_known_email_gets_the_same_answer_and_no_second_welcome(
    api: AsyncClient, db_session: AsyncSession
) -> None:
    await api.post(URL, json=form())
    again = await api.post(URL, json=form(email="ANN@example.com", goal="Switch to Go, maybe"))

    assert (again.status_code, again.json()) == (202, {"status": "received"})
    assert (await lead(db_session)).goal == "Switch to Go, maybe"
    assert len(await staged(db_session)) == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"consent": False},
        {"consent": None},
        {"email": "not-an-email"},
        {"goal": "short"},
        {"name": "two\nlines"},
        {"utm_source": "x" * 101},
    ],
)
async def test_invalid_forms_are_422(api: AsyncClient, changes: dict[str, Any]) -> None:
    response = await api.post(URL, json=form(**changes))

    assert (response.status_code, response.json()["code"]) == (422, "validation_error")


async def test_follow_ups_go_out_on_day_3_and_7_then_stop(
    api: AsyncClient, db_session: AsyncSession, settings: Settings
) -> None:
    await api.post(URL, json=form())
    stored = await lead(db_session)
    service = LeadService(db_session, settings)
    assert await service.stage_due_followups() == 0  # nothing due yet

    async def age(days: int) -> None:
        created = datetime.now(UTC) - timedelta(days=days, minutes=1)
        await db_session.execute(
            update(Lead)
            .where(Lead.id == stored.id)
            .values(created_at=created, next_followup_at=created + timedelta(days=days))
        )

    await age(3)
    assert await service.stage_due_followups() == 1
    await age(7)
    assert await service.stage_due_followups() == 1
    assert await service.stage_due_followups() == 0

    await db_session.refresh(stored)
    assert (stored.followups_sent, stored.next_followup_at) == (3, None)
    assert [p["step"] for p in await staged(db_session)] == [0, 1, 2]


async def test_unsubscribing_stops_the_sequence(
    api: AsyncClient, db_session: AsyncSession, settings: Settings
) -> None:
    await api.post(URL, json=form())
    stored = await lead(db_session)
    token = unsubscribe_token(stored.id, settings)

    forged = await api.post(f"{URL}/unsubscribe", json={"lead": str(stored.id), "token": "0" * 40})
    assert (forged.status_code, forged.json()["code"]) == (404, "invalid_unsubscribe_link")
    for _ in range(2):  # idempotent
        ok = await api.post(f"{URL}/unsubscribe", json={"lead": str(stored.id), "token": token})
        assert ok.status_code == 204

    await db_session.refresh(stored)
    assert stored.unsubscribed_at is not None
    assert stored.next_followup_at is None
    sender = FakeEmailSender()
    sent = await deliver_followup(
        stored.id, 1, session=db_session, sender=sender, settings=settings
    )
    assert not sent
    assert sender.outbox == []


async def test_follow_up_emails_carry_the_goal_and_an_unsubscribe_link(
    api: AsyncClient, db_session: AsyncSession, settings: Settings
) -> None:
    await api.post(URL, json=form())
    stored = await lead(db_session)
    sender = FakeEmailSender()

    assert await deliver_followup(
        stored.id, 0, session=db_session, sender=sender, settings=settings
    )

    [message] = sender.outbox
    assert (message.to, message.subject) == ("ann@example.com", SUBJECTS[0])
    assert "Get my first backend job with Python" in message.text
    assert (
        f"/unsubscribe?lead={stored.id}&token={unsubscribe_token(stored.id, settings)}"
        in message.text
    )


async def test_admins_list_and_export_leads(api: AsyncClient, db_session: AsyncSession) -> None:
    await api.post(URL, json=form())
    await api.post(URL, json=form(name="=HYPERLINK(1)", email="bob@example.com"))
    await create_user(db_session, "admin@example.com", role=UserRole.ADMIN)
    await create_user(db_session, "mentee@example.com")
    admin = bearer(await login(api, "admin@example.com"))
    mentee = bearer(await login(api, "mentee@example.com"))

    page = (await api.get("/api/v1/admin/leads", params={"q": "bob"}, headers=admin)).json()
    assert [item["email"] for item in page["items"]] == ["bob@example.com"]

    export = await api.get("/api/v1/admin/leads/export.csv", headers=admin)
    assert export.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(export.text)))
    assert sorted(r["email"] for r in rows) == ["ann@example.com", "bob@example.com"]
    # Formula-looking cells are defused so Excel shows text instead of running them.
    assert {r["name"] for r in rows} == {"Ann Lee", "'=HYPERLINK(1)"}

    for url in ("/api/v1/admin/leads", "/api/v1/admin/leads/export.csv"):
        assert (await api.get(url, headers=mentee)).status_code == 403
        assert (await api.get(url)).status_code == 401
