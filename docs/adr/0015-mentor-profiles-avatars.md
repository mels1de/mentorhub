# 0015 — Mentor profiles and avatar uploads

**Context.** A mentor needs a public profile with skills, a price and a photo. Files must not
pass through the API (ADR-0004), but storage can't be trusted to hold only valid images just
because the API signed a URL.

**Decision.**
1. **A separate `mentor_profiles` table**, 1:1 with `users` (unique FK). The account and the
   public page have different lifecycles; `PUT /mentors/me` creates or replaces it.
2. **Draft / published.** A profile is public only when published and the account is active;
   publishing needs a verified email.
3. **`mentor_skills` M2M**: `CASCADE` from the profile, `RESTRICT` from skills. An archived
   skill may stay on a profile but can't be added to one.
4. **Price is `NUMERIC(8,2)` in USD**, a JSON string on the wire: floats can't hold money.
5. **Avatar upload in three steps.**
   - `POST /me/avatar/upload`: the API signs a 5-minute `PUT` whose signature covers type and
     `Content-Length`, so storage itself rejects any other size.
   - The browser sends the file straight to `uploads/avatars/{user_id}/{upload_id}`.
   - `PUT /me/avatar` with the `upload_id`: the API reads the first bytes, checks the file
     signature and size, then copies the object to a new key under `avatars/`.
6. **The copy is conditional on the ETag that was checked.** The upload URL stays writable
   until it expires, so without the copy a client could swap the file after the check
   (TOCTOU). The client sends an id, never a key, and its own user id is part of the key.
7. **The bucket is private**; `avatar_url` is a presigned `GET` (1 h). URLs are signed for
   `S3_PUBLIC_ENDPOINT_URL`, because the signature covers the host and the browser can't
   resolve `rustfs`.
8. Unconfirmed uploads expire after a day by a bucket lifecycle rule. Deleting an old avatar
   is best effort after the commit.

**Alternatives.**
- *Upload through the API*: one step, but ties up workers with slow clients.
- *Presigned POST policy*: supports size ranges, but some S3-compatible stores lack it (R2).
- *Trusting the declared Content-Type*: a renamed HTML or SVG file would be served as is.
- *Public bucket*: cacheable URLs, but every key is readable forever.
- *Resizing images in a worker*: would also strip metadata; left for later.

**Consequences.** Presigned URLs differ on each response, so the browser caches avatars
poorly. A crash between copy and commit leaves an orphan object. The signature check proves
the file type, not that the image decodes.
