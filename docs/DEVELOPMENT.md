# Development guide

Day-to-day workflow ([ADR-0007](adr/0007-local-dev-workflow.md)): the backend and every
service run in Docker Compose, the frontend runs on the host for instant hot reload.
All commands run from the repository root; `make help` lists them.

## First setup

```bash
cp .env.example .env          # optional: defaults already work locally
uvx pre-commit install        # git hooks: ruff, gitleaks, frontend lint
cd backend && uv sync && cd ..
cd frontend && npm install && cd ..
```

## Run

| Command | What it does |
|---|---|
| `make up` | Build and start backend, worker, beat, the one-shot `migrate` job and all services |
| `make fe-dev` | Vite dev server on <http://localhost:5173>, proxies `/api`, `/health`, `/ws` to the API |
| `make up-full` | Everything in containers, incl. the nginx frontend on <http://localhost:18080> |
| `make ps` | Status; `migrate` should be `Exited (0)`, the rest `Up` / `healthy` |
| `make down` | Stop everything, **keep** data volumes |

Never run `docker compose down -v` unless you want to delete all local data.

Code changes reload automatically: uvicorn `--reload` for the API, `watchfiles` for the
Celery worker, Vite HMR for the frontend. Beat needs `make restart s=beat` after schedule
changes.

## Ports (host, bound to 127.0.0.1)

| Service | Address |
|---|---|
| API / Swagger UI | <http://localhost:18000> / <http://localhost:18000/docs> |
| Frontend dev / nginx | <http://localhost:5173> / <http://localhost:18080> |
| PostgreSQL | `localhost:15432` (user, password, db: `mentorhub`) |
| Redis | `localhost:16379` |
| RabbitMQ AMQP / UI | `localhost:15672` / <http://localhost:15673> |
| RustFS S3 / console | <http://localhost:19000> / <http://localhost:19001> |
| Mailpit UI / SMTP | <http://localhost:8025> / `localhost:11025` |
| Flower | <http://localhost:15555> |
| Grafana / Prometheus (`make obs-up`) | <http://localhost:13000> / <http://localhost:19090> |

Host ports are offset from the defaults so the stack coexists with other local projects;
inside the Compose network services use their normal ports (`db:5432`, `redis:6379`...).

## Logs

```bash
make logs                 # all services
make logs s=backend       # one service (backend, worker, beat, migrate, db, ...)
```

Every request gets an `X-Request-ID` (echoed in the response and in Problem Details
bodies); search the logs for it to follow one request. Successful `/health/*` and
`/metrics` requests are not access-logged. `LOG_FORMAT=json` switches to JSON lines.

## Database

```bash
docker compose exec db psql -U mentorhub -d mentorhub   # psql inside the container
```

Useful psql commands: `\dt` tables, `\d table` structure, `\dx` extensions, `\q` quit.
Any GUI client works too: `localhost:15432`.

## Migrations

```bash
make migrate                          # alembic upgrade head
make revision m="add users table"     # autogenerate from models, then REVIEW the file
docker compose run --rm migrate alembic downgrade -1   # roll back one step
docker compose run --rm migrate alembic current        # current revision
docker compose run --rm migrate alembic history        # all revisions
```

Autogenerate is a draft: check every generated migration (renames show up as drop + add,
server defaults and constraints may need manual edits). CI runs upgrade → downgrade →
upgrade, so every migration must be reversible.

## Tests and linters

| Command | What |
|---|---|
| `make test` | Backend tests; integration tests need `make up` (skipped locally if services are down, fail in CI) |
| `make test-unit` | Backend tests without real services |
| `make lint` / `make fmt` | Ruff + mypy strict / auto-fix |
| `make fe-test` | Vitest |
| `make fe-lint` | oxlint + ESLint (auto-fix) + `vue-tsc` |
| `uvx pre-commit run --all-files` | All git hooks on the whole repo |

Integration tests never touch dev data: they create and migrate a separate `mentorhub_test`
database on the first run, run each test inside a transaction that is rolled back, and use
Redis DB 15, flushed after every test.

## Accounts

Register mentees and mentors through the API or the UI. Admins only from the CLI:

```bash
make create-admin email=admin@example.com   # prompts for the password
```

### Demo data

```bash
make seed                      # skills, 30 mentors, 20 mentees, bookings, reviews
make seed-reset confirm=yes    # deletes ALL app data first, then seeds again
```

Every seeded account uses the password `12312312`: `admin@example.com`,
`mentor@example.com`, `mentee@example.com`, plus generated `first.last@example.com` people.
The data is deterministic (fixed random seeds) and written through the services, so it
obeys the same rules as real requests; only past bookings are inserted directly.

Because the password is public, the seed refuses to run unless `ENVIRONMENT=local`, and
`app/seed` is excluded from Docker images (`.dockerignore`). A shared server never gets it.

### Dev tools

In `make fe-dev` the header links the local mailbox (Mailpit) and a dev tools list on the
status page (Swagger, Flower, RabbitMQ, RustFS). Production bundles don't contain these links.

