# Outline

Target: **about 45–50 pages** with bibliography, inside the Przewodnik's 30–50 range plus a
little room for figures. Chapter titles are in Polish as they will appear in the thesis;
notes are in English. Page counts are a budget, not a rule.

| Part | Pages |
|---|---:|
| Strona tytułowa, spis treści | 2–3 |
| Wstęp | 3 |
| 1. Analiza istniejących rozwiązań | 6 |
| 2. Wybrane technologie | 7 |
| 3. Projekt systemu | 9 |
| 4. Implementacja | 11 |
| 5. Testy i ocena rozwiązania | 7 |
| Zakończenie | 2 |
| Bibliografia, spisy, załączniki | 3–4 |
| **Total** | **≈ 50** |

## Title

The approved card reads `PROJECT I IMPLEMENTACJA MENTORHAB API`: two typos ("PROJECT",
"MENTORHAB") and a scope narrower than the system (frontend, AI, real time). Options to agree
with the promoter, then file an updated card:

1. `PROJEKT I IMPLEMENTACJA MENTORHUB API` — only the typos fixed.
2. `PROJEKT I IMPLEMENTACJA PLATFORMY MENTORINGOWEJ MENTORHUB Z WYKORZYSTANIEM METOD
   SZTUCZNEJ INTELIGENCJI` — matches the system and the AI/ML specialisation.

## Wstęp (≈ 3 pages)

Required elements (Przewodnik) and where the facts are:

- **Problem and motivation**: finding a mentor who fits a goal described in one's own words
  and language; booking without e-mail ping-pong. → [PROJECT_BRIEF.md](../PROJECT_BRIEF.md)
- **Aim**: design and implement a complete web system (API, database, containers, Vue
  frontend) for mentoring, with AI-based matching and an assistant.
- **Hypothesis** (candidate, to be decided by the author): *semantic vector search on a
  small, locally run model matches mentors to free-text goals markedly better than full-text
  search, without paid services.* Evidence: [measurements.md §5](../measurements.md),
  [ADR-0028](../adr/0028-ai-search-and-models.md).
- **Research questions** (candidates):
  1. How does vector search compare with full-text and hybrid search on recall@k and MRR?
  2. How do OFFSET and keyset pagination scale to 1 000 000 mentors?
  3. What load does one API container handle, and what does a second one change?
  4. Can AI pipelines (moderation, lead labels) run unattended if a person keeps the final
     decision?
- **Methods**: review of existing platforms; design with C4 diagrams and ADRs; iterative
  implementation (GitHub Flow, CI); automated tests; measurement (EXPLAIN ANALYZE, k6,
  offline evaluation sets).
- **Structure of the work**: why analysis → technologies → design → implementation → tests.
- **Sources**: books on data systems and architecture, papers (RAG, HNSW, prompt injection),
  official documentation; most are in English. → [bibliography.md](bibliography.md)
- **Use of AI tools** (required). State plainly: which tool helped write code and how
  decisions were made and verified (ADRs, tests, review); that the thesis text was written by
  the author and AI was used only for what the Przewodnik allows (fact checking, grammar).

## 1. Analiza istniejących rozwiązań (≈ 6 pages)

Przewodnik point 5a. → [competitors.md](competitors.md)

- 1.1. Mentoring w rozwoju zawodowym — why mentoring matters (cite research, e.g. Eby et
  al., 2008); online mentoring platforms as a category.
- 1.2. Przegląd wybranych platform — MentorCruise, ADPList, Codementor: model, booking,
  search, price, AI.
- 1.3. Porównanie i luki — comparison table; what none of them does (free-text goal in any
  language → ranked mentors with reasons, map search, local AI).
- 1.4. Założenia projektowanego rozwiązania — the general idea of MentorHub and why the
  topic was chosen.

## 2. Wybrane technologie (≈ 7 pages)

Przewodnik point 5b. → [TECH_DECISIONS.md](../TECH_DECISIONS.md), ADRs

- 2.1. Backend: Python 3.14, FastAPI, SQLAlchemy 2 async, Pydantic — and the rejected
  alternatives (Django REST). → [ADR-0001](../adr/0001-modular-monolith.md), [ADR-0006](../adr/0006-tooling.md)
