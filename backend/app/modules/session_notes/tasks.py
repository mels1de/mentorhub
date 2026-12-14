import asyncio
import uuid

from celery import Task

from app.core.config import Settings, get_settings
from app.integrations.exceptions import IntegrationUnavailableError
from app.modules.ai.worker import WAITED_RETRIES, ai_resources, waited_countdown
from app.modules.session_notes.jobs import draft_summary
from app.worker.celery_app import celery_app


async def _draft(settings: Settings, notes_id: uuid.UUID, *, last_try: bool) -> str | None:
    async with ai_resources(settings) as ai:
        return await draft_summary(notes_id, session=ai.session, llm=ai.llm, last_try=last_try)


@celery_app.task(
    name="ai.summarize_notes",
    bind=True,
    max_retries=WAITED_RETRIES,
    soft_time_limit=150,
    time_limit=180,
)
def summarize_notes(self: Task[[str], str | None], notes_id: str) -> str | None:
    last_try = self.request.retries >= WAITED_RETRIES
    try:
        return asyncio.run(_draft(get_settings(), uuid.UUID(notes_id), last_try=last_try))
    except IntegrationUnavailableError as exc:
        raise self.retry(exc=exc, countdown=waited_countdown(self.request.retries)) from exc