Flower (http://localhost:15555) shows Celery workers and every task with its arguments,
runtime and result: booking emails, reminders and the 5-minute maintenance jobs.

### Captcha

Off by default. To try it without an account, put Cloudflare's published test keys in `.env`
and run `make up`:

```
CAPTCHA_PROVIDER=turnstile
CAPTCHA_SITE_KEY=1x00000000000000000000BB
CAPTCHA_SECRET_KEY=1x0000000000000000000000000000000AA
```

With `2x` instead of `1x` in both keys every check fails. `CAPTCHA_PROVIDER=recaptcha` needs
your own v3 keys; `CAPTCHA_MIN_SCORE` (0.5) sets how strict it is.

### AI features

Off by default. `make ai-up` starts Ollama, downloads the models once (about 4 GB) and turns
the features on; a later plain `make up` turns them off again. No key or account is needed.

```bash
make ai-up        # start with local models and index the content
make ai-index     # index changed help articles and profiles now (runs hourly anyway)
make ai-eval      # measure the search quality
make ai-eval-answers  # ask the real model and check its answers
```

- Docker needs about 8 GB of memory. If explanations disappear and `docker compose logs ollama`
  says `signal: killed`, the model ran out of memory: give Docker more.
- `OLLAMA_THREADS` (6) matters a lot. On an M4 Pro (10 fast and 4 slow cores) one thread per core
  gave 7 tokens/s, six threads 21.
- Ollama installed on the Mac itself uses the GPU: `OLLAMA_URL=http://host.docker.internal:11434`.
- Claude instead of the local model: put `ANTHROPIC_API_KEY` in `.env` and run
  `LLM_PROVIDER=anthropic make ai-up`. `ANTHROPIC_MODEL` defaults to `claude-haiku-5-5`.
  Goals and profile texts are then sent to Anthropic. Embeddings stay local.

## API types for the frontend

After changing the API, with the backend running:

```bash
make gen-api      # writes frontend/src/api/schema.d.ts from /openapi.json
```

## Celery

```bash
docker compose exec backend python -c \
  "from app.worker.system import ping; print(ping.delay().get(timeout=10))"   # → pong
```

Queues and messages: RabbitMQ UI on <http://localhost:15673> (`mentorhub` / `mentorhub`).

## Monitoring

```bash
make obs-up      # Prometheus, Grafana, Postgres and Redis exporters
make obs-down    # stop them; the collected data is kept
```

Grafana (<http://localhost:13000>) opens the **MentorHub** dashboard without logging in
(read-only; `admin` / `admin` to edit). It shows API traffic, errors and p50/p95/p99 latency, the
busiest and slowest endpoints, Celery tasks per minute, task runtimes, failures and waiting
messages per queue, Postgres, Redis and the API process. Alert rules are listed in Prometheus →
Alerts (<http://localhost:19090/alerts>); nothing sends them anywhere locally.

What is scraped every 15 s: the API's `/metrics`, Flower's `/metrics` (Celery events), RabbitMQ's
built-in exporter (`:15692`, per queue) and the two exporters. `/metrics` is not proxied by
nginx, so it is not public. Config: `infra/prometheus/`, `infra/grafana/`.

## Measurements and load tests

Everything runs on a separate database, `mentorhub_bench`, and a second API on it
(`api-bench`), so the dev data is never touched ([ADR-0035](adr/0035-load-testing.md)).
Results and charts land in `docs/measurements/`; the conclusions are in
[measurements.md](measurements.md).

```bash
make bench-data n=1000000            # generate mentors (100k by default; 1M takes about a minute)
make bench-sql                       # pagination and geo queries, EXPLAIN ANALYZE
make obs-up                          # Grafana, to watch the load tests
make loadtest                        # ramp up to 150 visits/s, watch the "Load test" row in Grafana
make loadtest-capacity replicas=2    # p95 at fixed rates with two API containers
make loadtest-cache                  # the catalog page from Redis vs from Postgres
make bench-plots                     # redraw the charts
make loadtest-down                   # stop the load-test API
```

k6 logs in five `bench-mentee-N@example.com` accounts at the start of a run. The API allows
ten logins a minute from one address, so wait a minute between two quick runs.

## CI

`.github/workflows/ci.yml` runs on every PR and on `main`: backend (ruff, mypy, migrations
round-trip, pytest with Postgres, Redis, RabbitMQ), frontend (lint, format, type-check, Vitest,
build), actionlint, and builds both prod images (pushed to GHCR only from `main`).

## Dependency updates

Dependabot runs weekly. Minor and patch updates arrive as one grouped PR per ecosystem;
every major update gets its own PR, so one breaking release cannot block the safe ones.

- Merge a grouped PR when CI is green. CI does not start RustFS or Mailpit, so for the
  `compose` group also run `make up` and check `/health/ready` locally.
- A major PR needs its changelog read and, if needed, code changes on the same branch.
- Node stays on the major in `.node-version` (24 LTS) on the host, in CI and in the image;
  majors of `node`, `@types/node` and `@tsconfig/node*` are ignored until we move all three.
- `typescript` majors are ignored until `typescript-eslint` supports them.
