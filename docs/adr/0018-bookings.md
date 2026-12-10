# 0018 — Bookings: a state machine table and exclusion constraints

**Context.** A mentee requests a session in a mentor's free time; the mentor accepts or
declines; either side may cancel; the session completes after it ends. Two mentees must
never get the same hour, even when their requests arrive at the same moment.

**Decision.**
1. **`bookings.slot` is a `tstzrange` with `[start, end)` bounds** (CHECK: non-empty,
   bounded, lower-inclusive, upper-exclusive), so 10:00–11:00 and 11:00–12:00 don't
   overlap. `starts_at` is a column generated from `lower(slot)` for sorting and keyset
   pagination.
2. **Overlaps are refused by the database**:
   `EXCLUDE USING gist (mentor_id WITH =, slot WITH &&) WHERE (status IN ('pending',
   'confirmed'))`, and the same on `mentee_id`. `btree_gist` provides the `=` operator class
   for plain columns. The second of two concurrent inserts waits for the first transaction
   and fails with SQLSTATE `23P01` once it commits (or succeeds if it rolls back); the
   service maps the constraint name to `409 slot_taken` / `mentee_busy`. A test drives two
   real connections through both outcomes.
3. **Pending bookings hold the time** (partial constraint); cancelled and expired ones free it.
4. **The state machine is a table** in `bookings/states.py`: `(status, action) →
   (new status, allowed actors, time rule)`. `apply()` is pure and raises `WrongStateError` →
   409, `WrongActorError` → 403, `WrongTimeError` → 422. Transitions lock the row
   (`SELECT … FOR UPDATE OF bookings`), so "mentor confirms" and "mentee cancels" at once run
   one after the other.

   | from | action | to | who | when |
   |---|---|---|---|---|
   | pending | confirm | confirmed | mentor | before start |
   | pending | decline | cancelled | mentor | before start |
   | pending | cancel | cancelled | mentee | before start |
   | confirmed | cancel | cancelled | mentee, mentor | before start |
   | confirmed | complete | completed | mentor, system | after end |
   | pending | expire | expired | system | after start |

   Expiry is one bulk `UPDATE` (`expire_stale`), scheduled by Celery beat in Phase 3.
5. **Creating a booking** checks, in the service: a published mentor, a mentee caller,
   start on a quarter hour, 30–120 min in 30-min steps, from 1 hour to 60 days ahead, and
   the whole slot inside one working-hours window (`working_hours(start, end)` must return
   exactly `[start, end)`). Overlap is left to the constraint.
6. **The price is a snapshot** (`hourly_rate × duration`, rounded to cents).
7. **Free time is a bookings concern**: `GET /mentors/{id}/free-time` = working hours
   (availability module) minus active bookings. Dependencies go one way: bookings →
   availability → mentors. The earlier `GET /mentors/{id}/availability` was removed before
   any client used it.
8. **Someone else's booking is a 404**, not a 403, so ids don't reveal that a booking exists.
   `GET /bookings` lists the caller's bookings by role, keyset-paginated by
   `(starts_at, id)`: upcoming soonest first, past latest first.
9. History is kept: foreign keys to profiles and users are `RESTRICT`.

**Alternatives.**
- *Check for overlaps in Python, then insert*: two concurrent requests both see a free slot.
  Locking the mentor row first would work, but only for code that remembers to lock.
- *Pre-generated slot rows with a unique constraint*: needs a job to create slots and
  breaks when the mentor changes hours or durations vary.
- *A state machine library*: more features than six transitions need, and harder to read.
- *Free time inside the availability module*: it would need to read bookings, a cycle
  between the two modules.

**Consequences.** Overlap rules live in two places on purpose: "inside working hours" in
Python (it depends on time zones and rules), "no overlap" in the database (an invariant of
the data). Changing working hours does not cancel existing bookings. Expired and completed
statuses need the Phase 3 periodic task; until then a stale pending booking blocks its slot
only until its start, after which nobody can book that time anyway.
