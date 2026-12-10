"""python -m app.seed [--reset]: fill the database with demo data (see app/seed/run.py)."""

import argparse
import asyncio
import sys

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import VersionedCache
from app.core.config import get_settings
from app.db.redis import create_redis
from app.db.session import create_engine
from app.integrations.storage.s3 import S3ObjectStorage
from app.seed import data
from app.seed.run import Seeder


async def main(*, reset: bool) -> None:
    settings = get_settings()
    # An allowlist: demo accounts with a known password must never appear on a shared server.
    if settings.environment != "local":
        sys.exit(f"Seeding runs only with ENVIRONMENT=local, not {settings.environment!r}.")
    engine = create_engine(settings)
    redis = create_redis(settings)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            seeder = Seeder(session, S3ObjectStorage(settings), VersionedCache(redis))
            if reset:
                await seeder.reset()
                print("All users, profiles, bookings, reviews and skills deleted.")
            elif await seeder.already_seeded():
                sys.exit("Already seeded. Use `make seed-reset confirm=yes` to start over.")
            counts = await seeder.run()
    finally:
        await redis.aclose()
        await engine.dispose()
    print("Seeded:", ", ".join(f"{n} {what}" for what, n in counts.items()))
    print(f"Log in as admin@, mentor@ or mentee@{data.DOMAIN}, password {data.PASSWORD}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="python -m app.seed")
    parser.add_argument("--reset", action="store_true", help="delete all app data first")
    asyncio.run(main(reset=parser.parse_args().reset))
