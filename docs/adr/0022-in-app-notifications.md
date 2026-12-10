# 0022 — In-app notifications

**Context.** Users should see booking updates and reminders inside the app, with an unread
badge, not only by email. Real-time delivery comes next; this is the storage and the API.

**Decision.**
1. **A generic `notifications` table** (user, kind, title, body, link, `read_at`,
   `created_at`). The text is stored as shown: a notification is a record of what was said,
   so later edits (a mentor renaming themselves) don't rewrite history. The module knows
   nothing about bookings; bookings call `NotificationService.add`.
2. **Created in the same Celery task as the email** (`emails.booking_event`): notifications
   for every recipient are inserted and committed first, then emails are sent. A retry after
   an SMTP failure inserts nothing new thanks to `UNIQUE (user_id, dedupe_key)` with
   `ON CONFLICT DO NOTHING` (`dedupe_key = booking:<id>:<event>`).
3. **API**: `GET /notifications` (keyset by `(created_at, id)`, newest first,
   `unread_only`), `GET /notifications/unread-count`, `POST /notifications/{id}/read`
   (idempotent, someone else's → 404), `POST /notifications/read-all`.
4. **The badge polls every 30 s** (TanStack Query `refetchInterval`, paused in hidden
   tabs) and refetches on focus. A partial index `WHERE read_at IS NULL` keeps the count
   cheap. WebSockets replace the polling next; the polling stays as the fallback.

**Alternatives.**
- *Rendering text from `kind` + JSON data at read time*: translatable later, but every
  change of wording rewrites old notifications, and the client needs the rendering rules.
- *A separate task for notifications*: cleaner split, one more message and failure point
  per event.
- *Counting unread on every list request*: one endpoint fewer, but the badge would load the
  whole first page every 30 s.

**Consequences.** Up to 30 s of delay until real-time delivery lands. Notifications are
never deleted yet; a cleanup job can drop read ones after N months.
