"""Fills a separate database with N generated mentors: `make bench-data n=100000`.

Rows are made by Postgres itself (generate_series), not sent from Python: a million mentors
take seconds instead of minutes. The database name must end in `_bench`, because every run
empties it first.
"""

import argparse
import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import Settings, get_settings
from app.core.security import hash_password

BACKEND_DIR = Path(__file__).resolve().parents[1]
BENCH_SUFFIX = "_bench"
# Accounts the load test logs in with; the password is the public demo one from the Makefile.
LOADTEST_MENTEES = 20
LOADTEST_PASSWORD = "12312312"  # noqa: S105

SKILLS = [
    "Python", "FastAPI", "Django", "Go", "Rust", "Java", "Kotlin", "TypeScript", "Vue",
    "React", "Node.js", "PostgreSQL", "Docker", "Kubernetes", "AWS", "Terraform",
    "Machine Learning", "PyTorch", "Data Engineering", "SQL", "iOS", "Android", "Figma",
    "Product Management", "System Design", "Career Growth", "Interviewing", "Leadership",
]  # fmt: skip
HEADLINES = [
    "Backend engineer", "Senior frontend developer", "Data scientist", "Engineering manager",
    "DevOps engineer", "Mobile developer", "Product designer", "ML engineer", "Tech lead",
    "Staff software engineer",
]  # fmt: skip


def bench_settings() -> Settings:
    settings = get_settings()
    if not settings.postgres_db.endswith(BENCH_SUFFIX):
        sys.exit(f"POSTGRES_DB must end in {BENCH_SUFFIX!r}: this script empties the database.")
    return settings


async def create_database(settings: Settings) -> None:
    admin_url = settings.database_url.rsplit("/", 1)[0] + "/postgres"
    admin = create_async_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        async with admin.connect() as connection:
            exists = await connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": settings.postgres_db},
            )
            if not exists:
                await connection.execute(text(f'CREATE DATABASE "{settings.postgres_db}"'))
    finally:
        await admin.dispose()


def migrate() -> None:
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=os.environ,
        check=True,
        capture_output=True,
    )


async def fill(connection: AsyncConnection, mentors: int) -> None:
    await connection.execute(text("TRUNCATE users, skills CASCADE"))
    await connection.execute(
        text(
            "INSERT INTO skills (id, name, slug, category) "
            "SELECT gen_random_uuid(), name, lower(replace(name, ' ', '-')), 'other' "
            "FROM unnest(CAST(:names AS text[])) AS name"
        ),
        {"names": SKILLS},
    )
    # One hash for every account: hashing a million passwords would take hours.
    password_hash = hash_password(LOADTEST_PASSWORD)
    await connection.execute(
        text(
            "INSERT INTO users (id, email, password_hash, role, is_email_verified, created_at) "
            "SELECT gen_random_uuid(), 'bench-mentor-' || i || '@example.com', :hash, "
            "'mentor', true, now() - i * interval '1 minute' "
            "FROM generate_series(1, :n) AS i"
        ),
        {"hash": password_hash, "n": mentors},
    )
    await connection.execute(
        text(
            "INSERT INTO users (id, email, password_hash, role, is_email_verified) "
            "SELECT gen_random_uuid(), 'bench-mentee-' || i || '@example.com', :hash, "
            "'mentee', true FROM generate_series(1, :n) AS i"
        ),
        {"hash": password_hash, "n": LOADTEST_MENTEES},
    )
    # 95 % published, a third without reviews, coordinates spread over Europe.
    await connection.execute(
        text(
            """
            INSERT INTO mentor_profiles (
                id, user_id, display_name, headline, bio, hourly_rate, years_of_experience,
                is_published, rating_avg, reviews_count, city, country, latitude, longitude,
                created_at
            )
            SELECT gen_random_uuid(), id, 'Mentor ' || n,
                (CAST(:headlines AS text[]))[1 + floor(random() * :headline_count)::int],
                'Generated profile for measurements.',
                round((10 + random() * 190)::numeric, 2),
                floor(random() * 30)::int,
                random() < 0.95,
                CASE WHEN reviews > 0 THEN round((1 + random() * 4)::numeric, 2) END,
                reviews,
                'City', 'Country',
                35 + random() * 35,
                -10 + random() * 50,
                created_at
            FROM (
                SELECT id, created_at, row_number() OVER () AS n,
                    CASE WHEN random() < 0.33 THEN 0 ELSE 1 + floor(random() * 50)::int END
                        AS reviews
                FROM users WHERE role = 'mentor'
            ) AS u
            """
        ),
        {"headlines": HEADLINES, "headline_count": len(HEADLINES)},
    )
    skill_ids = list((await connection.scalars(text("SELECT id FROM skills"))).all())
    # Three draws per mentor; DISTINCT drops repeats, so two or three skills each.
    await connection.execute(
        text(
            "INSERT INTO mentor_skills (mentor_id, skill_id) "
            "SELECT DISTINCT m.id, (CAST(:ids AS uuid[]))[1 + floor(random() * :count)::int] "
            "FROM mentor_profiles AS m CROSS JOIN generate_series(1, 3)"
        ),
        {"ids": skill_ids, "count": len(skill_ids)},
    )


async def main(mentors: int) -> None:
    settings = bench_settings()
    await create_database(settings)
    migrate()
    engine = create_async_engine(settings.database_url)
    started = time.perf_counter()
    try:
        async with engine.begin() as connection:
            await fill(connection, mentors)
        async with engine.connect() as connection:
            await connection.execution_options(isolation_level="AUTOCOMMIT")
            await connection.execute(text("VACUUM ANALYZE"))
    finally:
        await engine.dispose()
    print(f"{mentors} mentors in {settings.postgres_db}: {time.perf_counter() - started:.1f} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mentors", type=int, default=100_000)
    asyncio.run(main(parser.parse_args().mentors))
