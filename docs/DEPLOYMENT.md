# Deployment

`compose.prod.yaml` runs MentorHub the way it would run on a server: built images, no source
code mounted, secrets required, only nginx reachable. Why it is built this way:
[ADR-0036](adr/0036-production-compose.md).

## What runs

| Service | Image | Reachable from |
|---|---|---|
| web | nginx with the built SPA; proxies `/api`, `/ws`, `/health` and the `/mentorhub/` bucket | `WEB_BIND:WEB_PORT` (default `127.0.0.1:18090`) |
| backend | FastAPI, `API_REPLICAS` containers with one process each | the Compose network only |
| worker, beat | Celery worker (queues `default`, `emails`, `ai`) and scheduler | — |
| migrate | `alembic upgrade head`, then exits | — |
| db, redis, rabbitmq, rustfs | Postgres 17 + PostGIS + pgvector, Redis, RabbitMQ, S3 storage | the Compose network only |
| ollama | local models, only with `--profile ai` | the Compose network only |

## First start

1. `cp prod.env.example prod.env`
2. Fill in `prod.env`. Each secret is a fresh random value: `openssl rand -hex 32`.
   `PUBLIC_URL` is the address users open (links in emails and file URLs use it).
   `SMTP_*` and `EMAIL_FROM` are a real mail relay (Postmark, SES, Mailgun, your provider).
3. `make prod-config` — fails with the name of any missing value.
4. `make prod-up` — builds the images, migrates the database and waits until every service is
   healthy.
5. `make prod-admin email=you@example.com` — asks for a password.
6. Log in, open **Admin → Skills** and add the skills mentors can choose. The production
   database starts empty; demo data (`make seed`) exists only in development.

## TLS

The stack speaks plain HTTP and expects a TLS proxy in front. With Caddy on the same server,
the whole config is:

```
mentorhub.example.com {
    reverse_proxy 127.0.0.1:18090
}
```

Set `REAL_IP_FROM` in `prod.env` to the address the proxy connects from (for Caddy on the
host: the gateway of the stack's network, shown by
`docker network inspect mentorhub-prod_default`, such as `172.18.0.1`). Only that address may tell nginx the real client IP; everyone else's
`X-Forwarded-For` is ignored, so rate limits can't be dodged with a fake header.

## Day to day

| Task | Command |
|---|---|
| Deploy a new version | `git pull && make prod-up` (migrations run first; nginx finds the new backend by itself) |
| Logs | `make prod-logs s=backend` (JSON, one event per line) |
| Stop, keep data | `make prod-down` |
| Database backup | `docker compose -f compose.prod.yaml --env-file prod.env exec -T db pg_dump -U mentorhub -Fc mentorhub > backup.dump` |
| Restore | `docker compose -f compose.prod.yaml --env-file prod.env exec -T db pg_restore -U mentorhub -d mentorhub --clean < backup.dump` |

## Optional features

- **AI** (assistant, semantic search, learning plans): `LLM_PROVIDER=ollama`,
  `EMBEDDINGS_ENABLED=true`, start with `--profile ai` and pull the models as `make ai-up` does,
  or `LLM_PROVIDER=anthropic` with `ANTHROPIC_API_KEY`.
- **CAPTCHA**: `CAPTCHA_PROVIDER=turnstile` or `recaptcha` with real keys; test keys are refused
  in production.
- **Metrics**: Prometheus and Grafana are in the `observability` profile of `compose.yaml`
  (development); for a server, run them on a private network and scrape `backend:8000/metrics`.

## Checked

On a laptop, next to the dev stack, with a test Mailpit as the relay: register → email link on
`PUBLIC_URL` → verify → login (Secure cookie) → admin adds a skill → mentor profile → avatar
upload and download through nginx → WebSocket through nginx; `/metrics` and `/docs` are not
reachable from outside; a fake `X-Forwarded-For` no longer gets around the login limit.
