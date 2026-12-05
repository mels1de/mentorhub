# 0016 — Mentor availability in local wall-clock time

**Context.** Mentors set the hours when they can be booked. "Monday 18:00" means 18:00 on
the mentor's clock all year, but its UTC offset changes twice a year with daylight saving
time. Bookings (next) must check a request against exactly the same rules the UI shows.

**Decision.**
1. **Rules are stored in local time plus an IANA zone** (`mentor_profiles.timezone`, default
   `UTC`), never pre-converted to UTC. Concrete instants are computed on demand.
2. **Times of day are minutes since midnight** (`0..1440`, quarter hours), `"HH:MM"` on the
   wire. Python's `time` has no 24:00, which a window ending at midnight needs. A window
   can't cross midnight; the mentor splits it into two days and the expansion merges them.
3. **Weekly rules** (`availability_rules`: weekday, start, end) are replaced as a whole by
   `PUT /mentors/me/availability`, under a row lock on the profile. Overlaps are rejected in
   the request schema, since the whole set arrives at once; the database guards ranges,
   steps and `start < end` with CHECK constraints.
4. **Date overrides** (`availability_overrides`) replace the weekly windows of a date; a row
   without minutes is a day off. `PUT …/overrides` applies one set of windows to a date
   range (≤ 62 days, from today to 365 days ahead in the mentor's zone), so a holiday is one
   request; `DELETE …/overrides` returns dates to the weekly rules. Both are idempotent.
   `UNIQUE (mentor_id, date, start_minute) NULLS NOT DISTINCT` blocks duplicate day-off rows.
5. **One pure function, `slots.expand`,** turns rules into UTC intervals for `[start, end)`:
   it walks the mentor's local dates, resolves wall times with `zoneinfo` (PEP 495, `fold=0`:
   a skipped time moves forward by the jump, a repeated one means its first occurrence),
   clips to the range and merges touching intervals. The public endpoint and, later,
   booking validation both call it.
6. **`GET /mentors/{id}/availability?start=&end=`** takes aware datetimes, at most 62 days,
   cuts off the past and returns UTC. It is bounded by the range instead of paginated
   (an exception to the "every list is paginated" rule): one response is one calendar view.
7. The zone list comes from the OS tz database (`available_timezones()`; Debian images ship
   `tzdata`). The browser converts UTC to the viewer's zone.

**Alternatives.**
- *Rules stored in UTC*: simpler queries, but every rule shifts by an hour after a DST change.
- *Pre-generated slot rows for weeks ahead*: easy SQL, but needs a job to extend them and a
  rewrite on every schedule change.
- *Overrides as blocked `tstzrange`s*: matches bookings, but "only 10–12 on 31 Dec" becomes
  two blocks, and blocks don't follow the mentor's zone.
- *RRULE (RFC 5545)*: expressive, far more than weekly hours need.
- *Clipping windows to the DST gap instead of shifting*: more exact for 03:00–04:00 windows,
  but needs the transition instant, which `zoneinfo` doesn't expose; such windows are rare.

**Consequences.** Changing the zone keeps overrides at the same local times. Free time is
computed per request (two indexed queries + a loop over ≤ 63 days); the catalog search may
cache it later. Python's and the browser's tz databases can differ in rare zone names.
