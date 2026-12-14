from collections.abc import Awaitable, Callable
from typing import Annotated

import structlog
from fastapi import Depends
from starlette.concurrency import run_in_threadpool

type Kick = Callable[[], Awaitable[None]]

logger = structlog.stdlib.get_logger(__name__)


async def kick() -> None:
    """Call after a commit that staged events: they go out now instead of at the next beat."""
    # Imported here: the tasks import every module that stages events.
    from app.outbox.tasks import relay

    try:
        await run_in_threadpool(relay.delay)
    except Exception:
        # Best effort: beat publishes the event within seconds anyway.
        logger.warning("outbox_kick_failed", exc_info=True)


def get_kick() -> Kick:
    return kick


KickDep = Annotated[Kick, Depends(get_kick)]
