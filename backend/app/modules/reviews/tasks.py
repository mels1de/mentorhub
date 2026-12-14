import asyncio
import uuid

from app.core.config import Settings, get_settings
from app.integrations.exceptions import IntegrationUnavailableError
from app.modules.ai.worker import ai_resources
from app.modules.reviews.moderation import moderate
from app.worker.celery_app import celery_app


async def _moderate(review_id: uuid.UUID, settings: Settings) -> str | None:
    async with ai_resources(settings) as ai:
        return await moderate(review_id, session=ai.session, llm=ai.llm)


@celery_app.task(
    name="ai.moderate_review",
    autoretry_for=(IntegrationUnavailableError,),
    retry_backoff=30,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
    soft_time_limit=150,
    time_limit=180,
)
def moderate_review(review_id: str) -> str | None:
    return asyncio.run(_moderate(uuid.UUID(review_id), get_settings()))
