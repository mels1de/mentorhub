"""What AI tasks have in common."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.integrations.llm.factory import create_llm
from app.integrations.ports import LLMClient
from app.realtime import RealtimePublisher, RedisPublisher
from app.worker.runtime import task_resources

# For tasks somebody waits for: 10, 20, 40, 80 seconds between tries.
WAITED_RETRIES = 4


def waited_countdown(retries: int) -> int:
    return 10 << retries


@dataclass(frozen=True)
class AIResources:
    session: AsyncSession
    llm: LLMClient | None
    publisher: RealtimePublisher


@asynccontextmanager
async def ai_resources(settings: Settings) -> AsyncIterator[AIResources]:
    async with httpx.AsyncClient() as http, task_resources(settings) as resources:
        yield AIResources(
            session=resources.session,
            llm=create_llm(settings, http),
            publisher=RedisPublisher(resources.redis),
        )
