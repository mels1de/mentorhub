# Architecture Decision Records

Short documents explaining *why* the system looks the way it does. Format: context →
decision → alternatives → consequences. New decision = new file, never rewrite history
(supersede instead).

| # | Decision | Status |
|---|---|---|
| [0001](0001-modular-monolith.md) | Modular monolith with vertical-slice modules | Accepted |
| [0002](0002-celery-rabbitmq.md) | Celery with RabbitMQ broker for background work | Accepted |
| [0003](0003-pgvector.md) | pgvector inside PostgreSQL for embeddings | Accepted |
| [0004](0004-s3-rustfs.md) | S3 API everywhere, RustFS for local development | Accepted |
| [0005](0005-auth-tokens.md) | Short-lived JWT + rotating refresh tokens in Redis | Accepted |
| [0006](0006-tooling.md) | Python 3.14 + uv, Vue 3 + TypeScript + TanStack Query | Accepted |
| [0007](0007-local-dev-workflow.md) | Local dev: backend + services in Docker, frontend on the host | Accepted |
| [0008](0008-settings-flat-env.md) | Typed settings from flat env vars and one root `.env` | Accepted |
| [0009](0009-celery-queue-topology.md) | Celery queues: classic durable, routed by task-name prefix | Accepted |
| [0010](0010-auth-implementation.md) | Auth: users table, refresh-token families with reuse detection, per-request user load | Accepted |
| [0011](0011-email-links-and-tasks.md) | Email links: single-use hashed tokens created in the worker | Accepted |
| [0012](0012-email-otp-and-rate-limits.md) | Email OTP as an opt-in second factor; fixed-window rate limits | Accepted |
| [0013](0013-frontend-session.md) | Frontend session: in-memory token, refresh interceptor, tab sync, inactivity logout | Accepted |
| [0014](0014-skills-catalog.md) | Skills catalog: admin-managed, archived instead of deleted, stable slugs | Accepted |
| [0015](0015-mentor-profiles-avatars.md) | Mentor profiles; avatars by presigned PUT, confirmed and copied | Accepted |
| [0016](0016-mentor-availability.md) | Mentor availability: local wall-clock rules + IANA zone, date overrides, expanded on demand | Accepted |
| [0017](0017-catalog-search-and-cache.md) | Catalog search: pg_trgm word similarity, offset pages, versioned Redis cache | Accepted |
| [0018](0018-bookings.md) | Bookings: state machine table, overlap refused by exclusion constraints on tstzrange | Accepted |
| [0019](0019-reviews-and-rating.md) | Reviews: one per completed booking, rating recomputed under a profile row lock | Accepted |
| [0020](0020-email-templates-and-booking-emails.md) | Jinja2 email templates; booking emails through Celery with ids only | Accepted |
| [0021](0021-periodic-booking-jobs.md) | Periodic booking jobs: one UPDATE … RETURNING per step, SKIP LOCKED reminder claims | Accepted |
| [0022](0022-in-app-notifications.md) | In-app notifications: stored text, deduplicated delivery, polled unread badge | Accepted |
| [0023](0023-realtime-websocket.md) | Real-time: WebSocket per tab, Redis pub/sub fan-out, single-use ticket auth, polling fallback | Accepted |
| [0024](0024-transactional-outbox.md) | Transactional outbox for booking events: same-transaction rows, SKIP LOCKED relay | Accepted |
| [0025](0025-lead-capture.md) | Lead capture: recorded consent, same answer for known emails, SKIP LOCKED follow-ups, HMAC unsubscribe by POST | Accepted |
| [0026](0026-captcha.md) | Captcha on public forms: reCAPTCHA v3 or Turnstile behind a port, token bound to the form, fail open on outages | Accepted |
| [0027](0027-mentor-map.md) | Map search: PostGIS radius / area / nearest, only rounded locations stored, MapLibre + OpenStreetMap | Accepted |
| [0028](0028-ai-search-and-models.md) | AI: model ports, local Ollama, vector search chosen by measurement, streamed explanations | Accepted |
| [0029](0029-ai-assistant.md) | AI assistant: answers from help articles with checked citations, whole turns saved after the stream | Accepted |
| [0030](0030-dashboards-and-ui-kit.md) | Dashboards counted in SQL through the owning modules, own small charts, Reka UI for menus | Accepted |
| [0031](0031-learning-plan.md) | Learning plan: schema-validated answer, written by a Celery task, weeks in JSONB | Accepted |
| [0032](0032-ai-pipelines.md) | AI pipelines for session notes, review moderation and leads: the model suggests, a person decides | Accepted |
| [0033](0033-chat.md) | Chat: one thread per mentor and mentee, sent over HTTP, pushed over the WebSocket | Accepted |
| [0034](0034-observability.md) | Metrics: Prometheus pulls from every part, a Grafana dashboard kept in git, alert rules without delivery | Accepted |
| [0035](0035-load-testing.md) | Load testing: k6 in an open model against a second API on a generated 1M-mentor database; 503 when the pool is exhausted | Accepted |
| [0036](0036-production-compose.md) | Production stack: a separate Compose file, required secrets, only nginx published, storage on the same origin, client IPs only from a trusted proxy | Accepted |
