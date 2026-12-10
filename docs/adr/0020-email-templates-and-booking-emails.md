# 0020 — Email templates and booking emails

**Context.** Booking changes must reach the other side by email, and the three auth emails
were built from Python strings. Emails need an HTML and a plain-text version, a shared
layout, and user content (names, notes, reasons) must not be able to inject markup.

**Decision.**
1. **Jinja2 templates** in `app/emails/templates`: `<name>.html` extends one table-based,
   inline-styled `base.html` (email clients ignore `<style>` and flexbox), `<name>.txt` is the
   plain-text part. Autoescaping is on for `.html` only; `StrictUndefined` makes a missing
   variable an error instead of an empty gap in someone's inbox. A test renders every
   template and checks that each has both versions.
2. **Booking events** `requested → mentor`, `confirmed`/`declined`/`completed → mentee`,
   `cancelled → the other side`. `BookingService` calls a `BookingNotifier` port after the
   commit; the Celery implementation enqueues `emails.send_booking_email(booking_id, event)`
   on the `emails` queue. Only ids travel through RabbitMQ, as in ADR-0011: the worker
   loads names, addresses and notes itself.
3. **Times are shown in the mentor's zone**, labelled with it ("18:00–19:00 (Europe/Kyiv
   time)"): it is the only zone we store; the app shows every viewer their own.
4. Retries only on transient SMTP errors, with backoff, as the auth emails. An enqueue
   failure is logged and the request still succeeds.
5. Scripts (the seed) use `NoNotifier`, so they never email anyone.

**Alternatives.**
- *MJML or a hosted template service*: nicer responsive layouts, but a build step or a
  third-party dependency for six simple emails.
- *Sending from the request*: no worker needed, but a slow SMTP server would slow every
  booking, and failures could not be retried.
- *Storing the mentee's time zone*: correct local times for both sides; deferred until
  notifications need it (the browser already knows the zone).

**Consequences.** An email can still be lost if RabbitMQ is down at the moment of the
change; the transactional outbox (Phase 3, T2) closes that gap. A retried task can send the
same email twice if SMTP accepted it but the acknowledgement was lost.
