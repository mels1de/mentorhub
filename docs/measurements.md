# Measurements

Numbers for the thesis, measured on the generated `mentorhub_bench` database
([ADR-0035](adr/0035-load-testing.md)). Every figure here can be produced again with the
commands in [DEVELOPMENT.md](DEVELOPMENT.md#measurements-and-load-tests); raw results are in
[`measurements/`](measurements/).

**Setup.** MacBook with an Apple M4 Pro (14 cores, 48 GB), Docker Desktop with 14 CPUs and
8 GB, PostgreSQL 17.12 with PostGIS, Redis 8.12, one uvicorn process per API container. The load
generator, the API and the databases share the same machine: the numbers compare variants with
each other, they are not a forecast for a server.

**Data.** 100 000 and 1 000 000 mentors (95 % published, 2–3 skills each, a third without
reviews, coordinates spread evenly over Europe), each with a user row, made by
`make bench-data`. SQL times are Postgres' own `Execution Time` from `EXPLAIN (ANALYZE)`,
median of 7 runs after 2 warm-up runs. Two runs a few minutes apart differed by less than 5 %.

## 1. OFFSET vs keyset pagination

![OFFSET vs keyset](measurements/pagination.png)

The catalog query (published mentors of active users, newest first, 20 per page):

| Page | OFFSET, 100k | OFFSET, 1M | keyset, 1M |
|---:|---:|---:|---:|
| 1 | 0.02 ms | 0.04 ms | 0.03 ms |
| 100 | 1.4 ms | 2.2 ms | 0.03 ms |
| 1 000 | 11 ms | 14 ms | 0.03 ms |
| 10 000 | – | 121 ms | 0.04 ms |
| 45 000 | – | 240 ms | 0.03 ms |
| `count(*)` for the total | 17 ms | 134 ms | not needed |

- **OFFSET grows linearly with the page number:** Postgres reads and throws away every row
  before the page. Past about page 20 000 the planner gives up on the index and scans the whole
  table. That is why the API caps `page` at 10 000 (`MAX_PAGE`).
- **Keyset stays at 0.03 ms on any page:** `WHERE (created_at, id) < (cursor)` starts reading
  the index exactly where the previous page ended.
- **The total costs more than the page.** An offset page shows "page 3 of 47 500", which needs
  `count(*)` over every matching row: 134 ms at 1M, on every request. Keyset pages only say
  "there is more" (one extra row), so they need no count.
- A composite index on `(created_at, id)` gave no further gain: `created_at` values are
  practically unique here, so the single-column index already narrows the scan to the cursor.
  With many equal timestamps the composite index would be needed.

The catalog keeps offset pages (users jump to a page number, and the total is cached, see 3);
feeds that only scroll (chat messages, notifications) use keyset.

## 2. Geo search: GiST and B-tree indexes

![GiST vs no index](measurements/geo.png)

1M mentors, centre in Kyiv:

| Query | With index | Without | Faster |
|---|---:|---:|---:|
| radius 10 km (`ST_DWithin`, GiST) | 0.06 ms | 318 ms | ×5 300 |
| radius 50 km | 15 ms | 318 ms | ×22 |
| radius 200 km | 22 ms | 319 ms | ×15 |
| 20 nearest (`ORDER BY geog <-> point`, GiST) | 0.12 ms | 134 ms | ×1 100 |
| map box 0.2° (latitude/longitude B-tree) | 0.08 ms | 48 ms | ×600 |
| map box 1° | 0.44 ms | 48 ms | ×110 |
| map box 5° | 6.7 ms | 49 ms | ×7 |

- Without the index every query reads all million rows, so the time does not depend on the
  radius. With it, the time follows the number of mentors found: the index only narrows the
  search, the matching rows still have to be read.
- A larger radius switches the plan from an index scan to a **bitmap** scan: Postgres first
  collects the matching pages from the index, then reads each page once, in disk order.
- **Nearest neighbours** (`<->`) walk the GiST index in distance order and stop after 20 rows,
  so they need no radius and no sort.
- The map's box uses plain numbers on a B-tree, not geography: a geography box has
  great-circle edges and would match mentors outside the visible rectangle (see
  `_in_bounds`).
- The data is spread evenly; real mentors cluster in cities, so a 50 km radius around Kyiv
  would find far more rows than here and take longer.

## 3. The Redis cache over HTTP

![cache hit vs miss](measurements/cache.png)

`make loadtest-cache`: the first catalog page with a price filter, 1M mentors, 10 requests per
second for 45 s each, measured by k6 (so including HTTP, JSON and the network inside Docker):

| | p50 | p95 | p99 |
|---|---:|---:|---:|
| cache hit (same filters every time) | 2.8 ms | 7.8 ms | 8.8 ms |
| cache miss (a new price every time) | 192 ms | 217 ms | 230 ms |

A hit is about **70× faster**. Most of a miss is the `count(*)` for the total (section 1) and
loading the cards with their skills. The cache is read-through with versioned keys: any change
to a profile bumps the version, so a stale page is never served after a write
([ADR-0017](adr/0017-catalog-search-and-cache.md)).

## 4. Throughput of one and two API containers

![p95 against arrival rate](measurements/capacity.png)

`make loadtest-capacity replicas=1` and `replicas=2`: mixed catalog traffic on 1M mentors
(35 % first catalog page, 15 % filtered pages, 15 % mentor pages, 10 % map, 10 % text search,
15 % signed-in pages). k6 runs an **open model**: visits arrive at a fixed rate whether or not
the API keeps up. Each run: 20 s of warm-up (not counted), then 60 s measured.

| Visits/s | 1 container p95 | failed + dropped | 2 containers p95 | failed + dropped |
|---:|---:|---:|---:|---:|
| 100 | 76 ms | 0 % | 5 ms | 0 % |
| 300 | 25 ms | 0 % | 7 ms | 0 % |
| 400 | 52 ms | 0 % | 7 ms | 0 % |
| 500 | 5 311 ms | 30 % | 462 ms | 0.06 % |
| 600 | 5 258 ms | 37 % | 181 ms | 0 % |
| 800 | – | – | 142 ms | 0 % |
| 1 000 | – | – | 5 054 ms | 17 % |

- **One container carries about 400 visits/s, two about 800.** Throughput doubles with the
  number of processes: one uvicorn process runs Python on one core (the "API CPU" panel in
  Grafana stops at 1.0), and Postgres and Redis still had room.
- **Past the limit, latency jumps instead of growing slowly.** Requests queue for a database
  connection; when none frees up within `DB_POOL_TIMEOUT` (5 s) the API answers `503`, which
  is why p95 sits at about 5 s. k6 also drops visits it has no free virtual user for.
- The median stays at 2–4 ms below the limit: most answers come from the Redis cache. The p95
  is the cache misses (catalog pages whose 5-minute entry expired, map boxes seen for the
  first time). The higher p95 at low rates with one container is the same effect: the short
  warm-up at a low rate filled fewer cache entries.
- This is the roadmap's "scaling" result without Kubernetes: the HPA would add containers when
  CPU passes a threshold, and this table shows what each added container buys.

## 5. Mentor search quality (recall@k)

`make ai-eval`, on the demo data indexed with `embeddinggemma` (768 dimensions). Help
articles: 40 questions over 36 chunks, the share of questions whose right article is among the
first k results. Mentors: 15 learning goals over 30 profiles, precision@4 = the share of the
four shown mentors who have a needed skill.

| Method | recall@1 | recall@3 | recall@5 | MRR | mentors p@4, goals | p@4, one word |
|---|---:|---:|---:|---:|---:|---:|
| vectors (used) | **0.88** | **1.00** | **1.00** | **0.93** | **0.82** | 1.00 |
| full text, any word | 0.17 | 0.23 | 0.25 | 0.21 | 0.29 | 1.00 |
| hybrid (RRF), any word | 0.62 | 0.80 | 0.90 | 0.74 | 0.63 | 1.00 |
| hybrid (RRF), all words | 0.88 | 0.97 | 0.97 | 0.92 | 0.82 | 1.00 |

- For questions in the user's own words **vectors find the right
  article first in 88 % of cases, keyword search in 17 %**: the words of a question rarely match
  the words of the article.
- For one exact word (a skill name) both are perfect, so keyword search is not worse, it just
  cannot handle paraphrase.
- Merging both by rank (RRF) made results worse, not better: common words give full text
  wrong candidates that the fusion trusts as much as the vectors. Hence vectors only
  ([ADR-0028](adr/0028-ai-search-and-models.md)).
- The numbers are the same as when ADR-0028 was written, after many code changes since: the evaluation is repeatable.

## What the measurements changed

- **503 instead of a 30-second hang.** The first load test past saturation showed requests
  waiting 30 s for a database connection (SQLAlchemy's default `pool_timeout`) and then failing
  with 500. The pool now gives up after `DB_POOL_TIMEOUT` = 5 s and the API answers
  `503 service_busy` with `Retry-After`, so clients and load balancers can back off.
