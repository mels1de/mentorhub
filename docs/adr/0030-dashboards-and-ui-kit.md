# 0030 — Dashboards, landing page and interface kit

**Context.** The home page was a greeting. Mentees, mentors and admins need their own numbers,
and a guest should see what the site is instead of a login form. Native `<select>` lists look
different in every browser and can't be styled.

**Decision.**
1. **Four endpoints under `/dashboard`**: `platform` (public), `mentee`, `mentor`, `admin`. The
   `dashboard` module has no tables and no SQL: each module counts its own data and the
   dashboard service puts the numbers together.
2. **Counted in PostgreSQL on request**, with `GROUP BY` and `FILTER`, not stored. Weeks are
   cut in UTC by the time of the session; the last 12 are always returned, empty ones too,
   because SQL has no row for a week without sessions. Only the public numbers are cached, for
   5 minutes: anyone can ask for them and they are the same for everyone.
3. **The numbers live under the `bookings` query key** in the browser, so confirming or
   cancelling a session refreshes them with no extra code.
4. **Charts are our own HTML and CSS**: one column chart and one bar list. Every column has a
   text for screen readers, shows details on hover and on focus, and the chart has a table.
5. **Reka UI for the select and the user menu.** It has behaviour without looks: keyboard,
   focus, typing to find an option, ARIA roles. Styling stays in Tailwind.
6. **Motion is CSS only** and is switched off for people who ask their system for less motion.

**Alternatives.**
- *Chart.js / ECharts*: many chart types we don't need, drawn on a canvas that screen readers
  can't read, for more code than the rest of the page.
- *Materialized views*: faster on large data, but stale and needing a refresh job. At a few
  hundred bookings the queries use the indexes on `mentor_id` and `mentee_id`.
- *A custom select by hand*: keyboard and screen reader support is where these go wrong.
- *`appearance: base-select`*: styles the native list, but not in every browser yet.

**Consequences.** The admin and public totals read the whole `bookings` table; with far more
data they would need daily totals. Money is the agreed price: the site doesn't take payments,
and the page says so. Weeks in UTC can put a late Sunday session into another week than the
reader's own calendar does.
