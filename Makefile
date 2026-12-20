.DEFAULT_GOAL := help
.PHONY: help up up-full obs-up obs-down ai-up ai-index ai-eval ai-eval-answers ai-eval-pipelines down build ps logs restart migrate revision seed seed-reset create-admin shell test test-unit lint fmt \
	fe-dev fe-test fe-lint gen-api bench-data bench-sql bench-plots loadtest loadtest-capacity loadtest-cache loadtest-down \
	prod-config prod-up prod-down prod-logs prod-admin

COMPOSE := docker compose
PROD := docker compose -f compose.prod.yaml --env-file prod.env
BACKEND := cd backend && uv run
BENCH := cd backend && POSTGRES_DB=mentorhub_bench uv run python -m
LOADTEST := $(COMPOSE) --profile loadtest
K6 := $(LOADTEST) run --rm --no-deps k6 run -q -o opentelemetry
replicas ?= 1
rates ?= 50 100 200 300 400 500 600

help: ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-18s %s\n", $$1, $$2}'

up: ## Start the stack (API on http://localhost:18000)
	$(COMPOSE) up -d --build

up-full: ## Everything in containers incl. nginx frontend on http://localhost:18080
	$(COMPOSE) --profile web up -d --build

ai-up: ## Start the stack with local AI models (first run downloads about 4 GB)
	$(COMPOSE) --profile ai up -d --wait ollama
	$(COMPOSE) exec ollama ollama pull embeddinggemma
	$(COMPOSE) exec ollama ollama pull qwen3.5:4b
	LLM_PROVIDER=$${LLM_PROVIDER:-ollama} EMBEDDINGS_ENABLED=true $(COMPOSE) --profile ai up -d --build --wait backend worker beat
	$(MAKE) ai-index

obs-up: ## Start Prometheus and Grafana: Grafana on http://localhost:13000, Prometheus on :19090
	$(COMPOSE) --profile observability up -d --wait prometheus grafana postgres-exporter redis-exporter

obs-down: ## Stop Prometheus, Grafana and the exporters (their data is kept)
	$(COMPOSE) --profile observability stop prometheus grafana postgres-exporter redis-exporter

bench-data: ## Generated mentors in the separate mentorhub_bench database: make bench-data [n=100000]
	$(BENCH) bench.data --mentors $(or $(n),100000)

bench-sql: ## Time pagination and geo queries on the bench database, save docs/measurements/sql-*.csv
	$(BENCH) bench.sql

bench-plots: ## Draw the charts in docs/measurements from the saved results
	$(BENCH) bench.plots

loadtest: ## Ramp traffic on an API over the bench database, watch Grafana: make loadtest [peak=150 replicas=1]
	$(LOADTEST) up -d --wait --scale api-bench=$(replicas) api-bench
	$(K6) -e PEAK=$(or $(peak),150) /scripts/traffic.js

loadtest-capacity: ## p95 at fixed rates, one summary per rate: make loadtest-capacity [replicas=1 rates="25 50"]
	$(LOADTEST) up -d --wait --scale api-bench=$(replicas) api-bench
	for rate in $(rates); do $(K6) -e RATE=$$rate -e SUMMARY=capacity-$(replicas)x-$$rate /scripts/traffic.js || true; done

loadtest-cache: ## The catalog page with and without the Redis cache, over HTTP
	$(LOADTEST) up -d --wait --scale api-bench=1 api-bench
	$(K6) -e SUMMARY=cache /scripts/cache.js

loadtest-down: ## Stop the load-test API
	$(LOADTEST) stop api-bench

prod-config: ## Check that prod.env sets every required value
	$(PROD) config --quiet && echo "prod.env OK"

prod-up: ## Build and start the production stack (needs prod.env, see docs/DEPLOYMENT.md)
	$(PROD) up -d --build --wait

prod-down: ## Stop the production stack, keep its data
	$(PROD) down

prod-logs: ## Follow production logs: make prod-logs [s=backend]
	$(PROD) logs -f --tail=100 $(s)

prod-admin: ## Create an admin in the production stack: make prod-admin email=you@example.com
	@test -n "$(email)" || (echo 'usage: make prod-admin email=you@example.com' && exit 1)
	$(PROD) exec backend python -m app.modules.users.cli create-admin "$(email)"

ai-index: ## Embed new and changed help articles and mentor profiles now
	$(COMPOSE) exec worker celery -A app.worker.celery_app call ai.reindex

ai-eval: ## Measure the AI search on the indexed demo data (needs ai-up)
	cd backend && uv run python -m evals.retrieval

ai-eval-answers: ## Ask the model the evaluation questions and check the answers (minutes)
	cd backend && uv run python -m evals.answers

ai-eval-pipelines: ## Check review moderation, lead sorting and session notes on the model
	cd backend && uv run python -m evals.pipelines

down: ## Stop the stack, keep data volumes
	$(COMPOSE) --profile web --profile ai down

build: ## Rebuild backend images
	$(COMPOSE) build migrate

ps: ## Show service status
	$(COMPOSE) ps -a

logs: ## Follow logs: make logs [s=backend]
	$(COMPOSE) logs -f --tail=100 $(s)

restart: ## Restart services: make restart [s=worker]
	$(COMPOSE) restart $(s)

migrate: ## Apply migrations
	$(COMPOSE) run --rm migrate

revision: ## Autogenerate a migration: make revision m="add users"
	@test -n "$(m)" || (echo 'usage: make revision m="message"' && exit 1)
	$(COMPOSE) run --rm migrate alembic revision --autogenerate -m "$(m)"

seed: ## Fill the local database with demo data (password 12312312 for every account)
	$(COMPOSE) exec backend python -m app.seed

seed-reset: ## Delete ALL local app data, then seed again: make seed-reset confirm=yes
	@test "$(confirm)" = "yes" || (echo 'This deletes every user, profile, booking and review. Run: make seed-reset confirm=yes' && exit 1)
	$(COMPOSE) exec backend python -m app.seed --reset

create-admin: ## Create an admin account: make create-admin email=you@example.com
	@test -n "$(email)" || (echo 'usage: make create-admin email=you@example.com' && exit 1)
	$(COMPOSE) exec backend python -m app.modules.users.cli create-admin "$(email)"

shell: ## Shell in the API container
	$(COMPOSE) exec backend sh

test: ## All backend tests (integration ones need `make up`)
	$(BACKEND) pytest

test-unit: ## Backend tests without real services
	$(BACKEND) pytest -m "not integration"

lint: ## Ruff + format check + mypy
	$(BACKEND) ruff check .
	$(BACKEND) ruff format --check .
	$(BACKEND) mypy .

fmt: ## Auto-fix lint and format
	$(BACKEND) ruff check --fix .
	$(BACKEND) ruff format .

fe-dev: ## Frontend dev server on http://localhost:5173 (needs `make up`)
	cd frontend && npm run dev

fe-test: ## Frontend unit tests
	cd frontend && npx vitest run

fe-lint: ## Frontend lint + type-check
	cd frontend && npm run lint && npm run type-check

gen-api: ## Regenerate frontend API types from the running backend's OpenAPI
	cd frontend && npm run gen:api
