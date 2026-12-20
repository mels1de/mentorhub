# 0036 — Production stack in Docker Compose

**Context.** `compose.yaml` is built for development: source code bind-mounted into the
containers, `--reload`, every database port published, default passwords, Mailpit instead of a
real mail server. The thesis needs a way to run the same application the way it would run on a
server, before Kubernetes (Phase 7) is done, and a host to point a live demo at.

**Decision.**
1. **A separate file, `compose.prod.yaml`, with its own project name (`mentorhub-prod`)**, not
   an override of `compose.yaml`. An override can only add to the dev file, and removing the bind
   mounts, ports and Mailpit from it would take more lines than the file itself. Its own project
   name gives it its own volumes, so it can run next to the dev stack on one machine.
2. **The `prod` image targets**: the backend without dev dependencies and without `app/seed`
   (demo accounts with a known password never reach an image); the frontend built by Vite and
   served by nginx. The API scales by containers (`API_REPLICAS`, one uvicorn process each,
   no reload), not by `--workers`: Prometheus metrics live in one process (ADR-0034), and
   nginx spreads requests over the replicas through Docker's DNS.
3. **Secrets come from `prod.env` (git-ignored; template `prod.env.example`) and are required**:
   `${SECRET_KEY:?…}` makes Compose refuse to start without them, and `ENVIRONMENT=production`
   makes the API refuse the dev secret key, debug mode and CAPTCHA test keys (ADR-0008).
4. **Only nginx is published**, on `127.0.0.1` by default; a TLS proxy (Caddy, Traefik, a cloud
   load balancer) sits in front. Postgres, Redis, RabbitMQ, storage, `/metrics` and the API docs
   are reachable only inside the Compose network.
5. **One origin for everything**: nginx proxies `/api`, `/ws` and also `/mentorhub/` (the
   bucket) to storage, and the API signs upload and download URLs for the public origin. The
   browser never talks to another host, so there is no CORS and one TLS certificate. The
   signature covers the Host header, so nginx passes it unchanged.
6. **Client IPs**: the API trusts `X-Forwarded-For` from nginx (`--forwarded-allow-ips`), so
   nginx replaces the client's header with the address it sees, and believes a forwarded one
   only from `REAL_IP_FROM`, the TLS proxy's address. Rate limits are per IP; when every header
   was believed, rotating a fake `X-Forwarded-For` got around the login limit (checked: 13 tries
   without a 429 before, 429 after the tenth with the fix).
7. **nginx resolves service names per request** (Docker's DNS, `resolver 127.0.0.11`), so a
   recreated backend with a new IP is found at once; with the name resolved at start, nginx
   answered 502 after every backend redeploy until it was restarted.
8. **Every long-running service has a health check**, so `docker compose up --wait` means the
   whole stack works: the worker answers a Celery `ping`, beat must have written its schedule
   file in the last 5 minutes.

**Rejected.**
- *Kubernetes only*: the target for scaling and the HPA, but a single VPS with Compose is how a
  thesis demo and a small first deployment usually run; both use the same images.
- *Docker secrets (files) instead of environment variables*: safer against `docker inspect`, but
  pydantic-settings and every image here read the environment; a secret manager belongs with
  Kubernetes.
- *Publishing storage on its own subdomain*: works, but needs CORS and a second certificate.

**Consequences.**
- A fresh production database is empty: create an admin with `make prod-admin`, then add skills
  in the admin panel before mentors can fill in profiles.
- The bucket name is fixed (`mentorhub`), because the nginx path is.
- No Prometheus or Grafana in this file; the observability profile of `compose.yaml` shows how,
  and Alertmanager comes with Phase 7.
- Found while testing it: an empty `SMTP_USERNAME` from Compose made the mail adapter try to log
  in with an empty name, and every email went to retry. Empty now means "no login".
