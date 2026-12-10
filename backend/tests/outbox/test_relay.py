from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.outbox import relay as outbox
from app.outbox.models import OutboxEvent

pytestmark = pytest.mark.integration


class Broker:
    def __init__(self, fail_on: int | None = None) -> None:
        self.sent: list[tuple[str, dict[str, Any]]] = []
        self.fail_on = fail_on

    async def __call__(self, topic: str, payload: dict[str, Any]) -> None:
        if self.fail_on is not None and len(self.sent) == self.fail_on:
            raise ConnectionError("broker down")
        self.sent.append((topic, payload))


async def stage(session: AsyncSession, *numbers: int) -> None:
    for n in numbers:
        outbox.add(session, "booking", {"n": n})
        await session.flush()  # distinct created_at order inside one test transaction
    await session.commit()


async def pending(session: AsyncSession) -> list[OutboxEvent]:
    stmt = select(OutboxEvent).where(OutboxEvent.published_at.is_(None))
    return list((await session.scalars(stmt.order_by(OutboxEvent.id))).all())


async def test_events_are_published_in_order_and_once(db_session: AsyncSession) -> None:
    await stage(db_session, 1, 2, 3)
    broker = Broker()

    assert await outbox.relay(db_session, broker) == 3
    assert await outbox.relay(db_session, broker) == 0
    assert [p["n"] for _, p in broker.sent] == [1, 2, 3]
    assert await pending(db_session) == []


async def test_a_broker_failure_keeps_the_rest_for_later(db_session: AsyncSession) -> None:
    await stage(db_session, 1, 2, 3)

    assert await outbox.relay(db_session, Broker(fail_on=1)) == 1

    waiting = await pending(db_session)
    assert [e.payload["n"] for e in waiting] == [2, 3]
    assert waiting[0].attempts == 1
    assert waiting[0].last_error == "ConnectionError: broker down"
    assert waiting[1].attempts == 0  # not even tried: the order is kept

    later = Broker()
    assert await outbox.relay(db_session, later) == 2
    assert [p["n"] for _, p in later.sent] == [2, 3]


async def test_old_published_events_are_purged(db_session: AsyncSession) -> None:
    await stage(db_session, 1, 2)
    await outbox.relay(db_session, Broker())
    await stage(db_session, 3)

    assert await outbox.purge(db_session, now=datetime.now(UTC) + timedelta(days=8)) == 2
    assert [e.payload["n"] for e in await pending(db_session)] == [3]
