from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.leads.classification import classify_lead
from app.modules.leads.models import Lead
from app.modules.users.models import UserRole
from app.outbox.models import OutboxEvent
from tests.fakes import FakeLLM
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.leads.test_leads_api import URL, form, lead

pytestmark = pytest.mark.integration

READY = {"topic": "programming", "intent": "ready"}


async def test_a_lead_is_sorted_by_its_goal_alone(
    api: AsyncClient, db_session: AsyncSession
) -> None:
    await api.post(URL, json=form())
    stored = await lead(db_session)
    event = await db_session.scalar(select(OutboxEvent).where(OutboxEvent.topic == "lead_saved"))
    assert event is not None
    assert event.payload == {"lead_id": str(stored.id)}

    llm = FakeLLM(data=READY)
    await classify_lead(stored.id, session=db_session, llm=llm)

    await db_session.refresh(stored)
    assert (stored.topic, stored.intent) == ("programming", "ready")
    prompt = llm.calls[0][0].content
    assert stored.goal in prompt
    assert stored.name not in prompt
    assert stored.email not in prompt


async def test_a_new_goal_is_sorted_again(api: AsyncClient, db_session: AsyncSession) -> None:
    await api.post(URL, json=form())
    stored = await lead(db_session)

    class SentAgain(FakeLLM):
        async def generate(self, *args: Any, **kwargs: Any) -> Any:
            stmt = update(Lead).values(goal="I want to learn how to draw")
            await db_session.execute(stmt.execution_options(synchronize_session=False))
            return await super().generate(*args, **kwargs)

    await classify_lead(stored.id, session=db_session, llm=SentAgain(data=READY))
    await db_session.refresh(stored)
    assert stored.topic is None

    await classify_lead(stored.id, session=db_session, llm=FakeLLM(data=READY))
    await api.post(URL, json=form(goal="Something new to learn"))
    await db_session.refresh(stored)
    assert (stored.topic, stored.intent) == (None, None)


async def test_admins_filter_by_intent(api: AsyncClient, db_session: AsyncSession) -> None:
    await create_user(db_session, "admin@example.com", role=UserRole.ADMIN)
    admin = bearer(await login(api, "admin@example.com"))
    await api.post(URL, json=form())
    await api.post(URL, json=form(email="bob@example.com"))
    await classify_lead((await lead(db_session)).id, session=db_session, llm=FakeLLM(data=READY))

    async def emails(**params: str) -> list[str]:
        response = await api.get("/api/v1/admin/leads", params=params, headers=admin)
        return [item["email"] for item in response.json()["items"]]

    assert await emails(intent="ready") == ["ann@example.com"]
    assert await emails(intent="unclear") == []
    assert len(await emails()) == 2
    wrong = await api.get("/api/v1/admin/leads", params={"intent": "hot"}, headers=admin)
    assert wrong.status_code == 422
