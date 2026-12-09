from datetime import timedelta

import pytest
from pydantic import TypeAdapter
from redis.asyncio import Redis

from app.core.cache import VersionedCache
from app.core.config import Settings
from app.db.redis import create_redis

pytestmark = pytest.mark.integration

INTS = TypeAdapter(list[int])


class Loader:
    def __init__(self) -> None:
        self.calls = 0

    async def __call__(self) -> list[int]:
        self.calls += 1
        return [self.calls]


async def test_second_read_comes_from_the_cache(redis: Redis) -> None:
    cache, load = VersionedCache(redis), Loader()

    first = await cache.get_or_load("ns", {"a": 1, "b": 2}, INTS, load)
    second = await cache.get_or_load("ns", {"b": 2, "a": 1}, INTS, load)

    assert first == second == [1]
    assert load.calls == 1


async def test_other_params_and_namespaces_get_their_own_keys(redis: Redis) -> None:
    cache, load = VersionedCache(redis), Loader()

    await cache.get_or_load("ns", {"a": 1}, INTS, load)
    await cache.get_or_load("ns", {"a": 2}, INTS, load)
    await cache.get_or_load("other", {"a": 1}, INTS, load)

    assert load.calls == 3


async def test_invalidate_makes_every_old_key_unreachable(redis: Redis) -> None:
    cache, load = VersionedCache(redis), Loader()
    await cache.get_or_load("ns", {"a": 1}, INTS, load)
    await cache.get_or_load("ns", {"a": 2}, INTS, load)

    await cache.invalidate("ns")

    assert await cache.get_or_load("ns", {"a": 1}, INTS, load) == [3]
    assert await cache.get_or_load("ns", {"a": 2}, INTS, load) == [4]


async def test_entries_expire(redis: Redis) -> None:
    cache = VersionedCache(redis, ttl=timedelta(seconds=30))

    await cache.get_or_load("ns", {}, INTS, Loader())

    [key] = [k async for k in redis.scan_iter("cache:ns:v0:*")]
    assert 0 < await redis.ttl(key) <= 30


async def test_unreachable_redis_falls_back_to_the_loader(settings: Settings) -> None:
    broken = create_redis(settings.model_copy(update={"redis_port": 1}))
    cache, load = VersionedCache(broken), Loader()

    assert await cache.get_or_load("ns", {}, INTS, load) == [1]
    assert await cache.get_or_load("ns", {}, INTS, load) == [2]
    await cache.invalidate("ns")
    await broken.aclose()
