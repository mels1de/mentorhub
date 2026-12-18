# 0035 — Load testing with k6 and measurements on a generated database

**Context.** The thesis needs numbers that can be repeated: how pagination, the cache and the
geo index behave at 100k–1M mentors, and how much traffic one API process carries. The demo
database has 40 mentors, so every query there is fast and nothing can be compared.

**Decision.**
1. **A separate database, `mentorhub_bench`,** filled by `make bench-data n=…`. Postgres makes
   the rows itself with `generate_series` (1M mentors in about a minute) after Alembic migrates
   the database, so the schema and indexes are the real ones. The script refuses to run unless
   the database name ends in `_bench`, because it empties the database first.
2. **SQL measurements with `EXPLAIN (ANALYZE, TIMING OFF)`** (`make bench-sql`): Postgres
   reports its own execution time, without the network or the driver, and the plan shows which
   index it used. Two warm-up runs, then the median of seven. To measure "without the index",
   the index is dropped inside a transaction that is rolled back, so nothing is left changed.
3. **k6 for HTTP load** (`make loadtest`, `make loadtest-capacity`, `make loadtest-cache`), from
   the official Docker image: nothing to install. It runs an **open model**
   (`constant-arrival-rate`): visits arrive at a set rate whether or not the API keeps up, as
   real users do. In a closed model (a fixed number of users who wait for each answer) a slow
   API slows the test down too, and the overload never shows.
4. **A second API, `api-bench`, in the `loadtest` Compose profile**: the same image on the bench
   database, its own Redis database (the cache keys would otherwise mix with the dev API's), no
   `--reload` and no access log. It publishes no port, so `--scale api-bench=2` works; k6 and
   Prometheus find every replica by the Compose service name (DNS service discovery). When it
   is not running there are no targets, so no "service down" alert.
5. **k6 pushes its metrics to Prometheus over OTLP** (`--web.enable-otlp-receiver`); a row on
   the Grafana dashboard shows them next to the API's own metrics. k6 2.x marks its Prometheus
   remote-write output as deprecated and recommends OpenTelemetry.
6. **Fail fast under overload**: when every database connection is busy for `DB_POOL_TIMEOUT`
   seconds (default 5, was SQLAlchemy's 30), the API answers `503 service_busy` with
   `Retry-After` instead of a `500` after half a minute. The first load test found this.
7. Results (`docs/measurements/*.csv`, `*.json`) and charts (`make bench-plots`, matplotlib)
   are committed, with the conclusions in [measurements.md](../measurements.md).

**Alternatives.**
- *Locust*: Python, like the backend, but one Python process generates far less load than k6's
  Go runtime, and its numbers would include its own slowness sooner.
- *Measuring on the dev database*: no setup, but 40 rows say nothing about indexes, and a load
  test would fill the dev data with noise.
- *Kubernetes with an HPA* (the roadmap item): shows automatic scaling, but needs a cluster.
  Two Compose replicas show the same thing, that throughput grows with processes, without the
  cluster; the HPA stays with the Kubernetes item.

**Consequences.**
- Everything runs on one laptop: the load generator, the API, Postgres and Redis share the CPU.
  The numbers compare variants with each other; they are not a forecast for a server.
- matplotlib joins the dev dependencies (not the production image).
- The generated data is uniform (random prices, coordinates over Europe); real data is
  clustered in cities, which makes radius searches there slower than measured.
