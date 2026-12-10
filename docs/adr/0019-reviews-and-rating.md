# 0019 — Reviews: one per completed booking, rating recomputed under a profile lock

**Context.** Mentees rate sessions; the catalog filters and sorts by a mentor's rating
(ADR-0017 keeps it denormalised on `mentor_profiles`). The aggregate must stay exact when
reviews are added, edited or deleted, also when two arrive at the same moment.

**Decision.**
1. **`reviews.booking_id` is UNIQUE.** The database, not a prior `SELECT`, decides that a
   booking has one review; a second insert fails and maps to `409 review_exists`.
2. **Only the booking's mentee reviews, only a `completed` booking** (`422
   review_not_allowed`); someone else's booking is `404`, as in ADR-0018. `mentor_id` and
   `mentee_id` are copied from the booking so a mentor's reviews are one indexed range.
3. **The aggregate is recomputed, not incremented**: after the change, `SELECT avg(rating),
   count(*) FROM reviews WHERE mentor_id = …` in the same transaction, rounded to cents.
   An increment (`(avg·n + r) / (n + 1)`) drifts with rounding and needs separate formulas
   for edits and deletes; the recount is one indexed query over a few hundred rows.
4. **The mentor profile row is locked first** (`SELECT … FOR UPDATE`). Under READ COMMITTED
   two concurrent transactions would each count only their own new review and both store
   `reviews_count = 1`. A test holds both transactions just before the count: with the lock
   the result is 2 reviews / 3.50, without it 1 review / 5.00.
5. **The catalog cache is invalidated after the commit**, so `min_rating` and rating sort
   see the change at once.
6. **The author may edit or delete a review for 7 days** (`422 review_locked` afterwards).
   Moderation comes with the AI pipelines (Phase 5).
7. **Public reviews show rating, comment and dates, not the mentee**: accounts have no
   display name and an email is personal data. Listed newest first, keyset-paginated.

**Alternatives.**
- *`AVG()` at read time*: always exact, but an aggregate on every catalog request.
- *A database trigger*: can't be forgotten by new code paths, but hides logic from the
  application and its tests.
- *`SERIALIZABLE` isolation*: also prevents the lost update, but turns it into retryable
  serialization failures the service would have to handle.

**Consequences.** Reviews of one mentor are written one at a time; fine at this volume.
`updated_at` is set by the database, so the service refreshes it after an update (reading it
lazily during serialisation fails in async SQLAlchemy).
