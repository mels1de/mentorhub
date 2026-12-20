# Demo script

A 15-minute walk through MentorHub for the thesis defense: one user journey from finding a
mentor to the session summary, then what runs underneath. Each step says what to click, what
to say in one sentence, and which part of the thesis it shows.

## The day before

```bash
make up-full                 # everything in containers, the app on http://localhost:18080
make seed-reset confirm=yes  # fresh demo data: bookings are relative to today
make ai-up                   # local models (first run downloads about 4 GB)
make obs-up                  # Prometheus and Grafana
```

Then check, in this order:

1. <http://localhost:18080> opens and shows the mentor count on the home page.
2. Log in as `mentee@example.com` / `12312312`, open **AI match**, type a goal: mentors with
   explanations appear within about 30 s. This also loads the model into memory.
3. <http://localhost:13000> shows the MentorHub dashboard with data.
4. Optional, for the load test step: `make bench-data n=1000000` (about a minute, a few GB).

Keep Docker running overnight or start it 15 minutes before: the first AI answer after a
cold start is slow while the model loads.

## Windows to open beforehand

| Window | Address | Logged in as |
|---|---|---|
| Browser A (normal) | <http://localhost:18080> | `mentee@example.com` |
| Browser B (private window) | <http://localhost:18080> | `mentor@example.com` |
| Tab | <http://localhost:8025> — Mailpit, the outgoing mail | — |
| Tab | <http://localhost:18000/docs> — Swagger UI | — |
| Tab | <http://localhost:13000> — Grafana | — |
| Tab | <http://localhost:15555> — Flower, Celery tasks | — |

Put A and B side by side: the live updates in steps 4 and 5 happen in the other window.
Every demo account uses the password `12312312`.

## The script

### 1. The problem and the catalog (2 min) — *search, geo, cache*

- **A, home page.** "MentorHub is a marketplace for one-to-one mentoring: a mentee finds a
  person who has done what they want to learn and books an hour."
- **Find a mentor.** Type `Python` in the search: results come by name, headline and skills,
  with typos forgiven (trigram index). Tick a skill, set a price.
- **Near → Kyiv → Show on map.** "Mentors on a map; the radius search uses a PostGIS GiST
  index — on a million rows 0.06 ms instead of 318 ms without it" (measurements, chapter 4).

### 2. AI match (2 min) — *embeddings, RAG*

- **AI match.** Type the goal in Ukrainian, e.g. *Хочу перейти з тестування в бекенд на
  Python*. "The goal and every profile are turned into vectors; pgvector finds the nearest
  by meaning, not by words, and the model explains each match." The explanations stream in.
- Point at the language: the query was Ukrainian, the profiles are English.

### 3. Booking (2 min) — *transactions, constraints, outbox*

- **A:** open a mentor (**Olena Kovalenko**), pick a free slot, **Request booking**.
- "Two people can't take the same hour: an exclusion constraint in Postgres refuses the
  second one, even when both arrive at the same millisecond."
- Optional: book the same slot again → the error message (409 `slot_taken`).

### 4. The mentor's side, live (2 min) — *Celery, RabbitMQ, WebSocket*

- **B (mentor)** — the bell count goes up and a toast appears without reloading.
- "The booking wrote an event in the same transaction; a Celery worker delivered it: a
  notification, an email, and a push over the WebSocket through Redis pub/sub."
- **Mailpit tab:** the email has arrived. **Flower tab:** the `emails.booking_event` task.
- **B → My bookings → Confirm.** A gets the update the same way.

### 5. Chat (1 min) — *real time*

- **A:** on the booking, **Message the mentor**, write a line. It appears in **B** at once,
  with an unread badge in the header.

### 6. After the session (2 min) — *AI pipelines, moderation*

- **B → My bookings → Past →** a completed session → **Add notes**, paste rough notes →
  **Draft a summary**: the model writes a summary and next steps; **Share with the mentee**.
- **A → My bookings → Past → Leave a review.** "Review text goes through AI moderation; a
  comment that looks like abuse is hidden until an admin decides" (admin page **Review
  comments**).
- Optional: **Learning plan** — an eight-week plan written in the background by a Celery task.

### 7. Assistant (1 min) — *retrieval with sources*

- **A → Assistant**, ask *How do I cancel a session?* The answer cites numbered help articles;
  click a source. "The model may use only the four nearest articles; an answer without a
  source is not saved as fact."

### 8. Under the hood (3 min) — *architecture, quality, operations*

- **Swagger UI:** the whole API, typed; errors are RFC 9457 problem details with a code
  documented in `docs/errors.md`.
- **Grafana:** requests per second, p95 latency, Celery queues, database and Redis. If the
  bench data is there, run `make loadtest` and watch the **Load test** row fill: "one API
  container carries about 400 visits per second, two about 800; over that the API answers
  503 within 5 seconds instead of hanging for 30".
- **GitHub:** a pull request with green CI (lint, mypy strict, about 640 backend and 190 frontend
  tests, image builds) and the ADR list: "every decision has a record with the alternatives".
- **Diagrams:** `docs/diagrams.md` if the committee asks how the parts connect.

## If something fails

| Problem | What to do |
|---|---|
| AI answers are slow or empty | Say the model runs on a laptop CPU; show a plan or summary made the day before. `LLM_PROVIDER=anthropic make ai-up` switches to Claude if a key is set |
| No internet | Everything runs locally except the map tiles and the city geocoder: skip the map, search by skill |
| The live toast doesn't appear | Reload B: the notification is in the bell anyway (the worker wrote it); say the push is best effort and the database is the source of truth |
| A slot is taken | Pick another day: the seed fills only part of each week |
| Docker is out of memory (`signal: killed` in `make logs s=ollama`) | Give Docker 8 GB or more, `make ai-up` again |

## Questions this demo invites

| Question | Where the answer is |
|---|---|
| Why a modular monolith and not microservices? | [ADR-0001](adr/0001-modular-monolith.md) |
| What if RabbitMQ is down while someone books? | [ADR-0024](adr/0024-transactional-outbox.md) — the event waits in the table |
| How are refresh tokens protected? | [ADR-0010](adr/0010-auth-implementation.md), [diagrams](diagrams.md#4-login-and-refresh-token-rotation) |
| How good is the AI search, in numbers? | [measurements.md](measurements.md) — recall@1 0.88 vs 0.17 for keywords |
| Why keyset pagination? | [measurements.md](measurements.md) — page 10 000: 121 ms OFFSET vs 0.04 ms |
| How would it run in production? | [DEPLOYMENT.md](DEPLOYMENT.md), [ADR-0036](adr/0036-production-compose.md) |
