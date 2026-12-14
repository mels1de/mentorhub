# 0031 — Learning plan: a typed answer written in the background

**Context.** A mentee describes a goal and gets a plan for eight weeks. The page shows weeks,
tasks and progress, so it needs data and not free text. The local model takes 10 to 20 seconds
for a plan, and much longer when other AI work is in the queue.

**Decision.**
1. **The answer is a Pydantic model** (`PlanDraft`): exactly eight weeks, each with a topic, two
   or three tasks and a result. Its JSON schema is sent to the model, which limits what it can
   write, and the answer is validated again, because not every rule of the schema is enforced
   during generation. A malformed answer gets one more attempt.
2. **A Celery task writes it.** `POST /ai/plans` saves a `pending` row and an outbox event in one
   transaction and answers 202. The task stores the weeks, adds a notification and pushes it to
   open tabs. The page also asks every 3 seconds in case the WebSocket is down.
3. **One pending plan per user**, by a partial unique index. A double click gets a 409. A plan
   pending for over 30 minutes, longer than all retries together, is marked failed when the
   user asks for a new one.
4. **Weeks are one JSONB column.** They are written once and always read together. The finished
   weeks are a separate array, changed under a row lock.
5. **No books, courses or links in the plan**: the model can't check that they exist.

**Alternatives.**
- *Streaming, as in the assistant*: half a JSON document can't be validated, and closing the tab
  would lose the plan.
- *Waiting in the request*: holds a connection for up to minutes and dies with it.
- *Tables for weeks and tasks*: useful once they are edited or searched one by one.

**Consequences.** The schema guarantees the shape and not the quality: a plan can be too
ambitious or put a topic in an odd place, so the page says that AI wrote it and suggests asking
a mentor. A harmless off-topic goal also gets a plan.
