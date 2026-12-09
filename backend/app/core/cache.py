"""Read-through cache with versioned keys.

Every key embeds the namespace's current version; a write bumps the version with one INCR,
and all older keys become unreachable at once and expire by TTL. Unlike deleting keys by
pattern (SCAN + DEL), this is atomic and O(1), and a reader racing a write can only store
its result under the old version, which nobody reads any more.

Redis is an optimisation here: when it fails, reads go to the database and the failure is
logged.
"""

import hashlib
import json
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Annotated

import structlog
from fastapi import Depends
from pydantic import TypeAdapter
from pydantic_core import to_jsonable_python
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.db.redis import RedisDep

DEFAULT_TTL = timedelta(minutes=5)

logger = structlog.stdlib.get_logger(__name__)


class VersionedCache:
    def __init__(self, redis: Redis, *, ttl: timedelta = DEFAULT_TTL) -> None:
        self.redis = redis
        self.ttl = ttl

    async def get_or_load[T](
        self,
        namespace: str,
        params: object,
        adapter: TypeAdapter[T],
        load: Callable[[], Awaitable[T]],
    ) -> T:
        try:
            version = int(await self.redis.get(_version_key(namespace)) or 0)
            key = f"cache:{namespace}:v{version}:{_digest(params)}"
            cached = await self.redis.get(key)
        except RedisError:
            logger.warning("cache_read_failed", namespace=namespace, exc_info=True)
            return await load()

        if cached is not None:
            return adapter.validate_json(cached)
        value = await load()
        try:
            await self.redis.set(key, adapter.dump_json(value), ex=self.ttl)
        except RedisError:
            logger.warning("cache_write_failed", namespace=namespace, exc_info=True)
        return value

    async def invalidate(self, namespace: str) -> None:
        """Call after the commit, or a reader may cache the old rows under the new version."""
        try:
            await self.redis.incr(_version_key(namespace))
        except RedisError:
            # Stale results stay visible until the TTL ends.
            logger.warning("cache_invalidate_failed", namespace=namespace, exc_info=True)


def _version_key(namespace: str) -> str:
    return f"cache:{namespace}:version"


def _digest(params: object) -> str:
    # sort_keys: the same filters in another order must hit the same key.
    payload = json.dumps(to_jsonable_python(params), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()[:32]


def get_cache(redis: RedisDep) -> VersionedCache:
    return VersionedCache(redis)


CacheDep = Annotated[VersionedCache, Depends(get_cache)]
