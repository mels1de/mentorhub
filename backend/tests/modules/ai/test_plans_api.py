import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.modules.ai.models import LearningPlan, PlanStatus
from app.modules.ai.plans import STALE_AFTER, write_plan
from app.modules.ai.schemas import PlanDraft
from app.modules.notifications.models import Notification
from app.outbox.models import OutboxEvent
from tests.fakes import FakeLLM, FakePublisher
from tests.modules.auth.helpers import bearer, create_user, login

PLANS = "/api/v1/ai/plans"
BODY = {"goal": "I want my first backend job", "level": "beginner", "hours_per_week": 6}
WEEK = {"topic": "HTTP", "tasks": ["Read a request", "Write a request"], "result": "A client"}
DRAFT = {"weeks": [WEEK] * 8}

type Headers = dict[str, str]


@pytest.mark.parametrize("weeks", [[WEEK] * 7, [WEEK] * 9, [{**WEEK, "tasks": ["One"]}] * 8])
def test_a_plan_has_eight_full_weeks(weeks: list[dict[str, Any]]) -> None:
    with pytest.raises(ValidationError):
        PlanDraft.model_validate({"weeks": weeks})


async def ask(api: AsyncClient, headers: Headers) -> str:
    response = await api.post(PLANS, json=BODY, headers=headers)
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "pending"
    plan_id: str = response.json()["id"]
    return plan_id


async def write(
    session: AsyncSession,
    plan_id: str,
    llm: FakeLLM | None,
    *,
    last_try: bool = False,
    publisher: FakePublisher | None = None,
) -> PlanStatus | None:
    return await write_plan(
        uuid.UUID(plan_id),
        session=session,
        llm=llm,
        publisher=publisher or FakePublisher(),
        last_try=last_try,
    )


async def status(api: AsyncClient, headers: Headers, plan_id: str) -> str:
    result: str = (await api.get(f"{PLANS}/{plan_id}", headers=headers)).json()["status"]
    return result


@pytest.mark.integration
async def test_a_plan_is_written_in_the_background(
    ai_api: AsyncClient, db_session: AsyncSession, mentee: Headers
) -> None:
    llm, publisher = FakeLLM(data=DRAFT), FakePublisher()
    plan_id = await ask(ai_api, mentee)
    event = await db_session.scalar(select(OutboxEvent).where(OutboxEvent.topic == "learning_plan"))
    assert event is not None
    assert event.payload == {"plan_id": plan_id}
    assert llm.calls == []

    assert await write(db_session, plan_id, llm, publisher=publisher) is PlanStatus.READY

    plan = (await ai_api.get(f"{PLANS}/{plan_id}", headers=mentee)).json()
    assert (plan["status"], len(plan["weeks"]), plan["done_weeks"]) == ("ready", 8, [])
    assert plan["weeks"][0] == WEEK
    assert "Level: beginner. Time: 6 hours" in llm.calls[0][0].content
    notification = await db_session.scalar(select(Notification))
    assert notification is not None
    assert notification.link == f"/plans/{plan_id}"
    assert len(publisher.messages) == 1

    # The broker may deliver a task twice.
    assert await write(db_session, plan_id, llm, publisher=publisher) is None
    assert (len(llm.calls), len(publisher.messages)) == (1, 1)


@pytest.mark.integration
async def test_an_unavailable_model_is_retried_until_the_last_try(
    ai_api: AsyncClient, db_session: AsyncSession, mentee: Headers
) -> None:
    llm = FakeLLM(error=IntegrationUnavailableError("down"))
    plan_id = await ask(ai_api, mentee)

    with pytest.raises(IntegrationUnavailableError):
        await write(db_session, plan_id, llm)
    assert await status(ai_api, mentee, plan_id) == "pending"

    assert await write(db_session, plan_id, llm, last_try=True) is PlanStatus.FAILED
    assert await status(ai_api, mentee, plan_id) == "failed"


@pytest.mark.integration
async def test_a_malformed_answer_gets_a_second_attempt(
    ai_api: AsyncClient, db_session: AsyncSession, mentee: Headers
) -> None:
    llm = FakeLLM(error=IntegrationError("not a plan"))
    plan_id = await ask(ai_api, mentee)

    assert await write(db_session, plan_id, llm) is PlanStatus.FAILED
    assert len(llm.calls) == 2


@pytest.mark.integration
async def test_one_plan_at_a_time_unless_the_old_one_is_stuck(
    ai_api: AsyncClient, db_session: AsyncSession, mentee: Headers
) -> None:
    first = await ask(ai_api, mentee)
    again = await ai_api.post(PLANS, json=BODY, headers=mentee)
    assert (again.status_code, again.json()["code"]) == (409, "plan_conflict")

    long_ago = datetime.now(UTC) - STALE_AFTER - timedelta(minutes=1)
    await db_session.execute(update(LearningPlan).values(created_at=long_ago))
    await db_session.commit()
    second = await ask(ai_api, mentee)

    assert await status(ai_api, mentee, first) == "failed"
    listed = (await ai_api.get(PLANS, headers=mentee)).json()["items"]
    assert [plan["id"] for plan in listed] == [second, first]


@pytest.mark.integration
async def test_weeks_are_ticked_off(
    ai_api: AsyncClient, db_session: AsyncSession, mentee: Headers
) -> None:
    plan_id = await ask(ai_api, mentee)

    async def tick(week: int, *, done: bool = True) -> Any:
        url = f"{PLANS}/{plan_id}/weeks/{week}"
        return await ai_api.put(url, json={"done": done}, headers=mentee)

    assert (await tick(1)).status_code == 409
    await write(db_session, plan_id, FakeLLM(data=DRAFT))

    await tick(2)
    await tick(1)
    assert (await tick(1)).json()["done_weeks"] == [1, 2]
    assert (await tick(2, done=False)).json()["done_weeks"] == [1]
    assert (await tick(9)).status_code == 422


@pytest.mark.integration
async def test_plans_are_private(
    ai_api: AsyncClient, db_session: AsyncSession, mentee: Headers
) -> None:
    url = f"{PLANS}/{await ask(ai_api, mentee)}"
    await create_user(db_session, "other@example.com")
    other = bearer(await login(ai_api, "other@example.com"))

    assert (await ai_api.get(url)).status_code == 401
    assert (await ai_api.get(url, headers=other)).status_code == 404
    body = {"done": True}
    assert (await ai_api.put(f"{url}/weeks/1", json=body, headers=other)).status_code == 404
    assert (await ai_api.delete(url, headers=other)).status_code == 404
    assert (await ai_api.get(PLANS, headers=other)).json()["items"] == []

    assert (await ai_api.delete(url, headers=mentee)).status_code == 204
    assert (await ai_api.get(url, headers=mentee)).status_code == 404


@pytest.mark.integration
async def test_bad_requests(ai_api: AsyncClient, mentee: Headers) -> None:
    for wrong in ({"goal": "short"}, {"level": "guru"}, {"hours_per_week": 0}):
        response = await ai_api.post(PLANS, json=BODY | wrong, headers=mentee)
        assert response.status_code == 422
    assert (await ai_api.post(PLANS, json=BODY)).status_code == 401
