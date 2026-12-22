# MentorHub

[![CI](https://github.com/mels1de/mentorhub/actions/workflows/ci.yml/badge.svg)](https://github.com/mels1de/mentorhub/actions/workflows/ci.yml)

A mentoring marketplace: mentees find a mentor by skill, place or meaning, book an hour in
the mentor's working time, talk in a live chat and get an AI summary after the session.
Engineering thesis project (Computer Science, AI and ML Engineering, Vistula University).

![Home page](docs/screenshots/home.jpg)

## What it does

| Area | What you can do |
|---|---|
| **Find a mentor** | Full-text search that forgives typos, filters by skill, price and rating, a map with radius search (PostGIS) |
| **AI match** | Describe a goal in any language; mentors are found by meaning (pgvector) and the model explains each match |
| **Bookings** | Slots from the mentor's weekly hours and days off; overlaps refused by the database; confirm, cancel, reminders, reviews |
| **Live updates** | Notifications and chat pushed over a WebSocket (Redis pub/sub), emails from a Celery worker |
| **After the session** | Mentor notes → AI summary and next steps; eight-week learning plans; AI moderation of reviews |
| **Assistant** | Answers from the help articles only, with numbered sources (RAG), streamed as server-sent events |
| **Admin** | Users, skills, review moderation, leads from the "Get matched" form with follow-up emails |
| **Operations** | Prometheus + Grafana dashboard and alerts, k6 load tests on a 1M-mentor database, a production Compose stack |

<table>
  <tr>
    <td><img src="docs/screenshots/catalog-map.jpg" alt="Catalog with the mentor map"></td>
    <td><img src="docs/screenshots/ai-match.jpg" alt="AI match explaining mentors for a goal written in Ukrainian"></td>
  </tr>
  <tr>
    <td align="center">Catalog and map</td>
    <td align="center">AI match: a goal in Ukrainian, profiles in English</td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/assistant.jpg" alt="Assistant answering with a cited help article"></td>
    <td><img src="docs/screenshots/dashboard.jpg" alt="Mentee dashboard"></td>
  </tr>
  <tr>
    <td align="center">Assistant with sources</td>
    <td align="center">Mentee dashboard</td>
  </tr>
</table>

## Architecture

A modular monolith: one FastAPI codebase in feature modules (router → service → repository),
Celery workers for everything slow, Postgres for all business data.

```mermaid
flowchart LR
  browser([Browser]) --> web[nginx + Vue SPA]
  web --> api[FastAPI API]
  api --> pg[(Postgres 17<br/>PostGIS · pgvector)]
  api --> redis[(Redis)]
  api --> mq[[RabbitMQ]] --> worker[Celery workers]
  worker --> pg
  worker --> redis
  api --> s3[(S3 storage)]
  api --> llm[Ollama / Claude]
  worker --> llm
```

More: [diagrams](docs/diagrams.md) (C4, database, login, booking and RAG sequences),
[architecture](docs/ARCHITECTURE.md) and 36 [decision records](docs/adr/) with the
alternatives that were rejected.

## Measured

On a generated database of 1 million mentors ([measurements](docs/measurements.md)):

| What | Result |
|---|---|
| Catalog page 10 000 | 121 ms with OFFSET → 0.04 ms with keyset pagination |
| Mentors within 10 km | 318 ms without an index → 0.06 ms with a GiST index |
| Catalog over HTTP, p50 | 192 ms from Postgres → 2.8 ms from the Redis cache |
| Throughput | about 400 visits/s per API container, 800 with two |
| AI search, recall@1 | 0.17 with keywords → 0.88 with embeddings |

## Stack

| Layer | Technology |
|---|---|
| API | Python 3.14, FastAPI, Pydantic, SQLAlchemy 2 (async), Alembic |
| Data | PostgreSQL 17 + pgvector + PostGIS, Redis |
| Background jobs | Celery + RabbitMQ (queues `default` · `emails` · `ai`), Celery beat |
| Storage / mail | S3-compatible (RustFS locally), SMTP (Mailpit locally) |
| Frontend | Vue 3 + TypeScript, Vite, Pinia, TanStack Query, Tailwind CSS 4 |
| Tooling | uv, Ruff, mypy (strict), pytest, Vitest, ESLint/oxlint, Prettier |
| Delivery | Docker multi-stage images, Docker Compose, GitHub Actions → GHCR |

## Quick start

Requirements: Docker Desktop, [uv](https://docs.astral.sh/uv/), Node 24 (`.node-version`).

```bash
make up                              # backend, worker, beat, migrations, all services
cd frontend && npm install && cd ..  # first time only
make fe-dev                          # frontend dev server
```

Open <http://localhost:5173>. API docs: <http://localhost:18000/docs>.
Everything in containers (demo): `make up-full` → <http://localhost:18080>.

Demo data: `make seed` — every account uses the password `12312312`
(`mentee@example.com`, `mentor@example.com`, `admin@example.com`). AI features: `make ai-up`
(local models, no key). Metrics: `make obs-up` → Grafana on <http://localhost:13000>.

Full guide — ports, logs, database access, migrations, tests: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Documentation

- [Architecture](docs/ARCHITECTURE.md), [diagrams](docs/diagrams.md) (C4, database, sequences) and [architecture decision records](docs/adr/)
- [Tech decisions and versions](docs/TECH_DECISIONS.md)
- [Error codes](docs/errors.md)
- [Deployment (production stack)](docs/DEPLOYMENT.md)
- [Demo script](docs/DEMO.md) for the defense
- [Measurements](docs/measurements.md)
- [Thesis materials](docs/thesis/README.md): outline, requirements, sources
- [Roadmap](docs/ROADMAP.md)

## Quality

GitHub Actions on every pull request: Ruff, mypy (strict), about 640 backend tests (pytest,
against real Postgres, Redis, RabbitMQ and S3 storage in Docker) and 190 frontend tests (Vitest), ESLint and type
checks, Docker image builds. Errors follow RFC 9457 with documented codes
([errors.md](docs/errors.md)).

## License

[MIT](LICENSE)
