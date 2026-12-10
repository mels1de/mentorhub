# 0021 — Periodic booking jobs: claim with UPDATE … RETURNING and SKIP LOCKED

**Context.** Bookings change state with time, not only by user actions: a request nobody
answered must expire, a held session must become `completed` so the mentee can review it,
and both sides should be reminded a day and an hour before. Jobs may run twice (a restart, a
second beat by mistake, two workers) and must still send each email once.

**Decision.**
1. **Celery beat runs three tasks every 5 minutes** on the `default` queue:
   `bookings.expire_stale`, `bookings.complete_finished`, `bookings.send_reminders`. Each
   scheduled run `expires` after 270 s: if workers were down, stale runs are dropped instead
   of executing in a burst. No retries: the next run picks up what this one missed.
2. **Every step is one statement** `UPDATE bookings SET … WHERE … RETURNING id`, then a
   commit, then one email task per returned id (after the commit, as in ADR-0020):
   - `pending` whose start has passed → `expired` (email to the mentee);
   - `confirmed` that ended more than 15 minutes ago → `completed` (review request). The
     grace period lets a session overrun;
   - reminders: `reminded_24h_at` / `reminded_1h_at` are set in the same `UPDATE`, so a row
     is reminded once. 24 h covers starts in (now + 1 h, now + 24 h]; 1 h covers
     (now, now + 1 h]: a session booked two hours ahead gets only the second.
3. **`WHERE id IN (SELECT … FOR UPDATE SKIP LOCKED)`** for reminder claims. A second,
   concurrent run skips the rows the first one has locked instead of waiting for them and
   then (under READ COMMITTED) re-checking and claiming nothing, or, without the marks,
   claiming them again. A test holds one claim uncommitted and shows the second returns
   immediately with nothing.
4. The status updates mirror the `system` rows of the transition table (ADR-0018); one bulk
   `UPDATE` replaces calling `apply()` per row.
5. An index on `(status, starts_at)` serves all three scans.

**Alternatives.**
- *A delayed task per booking* (`apply_async(eta=…)`): no polling, but ETA tasks sit in the
  worker's memory, are lost or duplicated on restarts, and must be revoked on every cancel.
- *SELECT, then UPDATE per row*: two round-trips and a race between them.
- *`pg_cron` in the database*: no beat process, but business logic would move into SQL and
  out of the tests' reach.

**Consequences.** Expiry, completion and reminders can be up to 5 minutes late. A reminder
is claimed before its email is enqueued; if the broker is down at that moment the reminder
is lost (the outbox, Phase 3 T2, closes this).
