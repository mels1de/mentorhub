# 0014 — Skills catalog: admin-managed list with archiving and stable slugs

**Context.** Mentors will pick skills for their profiles and mentees will filter by them. The
first full CRUD module also sets the pattern for the ones that follow.

**Decision.**
1. **A curated list, written by admins and readable by guests.** Guests browse the catalog
   before signing up. `get_optional_user` returns `None` without a token, but a token that
   was sent must be valid (401), so a client with an expired one refreshes as usual.
2. **`DELETE` archives** (`is_active = false`) and is idempotent; `PATCH is_active=true`
   restores. Archived skills are 404 for everyone but admins.
3. **`category` is `VARCHAR(32)` + `CHECK`**, like `users.role` (ADR-0010).
4. **The server generates the slug once.** `+` and `#` become words, so `C`, `C++` and `C#`
   differ, while `Node.js` and `node js` collide on purpose: the unique slug also catches
   near-duplicates. A rename keeps the slug, so links survive.
5. **Uniqueness lives in the database** (`name` citext, `slug`). The check in the service only
   gives a better message; a lost race surfaces as `IntegrityError` and becomes the same 409.
6. **`PATCH` tells "omitted" from `null`**: omitted fields are untouched (`exclude_unset`),
   an explicit `null` is 422 because no column is nullable.
7. **Search is an escaped `ILIKE '%q%'`.** User-typed `%` and `_` are literal.

**Alternatives.**
- *Free-text tags on the profile*: no admin work, but "JS" and "Javascript" become different
  skills and the filter misses mentors.
- *Hard delete with `ON DELETE RESTRICT`*: simpler queries, but a skill in use could never be
  retired.
- *Category table*: editable without a migration, at the cost of another CRUD and a join.
- *Trigram index now*: pointless for a few hundred rows; it comes with mentor name search.

**Consequences.** Readers must filter on `is_active`. After a rename the old slug stays taken,
so a new skill with the former name gets a 409. Names are limited to ASCII for now.
