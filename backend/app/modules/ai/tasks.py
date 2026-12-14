import asyncio
import uuid

import httpx

from app.core.config import Settings, get_settings
from app.integrations.exceptions import IntegrationUnavailableError
from app.integrations.llm.factory import create_embeddings
from app.modules.ai.indexing import Indexer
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
