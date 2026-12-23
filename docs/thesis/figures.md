# Figures, tables and code listings

Planned for a thesis of about 50 pages: roughly 20 figures, 10 tables and 6 listings.
Numbering follows the chapter (`Rysunek 3.2`, `Tabela 5.1`, `Listing 4.3`). Every item needs a
source line underneath: `Źródło: opracowanie własne.` for everything made here.

Diagrams are in Mermaid in [diagrams.md](../diagrams.md); export them as PNG or SVG with the
[Mermaid Live Editor](https://mermaid.live) or `npx @mermaid-js/mermaid-cli`, at a width that
stays readable on an A4 page. Screenshots: 1380 px wide, light theme, demo data from the seed.

## Figures

| # | Content | Source |
|---|---|---|
| 1.1 | Screens of the reviewed platforms (optional, cite each) | Own screenshots, with access date |
| 3.1 | Use cases per role | To draw (Mermaid flowchart) |
| 3.2 | C4 context | `diagrams.md` §1 |
| 3.3 | C4 containers | `diagrams.md` §2 |
| 3.4 | Module layers: router → service → repository | To draw from [ARCHITECTURE.md](../ARCHITECTURE.md) |
| 3.5 | ER diagram | `diagrams.md` §3 |
| 3.6 | Sign-in and refresh rotation | `diagrams.md` §4 |
| 3.7 | Booking with outbox, worker and WebSocket | `diagrams.md` §5 |
| 3.8 | RAG assistant over SSE | `diagrams.md` §6 |
| 3.9 | Booking states | To draw from `modules/bookings/states.py` |
| 4.1 | Repository tree (top two levels) | `tree -L 2` |
| 4.2 | Home page | `docs/screenshots/home.jpg` |
| 4.3 | Catalog with a text search | `docs/screenshots/thesis/catalog-search.jpg` |
| 4.4 | Map search | `docs/screenshots/catalog-map.jpg` |
| 4.5 | Mentor page with free slots | `docs/screenshots/thesis/mentor-page.jpg` |
| 4.6 | Bookings: the mentee's list and the mentor's requests | `docs/screenshots/thesis/bookings-mentee.jpg`, `bookings-mentor.jpg` |
| 4.7 | Notifications and chat | `docs/screenshots/thesis/notifications.jpg`, `chat.jpg` |
| 4.8 | AI match with streamed reasons | `docs/screenshots/ai-match.jpg` |
| 4.9 | Assistant answer in Polish with its cited source | `docs/screenshots/thesis/assistant-pl.jpg` |
| 4.10 | Learning plan | `docs/screenshots/thesis/learning-plan.jpg` |
| 4.11 | Mentor dashboard | `docs/screenshots/dashboard.jpg` |
| 4.11a | Mentor profile and weekly hours | `docs/screenshots/thesis/mentor-profile-hours.jpg` |
| 4.12 | Admin: leads and review moderation | `docs/screenshots/thesis/admin-leads.jpg`, `admin-reviews.jpg` |
| 4.13 | Mobile view (375 px): catalog, mentor page, messages | `docs/screenshots/thesis/mobile.jpg` |
| 4.14 | CI pipeline run | GitHub Actions screenshot |
| 5.1 | OFFSET vs keyset | `docs/measurements/pagination.png` |
| 5.2 | Geo search with and without index | `docs/measurements/geo.png` |
| 5.3 | Cache hit vs miss | `docs/measurements/cache.png` |
| 5.4 | One vs two API containers | `docs/measurements/capacity.png` |
| 5.5 | Grafana dashboard under load | To take during `make bench` |

## Tables

| # | Content | Source |
|---|---|---|
| 1.1 | Comparison of platforms | [competitors.md](competitors.md) |
| 2.1 | Technologies and versions | [TECH_DECISIONS.md](../TECH_DECISIONS.md) |
| 2.2 | Language models compared (qwen vs gemma spot check) | [ADR-0028](../adr/0028-ai-search-and-models.md) |
| 3.1 | Functional requirements (short form) | [requirements.md](requirements.md) |
| 3.2 | Non-functional requirements | [requirements.md](requirements.md) |
| 3.3 | Main API endpoints | OpenAPI at `/docs` |
| 5.1 | Pagination times | [measurements.md §1](../measurements.md) |
| 5.2 | Geo query times | [measurements.md §2](../measurements.md) |
| 5.3 | Throughput, 1 vs 2 containers | [measurements.md §4](../measurements.md) |
| 5.4 | Search quality, recall@k and MRR | [measurements.md §5](../measurements.md) |
| 5.5 | AI pipelines on new examples | [ADR-0032](../adr/0032-ai-pipelines.md) |
| 5.6 | Requirements met, with evidence | [requirements.md](requirements.md) |

## Code listings

Short (10–25 lines), trimmed of logging and imports, each followed by an explanation.

| # | What it shows | File |
|---|---|---|
| 4.1 | Refresh rotation with reuse detection | `backend/app/modules/auth/refresh_tokens.py` |
| 4.2 | Exclusion constraint against double booking | `backend/app/modules/bookings/models.py` |
| 4.3 | Outbox: staging an event in the same transaction | `backend/app/outbox/relay.py` |
| 4.4 | The `LLMClient` port and its two adapters | `backend/app/integrations/ports.py` |
| 4.5 | Vector retrieval query (pgvector, cosine) | `backend/app/modules/ai/retrieval.py` |
| 4.6 | Prompt that wraps user text as data | `backend/app/modules/ai/prompts.py` |
