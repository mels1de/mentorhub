import asyncio
import uuid

import httpx
from celery import Task

from app.core.config import Settings, get_settings
from app.integrations.exceptions import IntegrationUnavailableError
from app.integrations.llm.factory import create_embeddings, create_llm
from app.modules.ai.indexing import Indexer
from app.modules.ai.plans import write_plan
from app.realtime import RedisPublisher
from app.worker.celery_app import celery_app
from app.worker.runtime import task_resources


async def _index(settings: Settings, mentor_ids: list[uuid.UUID] | None) -> int:
    async with httpx.AsyncClient() as http, task_resources(settings) as resources:
        embeddings = create_embeddings(settings, http)
        if embeddings is None:
            return 0
        indexer = Indexer(resources.session, embeddings)
        if mentor_ids is not None:
            return await indexer.mentors(mentor_ids)
        return await indexer.knowledge() + await indexer.mentors()


@celery_app.task(
    name="ai.index_mentor",
    autoretry_for=(IntegrationUnavailableError,),
    retry_backoff=30,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def index_mentor(mentor_id: str) -> int:
    return asyncio.run(_index(get_settings(), [uuid.UUID(mentor_id)]))


@celery_app.task(name="ai.reindex", soft_time_limit=600, time_limit=660)
def reindex() -> int:
    """Hourly and by hand (`make ai-index`): everything new or changed, e.g. a renamed skill."""
    return asyncio.run(_index(get_settings(), None))


PLAN_RETRIES = 4


async def _write_plan(settings: Settings, plan_id: uuid.UUID, *, last_try: bool) -> str | None:
    async with httpx.AsyncClient() as http, task_resources(settings) as resources:
        return await write_plan(
            plan_id,
            session=resources.session,
            llm=create_llm(settings, http),
            publisher=RedisPublisher(resources.redis),
            last_try=last_try,
        )


# Two attempts of at most two silent minutes each fit into the limit.
@celery_app.task(
    name="ai.write_plan", bind=True, max_retries=PLAN_RETRIES, soft_time_limit=270, time_limit=300
)
def write_learning_plan(self: Task[[str], str | None], plan_id: str) -> str | None:
    last_try = self.request.retries >= PLAN_RETRIES
    try:
        return asyncio.run(_write_plan(get_settings(), uuid.UUID(plan_id), last_try=last_try))
    except IntegrationUnavailableError as exc:
        # Somebody is waiting: 10, 20, 40, 80 seconds instead of the usual minutes.
        raise self.retry(exc=exc, countdown=10 * 2**self.request.retries) from exc
