# 0024 — Transactional outbox for booking events

**Context.** Booking events were enqueued to RabbitMQ right after the commit (ADR-0020,
0021). Between the commit and the enqueue, a broker outage or a crash lost the event: the
booking existed, but nobody was emailed or notified, and nothing would ever retry it.

**Decision.**
1. **`outbox_events` rows are written in the same transaction as the change** (topic,
   JSON payload with ids only, `published_at`, `attempts`, `last_error`). The event exists
   exactly when the booking change does: a refused booking (409) rolls back its event too.
2. **The `BookingNotifier` port has two phases**: `record()` before the commit stages the
   row; `flush()` after the commit kicks the relay (`outbox.relay.delay()`), best effort.
   The booking id is generated in Python (uuid7) so the event can name it before the INSERT.
3. **The relay** selects the oldest unpublished rows `FOR UPDATE SKIP LOCKED` (batch 100),
   dispatches each as a Celery task and sets `published_at`, all in one transaction. On the
   first failure it records the error, stops the batch (the broker is probably down, and
   the order is kept) and commits; the rows wait for the next run.
4. **Beat runs the relay every 10 s** as the safety net for lost kicks; an hourly job purges
   rows published more than 7 days ago. A partial index on unpublished rows keeps the
   relay's query cheap however large the table grows.
5. **At-least-once**: a crash after dispatch but before the relay's commit publishes a row
   again. Consumers are idempotent where it matters: notifications use `dedupe_key`; a
   duplicate email is possible and accepted.
6. Measured live: with RabbitMQ stopped a booking still returned 201 and its event waited in
   the table; 6 s after RabbitMQ came back the email arrived.

**Alternatives.**
- *Enqueue after commit* (before): simplest, loses events on broker outages.
- *Enqueue before commit*: the task may run before the data is visible, or for a change
  that then rolls back.
- *Change data capture* (Debezium reading the WAL): no extra writes in the app, but a
  Kafka-scale stack for one topic.
- *Two-phase commit across Postgres and RabbitMQ*: not supported by RabbitMQ in practice.

**Consequences.** One more INSERT per booking change and a 10-second worst-case delay when
a kick is lost. Auth emails still enqueue directly (ADR-0011): they are resendable by the
user, so they don't need the outbox. Supersedes the "lost if the broker is down" note in
ADR-0020 and ADR-0021 for booking events.
