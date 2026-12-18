"""Times the catalog's queries on the bench database: `make bench-sql`.

Each query runs under EXPLAIN (ANALYZE): Postgres reports its own execution time, without
the network and the driver, and the plan shows which index was used. Two warm-up runs fill
the cache, then the median of seven runs is kept.

Indexes are dropped or created inside a transaction that is rolled back, so the database is
left as it was.
"""

import asyncio
import csv
import statistics
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from bench.data import bench_settings

OUT_DIR = Path(__file__).resolve().parents[2] / "docs" / "measurements"
WARMUP, RUNS = 2, 7
PAGE_SIZE = 20
# The API stops at page 10 000 (MAX_PAGE); deeper pages show why.
PAGES = [1, 10, 100, 1000, 2500, 4500, 10_000, 25_000, 45_000]
KYIV = {"lng": 30.52, "lat": 50.45}
RADII_KM = [10, 50, 200]
# Sides of the map's visible box in degrees: a city, a region, a country.
BOX_SIDES = [0.2, 1, 5]

PUBLISHED = (
    "FROM mentor_profiles AS m JOIN users AS u ON u.id = m.user_id "
    "WHERE m.is_published AND u.is_active"
)
POINT = "CAST(ST_SetSRID(ST_MakePoint(:lng, :lat), 4326) AS geography)"


@dataclass(frozen=True)
class Result:
    rows: int
    experiment: str
    variant: str
    x: float
    median_ms: float
    plan: str


async def timed(
    connection: AsyncConnection, sql: str, params: Mapping[str, Any]
) -> tuple[float, str]:
    explain = text(f"EXPLAIN (ANALYZE, TIMING OFF, FORMAT JSON) {sql}")
    times: list[float] = []
    plan: dict[str, Any] = {}
    for run in range(WARMUP + RUNS):
        report = (await connection.execute(explain, params)).scalar_one()[0]
        if run >= WARMUP:
            times.append(report["Execution Time"])
            plan = report["Plan"]
    return statistics.median(times), " > ".join(_scans(plan))


def _scans(node: Mapping[str, Any]) -> Iterator[str]:
    """The nodes that read mentor_profiles, e.g. 'Index Scan Backward on ix_..._created_at'."""
    if node.get("Relation Name") == "mentor_profiles" or "Index Name" in node:
        name = node["Node Type"]
        if "Index Name" in node:
            name += f" ({node['Index Name']})"
        yield name
    for child in node.get("Plans", []):
        yield from _scans(child)


async def pagination(connection: AsyncConnection, rows: int) -> list[Result]:
    results: list[Result] = []
    newest = "ORDER BY m.created_at DESC, m.id DESC"
    count_ms, plan = await timed(connection, f"SELECT count(*) {PUBLISHED}", {})
    results.append(Result(rows, "pagination", "count(*) for the total", 0, count_ms, plan))
    published = (await connection.execute(text(f"SELECT count(*) {PUBLISHED}"))).scalar_one()
    pages = [page for page in PAGES if page * PAGE_SIZE <= published]

    for page in pages:
        offset = (page - 1) * PAGE_SIZE
        sql = f"SELECT m.id {PUBLISHED} {newest} LIMIT {PAGE_SIZE} OFFSET {offset}"
        ms, plan = await timed(connection, sql, {})
        results.append(Result(rows, "pagination", "offset", page, ms, plan))

    async def keyset(variant: str) -> None:
        for page in pages:
            cursor: Mapping[str, Any] = {}
            condition = ""
            if page > 1:
                last = (
                    await connection.execute(
                        text(
                            f"SELECT m.created_at, m.id {PUBLISHED} {newest} "
                            f"LIMIT 1 OFFSET {(page - 1) * PAGE_SIZE - 1}"
                        )
                    )
                ).one()
                cursor = {"created_at": last.created_at, "id": last.id}
                condition = "AND (m.created_at, m.id) < (:created_at, :id)"
            sql = f"SELECT m.id {PUBLISHED} {condition} {newest} LIMIT {PAGE_SIZE + 1}"
            ms, plan = await timed(connection, sql, cursor)
            results.append(Result(rows, "pagination", variant, page, ms, plan))

    await keyset("keyset, index on created_at")
    transaction = await connection.begin_nested()
    await connection.execute(
        text("CREATE INDEX ix_bench_created_at_id ON mentor_profiles (created_at, id)")
    )
    await keyset("keyset, index on (created_at, id)")
    await transaction.rollback()
    return results


async def geo(connection: AsyncConnection, rows: int) -> list[Result]:
    queries = {
        "radius": f"SELECT m.id FROM mentor_profiles AS m "
        f"WHERE ST_DWithin(m.geog, {POINT}, :metres)",
        "nearest 20": f"SELECT m.id FROM mentor_profiles AS m "
        f"WHERE m.geog IS NOT NULL ORDER BY m.geog <-> {POINT} LIMIT 20",
    }

    async def measure(index: str) -> None:
        for radius in RADII_KM:
            params = {**KYIV, "metres": radius * 1000}
            ms, plan = await timed(connection, queries["radius"], params)
            results.append(Result(rows, "geo radius", index, radius, ms, plan))
        ms, plan = await timed(connection, queries["nearest 20"], KYIV)
        results.append(Result(rows, "geo nearest 20", index, 0, ms, plan))

    results: list[Result] = []
    await measure("GiST index")
    transaction = await connection.begin_nested()
    await connection.execute(text("DROP INDEX ix_mentor_profiles_geog"))
    await measure("no index")
    await transaction.rollback()

    # The map's visible area: plain latitude/longitude ranges on a B-tree, not geography.
    bbox = (
        "SELECT m.id FROM mentor_profiles AS m WHERE m.latitude BETWEEN :south AND :north "
        "AND m.longitude BETWEEN :west AND :east"
    )

    async def boxes(index: str) -> None:
        for side in BOX_SIDES:
            params = {
                "south": KYIV["lat"] - side / 2,
                "north": KYIV["lat"] + side / 2,
                "west": KYIV["lng"] - side / 2,
                "east": KYIV["lng"] + side / 2,
            }
            ms, plan = await timed(connection, bbox, params)
            results.append(Result(rows, "geo bbox", index, side, ms, plan))

    await boxes("B-tree (latitude, longitude)")
    transaction = await connection.begin_nested()
    await connection.execute(text("DROP INDEX ix_mentor_profiles_latitude_longitude"))
    await boxes("no index")
    await transaction.rollback()
    return results


async def main() -> None:
    engine = create_async_engine(bench_settings().database_url)
    try:
        async with engine.connect() as connection:
            rows = (
                await connection.execute(text("SELECT count(*) FROM mentor_profiles"))
            ).scalar_one()
            results = await pagination(connection, rows) + await geo(connection, rows)
            await connection.rollback()
    finally:
        await engine.dispose()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"sql-{rows}.csv"
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["rows", "experiment", "variant", "x", "median_ms", "plan"])
        for r in results:
            writer.writerow(
                [r.rows, r.experiment, r.variant, f"{r.x:g}", f"{r.median_ms:.2f}", r.plan]
            )
    for r in results:
        print(f"{r.experiment:15} {r.variant:34} {r.x:>6g} {r.median_ms:9.2f} ms  {r.plan}")
    print(f"→ {path}")


if __name__ == "__main__":
    asyncio.run(main())
