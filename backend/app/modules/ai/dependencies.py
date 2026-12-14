from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request

from app.core.dependencies import SettingsDep
from app.core.rate_limit import RateLimiter
from app.db.redis import RedisDep
from app.integrations.ports import EmbeddingClient, LLMClient
from app.modules.ai.exceptions import AIDisabledError
from app.modules.auth.dependencies import CurrentUser

DISABLED = "AI features are turned off on this server."


def get_llm(request: Request) -> LLMClient:
    llm: LLMClient | None = request.app.state.llm
    if llm is None:
        raise AIDisabledError(DISABLED)
    return llm


def get_embeddings(request: Request) -> EmbeddingClient:
    embeddings: EmbeddingClient | None = request.app.state.embeddings
    if embeddings is None:
        raise AIDisabledError(DISABLED)
    return embeddings


LLMDep = Annotated[LLMClient, Depends(get_llm)]
EmbeddingsDep = Annotated[EmbeddingClient, Depends(get_embeddings)]


async def spend_quota(user: CurrentUser, redis: RedisDep, settings: SettingsDep) -> None:
    """Per user, not per IP: every answer costs money or CPU time."""
    if settings.rate_limit_enabled:
        await RateLimiter(redis).hit(
            f"ai:user:{user.id}", limit=settings.ai_daily_limit, window=timedelta(days=1)
        )


AIQuota = Depends(spend_quota)
