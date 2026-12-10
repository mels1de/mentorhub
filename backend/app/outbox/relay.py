import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.outbox.models import OutboxEvent

type Dispatch = Callable[[str, dict[str, Any]], Awaitable[None]]

BATCH = 100
KEEP_PUBLISHED = timedelta(days=7)

logger = structlog.stdlib.get_logger(__name__)


def add(session: AsyncSession, topic: str, payload: dict[str, Any]) -> None:
    """Stage an event in the caller's transaction; it is published only if that commits."""
    session.add(OutboxEvent(topic=topic, payload=payload))


async def relay(session: AsyncSession, dispatch: Dispatch, *, batch: int = BATCH) -> int:
    """Publish the oldest unpublished events; return how many went out.

    FOR UPDATE SKIP LOCKED lets several relays (beat runs, after-commit kicks) work at once
    without publishing a row twice. At-least-once: a crash after dispatch but before the
    commit publishes that row again, so consumers must be idempotent.
    """
    rows = (
        await session.scalars(
            select(OutboxEvent)
            .where(OutboxEvent.published_at.is_(None))
            .order_by(OutboxEvent.created_at, OutboxEvent.id)
            .limit(batch)
            .with_for_update(skip_locked=True)
        )
    ).all()
    published = 0
    for row in rows:
        try:
            await dispatch(row.topic, row.payload)
        except Exception as exc:
            row.attempts += 1
            row.last_error = f"{type(exc).__name__}: {exc}"[:500]
            # The broker is probably down: the rest would fail too. Keep the order, retry later.
            logger.warning("outbox_dispatch_failed", event_id=str(row.id), topic=row.topic)
            break
        row.published_at = datetime.now(UTC)
        published += 1
    await session.commit()
    return published


async def purge(session: AsyncSession, *, now: datetime | None = None) -> int:
    cutoff = (now or datetime.now(UTC)) - KEEP_PUBLISHED
    result = await session.execute(delete(OutboxEvent).where(OutboxEvent.published_at < cutoff))
    await session.commit()
    return int(getattr(result, "rowcount", 0) or 0)


async def in_thread(function: Callable[[], object]) -> None:
    """Celery's .delay() does blocking network I/O; keep it off the event loop."""
    await asyncio.to_thread(function)