- 2.2. Dane: PostgreSQL 17 z PostGIS, pgvector, pg_trgm; Redis. → [ADR-0003](../adr/0003-pgvector.md), [ADR-0017](../adr/0017-catalog-search-and-cache.md), [ADR-0027](../adr/0027-mentor-map.md)
- 2.3. Przetwarzanie asynchroniczne: Celery, RabbitMQ, outbox. → [ADR-0002](../adr/0002-celery-rabbitmq.md), [ADR-0009](../adr/0009-celery-queue-topology.md), [ADR-0024](../adr/0024-transactional-outbox.md)
- 2.4. Frontend: Vue 3, TypeScript, TanStack Query, Tailwind.
- 2.5. Modele językowe: Ollama, `qwen3.5:4b`, `embeddinggemma`; RAG as a technique. →
  [ADR-0028](../adr/0028-ai-search-and-models.md), [ADR-0029](../adr/0029-ai-assistant.md)
- 2.6. Infrastruktura i jakość: Docker Compose, GitHub Actions, Prometheus, Grafana, k6.

Keep each section to properties that matter for this project and the reason for the choice;
avoid textbook descriptions.

## 3. Projekt systemu (≈ 9 pages)

Przewodnik point 5c (design half). → [requirements.md](requirements.md),
[diagrams.md](../diagrams.md), [ARCHITECTURE.md](../ARCHITECTURE.md)

- 3.1. Wymagania funkcjonalne i niefunkcjonalne — the numbered lists, shortened.
- 3.2. Role i przypadki użycia — guest, mentee, mentor, admin.
- 3.3. Architektura — C4 context and containers; modular monolith (router → service →
  repository); why not microservices.
- 3.4. Model danych — ER diagram; key constraints (booking exclusion constraint, UUIDv7,
  geography points, vector column).
- 3.5. Kluczowe przepływy — login with refresh rotation; booking with outbox and WebSocket;
  RAG assistant over SSE.
- 3.6. Bezpieczeństwo — JWT + refresh rotation, e-mail 2FA, rate limits, CAPTCHA, RFC 9457
  errors, prompt-injection measures.

## 4. Implementacja (≈ 11 pages)

Przewodnik point 5c (implementation half). → [figures.md](figures.md)

- 4.1. Struktura projektu i organizacja kodu — repository tree, module layout, conventions.
- 4.2. Uwierzytelnianie i autoryzacja — listing: refresh rotation with reuse detection.
- 4.3. Katalog mentorów i wyszukiwanie — filters, pagination, map search (PostGIS).
- 4.4. Rezerwacje i dostępność — slots, state machine, DB exclusion constraint against
  double booking; listing.
- 4.5. Powiadomienia i komunikacja w czasie rzeczywistym — outbox, Celery, WebSocket, chat.
- 4.6. Moduł sztucznej inteligencji — embeddings and indexing, matching with streamed
  reasons, the RAG assistant with citations, background pipelines (summaries, moderation,
  leads); listing: retrieval query; the "model suggests, a person decides" rule.
- 4.7. Interfejs użytkownika — screenshots of the main screens per role.
- 4.8. Wdrożenie — Docker Compose for dev and production, nginx, CI pipeline.

## 5. Testy i ocena rozwiązania (≈ 7 pages)

→ [measurements.md](../measurements.md), [DEVELOPMENT.md](../DEVELOPMENT.md)

- 5.1. Strategia testów — about 640 backend tests against real Postgres, Redis, RabbitMQ and
  S3; about 190 frontend tests; CI; what each endpoint is tested for.
- 5.2. Wydajność bazy danych — OFFSET vs keyset; GiST and B-tree for geo search (1M rows).
- 5.3. Testy obciążeniowe — Redis cache hit vs miss; one vs two API containers (k6).
- 5.4. Jakość wyszukiwania i odpowiedzi AI — recall@k / MRR table; assistant 16/16;
  pipelines table; limits of small self-made evaluation sets.
- 5.5. Weryfikacja wymagań — each FR/NFR met or not, with the evidence.

## Zakończenie (≈ 2 pages)

Answer the hypothesis and each research question with the numbers; what was achieved against
the aim; limitations (no public deployment, small evaluation sets, small model's mistakes,
DocuSign and Kubernetes not built); further development.

## Załączniki

- A. Link to the repository at tag `v1.0` and the archive with the code; how to run it
  (`make up`, demo accounts).
- B. (optional) The evaluation question sets.
