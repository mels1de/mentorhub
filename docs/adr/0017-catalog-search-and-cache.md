# 0017 — Catalog search: trigram matching, offset pages, versioned Redis cache

**Context.** Mentees browse published mentors by skills, price and rating, and type names
with typos ("olna" for "Olena"). The catalog is read far more often than it changes.

**Decision.**
1. **`GET /mentors`** filters published mentors of active accounts: `skill_ids` with
   `skills_mode=any|all`, `min_price` / `max_price`, `min_rating`; sorts by `relevance`
   (only with `q`), `price_asc`, `price_desc`, `rating`, `newest`, always with `id` last so
   pages are stable. Offset `Page[MentorCard]` (≤ 100), because the UI shows page numbers.
   A card has no `bio`.
2. **Text search with `pg_trgm` on a generated column** `search_text = display_name || ' ' ||
   headline` with a GIN `gin_trgm_ops` index. A generated column means the index and the
   query can't drift to different expressions. The condition is
   `search_text ILIKE '%q%' OR search_text %> q`; the GIN index serves both (BitmapOr).
3. **`word_similarity`, not `similarity`.** `similarity('olna', 'Olena K. Senior Python
   engineer')` is 0.09, because it compares whole strings; `word_similarity` compares the
   query with the best-matching part of the text and gives 0.4. Its default threshold (0.6)
   misses common typos, so the query sets it to 0.4 with `set_config(…, is_local => true)`,
   which lasts only for the current transaction.
4. **`random_page_cost = 1.1`** on the Postgres service. With the HDD default of 4 the
   planner chose a sequential scan on 20 000 mentors (40 ms) over the trigram index
   (0.17 ms); with 1.1 it uses the index for selective queries and still scans for terms
   that match nearly every row.
5. **"All skills"** is `GROUP BY mentor_id HAVING count(*) = n` over `mentor_skills` with
   the ids deduplicated first (the primary key guarantees one row per pair).
6. **Rating is denormalised**: `rating_avg NUMERIC(3,2)` and `reviews_count` on
   `mentor_profiles`, guarded by CHECKs (`NULL` exactly when there are no reviews). The
   reviews module will update them in the same transaction as a review; a search never
   aggregates reviews.
7. **Versioned cache** (`core/cache.py`): key = `cache:{ns}:v{version}:{sha256(params)}`,
   TTL 5 min. A write bumps the version with one `INCR` after the commit, so every old key
   becomes unreachable at once. Bumped by profile save, publish/unpublish and avatar
   changes. Cached pages include presigned avatar URLs (valid 1 h > 5 min TTL).
8. **Redis failures never fail a request**: reads fall back to the database and are logged.
   The Redis client now retries once with a short backoff; redis-py 8's default (10
   retries) held each request for seconds while Redis was down.

**Alternatives.**
- *Full-text search (`tsvector`)*: stemming and ranking for long texts, but no typo
  tolerance for names.
- *Elasticsearch / Meilisearch*: better relevance, another service to run and keep in sync.
- *Deleting keys by pattern* (`SCAN` + `DEL`): not atomic, O(keys), and a reader racing the
  delete can re-insert stale data under a live key.
- *Pure TTL*: simplest, but a mentor's own change would be invisible for minutes.
- *Computing the rating with `AVG()` per search*: always exact, but a join and aggregate on
  every catalog request.

**Consequences.** Every profile change empties the whole catalog cache; fine while changes
are rare. Skill renames, account deactivation and DB edits outside the services show up
only after the TTL. No protection against a stampede on a cold key yet. Offset pages get
slower deep into the result set (`MAX_PAGE` caps it); this is one of the thesis measurements.
