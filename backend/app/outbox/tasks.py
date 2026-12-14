import asyncio
from typing import Any

from app.core.config import Settings, get_settings
from app.modules.ai.tasks import index_mentor, write_learning_plan
from app.modules.bookings.tasks import deliver_booking_event
from app.modules.leads.tasks import deliver_followup
from app.outbox import relay as outbox
from app.worker.celery_app import celery_app
from app.worker.runtime import task_resources


async def _dispatch(topic: str, payload: dict[str, Any]) -> None:
    match topic:
        case "booking":
            await outbox.in_thread(
                lambda: deliver_booking_event.delay(payload["booking_id"], payload["event"])
            )
        case "lead_followup":
            await outbox.in_thread(
                lambda: deliver_followup.delay(payload["lead_id"], payload["step"])
            )
        case "mentor_saved":
            await outbox.in_thread(lambda: index_mentor.delay(payload["mentor_id"]))
        case "learning_plan":
            await outbox.in_thread(lambda: write_learning_plan.delay(payload["plan_id"]))
        case _:
            raise ValueError(f"Unknown outbox topic {topic!r}")


async def _relay(settings: Settings) -> int:
    async with task_resources(settings) as resources:
        return await outbox.relay(resources.session, _dispatch)


async def _purge(settings: Settings) -> int:
    async with task_resources(settings) as resources:
        return await outbox.purge(resources.session)


@celery_app.task(name="outbox.relay")
def relay() -> int:
    """Run by beat every few seconds and kicked right after commits that staged events."""
    return asyncio.run(_relay(get_settings()))


@celery_app.task(name="outbox.purge")
def purge() -> int:
    return asyncio.run(_purge(get_settings()))
