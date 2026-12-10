"""Real-time pushes to browsers: one WebSocket per tab, fanned out through Redis pub/sub.

Any process (an API replica or a Celery worker) publishes to `user:<id>`; every API replica
holding a socket for that user is subscribed to the channel and forwards the message. So it
works with several API replicas behind a load balancer, without sticky sessions.
"""

import json
import uuid
from datetime import timedelta
from typing import Any, Protocol

import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.security import generate_token, hash_token

TICKET_TTL = timedelta(seconds=30)

logger = structlog.stdlib.get_logger(__name__)


def channel(user_id: uuid.UUID) -> str:
    return f"user:{user_id}"


class RealtimePublisher(Protocol):
    async def publish(self, user_id: uuid.UUID, message: dict[str, Any]) -> None: ...


class RedisPublisher:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def publish(self, user_id: uuid.UUID, message: dict[str, Any]) -> None:
        try:
            await self.redis.publish(channel(user_id), json.dumps(message))
        except RedisError:
            # A missed push only delays the update until the next poll; never fail the caller.
            logger.warning("realtime_publish_failed", user_id=str(user_id), exc_info=True)


class Tickets:
    """Single-use, 30-second tickets: a browser can't send headers when opening a WebSocket,
    and an access token in the URL would end up in proxy logs."""

    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def issue(self, user_id: uuid.UUID) -> str:
        ticket = generate_token()
        await self.redis.set(_key(ticket), str(user_id), ex=TICKET_TTL)
        return ticket

    async def redeem(self, ticket: str) -> uuid.UUID | None:
        user_id = await self.redis.getdel(_key(ticket))
        if user_id is None:
            return None
        return uuid.UUID(user_id.decode() if isinstance(user_id, bytes) else user_id)


def _key(ticket: str) -> str:
    # Only the hash is stored, like the other one-time tokens.
    return f"ws-ticket:{hash_token(ticket)}"
